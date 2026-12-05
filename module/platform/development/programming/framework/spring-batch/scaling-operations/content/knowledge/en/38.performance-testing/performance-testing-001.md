# Load Testing with Realistic Data for Spring Batch

A Spring Batch Job that processes 10,000 records in a few seconds does not prove it can process 10 million records within the nightly operational window. As data scales up, execution time depends on more than row count alone: record size, key distribution, API call counts, database transactions, lock contention, heap capacity, and skew across partitions can all determine completion time.

**Load testing with realistic data** means running the Job under a load *representative of operational scenarios*, measuring both speed and resource consumption, and then verifying output data and recoverability. For the **SPRING_BATCH_SCALING_OPERATIONS** module, this approach helps decide when you need a multi-threaded step, parallel steps, partitioning, remote chunking, or remote partitioning, and when optimizing queries, I/O, or a single sequential Step configuration is sufficient.

This lesson builds a repeatable load-testing workflow: setting goals, preparing data, organizing experiments, collecting metrics, identifying bottlenecks, testing parallelization, verifying restarts, and making evidence-based decisions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **load test**, **stress test**, **soak test**, and data correctness testing for a Batch Job.
2. Build a test dataset with scale, value distribution, input errors, and infrastructure dependencies equivalent to production, while protecting sensitive data.
3. Define SLAs/SLOs, and calculate throughput, scaling rate, speedup, and worker efficiency.
4. Measure Job/Step duration, successfully committed record counts, retries/rollbacks, CPU, heap, connection pool, and dependent system latency.
5. Design controlled test matrices for multi-threaded steps, split flows, partitioning, and distributed models.
6. Verify completeness, absence of duplicates, and restart behavior when failures occur under heavy load.
7. Present results clearly enough to choose an operational configuration rather than guessing thread counts.

## 2. How Load Testing a Batch Job Differs from HTTP Load Testing

In online APIs, load testing typically increases requests/sec and monitors p95/p99 latency. With Spring Batch, most workloads are **bounded**: the Job reads a snapshot or a batch of data, processes it, and finishes.

Therefore, you need to measure from at least three perspectives:

| Perspective | Key Question | Unit of Measure |
| --- | --- | --- |
| Job completion | Does the Job finish within the processing window? | Minutes/Job; SLA compliance rate |
| Processing capacity | How many valid records are successfully written? | Records/sec, GB/hour |
| Stability under load | Are there errors, backlogs, locks, rollbacks, or missing data? | Error rate, retries, lag, resources, output discrepancies |

**You must measure end-to-end Job duration**, including required data preparation, sequential Steps, join waits, data writes, and completion; if you only measure `ItemProcessor` time, you may miss bottlenecks in the reader, writer, or JobRepository.

Different test types serve different purposes:

| Test Type | Purpose | Example |
| --- | --- | --- |
| **Load test** | Validate expected load and peak load under representative conditions | 5 million orders/night, 2 concurrent Jobs |
| **Stress test** | Push past expected limits to find breaking points and degradation behavior | Increase workers until the DB pool exhausts or Jobs time out |
| **Soak/endurance test** | Run multiple consecutive batches over time to detect leaks, backlog buildup, or instability | 30 consecutive batches, measuring post-GC heap and retained connections |
| **Spike test** | Measure the impact of short-duration bursts | Month-end with 3 Jobs launched simultaneously |
| **Failure/restart test** | Measure recovery after failure while ensuring data correctness | Kill a worker mid-Step, restart the same JobInstance |

These test types can be combined, but each run must explicitly document *what is being tested* so an overload test is never confused with a normal-load SLA pass.

## 3. Defining Success Criteria Before Running

Suppose an organization has a nightly transaction-loading Job. The target set below is **for illustration only** and must be replaced with actual requirements before use:

| Criteria Group | Illustrative Test Target |
| --- | --- |
| Scale | 2 million transactions/batch under normal conditions; 5 million at peak |
| Duration | Normal batch completes in at most **20 minutes**; peak batch in at most **45 minutes** |
| Data | Output matches valid records, no data loss, no duplicate business keys |
| Operations | No prolonged deadlocks, no OOM, no connection pool errors |
| Restart | After a mid-Job failure, completes without omissions or duplicate writes |
| Resources | No significant contention for shared DB/API workloads; agreed headroom maintained |

If the Job runs only once per night, you need at least completion time and resource limits. If multiple Jobs have overlapping schedules, you must add targets for **concurrent Job count**, queue wait times, and impact on other Jobs.

**Rule:** a "faster" result is only considered an improvement when output is correct and resource limits are respected. A configuration with high write speed that causes rollbacks, uncontrolled skips, or saturates a shared database is not a good configuration.

### Essential Formulas

Let:

- `N_success`: number of **valid, non-duplicate output records** durably written according to verification criteria.
- `T_job`: actual wall-clock duration of the entire Job, in seconds.
- `T_1`: single-worker baseline duration, with **the same data and conditions**.
- `T_p`: duration with `p` effective workers.

Then:

```text
Throughput (record/s) = N_success / T_job
Speedup(p)            = T_1 / T_p
Efficiency(p)         = Speedup(p) / p
```

Efficiency is only a simple comparison metric when worker models are truly equivalent and data/resources remain constant. For instance, two independent Flows are not necessarily equivalent to two partitions of the same Step; do not compare the efficiency of two different architectures to conclude which machine is "wasteful" from this formula alone.

**Do not treat `readCount` or `writeCount` as the final business outcome without reconciliation:** an item might be re-read after a rollback/restart; a writer might upsert or write to multiple tables; a partition manager might aggregate worker counters. Calculate result counts according to business rules and verify them against the target data store.

## 4. Designing Representative Test Data for Production

The goal is not necessarily to copy raw production data. An **anonymized or statistically equivalent synthetic dataset** is often more useful and safer. What matters is preserving the characteristics that affect performance.

### 4.1. Characteristics to Preserve

| Data Characteristic | Why It Affects Performance | Construction Tip |
| --- | --- | --- |
| Row count, byte size | Determines scan, transfer, and write costs | Create 0.1x, 1x, 2–3x, and forecasted peak levels |
| Record length distribution | Long records increase I/O and heap allocation | Preserve size percentiles instead of fixed-length rows |
| Filter selectivity | Changes how much data actually reaches the writer | Preserve filter rates and query conditions |
| Cardinality and key distribution | Affects indexes, locks, partitioning, and caching | Include popular keys, rare keys, and hot data regions |
| Parent–child relationships | Drives joins, lookups, and foreign keys | Maintain orders-per-customer or equivalent business ratios |
| Duplicates, invalid records, nulls | Triggers validation, skip, and retry logic | Simulate actual error rates and error types |
| Data ordering | Sorted data can be artificially favorable | Use observed source ordering, including out-of-order |
| Temporal clustering | Month-end/quarter-end bursts and uneven volume | Reproduce daily and hourly distributions |
| Source/target latency | Can cap throughput even when CPU is idle | Use realistic latency, quotas, and pool sizes |

For example, if 1% of customers account for 40% of orders, uniformly distributed random data will mask **hot keys**, lock contention, and unbalanced partitions. The test dataset must reproduce this distribution at a reasonable statistical level.

### 4.2. Three Ways to Prepare Data

1. **De-identified production snapshot:** preserves statistics and relationships while removing or transforming personal information, secrets, and sensitive data. Re-assess re-identification risk and access permissions before use.
2. **Profile-driven synthetic generation:** controls seed, volume, error rates, and skew; accurately reproducible across test runs. Never assume uniform distribution if production is skewed.
3. **Hybrid approach:** extract counts, sizes, distributions, and error patterns from real data; generate matching synthetic test data and validate the profile with comparative statistics.

When sanitizing data, preserve **key consistency**. If you replace a customer ID, every order referencing that customer must use the same surrogate ID. Test data with broken relationships causes abnormally high error-handling overhead and ceases to represent real load.

Do not point load tests at production systems or trigger real side effects such as sending emails, charging payments, or syncing to live partners. Use dedicated test environments and endpoints with approved load limits; to measure dependent APIs, use a sandbox with representative latency and quotas.

### 4.3. Manifest for Reproducible Testing

Each dataset should include a **manifest** managed outside the Job content:

```yaml
datasetId: orders-2026-11-profile-v3
generatorSeed: 812730
rowCount: 2000000
approximateBytes: 3200000000
profile:
  duplicateBusinessKeyRate: 0.002
  invalidRecordRate: 0.005
  hotKeyShare: 0.40
  hotKeyPopulationShare: 0.01
storage:
  inputSnapshot: "s3://batch-test/inputs/orders-v3/"
  expectedManifest: "s3://batch-test/expected/orders-v3.json"
```

The numbers above are **illustrative**, not default distributions of any system. Clearly define rate definitions (per record vs. per key) and verify generated output. If storing the manifest on object storage, also record its hash, generator version, and creation timestamp to avoid accidentally altering inputs between runs.

In reports, record the application version, configuration, manifest, seed, and run identifier. Never store access secrets in JobParameters or test logs.

## 5. Designing a Comparable Test Environment

Running load tests on a laptop and extrapolating production cluster capacity usually leads to wrong conclusions. Document at minimum:

- **Application:** JDK/Spring Boot/Spring Batch versions, heap Xms/Xmx, GC settings, CPU/vCPU count, and container memory limits.
- **Database:** engine/version, indexes, statistics, transaction/isolation settings, buffer cache, connection pool, and read replicas if any.
- **Storage infrastructure:** local disk, SSD/network volume, object storage, and actual throughput/latency.
- **Dependent systems:** APIs, brokers, lookup services, concurrency limits, and quotas.
- **Timing and noise:** backups, cron jobs, other reports, other batch jobs, autoscaling, and network contention.

Execute runs with **the same data, same resource allocation, and same cache state** to compare configurations. A run executed after the DB cache has warmed up may be faster due to caching rather than added threads.

### Cold Runs and Warm Runs

- **Cold run:** measures scenarios where caches are cold; appropriate if the Job runs infrequently or each day's data is completely new.
- **Warm run:** measures after JVM/JIT, connection pools, or caches are warmed; useful for repeatedly executed Jobs.
- Do not mix cold and warm results in the same statistical group. Document cache state, output cleanup steps, and pre-run conditions.

When possible, run **3–5 iterations per configuration** in a stable environment, separate warm-up phases, and report the median, range, and outliers. With small sample sizes, do not claim p95 Job duration as strong statistical proof; instead, provide individual run results and test conditions.

## 6. Building a Load Matrix and Changing One Variable at a Time

Two distinct load axes exist:

1. **Single-Job scale:** record count, byte volume, transformation complexity, and partition size.
2. **System concurrency:** how many JobExecutions/Flows/partitions/chunks share CPU, DB, thread pools, connections, and brokers.

Increasing `gridSize` in partitioning does not guarantee more concurrently executing workers; the number of active tasks also depends on `TaskExecutor` and resources. If 3 Jobs run concurrently and each uses 4 workers, expected peak demand is **up to 12 workers** at that layer, excluding workers in other split or remote layers. Always calculate the total, not just one Step's setting.

Example test matrix:

| Code | Dataset | Concurrent Jobs | Workers/Job | Purpose |
| --- | --- | --- | --- | --- |
| S0 | 20,000 rows | 1 | 1 | Smoke test for connectivity and correctness |
| B1 | 2 million rows | 1 | 1 | Sequential baseline |
| P2 | Same 2 million rows | 1 | 2 | Check initial parallel gain |
| P4 | Same 2 million rows | 1 | 4 | Check scaling |
| P8 | Same 2 million rows | 1 | 8 | Detect saturation point |
| L4 | 5 million rows | 1 | 4 | Check peak-batch SLA |
| C2 | 2 million rows/Job | 2 | 4 | Inter-Job resource contention |
| F4 | 2 million rows | 1 | 4 | Mid-Job failure and restart |

**Every run must use an isolated output namespace/partition** or reset target data via an explicit procedure. If runs overwrite or append to the same table without cleanup or distinguishing keys, results can be skewed by index bloat, unique constraints, caching, and leftover data from prior runs.

When comparing B1 with P2/P4/P8, keep the input snapshot, retry policy, chunk size, DB configuration, and resource limits constant. If you want to change chunk size, create an **independent test series** with the same worker count so you know which change caused the improvement.

### Separating Workload Profiles

Do not lump every scenario into one giant dataset and measure only the aggregate:

- **CPU-heavy:** heavy validation/transformation/serialization, few external round-trips.
- **DB-heavy:** joins/lookups, batch inserts/updates, index contention.
- **I/O-heavy:** file/object storage, compression/decompression, or network transfers.
- **Error-heavy:** error/skip/retry rates representative of bad days.
- **Skew-heavy:** uneven data volume across keys or partitions.

An architecture optimized for uniform, CPU-heavy data may perform poorly when skew or DB connections become the bottleneck.

## 7. Collecting Metrics at the Right Level

```mermaid
flowchart LR
    A["Load generator / snapshot"] --> B["Spring Batch Job"]
    B --> C["JobExecution / StepExecution"]
    B --> D["CPU, heap, GC, threads"]
    B --> E["DB / I/O / API / broker"]
    C --> F["Test report"]
    D --> F
    E --> F
    B --> G["Output data"]
    G --> H["Correctness reconciliation"]
    H --> F
```

### 7.1. Spring Batch Metrics

From `JobExecution` and `StepExecution`, capture:

| Metric | Purpose |
| --- | --- |
| Job/Step start, end, status, exit status | Measure elapsed time and locate stops/failures |
| `readCount`, `writeCount`, `filterCount` | See how many items the pipeline consumes and filters |
| `commitCount`, `rollbackCount` | Check transaction counts, errors, and rollback cost |
| `readSkipCount`, `processSkipCount`, `writeSkipCount` | Classify skipped records |
| StepExecution name and ID | Pinpoint slow partitions or branches |
| Retries and application errors | Distinguish real processing time from backoff/retry wait |

Spring Batch integrates observability via Micrometer. Depending on version and configuration, standard metrics prefixed with `spring.batch` may include `spring.batch.job`, `spring.batch.step`, `spring.batch.item.read`, `spring.batch.item.process`, and `spring.batch.chunk.write`. These timing metrics **do not replace** reconciling output record counts or measuring external system wait times. Verify which metrics are actually registered, their exporters, and their tags in your active version.

**Do not attach `jobExecutionId` or `customerId` as metric labels on every observation.** Excessive cardinality consumes memory and strains metrics backends. Use low-cardinality labels like `job.name`/`step.name`/`status`; put execution IDs in structured logs or tracing where appropriate.

### 7.2. Java Example: Logging Per-Step Duration and Counters

The Spring Batch 5.x example below measures in `afterJob`; do not sum `writeCount` across all Steps as the "total valid records" because multiple Steps may process the same items, especially when a partition manager and workers hold aggregated counts.

```java
import java.time.Duration;
import java.time.LocalDateTime;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobExecutionListener;
import org.springframework.batch.core.StepExecution;
import org.springframework.stereotype.Component;

@Component
public class BatchPerformanceListener implements JobExecutionListener {
    private static final Logger log =
            LoggerFactory.getLogger(BatchPerformanceListener.class);

    @Override
    public void afterJob(JobExecution jobExecution) {
        long jobMillis = elapsedMillis(
                jobExecution.getStartTime(),
                jobExecution.getEndTime());

        log.info(
                "batch_job job={} executionId={} status={} durationMs={}",
                jobExecution.getJobInstance().getJobName(),
                jobExecution.getId(),
                jobExecution.getStatus(),
                jobMillis);

        for (StepExecution step : jobExecution.getStepExecutions()) {
            long stepMillis = elapsedMillis(
                    step.getStartTime(),
                    step.getEndTime());

            log.info(
                "batch_step executionId={} step={} status={} " +
                "durationMs={} read={} write={} filter={} " +
                "commits={} rollbacks={} readSkips={} " +
                "processSkips={} writeSkips={}",
                jobExecution.getId(),
                step.getStepName(),
                step.getStatus(),
                stepMillis,
                step.getReadCount(),
                step.getWriteCount(),
                step.getFilterCount(),
                step.getCommitCount(),
                step.getRollbackCount(),
                step.getReadSkipCount(),
                step.getProcessSkipCount(),
                step.getWriteSkipCount());
        }
    }

    private static long elapsedMillis(
            LocalDateTime started, LocalDateTime ended) {
        if (started == null || ended == null) {
            return -1L;
        }
        return Duration.between(started, ended).toMillis();
    }
}
```

Register the listener when building the Job, for example:

```java
return new JobBuilder("ordersLoadJob", jobRepository)
        .start(loadOrdersStep)
        .listener(batchPerformanceListener)
        .build();
```

This example illustrates observability and omits concrete Step implementations. If a Job has nested flows or workers in separate processes, aggregate logs/traces by execution ID and inspect each worker's **StepExecution** via JobRepository or your monitoring system. The code above uses time APIs from the Spring Batch 5.x line; verify API signatures if your project uses a different version.

### 7.3. External Resource Metrics

| Component | What to Measure | Bottleneck Signal |
| --- | --- | --- |
| CPU | Total and per-container usage, throttling, load average | CPU near ceiling while throughput plateaus |
| Heap/GC | Used heap, allocation rate, GC pauses, OOM | GC spikes sharply as workers or chunk size increase |
| Connection pool | Active, idle, pending, acquisition latency | High connection wait or timeouts while CPU is idle |
| Database | Query latency, CPU/IO, locks, deadlocks, wait events, WAL/log | Slow writes, rising lock waits, prolonged transactions |
| Disk/object storage | Read/write bytes/s, IOPS, latency, request throttling | High I/O wait time |
| Dependent APIs | p95/p99 latency, rate limits, timeouts, retries, backoff | Frequent 429/5xx responses, blocked threads |
| Broker (if any) | Queue depth, consumer lag, redelivery, throughput | Manager dispatches faster than workers consume |
| JobRepository | Metadata access latency, StepExecution count, locks | Unusually slow startup, commits, or coordination |

**Synchronize timestamps** across logs, metrics, and Job/Step milestones. A standalone CPU chart without knowing which Step ran when makes root-cause analysis difficult.

## 8. Data Reconciliation Is Mandatory for Load Testing

Suppose the source has 2 million rows, with 0.5% invalid records and 0.2% duplicate business keys. You cannot simply assume "2 million inputs → 2 million outputs" if business rules allow filtering records, deduplicating, or updating existing rows.

Define an explicit **reconciliation contract**:

1. Total input per batch/run, valid records, filtered records, duplicates, and errors categorized by reason.
2. Expected set of business keys after transformation and deduplication.
3. Aggregate value checks such as total amount, total quantity, and record counts per partition, date, or transaction type.
4. Evidence that each target record was written or adjusted exactly once per chosen rules.
5. Re-verification after failure and restart runs, not only after happy-path runs.

Illustrative query templates (adjust table names, schemas, and syntax for your DBMS):

```sql
-- Count outputs for the exact run, excluding stale data.
SELECT COUNT(*) AS row_count
FROM orders_staging
WHERE run_id = :runId;

-- Detect duplicate business keys written within a single run.
SELECT business_order_id, COUNT(*) AS copies
FROM orders_staging
WHERE run_id = :runId
GROUP BY business_order_id
HAVING COUNT(*) > 1;

-- Reconcile aggregate amounts by business date.
SELECT business_date, COUNT(*) AS row_count,
       SUM(amount) AS total_amount
FROM orders_staging
WHERE run_id = :runId
GROUP BY business_date;
```

Large `COUNT(*)` queries can be expensive; during load tests, schedule the reconciliation step **after Job timing ends** or report reconciliation time separately so elapsed Job time is not distorted. For very large datasets, you can combine per-partition checksums/aggregates with controlled sampling, provided the verification rules are strong enough to catch missing or duplicate data. Never substitute Job `COMPLETED` status for actual data reconciliation.

## 9. Reading Results: Speedup and Saturation Signals

Simulated example of a test with the same **2 million valid rows**, identical infrastructure, and identical retry policy. These numbers are for learning analysis techniques, **not real Spring Batch benchmarks**:

| Configuration | Job Duration | Throughput | Speedup vs. 1 Worker | Efficiency |
| --- | ---: | ---: | ---: | ---: |
| 1 worker | 32 min | ~1,042 record/s | 1.00× | 100% |
| 2 workers | 20 min | ~1,667 record/s | 1.60× | 80% |
| 4 workers | 14 min | ~2,381 record/s | 2.29× | ~57% |
| 8 workers | 16 min | ~2,083 record/s | 2.00× | 25% |

From 1 to 4 workers, throughput increases. From 4 to 8 workers, the Job actually becomes **slower**: likely due to locks, connection pool contention, GC, I/O, or coordination overhead. To identify the exact cause, inspect resource metrics and timelines rather than concluding "Spring Batch doesn't scale" from a single table row.

If the target is 2 million rows in at most 20 minutes, both the 2-worker and 4-worker configurations appear to meet the time target. The 2-worker configuration may be preferable when resource efficiency is prioritized and headroom is sufficient; the 4-worker configuration may be needed if multiple Jobs overlap or SLAs tighten. Base your decision on **total load, stability, and cost**, rather than defaulting to the shortest duration.

### Reading Resource Curves

- Throughput scales nearly linearly, CPU has headroom, DB is not saturated: you can try stepping up concurrency one more level.
- Throughput plateaus, CPU at 100%: eliminate redundant work, optimize algorithms/serialization, or scale CPU capacity; adding threads usually does not help.
- Throughput plateaus, CPU idle, DB connection pending count high: inspect the pool and queries; only increase pool size if the DB still has capacity.
- Lock waits/rollbacks rise with worker count: review transactions, key distribution, update ordering, and chunk length.
- One partition takes several times longer than the rest: data distribution is skewed; partition by estimated work units rather than uniform ID ranges.
- API 429/503 responses rise: cap concurrency and apply retry with backoff; adding workers will make things worse.

## 10. Testing by Spring Batch Scaling Architecture

No single concurrency setting is optimal for all Jobs. Ask different measurement questions for each architecture:

| Approach | Primary Checks | Signals to Reconsider Design |
| --- | --- | --- |
| Sequential Step | Reader/processor/writer time, batch inserts, chunk size | A resource is near its ceiling or SLA fails despite tuning |
| Multi-threaded Step | Thread safety, parallel item processing rate, CPU efficiency | Reader/writer/transaction is the bottleneck or components are unsafe |
| Parallel Steps (split flow) | Whether Flows truly overlap in time; which branch delays the join | Branches are severely imbalanced or share data dependencies |
| Local partitioning | Per-partition throughput, min/max duration spread | Hot partitions, DB locks, split/merge overhead |
| Remote partitioning | Dispatch time, worker startup, load distribution, worker retries | Network/metadata overhead exceeds processing gains |
| Remote chunking | Broker lag, message size, redelivery, manager/worker pace | Manager/reader, middleware, or target writer is the bottleneck |

Specific points:

**Parallel steps:** total split duration is usually close to the **slowest** branch plus overhead. Optimizing an already fast branch rarely reduces Job duration if another branch remains long. Measure timelines per `Flow/StepExecution` to see the join wait.

**Partitioning:** record duration, record count, and error count for **each partition**. When partitioning by ID range, a range with fewer IDs might still have far more child records than another. Partitioning by estimated *work units* or an appropriate key/hash often beats equal-size ID ranges.

**Multi-threaded step:** thread behavior across readers, processors, writers, and transactions can vary across versions and configurations. Only increase `TaskExecutor` after verifying thread-safety contracts and transaction flow for your version. A fast step that cannot restart accurately does not satisfy large-load requirements.

**Distributed models:** measure connection/queue/serialization overhead separately, along with idempotency during redelivery and worker data access. Broker and multi-process operational overhead is also part of architectural cost.

Spring Batch recommends **measuring a realistic Job in a simple configuration before adding parallelism**; this establishes a baseline and avoids unnecessary complexity.

## 11. Failure Injection and Restart Under Load

Passing a single successful load test is not enough. High data volume increases the probability of timeouts, worker crashes, network blips, or DB failovers. Controlled recovery testing in an isolated environment is essential.

One scenario:

1. Run the Job on a **fixed** snapshot using `JobParameters` that uniquely identify one `JobInstance`.
2. After several chunks have committed, intentionally inject an error in a read/write Step or kill a worker following a controlled test plan.
3. Record the `JobExecution/StepExecution ID`, failed Step and partition, commit/rollback counts, and durably written record count.
4. Restart the **same JobInstance** via Spring Batch mechanisms, without accidentally creating a new instance using different identifying parameters.
5. Reconcile final output, ensuring no records are lost or duplicated and `COMPLETED` Steps/partitions behave properly per restart policies.
6. Measure **recovery time** and total elapsed time from the initial launch until final data readiness; compare against operational targets.

**Note:** restart does not automatically guarantee *exactly-once* semantics for external non-DB systems. An `ItemWriter` might successfully send a request before the process crashes prior to saving its checkpoint. Upon restart, the target system may receive the request a second time. Apply appropriate idempotency keys, unique constraints, staging tables, and reconciliation.

Do not conflate these metrics:

- **Single successful run throughput:** measures only the completed run duration.
- **Recovery time:** from failure detection until work resumes or completes per a clear definition.
- **End-to-end elapsed with incident:** from the start of the first run until final output is ready, including detection, wait, restart, and reprocessing.

A configuration that is 10% faster on the happy path but costs hours of manual data repair on every failure can be worse than a slightly slower configuration with safe restarts.

## 12. Repeatable Load-Testing Workflow

```mermaid
flowchart TD
    A["Define SLA and resources"] --> B["Lock dataset/manifest"]
    B --> C["Prepare environment and baseline"]
    C --> D["Run matrix load tests"]
    D --> E["Collect Job/Step and infra metrics"]
    E --> F["Reconcile data"]
    F --> G{"Accuracy met?"}
    G -- "No" --> H["Fix correctness / restart"]
    H --> C
    G -- "Yes" --> I["Find bottlenecks and compare SLA"]
    I --> J["Select configuration / architecture"]
    J --> K["Re-run to confirm + stress/restart"]
```

### Step 1 — Lock Test Scope

Document which Job, which source/target, data size, error rate, concurrency, SLA, and allowed resources. Separate variables that may change from variables held constant within the test group.

### Step 2 — Prepare Data and Initial State

Lock the dataset snapshot/seed, profile, expected counts/checksums, and output namespace. Prepare de-identified or safely generated data; ensure test services have appropriate quotas.

### Step 3 — Measure Baseline

Run the simplest functionally correct version, usually a sequential Step/Job. Collect per-Step timings and resource metrics before deciding to add threads or partitions.

### Step 4 — Vary One Parameter and Repeat

For example, test worker counts 1 → 2 → 4 → 8 with chunk size fixed. Then, if needed, pick one worker level and test chunk size or batch write size in a separate series. Every run result must map to an exact configuration.

### Step 5 — Reconcile and Test Failures

Compare output counts, business totals, uniqueness, skips, and retries. Only compare speed once data is verified correct; then re-run with failure injection and restart.

### Step 6 — Select and Validate Configuration

Choose the configuration that meets SLAs under normal load, peak load, and concurrent Jobs, with adequate headroom. Re-run in a production-like environment before rollout; document the validity boundaries of the results.

## 13. Load Test Report for Decision-Making

A concise, verifiable report should include:

| Section | Required Content |
| --- | --- |
| Versions | Application commit/tag, JDK, Spring Batch, runtime/DB, resource limits |
| Data | Dataset ID, seed/hash, scale, skew/error profile, expected result |
| Targets | SLA, minimum throughput, maximum resources, data correctness criteria |
| Configuration | Workers/threads, gridSize, chunk size, pool size, retry, isolation |
| Results | Job duration, reconciled throughput, slowest Step, succeeded/failed runs |
| Infrastructure | CPU, heap/GC, DB locks/waits, connection pool, I/O, broker/API |
| Correctness | Output count, duplicates, missing rows, aggregate value checks, retry/restart |
| Decision | Recommended configuration, load limits, items to monitor, next steps |

Example conclusion based on the table in Section 9:

> On the illustrative 2-million-row dataset, 4 workers reduced total Job duration from 32 to 14 minutes with zero reconciliation errors across tested runs. At 8 workers, duration regressed (16 minutes), so connection/lock/GC behavior must be investigated before increasing concurrency. This conclusion applies only to the recorded version, dataset, and environment; it does not yet prove SLA compliance when multiple Jobs run concurrently.

This is a report structure, **not a real measurement result**. To draw conclusions for production, include measured data, iteration counts, and reconciliation evidence.

## 14. Common Pitfalls

1. **Using 10,000 clean, uniform rows to extrapolate 10 million rows:** misses skew, GC, I/O, quotas, and hot keys.
2. **Comparing two configurations on different datasets:** impossible to tell whether differences come from code or data.
3. **Running on a shared DB with fluctuating workloads without logging noise:** results flip unpredictably due to backups, cache state, or other Jobs.
4. **Looking only at thread count and `readCount`:** fails to prove business output was committed or reveal external bottlenecks.
5. **Assuming increasing `gridSize` automatically increases throughput:** partition count does not equal active worker count; overly small partitions add overhead.
6. **Skipping thread-safety verification:** inflates apparent throughput while corrupting checkpoints, duplicating writes, or mangling files.
7. **Sizing the connection pool far beyond DB capacity:** causes locking, thrashing, timeouts, and degrades other services.
8. **Skipping restart tests:** non-idempotent side effects only surface when a Job fails mid-flight.
9. **Mixing cold runs and warm runs:** distorts evaluation of configuration changes.
10. **Picking the single fastest run:** ignores variance, overlapping schedules, and resource costs.

## 15. Hands-On Exercise

Design an order-loading Job with Steps: `readValidateOrdersStep` → `writeOrdersStep` → `summarizeStep` (you may combine reading and writing into one chunk-oriented Step if appropriate). Use an isolated test DB and dataset.

**Requirements:**

1. Generate two datasets with the same profile: **200,000 rows** for correctness verification and **2 million rows** for load testing. Include hot-key groups, duplicate records, and invalid records at defined rates.
2. Run a single-worker baseline; record `JobExecutionId`, duration, valid record count, target table row count, errors, and rollbacks.
3. Run a parallel configuration using **key-range partitioning or a suitable partitioning mechanism**, testing 2, 4, and 8 workers. Ensure no two partitions own the same record.
4. Plot duration and throughput against worker count; find where performance stops improving and correlate with CPU/DB/GC metrics.
5. Inject a failure mid-partition, restart the same JobInstance, and verify completeness and absence of duplicates by business key.
6. Write a one-page report stating the **SLA-compliant configuration**, test dataset used, bottleneck signals, and test limitations.

**Self-assessment questions:**

- If scaling from 4 to 8 workers reduces speed, which three metrics would you inspect first and why?
- Why can a dataset with different cardinality from production produce overly optimistic partitioning results?
- If `writeCount` matches the expected row count but the target table is missing rows, what should you check?
- How do you compare two test runs without interference from DB caching, leftover output, and other Jobs?
- When restarting after partial writes, what conditions must hold to avoid creating duplicate orders?
- When should you optimize SQL/indexes/chunk size before adopting remote partitioning?

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch Reference — Micrometer support](https://docs.spring.io/spring-batch/reference/spring-batch-observability/micrometer.html).
- [Spring Batch Reference — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html).
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html).
- [Spring Batch Reference — Testing](https://docs.spring.io/spring-batch/reference/testing.html).
