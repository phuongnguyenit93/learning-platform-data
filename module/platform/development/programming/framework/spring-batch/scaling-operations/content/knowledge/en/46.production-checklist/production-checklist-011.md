# Production Checklist: SLA and Throughput Verified

In **SPRING_BATCH_SCALING_OPERATIONS**, adding threads, running parallel steps, partitioning, or scaling workers across machines only creates value when **the job finishes within time commitments and meets data-quality standards**. A single high-throughput test run does not prove production readiness: you must prove the job handles real volume, peak load, resource contention from co-located services, and realistic failures.

This lesson belongs to the **Production Checklist** chapter and focuses on **"SLA and throughput verified"**. The expected deliverable is a **Go/No-Go criteria set backed by numbers, thresholds, sign-off owners, and retained evidence**. The guidance applies to Spring Batch processing large datasets via **multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking**, while accounting for thread safety, restarts, retries, and real capacities across databases, brokers, APIs, and infrastructure.

> **Definition of done:** SLA and throughput count as verified only when quantitative targets, consistent measurement rules, production-representative tests, and **output correctness evidence** exist. `BatchStatus.COMPLETED` and running worker counts do not by themselves prove either requirement.

## 1. Distinguish SLA, SLO, SLI, and Throughput

Four concepts frequently get conflated:

| Concept | Meaning | Batch Example |
| --- | --- | --- |
| **SLA** (Service Level Agreement) | Service commitment between parties specifying scope and consequences if breached | "Reconciliation data for day D is available before 06:00 per business calendar" |
| **SLO** (Service Level Objective) | Internal target used to operate the service | "At least 99.5% of days in the period complete before 05:45, keeping a 15-minute buffer" |
| **SLI** (Service Level Indicator) | Metric measuring whether the objective is met | Percentage of days the job completes and outputs reconcile before the deadline |
| **Throughput** | Useful work processed per unit of time | 4,000 valid records durably written/second during the measurement window |

If an organization has no formal legal SLA, still lock down **deadline and quality targets** approved by the business owner; avoid calling every performance metric an SLA.

Cases that must be distinguished:

- **Meets instantaneous throughput yet misses SLA:** job runs fast initially, then stalls on one huge partition, API waits, or slow reconciliation.
- **Job `COMPLETED` yet misses SLA:** finishes after the business already needed the data.
- **Meets time SLA yet data is wrong:** missing, duplicate, or out-of-policy skipped records—must never be marked passed.
- **High throughput inflated by retries/re-reads:** high attempt counts do not mean high useful record completion.

Therefore, defining a "passing" run must tie together **deadline, correctness, output availability, and bounded impact on dependent systems**.

## 2. Lock SLA Scope Before Measuring

A batch measurement contract requires at minimum:

| Field | Question to Answer | Illustrative Example |
| --- | --- | --- |
| Subject | Which job/pipeline, tenant, and data slice? | `dailyPaymentReconciliation` for all D-1 transactions |
| Start boundary | Measured from schedule trigger, upstream readiness, or `JobExecution` start? | 00:30 once upstream signals data readiness |
| Completion boundary | When Spring Batch reports `COMPLETED`, or when outputs are published and reconciled? | 04:30, all partitions done and files/reports available |
| Timezone & calendar | Business days, holidays, seasonal schedules, timezone? | `Asia/Ho_Chi_Minh`, every day per business calendar |
| Scoped volume | Expected volume, peak volume, bad-record ratio? | Typical 18 million, peak day 26 million records |
| Data correctness | Checks for counts, monetary totals, unique keys, and skips? | Monetary discrepancy = 0; zero duplicate transactions |
| Attainment rate | What percentage of periods must meet deadline? How are maintenance windows handled? | 99.5% of eligible periods per month |
| Tolerated faults | How much retry, restart, or downstream wait must fit? | One worker crash must still finish inside the window |
| Shared impact | May it degrade shared online APIs or DBs? | Online APIs still meet agreed latency SLOs |
| Owners | Who signs off on business, technical, and ops criteria? | Product owner + DBA + batch/on-call lead |

Choose **external boundaries** whenever the SLA requires consumer-ready data. Measuring only Spring Batch `END_TIME - START_TIME` while ignoring scheduler lag, source staging, file delivery, and reconciliation can hide real delays that break deadlines.

Track both intervals:

1. **Execution duration:** from `JobExecution.START_TIME` to `END_TIME`, for batch engine profiling.
2. **End-to-end latency:** from committed input availability until accurate data is usable at the target, for SLA accounting.

For multi-job pipelines, calculate SLA along the overall critical path. Summing individual step durations does not equal job duration when steps run in parallel.

## 3. Define Which Throughput Metric Counts for Acceptance

A batch pipeline exposes multiple counters; establish clear names and rules:

| Metric | Meaning | Caveat |
| --- | --- | --- |
| **Input read throughput** | Items read by the reader per second | Does not show whether writes succeeded |
| **Process throughput** | Items passing through processor per second | May include filtered or reprocessed items |
| **Successful output throughput** | Valid business records durably written per second | Recommended for proving completion capacity |
| **Commit rate** | Chunk transactions committed per second | Chunk sizes vary, so not interchangeable with records/s |
| **Attempt throughput** | Processing attempts per second including retries | Measures load and overhead, not useful output |
| **Queue consumption rate** | Messages fetched or acked by consumers per second | Can differ from successful records; check redeliveries |
| **Validated throughput** | *Accurate, unique, reconciled* business units per second | Best metric when SLA ties to data quality |

General formula over measurement window `[t_1, t_2]`:

\[
R_{\mathrm{effective}} =
\frac{N_{\mathrm{accepted,unique}}(t_2) -
      N_{\mathrm{accepted,unique}}(t_1)}
     {t_2 - t_1}
\]

Here `N_accepted,unique` is the count of successful output records, **never double-counting** retried or redelivered items. If one input generates multiple outputs, define a sensible "unit of work" (transaction, order, file, byte, etc.) and input-to-output mapping rules rather than blindly equating `WRITE_COUNT` with completed inputs.

**Spring Batch note:** `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, and skip counts are useful operational metadata. Counter semantics depend on step/chunk lifecycles and filter/skip behavior; these counters alone are **not independent proof of exactly-once semantics or accurate business data**. Reconcile target-system outputs directly.

Add supporting metrics to explain performance:

- **Error/skip rate:** invalid or validly/invalidly skipped records in the window.
- **Retry amplification:** attempts per successful unit, or retries per record.
- **Failure rate:** fraction of jobs/steps/partitions failing.
- **Lag/backlog:** total queued work and age of the oldest pending item.
- **Elapsed time:** full job/pipeline completion time, including SLA-relevant waits.

## 4. Derive Required Throughput from the SLA

Do not benchmark first and pick an arbitrary records/s target afterward. **Derive it from volume and available time.**

Let:

- `V`: volume of business items to complete.
- `T_window`: seconds from input readiness to deadline.
- `T_fixed`: fixed time reserved for scheduling, startup, auxiliary steps, and publish/reconciliation.
- `T_recovery`: reserve budget for retries, restarts, and incident recovery.
- `T_process = T_window - T_fixed - T_recovery`: net processing time available.

When `T_process > 0`, minimum effective rate is:

\[
R_{\mathrm{required}} = \frac{V}{T_{\mathrm{process}}}
\]

When you need capacity margin above the minimum, apply an explicit headroom factor:

\[
R_{\mathrm{target}} =
R_{\mathrm{required}}\,(1+h)
\]

Here `h=0.20` means a **throughput target 20% above the minimum**; this differs from operating at **at most 80% utilization**, which requires capacity `R_required / 0.8`.

### Example Calculation with Headroom

Suppose:

- 18 million transactions must be ready within **90 minutes** of confirmed upstream readiness.
- Reserve 5 minutes for startup/reconciliation/publish and **10 minutes** for a minor fault + restart.
- Remaining time: `90 - 5 - 10 = 75` minutes, or **4,500 seconds** of processing.
- `R_required = 18,000,000 / 4,500 = 4,000` valid transactions/second.
- With a **20%** throughput headroom margin, `R_target = 4,800` valid transactions/second.

A test reaching 5,000 processor calls/second while durably writing only 3,900 transactions/second **fails** the target. Likewise, hitting 4,900 transactions/second for 30 seconds before dropping to 2,500 over 60 minutes **fails to prove** the deadline can be met.

At peak load of 26 million transactions, recalculate against the applicable window. Keeping 75 minutes of processing gives `R_required ≈ 5,778` transactions/second, and a 20% headroom target of roughly **6,933** transactions/second. Benchmarking only against normal weekday averages leaves peak days exposed.

## 5. Capture a Production-Representative Baseline

Before scaling, establish a baseline from a stable configuration and repeatable resource limits.

**Inputs must be representative:**

- Typical daily volume, daily p95/p99, peak days, and projected growth scenarios.
- Record sizes, business rule complexity, filter/skip ratios, and retry-inducing error rates.
- Partition key distributions, hot keys, oversized records, and skew across time/ID/tenant ranges.
- Downstream failure rates, query/API latencies, and transaction characteristics.
- Concurrent load from other applications sharing the database, broker, storage, or APIs.

**Environments must match what genuinely constrains speed:**

- JVM/GC settings, vCPU/RAM, container requests/limits, and replica counts.
- Spring Batch, JDBC driver, database, and broker versions; schemas, indexes, and table statistics.
- `DataSource` pool size, connection caps, isolation, timeouts, chunk size, and executor threads.
- Network paths, connection limits, external rate limits/429s, queue topologies, and ACK modes.
- Concurrent triggers, backups, other ETL jobs, and scheduled DBA maintenance.

If staging is smaller than production, document every difference and **never extrapolate linearly** from staging records/s to production without verified benchmarks or capacity models.

A valuable baseline includes **completion time, useful throughput, and bottleneck signals** (CPU, I/O, DB locks, connection waits, queue lag, GC). A bare number like "the job took 70 minutes" is insufficient to pick a scaling model.

## 6. Run Benchmarks Following a Consistent Procedure

Recommended measurement protocol for each candidate configuration:

1. **Lock code and dataset:** identical code, schemas, indexes, data distribution, and output specs; record commit/config for every run.
2. **Reset initial state cleanly:** reset/migrate test data in a controlled manner and clear outputs from prior runs; do not let warm caches or skipped upserts skew comparisons.
3. **Warm up appropriately:** stabilize JVM JIT, connection pools, and DB caches where applicable; record cold-start cost separately if startup sits inside the SLA.
4. **Run long enough:** span early, middle, and late data phases, flush/GC/DB checkpoint cycles, and large-partition critical paths.
5. **Measure across multiple concurrency levels:** at minimum baseline, planned concurrency, and one or two higher/lower points; never assume more workers always help.
6. **Repeat and report distributions:** run multiple iterations to measure variance; report median, p95, and worst case when sample counts support percentiles. With tiny sample sizes, state explicitly that percentiles lack statistical support.
7. **Test competing load:** run online traffic or co-located jobs at representative levels; check which SLAs feel impact.
8. **Test failure/restart:** combine worker loss, DB timeouts, broker redeliveries, or manager restarts while measuring real total wall time.
9. **Reconcile data:** verify counts, unique keys, monetary totals/hashes, and business integrity; verify retry/skip counts align with policy.
10. **Retain evidence:** reports, dashboard permalinks, log traces, configs, test datasets, and deployed versions.

Illustrative hypothetical report example (not real measurements):

| Configuration | Dataset | Avg Valid Output/s | p95 Chunk Latency | Job Duration | DB CPU p95 | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 worker | 18M | 2,100 | 1.2 s | 143 min | 42% | Misses deadline |
| 4 workers | 18M | 4,950 | 1.6 s | 64 min | 71% | Promising |
| 6 workers | 18M | 5,250 | 2.1 s | 61 min | 84% | Inspect headroom |
| 10 workers | 18M | 4,700 | 5.0 s | 68 min | 98% | Not worth scaling higher |

**Never mix average throughput and job duration across mismatched scopes.** For instance, measuring records/s during active reader/writer phases while job duration includes scheduling or publishing skews calculations. Annotate formulas and measurement boundaries explicitly.

When a DB nears saturation, peak throughput often arrives alongside **surging timeout/retry rates**, eroding SLA reliability on peak days or during worker crashes.

## 7. Scaling Must Address the Actual Bottleneck

In Spring Batch, each scaling model carries specific operational prerequisites:

| Model | Throughput Can Improve When | Must Be Verified Before Production |
| --- | --- | --- |
| **Multi-threaded step** | Item processing is independent and CPU or I/O can parallelize | `ItemReader`/`ItemWriter` and state are thread-safe, checkpoints neither drop nor duplicate, executor/pools bounded |
| **Parallel steps** | Multiple flows/steps are independent in data and resources | No dependency races; measure critical path instead of summing step durations |
| **Local partitioning** | Source splits cleanly by range/key/file and one JVM has headroom | Stable boundaries, partition skew, per-`StepExecution` checkpoints and restarts |
| **Remote partitioning** | More CPU/RAM needed across nodes while broker/network/DB have headroom | Manager–worker correlation, partition state, stale workers, deploys, queues, and retries |
| **Remote chunking** | Reads are fast while processing/writing is heavy and chunkable | In-flight/ACK/redelivery, idempotent writer, manager throughput, broker/backpressure |

Identify the **initial bottleneck**, tune queries/chunks/serialization/caching first, and only then pick a scaling model. If the database is already stalled on locks or storage IOPS, adding 20 more workers rarely fixes the root cause.

### Estimating DB Connection Limits

With `W` worker replicas, each holding a pool up to `P` connections to the same database, a simple ceiling check is:

\[
W\cdot P + C_{\mathrm{manager}} + C_{\mathrm{other}}
 + C_{\mathrm{reserve}} \le C_{\mathrm{db,max}}
\]

For example, 8 pods with `maximumPoolSize=12` each can **potentially open up to 96 connections** for one worker pool alone; add other pools and reserve capacity for online services, admin tasks, and failover. Pool size is an **upper bound**, not the number of connections held open continuously.

Simultaneously monitor DB CPU, I/O, WAL/redo, lock waits, connection acquisition latency, query latency, and replication lag. The formula only prevents exhausting connection slots; the DB can still saturate on CPU, I/O, or locks long before hitting max connections.

### Reading Throughput Alongside Resource Cost

Two configurations achieving 4,800 transactions/second can look completely different underneath:

- Configuration A uses 70% DB CPU with flat lock waits and zero timeouts.
- Configuration B hits 97% DB CPU, doubles p95 query latency, and triggers frequent chunk rollbacks.

Even if both pass the SLA today, A is far safer for production because it keeps headroom for peak days and recovery. Decisions should weigh **effective throughput per unit of resource and shared-system impact** alongside completion time.

## 8. Verify Throughput Under Retries, Skips, and Restarts

Production does not stay in an ideal state forever. A valid benchmark must show **accurate units completed on time** even when part of the work has to re-run.

### Scenarios to Test

| Scenario | Controlled Test Setup | Success Criterion |
| --- | --- | --- |
| Worker killed pre-commit | Kill a staging worker mid-chunk | Uncommitted chunk reprocesses per policy with zero lost records |
| Worker killed after external side effect | Let writer call API, then kill worker before ACK | Idempotency keys/dedup prevent duplicate side effects |
| Partition skew | Make one partition much larger than others | Overall job meets deadline; large partition monitored |
| DB pool exhaustion / DB timeouts | Cap connections or inject competing load | Bounded retry/backoff; throughput recovers once load drops |
| Slow broker or redeliveries | Inject message delay and redelivery in staging | Zero duplicate outputs; backlog drains safely |
| Restart after step failure | Stop job mid-run, restart with matching identifying params | Only remaining work runs; outputs reconcile |
| Long startup time | Restart all workers and manager | Include startup + recovery + catch-up inside total SLA |

**Never edit `BATCH_*` metadata directly to mark a job finished.** Use application- and Spring Batch-supported stop/restart mechanisms; confirm stale workers stopped or are fenced before reassigning partitions.

Account for recovery overhead as:

\[
T_{\mathrm{total}} =
T_{\mathrm{normal\,work}} +
T_{\mathrm{detect}} + T_{\mathrm{repair/restart}} +
T_{\mathrm{replay}} + T_{\mathrm{validate/publish}}
\]

Some phases may overlap in real systems; when reporting SLA attainment, use **actual wall-clock time** from input readiness to usable output—never double-counting overlapping phases.

**Normal-day throughput is not enough if recovery eats more than the SLA buffer.** A system running at 6,000/s that takes 45 minutes to diagnose a dead worker can lose to a 5,000/s system that recovers cleanly in 5 minutes.

## 9. Measure Progress Accurately with JobRepository and Metrics

Spring Batch `JobRepository` is the authoritative state store for `JobExecution` and `StepExecution`, not a time-series metrics store or continuous heartbeat.

### 9.1. SQL Query for Job Durations

Illustrative read-only query using default table names (adjust prefixes/schemas for custom setups):

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.START_TIME,
    je.END_TIME
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = ?
ORDER BY je.JOB_EXECUTION_ID DESC;
```

`?` is a prepared-statement bind parameter. `END_TIME` is null while an execution is running or never recorded completion; never substitute current time and treat it as official completion time. SQL dialects vary on aliases and timestamp functions—adapt to your target DB.

### 9.2. Tracking Steps and Partitions

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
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
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

With partitioning, compare `STEP_NAME` and duration across partitions; the **slowest partition** often dictates total completion time. In a multi-threaded step, multiple threads share one `StepExecution`, so metadata alone cannot attribute work per thread.

`LAST_UPDATED` (when queried) shows when metadata last flushed, **not a per-second heartbeat**. A step processing a large chunk may go minutes without updating metadata even while its worker is healthy.

### 9.3. Custom Progress Metrics for SLAs

Beyond metadata, emit consistent application metrics, such as:

```text
# Example custom metric names, not emitted by Spring Batch by default.
batch_business_accepted_total{job="dailyPaymentReconciliation"} 18000000
batch_business_rejected_total{job="dailyPaymentReconciliation"} 17
batch_active_workers{job="dailyPaymentReconciliation"} 6
batch_last_success_timestamp_seconds{job="dailyPaymentReconciliation"} 1792936800
```

These metrics illustrate **intended semantics**; using them in Prometheus/Grafana requires proper instrumentation. For counters, apply `rate`/`increase` over appropriate windows. Never attach high-cardinality labels like `jobExecutionId`, `recordId`, or `partitionId` across all metrics; keep granular IDs in logs and traces.

To verify accurate output, read business audit/reconciliation tables or post-commit accepted metrics—**never treat a counter incremented before transaction commit as proof of success**. If a transaction rolls back after incrementing, the counter will overstate real output.

## 10. Alerting and Tracking SLA Slippage Risk

Alerting only on "job `FAILED`" arrives too late when you can **forecast deadline slippage** before failure occurs.

### 10.1. Tracking ETA and Required Catch-Up Rate

At time `t`, let:

- `V_remaining`: business units still needing completion.
- `D`: deadline.
- `T_reserved`: remaining time needed for validation/publishing and recovery reserve.

Catch-up rate still needed to finish on time:

\[
R_{\mathrm{catchup}}(t) =
\frac{V_{\mathrm{remaining}}}
     {D - t - T_{\mathrm{reserved}}}
\]

Use this formula only when the denominator is positive. If `D - t - T_reserved \le 0` while work remains, the deadline is already in critical jeopardy. Use **windowed effective rate** rather than instantaneous rate, and remember remaining partitions may be harder (partition skew), giving ETA inherent uncertainty.

For example, with 6 million records left and 25 minutes until deadline—5 minutes reserved for reconciliation—the minimum catch-up rate is `6,000,000 / (20 × 60) = 5,000` records/second. If the system sustains only 3,000/s and the DB is already saturated, adding workers will not magically reach 5,000/s; trigger incident mitigation immediately.

### 10.2. Recommended Alert Matrix

| Signal | Observation Goal | Action |
| --- | --- | --- |
| ETA breaches buffered deadline | Early warning when trend will miss SLA | Investigate slow partitions, bottlenecks, and optimizations |
| Effective throughput below `R_required` persistently | Separate brief dips from sustained degradation | Check CPU, DB, broker, GC, retries, and data skew |
| Rising backlog / oldest-item age | Compare consumption rate vs. arrival rate | Throttle dispatch, optimize downstream, avoid blind scaling |
| Rising pending pool / DB lock waits | Spot DB approaching saturation | Stop scaling concurrency; tune pools and queries |
| Retries/rollbacks/skips above threshold | Detect technical bugs or bad input data | Inspect root exceptions, idempotency, and skip rules |
| Stalled partition | Detect hung worker or skewed partition | Correlate `StepExecution` with runtime/logs before restarting |
| Output reconciliation mismatch | Treat as critical quality defect even if `COMPLETED` | Halt publication if needed, investigate, and remediate |

Anchor alert thresholds to baselines, time-of-day/day-of-week variance, and SLAs—never apply one records/s threshold across all jobs. Keep monitoring online services sharing the database while batch jobs scale up.

## 11. Measure SLA Over Rolling Periods, Not One Sample Run

A single successful benchmark proves **technical capability under test conditions**. Claiming a periodic SLA attainment rate (such as 99.5%/month) requires historical operational data or sound statistical tracking.

Illustrative period calculation:

\[
\mathrm{SLI_{on-time-and-correct}} =
\frac{\#\{\text{valid, accurate periods ready before deadline}\}}
     {\#\{\text{all periods within committed scope}\}}
     \times 100\%
\]

Agree beforehand on holidays, missing upstream inputs, maintenance windows, and exclusion rules. In a 30-run month, **a single miss** drops attainment to ~96.67%, making a monthly 99.5% commitment very strict for once-daily batches. Never claim "99.5% achieved" from 3–5 test runs.

Beyond pass rates, retain:

- p50/p95 and max durations, noting sample counts and distributions.
- Peak input volumes and processing duration under volume spikes.
- Breaches categorized by upstream, batch engine, and downstream causes.
- Time to detect, mitigate, restart, and reconcile.
- Resource/capacity costs and variance across software releases.
- Any dates with duplicates, data loss, or reconciliation discrepancies.

**When historical data is not yet available**, state "passed load tests and failure drills within tested scope" and collect live metrics once running in production. Never extrapolate "99.5% SLA achieved" without sufficient observed periods.

## 12. Auditable Go/No-Go Sign-Off Template

A deployment decision should record acceptance rows with **explicit values, thresholds, and evidence links**:

| Item | Example Target / Threshold | Mandatory Evidence | Approver |
| --- | --- | --- | --- |
| SLA scope | Accurate D-1 data ready before 04:30 | SLA spec / time boundaries & business rules | Product / Data owner |
| Normal load | 18M records finished in 90 min including publish | End-to-end benchmark report | Batch owner |
| Peak load | 26M records still meets committed deadline | Peak-load report and config | Batch owner + DBA |
| Useful throughput | `≥ R_target` sustained, validated outputs | Output/audit dashboard + formula | Batch owner |
| Data quality | Zero missing/duplicate transactions outside policy | Totals, unique keys, skip audit reconciliation | Data owner |
| Resources | DB/API/queues within agreed limits | DB/pool/CPU/I/O/latency metrics | DBA / SRE |
| Faults & restart | One worker crash + restart finishes inside budget | Failure drill + logs/traces + reconciliation | Operator / QA |
| Stability | No retry storms or SLA slippage across repeated runs | Multi-run dashboard; error budget | SRE |
| Deploy/rollback | Ability to cap workers / stop job and revert config | Runbook and rollback drill | Ops lead |

Table values are examples. Every team must substitute **approved thresholds**, real environments, measurement boundaries, test dates, and evidence links.

Example sign-off record snippet:

```yaml
# Illustrative acceptance record, not a Spring Batch configuration.
service: daily-payment-reconciliation
batchVersion: "build-2026.11.26"
environment: preprod-prod-like
inputProfile: peak-26m-payments
deadline: "04:30 Asia/Ho_Chi_Minh"
measuredEndToEndDurationMinutes: 81
requiredEffectiveThroughputPerSecond: 5778
measuredEffectiveThroughputPerSecond: 6990
validatedOutput: PASS
workerCrashRestartWithinBudget: PASS
databaseHeadroomAndOnlineSlo: PASS
decision: GO
evidence:
  - "benchmark report ID / dashboard link"
  - "reconciliation report ID"
approvedBy:
  - "Data owner"
  - "Batch operator"
  - "DBA/SRE"
```

These numbers are not universal commitments; before marking `GO`, confirm `measuredEndToEndDuration` aligns with SLA boundaries and outputs are audited. A system can hit its throughput target and still get **NO-GO** if data is wrong, restartability is broken, or online APIs suffer unacceptable impact.

## 13. Scenario: Fast Job That Still Breaches the Contract

Suppose a pipeline has three stages:

1. Read transactions from the source database and process via 12 partitions.
2. Write results to the target database.
3. Generate reconciliation files and publish to the accounting system.

The team benchmarks stages 1 and 2 at **5,500 records/second** against a volume-derived target of **4,800 records/second**. The initial report marks "throughput passed".

However, on real data, two partitions hit hot keys and suffer prolonged lock waits. Stages 1 and 2 finish in 76 minutes; stage 3 takes another 18 minutes to reconcile and publish. Against a **90-minute** pipeline deadline, end-to-end takes **94 minutes**—**missing the SLA by 4 minutes**. Some records retried, inflating `READ_COUNT`, while unique output count ended lower than expected.

**Accurate diagnosis:**

- The throughput calculation covered a narrower scope than the business deadline.
- 5,500/s did not represent the full run once partition skew and DB lock waits appeared.
- Actual validation/publish duration exceeded the initial budget.
- The output table needed reconciliation before declaring completion.

**Sensible actions:**

1. Record 94 minutes as **end-to-end** and mark this run **SLA missed**.
2. Profile per step/partition to locate the critical path and lock-wait/reconciliation costs.
3. Fix key-based partitioning, transaction contention, or publishing parallelism, or adjust budgets with business sign-off.
4. Re-benchmark normal and peak loads; test failures/restarts, stay inside DB limits, and reconcile results.
5. Update the Go/No-Go decision from fresh measurements rather than blindly bumping `gridSize` or pod counts.

This scenario shows why you must test against **the final data product's deadline**, not stop at raw records/s of the core processing stage.

## 14. Common Evaluation Mistakes

| Mistake | Risk | How to Fix |
| --- | --- | --- |
| Treating processor records/s as completion throughput | Counts uncommitted or filtered items | Measure unique, reconciled, durable outputs |
| Using a 30-second peak to certify a 2-hour SLA | Hides GC, I/O, drift, skew, checkpoints | Run sustained, repeated full-length tests |
| Measuring only `JobExecution` without publish/reconciliation | Pipeline misses deadline even when job is `COMPLETED` | Measure true end-to-end boundaries |
| Using small, uniform datasets as representative | Misses hot keys, skewed partitions, large records | Test production-like distributions and peak loads |
| Scaling workers by queue depth while ignoring DB | Connection/lock waits jump, throughput drops | Enforce DB connection budgets and backpressure |
| Using `WRITE_COUNT` as proof of zero duplicates | External APIs or broker redeliveries can repeat side effects | Enforce unique keys, idempotency, and business reconciliation |
| Omitting restart time from budgets | Deadline breaks whenever a worker dies | Run failure drills and reserve recovery time |
| Omitting boundaries or timezones | SLA disputes and wrong business dates | Lock timezone and start/end definitions |
| Claiming 99.9% from a few sample runs | Small samples do not prove periodic attainment | Separate load-test pass from historical SLIs |
| Ignoring impact on co-located systems | Batch meets SLA while production APIs degrade | Measure shared load, DB/API SLOs, and headroom |

## 15. Execution Checklist Before Marking Complete

### A. Contract and Measurement Units

- [ ] Job/pipeline name, workload, business date, and downstream consumers are identified.
- [ ] SLA/SLO defines concrete deadlines, timezone, start/end boundaries, and owners.
- [ ] "Accurate output" is defined via counts, unique keys, totals/hashes, or business rules.
- [ ] Useful throughput unit is locked, separating attempted/read/written/validated counts.
- [ ] Normal daily volume, peak load, and growth forecasts are defined.
- [ ] Minimum required throughput accounts for publish, validation, and recovery reserves.

### B. Benchmarks and Headroom

- [ ] Baseline run on representative data and production-equivalent resource limits.
- [ ] Sustained throughput, end-to-end duration, percentiles, and multi-run variance measured.
- [ ] Tested alongside concurrent jobs, online APIs, and downstream dependencies.
- [ ] Worker/thread/partition counts compared to locate saturation rather than overscaling.
- [ ] Budgets and headroom calculated for DB connections, CPU, memory, I/O, and broker/APIs.
- [ ] Output quality and zero duplicates proven as concurrency increases.

### C. Reliability and Operability

- [ ] Worker/manager crashes, DB timeouts, broker redeliveries, or topology-specific faults tested.
- [ ] Detection, restart, replay, and validation times measured; total fits inside SLA budget.
- [ ] Thread safety, checkpoints, and `ExecutionContext` tested under real concurrent settings.
- [ ] Dashboards cover `JobExecution`/`StepExecution`, useful throughput, lag, rollbacks, and DB pools.
- [ ] ETA/deadline-slippage alerts, on-call ownership, and stop/throttle/restart runbooks exist.
- [ ] Rollback plan to previous concurrency/build exists before scaling in production.

### D. Go/No-Go Acceptance

- [ ] Business owner approved SLA scope and reconciliation rules.
- [ ] Batch lead approved benchmarks, throughput, and failure scenarios.
- [ ] DBA/SRE confirmed headroom and acceptable impact on co-located services.
- [ ] Reports, dashboards, logs/correlations, config/versions, and test dates are archived.
- [ ] Explicit `GO` or `NO-GO` decision recorded with rationale and re-evaluation triggers.

**If any mandatory criterion fails**, keep sign-off **incomplete** and record the blocker, owner, and required evidence. Never reinterpret "verified" to mean "achievable under ideal conditions".

## 16. Practice Exercises

**Exercise 1 — Calculate throughput target.** A job must finish 9 million orders in 50 minutes, reserving 5 minutes for startup/publish and 5 minutes for recovery. Compute the minimum required rate and the target rate with 15% throughput headroom.

Solution: processing time `50 - 5 - 5 = 40` minutes = 2,400 seconds; `R_required = 9,000,000 / 2,400 = 3,750` orders/second; `R_target = 3,750 × 1.15 = 4,312.5` orders/second. When picking an integer threshold, round up to **4,313** valid orders/second. Still verify on peak data with full output reconciliation.

**Exercise 2 — Distinguish useful throughput.** A worker processes 1,000 messages/minute: 150 are redeliveries of already-succeeded messages, 50 fail, and 800 create valid new records. Can you claim 1,000 successful records/min?

No. Useful throughput here is `800 / 60 ≈ 13.33` valid new records/second. If records still need publishing/reconciliation, verify that phase too; attempted message throughput = `1,000 / 60 ≈ 16.67` attempts/second.

**Exercise 3 — Go/No-Go decision.** A benchmark finishes in 62 minutes vs. a 70-minute SLA, but a worker-kill test triggers a 28-minute restart and produces duplicate outputs at the target API. Can you check off "SLA and throughput verified"?

**No**. Recoverability and correctness fail. Add idempotency/deduplication, re-test, include recovery in the time budget, and measure end-to-end under realistic failures before deciding.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, remote chunking, and partitioning models.
- [Spring Batch — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): batch observability and related metrics; check exact metric names for your version.
- [Spring Batch — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): repository persisting metadata, job/step executions, and recovery state.
- [Spring Batch — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and context tables.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): pool limits and JDBC connection wait behavior.

**Completion standard:** **"SLA and throughput verified"** is marked passed only with **clear measurement commitments, useful throughput covering peak loads, on-time end-to-end completion, accurate post-retry/restart outputs, downstream headroom, and auditable evidence**. That is the true production-readiness bar for sustainably scaling a Spring Batch job—not a flattering records/second number in a synthetic benchmark.
