# Defining SLAs and Batch Windows

A Spring Batch job that reads 60 million records yet takes 7 hours to complete may be technically functional while still **failing business requirements** if data must be ready before 06:00. Conversely, adding workers to finish in 2 hours may add no value if the job is only permitted to access the database during a 4-hour window and the extra load degrades online transactions.

Therefore, before choosing multi-threaded steps, parallel steps, partitioning, or remote processing, you must define the **SLA** (*Service Level Agreement*) and **batch window** using measurable, verifiable numbers. This topic belongs to the **Demand Analysis** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling large data processing based on real bottlenecks while ensuring thread safety, retry/restart behavior, and on-time operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish SLA, SLO, and SLI when measuring a Spring Batch pipeline.
2. Translate a requirement like "data must be ready tomorrow morning" into an explicit deadline, input-readiness milestone, quality criteria, and execution window.
3. Build a **time budget** covering startup, processing, verification, result publication, and recovery buffer time.
4. Calculate minimum throughput and required capacity from input volume, deadlines, and growth constraints.
5. Analyze dependencies, the critical path, and shared resources to select an appropriate scaling model.
6. Design early alerts when a job is at risk of missing its SLA, rather than finding out only after the deadline has passed.
7. Define acceptance criteria using a reproducible workload, measurement thresholds, and failure/restart scenarios.

## 2. How Are SLA, SLO, and SLI Different?

These three concepts are related but distinct:

| Concept | Meaning | Batch Example |
| --- | --- | --- |
| **SLA** | Service commitment to partners/users, often carrying accountability or consequences if missed | Daily transaction report for day D must be published no later than 06:00 on day D+1 Vietnam time |
| **SLO** (*Service Level Objective*) | Quantitative operational target, potentially stricter than the commitment to preserve headroom | 99.9% of eligible runs complete and publish before 05:45 over a quarter |
| **SLI** (*Service Level Indicator*) | Actual measurement used to evaluate the objective | Share of runs with succeeded status, complete data, and `publishedAt ≤ deadline` |

An SLA is not simply "how many minutes the job took to run." A job with `BatchStatus.COMPLETED` can still breach its SLA if records are missing, publication is late, data is stale, or downstream consumers cannot access it. Separate the measurement dimensions:

- **Timeliness:** was the output ready before the deadline?
- **Completeness:** was the entire required data scope processed?
- **Correctness/quality:** do monetary totals, counts, unique keys, reconciliation, and business rules pass?
- **Freshness:** up to what point in time does the output represent the data?
- **Availability:** can downstream consumers read and use the published output?
- **Recoverability:** if the job fails, is there enough time to fix and restart it before the deadline?

For instance, a job finishing at 05:00 that only includes transactions up to 20:00 on day D (instead of 23:59:59) may be **on time** yet **fail freshness/completeness**.

### 2.1. Writing a Measurable SLO

Sample wording:

> For each **business date D** with valid upstream input ready by 00:15 on day D+1, the system must publish a complete data snapshot covering through the end of day D before 05:30 (`Asia/Ho_Chi_Minh` timezone). A run counts as successful when reconciliation checks pass, the checkpoint/manifest is complete, and downstream systems can read the snapshot. Over one quarter, at least 99.5% of eligible runs must meet this target; every breach must be logged and investigated.

This is a **hypothetical template**, not a default Spring Batch SLA. When finalizing a real SLA, agree on:

1. Measurement unit: **per day**, per settlement cycle, per incoming file, or per processing batch?
2. Which runs go into the denominator: holidays, zero-input days, reprocessing, backfills, or test runs?
3. Which timezone governs the deadline, and how are Daylight Saving Time (*DST*) transitions handled?
4. Does "complete" mean `JobExecution.COMPLETED`, final DB commit, or **verified and published output**?
5. Does late upstream input shift the deadline? Who owns it, and what exclusions are agreed?
6. What alerts, rollbacks, interim deliveries, or business workflows are triggered by an SLA breach?

If a job runs once per day, a 99.9% SLO over 30 days allows theoretically about `0.03` late runs; this is not a usable "0.03 failure budget" because a single late run is an integer event. Choose an **evaluation window** and breach-handling rules suited to the job's run frequency.

### 2.2. Data Quality Is Part of the Outcome

Do not define only:

~~~text
SLA met when JobExecution.status == COMPLETED
~~~

Replace it with a composite criterion:

~~~text
run_success =
    job_completed
    AND input_watermark >= expected_cutoff
    AND processed_count + accepted_rejections == expected_count
    AND reconciliation_passed
    AND output_published
    AND output_readable_by_downstream
    AND published_at <= deadline
~~~

This is an illustrative policy expression. `accepted_rejections` must belong to an agreed list of valid data errors; do not treat every skipped row as acceptable. You can also maintain separate SLOs for **data quality**, **timeliness**, and **availability** to pinpoint breach causes more clearly.

## 3. Defining Timeline Milestones Before Measuring Throughput

Build a timeline covering data sources, batch execution, downstream consumers, and operational rules. For example, a summary report for business day D:

| Milestone | Timestamp (D+1, UTC+07:00) | Meaning |
| --- | --- | --- |
| **Data cutoff** | End of 23:59:59 day D | Required business data boundary |
| **Input ready** | 00:15 | Upstream confirms a complete snapshot with no further updates |
| **Earliest batch start** | 00:30 | Heavy job is permitted to start |
| **Expected finish** | 04:45 | Internal operational target ahead of deadline |
| **Publish deadline** | 05:30 | Verified results are readable downstream |
| **Business consumption** | 06:00 | Report is used in business operations |

In this example, the pipeline window from **00:30 to 05:30 = 300 minutes**, yet **not all 300 minutes are available solely for item processing**: initialization, input loading, verification, and failure reserve also take time. The 00:15–00:30 gap is a buffer between upstream readiness and job start, not automatically part of batch execution time.

### 3.1. Distinguishing Window Types

| Concept | Question to Answer |
| --- | --- |
| **Business data window** | Which day/period's data is being processed? Is the cutoff by event time or processing time? |
| **Input readiness window** | By when does upstream guarantee data readiness; how late can it arrive? |
| **Execution window** | From when to when is the job permitted to consume heavy resources? |
| **Maintenance/blackout window** | When is access to the database, network, or downstream restricted? |
| **Publish/availability window** | By when must results be verified, promoted to official status, and made readable to users? |
| **Recovery window** | If the job fails, how much time remains to detect, fix, and restart? |
| **Backfill window** | When is historical reprocessing allowed without impacting the current cycle? |

The difference between *data window* and *execution window* is critical: processing day D's data may start after midnight on D+1. Finishing on time does not by itself prove that day D's exact data was used.

### 3.2. Timezones and DST

Specify timezones using IANA identifiers such as `Asia/Ho_Chi_Minh`, rather than writing "local time." In timezones with DST, `02:30` may **not exist** or may occur **twice** on transition days. Handling rules must be agreed upon: keep deadlines by wall-clock time, use UTC timestamps, or adjust schedules on transition days.

For deadlines, store **timezone-aware timestamps**, compare using `Instant`/UTC, and format in the business timezone when reporting. Avoid assuming two timestamps at the "same time of day on consecutive days" are always 24 hours apart in DST regions.

## 4. Building a Realistic Time Budget

Let:

- `W` = total minutes in the execution + publish window.
- `Tsetup` = time spent waiting for resources, initializing, and preparing inputs.
- `Tvalidate` = time for quality checks, reconciliation, and publication.
- `Tdownstream` = handoff and downstream verification time (if included in the deadline).
- `Trecovery` = reserve budget for error detection, retries, restarts, or incident handling.
- `Tprocess` = time available for core data processing.

\[
T_{\mathrm{process}}
= W-T_{\mathrm{setup}}-T_{\mathrm{validate}}
-T_{\mathrm{downstream}}-T_{\mathrm{recovery}}
\]

For the 00:30–05:30 window = **300 minutes**, an illustrative plan:

| Component | Budget |
| --- | ---: |
| Startup, acquiring input sources, manifest check | 15 minutes |
| Chunk/partition processing | **225 minutes** |
| Reconciliation and quality validation | 15 minutes |
| Downstream publication/handoff | 15 minutes |
| Reserve for errors, retries, restarts | 30 minutes |
| **Total** | **300 minutes** |

The 30-minute reserve is **not a stage that runs at the end**. It is time deliberately kept unallocated in the normal schedule so recovery remains possible when failures occur. When no errors happen, the pipeline finishes before 05:00, leaving headroom.

These numbers are an initial budget; adjust them using actual duration distributions from production or representative load tests. When the SLA demands high reliability, use **p95/p99 durations** and failure simulations instead of average runtime alone.

### 4.1. Calculating Minimum Throughput

Suppose each day **60 million independent items** must be processed within `Tprocess = 225 minutes`:

\[
R_{\mathrm{required}}=
\frac{60{,}000{,}000}{225\times60}
\approx 4{,}444\ \text{items/second}
\]

This is **completed, durably persisted** throughput, not input read speed or task submission rate. To operate at around **80% of measured capacity** to preserve headroom, useful capacity under representative load must be at least:

\[
R_{\mathrm{capacity}}
\ge \frac{4{,}444}{0.8}
\approx 5{,}556\ \text{items/second}
\]

**80% is an illustrative choice**, not a "Spring Batch rule." If the system is only stable at 65% when other jobs share the DB, choose a smaller safety factor after testing. Never forecast throughput by taking read speed (items/s) and assuming the processor and writer will keep up.

### 4.2. Forecasting Growth

If data grows 50% to **90 million items/day** while the time budget stays fixed:

\[
R_{\mathrm{required,new}}
=\frac{90{,}000{,}000}{13{,}500}
\approx 6{,}667\ \text{items/second}
\]

Targeting 80% capacity utilization:

\[
R_{\mathrm{capacity,new}}\ge\frac{6{,}667}{0.8}
\approx 8{,}334\ \text{items/second}
\]

Even if a job barely meets its SLA today, its architecture may fall short when input volume grows rapidly. Explicitly document **projected quarterly/annual scale**, daily peak distributions, month-end closing days, and backfill waves.

## 5. Measuring "Runtime" at the Right Boundaries

Saying "the job ran for 2 hours" is imprecise when in reality the scheduler waited 45 minutes for input data, the step processed for 2 hours, validation took 15 minutes, and publication took another 20 minutes. Choose measurement boundaries that match the SLA.

~~~mermaid
flowchart LR
    A["Upstream cutoff"] --> B["Input ready"]
    B --> C["Scheduled / queued"]
    C --> D["Job start"]
    D --> E["Read / process / write"]
    E --> F["Commit completed"]
    F --> G["Reconciliation"]
    G --> H["Publish"]
    H --> I["Downstream readable"]
~~~

You can measure separately:

- **Data freshness lag:** from data cutoff to the moment output satisfies access criteria.
- **Queue/start lag:** from input ready or scheduled start until `JobExecution` actually starts.
- **Job runtime:** from `JobExecution.START_TIME` to `END_TIME` (define how null values are handled).
- **Processing time:** duration of step/chunk execution, not automatically equal to job runtime.
- **Publish lag:** from final data commit until downstream consumers can read the results.
- **Total SLA latency:** from the committed business cutoff to valid published output.

Use `JobRepository` to track job/step executions, combined with logs/metrics and publication signals from downstream systems. Do not rely solely on `JobExecution.COMPLETED` as the "data product available" event if validation and publication happen outside the job.

## 6. Reading the Dependency Graph and Critical Path

A batch pipeline often has dependent branches rather than a single job:

~~~mermaid
flowchart TD
    A["Source A ready"] --> J1["Normalize A<br/>40 min"]
    B["Source B ready"] --> J2["Normalize B<br/>70 min"]
    J1 --> J3["Join + enrich<br/>60 min"]
    J2 --> J3
    J3 --> J4["Aggregate<br/>45 min"]
    J4 --> J5["Validate + publish<br/>20 min"]
~~~

If A and B become ready at the same time and the two normalization steps can run in parallel, the ideal critical path is:

\[
70+60+45+20 = 195\ \text{minutes}
\]

Summing all steps to 235 minutes is **wrong** when the two branches truly run concurrently. Conversely, taking only the longest step of 70 minutes and ignoring downstream dependent steps is also wrong.

When calculating the critical path, also factor in:

- When **each individual source** actually becomes ready; source B arriving 40 minutes late can push back the entire pipeline.
- Shared resources: two branches may effectively serialize if the database can handle only one large query at a time.
- Queue, connection, and lock wait intervals, not just CPU time.
- Abnormal data rates, partition *skew*, and retry counts.
- Manual data review/approval time if it is a mandatory SLA gate.

**Parallel steps** only improve the deadline when branches are independent and do not contend on a shared bottleneck. Adding threads will not automatically shorten the critical path if dependencies force sequential execution.

## 7. Choosing a Scaling Architecture Based on Time and Resource Limits

First measure current throughput and identify which part of the critical path is consuming the time budget. Then choose an appropriate scaling approach:

| Situation | Candidate Design to Test | Must Verify |
| --- | --- | --- |
| Sequential job already meets deadline with generous headroom | Keep it simple, optimize I/O and observability | Avoid adding unnecessary complexity |
| Single step processes independent chunks, processor waits on I/O | Multi-threaded step | Thread-safe reader/writer, checkpoint/restart, connection pool |
| Independent steps are running sequentially | Parallel steps | Dependencies, shared DB/API, and transactions |
| Data splits cleanly into stable ID/file/key ranges | Local partitioning | Partition balance, stable names, `@StepScope` readers, failed-partition restart |
| One machine lacks CPU/IO or independent scaling is needed | Remote partitioning | Worker scheduling, metadata, network/broker, input accessibility, idempotency |
| Manager reader is fast enough but processor/writer is the bottleneck | Remote chunking | Manager bottleneck, request/reply topology, delivery, retries, idempotency |
| Writer hits DB locks/IOPS or API 429 | Optimize downstream, throttle rate, shard keys, batching | Adding threads may worsen SLA misses |
| One partition drags on disproportionately | Improve partitioning strategy and skew | Total data, checkpoints, and overhead of many partitions |

A valid architectural choice requires **load-test evidence**. For example, if the manager reads at most 3,000 items/second while the target is 5,556 items/second, adding remote-chunking workers will not fix the manager reader's bottleneck. You may need input partitioning, source query optimization, or a different pipeline design.

### 7.1. Initial Concurrency Estimation

Suppose a single worker steadily processes **400 items/second** on representative data with no shared bottleneck:

\[
N_{\text{theoretical}} \approx \left\lceil
\frac{5{,}556}{400}\right\rceil = 14\text{ workers}
\]

This is only an **ideal estimate**. Test 4, 8, 12, and 16 workers and measure *end-to-end* throughput. As workers increase, the database, CPU, network, or HTTP quotas may reduce per-worker throughput. A job with 14 workers does not necessarily achieve 14 × 400 = 5,600 items/second.

### 7.2. Never Trade Away Restartability Just to Hit Runtime

With multiple workers or partitions, ensure:

- Each partition's data range is deterministic and non-overlapping.
- `ItemStream`/`ExecutionContext` checkpoints support clean recovery.
- Writers are idempotent or protected by business keys against duplicate writes.
- Retries/skips are bounded, reconciled, and accurately reflected in output quality.
- Input data does not mutate between restarts of the same `JobInstance`.
- Total concurrency stays within JDBC connection, broker, and API budgets.
- Error detection and restart duration are included in the recovery budget.

If a job only meets its deadline when **zero errors occur**, and any transient failure guarantees an SLA miss, that configuration does not satisfy resilient operational goals.

## 8. Designing the Recovery Budget Based on When Failures Happen

A time budget stating "30 minutes for retries" is inadequate if the job can fail right before the deadline. Model the full recovery sequence:

\[
T_{\mathrm{recovery\ needed}}
=T_{\mathrm{detect}}+T_{\mathrm{diagnose}}
+T_{\mathrm{restart}}+T_{\mathrm{remaining\ work}}
+T_{\mathrm{revalidate/publish}}
\]

For example, a failure occurs at 04:30, deadline is 05:30, and 15 minutes of processing remain:

| Activity | Duration |
| --- | ---: |
| Detection and alerting | 3 minutes |
| Triage/fixing transient issue | 10 minutes |
| Restarting the exact JobInstance | 2 minutes |
| Running remaining work | 15 minutes |
| Reconciliation and publish | 15 minutes |
| **Total** | **45 minutes** |

With 60 minutes until the deadline, there is **still 15 minutes of headroom** under these assumptions. If the failure occurs at 05:05 with the same remaining work, the system cannot meet the deadline without faster recovery, a fallback plan, or a pre-agreed business exception.

### 8.1. Designing Three Alert Tiers

- **Early warning:** projected `estimatedCompletionAt` passes the internal target, e.g., 04:45.
- **At-risk:** remaining time is less than **estimated remaining processing + validation/publish + recovery cushion**; trigger action and notify the owner.
- **Breached:** deadline passed without valid, available output; record the breach per policy.

Do not alert only when `JobExecution.status == FAILED`. A job still in `STARTED` state that is only 10% done with 15 minutes left may already be certain to breach its SLA.

### 8.2. Estimating Completion from Actual Speed

Let:

- `Nremaining` = estimated remaining valid items.
- `Robserved` = *committed items/second* throughput over a sufficiently long observation window.
- `Tfinalize` = time for validation, publication, and remaining steps.
- `TrecoveryCushion` = reserve buffer required at the observation point.

\[
T_{\mathrm{ETA}} \approx
\frac{N_{\mathrm{remaining}}}{R_{\mathrm{observed}}}
+T_{\mathrm{finalize}}
\]

If `Robserved = 0` or is unreliable, do not report an infinite ETA silently; report an unpredictable/stalled state, including stall/no-progress detection. With partition skew or multi-step pipelines, a flat total items/second ETA can be overly optimistic; use **critical-path ETA** and per-partition duration distributions instead.

Illustrative alerting logic:

~~~text
available_seconds = deadline - now
need_seconds = estimated_remaining_processing
             + remaining_validation_and_publish
             + recovery_cushion

if now >= deadline and not output_valid_and_published:
    SLA_BREACHED
else if available_seconds < need_seconds:
    SLA_AT_RISK
else:
    SLA_ON_TRACK
~~~

The `SLA_AT_RISK` indicator is a **forecast**, not an actual SLA breach yet. Alert payloads should include business date, JobInstance/JobExecution, input watermark, ETA, remaining work, and owner contact.

## 9. Java Example: Computing Deadline and Required Throughput

The following pure `java.time` example has no Spring Batch version dependencies; it demonstrates converting a business date into a timezone-aware deadline and calculating throughput against a time budget. Production applications should read business date, volume, and timezone from controlled job parameters/configuration.

~~~java
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class BatchSlaBudget {

    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    public record Budget(
            ZonedDateTime earliestStart,
            ZonedDateTime deadline,
            long processingSeconds,
            long requiredItemsPerSecond) {}

    public static Budget forBusinessDate(
            LocalDate businessDate, long expectedItems) {

        if (expectedItems < 0) {
            throw new IllegalArgumentException("expectedItems < 0");
        }

        LocalDate executionDate = businessDate.plusDays(1);
        ZonedDateTime earliestStart =
                executionDate.atTime(LocalTime.of(0, 30))
                        .atZone(BUSINESS_ZONE);
        ZonedDateTime deadline =
                executionDate.atTime(LocalTime.of(5, 30))
                        .atZone(BUSINESS_ZONE);

        Duration totalWindow = Duration.between(
                earliestStart.toInstant(), deadline.toInstant());

        // 15 minutes setup, 15 minutes validation, 15 minutes publish,
        // 30 minutes retry/restart buffer.
        Duration reserve = Duration.ofMinutes(75);
        long processingSeconds =
                totalWindow.minus(reserve).getSeconds();

        if (processingSeconds <= 0) {
            throw new IllegalStateException("No processing time budget");
        }

        long requiredRate = (long) Math.ceil(
                (double) expectedItems / processingSeconds);

        return new Budget(
                earliestStart, deadline,
                processingSeconds, requiredRate);
    }

    public static void main(String[] args) {
        Budget budget = forBusinessDate(
                LocalDate.of(2026, 11, 25), 60_000_000L);
        System.out.println(budget);
        // 13,500 processing seconds; requires >= 4,445 items/s
        // (rounded up from 4,444.44).
    }
}
~~~

**Note:** This example uses `ZonedDateTime` and converts to `Instant` when computing durations to reduce timezone mistakes. In DST regions, policy for nonexistent or ambiguous local times must still be agreed upon with the business. `expectedItems` must also come from a reliable manifest; for sources that cannot be counted upfront, measure in bytes/partitions or input coverage and express ETA uncertainty explicitly.

To include **20% headroom**, divide `requiredItemsPerSecond` by 0.8 during sizing. Do not confuse `4,445` in the code with `5,556`, which was the recommended capacity with reserve headroom in the earlier example.

## 10. Scheduling, Run Eligibility, and Window Protection

Spring Batch provides job execution, metadata, retry/restart, and launch APIs; **triggering schedules** are usually handled by another component such as Spring `@Scheduled`, Quartz, Kubernetes CronJob, or a data orchestrator. Those choices do not change the SLA: the scheduler only emits the start signal, while the outcome must still beat the deadline.

An orchestration workflow typically needs to:

1. Wait for an `input_ready` signal or complete manifest, rather than starting solely because the clock hits 00:30.
2. Verify the exact **business date** and identifying `JobParameters`; check whether a job for the same period is already running or finished.
3. Launch the pipeline within the permitted execution window.
4. Track status and progress via `JobRepository`, metrics, and downstream signals.
5. On failure, perform retry/restart on the **exact same JobInstance**, preserving checkpoints and the input snapshot.
6. Reconcile output and publish the snapshot via atomic swap/versioning where applicable.
7. Record `publishedAt` and SLI/SLA results, sending alerts when at-risk or breached.

### 10.1. Overlapping Schedules and Backfills

If cycle D runs long into when cycle D+1 starts, define a clear policy:

- **Disallow overlap:** pause the new cycle, prioritize recovering the old cycle, and accept or escalate the new deadline risk.
- **Controlled overlap:** allocate separate resource quotas, isolate inputs/outputs by business date, and avoid metadata/DB contention.
- **Priority queue:** prioritize the current cycle and run backfills when spare capacity exists, while still monitoring each cycle's individual deadline.

Never increment `run.id` to "restart" a failed cycle: that can create a **new JobInstance** and lose the ability to skip already-completed data. Backfills differ from restarts and require dedicated job parameters, output versioning, and reconciliation plans.

### 10.2. Blackouts and Shared Resources

A 00:30–05:30 window on paper does not mean full capacity is available the whole time. If database backups run 02:00–02:45, network maintenance locks links 03:00–03:15, or the target API throttles overnight, you may need to:

- Separate read/transform stages from write-restricted intervals.
- Adjust schedules or coordinate maintenance windows with other systems.
- Use staging/snapshots and commit/publish only during allowed times.
- Monitor impact on online workloads; prioritize online transaction SLAs if they carry stricter commitments.

Never count a 45-minute blackout inside `Tprocess` as full processing time when all writers are effectively blocked.

## 11. Tracking SLIs and Reporting SLAs Across Days

Measuring SLAs requires **one summary record per business run**, not just a `JobExecution` row. At a minimum, include:

| Field | Meaning |
| --- | --- |
| `businessDate` / `jobKey` | Identifies the data period and workflow |
| `inputCutoff` / `inputReadyAt` | Source data boundary and readiness timestamp |
| `scheduledStartAt` / `actualStartAt` | Scheduled time and actual execution start |
| `deadlineAt` / `publishedAt` | Deadline and when valid output became available |
| `jobInstanceId` / `lastJobExecutionId` | Links to Spring Batch metadata and restart history |
| `expectedCount` / `committedCount` | Input scope and durably persisted output |
| `reconciliationStatus` | Quality verification status |
| `eligible` / `eligibilityReason` | Whether the run counts in the SLO denominator |
| `outcome` / `breachReason` | Met, missed, or undetermined; breach root cause |

Example formula for on-time attainment over a reporting period:

\[
\mathrm{SLO\ attainment}
=\frac{\text{eligible runs meeting all criteria}}
{\text{total eligible runs}}\times100\%
\]

If there are 92 eligible runs in a quarter and 91 succeed, the rate is:

\[
91/92\times100\%\approx98.91\%
\]

This **misses** a 99.5% SLO. Exclusions for late upstream input must be defined before looking at results; never retroactively drop failed days from the denominator to make the SLO look better. Commercial SLAs may also use different formulas or evaluation periods than internal SLOs.

### 11.1. Essential Metrics

- **End-to-end:** input readiness lag, scheduled-to-start lag, job runtime, publish lag, deadline slack.
- **Spring Batch:** job/step status, read/write/skip/retry/rollback/commit counts, durations, per-partition progress.
- **Bottlenecks:** CPU, GC, disk I/O, JDBC pool active/pending, DB locks and slow queries, broker lag/unacked, HTTP rate limits/429s.
- **Stability:** restart count, recovery duration, poison messages, duplicate/reconciliation failures.
- **Business correctness:** coverage/cutoff checks and pre-publish reconciliation metrics.

Data from `JobRepository` commonly includes `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and execution contexts. Maintain proper retention to cross-reference runs and restarts; never purge metadata for jobs that may still need recovery.

### 11.2. Alerts Based on Remaining Time

An example operational policy:

| Situation | Hypothetical Threshold | Action |
| --- | --- | --- |
| Input ready delayed | Manifest missing at 00:15 | Alert upstream, update ETA and run eligibility |
| Start lag | Still not started by 00:45 | Inspect scheduler, backlog, and connectivity |
| Throughput drop | Commit throughput below required rate over a reliable observation window | Inspect DB/API/CPU and ETA |
| ETA at risk | Projected completion + publish after 05:15 | On-call investigates, opens recovery runbook |
| SLA breached | Past 05:30 and output is invalid or unreadable | Record breach, notify SLA owner |

These thresholds are **illustrative** and should not be hardcoded without measuring a baseline. Clarify who receives alerts, severity levels, on-call coverage, escalation paths, and fallback actions when the deadline cannot be met.

## 12. Building an SLA-Linked Capacity Test Plan

A worthwhile benchmark must answer: **"Under representative volume and adverse conditions, does the pipeline publish valid data on time?"**

### 12.1. Load Matrix

| Scenario | Data | Purpose |
| --- | --- | --- |
| Typical day | Average volume, normal error rate | Establish baseline |
| Peak day | Historical p95/p99 record count | Verify headroom |
| Month/quarter-end | Skew differences and heavy queries/writes | Catch period-close bottlenecks |
| Growth forecast | 1.5–2x typical based on projections | Validate growth capacity |
| Input arrives late | Input ready after committed milestone | Test dependencies and deadline policy |
| DB degradation | Elevated SQL latency, pending pool requests | Test downstream limits |
| Worker crash / restart | Failure after committing several chunks | Measure recovery time and duplicate-free state |
| Concurrent online load | DB/API serving live business traffic | Assess shared-resource impact |

### 12.2. Sample Acceptance Criteria

Example *engineering acceptance* plan before production (thresholds must be signed off by product owners):

- With 60 million records on an immutable snapshot, final output is **accurate and complete**, includes a manifest, finishes, and is readable before **05:30**.
- At agreed peak load, internal p95 runtime does not exceed the **04:45 target milestone**; this is the benchmark target, while SLA deadlines are measured per run.
- At least one crash/restart test succeeds within the recovery budget without increasing reconciliation discrepancies.
- JDBC/HTTP budgets are respected, error/retry rates remain within bounds, and shared online system SLOs are not degraded.
- When simulating a delayed pipeline, the `SLA_AT_RISK` alert fires **before** the deadline with actionable context.

A single quick run on a small dataset does not represent p95/p99 duration or fault tolerance. Repeat benchmarks under data distributions, contention, and dependencies matching production.

## 13. Hard Case: When Runtime Exceeds the Available Window

Suppose new volume reaches 90 million records while the system achieves only **5,000 completed items/second**:

\[
T_{\mathrm{process,actual}}
=\frac{90{,}000{,}000}{5{,}000}
=18{,}000\ \text{seconds} =300\ \text{minutes}
\]

Processing alone consumes **the entire 300-minute window**, before setup, validation, publication, and recovery. The plan definitely **cannot meet** a 225-minute time budget.

Options to evaluate:

1. **Optimize the bottleneck:** queries/indexes/fetch size, batch inserts, transactions, I/O, partition skew; re-measure actual throughput.
2. **Scale the right resource:** if CPU-bound, add CPU/partitions; if IO-bound, add workers when the DB/API still has headroom; if the DB is already saturated, adding threads generally will not help.
3. **Change the pipeline:** run incremental loads or pre-processing steps before the window if data and SLA allow; use staging then atomic publish.
4. **Renegotiate the window or deadline:** if target systems have hard constraints, scaling capacity is cost-prohibitive, or the business permits adjustment.
5. **Design pre-approved graceful degradation:** publish a "partial"-labeled output only if business agrees, and **do not mark the SLA as met** under criteria requiring complete data.

Analysis must present **concrete tradeoffs** across cost, deadlines, online service impact, and recoverability, rather than recommending "add more workers" without verification.

## 14. Common Misconceptions

| Claim | Why It Is Wrong |
| --- | --- |
| "The SLA means the job finishes with status `COMPLETED`." | Output may still miss records, use the wrong cutoff, or fail to publish/be readable. |
| "A 5-hour window gives 5 hours for processing." | You must subtract setup, validation, publication, dependencies, and recovery buffer. |
| "An average runtime of 4 hours means we always meet a 5-hour deadline." | Tail latency, skew, errors, late inputs, and contention can push many days past 5 hours. |
| "60 million items in 225 minutes only needs the reader to read 4,444 items/s." | You need end-to-end **processed and durably written** throughput. |
| "Adding workers scales throughput linearly." | DB/API/broker/manager can saturate; overhead and contention rise. |
| "Running the job earlier means fresher data." | If the source cutoff stays unchanged, output merely arrives earlier without improving freshness. |
| "Having retry/restart means no recovery buffer is needed." | Retries take time; restarts may require reconciliation and re-running uncommitted work. |
| "A 99.5% SLO lets us exclude every late-input incident." | Eligibility criteria must be pre-agreed and auditable, never altered retroactively. |
| "Cron windows are always 24 hours apart." | Timezones/DST, holidays, and overlapping runs change actual intervals. |
| "Running extra backfills will not affect the current cycle." | Backfills compete for the same CPU, DB, I/O, and APIs and can delay the primary SLA. |

## 15. Business and Operations Alignment Checklist

Before designing the scaling architecture, document agreement on:

- [ ] Defined data scope, business date, watermark/cutoff, and input-ready confirmation source.
- [ ] Locked timezone, deadline, eligible runs for SLA calculation, and holiday/DST handling.
- [ ] Defined "complete" output via correctness, completeness, and downstream readability criteria.
- [ ] Separated input-ready, earliest start, expected finish, publish deadline, and blackout milestones.
- [ ] Calculated time budgets for setup, processing, validation, publication, and retry/restart.
- [ ] Measured typical volume, peaks, growth, item-size distribution, and partition skew.
- [ ] Computed minimum commit throughput and verified capacity on representative data.
- [ ] Analyzed critical path, upstream/downstream dependencies, and shared-resource quotas.
- [ ] Selected a scaling model matched to the real bottleneck, ensuring thread safety and idempotency.
- [ ] Set up metadata/SLIs, progress dashboards, ETAs, and `at-risk` alerts before the deadline.
- [ ] Agreed on runbooks for missed deadlines, late inputs, crashes, and backfills.
- [ ] Established acceptance criteria and test results for peak and restart scenarios.

## 16. Self-Check Questions

1. Job `dailySettlement` finishes `COMPLETED` at 05:00 but misses data from 23:00–23:59. Is the SLA "complete closing of day D before 06:00" met? Which SLIs should be checked?
2. Given a 00:30–05:30 window, 15 min setup, 15 min validation, 15 min publish, and 30 min recovery buffer: how many processing minutes remain? For 60 million records, what is the minimum throughput?
3. If throughput stays at 4,444 items/second while volume grows to 90 million items, what happens to the 225-minute window?
4. Two parallel branches A (40 min) and B (70 min) feed a 60-min join and 20-min publish. How long is the critical path if both sources are ready simultaneously with no resource contention?
5. A job hits 6,000 items/second when running alone but only 3,500 items/second at month-end. What must change in capacity planning?
6. Why does `JobOperator.restart` not automatically protect the SLA if a job fails at 05:20 against a 05:30 deadline?
7. While a job is still `STARTED`, how can you detect delay risk before it becomes `FAILED` or passes the deadline?
8. Why might a daily-run SLO need a different evaluation period than an SLO measured over millions of HTTP requests?

**Answer hints:** (1) No, it lacks completeness/freshness; check cutoff and reconciliation. (2) 225 minutes, roughly 4,444.44 items/s, round up to 4,445; capacity with headroom must be higher still. (3) Needs about 337.5 minutes at that throughput, exceeding the budget. (4) `max(40,70)+60+20=150 min`. (5) Benchmark under concurrent production load, peak/period-end traffic, and resource quotas rather than isolated runs. (6) Time is needed for detection, restart, remaining work, reconciliation, and publication. (7) Track commit progress, remaining work, critical-path ETA, and time budget. (8) Small sample count means a single late run creates a large breach percentage and requires clear evaluation rules.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, partitioning, and remote processing for choosing an architecture when the time budget is tight.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): guidance on job/step metrics and observing processing durations.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): restarts, checkpoints, and recovery constraints.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): scheduling and `TaskExecutor`, components coordinating with Spring Batch.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): defining indicators, objectives, and measurement windows.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): SLO-based alerting principles; when applied to batch jobs, adapt to per-run units and appropriate deadlines.

> **Key takeaway:** Define SLAs and batch windows before increasing concurrency. Turn business requirements into **cutoffs, input readiness, deadlines, correctness/completeness criteria, a time budget, and a recovery buffer**; then measure completed throughput, the critical path, and resource limits to choose a verifiable scaling approach. A fast job with inaccurate data or insufficient time to recover from failures still risks breaching its SLA.
