# Metrics and Alerts Configured for Spring Batch Production

> **Chapter:** Production Checklist  
> **Module:** `SPRING_BATCH_SCALING_OPERATIONS` — scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing. This lesson focuses on measuring bottlenecks, observing retries/restarts, ensuring data accuracy, and operating jobs safely when scaling worker counts.

## Learning Objectives

After this lesson, you will be able to:

1. Define what **"Metrics and alerts configured"** means and prove that alerts actually fire in production.
2. Select observability signals across the scheduler, `JobExecution`, `StepExecution`, chunks, partitions, workers, brokers, databases, and business data.
3. Configure Micrometer, Spring Boot Actuator, and a durable monitoring source reading metadata from `JobRepository`.
4. Write alerts for failed jobs, missed deadlines, stuck executions, backlogs, abnormal retries, and failed data reconciliation.
5. Create dashboards, SLO thresholds, runbooks, alert tests, and proper access controls before go-live.

## 1. When Is This Checklist Item Considered Complete?

Having a `/actuator/prometheus` endpoint or a few CPU charts **is not enough** to check off "Metrics and alerts configured". With Spring Batch, operators must be able to answer four questions:

1. **Did the job launch on schedule?** Was any batch missed or accidentally launched twice?
2. **Where is progress or failure happening?** Job, step, partition, worker, database, or broker?
3. **Is the output accurate?** Are there missing/extra/duplicate records, mismatched monetary totals, or unconfirmed downstream writes?
4. **Who gets notified and how is it resolved?** Do alerts reach on-call promptly with an actionable runbook and incident closure criteria?

A production-ready setup requires **reliably collected metrics, actionable dashboards, SLO-tied alerts, clear owners, runbooks, and evidence of successful alert tests**. Every signal needs an explicit definition; pretty charts that cannot drive real operational action carry little value.

### Non-Interchangeable Observability Layers

| Layer | Answers the Question | Insufficient to Conclude |
|---|---|---|
| **Metrics** | How are error rates, duration, throughput, backlog, and saturation trending? | Which specific business record is wrong |
| **Logs** | Which execution/partition failed, with what error code, on which release? | End-to-end distributed flow if correlation is missing |
| **Traces** | Where do requests across manager, broker, worker, and DB slow down? | Whether output data is complete and accurate |
| **`JobRepository` metadata** | What statuses and counters do `JobExecution`/`StepExecution` hold? | Whether external side effects and business data committed accurately |
| **Business reconciliation** | Do source snapshot and target data match on keys, counts, and values? | The underlying technical root cause of any drift |

Therefore, you need **operational metrics + Batch metadata + independent reconciliation**. A job returning `COMPLETED` can still produce wrong data if filter/writer logic has a bug; a worker committing before crashing prior to ACK can trigger redeliveries where message counts alone miss duplicate business rows.

## 2. Define SLIs and SLOs Before Setting Alerts

An **SLI (Service Level Indicator)** measures actual service behavior; an **SLO (Service Level Objective)** is the committed target for that indicator. Do not apply generic thresholds across every batch job.

Example for a daily settlement job:

| Business Goal | Corresponding SLI | Illustrative SLO |
|---|---|---|
| Data ready before ledger open | Timestamp when batch is **reconciled** vs. period deadline | Completed before 06:00 per business calendar |
| Zero lost or duplicate transactions | Missing/extra/duplicate business keys, value mismatches | Zero before publishing |
| Stable job execution | Ratio of `JobExecution` runs completing within valid retry/restart rules | Threshold derived by team from baseline |
| No abnormally stalled processing | Job/step/partition duration and time since last progress | Anchored to p95/p99 and real deadline |
| Load increases do not starve downstream | Queue age, pool waits, CPU/heap, DB lock waits | Stays within resource budget |
| Detectable and recoverable | Time from fault condition to on-call alert delivery | Within rehearsed response window |

Values in this table are **examples**. For jobs that do not run on weekends, do not trigger a "not run in 24 hours" alert on Sunday if none is scheduled. For periodic/monthly jobs, compute deadlines from the business calendar, timezone, holidays, and upstream readiness rather than fixed subtraction.

### 2.1. Which Latencies Should You Measure?

Distinguish at least:

- **Schedule delay:** actual launch timestamp minus scheduled trigger timestamp.
- **Queue wait:** from work dispatch until a worker begins processing.
- **Processing duration:** start to finish of job/step/chunk/partition.
- **End-to-end freshness:** from source snapshot/cutoff until downstream output is **reconciled and cleared for use**.

If the job finishes at 04:00 but downstream only confirms readiness at 07:00, reporting "completed before 06:00 SLO met" is false if the SLO requires usable data before 06:00.

### 2.2. Anchor Thresholds to Baseline

Record multiple runs of the same workload class: input count, filter/skip ratio, partition sizes, worker count, DB load, p50/p95/p99 duration, and peak windows. Set thresholds paired with **corresponding actions**. For example, scaling from 4 to 8 workers with flat throughput and surging JDBC pool waits signals a need to reduce concurrency or tune the DB—not necessarily a JVM issue.

## 3. Metric Catalog Required at Every Layer

Maintain a **metric inventory** with columns: metric, meaning, type, unit, owner, source, labels, retention, dashboard, alert, and runbook. The table below lists minimum signals.

| Layer | Metrics / States to Measure | Why It Is Needed |
|---|---|---|
| Scheduler / JobLauncher | Expected schedule, last launch, launch failures, skipped schedules, duplicate launches | Unlaunched jobs emit no worker metrics |
| `JobRepository` | Job counts by `STARTED`/`FAILED`/`COMPLETED`/`STOPPED`, runtime, last success timestamp | Track execution lifecycle and stuck jobs |
| Step / chunk | Read/write/filter/skip counts, rollbacks, retries, chunk duration, commit rate | Detect progress and failure hotspots |
| Partition | Active/failed/completed partitions, p95/max partition duration, skew | Find stalled partitions or skewed key splits |
| TaskExecutor | Active threads, queue depth, rejected tasks | Distinguish worker shortage from saturated pool |
| Worker / JVM | CPU, heap, GC pauses, thread count, restarts/OOM | Detect local resource saturation |
| Broker / messaging | Consumer count, lag/queue depth, message age, unacked, redeliveries, DLQ, pending replies | Monitor remote chunking/partitioning and drain |
| Database | Pool active/idle/pending, connection timeouts, query/commit latency, lock waits | Identify DB as the bottleneck |
| External sink | API errors/timeouts, rate limits, downstream receipt/watermark | Confirm out-of-transaction side effects |
| Business reconciliation | Missing/extra/duplicate keys, value mismatches, totals, last matched batch | Prove output correctness |
| Monitoring pipeline | Exporter `up`, scrape errors, stale data, missing series, alert delivery | Avoid "zero errors because we stopped measuring" |

**Never multiply every metric by `jobExecutionId` or business keys.** Those identifiers have massive cardinality, inflating metric backend RAM/cost and hurting queryability. Put execution IDs in logs, traces, or `JobRepository` queries, and keep metric labels small and bounded.

## 4. Interpret Spring Batch Counters Accurately

Spring Batch records metadata at `JobExecution` and `StepExecution` levels. Useful operational fields include:

| Field | Useful For | Limitations |
|---|---|---|
| `readCount` | Measuring items successfully read in a step execution | Does not automatically equal total source snapshot rows |
| `writeCount` | Measuring items passed through writer per Batch stats | Does not automatically equal committed rows in every target |
| `filterCount` | Observing items dropped by processor (typically returning `null`) | Does not prove business filtering logic is right |
| `readSkipCount` | Detecting skips during reading | Must trace skipped business IDs for reconciliation |
| `processSkipCount` | Detecting skips during processing | Does not indicate whether skips were approved |
| `writeSkipCount` | Detecting skips during writing | May relate to retries/rollbacks or sink errors |
| `rollbackCount` | Signaling transaction rollbacks | Does not mean that many items lost data |
| `BatchStatus` / `ExitStatus` | Interpreting execution status | `COMPLETED` alone does not confirm business integrity |

Across restarts, **one `JobInstance` can have multiple `JobExecution` runs**. Never sum `readCount`/`writeCount` across attempts and treat that total as unique business keys. In remote partitioning, read counters at the worker `StepExecution` level; adding manager step counts can double-count.

### 4.1. Read Numbers at the Right Transaction Boundary

External APIs or brokers do not share transactions with metadata and the business DB. A worker can commit DB writes then die before replying; the job may retry and reprocess the same work item. Therefore, the system needs:

1. **Business idempotency keys** stable across retries and restarts.
2. **Independent target evidence**, such as unique rows by business key or external receipts.
3. **Reconciliation** against the input snapshot and rule version, alerting on missing/extra/value mismatches.

Never claim "exactly-once" simply because a write-count chart equals the input count.

## 5. Define Metric Names, Units, and Labels

Separate **library-emitted metrics** from **application-defined metrics**. Built-in metric names and tags vary across Spring Batch, Spring Boot, Micrometer, and exporter versions. Inspect the real metrics endpoint in your runtime environment before writing dashboards or alerts.

Example **application-designed** metric contract:

| Illustrative Prometheus Metric | Type / Source | Purpose |
|---|---|---|
| `batch_job_executions_total` | Counter from app or collector with clear semantics | Count executions by `job_name`, `outcome` |
| `batch_job_last_success_timestamp_seconds` | Gauge from durable metadata | Check freshness of last successful run |
| `batch_job_deadline_missed` | 0/1 gauge from scheduler + `JobRepository` | Detect missed schedule deadlines |
| `batch_job_running_age_seconds` | Gauge from `JobRepository` | Detect executions running too long |
| `batch_job_failed_executions_15m` | Gauge from durable collector | Detect recent failed executions |
| `batch_partition_active` | Gauge from worker metadata | Track currently running partitions |
| `batch_partition_failed` | Gauge by logical batch/step | Detect unhandled failed partitions |
| `batch_worker_inflight` | Gauge from worker/broker | Measure accepted but unfinished work |
| `batch_queue_oldest_unacked_age_seconds` | Gauge from broker/adapter | Detect messages stuck unacknowledged |
| `batch_worker_retries_total` | Counter from worker | Track retries by normalized reason code |
| `batch_reconciliation_unmatched_records` | Gauge from reconciliation table | Detect missing/extra/mismatched values |
| `batch_reconciliation_last_match_timestamp_seconds` | Gauge from reconciliation store | Verify freshness of reconciled results |

This is **not** a default metric list emitted automatically by Spring Batch. Metrics like `batch_job_deadline_missed` and `batch_reconciliation_unmatched_records` must be designed and updated by your application or collector from reliable data.

### 5.1. Label Conventions and Cardinality

Sensible labels:

~~~text
job_name         = daily_settlement | invoice_export | customer_sync
step_name        = load | transform | persist
release          = blue | green | canary
outcome          = COMPLETED | FAILED | STOPPED
worker_group     = settlement | export
reason_code      = DB_TIMEOUT | INVALID_INPUT | BROKER_UNAVAILABLE
~~~

Labels to avoid:

~~~text
job_execution_id = 821629283    # Grows without bound
transaction_id   = ...
customer_email   = ...
national_id      = ...
raw_exception    = ...          # Arbitrary text / may contain PII
~~~

Keep metric names and labels stable across releases. Follow Prometheus conventions using **seconds**, **bytes**, and `_total` suffixes on counters. Histograms/timers reveal latency percentiles; an "average" alone can hide the slowest partition.

### 5.2. Separate Observability Scopes

Dashboards can filter by `release` and `worker_group`; questions like "did day D's job finish?" belong to a **logical batch ID in a control store** or metadata query rather than turning every `batchId` into an unbounded Prometheus time series. For specific executions, open logs by correlation ID or query `JobExplorer`/`JobRepository`.

## 6. Collect Metrics with Micrometer and Spring Boot Actuator

Spring Batch provides Micrometer-based observation in supported versions; Spring Boot Actuator can expose metrics to endpoints such as Prometheus when dependencies/exporters are configured. Common Spring Batch timers cover jobs, steps, item reads/processes, and chunk writes; **verify exact names and tags for your release**. Never define custom metrics colliding with framework metric names and sum both sources together.

### 6.1. Example Dependencies (Spring Boot + Prometheus)

~~~xml
<!-- Sample pom.xml snippet; versions are managed by the project BOM. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

### 6.2. Expose Endpoints on an Administrative Network

~~~yaml
# application.yml - illustration when using Spring Boot Actuator
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: settlement-batch
  endpoint:
    health:
      probes:
        enabled: true
~~~

Enforce **authentication, internal network policies/ingress, or mTLS** on metrics endpoints; never expose them publicly because they reveal service topology and system load. Exposing an endpoint only makes metrics **scrapeable**; configure Prometheus/agents to scrape and store them, and verify `up`, scrape intervals, target labels, and retention.

If a job finishes and the pod exits within minutes, Prometheus may **miss the final scrape**, or series vanish when the pod terminates. Never rely solely on in-memory counters inside short-lived batch processes to detect missed runs or prior failures.

### 6.3. Adding Custom Metrics with Micrometer

Example Java listener recording a counter by execution outcome:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobExecutionListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BatchMetricConfiguration {

    @Bean
    JobExecutionListener jobResultMetrics(
            MeterRegistry registry,
            ReleaseMetadata releaseMetadata) {

        return new JobExecutionListener() {
            @Override
            public void afterJob(JobExecution jobExecution) {
                String jobName = jobExecution.getJobInstance().getJobName();
                String outcome = jobExecution.getStatus().name();

                registry.counter(
                        "batch.job.executions",
                        "job_name", jobName,
                        "outcome", outcome,
                        "release", releaseMetadata.releaseChannel()
                ).increment();
            }
        };
    }
}
~~~

`ReleaseMetadata` is an application abstraction. When exported to Prometheus, a Micrometer counter named `batch.job.executions` is typically normalized to `batch_job_executions_total`; **verify the actual exported metric name** on your target before finalizing PromQL rules.

Key limitation: if the JVM is killed before `afterJob` executes or before the counter is scraped, the failure may **never appear**. Listeners aid local visibility; **the durable source of truth must come from `JobRepository` and the scheduler**, read by an always-on collector or equivalent mechanism.

## 7. Durable Monitoring via JobRepository and Schedules

For scheduled jobs, a dangerous trap is **"no metrics means no errors"**. In reality, missing metrics can mean the job never launched, the process died before reporting, the collector lost connectivity, or the dashboard is filtering on wrong labels.

Recommended architecture:

~~~mermaid
flowchart LR
    S[Scheduler / JobLauncher] --> J[Spring Batch job]
    J --> R[(JobRepository)]
    J --> B[(Business sink)]
    J --> Q[(Broker / remote worker)]
    R --> C[Batch control exporter\ndurable running process]
    S --> C
    B --> D[Reconciliation service]
    Q --> E[Broker exporter]
    D --> C
    C --> P[(Prometheus / metrics backend)]
    E --> P
    J -. Micrometer scrape .-> P
    P --> G[Dashboard]
    P --> A[Alert rules]
    A --> N[On-call / incident channel]
~~~

The **collector** in this diagram is a custom or existing service component. It periodically reads:

- `JobRepository` / `JobExplorer`: latest executions, statuses, durations, stuck steps, and restart states.
- Scheduler/control store: **which jobs were expected to run**, cutoffs, deadlines, holiday calendars, and instance ownership.
- Reconciliation store: which batches matched, mismatched, or remain inconclusive.
- Broker/exporter: backlog, consumers, unacked counts, DLQ, and pending replies.

The collector should run **independently** of workers, with monitored readiness and liveness probes. If the collector dies or loses `JobRepository` read access, a separate observability-loss alert must fire.

### 7.1. Illustrative Query for Last Completion Time

On standard JDBC metadata schemas in many Spring Batch versions, a reference signal can be queried via:

~~~sql
SELECT MAX(e.END_TIME) AS last_completed_at
FROM BATCH_JOB_INSTANCE i
JOIN BATCH_JOB_EXECUTION e
  ON e.JOB_INSTANCE_ID = i.JOB_INSTANCE_ID
WHERE i.JOB_NAME = :job_name
  AND e.STATUS = 'COMPLETED';
~~~

In production systems, prefer APIs like `JobExplorer` when feasible. Verify table/column names, timestamp types, and schemas for your deployed version. This metric proves only **Batch completion**, not `data_reconciled`. Never edit metadata tables to silence alerts; diagnose the true cause.

### 7.2. Defining Schedule Deadline-Missed Signals

The collector can compute a **custom metric**:

~~~text
batch_job_deadline_missed{job_name="daily_settlement"} = 1

When:
  the latest business period has a scheduled execution expected,
  the completion deadline has passed,
  and no completion/reconciliation evidence meets the SLO definition.

Value = 0 when the period is not yet due or success criteria are met.
~~~

For jobs skipping weekends, the collector consults the active calendar so it **does not** page falsely. When upstream dependencies lack data, define whether the SLO allows deferral or requires a distinct "upstream late" alert—never silently convert late runs into successes.

### 7.3. Detecting Stuck Jobs

An execution lingering in `STARTED` abnormally long may indicate a hung worker, thread deadlock, waiting DB transaction, or un-updated metadata after a process crash. Combine alerts using:

- `running age` compared against expected runtime for that job type and real volume.
- Recent progress: whether read/write counts or watermarks are advancing.
- Pod/process liveness and active threads/partitions.
- Connection pools, DB locks, broker unacked/pending replies.

**Never manually update `BATCH_JOB_EXECUTION.STATUS` to `FAILED`** just to clear an alert. Execution recovery must follow the runbook, including fencing old workers and verifying committed data.

## 8. Metrics and Alerts by Scaling Model

### 8.1. Multi-Threaded Step

Measure active threads, `TaskExecutor` queue depth, step/chunk durations, retries, rollbacks, JVM heap/GC, JDBC pool waits, and output business keys. When scaling concurrency leaves read/write throughput flat while pool waits or lock contention rise, **the bottleneck sits downstream**.

A single step can run multiple threads while counters still aggregate onto one `StepExecution`. Never assume stateful readers/writers are thread-safe; output mismatches or duplicate keys can indicate race conditions.

### 8.2. Parallel Steps

Measure duration/status per branch and the **critical path** to job completion. One branch finishing does not mean all branches are ready for a dependent downstream step. Stuck-step alerts should understand dependencies: a step intentionally waiting on an upstream gate should not fire as failed simply because its processed item count is 0.

### 8.3. Local and Remote Partitioning

Track assigned logical partitions, started/completed/failed partitions, max and p95 duration, per-partition input/output, and retried partitions. For remote partitioning, add dispatch latency, worker heartbeats/liveness, assignment ownership, reply lag, and worker loss events.

A single large partition can hold 70% of the data; thus `90% partitions completed` **does not prove** 90% of items are done. Track remaining work by record count or weight from the partition manifest.

### 8.4. Remote Chunking

The manager reads and dispatches chunk requests; workers process/write and send replies. Measure:

- Requests **dispatched** vs. replies **correlated** back to the execution.
- Unacked messages, oldest message age, redeliveries, and DLQ depth.
- Active processing workers, worker-side chunk latency, and round-trip latency.
- Committed business rows and reconciliation status.

If a worker commits to the DB but the reply is lost, the queue/manager may report the chunk incomplete while output already exists. Never blindly retry unless the writer/downstream enforces idempotency keys.

### 8.5. Downstream Resources Belong in Alerts

When scaling workers from 4 to 24, pressure can cascade:

~~~text
worker concurrency
    -> active JDBC connections
    -> DB lock wait / connection pending
    -> chunk latency
    -> job duration / queue lag
~~~

Alerting only on worker CPU can miss the root cause. Dashboards should align **throughput alongside pool waits, DB timeouts, broker lag, and downstream latency** on the same time axis to reveal the true effect of scaling workers.

## 9. Write Alerts with Clear Conditions

### 9.1. Principles

Every useful alert needs: **signal → condition → severity → routing target → runbook → recovery criteria**. Distinguish:

- **Page/P1:** corrupt data, critical business deadline missed, failure lacking automated recovery.
- **Warning/P2:** rising retries/backlog/latency risking missed deadlines or resource exhaustion while time remains to act.
- **Info:** concurrency rollout changes, mild partition skew, or tuning hints; do not wake on-call.

Throttle notification frequency, group by job/team, and **inhibit symptom alerts** once a root-cause alert fires. Never emit a separate page per failed partition or per worker timeout; a single DB outage could flood hundreds of duplicate pages.

### 9.2. Example Prometheus Alert Rules

The snippet below uses the **custom metrics from Section 5** with illustrative thresholds. It works only when your collector/exporter actually emits those exact metric names and labels. This shows the `groups` section of a Prometheus rules file, not a full Kubernetes `PrometheusRule` CRD.

~~~yaml
groups:
  - name: spring-batch-production
    rules:
      - alert: BatchJobDeadlineMissed
        expr: batch_job_deadline_missed{job_name="daily_settlement"} == 1
        for: 5m
        labels:
          severity: critical
          team: data-platform
        annotations:
          summary: "Batch daily_settlement missed its deadline"
          description: "Check scheduler, JobRepository, input source, and reconciliation status."
          runbook_url: "https://docs.example.invalid/runbook/batch-deadline"

      - alert: BatchJobFailedRecently
        expr: batch_job_failed_executions_15m{job_name="daily_settlement"} > 0
        for: 2m
        labels:
          severity: warning
          team: data-platform
        annotations:
          summary: "Batch daily_settlement has a failed execution"
          runbook_url: "https://docs.example.invalid/runbook/batch-failed"

      - alert: BatchJobRunningTooLong
        expr: batch_job_running_age_seconds{job_name="daily_settlement"} > 14400
        for: 10m
        labels:
          severity: warning
          team: data-platform
        annotations:
          summary: "Batch daily_settlement has been running longer than 4 hours"
          runbook_url: "https://docs.example.invalid/runbook/batch-stuck"

      - alert: BatchReconciliationMismatch
        expr: batch_reconciliation_unmatched_records{job_name="daily_settlement"} > 0
        for: 2m
        labels:
          severity: critical
          team: data-platform
        annotations:
          summary: "Batch output data does not match input"
          runbook_url: "https://docs.example.invalid/runbook/batch-reconciliation"

      - alert: BatchQueueUnackedTooOld
        expr: batch_queue_oldest_unacked_age_seconds{route="settlement"} > 900
        for: 10m
        labels:
          severity: warning
          team: data-platform
        annotations:
          summary: "Settlement messages unacknowledged past threshold"
          runbook_url: "https://docs.example.invalid/runbook/batch-broker"
~~~

The `example.invalid` URLs are **placeholders**—replace them with internal runbooks with proper access controls. Values like `4 hours` and `900 seconds` are not universal recommendations: large partitions may legitimately run longer. Tune by job type and SLA, or combine with actual progress rather than raw timeouts alone.

### 9.3. Alert on Loss of Observability

Losing metrics can be just as dangerous as a failing job. Add rules for:

~~~promql
# Example: last-success series for a critical job disappears.
absent(batch_job_last_success_timestamp_seconds{job_name="daily_settlement"})

# Check whether the durable exporter cannot be scraped:
up{job="batch-control-exporter"} == 0
~~~

`up == 0` only catches known targets failing scrapes; if a target vanishes from service discovery, you also need **absent / upstream discovery** checks. For timestamp gauges, add staleness alerts comparing exporter update timestamps or snapshot freshness. Never treat a missing series as "the job is healthy".

### 9.4. Avoid False Alerts After Restarts

In-JVM Micrometer counters **reset on process restart**. Prometheus handles counter resets inside `rate()`/`increase()` when scrapes are continuous, yet short-lived jobs or pods dying between scrapes can drop events. For paging on failed jobs, prefer metrics **derived from durable metadata**. Never treat `sum(all StepExecution writeCount)` as a unique progress counter if restarts can inflate it.

## 10. Minimal Dashboard Serving On-Call Engineers

An operational dashboard should answer **"which job, what data impact, where is it stuck, what do I do first?"** at a single glance.

| Section | Suggested Panels | Supported Action |
|---|---|---|
| **Batch overview** | Expected schedule, last start/success, current status, deadline, release | Spot late or failed jobs |
| **Execution progress** | Step & partition status, read/write/filter/skip, elapsed vs. baseline | Locate stalled stages and remaining work |
| **Remote workflow** | Queue depth/age, consumer count, unacked, pending replies, DLQ | Separate broker issues from worker issues |
| **Resources** | CPU, heap, GC, executor active/queued, JDBC pending, DB locks | Decide whether to lower or raise concurrency |
| **Data correctness** | Missing, extra, duplicate keys, value mismatches, control totals, reconciliation status | Decide whether output can be published |
| **Incidents** | Firing alerts, recent releases, runbook links, last deploy/config | Guide investigation and recovery |

The top-level dashboard should filter by `job_name`, `worker_group`, `environment`, and `release`. For execution drill-downs, link to an access-controlled `JobRepository` viewer or log search rather than stuffing every `jobExecutionId` into Prometheus labels.

### Signals That Must Be Read Together

Suppose workers scale from 4 to 12:

| Metric | Before | After | Illustrative Interpretation |
|---|---:|---:|---|
| Records/second | 2,500 | 2,650 | Minimal gain |
| JDBC pending connections | 0 | 14 | Waiting on pool |
| DB lock wait p95 | 20 ms | 160 ms | Rising contention |
| Chunk p95 | 0.8 seconds | 2.4 seconds | Degraded tail latency |

These numbers are **hypothetical** to illustrate diagnostic reasoning. More workers do not guarantee faster batches; lowering workers or tuning queries/pools may beat scaling further.

## 11. Align Metrics with Job Schedules and Pod Lifecycles

### 11.1. Long-Running Jobs

For multi-hour jobs, continuous scraping tracks worker state, heap, GC, JDBC pools, and backlogs. If a pod is killed, understand why runtime metrics vanish and rely on `JobRepository` to see which executions remained unfinished or need restarts.

### 11.2. Short-Lived or Scheduled Jobs

For a job running 30 seconds daily, a 60-second scrape interval alone can miss the entire run. Options:

- Run an always-on **scheduler/`JobRepository` collector** emitting last-start, last-success, failed execution, and deadline metrics.
- If using push metrics, carefully manage lifecycle, grouping cleanup, and stale series; push does not replace `JobRepository` truth.
- Record outcomes into a durable control store supporting reconciliation and post-process queries.

**Never base mission-critical monitoring solely on an in-JVM `Counter` inside a short-lived pod.** A crash before the next scrape can leave zero trace.

### 11.3. Monitoring Needs Its Own SLO

Monitor `scrape_success`, exporter liveness, alert evaluation, notification delivery to on-call, lag, `JobRepository` read health, and metric freshness. Temporarily pause the collector in staging to confirm your **observability-loss alert** fires.

## 12. Runbook When an Alert Fires

### Phase A — Confirm Signal and Impact Scope

1. Identify `job_name`, business period, release, environment, alert code, and start time.
2. Check actual status in `JobRepository`, scheduler, and control store; confirm whether runs were missed, duplicated, or overlapping.
3. Distinguish **data impact** (missing/duplicate/mismatch) from **performance impact** (slowness/lag).
4. Gather logs/traces by correlation ID and time window without copying raw PII into tickets or metric labels.

If data corruption is suspected, consider **pausing downstream publication** per policy before raising retries or scaling workers. If throughput is merely low, locate the bottleneck before changing concurrency.

### Phase B — Isolate by Architecture

| Symptom | Priority Checks | What to Avoid |
|---|---|---|
| Job never started | Scheduler, calendar, lock/leader election, `JobLauncher`, repository | Generating a new `run.id` before checking if it already ran |
| Job `STARTED` too long | Liveness, step/partition progress, deadlocks, DB locks | Hand-editing `BATCH_JOB_EXECUTION.STATUS` |
| Retries rising while CPU is low | JDBC pending waits, broker latency, external API limits | Blindly increasing threads |
| Queue lag rising, workers idle | Consumer groups/listeners, routing, auth, prefetch | Assuming readiness probes prove consumers work |
| Worker wrote DB, manager missed reply | In-flight, unacked, reply correlation, DB output | Replaying without idempotency |
| Slowest partition dragging on | Skew, manifest, data distribution, SQL | Changing partition names/ranges across restarts |
| Reconciliation mismatch | Source snapshot, missing/extra keys, skips/duplicates, sink watermark | Publishing data merely because job reported `COMPLETED` |

### Phase C — Controlled Recovery

For transient faults, apply bounded retry/backoff, lower concurrency, or tune pools backed by evidence. For failed executions, use Spring Batch restart once `JobInstance` is restartable and stale workers are confirmed stopped; keep the snapshot, partition manifest, and idempotency keys intact.

For remote chunking or partitioning, identify messages committed-but-unacked, pending replies, and DLQ states before replaying. On release rollbacks, verify compatibility of `ExecutionContext`, `JobRepository` schema, serializers, and data already written by the newer release.

### Phase D — Incident Closure Criteria

- Job/step/partition statuses are valid and any ambiguous work items are classified.
- Backlog, retries, and DLQ are back within acceptable bounds or tracked in a dedicated follow-up.
- Source snapshot and sink reconcile on counts, business keys, values, and approved exceptions.
- Alerts resolved **because conditions genuinely improved**, not from muting rules or dropping exporters.
- Timeline, root cause, mitigations, and preventive actions are documented.

## 13. Test Alerts via Fault Injection

For a production checklist, **configuring alert rules is not enough**; prove they fire accurately, route to the right responders, and resolve cleanly. Run tests in production-like staging or a controlled canary cohort.

| Test Scenario | Trigger Action | PASS Evidence |
|---|---|---|
| **Missed job run** | Block scheduler launch for test window | Scheduled deadline alert fires |
| **Job failure** | Inject intentional failure in reader/writer | Alert fires from persisted state with working runbook link |
| **Stuck job** | Stall a partition past test threshold | Running-age/progress alert fires without killing the pod |
| **Worker crash post-commit** | Inject fault between commit and ACK/reply | Redelivery detected; zero duplicate writes |
| **Unacked queue buildup** | Pause consumers or hold messages | Queue-age alert fires, distinct from normal lag |
| **Growing DLQ** | Send contract-invalid test message | Alert fires with owner and redacted error sample |
| **DB pool exhaustion** | Shrink pool or inject controlled contention | Warning tracks pending pool waits/latency and slowdown |
| **Partition skew** | Concentrate most work in one partition | Dashboard shows max/p95 duration and remaining work |
| **Data mismatch** | Drop or duplicate one business key | Reconciliation alert fires and blocks publication |
| **Collector disconnect** | Pause test exporter | Observability-loss alert fires instead of showing green |
| **Alert recovery** | Clear root cause or meet test SLO | Alert transitions to resolved with history logged |
| **Notification path** | Trigger controlled test rule | Reaches right recipients at right severity without paging floods |

Also test **false positives**: jobs intentionally skipping holidays, workers draining cleanly during rolling deployments, transient queue backlog well within SLA, or jobs waiting on approved upstream gates. Alerts must distinguish legitimate slowness from actionable failures.

### 13.1. Acceptance Evidence Record

Capture for each critical alert:

~~~text
Alert name:
Metric and source:
SLO / firing condition:
Severity:
Owner / notification channel:
Runbook URL:
Fault injection scenario:
Fault start time:
Alert firing time:
On-call receipt time:
Resolved time:
Evidence data/JobRepository is accurate:
Last drill date and config version:
~~~

This is an operational template for the team to complete, not a built-in Spring Batch data structure. For critical alerts, prove the entire chain: **detect → route → human actionable response → resolve**.

## 14. Common Metrics and Alerting Design Mistakes

**1. Only having CPU/heap dashboards.** Cannot tell if a job missed its schedule, got stuck, or corrupted data.

**2. Alerting only on `COMPLETED` while ignoring reconciliation.** Batch status never replaces missing/extra/value-mismatch checks at the business sink.

**3. Relying solely on in-memory metrics in short-lived pods.** Pods exiting between scrapes leave no dashboard evidence.

**4. Putting `jobExecutionId`, `customerId`, or `transactionId` in labels.** Explodes cardinality and risks leaking correlated personal data.

**5. Summing `writeCount` across restarts as unique output.** The same business keys may be retried; reconcile actual target data.

**6. Concluding drain is complete from queue depth = 0.** Brokers may still hold unacked messages, pending replies, or active worker writes.

**7. Setting `job duration > 1h` globally across all jobs.** Different SLAs and volumes cause noisy false alarms and alert fatigue.

**8. Adding workers on latency alerts without checking DB pools/locks.** Can worsen contention.

**9. Leaving collectors or scrape targets unmonitored.** Blindness is easily mistaken for a healthy system.

**10. Having alerts without runbooks, owners, or notification tests.** During a real outage, responders lack clarity on impact and safe recovery steps.

**11. Paging independently on every single partition.** One DB outage can trigger hundreds of pages; group alerts by root cause and job.

**12. Logging full chunk requests or PII-laden exceptions for "observability".** Personal data leaks into logs/APM/DLQ; use safe error codes and access-controlled correlation IDs.

## 15. Real-World Scenario: Alerts When Scaling Workers

A settlement system uses remote partitioning for **10 million transactions** nightly across 80 partitions. A green release scales workers from 8 to 24 to shorten runtime.

Post-rollout, dashboards show these illustrative signals:

| Metric | Before Rollout | After Rollout |
|---|---:|---:|
| Active workers | 8 | 24 |
| Throughput | 3,200 records/sec | 3,350 records/sec |
| JDBC pending connections p95 | 0 | 16 |
| Chunk p95 duration | 1.1 seconds | 3.8 seconds |
| Retries from DB timeouts / 15 min | 2 | 145 |
| Failed partitions | 0 | 7 |
| Missing business keys | 0 | Reconciliation pending |

These figures illustrate diagnostic reasoning. Operations sees flat throughput while the JDBC pool and DB become the bottleneck. Remediation steps:

1. Stop scaling workers further; preserve snapshots and execution IDs to bound impact.
2. Pause new dispatches or reduce concurrency via manager controls, letting in-flight work drain cleanly.
3. Inspect pool sizing, query plans, lock waits, and retry policies; prevent retry storms.
4. Verify the 7 failed partitions are restartable, old workers have stopped, and the writer is idempotent.
5. Re-run failed work per metadata/manifest, then reconcile all 10 million inputs against outputs.
6. Evaluate the rollout by **time to reconciled data completion** rather than pod count.

With CPU metrics alone, this incident might be misread as "workers still have headroom, keep scaling". Proper metrics pinpoint the **DB bottleneck**, and proper alerts prevent missed deadlines and corrupted outputs.

## 16. Production Acceptance Checklist

### A. Signals and Data Sources

- [ ] Schedules, deadlines, workload classes, success criteria, and SLOs are defined per critical job.
- [ ] Scheduler, last start/success, failures, and stuck-job metrics come from a durable source.
- [ ] `JobExecution`/`StepExecution` status, duration, read/write/filter/skip/rollback counters are verified on the deployed version.
- [ ] Scaling-specific metrics exist: executor queue/threads, partition progress/skew, remote workers, broker unacked/DLQ/pending replies.
- [ ] CPU/heap/GC, connection pools, DB waits, and downstream timeouts are captured to pinpoint bottlenecks.
- [ ] Snapshot/business-key reconciliation emits application-defined `MATCHED/MISMATCH/INCONCLUSIVE` states.

### B. Observability Pipeline

- [ ] Actuator/Micrometer/exporters are configured with active scrape targets and endpoint security policies.
- [ ] Short-lived jobs are covered by a durable collector/controller reading `JobRepository` and schedules.
- [ ] Missing metrics, collector downtime, stale series, and lost target discovery are tested.
- [ ] Metric names, units, labels/retention, and owners are standardized; zero PII or high-cardinality IDs in labels.
- [ ] Dashboards filter by release/job and drill down into access-controlled logs/traces/metadata.

### C. Alerts and Response

- [ ] Alerts exist for missed deadlines, failed executions, stuck/stalled runs, and unreconciled data.
- [ ] Warnings cover backlog/message age, redeliveries/DLQ, rising retries, DB pool waits, and resource saturation.
- [ ] Thresholds derive from real workloads, calendars, and SLOs—never unverified defaults.
- [ ] Alerts specify severity, owner, channel, runbook URL, firing/resolved conditions, and grouping/inhibition rules.
- [ ] Observability-loss alerts exist; missing time series are never treated as healthy.
- [ ] Fault injection, notification routing, false positives, and alert recovery are tested with saved evidence.

### D. Data Integrity and Recoverability

- [ ] Writers enforce idempotency or safe recovery under retries and redeliveries.
- [ ] Restarts rely on compatible metadata and checkpoints rather than spawning new `JobInstance`s to "rerun".
- [ ] Runbooks cover fencing, draining, pending replies/DLQ handling, and release rollbacks.
- [ ] Procedures exist to block publication on output mismatches or inconclusive reconciliation.
- [ ] An on-call responder verifies data correctness before closing any data-related incident.

**Go/No-Go condition:** if delayed jobs go undetected, there is no proof alerts reach on-call, or output correctness cannot be confirmed, **"Metrics and alerts configured"** is **not complete** even if dashboards exist.

## 17. Self-Check Questions

**Question 1.** Why can a Spring Batch job exposing `/actuator/prometheus` still miss its schedule unnoticed?

*Hint:* Unlaunched jobs emit no runtime metrics, and short-lived pods can exit before scraping. You need a durable collector reading the scheduler and `JobRepository`.

**Question 2.** Workers scale from 4 to 16; throughput stays flat while JDBC pending connections surge. What should alert?

*Hint:* Pool waits, DB locks/timeouts, chunk latency, and throughput/SLO. Diagnose DB contention before scaling further.

**Question 3.** Can `writeCount=1000000` prove the target contains exactly 1 million unique keys?

*Hint:* No. Retries, restarts, and out-of-transaction side effects can diverge from the business sink; reconcile by key and value.

**Question 4.** Why should `jobExecutionId` not be a Prometheus label for easier debugging?

*Hint:* Cardinality grows unboundedly per run, inflating cost and hurting queries. Use job/release/outcome labels on metrics, and keep IDs in logs, traces, and the `JobRepository` viewer.

**Question 5.** Metrics disappear when an exporter dies, and the dashboard no longer shows red lines. Is the system healthy?

*Hint:* No. You need observability-loss alerts: unscrapeable targets, absent/stale series, and exporter metadata-read failures.

**Question 6.** A job reports `COMPLETED`, yet reconciliation finds 2 missing transactions. Which alert takes priority?

*Hint:* Data mismatch alerts are critical; halt publication/closing per policy, investigate snapshots, writers, and retries, remediate cleanly, and re-reconcile.

## Conclusion

Metrics and alerts are truly production-ready only when the system measures **schedules, execution status, progress, resource bottlenecks, and output accuracy**, turning those signals into **actionable paged alerts and rehearsed recovery workflows**. When scaling Spring Batch across threads, partitions, or workers, use Micrometer/Actuator for runtime visibility, read `JobRepository` and schedules through a durable collector to catch missed jobs, watch brokers/DBs for bottlenecks, and reconcile data to prove correctness. Check off `"Metrics and alerts configured"` only after fault scenarios, notifications, and recovery all have test evidence.
