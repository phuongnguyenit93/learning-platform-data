# Baselines and Regression Thresholds: Detecting Performance Degradation When Scaling Spring Batch

> **Chapter:** Metrics  
> **Goal:** Build reliable **performance baselines** for Spring Batch, set **regression thresholds** for throughput, latency, transactions/retries, resources, and output quality, and compare fairly across multi-threaded steps, parallel flows, local/remote partitioning, and remote chunking. Examples use **Spring Batch 5.2.x**, Java 17, JDBC `JobRepository`, Micrometer, Prometheus, and PostgreSQL.  
> **Principle:** A baseline is a conditional, evidence-backed distribution—**not a single best number ever recorded**. Regression thresholds must separate true degradation from load noise, input shifts, and architectural differences.

## 1. The Problem: Scaling from 4 to 12 Workers Yet the Job Runs Slower

A job ingests transaction data from files, processes it, and writes to PostgreSQL. The team raises workers from 4 to 12 to boost throughput.

```text
Run A: 4 workers
    input                  5,000,000 records
    valid output data      4,990,000 records
    elapsed                1,000 seconds
    throughput             4,990 records/second
    rollbackCount          40
    p95 chunk duration     0.32 seconds

Run B: 12 workers
    input                  5,000,000 records
    valid output data      4,990,000 records
    elapsed                1,220 seconds
    throughput             4,090 records/second (approx.)
    rollbackCount          2,700
    p95 chunk duration     1.50 seconds
```

These are **hypothetical numbers**, not a measured benchmark. Run B is slower despite more workers, possibly due to deadlocks, DB connection pools, hot rows, or retry/rollback overhead.

Yet if Run B processed larger records, added validation logic, or ran during peak hours, concluding "12 workers caused a regression" is **unfounded**.

You need to answer three questions:

1. **Compared to what?** A baseline under the same conditions or a workload-adjusted model.
2. **How large a change counts as degradation?** A threshold with units, direction, and noise allowance.
3. **If breached, what happens?** Block release, lower concurrency, investigate root cause, or alert only?

**The purpose of baselines and thresholds is to drive decisions**, not to make dashboards look pretty.

## 2. Concepts: Baseline vs. Benchmark, SLO, and Threshold

| Concept | Definition | Example |
| --- | --- | --- |
| **Baseline** | Observed distribution from qualifying runs in a comparable context | Median throughput over 20 nights processing input type X |
| **Benchmark** | Designed experiment with controlled workload and variables for comparison | Running 4/8/12 workers on the exact same snapshot |
| **Regression** | A metric worsens relative to a trusted reference | Throughput drops 18% on the same workload |
| **Threshold** | Decision rule for significant degradation or limit breach | Drop > 10% and exceeding noise floor |
| **SLO** | Agreed service-level / quality objective | 99% of nightly runs finish before 05:30 |
| **SLA** | Formal service commitment with consequences/terms per organization | Contractually signed processing deadline |
| **Guardrail** | Hard limit that must never be breached even for higher throughput | Zero lost records; rollback pressure <= 2% |
| **Alert** | Actionable notification triggered by a rule | Chunk P95 > 2× baseline across 3 runs in same cohort |

Never substitute a baseline for an SLO. If an old baseline was already too slow, "no regression vs. baseline" can still **miss the deadline**.

### Thresholds Have Three Directions

- **Higher is worse:** job duration, P95 latency, rollback pressure, skipped items, DB lock waits.
- **Lower is worse:** throughput, goodput, business records applied/s on the same input.
- **Exact / zero tolerance:** business reconciliation mismatches, duplicate financial effects, missing required rows, wrong data versions.

Never lump all KPIs into `new - old` without specifying improvement direction first.

## 3. Designing from Business Requirements Before Measuring

Suppose a service must ingest 20 million records within the 01:00–05:00 window, leaving only **3 useful processing hours** after staging and graceful-stop buffers.

Minimum requirement (ignoring per-record size/complexity differences):

\[
q_{\min} = \frac{20\,000\,000}{3\times3600}
\approx 1\,852\ \text{records/s}.
\]

If quality gates, downstream publishing, and post-ingest reconciliation also sit inside the window, throughput needs extra capacity margin.

A practical KPI contract:

| KPI | Unit | Measurement condition | Decision |
| --- | --- | --- | --- |
| End-to-end elapsed | s | From accepted start to terminal + quality gate if contracted | <= hard runtime budget |
| Goodput | distinct valid events/s | Reconciled business effects only | Must not drop past threshold |
| Step/Chunk P95 | s | Same step, chunk config, sufficient samples | Must not spike abnormally |
| Rollback pressure | ratio of transaction outcomes | Same topology and transaction semantics | Stay within guardrail |
| Retry exhausted | events/run | Same error/input conditions | Zero or explicitly approved |
| Business mismatches | events | Source/target reconciliation | Typically zero |
| Memory peak | GiB | Same JVM/pod limits | Must not exceed safe limit |
| DB pool pending | connections/s or wait s | Same DB pool and background load | Must not climb to saturation |
| Deadline miss | runs | Measured against business window | Block publish or escalate |

**Key takeaway:** When a job requires "zero lost or duplicated data," correctness is **evaluated before** performance. A release that runs faster by skipping errors or weakening validation is not an optimization.

## 4. Choosing the Unit of Analysis: JobInstance, JobExecution, or StepExecution?

Spring Batch has distinct metadata scopes:

| Scope | Suited for measuring | Pitfall |
| --- | --- | --- |
| `JobInstance` | One logical work run by identifying `JobParameters` | May span multiple attempts due to restarts |
| `JobExecution` | One actual run attempt with start/end/status | Failed runs and retries/restarts must not be dropped arbitrarily |
| `StepExecution` | Counters, latency, and status of one step/worker partition | Partition manager may aggregate worker counters |
| Chunk | Tail latency, I/O spikes, rollback/retry behavior | Chunk counts and sizes differ across runs |
| File/partition | Skew, stragglers, data distribution | Many small files differ from one huge file |
| Business event | Goodput, duplicate/reconcile correctness | Not necessarily 1 record = 1 effect |

**Never compare `JobExecution` #2 of a `JobInstance` that already finished 95% earlier against a cold `JobExecution` running from scratch.** A restart may look fast simply because little work remained—not because the new code is faster.

### Two Throughput Concepts

\[
\text{Batch throughput}
= \frac{\text{StepExecution.writeCount}}{\text{step elapsed seconds}}
\]

and

\[
\text{Business goodput}
= \frac{\text{distinct newly applied valid business events}}{\text{elapsed seconds}}.
\]

They can diverge: an `ON CONFLICT DO NOTHING` writer receives 1,000 items yet inserts only 900 rows. For business SLAs, **verified goodput** is usually far more useful.

### A `COMPLETED` Job Is Not Automatically a Quality `PASS`

A step with a skip limit or filtered data can finish `COMPLETED` while missing mandatory records. Before admitting any run into a "healthy" baseline, check status, data reconciliation, skip quotas, corrupt output, schema, and release markers.

## 5. Baselines Must Follow Comparable Cohorts

A **cohort** is a set of runs sharing a sufficiently similar context for fair comparison.

Example cohort definition:

```text
jobName               = invoiceImport
inputClass            = daily-invoices-v3
sizeBucket            = 5-10M-records
sourceSnapshotType    = immutable-csv
workerMode            = local-partitioning
workerCount           = 8
chunkSize             = 200
databaseClass         = postgres-primary-16vcpu
databaseSchemaVersion = v17
deploymentClass       = dedicated-nightly
businessWindow        = off-peak
comparisonVersion     = release-2026-11-A
```

You do not need a Prometheus label for every field above. This cohort can live as **metadata in a warehouse/reporting table**, while Prometheus labels stay low-cardinality.

### Key Confounding Variables

- **Input:** row count, bytes, record width, file count, invalid rows, business-key distribution, gzip/compression ratio.
- **Business semantics:** validation, enrichment rules, event dedupe, API calls, number of output tables.
- **App runtime:** Java version, GC, CPU limits, heap, Spring Batch version, JDBC driver.
- **Parallelism:** worker count, `gridSize`, partition count, thread pools, chunk size.
- **Persistence:** DB instance, schema/indexes, connection pools, isolation level, hot keys, I/O capacity.
- **Infrastructure:** node size, noisy neighbors, network RTT, object storage, TLS, cold/warm caches.
- **Scheduling:** run time, data ingestion backlog, downstream rate limiting, maintenance windows.
- **Correctness:** skip/filter settings, `retryLimit`, `noRollback` exceptions, reader checkpoints.
- **Restart:** cold run vs. resumed run; chunks already committed earlier.

**Never pool 4-worker and 16-worker runs into one averaged baseline** when trying to detect regressions in a fixed configuration. To evaluate concurrency changes, use a **controlled experiment comparing two cohorts on equivalent workloads**.

## 6. Snapshots, Manifests, and Reproducibility

A useful benchmark relies on an identical immutable input set:

```text
snapshotId = invoices-2026-11-25-v1
recordCount = 5,000,000
fileCount = 420
totalBytes = 9.8 GiB
checksumManifest = SHA256(...)
schemaVersion = 3
invalidRows = 10,000
businessKeyDistribution = documented
```

Record the snapshot ID/version or hash—never just `/incoming/latest`. When comparing 4 vs. 12 workers, read the **exact same bytes** or a verified equivalent workload.

If sources contain PII, never log raw payloads or publish revealing checksums; store only necessary fingerprints in secured storage.

### File Skew Matters More Than Total Bytes

Two 10 GiB datasets can behave very differently:

- Dataset A: 1,000 files of ~10 MiB each.
- Dataset B: 9 small files + one 9.9 GiB file.

With one-file-per-partition, Dataset B creates a **straggler** where 15 workers finish early and one worker grinds through the giant file. Baselines must describe file-size/chunk-cost distributions, not just total row counts.

### Do Restarts Change the Baseline?

Keep these separate:

- **Fresh-start benchmark:** 100% unprocessed input.
- **Recovery benchmark:** X% committed, crash, then restart.
- **Full logical completion:** total elapsed time across all `JobExecution`s, downtime, and reconciliation for one `JobInstance`.

Three measurements answer three different questions. Never equate a short restart `execution duration` with full end-to-end completion time.

## 7. Collecting Metrics from Spring Batch 5.2

Spring Batch 5.2 exposes Micrometer timers under the `spring.batch` prefix:

| Micrometer metric | Type | Purpose |
| --- | --- | --- |
| `spring.batch.job` | Timer | `JobExecution` duration |
| `spring.batch.job.active` | Long-task timer | Currently active jobs |
| `spring.batch.step` | Timer | `StepExecution` duration |
| `spring.batch.step.active` | Long-task timer | Currently active steps |
| `spring.batch.item.read` | Timer | Item read duration |
| `spring.batch.item.process` | Timer | Item process duration |
| `spring.batch.chunk.write` | Timer | Chunk write duration |

This list follows [Spring Batch 5.2 Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html). These timers **do not automatically supply every KPI**, such as end-to-end goodput, retry attempt counts, DB lock waits, business mismatches, or a dedicated `commitCount` transaction metric.

### Reading Counters from StepExecution

Commonly used counters:

```java
stepExecution.getReadCount();
stepExecution.getWriteCount();
stepExecution.getFilterCount();
stepExecution.getReadSkipCount();
stepExecution.getProcessSkipCount();
stepExecution.getWriteSkipCount();
stepExecution.getCommitCount();
stepExecution.getRollbackCount();
```

**`commitCount` and `rollbackCount` do not equal successful/failed item counts**, nor `RetryTemplate` attempt counts; they reflect `StepExecution` transactions under framework semantics.

### Do Not Pull Timing from Only One Source

To compare end-to-end performance, clearly define:

- `JobExecution` start/end from `JobRepository`;
- an application stopwatch around measured work, using a monotonic clock for internal elapsed accuracy;
- queue/wait/launch/staging and quality-gate times;
- the schedule wall-clock window from start request to reconciled results.

The `spring.batch.job` timer does not automatically include scheduler wait times or post-job publishing unless those stages execute inside the job itself.

## 8. Capturing Run Summaries in Java with StepExecutionListener

A listener logs a **snapshot of end-of-step counters**—never turn a callback listener into an unbounded incrementing Counter:

```java
package com.example.batch.metrics;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public final class BaselineStepSummaryListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(BaselineStepSummaryListener.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        log.info(
            "metric=step_summary jobExecutionId={} stepExecutionId={} " +
            "stepName={} status={} read={} write={} filter={} " +
            "readSkip={} processSkip={} writeSkip={} " +
            "commit={} rollback={}",
            step.getJobExecutionId(),
            step.getId(),
            step.getStepName(),
            step.getStatus(),
            step.getReadCount(),
            step.getWriteCount(),
            step.getFilterCount(),
            step.getReadSkipCount(),
            step.getProcessSkipCount(),
            step.getWriteSkipCount(),
            step.getCommitCount(),
            step.getRollbackCount()
        );

        // Preserve existing ExitStatus.
        return null;
    }
}
```

Register it on a Batch 5.2 `StepBuilder`:

```java
return new StepBuilder("invoiceImportStep", jobRepository)
        .<Invoice, Invoice>chunk(200, transactionManager)
        .reader(reader)
        .writer(writer)
        .listener(baselineStepSummaryListener)
        .build();
```

**Listener boundaries:**

- `afterStep` may **not run** on `SIGKILL`, OOM, or node loss. Supplement collection from `JobExplorer`/JDBC `JobRepository`.
- The listener only logs a snapshot; never mutate `StepExecution.commitCount`/`VERSION` since the framework owns metadata.
- In partitioning, a **manager aggregate** can hold the sum of worker counters. Mixing manager and workers double-counts.
- Logging INFO on every chunk incurs heavy I/O on large workloads; log once per `StepExecution` and sample chunks if needed.
- In multi-threaded steps, shared listener beans must hold no unsafe mutable state. The snippet above uses only an immutable logger.

### Extending to Durable Run Reports

For large workloads, push persisted `JobRepository` counters, wall-clock timings, and business reconciliation into a **dedicated reporting table** via an idempotent exporter after `JobExecution` reaches a terminal state. Never inject custom metadata into `BATCH_STEP_EXECUTION`.

## 9. Reporting Table for Baselines: Record Full Context and Outcomes

PostgreSQL example:

```sql
CREATE TABLE batch_benchmark_run (
    job_execution_id BIGINT PRIMARY KEY,
    job_name VARCHAR(160) NOT NULL,
    cohort_key VARCHAR(160) NOT NULL,
    app_version VARCHAR(100) NOT NULL,
    scenario VARCHAR(60) NOT NULL,
    snapshot_id VARCHAR(200) NOT NULL,
    worker_count INTEGER NOT NULL CHECK (worker_count > 0),
    chunk_size INTEGER NOT NULL CHECK (chunk_size > 0),
    input_records BIGINT NOT NULL CHECK (input_records >= 0),
    input_bytes BIGINT NOT NULL CHECK (input_bytes >= 0),
    applied_valid_events BIGINT NOT NULL CHECK (applied_valid_events >= 0),
    elapsed_seconds DOUBLE PRECISION,
    rollback_count BIGINT,
    commit_count BIGINT,
    business_mismatch_count BIGINT,
    job_status VARCHAR(30) NOT NULL,
    quality_pass BOOLEAN NOT NULL,
    environment VARCHAR(80) NOT NULL,
    run_completed_at TIMESTAMPTZ,
    exporter_version VARCHAR(80) NOT NULL
);
CREATE INDEX idx_benchmark_baseline
    ON batch_benchmark_run (
        job_name, cohort_key, environment, run_completed_at
    );
```

This schema is a **reporting model**, not part of Spring Batch's `JobRepository`. Ensure you:

1. Use `job_execution_id` as the primary key so re-running the exporter never creates duplicate rows.
2. Version `cohort_key` rules; store extra context details in controlled metadata/JSON tables if needed.
3. Trust `applied_valid_events` only after reconciling real business output—never copy raw `writeCount` blindly for idempotent writers.
4. Store **`FAILED`/`STOPPED` runs** as well to track reliability, even though healthy throughput baselines filter to valid runs.
5. When `elapsed_seconds` is NULL or unmeasured, mark it missing—never force it to 0.
6. Exclude PII, tokens, and raw business event keys.
7. Tag corrections/backfill inputs under a separate scenario.
8. Record benchmark config version and environment to avoid silent baseline shifts after DB/JDK upgrades.

### Never Write One Row per Item into the Reporting Table

Across tens of millions of items, inserting a telemetry row per item slows down the benchmark itself. Record histograms/timers in instrumentation, then summarize counters and business outcomes at run end.

## 10. A Valid Baseline Needs Enough Runs

**One best run** is not a baseline; it may just be luck from warm caches and zero lock contention. For example, on the same workload and environment:

```text
Throughput (events/s) across 10 valid runs:
    9,800 10,050 9,900 10,100 9,750
    9,950 10,000 9,870 10,200 9,920
```

The median is near **9,935 events/s** (illustrative value); it captures the distribution center without being pulled by an outlier.

### Useful Statistics

| Statistic | What is it for? | Limitation |
| --- | --- | --- |
| Median | Center more robust than mean against outliers | Does not describe the tail |
| P10 throughput | Poor end of runs | Needs enough samples for stability |
| P90/P95 duration | Unusually slow runs | Very noisy with few runs |
| MAD | Robust spread around the median | Can be 0 if values are coarse/rounded |
| Coefficient of variation | Compares dispersion when distribution suits | Sensitive to outliers and near-zero means |
| Failure rate | Reliability via failed/total runs | Must include failed runs, never filter them out |
| Deadline miss rate | Ability to meet SLAs | Must keep deadline definition fixed |
| Reconciliation mismatch | Correctness | Never trade off for higher throughput |

### Median Absolute Deviation (MAD)

For values `x_i`:

\[
m=\operatorname{median}(x_i),\quad
\mathrm{MAD}=\operatorname{median}(|x_i-m|).
\]

To approximate standard deviation on roughly normal data, `1.4826 × MAD` is sometimes used. **Do not assume batch runtimes follow a normal distribution**; runs can be multimodal due to cold/warm caches or DB hiccups.

Build baselines from **valid runs in the same cohort** over a window short enough to reflect the current environment yet long enough for sufficient samples—e.g., 20–30 runs for daily jobs; when sample count is low, report **insufficient baseline** instead of faking an exact P99.

## 11. Static, Rolling, and Versioned Baselines

Three management styles:

| Baseline type | Advantage | Risk |
| --- | --- | --- |
| **Pinned baseline** from an approved release | Stable, easy to audit | Environment drifts over time |
| **Rolling baseline** over last 14–30 runs | Adapts to environmental drift | Can "learn" gradual regressions as normal |
| **Versioned cohort baseline** | Balances releases and scenarios | Requires metadata and lifecycle management |

**Recommendation for change validation:** Use a QA-approved pinned/reference baseline for release gates, alongside a rolling baseline for daily ops. If a rolling baseline steadily absorbs slower runs, dashboards can treat a creeping regression as the "new normal."

### Baseline Update Rules

Approve a new baseline only when:

- Sufficient valid runs pass quality gates;
- code, DB/JDK/infrastructure, and scenario changes are documented;
- runs are compared against the pinned baseline and SLOs;
- any regression/optimization trade-off is reviewed;
- version, approver, effective date, and rollback criteria are recorded.

Never let failed jobs or corrupted data update a baseline and make tomorrow's gate easier to pass.

## 12. Designing Directional Regression Thresholds with a Noise Floor

Suppose baseline median throughput is `10,000 events/s` and a candidate achieves `8,800 events/s`.

For **higher-is-better**:

\[
d_q = \frac{q_{\mathrm{baseline}}-q_{\mathrm{candidate}}}
{q_{\mathrm{baseline}}}.
\]

\[
d_q=\frac{10000-8800}{10000}=0.12=12\%.
\]

For **lower-is-better**, e.g., baseline duration 1,000 s vs. candidate 1,140 s:

\[
d_t=\frac{t_{\mathrm{candidate}}-t_{\mathrm{baseline}}}
{t_{\mathrm{baseline}}}=14\%.
\]

### Combining Relative and Absolute Thresholds

An illustrative rule:

```text
WARN throughput:
    candidate_goodput < baseline_median × 0.90
    AND absolute_loss > 300 events/s
    AND comparisons share cohort + enough samples

FAIL throughput:
    candidate_goodput < baseline_median × 0.80
    OR violates business minimum throughput

FAIL correctness:
    business_mismatch_count > 0
```

If a baseline is only 20 events/s, losing 2 events/s is 10% yet may sit well within measurement noise—hence the **absolute floor** and business guardrails.

If a baseline is 10,000 events/s, an 8% drop (800 events/s) can still matter operationally even before hitting 10%; evaluate SLOs and impact independently.

### Noise-Aware Thresholds: Don't Just Pick Round Numbers

A robust upper bound for higher-is-worse metrics:

\[
U=\max\left(m(1+r),\;m+k\cdot \mathrm{MAD},\;m+a\right)
\]

Where:

- `m` is baseline median;
- `r` is relative tolerance;
- `a` is absolute tolerance (in metric units);
- `k` is the noise multiplier reducing false positives.

If candidate `x > U`, treat it as a **regression signal**, then verify cohort, sample quality, correctness, and resources. This formula is an **engineering policy**, not a statistical proof of causality. For higher-is-better, use the symmetric lower bound:

\[
L=\min\left(m(1-r),\;m-k\cdot \mathrm{MAD},\;m-a\right).
\]

Warning condition: `x < L`. Bounds **never replace SLOs**; a baseline already worse than the SLA cannot serve as an acceptable target.

> **Choose rule semantics explicitly:** Using `max` on an upper bound or `min` on a lower bound means **alerting only when all configured tolerances are exceeded**. If the goal is early detection of any risk, use `OR` logic or tighter thresholds with review; state this explicitly in policy rather than changing it silently during implementation.

## 13. Quantitative Example: From Baseline to Regression Verdict

Given a valid baseline for `invoiceImport` in cohort 8 workers, `chunk(200)`, 5 million records:

| Metric | Baseline median | MAD | Candidate A | Candidate B |
| --- | ---: | ---: | ---: | ---: |
| Goodput, events/s | 10,000 | 120 | 9,650 | 8,800 |
| End-to-end duration, s | 500 | 12 | 515 | 585 |
| P95 chunk duration, ms | 350 | 20 | 370 | 690 |
| Rollback pressure | 0.5% | 0.2 pp | 0.7% | 6.0% |
| Business mismatch | 0 | 0 | 0 | 0 |
| Job status | COMPLETED | — | COMPLETED | COMPLETED |

This is a **hypothetical table**; MAD is computed over the **distribution of run-level values**, not across chunks of one run.

Illustrative policy:

```text
Goodput: lower bound = min(
    baseline × (1 - 0.10),
    baseline - 3×MAD,
    baseline - 300 events/s
)

Duration: upper bound = max(
    baseline × (1 + 0.10),
    baseline + 3×MAD,
    baseline + 30 seconds
)

Rollback guardrail:
    pressure > 3% ⇒ WARN/FAIL per workload policy

Correctness:
    mismatches > 0 ⇒ FAIL immediately
```

Calculations:

\[
L_q = \min(9000,9640,9700)=9000\ \text{events/s}
\]

\[
U_t = \max(550,536,530)=550\ \text{s}
\]

- **Candidate A:** goodput 9,650 ≥ 9,000, duration 515 ≤ 550; quality PASS. No regression signal under the illustrative rule.
- **Candidate B:** goodput 8,800 `<` 9,000, duration 585 > 550; rollback pressure 6% breaches guardrail. **Strong regression signal** requiring investigation even though `BatchStatus` is still `COMPLETED`.

This **does not yet prove** code caused it. Concluding 12 workers caused the slowdown requires comparable input/DB state and controlled concurrency. Nor should you judge from a single candidate run when baseline variance is high.

### Threshold != Quality Gate

If Candidate A produced even one duplicate financial effect, the outcome must **FAIL correctness**, even if every performance metric looks great.

## 14. PostgreSQL: Computing Median and MAD from the Reporting Table

Never modify `JobRepository` just to compute baselines. Using `batch_benchmark_run` from section 9, query only **healthy** runs in the same cohort:

```sql
WITH eligible AS (
    SELECT
        job_execution_id,
        (applied_valid_events::double precision
            / NULLIF(elapsed_seconds, 0)) AS goodput
    FROM batch_benchmark_run
    WHERE job_name = :job_name
      AND cohort_key = :cohort_key
      AND environment = :environment
      AND scenario = 'fresh'
      AND quality_pass = TRUE
      AND job_status = 'COMPLETED'
      AND business_mismatch_count = 0
      AND elapsed_seconds > 0
      AND run_completed_at >= :window_start
      AND run_completed_at < :candidate_start
),
median_result AS (
    SELECT
        COUNT(*) AS sample_count,
        percentile_cont(0.5) WITHIN GROUP
            (ORDER BY goodput) AS median_goodput
    FROM eligible
)
SELECT sample_count, median_goodput
FROM median_result;
```

**This is PostgreSQL SQL with application named bind parameters**, not literal SQL to run unedited in `psql` without binding values. Release, hardware, DB version, and row-size bucket filters can be encoded in `cohort_key` or joined via dimension tables.

Compute MAD cleanly in two steps:

```sql
WITH eligible AS (
    SELECT
        applied_valid_events::double precision
            / NULLIF(elapsed_seconds, 0) AS goodput
    FROM batch_benchmark_run
    WHERE job_name = :job_name
      AND cohort_key = :cohort_key
      AND environment = :environment
      AND scenario = 'fresh'
      AND quality_pass = TRUE
      AND job_status = 'COMPLETED'
      AND business_mismatch_count = 0
      AND elapsed_seconds > 0
      AND run_completed_at >= :window_start
      AND run_completed_at < :candidate_start
),
center AS (
    SELECT percentile_cont(0.5) WITHIN GROUP
               (ORDER BY goodput) AS median_goodput
    FROM eligible
),
deviations AS (
    SELECT ABS(e.goodput - c.median_goodput) AS deviation
    FROM eligible e CROSS JOIN center c
)
SELECT
    (SELECT COUNT(*) FROM eligible) AS sample_count,
    (SELECT median_goodput FROM center) AS median_goodput,
    percentile_cont(0.5) WITHIN GROUP
        (ORDER BY deviation) AS mad_goodput
FROM deviations;
```

**Safety conditions when using results:**

- `sample_count` must meet the policy minimum before computing thresholds.
- Never turn `NULL` median/MAD from zero samples into "no regression."
- Never include candidate runs inside the baseline they are compared against (**data leakage**).
- When multiple versions run in parallel, separate `app_version` or the pinned baseline version.
- Fix `window_start`/`candidate_start` before computing—never shift windows to get desired outcomes.
- Querying medians from the reporting table yields **per-run** centers, not cluster-wide chunk percentiles.

### Baseline Filtering Must Not Hide Reliability

Filtering performance baselines to `COMPLETED` runs makes sense when comparing completed throughputs, **provided a separate reliability metric tracks failures**. A release with 30% `FAILED` runs and 70% fast successes is never an optimization.

## 15. Java 17: Typed Regression Gate Without Fragile String Comparisons

Pure-Java evaluator easy to unit-test with zero direct dependency on `JobRepository`:

```java
package com.example.batch.metrics;

public final class RegressionGate {

    public enum Direction {
        HIGHER_IS_BETTER, LOWER_IS_BETTER
    }

    public enum Verdict {
        PASS, REGRESSION, INSUFFICIENT_BASELINE, INVALID_SAMPLE
    }

    public record Baseline(
            long healthyRuns,
            double median,
            double mad) {}

    public record Rule(
            Direction direction,
            long minHealthyRuns,
            double relativeTolerance,
            double absoluteTolerance,
            double noiseMultiplier) {}

    public record Result(
            Verdict verdict,
            double observed,
            double threshold) {}

    public static Result evaluate(
            Baseline baseline, Rule rule, double candidate) {

        if (baseline.healthyRuns() < rule.minHealthyRuns()) {
            return new Result(
                    Verdict.INSUFFICIENT_BASELINE,
                    candidate, Double.NaN);
        }

        if (!Double.isFinite(baseline.median())
                || baseline.median() <= 0
                || !Double.isFinite(baseline.mad())
                || baseline.mad() < 0
                || !Double.isFinite(candidate)
                || candidate < 0
                || rule.relativeTolerance() < 0
                || rule.absoluteTolerance() < 0
                || rule.noiseMultiplier() < 0) {
            return new Result(
                    Verdict.INVALID_SAMPLE, candidate, Double.NaN);
        }

        double center = baseline.median();
        double spread = baseline.mad();

        if (rule.direction() == Direction.HIGHER_IS_BETTER) {
            double threshold = Math.max(0.0,
                    Math.min(
                        center * (1.0 - rule.relativeTolerance()),
                        Math.min(
                            center - rule.noiseMultiplier() * spread,
                            center - rule.absoluteTolerance())));
            return new Result(
                    candidate < threshold
                        ? Verdict.REGRESSION : Verdict.PASS,
                    candidate, threshold);
        }

        double threshold = Math.max(
                center * (1.0 + rule.relativeTolerance()),
                Math.max(
                    center + rule.noiseMultiplier() * spread,
                    center + rule.absoluteTolerance()));

        return new Result(
                candidate > threshold
                    ? Verdict.REGRESSION : Verdict.PASS,
                candidate, threshold);
    }

    private RegressionGate() {}
}
```

Usage:

```java
var baseline = new RegressionGate.Baseline(
        24, 10_000.0, 120.0);

var rule = new RegressionGate.Rule(
        RegressionGate.Direction.HIGHER_IS_BETTER,
        20, 0.10, 300.0, 3.0);

var evaluation = RegressionGate.evaluate(
        baseline, rule, 8_800.0);

// evaluation.verdict() = REGRESSION
// evaluation.threshold() = 9_000.0
```

**Key limitations of this snippet:**

1. The evaluator only consumes **normalized same-cohort metrics**. It knows nothing of `JobInstance`/`StepExecution` identity or business correctness.
2. `PASS` on one metric does not prove the run passed all SLOs; quality, deadlines, and other metrics must be checked independently.
3. For zero-target counters like `mismatchCount` where baseline median is 0, write a dedicated zero-tolerance rule instead of using multiplicative/relative formulas.
4. The snippet does not check `rule.direction() == null`; production DTOs/configs should enforce validation and unit tests.
5. Version rule parameters and never alter them mid-experiment.
6. Evaluating a single `candidate` run risks false alarms; CI should use repeated runs or controlled A/B setups.
7. `Double.NaN` acts as an internal sentinel; map it to explicit status/reason strings when serializing JSON rather than emitting `NaN`.

### Do Not Infer Statistical Confidence from One Comparison

A median/MAD threshold is an **engineering heuristic**, not a statistical proof that a code change caused a regression. Add bootstrap confidence intervals, proper tests, and effect sizes when needed—yet never use a p-value to excuse a clear correctness or SLO breach.

## 16. P95/P99: Never Average Worker Percentiles

A common mistake when scaling Spring Batch:

```text
Worker A: P95 chunk = 200 ms
Worker B: P95 chunk = 800 ms
Dashboard: avg(p95_A, p95_B) = 500 ms  ← NOT cluster-wide P95
```

Percentiles **do not combine linearly**. If worker A ran 200,000 chunks and worker B ran 100, averaging the two P95s is wildly distorted.

### Micrometer Timers and Prometheus Histograms

Per Spring Batch 5.2 docs, `spring.batch.chunk.write` is provided. Yet **Prometheus histogram bucket series do not exist automatically just because a `Timer` exists**: enable histogram/distribution config in Micrometer/the exporter.

Illustrative custom timer example:

```java
package com.example.batch.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class ChunkLatencyMeter {

    private final Timer timer;
    private final MeterRegistry registry;

    public ChunkLatencyMeter(MeterRegistry registry) {
        this.registry = registry;
        this.timer = Timer.builder("app.batch.chunk.duration")
                .description("Observed time of a chunk work unit")
                .tag("job.name", "invoiceImport")
                .tag("step.name", "importWorker")
                .publishPercentileHistogram()
                .register(registry);
    }

    public <T> T time(Callable<T> operation) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        try {
            return operation.call();
        } finally {
            sample.stop(timer);
        }
    }
}
```

**Note:** This sample uses the injected `MeterRegistry` for both `Timer.start(registry)` and registering the timer; never mix two different registries. Measure one clearly defined unit of work—do not double-wrap Spring Batch's built-in timer and treat them as two independent metrics.

PromQL example with **classic histograms enabled**:

```promql
histogram_quantile(
  0.95,
  sum by (le, job_name, step_name) (
    rate(app_batch_chunk_duration_seconds_bucket[10m])
  )
)
```

Metric names and labels depend on registry/naming conventions; **verify at `/actuator/prometheus` or your live exporter endpoint**. Native histograms use different PromQL syntax and series representation—never copy classic bucket queries blindly across all backends.

**Never use:**

```promql
avg(app_batch_chunk_duration_seconds{quantile="0.95"})
```

as "cluster-wide P95." Prometheus documentation explains why summary quantiles cannot be aggregated, whereas histogram buckets can be summed after `rate` when bucket boundaries match.

### Chunk P95 Differs from Job Duration P95

- `p95 chunk write` captures writer tail latency, omitting read, process, transaction commit, and queue time.
- `p95 full chunk` needs a span covering the full chunk.
- `p95 JobExecution duration` requires **many `JobExecution`s** for sufficient samples, never a single job.
- `max partition duration` usually governs manager completion time when one partition straggles.

Never mash worker, job, and source-file P95s into an un-scoped "latency P95."

## 17. Multi-Threaded Step: Speedup, Efficiency, and Bottlenecks

When varying worker count, evaluate a **scaling experiment** separately from regressions on a fixed config.

On the same input:

\[
\mathrm{speedup}(p)=\frac{T(1)}{T(p)},
\quad
\mathrm{efficiency}(p)=\frac{\mathrm{speedup}(p)}{p}.
\]

Example:

| Workers | Elapsed (s) | Speedup vs. 1 | Efficiency |
| ---: | ---: | ---: | ---: |
| 1 | 2,400 | 1.00× | 100% |
| 4 | 700 | 3.43× | 85.7% |
| 8 | 420 | 5.71× | 71.4% |
| 16 | 390 | 6.15× | 38.5% |

**Hypothetical** numbers. Raising 8 to 16 workers shaves only 30 seconds while consuming far more resources and potentially increasing DB contention.

### Do Not Call 16 Workers a "Regression" Just Because Efficiency Drops

Efficiency naturally declines with serial portions, coordination overhead, or DB limits. Define your **optimization objective**:

- Minimize elapsed time?
- Maximize events/s/cost?
- Keep DB utilization below 50% for online traffic?
- Keep rollback pressure low for safe restarts?
- Meet the deadline with the fewest workers?

If 8 workers already meet the deadline with 30% CPU margin and zero DB pool exhaustion, it may beat 16 workers even if 16 is slightly faster.

### Counter Interplay

If raising workers causes:

```text
rollbackCount     ↑↑
deadlock_count    ↑
db_lock_wait      ↑
p95 chunk latency ↑
goodput           ↓
```

suspect **contention, hot keys, or lock ordering**. Still, `StepExecution` commit/rollback counts are **not** exact retry counts; log exception families, SQLSTATEs, and retry attempts separately.

## 18. Partitioning: Stragglers and Manager Double-Counting

Partitioning typically uses a `manager StepExecution` aggregating worker `StepExecution` counters. With `DefaultStepExecutionAggregator`, `commitCount`, `rollbackCount`, and similar counters are **summed from children** into the manager.

Example:

```text
fileManager              writeCount=1,000,000 (aggregate)
fileWorker:partition0    writeCount=250,000
fileWorker:partition1    writeCount=250,000
fileWorker:partition2    writeCount=250,000
fileWorker:partition3    writeCount=250,000

Wrong: SUM(5 rows) = 2,000,000
Right for Batch output in this example: 1,000,000
```

When comparing job goodput or rollback pressure against a baseline, **pick one aggregation level**:

1. Use the manager aggregate **after completion**, if semantics match.
2. Or sum **only verified worker leaves**, excluding the manager.
3. Across multiple `JobExecution`s of one `JobInstance`, state explicitly whether attempts/replays are included.

### Critical Path Matters More Than Average Worker Duration

```mermaid
flowchart LR
    M["Manager 8 partitions"] --> A["P0: 4 min"]
    M --> B["P1: 4 min"]
    M --> C["P2: 5 min"]
    M --> D["P3: 19 min"]
    D --> END["Manager waits for slowest partition"]
```

If overall chunk P95 stays unchanged while one huge partition file takes 19 minutes, total job elapsed still regresses. Baseline:

- `max(partition_elapsed)`;
- P95 partition duration **when enough partitions exist**;
- rows/bytes per partition and skew ratio;
- worker utilization and queue wait time;
- dispatcher/`JobRepository` overhead.

A partition with more rows is not necessarily slower due to code; normalize by bytes, record complexity, or skew analysis.

## 19. Remote Chunking and Remote Partitioning: Separate Network Faults from Compute

In remote processing, end-to-end throughput depends on **coordination and middleware**, not only `ItemProcessor`/`ItemWriter` logic.

```mermaid
flowchart TD
    SRC["Reader / manager"] --> Q1["Outbound broker queue"]
    Q1 --> W["Remote workers<br/>read/process/write"]
    W --> Q2["Reply / ACK path"]
    Q2 --> M["Manager aggregates results"]
    W --> DB[("Business DB")]
    M --> JR[("JobRepository")]
```

Baseline at minimum:

| Scope | Metrics to baseline |
| --- | --- |
| Manager | Read throughput, created requests, reply wait time |
| Broker | Queue backlog, delivery latency, redelivery count, DLQ |
| Worker | Processing/writing P95, active workers, DB waits |
| Business DB | Committed applied events, locks, connection pools |
| Correlation | Request/reply timeouts, duplicates, uncertain outcomes |
| `JobRepository` | `StepExecution` updates, metadata transaction waits |
| Recovery | Retries, restarts, lease/fencing events |

**Never treat manager `StepExecution.rollbackCount` as total worker DB rollbacks** when workers write in independent transactions. Nor treat broker ACK counts as successful business events.

### Lost Replies Can Cause "Phantom Regressions" on Message Metrics

A worker commits to the business DB and loses its response. The broker redelivers the chunk, raising request counts while real goodput stays unchanged thanks to an idempotent writer. Looking only at messages processed makes the system appear faster (handling more messages) while producing **zero extra business effects**.

When setting remote-processing thresholds:

- Prioritize reconciled goodput.
- Simultaneously watch `redelivery / unique business effects`.
- Add guardrails on duplicate/no-op/reconcile backlogs.
- Measure true time-to-terminal of `JobExecution` and in-flight workers.
- Never lower thresholds by measuring only `COMPLETED` workers and ignoring slow/failing ones.

## 20. Controlled Comparisons: Paired Runs and Canaries

Changes like worker count, chunk size, or JDBC fetch size should follow an experimental design.

### Illustrative A/B Experiment

```text
A = QA-approved baseline config, 8 workers
B = candidate change under test, 12 workers

Hold constant:
    input snapshot and version
    business rules
    database schema/indexes
    hardware/cgroup limits
    upstream/downstream quotas
    JobParameters business identity per controlled test run
    isolated cleanup/output namespace

Execute:
    warm-up per protocol
    alternate A and B or randomize order
    repeat enough runs
    capture throughput, latency, rollbacks, resources, quality
    decide using pre-committed policy
```

An **ABBA** or randomized design reduces cache/warm-DB bias, yet **does not guarantee zero variance**. When runs contend on the same DB/broker, they are not independent; run sequentially in isolated environments or measure interference explicitly.

### Production Canaries

For jobs with side effects, versions A and B cannot process the **exact same business events** into the same output just to compare speed. Options:

- Run **read-only/dry-run shadows** with isolated output and no publishing;
- Split **non-overlapping** business keys/ranges with stratification and separate metrics;
- Replay production-like/anonymized snapshots in a staging environment;
- Roll out B on a small cohort/window with fast rollback and tight guardrails.

Benchmark environments using real data must obey security policies—never copy sensitive data to uncontrolled environments.

### Guardrail Decision Order

1. Source/target correctness, schemas, idempotency, reconciliation.
2. Reliability, exhausted retries, failures/timeouts/deadlines.
3. Resource safety: DB lock contention, CPU/memory/connection pools.
4. Throughput/latency/cost vs. baseline.
5. On regression: roll back the release or lower concurrency/chunk size per root cause.

A release that runs 15% faster while dropping 0.01% of transactions **fails**.

## 21. Release Gate: PASS, WARN, FAIL, and INSUFFICIENT_DATA

For regression thresholds to matter, every verdict must map to a deterministic action.

```mermaid
flowchart TD
    IN["Candidate run(s) + metadata"] --> Q{"Correctness and<br/>reconciliation PASS?"}
    Q -->|No| F["FAIL: block release/publish"]
    Q -->|Yes| V{"Same cohort, complete<br/>metrics, enough baseline samples?"}
    V -->|No| U["INSUFFICIENT_DATA:<br/>run benchmark / manual review"]
    V -->|Yes| S{"SLO or hard resource<br/>guardrail breached?"}
    S -->|Yes| F
    S -->|No| T{"Perf regression threshold?"}
    T -->|No| P["PASS"]
    T -->|Single-run mild signal| W["WARN + monitor / reproduce"]
    T -->|Repeated / high impact| F
```

| Verdict | Typical condition | Decision |
| --- | --- | --- |
| **PASS** | Quality PASS, enough samples, zero guardrail breaches, metrics within bounds | Safe to proceed with release |
| **WARN** | Mild signal, single anomalous run, insufficient causal proof | Re-run comparison, watch canary |
| **FAIL** | Correctness error, hard SLO breach, resource exhaustion, or reproducible regression | Block/revert/optimize before rollout |
| **INSUFFICIENT_DATA** | Missing baseline, non-comparable data, sparse time series | Never auto-promote as PASS |
| **INVALID** | Zero duration, negative counters, snapshot mismatch, broken exporter | Fix measurement pipeline first |

**A sound pipeline does not force everything into PASS/FAIL.** When only 2 samples exist and the rule requires 20, the right verdict is **insufficient data**, not "no regression."

### Sample Policy as Configuration

```yaml
metricPolicy:
  version: "benchmark-v4"
  cohort: "invoiceImport/local-partitioning/8w/200c"
  healthyBaselineRunsMin: 20
  comparison:
    primary: businessGoodputPerSecond
    direction: higher-is-better
    relativeTolerance: 0.10
    absoluteTolerance: 300.0
    madMultiplier: 3.0
  hardGuards:
    businessMismatchCount: 0
    requireJobStatus: COMPLETED
    requireQualityPass: true
    endToEndDeadlineSeconds: 900.0
    rollbackPressureMax: 0.03
  confirmation:
    warningOnOneBadRun: true
    failOnConsecutiveBadRuns: 2
  actions:
    fail: block-release
    insufficient: manual-review
```

This YAML is an **illustrative standalone policy example**, **not a built-in Spring Batch schema**. Your app must implement its own parser/validator and versioning. In practice, breaching a hard guardrail on even a single run should fail immediately rather than waiting for two runs.

### Avoid "Lowering Thresholds to Make Dashboards Green"

Changing a threshold after watching a candidate fail is **post-hoc tuning**. If criteria genuinely need updating for a new workload/architecture, create a new policy version with rationale, reviewers, and an independent baseline/experiment.

## 22. Operational Alerts Differ from CI Regression Gates

A **CI/release gate** tests a candidate against a controlled benchmark/reference. **Production alerts** watch a live system amid constantly changing conditions. Both serve distinct purposes.

| Context | When measured | Action |
| --- | --- | --- |
| PR performance test | Repeatable test environment | Warn developer, inspect candidate |
| Pre-release benchmark | Standardized dataset & infrastructure | PASS/WARN/FAIL release gate |
| Production canary | Live workload, limited blast radius | Halt rollout/rollback if guardrails breach |
| Nightly operations | Natural run-to-run variance | Compare vs. cohort and SLO, triage |
| Long-term capacity planning | Weeks/months | Track drift, headroom, and cost |
| Incident investigation | When a job fails/times out | Correlate metrics, logs, traces, and DB |

### Alerts Need Sufficient Evidence

Illustrative policy:

```text
1. If mismatchCount > 0
     → critical, block publish

2. If JobExecution.status = FAILED
     → investigate; do not automatically assume perf regression

3. If quality PASS and 2 of last 3 healthy runs:
       goodput < threshold
       AND DB lock wait rose or chunk P95 worsened
     → performance regression warning/incident

4. If baseline sample count is low
     → insufficient data; do not mark false PASS
```

These are **illustrative rules**, not Spring Batch defaults.

### Multiplicity and Alert Fatigue

Checking 100 metrics every minute with hair-trigger thresholds causes random breaches. Cut noise by:

- Picking a few **primary KPIs** and using secondary metrics for explanation.
- Requiring minimum sample counts/cycles.
- Using hysteresis (distinct trigger/clear thresholds) and cooldowns.
- Separating hard correctness guardrails from performance anomalies.
- Avoiding repeat notifications on every poll of the same `JobExecution`.
- Auditing rule versions and thresholds over time.

**Never wait for multiple occurrences** on data loss, duplicate side effects, or data leaks—those are hard failures, not statistical noise.

## 23. Regression Triage: From Metrics to Root Cause

An investigation should verify **comparability** first, then resource signals.

### Step 1 — Verify Cohort and Measurements

- Did the candidate use the same input snapshot or comparable adjusted workload?
- Did SQL schemas/indexes, drivers, JVM, memory limits, or database class change?
- Did input records/bytes/file sizes shift significantly?
- Was the job restarted or genuinely a fresh run?
- Did the writer hit more duplicate no-ops?
- Do sample counts and timers/histograms have enough data?
- Were manager partition counts double-counted with workers?

### Step 2 — Pinpoint the Bottleneck

| Signal | Hypothesis to test | Next measurements |
| --- | --- | --- |
| Goodput drops, worker CPU low | DB/network waits | Pool pending, DB waits, broker queues |
| Goodput drops, CPU 100% | CPU-bound processor/serialization | Profiling, allocations, GC |
| Rollback pressure + deadlocks rise | Contention / hot keys | Lock graphs, SQLSTATEs, update ordering |
| Writer P95 rises while read latency stays steady | Slow sink | Query plans, indexes, batch size |
| Read throughput drops, high staging waits | File/object storage | GET latency, bytes/s, file counts |
| One partition drags abnormally long | Skew/straggler | Max partition duration, bytes/partition |
| Memory/GC pauses rise | Object churn / oversized chunks | Heap, GC pauses, allocation profiles |
| Message redeliveries rise | Lost ACKs/replies/worker failures | Broker timeouts, worker TX outcomes |
| Step `writeCount` rises while goodput stays flat | Replays/duplicate no-ops | Unique business effects, idempotency ledger |
| Job duration rises while chunk P95 holds steady | Launch/queue/metadata/quality stage | End-to-end timeline |

Never infer **causality** just because two charts rise together: lock waits and rollbacks can both stem from a third cause, or rollbacks can fuel extra lock load. Inspect SQL traces, event sources, and test lowering concurrency in a controlled experiment.

### Step 3 — Choose Verifiable Remediations

- Lower worker count if the DB is the bottleneck.
- Fix keys/indexes and lock ordering rather than raising retries endlessly.
- Partition by business key rather than file if hot keys cause contention.
- Use immutable input snapshots and fix skew/reader state.
- Separate external HTTP side effects from chunk transactions via outbox/idempotency.
- Add rate limits or backpressure when downstream saturates.
- Tune chunk size using P99 transaction times and latencies—not averages alone.
- Fix correlation/ACK/reply protocols when remote chunking creates duplicate work.
- After any fix, **re-measure using the exact same cohort/benchmark protocol** and verify correctness.

## 24. CI Benchmark Pipelines and Reproducibility

A performance-testing pipeline should include:

```mermaid
flowchart LR
    CODE["Candidate commit / artifact"] --> ENV["Provision comparable environment"]
    ENV --> DATA["Restore immutable dataset<br/>schema + indexes"]
    DATA --> WARM["Warm-up per protocol"]
    WARM --> RUN["Repeated A/B runs"]
    RUN --> CAPTURE["Capture JobExplorer, Micrometer,<br/>DB and business outcomes"]
    CAPTURE --> QUAL{"Quality/reconciliation PASS?"}
    QUAL -->|No| FAIL["FAIL"]
    QUAL -->|Yes| METRIC["Aggregate matched cohorts"]
    METRIC --> GATE["Versioned regression policy"]
    GATE --> REPORT["Report PASS/WARN/FAIL/INSUFFICIENT"]
```

### Artifacts to Retain for Audits

1. Commit hash/container digest, JDK/Spring Batch/driver versions.
2. Database schema migration version, index snapshot, and instance class.
3. Dataset manifest/hash, record/byte/file counts, skew profile.
4. Identifying vs. non-identifying `JobParameters`, `JobInstance`/`JobExecution` IDs.
5. Worker count, chunk size, `gridSize`, thread pools, pool sizes, retry/backoff policy.
6. Raw elapsed durations, counters, histogram buckets, and resource metrics.
7. Business reconciliation result.
8. Baseline policy ID, thresholds, and sample count.
9. Verdict/reviewer and incident links.
10. Reproduction commands/configs (with zero credentials).

### Example Machine-Readable Output Report

```json
{
  "cohort": "invoiceImport/local-partitioning/8w/200c",
  "candidateVersion": "release-2026-11-B",
  "baselineVersion": "release-2026-11-A",
  "healthyBaselineRuns": 24,
  "candidateRepeats": 5,
  "quality": {
    "status": "PASS",
    "businessMismatchCount": 0
  },
  "metrics": {
    "businessGoodputPerSecond": {
      "baselineMedian": 10000.0,
      "candidateMedian": 8800.0,
      "lowerThreshold": 9000.0,
      "verdict": "REGRESSION"
    }
  },
  "overallVerdict": "FAIL",
  "policyVersion": "benchmark-v4"
}
```

This is an **illustrative report schema**, not output generated by a built-in Spring Batch command.

### Prevent Benchmarks from Mutating Real Data

When running the same dataset repeatedly, use:

- a test DB/sink with snapshot resets;
- a separate output namespace per test run;
- or an idempotent replayable business model with reconciliation;
- and never trigger destructive/billing/payment side effects during benchmarks.

A benchmark full of duplicate no-ops because old outputs were left behind will **fail to measure** real fresh-run write costs.

## 25. Fault Injection and Exercises

**Exercise A — Baseline vs. SLO.** 20 healthy runs have a median of 100 minutes while the SLA requires completion within 60 minutes. A 95-minute candidate shows no regression against baseline—what is the release decision? Explain.

**Exercise B — Defining Cohorts.** Pick the cohort fields for a large CSV ingestion job with a PostgreSQL writer running 1/4/8 workers and `chunk(100/500)`. Explain why worker count must be recorded in configuration.

**Exercise C — Same Bytes, Different File Distribution.** Two 10 GiB snapshots have different file-size skew. Measure max partition duration, total duration, queue wait, and bytes/s. Design a normalized comparison.

**Exercise D — Median.** Given the 10 throughput values in section 10, compute the median and MAD. Explain why a single best run of 10,200 events/s cannot be the sole baseline.

**Exercise E — Higher-is-Better Regression.** Baseline median 10,000 events/s, relative tolerance 10%, absolute 300, MAD 120, k=3. Compute the lower bound and evaluate candidate 8,800.

**Exercise F — Lower-is-Better Regression.** Baseline duration 500 s, MAD 12, relative 10%, absolute 30 s, k=3. Compute the upper bound and evaluate candidate 585 s.

**Exercise G — Missing Baseline.** A new cohort has only 3 healthy runs while policy requires at least 20. The verdict must be `INSUFFICIENT_DATA`; design the manual review / additional benchmark workflow.

**Exercise H — Data Quality Guardrail.** A candidate runs 30% faster yet drops 12 mandatory events. The gate must fail; design a reconciliation query independent of `writeCount`.

**Exercise I — Retries and Rollbacks.** Induce rising DB deadlocks as worker count increases. Observe `rollbackCount`, SQLSTATE `40P01`, writer P95, lock waits, and goodput. Never equate `rollbackCount` with retry attempts.

**Exercise J — Micrometer Baseline.** Enable `spring.batch.job`, `spring.batch.step`, and `spring.batch.chunk.write`. Verify live timer names/labels at the exporter without assuming histogram buckets exist by default.

**Exercise K — Cluster-Wide P95.** Two workers have different sample counts. Prove `avg(worker_p95)` does not yield true combined P95; enable compatible histogram buckets and write PromQL `histogram_quantile`.

**Exercise L — Partition Manager Double-Counting.** Read manager and child partition counters, then compare `SUM(all StepExecution rows)` against `SUM(worker leaves)`. Identify the right aggregation level for dashboards.

**Exercise M — Straggler.** Create one file 20× larger than the rest. Measure max partition elapsed and critical path before/after rebalancing partitions. Do not look only at average partition throughput.

**Exercise N — Remote Chunking Redelivery.** Worker commits to DB then drops its reply; broker redelivers the chunk. Compare message throughput, worker CPU, and **unique business goodput**. Propose a retry-amplification guardrail.

**Exercise O — Paired A/B.** Run 8 vs. 12 workers on the same immutable snapshot with DB reset per run. Repeat A/B/B/A or randomized ordering, log environment/cache/GC, and state confidence limits.

**Exercise P — Cold/Warm Baselines.** Run the same input after cold start and after warm-up. Show how mixing both inflates MAD and desensitizes thresholds.

**Exercise Q — Restart Metrics.** `JobExecution` 1 `FAILED` after committing 80%; `JobExecution` 2 finishes the remainder. Compare restart duration against full logical `JobInstance` duration and explain why it must not share a fresh-run baseline.

**Exercise R — Drift.** A rolling median drops 2% per week for 8 weeks due to rising DB latency. Compare against the pinned baseline to catch the "slow regression" masked by the rolling baseline.

**Exercise S — Alert Fatigue.** Simulate 50 metrics with sensitive thresholds over few samples. Design primary KPIs, hysteresis, cooldowns, and volume thresholds without delaying hard correctness alerts.

**Exercise T — Capacity.** Compute speedup/efficiency from the 1/4/8/16 worker table in section 17. Pick a config meeting the deadline at reasonable resource cost rather than chasing lowest elapsed time alone.

**Exercise U — Exporter Duplication.** The job report exporter runs twice after a network timeout. Ensure `batch_benchmark_run` uses execution ID as primary key with idempotent upsert so no duplicate baseline samples are created.

**Exercise V — Benchmark Reproduction.** Change JDBC fetch size while holding workload and all other settings constant; inspect read latency, DB round-trips, GC, and end-to-end goodput before and after.

**Exercise W — Hard Deadline.** A candidate stays within throughput thresholds yet finishes past the window's hard deadline. Issue a verdict and plan to cut tail latency/overlap.

**Exercise X — Incident Runbook.** A candidate shows 15% lower throughput, 2× higher writer P95, and 10× higher rollback pressure. Build an investigation sequence from cohort → snapshot → database locks → concurrency → retries → quality gates → controlled mitigation.

### Acceptance Checklist

- [ ] Baselines have a **cohort key** and version—never a single best run.
- [ ] Datasets/manifests/versions are immutable, recording record/byte/file counts and skew.
- [ ] KPI units and `JobExecution`/`StepExecution`/partition/worker scopes are explicit.
- [ ] `writeCount` is distinguished from distinct business effects.
- [ ] Minimum baseline sample counts and missing/invalid value handling are defined.
- [ ] Fresh runs are never pooled with resumed/restarted runs.
- [ ] Regression thresholds include direction, relative/absolute tolerances, and noise policies.
- [ ] SLOs and correctness guardrails remain independent of baselines.
- [ ] P95/P99 values are never averaged across workers.
- [ ] Histogram buckets/PromQL match the live exporter configuration.
- [ ] Partition manager aggregates are never double-counted with worker counters.
- [ ] Resource telemetry covers DB, CPU, GC, I/O, broker, and `JobRepository`.
- [ ] CI/canaries run repeated matched trials and quality gates.
- [ ] Rolling baselines do not silently "learn" regressions.
- [ ] Dashboards clearly display `PASS`/`WARN`/`FAIL`/`INSUFFICIENT_DATA`.
- [ ] Alerts include owners, escalation paths, cooldowns, and runbooks.
- [ ] Reports preserve enough context for another engineer to reproduce measurements.
- [ ] Thresholds are never lowered after seeing a bad result just to turn a release green.

## 26. Official References

- [Spring Batch 5.2 — Monitoring and metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html)
- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html)
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html)
- [Spring Batch 5.2 — Advanced Meta-Data Usage and JobExplorer](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html)
- [Spring Batch 5.2 — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2.6 — StepExecution API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html)
- [Spring Batch 5.2.x — StepExecutionListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecutionListener.html)
- [Spring Batch 5.2.x — DefaultStepExecutionAggregator API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/DefaultStepExecutionAggregator.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Query Functions / histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PostgreSQL — Ordered-set aggregate percentile_cont](https://www.postgresql.org/docs/current/functions-aggregate.html)

> **Scope and limits:** This lesson uses **Spring Batch 5.2.x**; Spring Batch 6 changes several packages/APIs, so verify Javadoc when upgrading. SQL, Java, PromQL, and YAML policy snippets are **models for learning and integration**, not turnkey jobs, repositories, exporters, or runbooks; custom benchmark tables are not part of Spring Batch's schema. Numerical tables and thresholds like 10%/MAD multipliers are **illustrative examples**, not default SLOs or measured production data. Every release decision must check workload comparability, sample counts, correctness, and actual infrastructure.

**Key takeaway:** A **baseline** is the outcome distribution of runs that share the **right cohort, sufficient samples, and verified data quality**—never a single fastest run. A **regression threshold** is a measurable rule for meaningful degradation encompassing metric direction, relative/absolute tolerances, noise allowance, and **hard guardrails**. When scaling Spring Batch, separate Batch counters from business goodput, partition managers from workers, chunk P95 from job duration, restarts from fresh runs, and middleware metrics from real side effects. Only when you **measure accurately, compare fairly, and enforce quality gates** can dashboards or CI safely guide adding threads, partitioning, or shipping a new release.
