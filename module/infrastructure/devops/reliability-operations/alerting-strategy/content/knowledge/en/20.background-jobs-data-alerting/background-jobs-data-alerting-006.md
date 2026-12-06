# Alerting on Scheduled Job Failures and Missed Schedules

A background job can produce zero HTTP errors and still cause a service failure: reports are not generated before business hours, reconciliation does not finish before cutoff, synced data goes stale, or queues back up until users stop receiving results on time. Monitoring scheduled jobs must therefore catch both **failed runs** and **runs that should have happened but never ran or finished too late**.

This lesson belongs to the **Background Jobs and Data** chapter of `DEVOPS_ALERTING_STRATEGY`—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is on defining schedules and completion deadlines, collecting job execution signals, choosing thresholds by criticality, reducing noise, and routing alerts to the right on-call team with executable runbooks.

After this lesson, you can:

- Distinguish failed jobs, untriggered jobs, late jobs, stuck/overlong runs, and stale output data.
- Build SLIs/SLOs for scheduled and on-time job completion.
- Select metrics, labels, and thresholds suited to both fixed cadences and business-day calendars.
- Configure alerts for terminal failures, missed deadlines, hung jobs, and lost monitoring signals.
- Route, group, inhibit, write runbooks, and test the alerting path from metrics to responders.

## 1. Distinguishing states that require alerts

Avoid a generic alert like "job unhealthy." Each state has different causes and remediations.

| State | Symptom | Operational question |
|---|---|---|
| Run failed | A run ends in an error state after exhausting configured retries | Is the fault in logic, input data, or a dependency? |
| Not triggered | Expected start time passed with no new run | Was the scheduler, trigger, or schedule disrupted? |
| Running late | Job started or finished past its committed time | Are queues, workers, or dependencies slowing progress? |
| Running too long / hung | Job stays in running state beyond a reasonable duration | Is the worker still making progress, deadlocked, or disconnected? |
| Stale output data | Job may have run, yet latest output was not published on time | Did the job finish processing but fail to publish, or did an upstream pipeline lack data? |
| Lost monitoring signal | Schedule metrics, heartbeats, or scheduler status disappeared | Did the job actually stop, or did the exporter/monitoring fail? |

These states are related but not synonymous. For instance, a failed attempt may retry and still finish before the deadline; users receive data on time, though the system spent extra resources. Conversely, a job may report `success` while failing to update an output partition, leaving data stale. Measure both execution status and the output consumers actually rely on.

## 2. Defining schedule contracts and SLIs

Before writing alerts, document each job's contract:

- **Expected schedule:** runs every 5 minutes, hourly, daily at 02:00, or on business days.
- **Start checkpoint:** time by which the scheduler must create a run or a worker must pick it up.
- **Completion deadline:** time by which results must be ready for consumers.
- **Typical runtime:** runtime distribution, not just the single most recent run.
- **Retry policy:** attempt count, wait intervals, retry conditions, and when terminal failure is declared.
- **Allowed exceptions:** paused schedules, maintenance, holidays, backfills, or manual runs.
- **Impact when late:** which consumers are blocked, which data turns stale, and when urgency escalates.

Separate trigger time from completion deadline. If a job is scheduled at 01:00, normally takes 20 minutes, and must deliver data by 01:45, an alert for "not started by 01:05" and an alert for "no result by 01:45" describe two distinct problems. Choose one or both depending on early-detection value and on-call actionability.

### SLI for scheduled tasks

A useful SLI is the proportion of expected runs that complete successfully before their deadline:

\[
\text{On-time completion rate} =
\frac{\text{Eligible runs completing successfully before deadline}}
{\text{Total expected eligible runs}}
\]

The denominator is committed scheduled runs, not runs actually started by workers. Counting only started runs drops scheduler-missed runs from the measurement, making the SLI look good even when no fresh data arrives.

For example, an SLO of "99.5% of daily reconciliation runs complete before 04:00 each month" must include days when the job failed to trigger. Runs intentionally paused through an approved process can be excluded from the denominator, provided the pause state and reason are logged; never erase missed runs retroactively after an incident.

For continuous pipelines, another SLI can be **data freshness**: the age of the newest data readable by consumers. Both SLIs complement each other: a job can finish on time yet process stale upstream data; or a job can run late yet still finish before consumers need the data.

## 3. Collecting operationally meaningful metrics

Metrics should capture the terminal outcome of each logical run alongside progress signals. A sample metric set:

| Metric | Type / meaning | Used to detect |
|---|---|---|
| `job_runs_total{job,outcome}` | Counter; increments once when a run ends, with `outcome` such as `success`, `failed`, `cancelled` | Terminal failures and run counts |
| `job_run_attempts_total{job,result}` | Counter; each attempt including retries | Abnormal retries and transient errors |
| `job_last_success_timestamp_seconds{job}` | Gauge timestamp of the latest successful run | Stale results |
| `job_next_expected_completion_timestamp_seconds{job}` | Gauge of next scheduled completion deadline including grace period | Overdue jobs or scheduler failing to update schedule |
| `job_running{job}` | Gauge equal to 1 when running, 0 when not running | Current execution status |
| `job_run_started_timestamp_seconds{job}` | Gauge timestamp when current run started | Overlong or hung jobs |
| `job_run_duration_seconds{job}` | Histogram of run durations | Increasing runtime and setting realistic bounds |
| `job_heartbeat_timestamp_seconds{job}` | Gauge timestamp of latest progress | Whether the worker is still making progress |
| `job_schedule_enabled{job}` | Gauge indicating whether schedule is enabled | Distinguishing intentionally paused jobs |

Metric names are illustrative conventions; follow your platform's telemetry standards. What matters is clear semantics. `job_runs_total{outcome="failed"}` should increment only when a logical run concludes in failure after policy retries. A failed attempt that later succeeds on retry belongs in `job_run_attempts_total`, not as a failed logical run.

For `job_next_expected_completion_timestamp_seconds`, the scheduler must update the next deadline according to the known schedule. This metric should reflect when results must be ready, including the agreed grace period. If the scheduler stops and ceases updating the metric, the stale timestamp falls into the past and helps detect late jobs. For business-day or holiday-aware calendars, the scheduler must compute deadlines from the real calendar rather than adding a fixed interval in seconds.

Keep labels stable and low-cardinality, such as `job`, `pipeline`, `environment`, `region`, `team`, and `outcome`. Never place `run_id`, `task_id`, filenames, arbitrary partitions, user IDs, or exception messages in metric labels. Those belong in logs or traces. If a job handles millions of partitions, aggregate metrics by job or stable partition groups.

## 4. Setting thresholds by schedule and deadline

Do not use a single "has not run in 24 hours" threshold for every job. A per-minute job needs detection within minutes; a daily aggregation job may only need alerting after its deadline plus a buffer.

For fixed intervals, you can measure staleness since the last success:

```promql
time() - job_last_success_timestamp_seconds{job="hourly-customer-sync"} > 3900
```

In this example, the job runs hourly with a 60-minute result deadline and a 5-minute grace period, yielding an illustrative 3,900-second threshold. Choose durations from real contracts, runtimes, and how long consumers can wait. For calendar-based jobs, do not derive deadlines by adding seconds; use deadline timestamps computed by the scheduler from the calendar.

With a deadline metric that already includes the grace period, you can alert once current time crosses the deadline:

```promql
time() > job_next_expected_completion_timestamp_seconds
and on (job)
job_schedule_enabled == 1
```

The `job_schedule_enabled` condition suppresses alerts for intentionally paused jobs. If a schedule is disabled while consumers still depend on the data, disabling the schedule itself needs a separate alert or approval workflow; never let a pause flag silently mask an ongoing data obligation.

### Alerts by incident pattern

**Run ends in failure:**

```promql
increase(job_runs_total{outcome="failed"}[15m]) > 0
```

This rule detects logical run failures in the last 15 minutes. If a job retries automatically several times before failing terminally, page only when the terminal run fails or when attempt failures cross an impactful threshold. Non-critical jobs can emit a warning or ticket.

**Missed deadline:**

```promql
(
  time() > job_next_expected_completion_timestamp_seconds
)
and on (job)
(job_schedule_enabled == 1)
```

Set a short `for` suited to the grace period and evaluation cadence. Because the deadline metric already includes the buffer, do not add the grace period a second time in the expression.

**Job running too long:**

```promql
job_running == 1
and on (job)
(time() - job_run_started_timestamp_seconds > 1800)
```

`1800` seconds is merely a 30-minute example. Select thresholds from runtime percentiles and deadlines for each job type. A backfill task may legitimately run for hours, while a status-sync task must finish in minutes.

**Worker no longer making progress:**

```promql
job_running == 1
and on (job)
(time() - job_heartbeat_timestamp_seconds > 300)
```

Heartbeats must update when actual progress occurs, such as finishing a batch or advancing state. If updated purely on an independent timer unrelated to work, a hung worker will keep emitting heartbeats and defeat the alert.

**Missing deadline metric for a critical job:**

```promql
absent(job_next_expected_completion_timestamp_seconds{
  job="daily-ledger-reconcile"
})
```

A disappearing metric may stem from the exporter, scheduler, or scrape config. This is an observability alert; route it to the team owning telemetry or the scheduler. `up` checks target scraping, yet `up == 1` does not prove a job ran or published data. Track job state separately.

### Example Prometheus rules

The example below illustrates two rules for critical jobs. Replace job names, teams, durations, and receivers with real configuration:

```yaml
groups:
  - name: background-job-health
    rules:
      - alert: BackgroundJobRunFailed
        expr: increase(job_runs_total{outcome="failed"}[15m]) > 0
        for: 1m
        labels:
          severity: page
          team: data-platform
          category: background-job
        annotations:
          summary: "Background job {{ $labels.job }} failed"
          description: "A run failed within the last 15 minutes. Check run logs, retries, and dependencies."
          runbook_url: "https://docs.example.com/runbooks/background-job-failure"

      - alert: BackgroundJobDeadlineMissed
        expr: |
          (time() > job_next_expected_completion_timestamp_seconds)
          and on (job) (job_schedule_enabled == 1)
        for: 2m
        labels:
          severity: page
          team: data-platform
          category: background-job-deadline
        annotations:
          summary: "Job {{ $labels.job }} missed its completion deadline"
          description: "Next expected completion deadline has passed. Check scheduler, queue, workers, and output data."
          runbook_url: "https://docs.example.com/runbooks/background-job-deadline"
```

`for: 2m` provides brief stabilization against transient jitter, not a universal grace period for all jobs. Deadlines must come accurately from the scheduler. If a job can miss multiple cycles over an extended outage, include missed-cycle counts or data age so responders can gauge severity.

## 5. Assessing impact and alert severity

A failed job does not always require waking the on-call team. Priority depends on which data or business flows are impacted and how much time remains before consumers need results.

| Handling tier | Reference condition | Action |
|---|---|---|
| Page | Critical job missed deadline; transaction or reconciliation data stale; multiple consecutive cycles missed; downstream blocked | On-call confirms impact, starts runbook, and updates dependent teams |
| Warning / ticket | A run failed with retry time left; non-critical job delayed; runtime or queue lag rising without consumer impact yet | Owning team investigates within agreed SLA window |
| Dashboard / monitor | Single attempt failed and retried cleanly; runtime fluctuating within bounds; approved backfill in flight | Watch trends and inspect around changes |

For instance, an internal summary report job running 20 minutes late may not impact users. An inventory feed serving checkout missing its deadline can show users wrong stock counts and needs an early page. A job running on time yet publishing empty data or missing partitions is still an incident; track record counts, partition counts, watermarks, or checksums suited to the business logic.

If the organization tracks monthly SLOs, compute burn rate from the ratio of eligible scheduled runs missing deadlines against the SLO error budget. For example, a 99.5% SLO permits 0.5% of eligible runs to miss their deadline. High burn rate over a short window can trigger a page; sustained low burn rate can open a warning. For low-frequency jobs, small sample counts cause high percentage swings; examine individual misses and business impact instead of relying purely on percentages.

## 6. Reducing noise with grouping and inhibition

A pipeline often chains dependent jobs. When an upstream step fails to produce data, many downstream jobs report missing inputs or missed deadlines. Sending separate alerts per job can pull responders toward symptoms everywhere while obscuring the root cause.

**Grouping** merges alerts of the same kind or scope into one notification. For background jobs, useful grouping labels include `environment`, `pipeline`, `team`, `severity`, and `alertname`. Group by `job` only when responders need separate handling per job. Never group by `run_id`, partition ID, or task ID.

Example Alertmanager configuration:

```yaml
route:
  receiver: platform-default
  group_by: [environment, pipeline, team, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="data-platform"
        - severity="page"
      receiver: data-platform-oncall
    - matchers:
        - severity="warning"
      receiver: data-ops-triage
```

**Inhibition** can suppress downstream alerts when an upstream alert already describes the same incident. For example, if `PipelineUpstreamUnavailable` is paging for `daily-ledger`, `BackgroundJobInputMissing` alerts from child jobs in the same pipeline can be inhibited:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="PipelineUpstreamUnavailable"
      - severity="page"
    target_matchers:
      - alertname="BackgroundJobInputMissing"
    equal: [environment, pipeline]
```

Use this rule only when both alerts truly share the same cause and match on the `equal` labels. A downstream job can still fail independently while upstream is degraded; if evidence shows an independent failure such as a crash or write error, keep that alert visible. Overly broad inhibition masks secondary incidents.

For planned pauses, maintenance, or backfills, create time-bounded silences with a reason, owner, and narrow scope. If pausing is a normal operational state, emit `job_schedule_enabled` and govern schedule changes. Never leave indefinite silences in place to hide a permanently broken job.

## 7. Routing to on-call teams and alert content

Every alert needs a clear owner. Common labels include:

- `team`: team owning the job or pipeline.
- `service` or `pipeline`: business system owning the data.
- `job`: stable job name.
- `environment` and `region`: affected scope.
- `severity`: `page`, `warning`, or agreed levels.
- `category`: `job-failure`, `job-deadline`, `job-stuck`, or `telemetry`.

Alertmanager uses labels to select receivers and on-call schedules. Test the default route, route ordering, receivers when `team` is missing, and behavior for newly added jobs lacking owners. A paging alert with no recipient is an operational gap.

Notifications should identify the job, pipeline, expected deadline, last success time, current state, missed cycle count, outcome type, and relevant dashboard/runbook links. `summary` should let responders identify the issue fast; `description` should state the firing condition and first triage step. Never dump long logs or sensitive data into annotations.

## 8. Runbook for failed or overdue jobs

Runbooks should guide responders from signal verification all the way to data recovery, not stop at restarting a job.

1. **Verify the deadline:** check schedule, time zone, business-day rules, pause state, and grace period. Confirm the alert did not arise from stale schedule config or clock skew.
2. **Determine run status:** inspect the latest run, outcome, start/end timestamps, attempt count, heartbeats, and last error. Distinguish untriggered, queued, running, hung, and failed states.
3. **Isolate root cause:** check scheduler, queue depth, worker capacity, dependencies, permissions, secrets, quotas, input data, and recent deployments.
4. **Assess impact:** determine which data periods or partitions are missing, which consumers are blocked, how stale the data is, and the next business deadline.
5. **Select recovery action:** retry the run, start workers, restore dependencies, or run a controlled backfill. Verify idempotency and duplicate handling before replaying; never launch overlapping runs that could overwrite data.
6. **Verify output:** confirm the run finishes successfully, output data is complete, watermarks/freshness update, and consumers can read results. Confirm missed periods were backfilled.
7. **Close and document:** close the alert only after healthy state holds across a verification window. Record timeline, root cause, affected data scope, mitigations, and follow-up items.

Runbooks must identify escalation contacts when schedulers, storage, or dependencies belong to other teams. If a job cannot recover before the business deadline, include instructions to notify data owners and consumers so they know which data is untrusted.

## 9. Testing the entire alerting pipeline

Validating a PromQL expression alone does not prove on-call engineers will be alerted on time. Test end-to-end from metrics, rules, and Alertmanager through receivers and runbook execution.

Test cases to include:

1. **Successful on-time run:** no page fires; last success and next deadline timestamps update.
2. **Failed attempt followed by successful retry:** failed attempt is recorded without marking the logical run failed; confirm no false page fires.
3. **Terminal run failure:** `job_runs_total{outcome="failed"}` increments and the alert reaches the right team.
4. **Missed trigger or missed deadline:** deadline timestamp lies in the past while schedule remains enabled, and the alert fires after the grace period.
5. **Overlong or lost-heartbeat job:** alerts distinguish a slow-progressing run from a stalled worker.
6. **Intentionally paused job:** no deadline page fires during an approved pause; pause state remains auditable.
7. **Missing metric or exporter:** separate telemetry alert fires rather than being mistaken for a job failure.
8. **Upstream outage:** grouping and inhibition consolidate downstream symptoms within scope while keeping independent failures visible.
9. **Calendar schedules:** test time zones, daylight saving shifts if applicable, holidays, month-ends, and catch-up schedules.
10. **End-to-end notification:** verify receivers, on-call schedules, payloads, dashboards, runbooks, and escalation steps in a test environment.

Use `promtool test rules` with sample data to verify firing logic and labels. For time-dependent schedules, test schedulers with simulated clocks or fixed deadline fixtures; do not wait for a real holiday to discover broken calendar rules. Rerun relevant tests after changing schedules, metrics, thresholds, labels, or receivers.

## 10. Common design mistakes

- **Alerting only on exceptions:** misses cases where the scheduler fails to trigger a job. Track expected deadlines independently of actual runs.
- **Counting only started runs:** drops untriggered cycles from the SLI denominator. Use expected scheduled runs.
- **Using fixed seconds for calendar schedules:** drifts across holidays, month-ends, and time zone changes. Have the scheduler emit real calendar-computed deadline timestamps.
- **Paging on every failed attempt:** creates noise when retries recover automatically. Separate attempt failures from terminal run outcomes.
- **Omitting data freshness checks:** a job can report success while failing to publish or missing output data. Track watermarks, freshness, and completeness where required.
- **Treating `up == 1` as job health:** successful scraping does not prove the job ran or delivered results on time. Monitor job status separately.
- **Using progress-independent heartbeats:** hung workers keep sending heartbeats. Update heartbeats at meaningful work checkpoints.
- **Uncontrolled restarts or replays:** can introduce duplicates or overwrite data. Verify idempotency, checkpoints, and backfill scope before rerunning.
- **Overly broad inhibition:** hides independent job failures. Match only on pipeline and environment labels that truly share root cause.
- **Missing owner and runbook:** responders receive an alert without knowing which team owns remediation or which data to verify.

## 11. Pre-production alerting checklist

- [ ] Expected schedule, time zone, completion deadline, and grace period are confirmed by the owner.
- [ ] SLI denominator includes all eligible scheduled runs, including untriggered ones.
- [ ] Run outcomes are separated from attempt/retry outcomes.
- [ ] Metrics exist for last success, next deadline, running state, and heartbeats where needed.
- [ ] Missing metrics or lost exporters are explicitly detected.
- [ ] Thresholds reflect cadence, runtime, consumer deadlines, and data criticality.
- [ ] Pauses, maintenance, backfills, and holiday calendars have clear audited states.
- [ ] Metric labels are stable, low-cardinality, and free of run identifiers or sensitive data.
- [ ] Alerts include owner, severity, scope, deadline, dashboard, and runbook.
- [ ] Grouping consolidates per pipeline; inhibition does not mask independent incidents.
- [ ] Receivers and on-call schedules have been verified with test notifications.
- [ ] Runbooks include safe recovery, data verification, and catch-up for missed periods.
- [ ] Tested success, failure, missed trigger, late, stuck, pause, and telemetry-loss scenarios.

An actionable background job alert must answer four things: **which job was supposed to finish, how far past deadline it is, which data or consumers are affected, and who needs to take what next step**. When schedules, execution outcomes, and data freshness are measured separately yet linked together, operations teams catch both explicit failures and silent missed runs.
