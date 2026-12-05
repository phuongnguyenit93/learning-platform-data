# Measuring a Baseline Before Optimizing

**Chapter:** Scaling Overview  
**Scope:** SPRING_BATCH_SCALING_OPERATIONS

Seeing a Spring Batch job run for too long is not enough to conclude that you need more threads, partitions, or distributed workers. A job can be slow due to missing query indexes, an exhausted DataSource pool, row-by-row writes, database contention, heavy CPU processing, external API calls, or waiting on a single straggler partition. Without measuring first, increasing concurrency may simply shift the queue to another resource and make total completion time even longer.

In this lesson, a **baseline** is the first repeatable, reconcilable dataset of metrics describing *a specific Spring Batch configuration processing a defined workload under defined conditions*. It serves as the starting point for deciding whether you need a **multi-threaded step**, **parallel steps**, **partitioning**, **remote chunking**, or **remote partitioning**, and for evaluating whether a change truly delivers value.

Learning objectives: define KPIs aligned with the batch window, design reliable measurements, collect metrics across Batch/JVM/database/infrastructure layers, locate bottlenecks, set improvement targets, and compare post-optimization runs while still preserving **thread safety, retry/restartability, and data correctness**.

## 1. What Is a Baseline and What Must It Prove?

A baseline is a **contextualized performance benchmark**, not simply the number of seconds from when a job starts until it ends.

A useful baseline answers five questions at the same time:

1. **What is being processed?** Input volume, record complexity, error-data ratio, and distribution by source, date, or partition.
2. **Which configuration is running?** Spring Batch/JDK version, number of steps, chunk size, threads/workers, connection pool, JVM, and database resources.
3. **Where is time spent?** Initialization, reading, processing, writing, committing, waiting on DB or APIs, queue wait time, and finalization.
4. **How much work completed accurately?** Read/write/filter/skip counts, rollbacks, failed items, and reconciliation results.
5. **Does it meet operational requirements?** Batch window, resource limits, stability, and failure recovery capability.

**Example:** “The job took 150 minutes” does not tell you the data volume, whether 10% of items were filtered out, whether CPU and database were saturated, or whether duplicate records were written. A description like “6 million transactions, 150 minutes, one worker, chunk 500, zero skips, DB CPU 45%, write wait dominates, all 6 million unique business keys accounted for” is far more useful.

### 1.1. A Baseline Is Not the Same as Profiling

| Activity | Question | Example |
| --- | --- | --- |
| **Baseline** | How much does the current system process, and at what cost? | 6 million items / 151 minutes; DB pool max 12 |
| **Monitoring** | While the job runs, how does system state evolve? | Per-minute throughput; pending connections |
| **Profiling** | Which code/method consumes CPU, heap, or wall time? | Data transformation method accounts for 68% of sampled CPU |
| **Benchmark** | Which configuration performs better under controlled test conditions? | 1, 2, 4, 8 workers on the same dataset |
| **Load/stress test** | How does the system behave when load exceeds normal levels? | Increasing items, partitions, requests, or replicas up to DB limits |

A baseline can combine monitoring and profiling, but you should not treat a single profiling run over a few thousand items as representative of a multi-hour job processing millions of items.

## 2. Start from Business Requirements and the Batch Window

Define a **realistic SLO** before measuring. A job that runs 20% faster yet still misses its deadline may not solve the problem; conversely, there is no need to spin up eight workers if the current configuration finishes with plenty of margin.

Minimum requirements to capture:

- **Required volume:** number of items, files, bytes, or business units to process; note cases where work does not have a 1:1 input-item-to-output-record ratio.
- **Batch window:** time from eligibility to start until the hard deadline; include initialization, reading, processing, writing, verification, and cleanup if they consume operational time.
- **Completion threshold:** whether every valid item must be processed, whether certain business errors may be skipped, or whether 100% success is required.
- **Error and recovery SLO:** maximum allowable time to restart, how much replay is acceptable, and whether output must be idempotent.
- **Resource budget:** CPU, heap, connection pools, DB capacity, API quotas, I/O, and broker limits during the run.
- **Background load:** other jobs, APIs, or services sharing the database and infrastructure.

### 2.1. Example of Defining a Throughput Target

Suppose a reconciliation job must process **6,000,000 transactions** before a **90-minute** window ends.

Theoretical minimum throughput:

\[
Q_{\text{min}}=\frac{N}{T}
=\frac{6\,000\,000}{90\times60}
\approx 1\,111\ \text{items/sec}
\]

If you plan to use only **80% of the window** (72 minutes) to reserve headroom for startup, fluctuations, or incident recovery:

\[
Q_{\text{target}}=\frac{6\,000\,000}{72\times60}
\approx 1\,389\ \text{items/sec}
\]

This is a **planning target**, not what the application currently achieves. Do not assume going from 1 to 2 workers will double throughput: a shared DB or I/O path may cap actual gains.

If input items are filtered or skipped differently, KPIs must be defined clearly: **input items/sec**, **output items/sec**, and **correctly completed business items/sec** are not necessarily equal.

## 3. Design a Representative Workload Before Running Measurements

A measurement is only valid under the conditions in which it was measured. A configuration tuned for 10,000 synthetic transactions often cannot be extrapolated to 10 million transactions with multiple record types and foreign keys.

### 3.1. Freeze the Test Data

Record a **dataset/snapshot identifier** and document:

| Attribute | How to Record | Why It Matters |
| --- | --- | --- |
| Total items/files/bytes | 6,000,000 items, 24 files, 18 GB | Scale affects I/O and memory |
| Size distribution | Median/P95 payload, large/small files | Large payloads cause tail latency and GC |
| Complexity | % of items needing lookups, computation, or API calls | “Heavy” items skew processing times |
| Partitioning key | ID, date, tenant, file | Predicts partitionability |
| Anomaly rate | Nulls, duplicates, expected skips, expected retries | Errors/skips can make throughput look artificially high |
| Target DB state | Empty tables, pre-populated tables, indexes, and constraints | Insert/update and locking costs differ |
| Data changing mid-run | Immutable snapshot or live data | Affects duplicate reads/omissions and restarts |

If the production problem processes tens of millions of transactions but you only measure 10,000, the measurement can be dominated by **startup, JIT, pool initialization, and cold/warm caches**, failing to reflect steady-state long runs.

A test suite typically needs at least: **near-production-scale** data, data with the **hardest distribution**, and **failure/restart** scenarios. Do not duplicate records blindly in a way that distorts duplicate-key ratios, large records, or hot keys.

### 3.2. Control State Before Every Run

For fair comparisons, define how the environment is reset:

1. Same application commit and dependency versions.
2. Same input dataset, schema version, indexes, and reference data.
3. Same output target state: cleanly truncate/restore test tables or use a separate namespace to avoid record collisions.
4. Same CPU/RAM limits, connection pool, JVM options, and replica count.
5. Same chunk, transaction, and retry policy configurations, except for the parameter under test.
6. Same background load level, or explicitly document differences in background load.
7. Same definition of **job start/end** and measurement interval.

**Rerunning against already-written output is not equivalent to an initial run.** Upserts may switch from inserts to updates; caches and index pages change as well. If restoring the environment is impossible, clearly document which DB state the baseline represents, and avoid direct comparisons across runs under differing conditions.

### 3.3. Cold Run and Warm Run

- **Cold run:** caches are not warmed; JVM, DB buffer cache, and connection pools may still be initializing.
- **Warm run:** the system has been running for some time; it may benefit from JIT compilation, caches, and connection reuse.

If production typically runs a single nightly job on a newly started instance, cold start is part of reality. If the system runs multiple consecutive jobs in the same process, include warm runs as well. **Do not exclude startup from the SLO** just to make charts look better.

## 4. Minimum KPI Set for a Baseline

### 4.1. End-to-End KPIs

| KPI | Meaning | Notes |
| --- | --- | --- |
| **Elapsed time** | Wall-clock time from start milestone to end milestone | Not equal to total CPU time across threads |
| **Input throughput** | `readCount / elapsedSeconds` | May include filtered/skipped items; define clearly |
| **Successful output throughput** | `writeCount / elapsedSeconds` | Easily misinterpreted if writer performs 1:N transforms or upserts |
| **Completion ratio** | Correctly completed business items / items required to process | Requires verification external to step counters |
| **Error/retry/rollback rate** | Errors, skipped items, retries, rollbacks per processing/time unit | A job that looks “fast” by dropping items is unacceptable |
| **SLO adherence** | Did the job finish and reconcile before the deadline? | Include startup and post-checks if inside the batch window |
| **Recovery time** | From failure time until completed result after restart | Critical for deadline-bound jobs |

Example formulas (all must be measured over the exact same scope):

\[
\text{Throughput (items/s)}=\frac{\text{correctly completed items}}{\text{elapsedSeconds}}
\]

\[
\text{Speedup}=\frac{T_{\text{baseline}}}{T_{\text{experiment}}}
\]

\[
\text{Scaling efficiency}=\frac{\text{Speedup}}{\text{relative processing units}}
\]

If going from one worker to four workers runs 2.8x faster, per-worker efficiency is \(2.8/4 = 70\%\). This result must be evaluated alongside resource cost, because worker count does not necessarily equate to equal allocated CPU cores.

### 4.2. Per-Step and Per-Partition KPIs

Spring Batch provides **JobExecution** and **StepExecution** with fields such as status, timestamps, read/write counts, filter/skip counts, commits, and rollbacks. Step metrics should be stored alongside **job name, job instance/execution ID, step name, partition name**, concurrency configuration, and dataset ID.

Avoid common misunderstandings:

- **Read count** is the number of items read at the step level, not automatically equal to available records in the data source.
- **Write count** represents items written through the Batch mechanism; it does not always reflect DB rows affected after upsert logic or 1:N writes.
- **Filter count** counts items where the processor returned null and filtered them out; **skip count** counts items skipped under an error policy. They are not the same.
- **Commit count** is the number of chunk transaction commits, and **rollback count** is the number of step rollbacks; do not treat each commit as a single item.
- When a job retries/restarts, do not blindly sum counters across multiple `JobExecution`s and conclude that is how many unique records exist in the DB.

For **partitioning**, inspect the distribution of execution times rather than only the sum:

\[
T_{\text{partitioned job}}\gtrsim \max(T_{p_1},T_{p_2},...,T_{p_k})+\text{coordination overhead}
\]

This is an intuitive lower bound when partitions run concurrently without contention. In reality, some partitions must wait for worker slots, so total elapsed time can be substantially higher. If 15 partitions finish in 5 minutes while the last partition takes 40 minutes, adding threads will not necessarily cure **skew**.

## 5. Measuring Stages to Locate Bottlenecks

A chunk-oriented step usually consists of reading, processing, writing, and committing. Distinguish **stage time** from **end-to-end time**.

~~~mermaid
flowchart LR
    A["Input / DataSource"] --> B["ItemReader"]
    B --> C["ItemProcessor"]
    C --> D["ItemWriter"]
    D --> E["Commit"]
    E --> F["Output"]
    B -.-> M["Metrics read / process / write"]
    C -.-> M
    D -.-> M
    E -.-> M
    M --> G["Baseline by StepExecution"]
~~~

For example, in a **sequentially running step**, measurements for a job completing in 151 minutes might break down roughly as follows:

| Stage | Illustrative Cumulative Time | Notes |
| --- | ---: | --- |
| Initialization / finalization | 7 minutes | Startup, reader open/close, post-checks |
| Read | 14 minutes | File or SQL reading |
| Process | 20 minutes | CPU, transformations, and lookups |
| Write + commit | 110 minutes | May include lock waits and transactions |
| **Total** | **151 minutes** | Only directly additive when measured intervals do not overlap |

If a step already uses concurrency, **the sum of processor call durations across threads can exceed the job's wall-clock time**; in that case, summed timers cannot be added up like a timeline. You must measure the critical path, wait times, and end-to-end throughput to avoid false conclusions.

### 5.1. When the Reader Is Slow

Observe:

- `read()` call duration, page/query counts, and rows fetched/second.
- SQL execution plans, index scans/table scans, lock waits, and network latency.
- Sequential file reading, disk throughput, buffer size, and external source latency.
- Connection/cursor open cost; fetch cost and paging efficiency.

A weak Reader can choke **remote chunking** at the manager. Adding downstream processing workers does not help if the manager cannot supply enough items.

### 5.2. When the Processor Is Slow

Observe:

- Per-thread CPU, allocation rate, and GC pressure.
- Computation time versus time spent waiting on DB/API lookups.
- Outlier records that are unusually expensive; cache hit/miss ratios.
- Whether data partitioning sends all “heavy” items to a single worker.

If CPU computation is independent and spare cores are available, multi-threaded processing or partitioning may fit well. However, if the Processor holds shared state or calls a rate-limited service, increasing concurrency requires verifying thread safety and quotas.

### 5.3. When the Writer/Commit Is Slow

Observe:

- `write()` duration, number of SQL statements, batch size, and transaction/commit duration.
- Lock waits, deadlocks, index updates, WAL/redo logs, IOPS, and replication lag.
- Active/pending connection pool counts and connection borrow times.
- Retries/rollbacks rising due to write contention.

Adding threads can increase contention on the Writer. First inspect batching, SQL, transaction boundaries, and database write capacity.

### 5.4. When Steps Depend on Each Other

A job with steps A → B → C has a total duration roughly equal to the sum of its sequential segments (plus overhead). **Parallel steps** can only be used when steps genuinely have no data or result dependencies on each other. The baseline must capture per-step timings—not just total job duration—to assess opportunities for splitting flows.

## 6. Measuring Infrastructure Alongside Batch Metrics

**Measuring StepExecution alone is not enough.** A slow step can stem from either CPU or DB; you must correlate observability sources at the same timestamps.

| Layer | Metrics to Collect | Question to Answer |
| --- | --- | --- |
| JVM | CPU, heap used/max, allocation, GC pauses, live threads | Are we starved of CPU/RAM or hitting long pauses? |
| TaskExecutor | Active threads, queue depth, rejected tasks, wait time | How many workers are actually doing work? |
| DataSource pool | Active, idle, pending, acquire/hold time, timeouts | Are workers waiting on connections? |
| Database | Query latency/P95, active sessions, lock waits, IOPS, CPU, transaction duration | Is the DB the actual bottleneck? |
| Filesystem | Read/write bandwidth, latency, I/O errors | Are file reads meeting required speed? |
| Network/API | Request rate, latency, timeouts, 429/5xx, quotas | Are we throttled upstream or downstream? |
| Broker (if used) | Queue depth, oldest message age, in-flight, redeliveries, DLQ | Are remote workers receiving and finishing on time? |
| OS/container | CPU throttling, memory limits, restarts, disk saturation | Is low throughput caused by container limits? |

**Timestamp synchronization** is critical: if job throughput drops at 02:14 and DB lock waits spike at 02:14, you can form a correlated hypothesis. A single 3-hour average CPU snapshot will hide bottlenecks lasting a few minutes.

### 6.1. Spring Batch Observability by Version

Spring Batch provides `JobRepository` metadata and built-in metrics/observation integration with Micrometer when properly configured. However, metric/tag names and configuration mechanisms can differ across **Spring Batch 4/5/6**; check versioned documentation and verify emitted metrics in practice before building dashboards.

You can combine:

- `JobRepository` / `JobExplorer` to inspect execution statuses and counters.
- Micrometer timers/observations for reader, processor, writer, and step invocation durations.
- HikariCP metrics for the JDBC pool when using Hikari.
- JVM/process/container metrics via Micrometer, JMX, or your monitoring platform.
- Traces/logs carrying the same execution ID to correlate jobs, partitions, and downstream calls.

Do not enable per-item logging during multi-million-item measurements if log I/O itself becomes a bottleneck. Use aggregated metrics over intervals (e.g., 10–30 seconds) and sampling when tracing specific items.

### 6.2. Sample StepExecution Summary Logger

For **Spring Batch 5.x**, you can use a listener that logs summary metrics when a step finishes:

~~~java
import java.time.Duration;
import java.time.LocalDateTime;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class BaselineStepListener implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(BaselineStepListener.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        LocalDateTime start = step.getStartTime();
        LocalDateTime end = step.getEndTime();
        double seconds = start != null && end != null
                ? Math.max(0.001, Duration.between(start, end).toMillis() / 1000.0)
                : Double.NaN;

        long reads = step.getReadCount();
        long writes = step.getWriteCount();
        double readPerSecond = reads / seconds;

        log.info("baseline step={} executionId={} status={} " +
                 "durationSec={} read={} write={} filter={} " +
                 "skip={} commit={} rollback={} readPerSec={}",
                step.getStepName(),
                step.getId(),
                step.getStatus(),
                seconds,
                reads,
                writes,
                step.getFilterCount(),
                step.getSkipCount(),
                step.getCommitCount(),
                step.getRollbackCount(),
                readPerSecond);

        return null; // Preserve the step's ExitStatus.
    }
}
~~~

The code above is an **instrumentation sample for the Batch 5.x API**; Spring Batch 6 changes package/domain APIs, so adjust imports and verify method signatures against the version-specific Javadoc. The listener must be **registered on the step**; merely declaring a bean does not ensure every step uses it. Do not issue external queries or slow API calls inside the end-of-step listener if you want measurements to accurately reflect Batch work.

**Limitations of this example:** calculating `readPerSec` from read count and total step duration shows average throughput, not Reader latency or DB wait time. Furthermore, timers derived from metadata timestamps have coarse granularity and are unsuitable for microsecond-level method timing; use Micrometer timers or an appropriate profiler when fine-grained detail is needed.

## 7. Capturing Baselines by Phase and Over Time

A two-hour job does not always sustain uniform throughput. It may accelerate after warm-up and then drop sharply when DB lock contention, GC, or queue backlogs emerge.

Break execution time into phases:

1. **Startup:** Spring context initialization if inside the batch window, DB connections, and source preparation.
2. **Warm-up:** JIT/cache/connection pool stabilization.
3. **Steady state:** relatively stable throughput and resource usage over the measurement interval.
4. **Tail:** remaining partitions, expensive records, flush/batch writes, and final checkpoints.
5. **Finalization:** reconciliation, report generation, resource cleanup, and completion status.

Measure **total job elapsed time** to verify SLO compliance, while also inspecting interval throughput to explain variations. Do not pick the most impressive steady-state interval as representative of the entire job.

### 7.1. Example of Measuring in 15-Minute Intervals

| Interval | Input items/sec | Pool pending | DB lock wait | Notes |
| --- | ---: | --- | --- | --- |
| 00–15 min | 550 | Low | Low | Initialization / cold cache |
| 15–30 min | 730 | Low | Low | Near steady state |
| 30–45 min | 720 | Low | Low | Stable |
| 45–60 min | 470 | High | High | Competing workload or contention |
| 60–75 min | 700 | Low | Low | Recovered after bottleneck period |

These are **illustrative figures**, not causal conclusions. You must correlate commit/rollback counts, DB load, and system events at the moment throughput dropped.

### 7.2. Percentiles and Variance

Averages help estimate long-term capacity, but they hide tail latency. A downstream API averaging 50 ms with a P99 of 5 seconds can tie up connections or threads in bursts.

Record:

- Median (P50), P95/P99 of SQL queries, API calls, connection acquisition times, and chunks if properly collected histograms are available.
- Timeout, retry, and rollback counts within the measurement interval.
- Size/complexity of the slowest partition.
- Variance across multiple full job runs.

Do not infer reliable P95/P99 figures from a handful of samples or histograms with too few observations.

## 8. Complete Baseline Example and Next-Step Decision

Suppose a job ingests **6,000,000 transactions** with one sequential chunk-oriented step. The window is 90 minutes, and the target with 20% headroom is 72 minutes. Three runs using the same dataset and configuration produce these numbers:

| Run | Elapsed | Throughput \(\approx N/T\) | Reconciliation | Outcome |
| --- | ---: | ---: | --- | --- |
| B-01 | 148 min | 676 items/sec | All 6M unique keys | COMPLETED |
| B-02 | 151 min | 662 items/sec | All 6M unique keys | COMPLETED |
| B-03 | 155 min | 645 items/sec | All 6M unique keys | COMPLETED |

These are **hypothetical figures to illustrate analysis**, not a Spring Batch benchmark.

- **Median elapsed:** 151 minutes.
- **Median throughput:** about 662 items/sec.
- **Minimum required for the 90-minute window:** about 1,111 items/sec.
- **Target with 20% time headroom:** about 1,389 items/sec.
- **Improvement factor needed over baseline median:** about \(1389/662 \approx 2.10\)x.

We have a **real capacity problem**, though we do not yet know whether adding workers is the right solution.

### 8.1. Cross-Referencing Metrics to Form Hypotheses

Suppose the three runs show:

| Observation | Possible Explanation | Next Verification |
| --- | --- | --- |
| Reader takes ~14/151 min, Processor CPU low | Reading is not the main bottleneck | Check query/fetch to be sure |
| Writer + commit take ~110/151 min | Writing may be limiting throughput | SQL batching, DB locks, IOPS, indexes |
| DB lock waits rise near the end | Contention with another job | Compare job schedules and DB activity |
| Pool has many idle connections | No evidence that the pool is the primary limit | Monitor active/pending when throughput drops |
| Zero skips, few rollbacks, full reconciliation | Baseline is correct | Keep this criterion in all subsequent experiments |

If the Writer is the bottleneck, **optimize write statements and transactions first**, or adjust DB workload scheduling. Increasing threads within one step can increase lock contention. Only after confirming the DB still has headroom should you test suitable partitioning or parallelism.

### 8.2. Designing Single-Factor Experiments

A hypothetical matrix:

| Experiment | Change | Elapsed | Interpretation |
| --- | --- | ---: | --- |
| B-02 | Baseline: one worker, current writer | 151 min | Comparison benchmark |
| E-01 | Optimize batch writes, keep one worker | 112 min | Reduced write cost |
| E-02 | Keep optimized writes; local partitioning 2 workers | 78 min | Beneficial concurrency gain |
| E-03 | Keep optimized writes; 4 workers | 68 min | Meets 72-minute target |
| E-04 | Keep optimized writes; 8 workers | 72 min | Resource saturation / contention |

**Note:** E-02 and E-03 can serve as follow-up measurements after E-01 is complete; illustrative results alone cannot establish causality if test conditions changed. When duration increases at 8 workers, inspect DB lock waits, connection pools, CPU throttling, and partition distribution before tuning further.

A change is only considered successful if **reconciliation is accurate, retry/restartability is not degraded, and resource usage fits the budget**, not merely because it ran a few minutes faster.

## 9. Baselines Across Scaling Architectures

Not every model shares the same unit of work. When trying a new architecture, keep the **same business objective** while measuring architecture-specific limits.

| Model | Additional Metrics to Measure | Easily Hidden Bottlenecks |
| --- | --- | --- |
| **Multi-threaded step** | Executor active/queue, Reader/Processor/Writer thread safety, concurrent chunks in flight | Shared state, synchronized Reader blocking, DB pool exhaustion |
| **Parallel steps** | Per-flow timeline, data dependencies, concurrent step count | Shared DB contention, one long flow dominating total time |
| **Local partitioning** | Created/active partition count, skew, slowest partition time, grid size, and executor concurrency | One oversized partition, hot-key queries |
| **Remote partitioning** | Worker/pod throughput, request/reply latency, JobRepository load, queue depth | Metadata DB, data skew, dead workers, or missing slots |
| **Remote chunking** | Manager read throughput, in-flight chunk count, broker latency, worker process/write throughput | Manager Reader, large payloads, slow replies, broker |
| **Concurrent job launches** | JobExecutor/scheduler, shared pools, combined DB and I/O quotas across jobs | Individual jobs look fine but combined load exceeds capacity |

**Version caution:** from Spring Batch 5.x to 6.x, APIs and certain chunk/concurrency semantics may differ. When comparing baselines across versions, record exact versions and confirm where reading, processing, writing, and transactions occur. Identical `taskExecutor(...)` calls in two versions do not guarantee identical execution topology.

### 9.1. Partition Skew

Suppose 8 partitions are split by ID range with these estimated durations:

~~~text
p0  ███          8 min
p1  ████        10 min
p2  ███          9 min
p3  ███████████ 29 min
p4  ████        11 min
p5  ███          9 min
p6  ████        10 min
p7  ███          8 min
~~~

Even if all 8 partitions run concurrently, processing elapsed time still has to wait at least around 29 minutes for `p3` (excluding coordination and transactions). **Average per-worker throughput** may look high while the whole job is delayed by the last partition.

Partition baselines must record **item count, data size, duration, and retry count per partition**. You may need to change key/range splitting or rebalance the workload instead of adding threads.

### 9.2. Shared Database Bottlenecks When Scaling Workers

When scaling from 4 to 8 workers, total maximum connections across JVMs/replicas may rise too. Measure:

\[
\text{Total pool limit to DB}=\sum_{i=1}^{R}\text{maxPoolSize}_i
\]

The combined limit must stay within the DB's connection budget after subtracting other services and headroom. However, **the DB can saturate CPU, locks, or I/O before hitting max connections**. Do not use connection count as the sole proxy for database capacity.

## 10. Correctness and Restartability Must Be Part of the Baseline

Spring Batch provides metadata management, checkpointing, and transactions, but concurrency and distribution impose extra requirements:

- **Input/output reconciliation:** unique business key counts, monetary totals, checksums, or business aggregates; also inspect missing, duplicate, filtered, and skipped records.
- **Idempotency:** test reprocessing the same item/chunk/partition; the writer must not produce erroneous duplicate effects.
- **Retry:** measure counts, error types, and time incurred; distinguish in-step retries, broker retries, and full job restarts.
- **Restart:** simulate failure after several chunks commit, then rerun with the exact same `JobParameters` and snapshot data.
- **Concurrency safety:** verify Readers/Writers for shared state, mandatory ordering, multi-threaded transactions, and partition boundaries.
- **External systems:** API requests, messages/events, or emails may not roll back with a JDBC transaction; use idempotency keys, outbox patterns, or appropriate reconciliation mechanisms.

### 10.1. Baseline for Retry/Restart

A production baseline should include **controlled failure tests**, for example:

1. Run the job until roughly one-third of the work completes.
2. Inject a temporary Worker/DB failure in an isolated test environment.
3. Record failure detection time, `StepExecution` status, committed chunks, and in-flight messages if any.
4. Restore the service and restart the exact `JobInstance` per runbook procedure.
5. Reconcile data, check duplicate side effects, and measure remaining execution time.

When increasing concurrency, the recovery baseline reveals whether a “faster” configuration causes excessive restart times or replay volumes.

**Do not assume exactly-once:** a worker may commit data and lose connectivity before the manager receives acknowledgment. Distributed systems need explicit replay-handling policies.

## 11. How to Document a Comparable Baseline Sheet

Every measurement should produce a record with full context. Example:

~~~yaml
experiment:
  id: baseline-2026-11-26-a
  goal: "6,000,000 transactions in at most 90 minutes"
  dataset_id: "snapshot-transactions-6m-v1"
  output_validation: "6,000,000 unique business keys, reconciled monetary total"
application:
  spring_batch_version: "Record actual version"
  spring_boot_version: "Record actual version"
  jdk_version: "Record actual version"
  commit: "Record actual commit"
execution:
  topology: "single-jvm, one chunk-oriented step"
  active_worker_limit: 1
  chunk_size: 500
  partitions: 1
  replicas: 1
  datasource_pool_max: 12
environment:
  cpu_limit: "Record actual CPU and quota"
  memory_limit: "Record actual RAM/heap"
  database: "Record DB type, configuration, and background load"
measurement:
  starts_at: "Job launch accepted"
  ends_at: "Job completed and reconciliation finished"
  runs: 3
  sampling_interval_seconds: 15
  record_cold_and_warm: true
metrics:
  job_elapsed_seconds: "Collect actual value after each run"
  read_count: "Collect from StepExecution"
  write_count: "Collect from StepExecution"
  skip_count: "Collect from StepExecution"
  rollback_count: "Collect from StepExecution"
  throughput_items_per_second: "Calculate using identical denominator"
  cpu_peak: "Collect"
  db_lock_wait: "Collect"
  connection_pool_pending: "Collect"
~~~

The values in the example are a **template**; never treat placeholder strings like `"Record actual version"` as measured data. If there are multiple steps, DataSources, or workers, record metrics **per entity** and aggregate accurately at the job level.

At minimum, a result record should include: **run ID, dataset, version/commit, configuration, job status, elapsed time, counts, throughput, reconciliation discrepancies, resource usage, and observations**. You can attach dashboard links, profiler snapshots, and traces keyed by `jobExecutionId`.

## 12. Practical Workflow from Baseline to Optimization Decision

~~~mermaid
flowchart TD
    A["Define batch window, volume, and correctness criteria"] --> B["Lock dataset, build, and infrastructure"]
    B --> C["Run baseline multiple times"]
    C --> D["Collect Job/Step + JVM/DB/broker metrics"]
    D --> E{"Data discrepancies or execution errors?"}
    E -->|Yes| F["Fix correctness, retry/restart, then re-measure"]
    E -->|No| G["Identify bottleneck from metrics"]
    G --> H["Propose a single change with a clear hypothesis"]
    H --> I["Run experiment under identical conditions"]
    I --> J{"Improved throughput while still correct?"}
    J -->|No| K["Keep baseline, analyze metrics"]
    J -->|Yes| L["Record new baseline and run failure tests"]
    K --> G
    F --> C
~~~

### Step 1 — Define the Measurement Question

For example: “Why does the reconciliation job exceed 90 minutes?” or “Is the DB Writer or the CPU Processor the bottleneck when scaling workers from 2 to 4?” Specific questions determine which metrics to collect.

### Step 2 — Run at Least Several Representative Executions

Whenever feasible, measure **at least three runs** under identical conditions to observe median and variance. For very long workloads, explicitly note the limitation if only one run is feasible, and avoid definitive conclusions from a single sample.

### Step 3 — Verify Correctness Before Performance

If a run finishes `COMPLETED` yet reconciliation shows missing records, exclude it from “valid throughput” comparisons. A job that writes fewer items can exhibit an artificially short elapsed time.

### Step 4 — Form a Falsifiable Hypothesis

For example: “Write time accounts for 70% of elapsed time and the DB is not saturated; switching the writer from single-row inserts to JDBC batching will reduce round trips and shorten elapsed time without altering output data.”

A good hypothesis predicts **which metrics must change**. If round trips decrease but elapsed time does not, investigate transactions, locks, or other work rather than declaring success.

### Step 5 — Test One Variable and Compare Against the Baseline

Keep workload and conditions equivalent; adjust one controllable factor such as chunk size, batching, executor concurrency, partition strategy, or pool size. Then:

- Compute elapsed time, throughput, speedup, and variance.
- Inspect CPU, DB waits, pool pending counts, and worker cost.
- Reconcile output data and test relevant failure/restart scenarios.
- Record the new configuration if results are genuinely better and stable.

Optimizing one component can shift the bottleneck to another. **Baselines should be re-measured** after every significant architectural change.

## 13. Common Mistakes That Invalidate a Baseline

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring on thousands of items and extrapolating to millions | Startup/cache overhead masks steady-state behavior | Use a dataset with near-production scale and distribution |
| Skipping output reconciliation | Job appears fast by dropping/filtering/skipping records | Verify business keys, checksums, and business totals |
| Relying on a single run | Variance or transient background load goes unnoticed | Repeat multiple runs and record conditions |
| Changing multiple variables at once | Cannot tell which change had the effect | Control one variable whenever possible |
| Running run #2 on a DB still containing run #1's output | SQL insert/update paths, indexes, and locks differ | Restore data or use an equivalent environment/namespace |
| Using full-day average CPU | Hides bottlenecks occurring during the job window | Align metrics with `JobExecution` and measurement intervals |
| Summing multi-thread durations and calling it elapsed time | Can exceed wall-clock time | Distinguish cumulative timer totals from end-to-end duration |
| Checking `readCount` while ignoring skips/filters | Misjudges successful processing rate | Collect all counters and reconciliation metrics |
| Collapsing all partitions into one average | Misses a straggler tail partition | Check max/P95 partition duration and item distribution |
| Adding workers without accounting for all pools/replicas | DB overloads and the job slows down | Measure DB quotas cluster-wide |
| Testing only the happy path | Restart safety remains unknown | Test failure/replay across commit boundaries |
| Assuming metric/tag names from another version | Dashboards miss data or mislead | Verify actual APIs and metrics for your version |

## 14. Baseline Checklist Before Scaling

- [ ] Clear **target workload**, batch window, and throughput target.
- [ ] Defined **dataset ID**, size, distribution, and output reset plan.
- [ ] Recorded Spring Batch/Boot/JDK versions, commit, schema, and job/step configuration.
- [ ] Recorded worker/partition/executor concurrency, chunk size, and transaction policy.
- [ ] Recorded CPU, RAM, DataSource pool limits, DB connection/API quotas, and background load.
- [ ] Captured **JobExecution** and **StepExecution** durations plus read/write/filter/skip/commit/rollback counts.
- [ ] Captured JVM, DB, pool, OS metrics, and broker metrics if using distributed processing.
- [ ] Captured Reader/Processor/Writer timings or another reliable method to identify bottlenecks.
- [ ] Executed **multiple runs** when feasible to understand median and variance.
- [ ] Reconciled output data and distinguished true success from merely finishing the job.
- [ ] Recorded failure timing, retries, restarts, and post-commit side effects if applicable.
- [ ] Formulated an evidence-based optimization hypothesis along with post-change evaluation criteria.

## 15. Key Takeaways

**Measuring a baseline before optimizing** means establishing a starting point that is **measurable**, **repeatable**, and **data-accurate**. A solid Spring Batch baseline combines **Job/StepExecution** metrics, end-to-end throughput, per-stage latencies, JVM/DB/connection-pool telemetry, and system load conditions.

Once you know which work consumes time and which resource caps throughput, choosing **SQL/chunk-size tuning**, **multi-threaded steps**, **parallel steps**, **local/remote partitioning**, or **remote chunking** becomes evidence-based. Post-change results must be measured under **the same workload, the same KPI definitions, and the same reconciliation/restart criteria**, rather than merely comparing thread counts or minutes across non-equivalent runs.
