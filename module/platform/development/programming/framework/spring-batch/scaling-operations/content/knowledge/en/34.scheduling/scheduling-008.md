# Daily Data Backfill in Spring Batch

A payment system missed six days of batch aggregation because the downstream database was overloaded. Once recovered, operations needs to backfill **Nov 18–23, 2026**, while today's daily job must still meet its SLA. An apparently simple request—"re-run six days"—raises tough questions: are dates computed in UTC or business timezone, should late events be included, should already-completed days re-run, will two operators submitting together cause duplicates, and what happens if one day fails?

**Daily data backfill** is a controlled workflow for processing missing, delayed, or recomputed days. It does not mean firing a cron trigger six times, restarting every `JobInstance`, or looping over a list of `LocalDate`s and calling `JobLauncher.run`.

This lesson, **"Daily Data Backfill"**, belongs to the **Scheduling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, distributed processing, bottleneck measurement, thread safety, retry/restart, and resource-aware operations.

Examples use **Spring Batch 5.2.x, Spring Framework 6.x, Java 17+, and PostgreSQL**. Code snippets are reference fragments noting application beans/types you must supply; dates, quotas, and figures are educational assumptions rather than production data.

**Core thesis:** processing history must be anchored to **business date + input snapshot + logic version**, and every publication must pass a **quality gate**. The scheduler, `JobRepository`, business data, and publishing layer have distinct responsibilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish daily scheduled runs, catch-up, backfill, restart, and correction/reprocessing.
2. Compute day windows `[startInclusive,endExclusive)` using `LocalDate` and `ZoneId`, including DST transition days.
3. Distinguish `event_time`, `ingested_at`, watermarks, freeze cutoffs, and immutable snapshots.
4. Build a durable per-day backfill plan and ledger with auditing, revisions, dependencies, and leases.
5. Select identifying `JobParameters` so Spring Batch manages `JobInstance`s and restarts properly.
6. Use the scheduler to **enqueue work**, without treating cron as durable state storage.
7. Block two schedulers or worker generations from processing the same logical work while preserving restarts.
8. Design `@StepScope` readers and idempotent writers keyed by date, snapshot, and version.
9. Choose sequential execution, cross-day parallelism, or intra-day partitioning based on dependencies and resource budgets.
10. Separate technical completion from **publishing a revision** after data reconciliation.
11. Configure DB/API/broker quotas, timeouts, retries, and SLA/backpressure controls for large backfills.
12. Write fault-injection tests, metrics, and recovery runbooks for failed days.

## 2. Daily Schedule, Backfill, and Restart Are Separate Layers

| Concept | Meaning | Example |
| --- | --- | --- |
| Daily run | Regular scheduled job trigger | 02:15 plans yesterday's run |
| Catch-up | Making up missed periods after scheduler/worker outages | Nov 18, 19 have no `JobExecution` |
| Backfill | Processing historical dates over a requested range | Plan created for Nov 18–23 |
| Restart | Creating a **new `JobExecution` inside the same `JobInstance`** after `FAILED`/`STOPPED` | Resuming Nov 20 from checkpoint |
| Reprocess/correction | Recomputing a `COMPLETED` day under a new input/logic revision | Late events for Nov 20, revision v2 |
| Replay | Re-processing an item/chunk | Crash after business commit before checkpoint |
| Partitioning | Splitting one `Step` into worker `StepExecution`s | Nov 20 split into 32 files/ranges |
| Publish | Exposing a validated output revision to consumers | Nov 20 pointer switches to v2 |

**There is no full-day transaction** in a standard chunk-oriented step. Each chunk defines a transaction boundary; if chunk 501 rolls back, the prior 500 chunks remain committed.

### 2.1. Three Independent Lifecycles

~~~mermaid
flowchart LR
    S["Scheduler trigger"] --> P["Durable Backfill Plan"]
    P --> D["Daily work item"]
    D --> J["Spring Batch JobInstance"]
    J --> E["JobExecution + checkpoint"]
    E --> O[("Versioned business output")]
    O --> V["Validate/reconcile"]
    V --> PUB["Publish revision pointer"]
~~~

The scheduler creates **processing intent**. `JobRepository` records **execution history**. The business database holds **committed results**. The publish gate decides **which revision becomes visible**. These layers often live in separate databases or resources and do not commit atomically together.

### 2.2. A `COMPLETED` Day Differs from an Unrun Day

- **Never run:** create a new `JobInstance` with fixed identifying params.
- **`FAILED`/`STOPPED`:** fix root cause and restart **the same `JobInstance`** via `JobOperator.restart(failedExecutionId)` when eligible.
- **`COMPLETED`:** launching again with identical identifying params is normally rejected (`JobInstanceAlreadyCompleteException`). If correction is needed, create an **intentional revision** and a new `JobInstance`—never alter metadata status via SQL.
- **`STARTED` with no visible worker:** check liveness, `JobRepository`, leases, and side effects before re-dispatching.

## 3. A Business Day Is Not "24 Hours From Any Timestamp"

A day may be defined in `Asia/Ho_Chi_Minh`, per tenant, or by a contractual cutover hour (e.g., 05:00 AM). Never rely on the container's default timezone to determine business dates.

For day D and zone Z, the standard calendar window is:

\[
W(D,Z)=[\operatorname{startOfDay}(D,Z),\operatorname{startOfDay}(D+1,Z)).
\]

An item with event time t belongs to D if:

\[
t\ge t_{\mathrm{from}}\quad\land\quad t<t_{\mathrm{to}}.
\]

This is a **half-open interval**: inclusive start, exclusive end. Adjacent days never collide on boundary timestamps.

### 3.1. Java 17: Computing Exact `Instant`s from `ZoneId`

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

record DayWindow(
        LocalDate businessDate,
        ZoneId zone,
        Instant startInclusive,
        Instant endExclusive) {

    static DayWindow of(LocalDate day, ZoneId zone) {
        Instant from = day.atStartOfDay(zone).toInstant();
        Instant to = day.plusDays(1).atStartOfDay(zone).toInstant();
        if (!from.isBefore(to)) {
            throw new IllegalStateException("Invalid day window");
        }
        return new DayWindow(day, zone, from, to);
    }
}
~~~

Usage in methods or tests:

~~~java
DayWindow w = DayWindow.of(
        LocalDate.parse("2026-11-20"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

In regions with **daylight saving time (DST)**, a civil day can be **23 or 25 hours** long. Never compute the end via `start.plusSeconds(86400)` if the contract specifies "calendar day in `ZoneId`". Compute `day.plusDays(1).atStartOfDay(zone)` as above, or apply the agreed business cutover rule.

To reproduce a backfill years later, store the **resolved `startInstant`/`endInstant`** and zone/tzdata policy in the immutable manifest rather than assuming future JVM tzdata preserves identical historical rules.

### 3.2. SQL Without Boundary Overlap

~~~sql
-- :startUtc and :endUtc are Instant/TIMESTAMPTZ bounds.
SELECT event_id, event_time_utc, amount
FROM payment_event
WHERE event_time_utc >= :startUtc
  AND event_time_utc <  :endUtc
ORDER BY event_time_utc, event_id;
~~~

Reference index:

~~~sql
CREATE INDEX idx_payment_event_time_id
    ON payment_event(event_time_utc, event_id);
~~~

Avoid `BETWEEN start AND end` for consecutive days because both bounds are inclusive. Avoid wrapping the column in `DATE(event_time_utc AT TIME ZONE ...)` when range predicates can leverage index scans or partition pruning; verify execution plans via `EXPLAIN ANALYZE`.

## 4. Event Time, Ingestion Time, Watermarks, and Late Data

An event occurring at 23:59 on day D that arrives at 02:00 on day D+2 belongs to **day D** if business rules bucket by event time. Filtering purely by `ingested_at` on the run date would misclassify it.

| Field | Meaning | Role |
| --- | --- | --- |
| `event_time` | When the business event occurred | Determines business day |
| `ingested_at` | When the system received the event | Tracks lateness and cutoffs |
| `businessDate` | Date in business timezone/cutover | Key for plans and outputs |
| `sourceWatermark` | Upstream completeness guarantee timestamp | Marks a day READY |
| `freezeCutoff` | Sealed ingestion/snapshot cutoff | Enables source reproducibility |
| `snapshotId` | Immutable manifest/dataset identifier | Guarantees same-input restarts |
| `pipelineVersion` | Version of transformation logic | Identity and corrections |
| `outputRevision` | Publishable output version | Supersession and rollback pointer |

### 4.1. Allowed Lateness Is a Policy, Not Proof of Completeness

Suppose you wait 48 hours after day end:

\[
\operatorname{eligible}(D)
\Leftrightarrow
t_{\mathrm{now}}\ge \operatorname{endOfDay}(D,Z)+48h.
\]

This is only a waiting policy; it **does not prove** upstream will never deliver events later than the SLA. A reliable upstream watermark/finalized snapshot is a stronger gate; if late events still arrive after cutoff, issue a **correction revision** instead of mutating the old `JobInstance`'s input.

### 4.2. Immutable Snapshot Manifest

~~~text
snapshotId        = payments-2026-11-20-r3
businessDate      = 2026-11-20
timeZone          = Asia/Ho_Chi_Minh
startUtc          = 2026-11-19T17:00:00Z
endUtc            = 2026-11-20T17:00:00Z
freezeCutoffUtc   = 2026-11-23T02:00:00Z
sourceFiles       = [versioned URI + etag/checksum, ...]
sourceCount       = 1,237,882
sourceChecksum    = sha256:<verified-value>
sourceSchema      = payments-v5
sourceWatermark   = <verified-value>
immutable         = true
~~~

Production `sourceChecksum`/`sourceCount` values must be **measured**, never copied from sample values. `latest` URIs or queries against mutable source tables are insufficient for safe restarts.

**Warning:** `WHERE ingested_at <= :cutoff` does not create an immutable snapshot if old rows can still be `UPDATE`d or `DELETE`d after the cutoff. Use an immutable event store, frozen staging tables, versioned file manifests, CDC offsets/LSNs, or materialized snapshots.

### 4.3. Late Correction After Publication

When daily output v1 is already published and late events arrive:

1. Seal source snapshot v2.
2. Create a **new `JobInstance` for input revision v2**.
3. Compute v2 outputs into staging/versioned tables.
4. Compare against v1 and expected source keys; verify counts and monetary totals.
5. Flip the publication pointer to v2 only after validation passes.
6. Retain an audit/rollback pointer to v1 in case v2 exhibits issues.

Never "restart" a `COMPLETED` v1 `JobInstance` against mutated inputs.

## 5. Durable Backfill Plan: Never Keep Progress in an In-Memory `for` Loop

A solid backfill request persists:

~~~text
planId               = payments-backfill-202611-A
fromDateInclusive    = 2026-11-18
toDateExclusive      = 2026-11-24
zoneId               = Asia/Ho_Chi_Minh
pipelineVersion      = normalize-v3
snapshotPolicy       = immutable-per-day
priority             = BELOW_DAILY
maxConcurrentDays    = 2
maxWorkerPartitions  = 6 per day
requestedBy          = approved-operator
reason               = scheduler-outage
state                = PLANNED
~~~

If the UI says "18 through 23 inclusive", convert it to `[18,24)` **once at the boundary**. If the process crashes after day 3, the planner still knows each day's `READY`/`RUNNING`/`FAILED`/`SUCCEEDED` state to resume cleanly.

### 5.1. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE backfill_plan (
    plan_id VARCHAR(100) PRIMARY KEY,
    job_name VARCHAR(100) NOT NULL,
    date_from DATE NOT NULL,
    date_to_exclusive DATE NOT NULL,
    zone_id VARCHAR(80) NOT NULL,
    pipeline_version VARCHAR(80) NOT NULL,
    priority INTEGER NOT NULL,
    max_concurrent_days INTEGER NOT NULL,
    state VARCHAR(24) NOT NULL,
    requested_by VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (date_from < date_to_exclusive),
    CHECK (max_concurrent_days > 0)
);

CREATE TABLE backfill_day (
    plan_id VARCHAR(100) NOT NULL REFERENCES backfill_plan(plan_id),
    business_date DATE NOT NULL,
    snapshot_id VARCHAR(120) NOT NULL,
    state VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    lease_owner VARCHAR(120),
    lease_token BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    job_instance_id BIGINT,
    last_job_execution_id BIGINT,
    output_revision VARCHAR(120),
    validation_state VARCHAR(24),
    error_code VARCHAR(80),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY(plan_id, business_date)
);
CREATE INDEX idx_backfill_day_claim
    ON backfill_day(state, next_attempt_at, updated_at);
~~~

This is an **application planner schema**, not Spring Batch metadata tables. `PRIMARY KEY(plan_id,business_date)` does **not** prevent two distinct plans from processing the same `businessDate`/snapshot and writing the same output key. Add a shared unique logical work key, owner registry, or output-level guard as required.

### 5.2. Why Separate the Planner from `JobRepository`?

- The planner decides **which days are eligible**, resource admission, priorities, dependencies, validation, and publication.
- `JobRepository` manages **`JobInstance`/`JobExecution`/`StepExecution`**, checkpoints, and restarts.
- The business database stores **outputs** and commit evidence.
- Transitions such as `PLANNED`, `READY`, `CLAIMED`, and `PUBLISHED` are **application states**, not `BatchStatus` values.

Never mark a planner row `SUCCEEDED` immediately when `JobLauncher.run` returns: launchers can be async, and even a `COMPLETED` job still requires a quality gate before publication.

## 6. `JobInstance` = Date + Snapshot + Logic Version

Spring Batch identifies a `JobInstance` by **job name + identifying `JobParameters`**. One `JobInstance` can have multiple `JobExecution`s across restarts.

~~~text
Job name        = dailyPaymentProjection
businessDate    = 2026-11-20          identifying
snapshotId      = payments-20261120-r3 identifying
pipelineVersion = normalize-v3        identifying
zoneId          = Asia/Ho_Chi_Minh    identifying
planId          = payments-backfill-A non-identifying, audit only
requestedBy     = approved-operator   non-identifying, audit only
~~~

Keep `planId` non-identifying only when the same date/snapshot/logic across two plans **genuinely represents one logical work item**. If a plan requires isolated output, use a meaningful revision and a unique logical key—never add a random `run.id` to bypass `COMPLETED`.

### 6.1. Java Spring Batch 5.2: `JobParametersBuilder`

~~~java
import java.time.LocalDate;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

record DailyRunRequest(
        LocalDate businessDate, String snapshotId,
        String pipelineVersion, String zoneId,
        String planId, String requestedBy) {}

final class DailyParameters {
    static JobParameters from(DailyRunRequest req) {
        return new JobParametersBuilder()
                .addString("businessDate",
                        req.businessDate().toString(), true)
                .addString("snapshotId", req.snapshotId(), true)
                .addString("pipelineVersion",
                        req.pipelineVersion(), true)
                .addString("zoneId", req.zoneId(), true)
                .addString("planId", req.planId(), false)
                .addString("requestedBy", req.requestedBy(), false)
                .toJobParameters();
    }
}
~~~

`addString(name,value,identifying)` is supported in Spring Batch 5.2. Lock down **every parameter affecting output** in identifying params or inside the immutable manifest pointed to by an identifying key; non-identifying audit fields must never alter datasets.

### 6.2. When to Launch, Restart, or Correct?

| Logical State | Decision |
| --- | --- |
| No `JobInstance` yet | Launch job with sealed identifying params |
| `STARTED` | Do not spawn another active execution for the same instance |
| `FAILED`/`STOPPED` | After recovery checks, `JobOperator.restart(executionId)` |
| `COMPLETED` | Do not re-run same params by default; create a new revision for corrections |
| `UNKNOWN`/stale `STARTED` | Investigate worker liveness and metadata; never blindly edit `BATCH_*` |

`JobOperator.startNextInstance`/`RunIdIncrementer` do not "resume the right instance": they can create a **new `JobInstance`**. If a day already completed yet new data arrived, use a new source revision and appropriate publication workflow.

### 6.3. Two Schedulers Launching Together: TOCTOU

Two pods can both call `JobExplorer.findRunningJobExecutions(jobName)`, both see "none running", and both launch. Pre-checking is not a distributed lock. You need:

- Atomic claim/admission in the durable planner with leases and fencing.
- A JDBC `JobRepository` with proper constraints and transaction isolation.
- Handling for `JobExecutionAlreadyRunningException`, `JobInstanceAlreadyCompleteException`, and `JobRestartException`.
- Lookup of `JobInstance` by identifying params if a claim was lost after a crash.
- Prevention of two revisions overwriting unversioned outputs.

`JobRepository` protects history inside **the same repository**, not external API side effects or separate planners using inconsistent identities.

## 7. Scheduler Only Triggers; It Does Not Replace Durable Work State

| Solution | Good When | Limitations to Address |
| --- | --- | --- |
| Spring `@Scheduled` | Simple in-app schedules | Replicas fire duplicates; missed triggers do not persist across downtime |
| Quartz JDBC clustered | Stateful schedules, misfires, clusters | JobStore, cluster config, ownership |
| Kubernetes CronJob | Running workloads in K8s | Missed schedules, `concurrencyPolicy`, timezones, job lifecycle |
| Airflow/Dagster | Backfill DAGs/dependencies, UI/audit | Still needs Spring Batch idempotency |
| Durable DB planner | Per-day priority, retries, leases, revisions | Requires transactions, claims, fencing, reconciliation |
| Cloud scheduler + queue | Out-of-JVM triggers and independent workers | At-least-once/deduplication, quotas |

**Spring Batch is not a cron scheduler**: `JobLauncher` runs batches; `JobRepository` stores executions; the scheduler/planner owns calendars, missed days, holidays, readiness, and resource budgets.

### 7.1. `@Scheduled` Enqueues Instead of Running a Backfill Loop Inside the Callback

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

@Configuration
@EnableScheduling
public class DailyScheduleTrigger {
    private static final ZoneId ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private final DailyPlanService planner;

    public DailyScheduleTrigger(DailyPlanService planner) {
        this.planner = planner;
    }

    @Scheduled(cron = "0 15 2 * * *",
               zone = "Asia/Ho_Chi_Minh")
    public void enqueuePreviousDay() {
        LocalDate day = LocalDate.now(ZONE).minusDays(1);
        planner.requestIfEligible(day);
    }
}
~~~

`DailyPlanService` is an application-provided service. Spring cron uses **6 fields** (second/minute/hour/day/month/day-of-week); `0 15 2 * * *` is 02:15 in the given zone. This method does not run heavy jobs on the scheduler thread; it asks the planner to idempotently persist a work item **if the day is eligible**.

With 4 replicas, all 4 may fire; `requestIfEligible` must atomically deduplicate or restrict planning to a leader. If the cluster is down at 02:15, missed fires will not replay via `@Scheduled` alone; run a reconciler scanning missing days.

### 7.2. Catch-Up Scanner Recovering Missed Schedules

A reconciler can run periodically:

~~~text
expected = allEligibleDates(calendarStart, latestReadyDay)
published = readPublishedDailyRevisions()
waived = readApprovedNotApplicableDays()
missing = expected - published - waived

for each day in missing:
    enqueueIfAbsent(day, immutableSnapshotId, pipelineVersion)
~~~

Bound the lookback window and account for holidays/closed business days, watermarks, and retention. Never enqueue infinite historical dates when upstream sources are not ready.

### 7.3. Quartz, Kubernetes, and DAG Schedulers Do Not Replace Business Locks

- Kubernetes `CronJob.concurrencyPolicy=Forbid` applies to Jobs of **one CronJob resource**, not separate manual backfills.
- Quartz `@DisallowConcurrentExecution` prevents overlap per `JobDetail/JobKey` in a properly configured cluster, not external apps outside Quartz.
- Airflow catch-up/backfill uses its own data intervals and max-active-runs; pass exact business dates, snapshots/revisions, and avoid unguarded overwrites.

Every launch entry point must share **a logical work identity** or enforce transaction-level output protection.

## 8. Deciding Cross-Day Parallelism by Dependencies

| Workload Type | Can Day D and D+1 Run in Parallel? | Condition |
| --- | --- | --- |
| Independent daily event aggregation | Usually yes | Output keys partitioned by date/version |
| Per-day reconciliation settlement | Conditionally | Each day's upstream inputs are frozen |
| Cumulative balances / carry-forward | Never blindly | D+1 requires D's published closing output |
| Rolling 7-day features | Conditionally | Seven days of frozen versioned inputs, explicit DAG |
| Global history deduplication | Conditionally | Shared deterministic deduplication state |
| Single-row "latest total" table | Unsafe if unversioned | Older day could overwrite newer day |

~~~mermaid
flowchart LR
    A["18/11"] --> B["19/11"]
    B --> C["20/11"]
    C --> D["21/11"]
    D --> E["22/11"]
    E --> F["23/11"]
    F --> V["Reconcile/publish"]
~~~

For cross-day dependent balances, follow the DAG; `maxConcurrentDays=2` does not mean running any two arbitrary days. For independent daily aggregates, multiple days may run concurrently, provided **the same output revision never has two concurrent writers**.

### 8.1. One `JobInstance` per Day vs. One `JobInstance` for the Whole Range?

| Criterion | One Job per Day | Whole-Range Job Partitioned by Day |
| --- | --- | --- |
| Per-day SLA/status | Natural | Requires custom per-partition tracking |
| Restarting one day | Restart that day's `JobInstance` | Restart failed worker `StepExecution` |
| Late-event corrections | Clean per-day revision | Often forces whole-plan revisioning |
| Cross-day dependencies | Planner DAG | Dependent partitions must not run in parallel |
| Partition manifest | Isolated per day | Whole-job names/ranges must remain fixed |
| Per-day resource quotas | Planner admission | Handler/step-level admission |
| Metadata overhead | More `JobInstance`s | More partition `StepExecution`s |

**Recommendation:** for historical backfills with per-day publishing or SLAs, **one `JobInstance` per day + intra-day partitioning if large** is simplest to operate. If the entire range publishes atomically under an immutable plan, partitioning by day inside one `JobInstance` can fit.

### 8.2. Partitioning Within a Large Day

~~~text
jobName=dailyPaymentProjection
businessDate=2026-11-20
snapshotId=payments-20261120-r3

dailyWorker:shard-000 => event_id [1,250001)
dailyWorker:shard-001 => event_id [250001,500001)
...
dailyWorker:shard-031 => ...
~~~

`Partitioner` produces stable names and `ExecutionContext`s tied to the immutable manifest. `gridSize` is not the thread count; never re-split ranges or randomize partition names when restarting the same `JobInstance`.

## 9. Preventing Two Schedulers from Claiming the Same Day

A multi-replica backfill planner needs an **atomic claim** before launching a `JobExecution`. PostgreSQL example in a short transaction:

~~~sql
WITH candidate AS (
    SELECT plan_id, business_date
    FROM backfill_day
    WHERE state = 'READY'
      AND (next_attempt_at IS NULL OR next_attempt_at <= NOW())
    ORDER BY business_date
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE backfill_day d
SET state = 'CLAIMED',
    lease_owner = :plannerId,
    lease_token = lease_token + 1,
    lease_until = NOW() + INTERVAL '5 minutes',
    updated_at = NOW()
FROM candidate c
WHERE d.plan_id = c.plan_id
  AND d.business_date = c.business_date
RETURNING d.plan_id, d.business_date,
          d.snapshot_id, d.lease_token;
~~~

This locks a **planner row**. Two plans sharing a date/snapshot/logic version with different `plan_id`s could still claim separately. To protect real outputs, add a **shared unique logical work key** across all plans (job name + date + snapshot + pipeline version + zone) or an output-generation lock/fencing token. Never let two writers update the same revision merely because two schedulers were permitted to run.

### 9.1. A Claim Is Not a Job-Long Transaction

Safe sequence:

1. Claim the row in a short DB transaction and commit.
2. Verify snapshot checksum, identifying `JobParameters`, and dependencies.
3. Query `JobRepository` by **job name + identifying params**.
4. Launch a new `JobInstance` or restart an old execution per state/policy.
5. Persist `JobInstanceId` and `JobExecutionId` into the planner with owner/lease heartbeats.
6. Monitor `StepExecution`s, outputs, and quality gates until completion.
7. Mark the ledger `SUCCEEDED` only when the job is `COMPLETED` **and** validation passes.
8. Publish the revision or move the item to `FAILED/RETRY_WAIT` with auditing.

**Crash window:** the worker/planner can die after `JobLauncher.run` before persisting the execution ID into the planner. Once the lease expires, the next claimant must **look up `JobRepository`** instead of blindly launching a fresh job. Lease expiration **never proves an old remote worker stopped**; enforce liveness/fencing and idempotency.

### 9.2. Bounding Date Range Length

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

final class BackfillDateRange {
    static void requireApprovedRange(
            LocalDate from, LocalDate toExclusive) {
        if (!from.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid date range");
        }
        if (ChronoUnit.DAYS.between(from, toExclusive) > 366) {
            throw new IllegalArgumentException(
                    "Approval required for large backfill");
        }
    }
}
~~~

The 366-day cap is an **example policy**. Enforce min/max date bounds, quotas, and retention; never launch hundreds of concurrent `JobExecution`s just because a range passed validation.

## 10. Freezing Each Day's Input Data

If backfilling a historical day takes hours, inputs must not change across retries/restarts. Staging tables can be populated strictly before the manifest turns `READY`:

~~~sql
CREATE TABLE frozen_payment_event (
    snapshot_id VARCHAR(120) NOT NULL,
    business_date DATE NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    PRIMARY KEY(snapshot_id, event_id)
);
CREATE INDEX idx_frozen_payment_day
    ON frozen_payment_event(snapshot_id, business_date, event_id);
~~~

A `snapshotId` can cover one day or multiple days, provided the contract is explicit; `business_date` must never be recomputed differently between two `JobExecution`s. Once a snapshot is `READY`, protect it from `UPDATE`/`DELETE`; late arrivals create a new revision.

**Never** use `OFFSET` pagination on a mutable source table and treat it as a safe restart checkpoint. Use immutable rows with deterministic ordering or keyset paging.

## 11. Java Spring Batch 5.2: Reader by Date, Snapshot, and Checkpoint

~~~java
import java.time.LocalDate;
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record PaymentSnapshotRow(
        long eventId, long sourceVersion,
        java.math.BigDecimal amount, String payloadHash) {}

@Bean("dailySnapshotReader")
@StepScope
public JdbcCursorItemReader<PaymentSnapshotRow> dailySnapshotReader(
        @Qualifier("sourceDataSource") DataSource sourceDs,
        @Value("#{jobParameters['snapshotId']}") String snapshotId,
        @Value("#{jobParameters['businessDate']}") String dayText) {

    LocalDate day = LocalDate.parse(dayText);
    return new JdbcCursorItemReaderBuilder<PaymentSnapshotRow>()
            .name("dailySnapshotReader")
            .dataSource(sourceDs)
            .sql("""
                SELECT event_id, source_version, amount, payload_hash
                FROM frozen_payment_event
                WHERE snapshot_id = ? AND business_date = ?
                ORDER BY event_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, snapshotId);
                ps.setObject(2, day);
            })
            .rowMapper((rs, n) -> new PaymentSnapshotRow(
                    rs.getLong("event_id"),
                    rs.getLong("source_version"),
                    rs.getBigDecimal("amount"),
                    rs.getString("payload_hash")))
            .fetchSize(1_000)
            .saveState(true)
            .build();
}
~~~

This is a `@Bean` method meant for a `@Configuration` class; infrastructure records/beans must live in appropriate files. `preparedStatementSetter`, `name`, and `saveState` are Spring Batch 5.2 APIs. With `@StepScope`, the reader is created per worker `StepExecution`—**not** per thread if a multi-threaded step shares one `StepExecution`.

Restart requirements:

- `event_id` is unique within the snapshot, making `ORDER BY event_id` deterministic.
- `snapshotId`, `businessDate`, and source rows remain immutable across restarts.
- `ItemStream` lifecycle is managed by the framework and checkpoints persist properly.
- When reading from a separate connection, the source DB has its own cursor/resource budget.
- If a worker crashes after business commit but before checkpointing, the reader may replay; writers must be idempotent.
- If the checkpoint advances while business outputs failed to commit, idempotency **cannot recover missing rows**—transaction coordination or reconciliation is required.

## 12. Idempotent Writers Keyed by Business Key and Revision

Never write non-idempotent incremental counters like:

~~~sql
-- NOT idempotent on replay:
UPDATE customer_balance
SET balance = balance + :amount
WHERE customer_id = :customerId;
~~~

When a chunk replays, balances get added twice. For normalized facts, store one row per event + immutable revision:

~~~sql
CREATE TABLE daily_payment_fact (
    business_date DATE NOT NULL,
    output_revision VARCHAR(120) NOT NULL,
    event_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    PRIMARY KEY(business_date, output_revision, event_id)
);

-- Used inside the JDBC chunk transaction:
INSERT INTO daily_payment_fact(
    business_date, output_revision, event_id,
    source_version, amount, payload_hash)
VALUES (
    :businessDate, :revision, :eventId,
    :sourceVersion, :amount, :payloadHash)
ON CONFLICT (business_date, output_revision, event_id)
DO NOTHING;
~~~

`output_revision` must stay constant across the entire `JobInstance`. When the same key already exists, `DO NOTHING` produces update count 0; that is valid replay behavior, **provided differing `payload_hash`/`source_version`/`amount` values trigger conflict detection and failure**. A unique key alone **does not** prove two payloads match.

### 12.1. Illustrative Spring `JdbcBatchItemWriter`

~~~java
import java.time.LocalDate;
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

record DailyFact(
        LocalDate businessDate, String outputRevision,
        long eventId, long sourceVersion,
        java.math.BigDecimal amount, String payloadHash) {}

@Bean("dailyFactWriter")
public JdbcBatchItemWriter<DailyFact> dailyFactWriter(
        @Qualifier("businessDataSource") DataSource ds) {
    return new JdbcBatchItemWriterBuilder<DailyFact>()
            .dataSource(ds)
            .sql("""
                INSERT INTO daily_payment_fact(
                    business_date, output_revision, event_id,
                    source_version, amount, payload_hash)
                VALUES (
                    :businessDate, :revision, :eventId,
                    :sourceVersion, :amount, :payloadHash)
                ON CONFLICT (
                    business_date, output_revision, event_id)
                DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                        .addValue("businessDate", item.businessDate())
                        .addValue("revision", item.outputRevision())
                        .addValue("eventId", item.eventId())
                        .addValue("sourceVersion", item.sourceVersion())
                        .addValue("amount", item.amount())
                        .addValue("payloadHash", item.payloadHash()))
            .assertUpdates(false)
            .build();
}
~~~

`DailyFact` must be constructed deterministically by the processor from identifying params or the manifest—never randomized on retries. `assertUpdates(false)` permits valid upsert no-ops, **without skipping payload-conflict checks**.

### 12.2. Worker Step Transaction

~~~java
@Bean("dailyWorkerStep")
public Step dailyWorkerStep(
        JobRepository repository,
        @Qualifier("businessTxManager")
            PlatformTransactionManager tx,
        @Qualifier("dailySnapshotReader")
            ItemReader<PaymentSnapshotRow> reader,
        ItemProcessor<PaymentSnapshotRow, DailyFact> processor,
        @Qualifier("dailyFactWriter") ItemWriter<DailyFact> writer) {
    return new StepBuilder("dailyWorkerStep", repository)
            .<PaymentSnapshotRow, DailyFact>chunk(500, tx)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

Add Spring Batch imports (`Step`, `StepBuilder`, `JobRepository`, `ItemReader/Processor/Writer`, `PlatformTransactionManager`) in the `@Configuration` class. The writer must participate in the **business datasource's transaction manager**. If repository checkpoints live on another datasource, the two-local-commit failure window still exists.

### 12.3. Recomputing Aggregates per Revision

~~~sql
SELECT business_date, output_revision,
       COUNT(*) AS event_count,
       COALESCE(SUM(amount),0) AS total_amount
FROM daily_payment_fact
WHERE business_date = :businessDate
  AND output_revision = :revision
GROUP BY business_date, output_revision;
~~~

Avoid `total = total + delta` on retries without an idempotent event ledger. Recompute from immutable per-revision facts to simplify validation and corrections.

## 13. Stage → Validate → Publish: Never Expose Partial Output

A `COMPLETED` `JobExecution` only signals technical completion. Before publishing:

1. Compare expected vs. actual **unique business keys** from the snapshot.
2. Verify source versions, amounts, payload hashes, and duplicates/conflicts.
3. Reconcile monetary totals, null/negative rules, and business invariants.
4. Confirm every worker/`StepExecution` for the day finished.
5. Persist validation evidence (counts, checksums, code version, timestamps).
6. Switch the publication pointer to the approved revision.

### 13.1. Publication Pointer and Optimistic Guard

~~~sql
CREATE TABLE daily_publication (
    business_date DATE PRIMARY KEY,
    current_revision VARCHAR(120) NOT NULL,
    published_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    generation BIGINT NOT NULL DEFAULT 1
);

UPDATE daily_publication
SET current_revision = :newRevision,
    published_at = NOW(),
    generation = generation + 1
WHERE business_date = :day
  AND generation = :expectedGeneration;
~~~

If update count is 0, distinguish a day with no pointer yet from a generation conflict. For the initial day, use `INSERT` with a unique constraint and handle races. Consumers and dashboards must read only the revision referenced by the pointer, never querying raw staging tables directly.

- **Publish per day** if downstream accepts days at independent revisions.
- **Publish the entire range** once all of Nov 18–23 validate if reports require atomic cross-day consistency. If pointers live in one DB, update them in one short transaction; across multiple stores, use a versioned manifest/release protocol.

**Business DB and object storage are not jointly atomic**: for file/object outputs, write to staging paths + checksums + commit markers/manifest pointers rather than assuming JDBC rollbacks delete files.

## 14. Backfill Must Not Starve the Daily SLA

| Resource | Reserved for Daily (Example) | Backfill (Example) |
| --- | ---: | ---: |
| Business DB connections | 30 | 12 |
| `JobRepository` connections | 8 | 4 |
| HTTP requests/s | 60 | 20 |
| Active worker partitions | 12 | 6 |
| Concurrent backfill days | N/A | 2 |
| CPU/heap/IOPS | Per benchmark | Stay within assigned slice |

Running 2 backfill days with 6 partitions each requests 12 workers, yet a shared 6-thread executor limits active execution to 6. `gridSize`, executor core/max/queue, JDBC pools, remote workers, and API quotas **are not the same number**.

### 14.1. SLA Sizing with Committed Throughput

Assume a 7,200,000-item backlog and a 4-hour processing window:

\[
R_{\mathrm{required}}=
\frac{7{,}200{,}000}{4\times3600}
=500\ \mathrm{committed\ items/s}.
\]

A single worker measured at 110 items/s gives an ideal count of:

\[
C_{\mathrm{ideal}}=
\left\lceil500/110\right\rceil=5.
\]

However, `5×110` is not guaranteed: DB contention, data skew, retries, and GC make scaling non-linear. Benchmark at concurrency 1, 2, 4, 6, 8… under cluster-wide budgets, measuring **committed throughput and output correctness**.

### 14.2. Downstream Overloaded: Throttle Admission First

If Hikari pending connections, DB lock waits, HTTP 429/503s, or broker lag climb:

- Stop admitting **new days** or lower worker concurrency.
- Use bounded retries/backoff+jitter, honoring `Retry-After`.
- Never hold JDBC resources with long `Thread.sleep` calls inside chunk transactions.
- When a running finite job must stop, `JobOperator.stop` is cooperative; wait for `STOPPED` before restarting the same instance.
- Keep the backlog in the durable ledger; never ACK/drop unfinished work.
- Once healthy, ramp concurrency gradually using p95/p99 and committed throughput instead of unleashing the whole backlog at once.

## 15. Cross-Day Dependencies and Business Calendars

Some workloads cannot run days in parallel:

- **Balance carry-forward:** `openingBalance(D) = closingBalance(D-1)`.
- **Cumulative unique counts:** D requires D-1's validated state.
- **Rolling 7 days:** computing D depends on frozen versions of D-6..D.
- **Late correction on an earlier day:** subsequent days built on the old revision may need rebuilding.

### 15.1. Dependency Invalidation

If Nov 20 moves from revision r1 → r2 while Nov 21 depended on r1's closing balance, the planner must:

1. Identify downstream revisions derived from Nov 20 r1.
2. Mark them **`STALE`/`NEEDS_REBUILD`** in the application ledger.
3. Generate a DAG-ordered rebuild plan through the final affected day.
4. Write new output versions alongside old versions.
5. Validate and publish in dependency order via manifests.

Never just check `JobExecution.COMPLETED` for Nov 20 and ignore downstream dependencies.

### 15.2. Holiday Calendars and Cutovers

`LocalDate.minusDays(1)` gives the previous calendar day, not necessarily the **previous business day** across weekends and holidays. For settlements, use versioned calendars per market/tenant with explicit holiday and cutover rules. Pin the calendar version in the backfill plan so restarts never add or drop dates if calendars change.

**Design question:** is a system "day" a civil date, trading day, bank posting date, or accounting period? Both the scheduler and reconciliation must share the exact same definition.

## 16. Intra-Day Partitioning and Avoiding Worker Skew

A single `JobInstance`/day can still split its daily workload into multiple partitions by file, tenant, or ID range. Use a `Partitioner` for stable names and per-worker `ExecutionContext`s, with a `PartitionHandler` on a `TaskExecutor` or remote workers.

### 16.1. Spring Batch 5.2 Local Partition Manager

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean("dailyPartitionManager")
public Step dailyPartitionManager(
        JobRepository repository,
        Partitioner immutableDayPartitioner,
        @Qualifier("dailyWorkerStep") Step workerStep,
        @Qualifier("dailyPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("dailyPartitionManager", repository)
            .partitioner("dailyWorkerStep", immutableDayPartitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
}
~~~

This is a `@Bean` method inside a `@Configuration` class; provide `immutableDayPartitioner` and a bounded executor. `gridSize(8)` is a split/dispatch hint, **not always eight concurrent threads**. `Partitioner.partition(...)` must return unique partition names tied to the frozen manifest; if `PartitionNameProvider` is implemented, `getPartitionNames(...)` must match the original plan on restart.

### 16.2. Partition Keys and Reader Context

~~~text
JobInstance: dailyPaymentProjection(date=2026-11-20,snapshot=r3)

dailyWorkerStep:file-000
  snapshotId = payments-20261120-r3
  fileUri    = .../file-000.parquet
  fileHash   = sha256:...
dailyWorkerStep:file-001
  snapshotId = payments-20261120-r3
  fileUri    = .../file-001.parquet
  fileHash   = sha256:...
~~~

Never change file lists, shard ranges, partition names, or `gridSize`-dependent plans across restarts of the same `JobInstance`. `@StepScope` workers read their assigned `stepExecutionContext`. When using SQL cursor readers instead of file readers, partition by disjoint key ranges with deterministic sorting.

### 16.3. How Skew Impacts SLAs

Suppose out of 8 partitions, 7 finish in 3 minutes while partition 8 takes 40 minutes due to data skew. The job cannot finish in 3 minutes even with eight threads. Fix the split using **estimated cardinality/bytes/cost**—never alter the partition plan mid-restart. If a new split is unavoidable, launch **a new `JobInstance`/revision** with explicit supersession and checkpoint/data migration rules.

## 17. Per-Day Retry and Restart Without Losing Other Days' Progress

Consider a six-day plan:

| Day | First-Attempt Outcome | Action |
| --- | --- | --- |
| 18/11 | `COMPLETED` + validated | Keep output; do not re-run |
| 19/11 | `COMPLETED` + validated | Keep output; do not re-run |
| 20/11 | `FAILED` at chunk 150 | Restart Nov 20's `JobInstance` |
| 21/11 | `READY`, unclaimed | Wait for admission/dependencies |
| 22/11 | `BLOCKED` on watermark | Wait for `READY` snapshot |
| 23/11 | `CLAIMED` but worker lost | Reconcile lease/`JobRepository` before dispatch |

Never wipe outputs for all six days just because Nov 20 failed. If Nov 20 already committed 149 chunks, **they remain committed**; restarts rely on checkpoints and replay-safe writers.

### 17.1. Proper `JobOperator.restart`

~~~java
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.stereotype.Service;

@Service
public class BackfillRecoveryService {
    private final JobOperator operator;

    public BackfillRecoveryService(JobOperator operator) {
        this.operator = operator;
    }

    public long restartAfterValidation(long failedExecutionId)
            throws Exception {
        // Caller already verified status, input snapshot,
        // worker liveness, admission, and business reconciliation.
        return operator.restart(failedExecutionId);
    }
}
~~~

Spring Batch 5.2 `restart` takes a failed/stopped `JobExecution` ID, not a `JobInstance` ID. It is not meant to re-run `COMPLETED` `JobInstance`s. Production code must handle `JobInstanceAlreadyCompleteException`, `NoSuchJobExecutionException`, `JobRestartException`, auditing, and authorization.

### 17.2. Multi-Day Retry Budgets Must Be Durable

`retryLimit(3)` on `FaultTolerantStepBuilder` caps retries within a worker execution, **not globally for the same event across multiple `JobExecution`s**. If a scheduler restarts a failed day every 5 minutes for three days, total attempts explode.

The backfill ledger should track:

- Durable `attempt_count` per logical day/revision.
- `next_attempt_at` with exponential backoff, jitter, and `Retry-After`.
- `error_code` classifying transient, permanent, and poison-data failures.
- Maximum restarts/daily work per policy.
- Transition threshold to `QUARANTINED`/`MANUAL_REVIEW` for non-self-healing failures.
- Audit operation IDs using stable idempotency keys for external side effects.

Avoid using `skip` just to turn a job green when financial data must never be dropped.

### 17.3. `JobRepository` and Business DB Have Two Transactions

If chunk writers use transaction manager A while `JobRepository` stores `ExecutionContext` on DB B, checkpoints and data **do not commit atomically**. Crashes can cause:

- Business commit succeeded while checkpoint lagged → item replay; writers must be idempotent.
- Checkpoint advanced while business output failed to commit → items risk being skipped; reconciliation/repair is required.

For large days, the second failure is especially hard to spot from `writeCount` alone. Reconcile event IDs/hashes against expected snapshots before publishing rather than trusting `JobExecution` `COMPLETED`.

## 18. SQL for Reconciling Days, Revisions, and Metadata

### 18.1. Proving Output Contains All Event IDs

~~~sql
-- Source events missing matching output for the same day/revision/version.
SELECT s.event_id, s.source_version, s.payload_hash
FROM frozen_payment_event s
LEFT JOIN daily_payment_fact f
  ON f.business_date = s.business_date
 AND f.output_revision = :revision
 AND f.event_id = s.event_id
 AND f.source_version = s.source_version
 AND f.payload_hash = s.payload_hash
WHERE s.snapshot_id = :snapshotId
  AND s.business_date = :businessDate
  AND f.event_id IS NULL;
~~~

This query catches missing events **as well as version/hash mismatches**. Under a one-to-one contract, it must return zero rows. Pair it with queries checking for **extra** output rows absent from the snapshot and duplicate logical keys if constraints alone are insufficient.

### 18.2. Reconciling Counts and Totals

~~~sql
SELECT COUNT(*) AS expected_count,
       COALESCE(SUM(amount), 0) AS expected_amount
FROM frozen_payment_event
WHERE snapshot_id = :snapshotId
  AND business_date = :businessDate;

SELECT COUNT(*) AS actual_count,
       COALESCE(SUM(amount), 0) AS actual_amount
FROM daily_payment_fact
WHERE business_date = :businessDate
  AND output_revision = :revision;
~~~

Matching counts can hide one missing row plus one extra row; matching sums can hide offsetting discrepancies. **Comparing keys, versions, and hashes is mandatory** alongside counts and totals.

### 18.3. Spring Batch `JobInstance` History

~~~sql
SELECT
    ji.JOB_INSTANCE_ID,
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    je.START_TIME,
    je.END_TIME,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
LEFT JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
~~~

This read-only query reveals which `StepExecution`s are `COMPLETED`, how many times a day restarted, and rollback counts. `READ_COUNT` is a technical counter, **not a count of unique business records** across retries and executions.

### 18.4. Detecting Missing Date Gaps

A `daily_publication` table lets you find dates without published revisions. PostgreSQL example:

~~~sql
SELECT d::date AS missing_day
FROM generate_series(
         CAST(:fromDay AS date),
         CAST(:lastDayInclusive AS date),
         INTERVAL '1 day') AS d
LEFT JOIN daily_publication p
  ON p.business_date = d::date
WHERE p.business_date IS NULL
ORDER BY missing_day;
~~~

In environments with **non-business days**, join against the business calendar instead of assuming every calendar day is required. Never feed this query straight into auto-backfill when upstream watermarks/snapshots are not ready.

## 19. Backfill Observability and SLAs

A useful dashboard distinguishes *planned days*, *technically completed days*, and *published days*.

| Category | Suggested Metrics / Fields | Question Answered |
| --- | --- | --- |
| Planner | planned/ready/claimed/running/blocked/failed days | Where is the backlog sitting? |
| Eligibility | watermark delay, snapshot age, manifest failures | Blocked by upstream or capacity? |
| Scheduler | last trigger, missed expected days, claim conflicts | Were any days missed? |
| Batch | `JobExecution`/`StepExecution` status, chunk commits, rollbacks | Are chunks progressing steadily? |
| Resource | active partitions, Hikari active/pending, CPU, heap | Threatening daily SLA? |
| HTTP/broker | 429/503s, rates, in-flight, retries, unacked/lag | Is downstream overloaded? |
| Correctness | expected/actual keys, hash mismatches, total amounts | Any missing or duplicate records? |
| Publish | revision age, pointer generation, validation state | Can users see the new revision? |
| SLA | committed items/s, ETA, plan deadline, recovery buffer | Will the backlog finish on time? |
| Drift | snapshot/partition manifest mismatches | Is restart safe? |

Metric names are **suggestions**, depending on your Spring Batch/Micrometer setup. Keep `event_id` and millions of `businessDate+tenantId+revision` combinations out of metric labels; store them in structured logs/traces/ledgers with appropriate retention.

### 19.1. Per-Day ETA, Not Just Record Counts

With severe per-day skew, ETA must account for the slowest day, dependencies, and publishing. For a serial DAG:

\[
T_{\mathrm{total}}
\gtrsim \sum_{d} T_d
+T_{\mathrm{validation}}
+T_{\mathrm{publish}}
+T_{\mathrm{recovery}}.
\]

For independent days running in parallel with cap C, ideal duration cannot be faster than:

\[
T_{\mathrm{parallel}}
\ge\max\left(
\max_d T_d,\;
\frac{\sum_d T_d}{C}
\right)
\]

even in a simplified model ignoring shared-resource contention. **Downstream bottlenecks**, not day counts, often dictate wall-clock runtime.

### 19.2. Backfill Impact Budget

Monitor daily production metrics during backfill: daily job p99, missed deadlines, DB lock waits, read-replica lag, HTTP quotas, and queue age. If backfill throughput grows while daily SLAs degrade, throttle backfill admission or reschedule to off-peak hours.

## 20. Fault Injection: Testing Individual Days and Full Plans

| Scenario | Test Method | Expected Result |
| --- | --- | --- |
| Scheduler outage | Shut down all replicas across cron time | Reconciler detects the missing day |
| Duplicate trigger | Two pods enqueue day D concurrently | Only one logical work item accepted |
| Lost planner lease | Kill process after claim before launch | Work reclaimed safely after liveness check |
| Crash after `JobLauncher.run` | Kill before saving `JobExecution` ID | Queries `JobRepository`, zero duplicate work |
| Business commit before checkpoint | Kill inside crash window | Idempotent replay |
| Checkpoint before business commit | Inject fault with split metadata/data DBs | Reconciliation catches missing keys |
| Worker fails after 150 chunks | Throw error in one partition | Prior chunks intact; restarts remaining slice |
| Source snapshot drift | Swap hash/files before restart | Fails closed without mixing sources |
| Partition plan drift | Alter shard names/ranges | Detected; never silently repartitions |
| Late event after publish | Deliver event for D post-cutoff | New revision supersedes after validation |
| Cumulative dependency fails | D-1 `FAILED`, D shows `READY` | Planner keeps D `BLOCKED` |
| Two plans for same day | Same date/snapshot/logic, different `planId` | Global logical key blocks duplicate writers |
| Publish pointer race | Two revisions publish together | Generation guard detects conflict |
| API rate limited | Stub 429/503 with `Retry-After` | Backpressure; no retry storm |
| DB saturation | Shrink pool / increase contention | Bounded concurrency/retries; no lost work |
| Remote worker crash | Kill after commit before reply | Liveness/fencing and writer idempotency |
| Operator cancel/stop | Stop mid-chunk then restart | Checkpoints and outputs stay consistent |
| SQL aggregate mismatch | Inject missing/extra row | Quality gate fails; blocks publication |
| Rolling update surge | Mix old and new workers | Cluster quotas stay within budget |
| Calendar version change | Modify holiday/cutover policy | Existing plan honors pinned version |

### 20.1. Integration Test: One `FAILED` Day Followed by Restart

~~~text
Given:
  day D has 1,000 source events in an immutable snapshot;
  chunk size 100, output revision r3 empty.

When:
  chunks 1–4 COMMIT;
  chunk 5 throws RuntimeException before commit;
  retry budget exhausted; JobExecution FAILED.

Then:
  first 400 committed events remain in output;
  chunk 5 leaves zero partial writes under proper DB TX;
  r3 is not published.

When:
  fix dependency and restart old JobExecution;
  reader restores checkpoint, writer is replay-safe.

Then:
  output r3 holds exact 1,000 unique event keys/versions/hashes;
  daily publication pointer moves to r3 only after validation;
  zero duplicate side effects.
~~~

### 20.2. Testing Multiple Days with Dependencies

~~~text
Given:
  Plan 18..23, cumulative balance;
  D=20 FAILED and D=21..23 not yet run.

When:
  backfill scheduler runs with maxConcurrentDays=3.

Then:
  D=21 cannot start before D=20 is validated/published;
  days 18, 19 preserve COMPLETED outputs;
  restarting D=20 unlocks D=21 onward;
  final cumulative balance == clean reference run.
~~~

Do not assert only `BatchStatus.COMPLETED`; verify actual business keys, versions, totals, publication revisions, and outbox/external side effects.

## 21. Historical Backfill Runbook

### 21.1. Before Running

1. Record incident/change ID, requester, and approved data scope.
2. Confirm **business calendar, zone/cutover**, inclusive start, and exclusive end.
3. Identify missing, failed, blocked, and completed days from ledger and `JobRepository`.
4. Verify allowed lateness, watermarks, and source completeness.
5. Freeze immutable per-day snapshots/manifests with counts, checksums, and schemas.
6. Lock pipeline version, output revision, and identifying `JobParameters`.
7. Map dependencies and days requiring sequential execution.
8. Set admission budgets after reserving capacity for daily SLAs and online traffic.
9. Estimate throughput/ETA, timeouts, retry/backoff, and SLA headroom.
10. Run dry-run/validation queries on a representative sample before production.

### 21.2. While Running

11. Enqueue the durable plan and let the planner claim work atomically—no uncontrolled manual launch loops.
12. Monitor `JobInstance`/`JobExecution` identities, active `StepExecution`s, and partition names.
13. Distinguish `READY` (sources sufficient) from `RUNNING` (worker slot acquired).
14. Watch committed throughput, Hikari pending, DB locks, HTTP quotas, and consumer lag.
15. For `FAILED` days, classify transient/permanent/poison errors—never loop restarts infinitely.
16. For stale `STARTED`, prove old workers stopped before re-dispatching.
17. Never edit `BATCH_*` statuses to "make them green" or mint arbitrary `run.id`s.
18. If downstream overloads, throttle new-day admission while preserving the durable backlog.

### 21.3. Before and After Publishing

19. Compare per-day expected vs. actual keysets, versions, hashes, and totals.
20. Record validation `PASS`/`FAIL` with evidence and audit trails.
21. Verify cross-day dependencies consumed the right upstream revisions.
22. Publish per-day or full-range via atomic pointers/manifests.
23. Monitor downstream dashboards to confirm the published revision was consumed cleanly.
24. For late corrections, create a new revision without mutating the old `JobInstance`'s source.
25. Archive outcomes, SLA miss/recovery overhead, capacity adjustments, and root causes.

## 22. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "Backfill just means firing cron six times." | Requires durable plans, snapshots, versions, admission, and quality gates. |
| "Every day is 24 hours long." | Calendar days in a `ZoneId` can be 23 or 25 hours due to DST. |
| "A pod's `LocalDate.now()` defines the business day." | Must use an explicit business timezone and cutover. |
| "`BETWEEN` avoids cross-day duplicates." | Two inclusive bounds can duplicate boundary items. |
| "A cutoff timestamp guarantees an immutable source." | Post-cutoff `UPDATE`/`DELETE` statements can still alter rows. |
| "Cron fired, so the day has data." | Scheduler firing differs from snapshot completeness and outputs. |
| "`@Scheduled` across 4 pods runs once." | Every replica can fire; requires deduplication/leader election. |
| "`findRunningJobExecutions` is a distributed lock." | Check-then-launch still suffers races. |
| "A `COMPLETED` job can restart to fix bad data." | Corrections require a governed revision and new `JobInstance`. |
| "Adding `run.id` is a safe restart." | Creates a brand-new `JobInstance`, risking full-input reprocessing. |
| "One `planId` key stops other plans from duplicating a day." | Requires a global logical work identity across all plans. |
| "Expired lease means the worker died." | The old worker may still commit; enforce liveness and fencing. |
| "`gridSize` equals max worker threads." | Partition count hint differs from executor/pod concurrency. |
| "One `FAILED` chunk rolls back the whole day." | Previously committed chunks remain persisted. |
| "`DO NOTHING` proves payloads match." | Must check hash/version conflicts explicitly. |
| "Idempotent upserts fix an ahead checkpoint." | Skipped items require reconciliation and repair. |
| "Independent days can write to the same unversioned output." | Requires versioned keys and publication pointers. |
| "D+1 can run before D finishes balances." | Cumulative dependencies must be respected. |
| "If the daily job is healthy, backfill won't hurt it." | Shared DB/CPU/API pools can still cause SLA breaches. |
| "Matching row counts prove data correctness." | Must verify business keysets, versions, hashes, and totals. |
| "Job `COMPLETED` means published." | Validation and publication are separate stages. |
| "Kubernetes `Forbid` blocks other backfills." | Scoped per CronJob resource; global work deduplication is still needed. |

## 23. Pre-Production Checklist

- [ ] Business date, zone/cutover, and business calendar defined and versioned.
- [ ] Backfill ranges consistently use `[fromInclusive,toExclusive)`.
- [ ] Missing days scanned via a ledger rather than trusting cron fire history alone.
- [ ] Per-day source data has immutable snapshots, versions, and checksums.
- [ ] Watermark, allowed lateness, and late-correction policies documented.
- [ ] Backfill plans and daily items persisted durably.
- [ ] Identifying `JobParameters` capture date, snapshot, pipeline version, and zone.
- [ ] Non-identifying audit fields never alter inputs or outputs.
- [ ] Multi-scheduler setups use atomic claims + global logical work keys.
- [ ] Lease TTLs, heartbeats, and fencing handle workers stuck `STARTED`.
- [ ] Planner queries `JobRepository` after crashes between launch and execution-ID persistence.
- [ ] Restarts of `FAILED`/`STOPPED` stay on the same `JobInstance` without blind `run.id` changes.
- [ ] Corrections on `COMPLETED` days use dedicated revisions and controlled publication.
- [ ] `@StepScope` readers enforce deterministic ordering and `ItemStream` checkpoints.
- [ ] Writers use the right transaction manager and idempotent business keys.
- [ ] Payload conflicts on matching keys/versions are detected rather than silenced with `DO NOTHING`.
- [ ] Partition plans and worker names stay deterministic across restarts.
- [ ] Cross-day DAG dependencies enforced beyond a simple max-concurrency cap.
- [ ] Daily SLA connections, threads, and API quotas reserved ahead of backfill.
- [ ] Hikari pools summed across all pods, including rolling-update surges.
- [ ] Retry budgets, backoff, timeouts, and admission control bounded.
- [ ] `JobRepository` metadata and business outputs reconciled when using separate DBs.
- [ ] Quality gates verify missing/extra keys, versions, hashes, and totals.
- [ ] Publication pointers flip only after validation, with audit and rollback support.
- [ ] Fault tests cover scheduler outages, duplicate launches, source drift, and commit/reply crashes.
- [ ] Runbooks cover manual holds, repairs, reprocessing, and SLA-miss reporting.

## 24. Self-Check Questions

1. How does a daily backfill differ from restarting the same `JobInstance`?
2. Why might a calendar day in a `ZoneId` not be exactly 24 hours long?
3. Which SQL predicate avoids duplicating records on day boundaries?
4. `event_time` differs from `ingested_at`; which day should late events belong to?
5. What roles do watermarks and freeze cutoffs play?
6. Why does `WHERE ingested_at <= cutoff` not guarantee an immutable snapshot?
7. Which fields should be identifying in backfill `JobParameters`?
8. Why can a random `run.id` break restart semantics?
9. If two Spring `@Scheduled` methods run on two pods, how do you prevent duplicate enqueues?
10. Why is pre-checking `findRunningJobExecutions` insufficient as a lock?
11. How do you handle a crash after `JobLauncher.run` before the planner saves the execution ID?
12. Does an expired lease guarantee the old worker stopped?
13. Can two different plans claim the same day if the key is `(planId,date)`?
14. Does `gridSize` always equal the number of active worker threads?
15. Why are `@StepScope` readers important when partitioning?
16. If business data commits while `JobRepository` checkpoints lag, what risk does restart introduce?
17. If the checkpoint advances while business output did not commit, will idempotent upserts fix it automatically?
18. Why is a writer doing `total=total+amount` dangerous on replay?
19. Does `ON CONFLICT DO NOTHING` prove payload hashes match?
20. Why must day 21 computing cumulative balances not run before day 20?
21. How can a late correction on day 20 affect days 21–23?
22. When a `COMPLETED` day must be recomputed, what must change?
23. How do you stop backfill from exhausting the daily job's JDBC connections?
24. Does `BatchStatus.COMPLETED` mean outputs are published?
25. Which verifications matter more than matching output row counts to expected counts?
26. With a 7,200,000-record backlog and a 4-hour window, what average throughput is needed?
27. One worker reaches 110 items/s solo: why can't you simply multiply by 16 workers?
28. How can a scheduler outage spanning a cron run be detected?
29. Why use a generation guard when two revisions attempt to publish the same day?
30. When restarting a backfill day, what must never be mutated?

**Hints:** (1) Backfill schedules historical periods; restart resumes an incomplete `JobInstance`. (2) DST/cutovers. (3) `>= start AND < end`. (4) `event_time` per business contract. (5) Readiness and snapshot versioning. (6) Source rows may still be `UPDATE`d/`DELETE`d. (7) Date, snapshot, pipeline, zone, and any input-affecting params. (8) Creates a new instance. (9) Atomic deduplication/leases. (10) Race between check and launch. (11) Look up repository by identifying params. (12) No. (13) Yes. (14) No. (15) Per-worker context/checkpoints. (16) Replay; needs idempotency. (17) No; needs reconciliation. (18) Double counting. (19) No. (20) Depends on day 20's balance. (21) Derived outputs become stale. (22) New source/output revision, `JobInstance`/validation/publish contract. (23) Shared admission, quotas, and connection budgets. (24) No. (25) Keyset/hash/version/amount invariants. (26) 500 committed items/s. (27) Contention, skew, quotas. (28) Periodic catch-up reconciler. (29) Prevents lost updates / double publishing. (30) Frozen snapshot, partition plan, identifying parameters.

## References

- [Spring Batch 5.2 — Configuring a Job](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): restartability and `JobInstance`/`JobExecution` semantics.
- [Spring Batch 5.2 — Job Parameters](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): metadata/identifying parameters and `JobOperator`.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `ExecutionContext`, `ItemStream`.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning, `gridSize`, `TaskExecutor`/remote work.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): repository transactions/metadata and isolation during instance creation.
- [Spring Batch 5.2 API — JobParametersBuilder](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/JobParametersBuilder.html): identifying and non-identifying parameters.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/launch/JobOperator.html): `restart(long executionId)`.
- [Spring Batch 5.2 API — JdbcCursorItemReaderBuilder](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/item/database/builder/JdbcCursorItemReaderBuilder.html): `saveState`, `preparedStatementSetter`.
- [Spring Framework 6.2 — @Scheduled API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/annotation/Scheduled.html): six-field cron and zone.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/6.2/integration/scheduling.html): scheduler/cron.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): `timeZone`, `concurrencyPolicy`, missed schedules.
- [Quartz — JobStore and Clustering](https://www.quartz-scheduler.org/documentation/quartz-2.3.0/configuration/ConfigJobStoreTX.html): JDBC scheduler storage.
- [PostgreSQL — SELECT/Locking](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` and claim contention.

**Core Takeaway:** Daily data backfill must be **a durable stateful workflow**, not merely a cron loop. Each day needs **an exact business window, an immutable snapshot, and fixed identifying `JobParameters`**; days are claimed by the scheduler within resource budgets and dependencies, workers write **versioned idempotent outputs**, `JobRepository` supports restarting failed slices, and **reconciliation/publication pointers** decide when new data becomes visible. Scaling only matters when data stays accurate, daily job SLAs are protected, and recovery survives scheduler, worker, and DB crashes safely.
