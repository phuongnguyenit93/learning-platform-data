# Handling Dependency-Aware Alerting Across Multi-Step Workflows

In the **Background Jobs and Data** chapter of `DEVOPS_ALERTING_STRATEGY`, this lesson focuses on designing alerts when a workflow spans multiple dependent steps. A background task may flow through ingestion, validation, enrichment, transformation, and publishing. One failing step can leave downstream steps waiting, skipped, or timed out. If every step emits its own alert, the on-call team gets flooded with dozens of notifications for a single cause. If only the final step is monitored, responders may detect incidents too late and struggle to locate where the failure started.

Dependency-aware alerting aims to let responders answer four questions: which step actually failed, which steps are merely blocked downstream, which business flow or dataset risks delay, and which team can fix the cause. Alerts must reflect both technical dependencies inside the workflow and impact on users or data commitments.

## Learning objectives

After this lesson, operators can:

- Model workflows as dependency graphs and separate root failures from downstream blocked states.
- Track relationships across sequential steps, parallel branches, fan-in joins, and external dependencies.
- Design telemetry linking workflow runs, stages, dependencies, retries, and affected data.
- Select alert conditions grounded in deadlines, data freshness, SLOs, and dependency wait times.
- Use grouping and inhibition to consolidate duplicate symptoms while preserving business-impact alerts.
- Route alerts to the right owners of workflows, stages, or shared dependencies.
- Write runbooks and test the alerting path across root failures, cascading failures, retries, recovery, and non-paging cases.

## 1. Modeling workflows and dependency relationships

### Workflows as directed graphs

A multi-step workflow should be modeled as a directed acyclic graph (DAG) when steps have no cycles. Each node represents a stage or job group; each edge expresses the condition allowing the next step to start. An orchestrator/scheduler tracks state and decides which steps are ready to run.

Example data pipeline:

```mermaid
flowchart LR
    A[Ingest data] --> B[Validate schema]
    B --> C[Enrich data]
    C --> D[Aggregate]
    D --> E[Publish]
    B --> F[Quality analysis]
    F --> E
```

In this example, publishing becomes ready only once both aggregation and quality analysis finish. If schema validation fails, enrichment, aggregation, and publishing may transition to `BLOCKED` or `SKIPPED`. They never ran and do not represent independent execution failures.

### Dependency types to identify

| Dependency type | Meaning | Consequence when dependency is unavailable |
|---|---|---|
| Sequential (linear) | Step B runs only after A succeeds | B waits or becomes blocked if A fails |
| Parallel (fan-out) | One step spawns multiple independent branches | One failing branch may not affect sibling branches |
| Join (fan-in) | Next step requires outputs from multiple branches | One slow branch can hold the entire join waiting |
| Mandatory (hard dependency) | Without its output, business processing cannot proceed validly | Flow must halt, wait, or fail per policy |
| Optional (soft dependency) | Flow can proceed with a fallback or accepted partial data | Alert only if output quality or commitments suffer |
| External dependency | API, database, object storage, message broker, or external service | Multiple workflows can be impacted together |

Not all edges carry equal weight. A secondary reporting branch may be optional, whereas permission checks or integrity validation are mandatory. Document completion conditions, timeouts, fallbacks, and failure handling for each dependency type.

### Step states and workflow states

Maintain a clear, consistent state set. A reference model:

| State | Interpretation | Should it trigger an execution-error alert? |
|---|---|---|
| `PENDING` | Waiting on conditions or schedule | No, unless waiting too long |
| `READY` | Prerequisites met to run | No |
| `RUNNING` | Currently executing | No, unless exceeding expected duration |
| `SUCCEEDED` | Completed successfully | No |
| `RETRYING` | Retrying after a transient error | Monitor; alert if retries linger or threaten SLAs |
| `FAILED` | Step genuinely failed past retry policy | Yes, based on impact severity |
| `BLOCKED` | Cannot run because an upstream dependency is incomplete or failed | Usually a symptom; link back to root cause |
| `SKIPPED` | Skipped per workflow rules | No if by design |
| `PARTIAL` | Only a subset of partitions or branches finished | Evaluate per partial-success policy |
| `CANCELLED` | Canceled by user or orchestrator | Alert only if cancellation is unexpected |

The `BLOCKED` state does not name its cause on its own. It may stem from an earlier failed stage, an unresponsive external dependency, an unmet data condition, or an upcoming schedule window. Alerts need a `blocked_reason` or a reference to the blocking node to distinguish these cases.

## 2. Separating root cause, symptoms, and impact

### Three layers of incident information

When multiple steps alert together, separate three layers:

1. **Root cause:** the first component or condition stopping the workflow from advancing, such as unreachable object storage, unavailable schema registry, a stage throwing errors, or expired credentials.
2. **Downstream symptom:** subsequent stages entering `BLOCKED`, growing wait queues, rising retry counts, or stalled join steps.
3. **Impact (business/data impact):** unpublished data, delayed reports, stalled watermarks, unreconciled orders, or imminent freshness breaches.

One incident can have a single root cause and many impacts. Multiple independent root causes can also happen simultaneously—for example, two parallel branches failing against two different dependencies. Never force every alert in a workflow under one root cause if evidence points to separate failures.

### Finding the root cause

When receiving a group of alerts, proceed step by step:

1. Find the earliest stage transitioning to `FAILED`, or the first dependency crossing error/timeout thresholds around incident onset.
2. Cross-check start timestamps, retry timestamps, dependency health, and traces from a representative run. Use synchronized clocks and UTC timestamps to avoid misordering events.
3. Inspect dependency edges: which node a stage waits on, which condition remains unmet, whether fallbacks exist, and when timeouts begin counting.
4. Confirm whether downstream stages actually ran or were merely marked `BLOCKED` by the scheduler. If they never ran, do not attribute execution failures to them.
5. Check whether a shared dependency caused multiple different workflows to fail at the same time.
6. Record confidence level. If root cause is not yet confirmed, label it `unknown` or `suspected` and keep investigating; never treat guesswork as confirmed fact.

Never pick the earliest alert timestamp blindly as root cause. Host clocks can skew, metrics scrape at different cadences, and a stage may detect a pre-existing failure late. Traces, scheduler events, and dependency states verify actual order.

### Example: one error generating many alerts

The `daily-customer-data` pipeline runs `extract → validate → enrich → aggregate → publish`. Unreachable object storage causes `extract` to exhaust retries and enter `FAILED`. The next four steps are marked `BLOCKED` by the scheduler for missing inputs. `publish` never ran, so no execution failure occurred there. Alerts should highlight object storage or `extract` as the direct fault point, subsequent steps as dependent effects, and when data will breach its 06:00 UTC freshness objective.

Sending five separate pages for `extract`, `validate`, `enrich`, `aggregate`, and `publish` forces responders to stitch pieces together. Sending only a generic `workflow failed` alert without naming the first failing stage forces log hunting. A good alert summarizes root cause, blocked stages, and deadline impact in one place.

## 3. Designing observability data for dependencies

### Workflow and stage events

Every run should carry a correlation ID end-to-end. Workflow and stage start/end events should carry appropriate fields:

| Field | Example | Purpose |
|---|---|---|
| `workflow` | `daily-customer-data` | Stable workflow name |
| `run_id` | `run-2026-12-01-001` | Identifies a single run in logs/traces |
| `stage` | `enrich` | Stage emitting the event |
| `attempt` | `2` | Execution attempt number |
| `status` | `FAILED`, `BLOCKED` | Current state |
| `dependency` | `customer-profile-api` | Dependency waited on or called |
| `dependency_type` | `hard`, `soft`, `external` | Meaning of dependency relationship |
| `blocked_by_stage` | `extract` | Direct blocking stage, if any |
| `root_cause_ref` | incident reference ID | Links symptoms to confirmed root cause |
| `scheduled_at` | UTC timestamp | Scheduled run time |
| `deadline_at` | UTC timestamp | Business completion deadline |
| `started_at`, `finished_at` | UTC timestamps | Compute wait and execution times |
| `partition` | `region=apac` | Affected data scope; keep in logs/traces if high cardinality |

Not every field belongs as a metric label. `run_id`, `root_cause_ref`, partition keys, and customer IDs are typically high-cardinality; keep them in access-controlled logs or traces. Metrics should use bounded dimensions such as `workflow`, `stage`, `environment`, `region`, dependency class, status class, and reason code.

### Metrics to collect

A minimum metric set can include:

- `background_workflow_runs_total{workflow,status}`: run counts by final outcome.
- `background_step_attempts_total{workflow,stage,result}`: per-step attempt counts by outcome.
- `background_step_duration_seconds{workflow,stage}`: histogram of stage execution durations.
- `background_dependency_wait_seconds{workflow,stage,dependency}`: time spent waiting on dependencies.
- `background_blocked_steps{workflow,stage,blocked_reason}`: currently blocked stages.
- `background_queue_depth{queue,workflow}` and `background_oldest_pending_timestamp_seconds{queue,workflow}`: depth and age of queued work.
- `background_workflow_deadline_misses_total{workflow}`: missed deadlines.
- `background_data_freshness_lag_seconds{dataset}`: data lag against expected point.
- `background_retry_exhausted_total{workflow,stage,reason}`: stages exhausting retries.
- `background_dlq_messages{queue,reason}`: dead-letter queue message counts.

Align names and metric types with your telemetry stack. Counters should increment monotonically and reset only on process restarts; gauges capture current state; histograms capture latency distributions instead of averages alone.

### Logs and traces must capture dependency edges

Logs should emit explicit events such as `dependency_wait_started`, `dependency_wait_timeout`, `stage_blocked`, `retry_scheduled`, `stage_unblocked`, and `workflow_deadline_at_risk`. In distributed traces, create spans for the workflow and each stage; dependency calls become child spans or link via trace context. Attach `workflow`, `stage`, `dependency`, `attempt`, and `blocked_reason` so responders can jump straight from an alert to a specific run's trace.

When a stage awaits outputs from multiple branches, log the list of unfinished dependencies or emit events per edge. A single `waiting=true` flag cannot tell which branch is blocking. With message brokers, propagate trace context via message headers and log correlation IDs linking producer, queue, and consumer.

Never log sensitive payloads, tokens, credentials, or full message bodies into alerts. Include only reference IDs and links to access-controlled systems.

## 4. Setting SLIs/SLOs by flow and deadline

### Measuring end-to-end workflow outcomes

Individual stages can finish on time while the overall workflow still misses its deadline because a join waits on a slow branch. Alongside stage SLIs, define workflow- or data-product-level SLIs:

- **On-time workflow completion rate:** eligible runs finishing before `deadline_at` divided by due runs in the same period.
- **Data freshness:** time from source data timestamp or watermark until data is ready for consumers.
- **Workflow completion latency:** time from schedule or trigger until output publication.
- **Partial success rate:** fraction of runs finishing only part of partitions/branches; define explicitly whether partial outcomes are acceptable.
- **Dependency wait:** time a stage waits on a dependency, spotting bottlenecks before deadlines break.

SLOs must define measurement units, time windows, handling of valid cancellations, zero-source-data days, and partial states. For an hourly workflow, counting on-time runs is usually clearer than measuring scheduler uptime alone.

### Alerting on remaining time to deadline

Do not wait until a workflow hits `FAILED` to alert. If 10 minutes remain before deadline yet a mandatory stage takes an estimated 20 minutes, impact is already looming even without a terminal error.

Estimate deadline risk from:

- Remaining time until deadline.
- Current dependency wait time and historical wait quantiles.
- Remaining processing time of mandatory stages, accounting for parallel branches and join delays.
- Remaining retries, backoff, and timeout bounds.
- Queue lag, worker provisioning capacity, and concurrency limits.

A simple estimation:

```text
estimated_finish_at = now + estimated_remaining_critical_path_duration
deadline_margin = deadline_at - estimated_finish_at
```

`critical_path` is the dependency chain with the longest remaining total duration to the mandatory output. Across parallel branches, never sum branch durations as though sequential; join completion depends on the slowest branch. Use suitable quantiles such as p90 or p95 rather than averages alone when projecting risk.

Alert early whenever `deadline_margin` drops below the time needed to intervene. Specific thresholds must derive from history, data priority, on-call response speed, and consumer commitments.

### Counting SLOs when dependencies fail

Classify by impact and contract:

- Failures in self-operated dependencies still count toward workflow SLO breaches; never exclude them merely because another internal component broke.
- External vendor dependencies may be excluded only if the SLO contract explicitly specifies, measures, and discloses that exclusion to users.
- `BLOCKED` caused by an earlier stage failure counts against workflow outcomes if it misses deadlines or leaves outputs unavailable.
- `SKIPPED` under predefined business rules is not an error when outputs remain valid.
- `PARTIAL` counts as success only when consumers accept partial datasets and contracts document that clearly.

Never treat stage failure counts as the sole proxy for SLOs. A workflow can retry multiple times and still finish on time; conversely, one chronically slow stage can push workflows past deadlines without any execution ever reporting `FAILED`.

## 5. Designing actionable dependency-aware alerts

### Alerting by cause layer

| Signal type | Suggested condition | Expected action |
|---|---|---|
| Root-cause stage failure | Mandatory stage exhausts retries or throws non-recoverable error | Investigate the stage and its direct dependencies |
| Shared dependency degradation | Timeout/error rates rise across multiple workflows calling the same dependency | Dependency owner checks service health and recent changes |
| Downstream blocked | `BLOCKED` stage counts or wait times climb after a root error | Attach to root-cause alert; list impacted workflows/stages |
| Deadline at risk | Critical path estimate exceeds remaining time | Prioritize recovery of critical branch, scale capacity, or trigger fallback |
| Freshness breach | Data lag exceeds SLO or watermark stalls past threshold | Pinpoint dataset, workflow, and step holding the watermark |
| Queue backlog | Oldest pending message/job age grows continuously | Inspect consumers, concurrency, dependencies, and enqueue rate |
| Rising DLQ | Messages fail past retries or schema errors occur | Analyze reasons, fix data/consumers, and replay safely |

A solid alert names the workflow, first failing stage, involved dependency, count of impacted branches, nearest deadline, data age, and runbook. Example: "`daily-customer-data` cannot reach object storage at `extract`; 3 downstream stages blocked; 18 minutes left before freshness SLO." That context lets responders act immediately.

### Choosing priority levels

- **Page:** critical workflows breached or will soon breach deadlines, multiple workflows suffer from a shared dependency, or transaction/reconciliation outputs cannot continue.
- **Ticket or low-severity alert:** an optional branch fails while primary output stays on time, retries are progressing, and deadline margin remains healthy.
- **Dashboard tracking:** isolated single retries, rule-based skipped messages, or optional branches marked `SKIPPED` by design.

Priority should reflect affected workflow/dataset counts, criticality, remaining margin, and recoverability. A dependency fault on a secondary branch may be minor; the exact dependency failing on payments or reconciliation can demand an immediate page.

### Illustrative PromQL examples

These queries are examples; adapt metrics and labels to real telemetry.

Stage failure rate by workflow and stage:

```promql
sum by (workflow, stage) (
  rate(background_step_attempts_total{result="failed"}[5m])
)
```

Blocked stage count by workflow:

```promql
sum by (workflow, blocked_reason) (
  background_blocked_steps
)
```

Oldest pending work age, assuming a per-queue timestamp gauge:

```promql
time() - background_oldest_pending_timestamp_seconds
```

On-time workflow completion rate, when separate counters exist for eligible and on-time runs:

```promql
sum by (workflow) (rate(background_workflow_runs_total{status="completed_on_time"}[1h]))
/
clamp_min(
  sum by (workflow) (rate(background_workflow_runs_total{status=~"completed_on_time|completed_late|failed"}[1h])),
  1e-9
)
```

Timeout rate calling a dependency:

```promql
sum by (dependency) (
  rate(background_dependency_requests_total{result="timeout"}[5m])
)
/
clamp_min(
  sum by (dependency) (rate(background_dependency_requests_total[5m])),
  1e-9
)
```

Queries must share denominator definitions and instrumentation boundaries. If blocked stages emit no execution events when held by the scheduler, stage-failure metrics will miss workflow impact; maintain workflow-level and blocked-state metrics separately.

## 6. Dependency-aware grouping and inhibition

### Grouping alerts from the same incident

Group alerts sharing the same remediation scope—typically by `alertname`, `environment`, `workflow` or `dependency`, `region`, and `severity`. When a shared dependency breaks multiple workflows, group by `dependency` so the dependency owner gets one consolidated incident listing all affected workflows.

When one workflow has multiple stages blocked by the same root cause, group by workflow and cause so notifications list affected stages. Include `stage` in the group key only when different stages require different recipients or actions. Putting `run_id`, message ID, partition ID, or customer ID into group keys fragments groups and defeats consolidation.

### Inhibition to reduce cascading alerts

Inhibition suppresses symptom alerts while a matching root-cause alert fires within the same dependency scope. For example:

- Alert `ObjectStorageUnavailable` is firing for `dependency=object-storage`, `region=ap-southeast-1`.
- Alert `StageBlocked` fires for downstream stages in that same region and dependency.
- While the root dependency alert is active, corresponding `StageBlocked` alerts can be inhibited to prevent duplicate pages.

Match conditions must be tight. Matching only on `workflow` when multiple dependencies can fail within the same workflow can hide an independent failure. Match dimensions like `environment`, `region`, and `dependency`; for internal stage root causes, use a finite `root_cause_stage` or cause label.

Never inhibit deadline or freshness alerts when they carry user-impact context responders must see. Responders still need to know data is running late even if the dependency alert already shows the cause. Downgrade or attach impact alerts to the unified incident instead of hiding them completely.

### Practical rules

- Root-cause alerts should carry stable `cause_type`, `dependency`, or `source_stage` labels.
- Downstream alerts should carry `blocked_by` or `root_cause_ref` in logs/annotations for traceback.
- Apply inhibition only while the source alert fires and scope dimensions genuinely align.
- If the source alert goes missing or fails to fire, downstream symptoms must remain able to alert independently when deadlines/freshness are threatened.
- Once the root incident resolves, downstream alerts must clear naturally as dependencies unblock; never let inhibition preserve a stale state.

## 7. Routing to the right owning team

Workflows frequently cross team boundaries. Route primary pages to the team able to fix the root cause while notifying owners accountable for outputs.

| Cause or impact | Primary recipient | Who should be notified |
|---|---|---|
| Logic or deployment bug inside a stage | Workflow/stage owner | Data or product owners if outputs delay |
| Shared database, object storage, broker, or API outage | Platform/dependency owner | Workflow owners with affected data |
| Invalid source schema or upstream data | Data producer owner | Receiving pipeline team |
| Queue backlog from insufficient consumers/workers | Platform ops or consumer owner | Workflow owner when deadlines face risk |
| Rising DLQ from incompatible messages | Producer/consumer owner per reason | Related data or product teams |
| Deadline or freshness breach | Workflow or dataset owner | Dependency/root-cause team handling incident |

When a shared dependency affects many products, route the primary alert to the dependency owner and notify impacted workflow owners. Avoid generating separate pages per workflow while one platform team is already working the single root incident.

Every alert needs a clear owner, on-call channel, severity, dashboard, runbook, and resolution criteria. Unknown ownership is an operational gap to fix before promoting workflows to production.

## 8. Runbook for investigating dependency incidents

When paged, responders can follow this sequence:

1. **Confirm impact:** check affected workflows, datasets/outputs, impacted run counts, nearest deadline, freshness lag, and data priority.
2. **Locate the first failure point:** open the DAG and run history; find the first `FAILED` stage, dependency timeout, or unmet edge. Check whether downstream stages actually ran or are merely `BLOCKED`.
3. **Check shared scope:** query other workflows calling the same dependency, queue, region, or config version. If multiple workflows fail together, check shared dependencies first.
4. **Inspect logs and traces:** trace requests/messages via `run_id`, stage, attempt, and correlation ID. Check underlying errors, wait times, timeouts, backoff, broker state, and dependency responses.
5. **Assess retries and recoverability:** check remaining retries, backoff, idempotency, duplicate delivery, and duplicate-data risks. Never set unbounded retries against a broken dependency or unprocessable message.
6. **Choose mitigation:** restore dependencies, roll back changes, tune concurrency safely, pause non-critical branches, engage tested fallbacks, or quarantine bad messages to DLQs per policy.
7. **Unblock downstream safely:** once root cause clears, confirm the scheduler resumes blocked stages. Verify checkpoints, watermarks, partitions, and inputs to prevent gaps or duplicate runs.
8. **Verify outputs:** confirm workflow completion, accurate and complete data, recovered freshness, achievable upcoming deadlines, and no lingering abnormal backlogs.
9. **Document the incident:** record root cause, impacted stages, detection/recovery times, impact, changes applied, and any noisy or missing alerts.

Never purge queues, bypass validation, replay all data, or raise concurrency in production without understanding idempotency and dependency impact. When replaying, scope by checkpoints or explicit partitions with duplicate safeguards and a rollback plan.

## 9. Examples by dependency pattern

### Example A: Mandatory dependency fails

`extract` reads object storage. Widespread storage timeouts cause `extract` to exhaust backoff retries and mark `FAILED`; `validate`, `enrich`, and `publish` transition to blocked. The root-cause alert routes to the storage/platform team. Workflow alerts show blocked stage counts and freshness margin. Blocked-stage alerts inhibit on matching dependency/region; deadline alerts remain visible so data owners see impact.

### Example B: Optional branch fails

After `validate`, the workflow splits into `enrich-profile` and `build-core-record`. Profile enrichment adds only display attributes and falls back to cached data; core record building is mandatory. If the profile API times out while fallback still honors the contract, the workflow finishes in a degraded state. Open a ticket or low-severity alert for the enrichment team noting which data used fallback. Do not page if primary output SLOs pass and data quality stays within tolerance.

### Example C: Join waits on a slow branch

Three partition branches run in parallel. Two finish in 5 minutes; the third waits on a database for 25 minutes. Aggregation cannot start because the fan-in needs all three branches. Per-branch timings show the third branch forms the critical path. Alerts should surface the slow partition/branch in logs and traces, database wait time, and deadline margin. Do not blame aggregation since it never started.

### Example D: Invalid data

`validate` rejects a file for an unsupported schema version. This is a data-contract violation or producer change, not worker overload. Record reason code `schema_incompatible`, move the file to quarantine/DLQ per policy, route to the producer owner, and notify the pipeline owner. Do not keep retrying the exact payload without a data or schema fix.

### Example E: Consumer backlog and retries causing backpressure

A message broker ingests data faster than consumers process it. Queue depth and message age climb; consumers continuously retry against a slow dependency, cutting throughput further. Alerts should highlight consumer lag, oldest message age, retry rate, and dependency wait. The consumer team checks concurrency, processing time, and backoff; the dependency team checks service health. Scale consumers only when the dependency has spare capacity and scaling respects ordering and resource limits.

## 10. Testing the entire alerting pipeline

A strong test proves the flow end-to-end from root event to final notification: accurate telemetry, correct root-cause identification, proper grouping/inhibition of symptoms, preserved impact alerts, and accessible runbooks.

Execute in staging or a scoped test environment:

1. **Single stage failure:** inject a controlled failure in a mandatory stage; verify root-cause alert shows workflow, stage, reason, attempt, and runbook.
2. **Cascading failure:** let downstream stages turn `BLOCKED`; verify they link to root cause without firing multiple independent pages.
3. **Shared dependency:** simulate one dependency impacting two workflows; verify alerts group by dependency, route to the right owner, and list both workflows.
4. **Optional branch:** fail a soft-dependency branch while fallback works; verify workflow completes degraded/partial per design without false paging.
5. **Fan-in:** slow down one parallel branch; verify critical-path or deadline-margin alerts fire before outputs miss deadlines.
6. **Retries and DLQ:** verify backoff, retry caps, idempotency, DLQ, and replay workflows; bad messages never loop forever.
7. **Inhibition:** trigger root-cause alerts and verify matching symptoms suppress while deadline/freshness alerts stay visible. Clear root-cause alerts to test fallback alerting when inhibition lifts.
8. **Recovery:** restore the dependency, unblock downstream, and verify alerts resolve, backlogs drain, watermarks advance, and outputs complete.
9. **Negative tests:** properly `SKIPPED` stages, retries succeeding inside deadlines, or optional branches using fallbacks must not page.
10. **Routing tests:** confirm notifications reach the right on-call/owning team with dashboard, trace, runbook, and impact context.

Never deliberately break production dependencies or build huge production backlogs to test alerts. If production testing is required, use approved canary/fault injection with tight blast-radius bounds, stop conditions, and active supervision.

## 11. Common design mistakes

- **Paging on every `BLOCKED` stage:** turns one root fault into a storm of pages. Link blocked stages to root cause and group by dependency scope.
- **Alerting only on `FAILED` stages:** misses workflows stuck waiting or about to miss deadlines. Track blocked duration, queue age, freshness, and deadline margin.
- **Ignoring hard vs. soft dependencies:** minor branch failures unnecessarily halt entire workflows. Define fallbacks and completion rules per edge.
- **Inspecting stages in isolation:** every stage meets its individual target while fan-in waits on one slow branch. Monitor critical paths and workflow-level SLIs.
- **Overly broad inhibition:** one dependency alert hides an unrelated failure in another workflow. Match by dependency, environment, region, and exact scope.
- **Inhibiting impact alerts:** responders miss that deadlines or freshness are breaching. Preserve business-impact alerts or fold them into unified incidents.
- **Using run IDs as metric labels:** explodes cardinality. Keep IDs in logs/traces; restrict metric labels to bounded values.
- **Unbounded retries:** amplifies load on degraded dependencies and delays spotting permanent errors. Enforce retry budgets, backoff, jitter, and retryable/non-retryable classification.
- **Non-idempotent replays:** introduces duplicates or corrupts records. Verify checkpoints, idempotency keys, and replay scope before rerunning.
- **Unowned dependencies:** alerts route to teams unable to fix or recover broken components. Assign owners and runbooks to every critical dependency.

## 12. Pre-production workflow alerting checklist

- [ ] DAG accurately models hard/soft dependencies, parallel branches, and join points.
- [ ] Every stage has defined states, timeouts, retry policies, owners, and failure handling.
- [ ] Workflow/stage events carry run IDs, attempts, dependencies, blocked reasons, and UTC timestamps.
- [ ] Metrics distinguish failed, blocked, retrying, partial, queue age, dependency wait, and freshness.
- [ ] High-cardinality IDs reside only in logs/traces; metric labels stay bounded.
- [ ] SLIs/SLOs measure workflow outcomes and deadlines, not merely uptime or isolated stage durations.
- [ ] Alerts include root cause, affected stages, deadline margin, dataset/outputs, and runbook.
- [ ] Grouping consolidates shared-cause symptoms; inhibition matches tightly.
- [ ] Deadline/freshness alerts stay visible even while root-cause alerts fire.
- [ ] Routing defines owners for workflows, stages, and shared dependencies.
- [ ] Runbooks cover recovery, unblocking downstream, checkpoint checks, and data verification.
- [ ] Tested root failures, cascades, optional branches, fan-in, retries, DLQs, inhibition, and recovery.

When dependencies are captured cleanly in telemetry and alerts, responders can focus on the actual point of failure, see exactly which workflows are impacted, and prioritize recovery by deadline. Grouping and inhibition cut duplicate noise, while SLOs and freshness ensure user impact stays visible until data flows genuinely recover.
