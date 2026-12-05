# Baseline Measured Before Scaling — Spring Batch Production Checklist

## 1. Why Must You Establish a Baseline Before Scaling?

A **baseline** is a repeatable set of measurements for a job under its current configuration, running against a clearly described workload and environment. It serves as the reference point to determine where the job is slow, whether scaling is actually needed, and how much a scaling change genuinely improves performance. If you only look at the final runtime without knowing the data volume, database state, retry count, or background load, a faster run does not necessarily mean a better architecture.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, we learn to scale Spring Batch using **multi-threaded steps, parallel steps, partitioning, remote chunking, and remote partitioning**. Each model consumes resources differently. Measuring a baseline before choosing a model helps avoid adding workers when the real bottleneck is a slow SQL query, an exhausted connection pool, or a write-rate limit on the target system.

For example, suppose a job processes 3 million transactions in 40 minutes, while the business requirement is to finish within 25 minutes. The first instinct might be to add eight workers, but if 70% of the job time is spent in database queries and the database is already near its I/O limit, adding workers can easily make queries even slower. A baseline must answer **what is slow, how slow it is, on which resource, and how success will be measured when changes are made**.

> **Pre-scaling acceptance condition:** You have a baseline result tied to an application version, workload, concurrency configuration, start/end timestamps, record counts, error metrics, and infrastructure resources; it can be re-run, reconciled for correctness, and fairly compared against a scaling approach.

## 2. Distinguishing Baseline, Benchmark, and SLA/SLO

| Concept | Meaning | Example |
| --- | --- | --- |
| **Baseline** | Measurement result of the current configuration under defined test conditions. | 3,000,000 transactions, 1 worker, median runtime 2,410 seconds. |
| **Benchmark** | Process/experiment used to compare configurations using the same measurement rules. | Comparing 1/2/4/8 workers on the same input dataset and resource limits. |
| **SLA** | Service commitment to consumers/customers, usually tied to a deadline and consequences if violated. | The output file must be ready before 06:00. |
| **SLO** | Operational target that can be measured and managed internally. | At least 99% of weekday runs complete within 25 minutes. |
| **Guardrail** | Condition that must not be violated while optimizing performance. | DB CPU stays below the agreed threshold, no duplicate data is produced, error rate does not increase. |

When measuring, record **queue/wait time before the job starts** separately from **JobExecution runtime**. For a scheduled batch job with a deadline, both can matter, because optimizing step execution alone will not fix a scheduler that triggers the job too late.

Core metrics:

```text
Job duration (seconds) = end time - start time

Job throughput (items/second) =
    number of input items successfully processed per business definition / measurement duration (seconds)

Speedup(N) = T_baseline / T_N

Parallel efficiency(N) = Speedup(N) / N

Error rate = number of failed records per definition / total number of records attempted

SLA headroom = allowed deadline - actual completion time
```

**Choose one consistent denominator.** `readCount`, `processSkipCount`, `writeCount`, and the number of output rows are not always equal: a processor may return `null` to filter an item, and a writer may aggregate multiple source records into a single output. Clearly state whether throughput is calculated by **source records read**, **valid records processed**, or **business outputs produced**. Do not reuse the same "throughput" label for different quantities.

## 3. Locking Down Experimental Conditions So Baselines Remain Comparable

Before running measurements, document the factors that affect performance.

| Condition Group | Must Be Recorded | What Confusion Occurs If Omitted? |
| --- | --- | --- |
| Software | Git commit/build ID, Java/Spring Batch/Spring Boot versions, JVM flags, JDBC driver version. | Code or runtime changes are mistaken for scaling gains. |
| Workload | Record count, data time range, distribution across partitions/keys, payload size, error/filter item ratio, data skew. | A new run looks faster simply because there is less or simpler data. |
| Job | Job name/JobInstance, input parameters, chunk size, page/fetch size, retry/skip/backoff, transaction isolation. | Changes in scope or processing semantics make runtimes incomparable. |
| Concurrency | Thread pool, `gridSize`, number of worker replicas, listener consumers, queue prefetch. | You do not know how much parallel capacity was actually used. |
| Database | DB type/version, indexes, statistics, table size, connection pool, replication, warm/cold cache state. | Different query plans or a busy DB skew the results. |
| Infrastructure | CPU/memory limits, disk/IOPS, network, broker, autoscaling, co-located workloads. | The experiment lacks resources or gets different resource priority. |
| Dependent Systems | External service rate limits, API response time, network latency, cache state. | Downstream bottlenecks are wrongly blamed on Spring Batch. |
| Measurement Method | Clocks, dashboards, sampling interval, warm-up period, completion verification method. | Misaligned time windows or missed errors during comparison. |

If the job writes data, each benchmark run should **restore the staging dataset or use isolated run IDs and outputs**; never blindly re-run against production if business side effects could be duplicated. When working with production data, prefer observing existing scheduled runs and designing controlled tests in accordance with operational policy.

### Rules for a Trustworthy Baseline

1. **Keep the workload representative:** include small/large records, bad records, large/small partitions, API calls, and peak-season data if applicable.
2. **Use the current configuration as the control:** state clearly whether the job runs with a single worker or already uses parallelism; "before scaling" does not automatically mean single-threaded.
3. **Separate warm-up:** JVM JIT, connection pools, and DB caches can behave differently between the first run and subsequent runs. Also record cold-start performance when cold-start is part of the SLA.
4. **Run enough repetitions to see variance:** e.g., 3–5 runs on a reproducible workload, or multiple actual scheduled runs. The median reduces outlier distortion; p95/p99 of **per-job** runtime requires more observations to be meaningful.
5. **Record background load:** especially when the DB, broker, and APIs are shared with other services.
6. **Reconcile correctness:** higher throughput with lost or duplicated items does not meet requirements.

## 4. What to Measure, and Where?

### 4.1. Spring Batch Job and Step Layer

`JobRepository` stores metadata for `JobExecution` and `StepExecution`. This data is useful for a baseline, but it must be combined with resource metrics because a slow step may simply be waiting on the DB, broker, network, or downstream services.

| Metric | Available Measurement Source | Question to Answer |
| --- | --- | --- |
| Job start/end/duration, exit status | `JobExecution`, scheduler, logs | Does the job meet its SLA? Was there wait time before starting? |
| Step duration and time breakdown | `StepExecution`, timers/observations, logs | Which step takes the most time? |
| `readCount`, `writeCount` | `StepExecution` | How many items were read/written according to Spring Batch counters? |
| `filterCount`, skip counts | `StepExecution` | Do filtered/skipped items match policy expectations? |
| `commitCount`, `rollbackCount` | `StepExecution` | Are transactions rolling back or committing too frequently? |
| Errors, retries, timeouts | Listeners, structured logs, client/DB metrics | Do failures happen during reading, processing, writing, or external dependencies? |
| Chunk/item latency p50/p95/p99 | Chunk/item timers via Micrometer or suitable instrumentation | Which stage has the highest latency? |
| Completed/failed partitions, runtime distribution | Metadata per worker `StepExecution` | Is one slow partition making the entire job wait? |

**Note on interpreting counters:** `readCount` is not necessarily the total rows fetched by the SQL driver; `writeCount` is not always the actual number of DB rows modified; `commitCount` does not always equal a simple count of successful data chunks because of transaction/metadata/reader specifics. Retries can invoke the processor or writer multiple times without corresponding to the same number of successful items.

In applications with Micrometer/Spring Boot Actuator, some built-in Spring Batch metrics can be observed; **metric names, tags, and auto-instrumentation coverage depend on the Spring Batch version, Spring Boot version, and configuration**. Check which metrics your registry actually exports. If per-stage read/write timings are missing, add a listener or controlled instrumentation; do not conclude "processing is slow" solely from total step duration.

### 4.2. JVM, Operating System, and Containers

| Metric | Signals to Watch | Impact on Decisions |
| --- | --- | --- |
| CPU usage/throttling | Sustained high CPU or container CPU throttling. | The processor may need more cores/workers or reduced contention. |
| Heap, allocation rate, GC pauses | Growing heap, long pauses, OOM, excessive allocation rate. | Chunk/page size is too large or buffering is excessive; adding threads may worsen it. |
| Runnable/blocking threads | Many BLOCKED/WAITING threads, growing executor queues. | Locks, thread starvation, or downstream resources are the bottleneck. |
| Disk/network I/O | Bandwidth near limits, rising latency. | Increasing parallel reads may only increase contention. |
| File descriptors / sockets / connections | Approaching caps or leaking over time. | Fix leaks and pool limits before scaling. |

Resource usage metrics must align with the **job execution window**. Averaging CPU over a full day can hide a 15-minute spike that causes the job to miss its deadline.

### 4.3. Source and Target Databases

- **Query latency p50/p95/p99**, queries/second, rows scanned vs. rows returned, execution plans, and index usage.
- **Connection pool:** active/idle/pending connections, connection wait time, timeouts, and global database connection limits.
- **DB CPU, IOPS, disk latency, memory/cache hit ratio**, lock waits, deadlocks, slow queries, log/WAL pressure, and replica lag if reading from a replica.
- **Read throughput/Write throughput** at the DB; separate source and target DB metrics if they are different databases.
- **Transaction duration/rollbacks** when increasing `chunkSize` or worker count, since larger batches tend to hold locks longer.

Compare query plans and execution times of a representative query before attempting parallel reads. Running a full table scan eight times concurrently can impose far heavier load than optimizing indexes or key-range queries first.

### 4.4. Broker and Remote Workers for Distributed Jobs

For **remote chunking** or **remote partitioning**, the baseline must also include:

- Queue depth, oldest message age, request publish/consume rate, reply rate, and reply lag.
- Message redeliveries, dead-letter messages, ack timeouts, and correlation errors.
- Active worker count, per-worker concurrency, busy/idle time, and skew across workers.
- Round-trip time manager → broker → worker → broker → manager, when measurable.
- Network throughput, message payload size, serialization/deserialization latency, and broker limits.

Measuring only the manager's CPU and claiming the job "uses little CPU" misses the computation happening on workers. In remote chunking, the manager still performs the source read; if the reader is the bottleneck, adding remote workers will not remove that ceiling.

## 5. One Way to Instrument Spring Batch for Baseline Capture

The example below uses the `StepExecutionListener` API common in **Spring Batch 5.x**, logging a summary when the step finishes. Duration is measured with `System.nanoTime()` within the same process to avoid timezone or wall-clock drift; a listener shared across multiple partitions protects start timestamps with a `ConcurrentHashMap`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public class BaselineStepListener implements StepExecutionListener {
    private static final Logger log =
            LoggerFactory.getLogger(BaselineStepListener.class);

    private final ConcurrentMap<Long, Long> startedNanos =
            new ConcurrentHashMap<>();

    @Override
    public void beforeStep(StepExecution execution) {
        if (execution.getId() != null) {
            startedNanos.put(execution.getId(), System.nanoTime());
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        Long started = execution.getId() == null
                ? null
                : startedNanos.remove(execution.getId());

        double elapsedSeconds = started == null
                ? Double.NaN
                : (System.nanoTime() - started) / 1_000_000_000.0;

        double readRate = elapsedSeconds > 0
                ? execution.getReadCount() / elapsedSeconds
                : Double.NaN;

        log.info(
            "baseline jobExecutionId={} stepExecutionId={} step={} " +
            "status={} read={} write={} filter={} " +
            "readSkip={} processSkip={} writeSkip={} " +
            "commit={} rollback={} elapsedSeconds={} readPerSecond={}",
            execution.getJobExecution().getId(),
            execution.getId(),
            execution.getStepName(),
            execution.getStatus(),
            execution.getReadCount(),
            execution.getWriteCount(),
            execution.getFilterCount(),
            execution.getReadSkipCount(),
            execution.getProcessSkipCount(),
            execution.getWriteSkipCount(),
            execution.getCommitCount(),
            execution.getRollbackCount(),
            elapsedSeconds,
            readRate
        );

        return null; // Do not change the step's ExitStatus.
    }
}
```

Register the listener on the worker step (e.g., `new StepBuilder(...).<Input,Output>chunk(...).reader(...).writer(...).listener(baselineStepListener).build()`). In local partitioning, each child `StepExecution` has its own ID and counters; in remote chunking, observe both the manager and workers rather than assuming a manager listener reflects all remote execution time.

Limitations of this example:

- `elapsedSeconds` measures the interval from `beforeStep` to `afterStep`; it excludes scheduler wait time and application startup, and may differ from the step duration persisted in the repository.
- `readPerSecond` divides `readCount` by step runtime, which is an **aggregate rate**. It does not isolate SQL execution time or post-filter business throughput.
- `System.nanoTime()` is only comparable within the same JVM. Do not subtract a manager's `nanoTime` from a worker's `nanoTime` on another machine.
- Add timers for read/process/write, queries, and APIs to uncover deeper bottlenecks. For tagged metrics, avoid using `jobExecutionId` or record IDs as **metric labels** with unbounded cardinality; keep detailed IDs in logs or traces.

If your framework version already provides equivalent metrics via Micrometer, prefer leveraging them and only instrument what is genuinely missing to avoid duplicate recording and extra overhead.

## 6. Reproducible Baseline Measurement Process

```mermaid
flowchart TD
    A["Lock SLA/SLO, output, and guardrails"] --> B["Fix input, config, and build ID"]
    B --> C["Enable logs/metrics/job metadata + DB/APM"]
    C --> D["Run representative workload under controlled conditions"]
    D --> E["Reconcile output, record status and errors"]
    E --> F["Repeat runs, record median and variance"]
    F --> G{"Bottleneck and limits identified?"}
    G -->|No| H["Add tracing/EXPLAIN and re-measure"]
    H --> C
    G -->|Yes| I["Save baseline, scaling hypothesis, and comparison criteria"]
```

**Step 1 — Lock targets:** record the wall-clock SLA, e.g., "starts after 02:00 and file completes before 03:00"; define output volume and correctness checks. Also lock safety guardrails for DB CPU/IO, replica lag, queue backlog, error rates, and API quotas.

**Step 2 — Record data/configuration:** use an input snapshot or reproducible fixture set. Capture chunk/page/fetch settings, thread/partition/replica counts, DB pool settings, application version, SQL plans, and item counts by category. If measuring directly in production, document variables that cannot be held constant, such as background load.

**Step 3 — Set up observability:** Job/Step metadata, structured logs, JVM/host metrics, connection pools, DB slow queries, broker/worker metrics if applicable, and timestamps in a consistent timezone. Choose a sampling interval small enough to catch peaks without letting monitoring itself become a significant load source.

**Step 4 — Run the baseline:** keep the current configuration. Record total duration, counters, and latency distributions per stage; observe resource trends over time rather than taking a single snapshot after job completion.

**Step 5 — Reconcile results:** compare expected/read/written/filtered/skipped item counts; check for duplicate keys and validate business outputs. Save failure and skip reasons—do not treat `"COMPLETED"` alone as proof of data accuracy.

**Step 6 — Repeat and store evidence:** log each run as one row, marking cold vs. warm runs. Report the median and range of variation; use p95/p99 for item/chunk latency when sample size is sufficient. Attach dashboards, logs, commit hashes, and input metadata to the experiment record.

**Step 7 — Make a decision:** test only one primary change per iteration (e.g., increase threads, then tune `chunkSize`), compare against the same baseline, and check guardrails. If queries, worker count, and pool sizes are changed simultaneously, it becomes very hard to tell which factor helped or hurt.

## 7. Example Baseline Data Analysis

Suppose a job reads and writes **3,000,000 items** with one worker using the same build, snapshot dataset, and infrastructure. Three runs produce the following hypothetical results:

| Run | Duration (seconds) | Throughput by readCount | Read/Write | Status |
| --- | ---: | ---: | --- | --- |
| 1 | 2,420 | ~1,240 items/s | 3,000,000 / 3,000,000 | COMPLETED |
| 2 | 2,390 | ~1,255 items/s | 3,000,000 / 3,000,000 | COMPLETED |
| 3 | 2,410 | ~1,245 items/s | 3,000,000 / 3,000,000 | COMPLETED |

The median runtime is **2,410 seconds (40 minutes 10 seconds)**; throughput at the median is roughly **1,245 items/second**. The goal is to finish within **25 minutes (1,500 seconds)**, which requires at least **2,000 items/second**—about **1.61x** the baseline speed assuming constant input volume and no new overhead.

Suppose the dashboard also shows:

- JVM CPU is only 35–45%, with low GC pauses.
- The source DB uses heavy I/O, and some read queries show sharp p95 spikes under load.
- The connection pool occasionally waits for connections; the writer rarely waits.
- Early in the job, database queries respond quickly; toward the end, a deep-OFFSET pagination query gets progressively slower.

A **testable hypothesis** here is that query/pagination and DB I/O are limiting the read phase. Simply adding threads is not the right first move: run `EXPLAIN`, inspect indexes, sort keys, and pagination strategy, and measure query time separately. If the DB has sufficient headroom after query optimization, partitioning can then be tested so multiple readers scan disjoint ranges.

Conversely, if the database has spare capacity while the processor saturates a single CPU core, consider a multi-threaded step, parallel steps, or distributed processing depending on data independence. **A single metric does not prove root cause**: low CPU can also result from locks, I/O waits, rate limits, or waiting threads.

### Setting Expectations with a Simple Model

If a genuinely non-parallelizable portion takes fraction `s` of total time, Amdahl's Law gives the theoretical upper bound:

```text
Max speedup with N workers = 1 / (s + (1 - s) / N)

Example: s = 0.35, N = 4
Max speedup = 1 / (0.35 + 0.65 / 4) ≈ 1.95
Approximate best time = 2,410 / 1.95 ≈ 1,235 seconds
```

This is an illustrative example assuming the parallel portion distributes evenly with zero extra overhead. In practice, brokers, database contention, connections, locks, and partition skew can yield smaller gains. Do not infer `s` directly from raw SQL/processor time shares without checking how they overlap and contend for resources.

## 8. Moving from Baseline to the Right Scaling Approach

| Signal in Baseline | Needs Further Verification | Scaling Direction Worth Testing |
| --- | --- | --- |
| Processor is CPU-bound; DB and I/O have headroom | Stateful processor? Strict ordering required? | Multi-threaded step, multiple processing instances, or remote chunking if scaling beyond one JVM. |
| Multiple independent business groups/steps | Data dependencies, transactions, and schedule of each step | Parallel steps/flows. |
| SQL reader is slow, but DB can handle concurrent queries | Partition key, range index, stable data, and balanced partitions? | Local/remote partitioning with a dedicated reader per partition. |
| Remote chunking manager reads slowly, workers idle | Request queue empty, read rate hitting ceiling? | Optimize reader or switch to partitioning; adding processing workers does not scale the manager reader. |
| Writer/target DB is slow, heavy locking | Batch writes, indexes, isolation, transaction duration, and pool | Optimize writer/DB; cap concurrency; scale only if DB can absorb the load. |
| Broker backlog growing, worker CPU high | Reply latency, DLQ/redelivery, payload size, worker quota | Increase workers appropriately and cap outstanding requests. |
| External API returning 429/timeouts | Rate limits, retry storms, p95/p99 latency, quotas | Rate limiting/backoff/bulkhead; do not multiply workers blindly. |
| Signs of GC, heap, or connection pool overload | Memory per chunk, retained objects, leaks, concurrent requests | Reduce page/chunk/concurrency or fix resource management before scaling. |
| A few partitions run disproportionately long | Item distribution across ranges, hot keys, skew | Re-split partitions, choose a different partition key, or increase granularity carefully. |

Before each scaling experiment, write a falsifiable hypothesis, such as: "Increasing from 1 to 4 partitions will reduce median duration from 2,410 to under 1,500 seconds, without increasing errors, introducing duplicates, or pushing p95 query latency past operational thresholds." If the test fails, return to the evidence instead of blindly adding more threads.

## 9. Production Checklist: Baseline Evidence Captured

The checklist below can be used in reviews before deploying concurrency or partitioning changes. The "evidence" column should link directly to dashboards, logs, SQL reports, pipelines, or test docs; avoid simply checking off "reviewed".

### 9.1. Defining Targets and Conditions

- [ ] **SLA/SLO**, deadline, measurement units, timezone, run window, and scheduler wait time are recorded.
- [ ] Expected input item count, filter/skip policies, and output verification methods are locked down.
- [ ] Code/dependency/JVM versions, job parameters, and current concurrency/chunk/page/fetch configurations are recorded.
- [ ] Input dataset, data skew, cutoff/snapshot, and dependent systems are described.
- [ ] Safe resource limits are defined: DB CPU/IO/pool, broker, API quotas, heap, and rollback/recovery time.

### 9.2. Measuring Performance and Correctness

- [ ] Job duration and step durations are measured; scheduler wait time is separated from processing time.
- [ ] `readCount`, `writeCount`, filter, skip, commit, rollback counts, and final status are saved.
- [ ] Bottlenecks at reader, processor, writer, DB, API, or broker are measured or backed by evidence.
- [ ] JVM CPU/GC/heap, thread pools, connection pools, and database query latency/locks/IO are observed.
- [ ] For partitioning/remote workers: per-partition runtime, worker utilization, queue lag, and redeliveries (if applicable) are measured.
- [ ] Output is verified for no missing or duplicate records; retry and restart behavior across runs is understood.
- [ ] Enough runs or scheduled executions are measured to show variance; cold/warm cache state and background load are noted.

### 9.3. Comparability and Decision Making

- [ ] Baselines are saved with run ID, build ID, dataset, timestamps, dashboards/logs, and error notes.
- [ ] Throughput is calculated using the same definition across runs.
- [ ] One or more data-backed bottleneck hypotheses are documented, including query evidence when the DB is involved.
- [ ] Scaling strategy is chosen to match the bottleneck rather than available CPU/worker count.
- [ ] **Go/no-go** criteria are defined: target runtime, correctness, retry/duplicate limits, and resource guardrails.
- [ ] Configuration rollback plan and post-deploy verification procedure using the same baseline metrics are in place.

**Minimal baseline report template:**

```yaml
baseline:
  job: daily-transaction-reconciliation
  runId: baseline-2026-11-26-a
  build: "git:<commit>"
  input:
    source: "snapshot/staging dataset"
    expectedItems: 3000000
    cutoff: "2026-11-25T23:59:59+07:00"
  config:
    workers: 1
    chunkSize: 200
    reader: "JdbcPagingItemReader"
    pageSize: 500
  sampleRuns:
    durationSeconds: [2420, 2390, 2410]
    readCountEachRun: 3000000
    writeCountEachRun: 3000000
    statusEachRun: COMPLETED
  summary:
    medianDurationSeconds: 2410
    baselineItemsPerSecond: 1245
    targetDurationSeconds: 1500
    requiredItemsPerSecond: 2000
  evidence:
    jobExecutionIds: ["<id1>", "<id2>", "<id3>"]
    dashboards: "<link-to-dashboard>"
    queryPlans: "<link-to-query-plans>"
    correctnessReport: "<link-to-reconciliation>"
  hypothesis: "Investigate reader SQL/paging bottleneck first"
  decision: "baseline-recorded; scaling-test-pending"
```

This is an **illustrative template**, not a Spring Batch configuration. Replace `<...>` placeholders with real values in your report; never include secrets, sensitive payloads, or connection credentials in documentation.

## 10. Common Mistakes When Claiming "Baseline Measured"

| Mistake | Why It Is Dangerous | How to Fix It |
| --- | --- | --- |
| Taking a screenshot of a single run's runtime | Hides row counts, variance, and silent errors. | Record dataset, counters, environment, and repeat measurements. |
| Comparing two different datasets | Shorter runtime comes from fewer items, not higher concurrency. | Use snapshots/manifests and compare data distributions. |
| Measuring throughput while ignoring correctness | Fast processing may silently drop or duplicate items. | Reconcile result keys/values as well as skip/retry counts. |
| Measuring only application CPU | DB/broker/API may be saturated while the JVM waits. | Collect metrics across the entire data pipeline. |
| Setting workers equal to core count without checking DB pool | Many threads wait for connections and trigger cascade timeouts. | Measure active/pending connections, DB load, and cluster-wide limits. |
| Seeing a slow step and assuming the processor is slow | A step includes reading, waiting, writing, transactions, and remote replies. | Measure per-stage timings and correlate across systems. |
| Ignoring outliers, retries, or the p99 tail | Production misses SLAs on slowest runs even when the median looks good. | Track distributions, errors, timeouts, and the SLA window. |
| Keeping a baseline without build/config IDs | Cannot reproduce results or distinguish changes. | Tag experiment/run/build alongside the exact executed configuration. |
| Changing workers, `chunkSize`, and indexes all at once | Impossible to know which change actually worked. | Test one primary factor at a time with controls and saved evidence. |

## 11. Practice Scenario

A daily pricing system runs three steps:

- `extractStep`: reads 8 million products from the source DB.
- `pricingStep`: calculates prices by rules and calls a lookup API.
- `publishStep`: writes normalized data to the target DB.

The job takes 58 minutes against a 35-minute SLA. An engineer proposes running eight workers immediately. Operations measures a baseline with these results: `extractStep` 8 minutes, `pricingStep` 43 minutes, `publishStep` 7 minutes; average job CPU is 30%, API p95 latency is close to timeout, and HTTP 429 rates spike during peak hours.

Based on the baseline, freely increasing workers risks generating more 429 errors and a retry storm. The first experiment should focus on measuring actual rate limits, API wait times, allowed concurrent requests, caching, and retry/backoff. If the API tolerates extra concurrency and CPU has headroom, `pricingStep` can be scaled with a **global rate limiter** and guardrails; otherwise, adding workers will not proportionally speed up the job.

**Self-check exercises:**

1. What evidence is still missing before accepting this baseline (e.g., item counts, error/skip counts, API quotas, data snapshot)?
2. Which tools should be used to measure p50/p95/p99 API call latency, total HTTP 429s, and retry duration?
3. If increasing from 1 to 4 workers drops runtime to 37 minutes but doubles HTTP 429s, should this be deployed to production? Why or why not?
4. Write measurable acceptance criteria: runtime under 35 minutes, product count matching valid inputs, rate-limit/timeouts within thresholds, and database staying within load limits.

## 12. Conclusion

Before scaling Spring Batch, you must have a **reproducible, data-reconciled baseline** covering runtime, throughput, errors, Job/Step counters, and resource health across the database, JVM, broker, network, and APIs. A baseline reveals whether the bottleneck sits in reading, processing, writing, or coordination—allowing you to choose the right fit among multi-threaded steps, parallel steps, partitioning, or distributed models. A scaling change succeeds only when it meets the runtime target **while** keeping data accurate, retries/restarts safe, and agreed resource limits intact.

### References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html)
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html)
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer Reference Documentation](https://docs.micrometer.io/micrometer/reference/)
