# Setting SLIs, SLOs, and Alert Conditions for Platform APIs and Jobs

A developer submits a request to create a new service through the Internal Developer Platform (IDP). The API returns HTTP 202 in 120 ms, so the API latency dashboard stays green. However, the workflow sits in a queue for 18 minutes, the worker repeatedly retries calling the cloud provider, and the database is only created after the onboarding deadline has passed. In another scenario, queue depth doubles yet every job still completes before its deadline because workers are processing a planned batch load. Alerting solely on queue depth floods operators with non-actionable alerts; measuring only API response times lets the platform report green while developers cannot finish their tasks.

To operate an IDP reliably, user expectations must be translated into **Service Level Indicators (SLIs)**, targets set with **Service Level Objectives (SLOs)**, and alert conditions defined so accountable people act at the right time. Metrics must reflect both synchronous APIs and asynchronous workflows, covering wait times, retries, provider dependencies, terminal outcomes, and result freshness.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is an internal product enabling developers to create services, provision resources, and deploy via golden paths. Platform APIs and jobs—such as the service catalog, template rendering, provisioning, policy validation, secret binding, build/deploy, rollback, cleanup, and observability onboarding—directly determine whether developers can complete their work. This lesson explains how to define SLIs/SLOs, denominators, latency, error budgets, burn-rate alerting, queues and deadlines, illustrative PromQL, dashboards, runbooks, and testing.

Numbers, metric names, YAML, and queries in this lesson are **design examples**, not commitments or default production thresholds. Select targets based on baselines, user expectations, workload profiles, dependency contracts, criticality, and operational costs.

## 1. SLIs, SLOs, SLAs, and Alerts Are Four Different Concepts

| Concept | Meaning | IDP example |
|---|---|---|
| **SLI** | Indicator measuring an aspect of service quality | Ratio of service creation requests completing within deadline |
| **SLO** | Target to achieve for an SLI over a time window | 99% of provisioning journeys complete within 15 minutes |
| **SLA** | Service commitment to users, potentially with consequences on breach | Support commitments or internal service credits by agreement |
| **Alert** | Notification requiring human or system action | Provisioning SLO burn rate rising rapidly |

An SLI is a measurement, an SLO is a goal, an SLA is a governance/contractual commitment, and an alert is a mechanism for detection and action dispatch. An alert does not create an SLO on its own; a dashboard full of metrics does not mean a service has a reliability objective.

### 1.1. SLIs Must Measure What Users Receive

A good SLI:
- Connects to a meaningful journey or outcome.
- Defines numerator, denominator, and eligibility.
- Specifies units, time windows, and data sources.
- Defines semantics when data is missing or queries fail.
- Has an owner and verification method.
- Drives improvement decisions.

Do not pick metrics solely because the backend collects them easily. CPU, memory, pod count, and queue depth are useful for diagnosis, but they are typically **leading indicators or diagnostic signals**, not the sole measure of user-facing quality.

### 1.2. An SLO Needs an Owner and an Action

An SLO must have an owner accountable for reviewing, explaining, and improving it. If an SLO breaches with no one receiving alerts, no runbook, and no authority to make changes, it is just a reporting number.

## 2. Start from the APIs and Workflows Developers Use

IDPs typically have two main interaction styles.

**Synchronous APIs**
- Login/session exchange.
- Searching the service catalog or templates.
- Validating requests and policies.
- Registering metadata.
- Reading workflow status.
- Querying observability metadata.

**Asynchronous workflows**
- Creating repositories and bootstrapping pipelines.
- Provisioning databases, queues, buckets, or namespaces.
- Building, deploying, promoting, and rolling back.
- Binding secrets/certificates.
- Reconciling resources with the service catalog.
- Creating and cleaning up preview environments.
- Running scheduled maintenance or policy scans.

| Interaction type | Initial response | Actual outcome |
|---|---|---|
| Catalog search | Results returned | Results properly scoped, sufficiently fresh, and usable |
| Create service | API accepted | Repository, catalog, pipeline, and permissions ready |
| Provision database | Request ID/202 | Database Ready, credentials bound, and connection succeeds |
| Deploy | Workflow accepted | Desired version rolled out and smoke tests pass |
| Rollback | Action accepted | Safe version serves traffic and SLIs recover |
| Cleanup preview | Delete accepted | Resources reclaimed and catalog reconciled |

**HTTP 202 is not workflow success.** API acceptance and terminal completion need separate SLIs so downstream wait times are not hidden.

## 3. Designing SLIs for Synchronous APIs

API SLIs generally focus on availability and latency, but which requests fall in scope must be explicitly defined.

### 3.1. Availability SLI

One way to define it:

\[
\text{API availability SLI} =
\frac{\text{Eligible requests returning good outcome}}
{\text{Total eligible requests}}
\]

Good/bad must be defined by contract:
- Response has correct semantics and success status class.
- Request encounters no internal errors or out-of-contract dependency failures.
- API responds within latency bounds if the SLI is composite.
- Response body/schema is valid when part of the contract.

Do not treat every HTTP 2xx as good by default. An API returning 200 with an error payload, stale state, or missing required fields may fail the outcome.

### 3.2. Status Code Classification

| Result | Suggested SLI handling | Notes |
|---|---|---|
| 2xx with valid response | Good | When endpoint contract confirms outcome |
| 3xx | Per contract | Redirects may be valid or misconfigured |
| 4xx from invalid input | Usually excluded from platform availability | Track validation/user errors separately |
| 401/403 from genuinely missing permissions | Separate policy outcome | Not necessarily a platform failure |
| 401/403 from identity/policy integration failure | Bad | Valid users are blocked |
| 404 when resource genuinely does not exist | Per contract | Can be normal business result |
| 409 from conflict/idempotency | Per contract | Conflicts may require client handling |
| 429 from clearly published quota | Per contract and quota SLI | Must not hide capacity-shortage throttling |
| 5xx | Bad | Server or dependency failure |
| Timeout/connection reset | Bad | Even without an HTTP status code |
| Wrong response schema or wrong scope | Bad | Correctness/security failure |
| Query missing expected data | UNKNOWN/MISSING | Never convert silently to good |

Do not exclude all 4xx/429 responses automatically. For instance, 403 because the actor lacks permissions is a valid policy outcome; 403 because role mapping broke is a platform failure. A 429 due to published quota may be an expected policy outcome, but throttling below quota or violating contract is a service failure. Use a reason taxonomy to differentiate.

### 3.3. Latency SLI

Latency can measure the fraction of requests completing within a threshold:

\[
\text{Latency SLI} =
\frac{\text{Eligible requests completing within } T}
{\text{Total eligible requests}}
\]

For example: 99% of catalog search requests complete under 500 ms over a rolling 30 days. This is a **threshold-based latency SLI**. It differs from p95 latency, though histograms can compute both.

Timed-out requests must count as bad per semantics rather than disappearing from histograms simply because the server never recorded a final duration. Record timeout outcomes separately and use request-start/timeout instrumentation.

### 3.4. Composite Good Events

For some APIs, a good event must simultaneously satisfy:
- Correct response.
- Latency below threshold.
- Correct data scope.
- Acceptable data freshness.

For example, if a dashboard status API responds quickly yet returns cached state staler than the published limit, it should not count as good for a status freshness SLI. Latency and correctness/freshness SLIs can be split for clearer root-cause analysis.

## 4. Choosing Latency Percentiles and Histograms

Latency distributions are usually skewed. Averages can look clean while a subset of requests suffers severe delays.

| Statistic | Meaning | Use when |
|---|---|---|
| **p50** | Median; half of requests are faster | Typical experience |
| **p90** | 90% of requests are faster | Tracking the slower segment |
| **p95** | 95% of requests are faster | Common tail dashboard/SLO |
| **p99** | 99% of requests are faster | Critical endpoints, tail latency |
| **Max** | Slowest request | Investigating outliers |
| **Mean** | Total duration divided by sample count | Supplementary trend tracking |

### 4.1. Use Histograms for Accurate Aggregation

Histograms allow aggregating buckets across multiple replicas. Never compute a global p95 by averaging per-pod p95 values. Example metric:

~~~text
idp_api_request_duration_seconds_bucket{
  service="catalog-api",
  route="/v1/services",
  method="GET",
  le="0.5"
}
~~~

Labels must be bounded: service, normalized route, method, status class, region, and workload profile where useful. Do not use raw URLs, user IDs, request IDs, trace IDs, or error text as labels.

### 4.2. Choosing Thresholds from User Expectations

Thresholds should be based on:
- Whether the task is directly interactive or background.
- How long users can tolerate waiting.
- Dependency latency and networking.
- Client timeout/retry behavior.
- Whether incremental progress can be displayed.
- Criticality and optimization cost.

Do not set a threshold solely because the API currently hits it. If baseline p95 is 4 seconds yet developers need feedback within 1 second, put improvements on the roadmap; if an endpoint generates heavy exports taking several minutes, use an async workflow instead of forcing an unrealistic threshold.

## 5. Defining SLIs for Background Jobs and Workflows

Platform jobs often have long, multi-step lifecycles. SLIs must measure the logical job/journey, not individual worker execution runs.

### 5.1. Job Completion SLI

A basic definition:

\[
\text{Job completion SLI} =
\frac{\text{Eligible logical jobs reaching terminal success}}
{\text{Eligible logical jobs due for evaluation}}
\]

A job is good only when its final outcome is verified. For database provisioning, success may require:
- Provider resource in Ready state.
- Valid network/policy bindings.
- Properly distributed secrets/credentials.
- Service catalog synchronized.
- Connection smoke test passing.

### 5.2. Completion Within Deadline SLI

For workflows with deadline \(D\):

\[
\text{On-time completion SLI} =
\frac{\text{Eligible jobs completing before deadline}}
{\text{Eligible jobs eligible for evaluation}}
\]

If a job has not yet reached its deadline, it cannot be counted as good merely because it has not failed yet. If the deadline passed and the job remains Pending, it counts as bad/late by contract. This is why a cohort evaluator or job lifecycle store is needed.

### 5.3. States That Must Be Distinguished

| State | Meaning | Suggested SLI treatment |
|---|---|---|
| ACCEPTED | Valid request received | Not yet completion |
| QUEUED | Waiting for worker/dependency | Track queue age |
| RUNNING | Executing | Track elapsed/step duration |
| WAITING_APPROVAL | Waiting for authorized human | Measure approval wait separately |
| SUCCEEDED | Final outcome verified | Good if before deadline |
| FAILED | Terminal error | Bad |
| TIMED_OUT | Exceeded deadline | Bad |
| CANCELLED | Valid user cancellation | Exclude per rule |
| REJECTED | Policy denied | Policy outcome; classify reason |
| NEEDS_ATTENTION | Partial success or incomplete cleanup/reconcile | Do not count as good |
| UNKNOWN | Insufficient data to determine | SLI evaluator degraded |

Never leave workflows in Pending indefinitely. Enforce timeouts, terminal states, or escalation.

## 6. Separating API Acceptance, Queue Wait, Execution, and Time-to-Ready

For async workflows, measure both the end-to-end experience and each constituent stage.

| Metric | Start point | End point | Meaning |
|---|---|---|---|
| API acceptance latency | Request arrives at gateway | API returns accepted/rejected | API responsiveness |
| Queue wait | Job enqueued | Worker claims | Backlog/scheduling |
| Execution duration | Worker starts | Provider step completes | Processing time |
| Approval wait | Approval requested | Decision recorded | Human dependency |
| Provider duration | Provider call starts | Provider operation ends | External integration |
| Reconciliation duration | Provider reports success | Catalog/state verified | Eventual consistency |
| Time-to-ready | User submits | Resource usable | User outcome |
| Oldest pending age | Workflow still pending | Current timestamp | Deadline breach risk |

Example:

~~~text
Request accepted       09:00:00
Queue enqueued         09:00:00.200
Worker claimed         09:00:18
Provider ready         09:04:10
Secret binding ready   09:04:25
Catalog reconciled     09:04:38
Smoke test passed      09:04:48

API acceptance:        200 ms
Queue wait:            17.8 s
Provider execution:    3m52s
Post-provision checks: 38 s
Time-to-ready:         4m48s
~~~

The API can achieve a 300 ms p95 while time-to-ready is nearly 5 minutes. Reporting only API latency obscures the provisioning experience.

## 7. Queue Depth, Queue Age, and Backlogs

Queue depth is the number of waiting jobs; it does not directly tell you how long users wait. A queue of 1,000 jobs can be fine if workers drain fast; a queue of 20 jobs can be critical if the oldest job has waited 40 minutes against a 15-minute deadline.

Monitor at least:
- Queue depth by job type/priority.
- Oldest queued age.
- p50/p95 queue wait.
- Arrival rate and completion/service rate.
- In-flight jobs.
- Retry count and retry age.
- Dead-letter count.
- Jobs approaching deadline.
- Worker concurrency/capacity.
- Provider throttling/error rates.

### 7.1. Backlog Growth

If arrival rate \(\lambda\) exceeds service rate \(\mu\) over a sustained window, the backlog grows. A simple representation:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

This is an approximation ignoring priorities, retries, cancellations, and multiple worker classes. If queue depth grows while oldest age stays low, it may be a brief burst; if oldest age climbs continuously, the workflow is falling behind.

### 7.2. Queue Alerts Must Be Based on Deadlines

Alert when:
- Oldest age exceeds warning/hard thresholds.
- Jobs are projected to miss deadlines.
- Completion rate stays below arrival rate persistently.
- Queue growth coincides with worker saturation/provider errors.
- Dead-letter counts or retry exhaustion climb.
- A priority class suffers starvation.

Do not page purely because queue depth exceeds a static number without considering workload profiles, service rates, and deadlines.

## 8. SLIs for Scheduled Jobs and Data Freshness

Some platform jobs run on a schedule: policy scans, certificate inventories, cleanups, reconciliations, cost reports, or catalog syncs. They need SLIs based on **expected schedules and deadlines**, not continuous heartbeats.

### 8.1. On-Time Run SLI

\[
\text{On-time run SLI} =
\frac{\text{Scheduled runs completing on time}}
{\text{Scheduled runs eligible for evaluation}}
\]

Define:
- Schedule and timezone.
- Deadline and grace period.
- Validly suspended/cancelled runs.
- Whether retries share the same logical run ID.
- Output freshness/completeness.
- Expected source partitions/tenants.

### 8.2. Freshness SLI

For outputs that must be fresher than threshold \(T\):

\[
\text{Data freshness SLI} =
\frac{\text{Windows with latest valid output age} \leq T}
{\text{Total expected windows}}
\]

A job exiting 0 without updating output or missing a partition can still be bad. Reconcile timestamps, watermarks, expected inputs, and output manifests.

### 8.3. Example Job Schedule Contract

~~~yaml
scheduledJob:
  id: nightly-catalog-reconciliation
  schedule: "0 2 * * *"
  timezone: UTC
  expectedCompletionBy: "04:00"
  gracePeriodMinutes: 15
  requiredSignals:
    - run-start
    - run-complete
    - output-freshness
    - expected-tenant-coverage
  terminalSuccessRequires:
    - all-required-partitions-reconciled
    - catalog-drift-within-policy
~~~

This is a pseudo-schema. Real schedules must account for timezones, daylight saving time, maintenance windows, and mutable run schedules.

## 9. Choosing Fair Denominators and Eligibility

A flawed SLI denominator can create a false sense of reliability.

### 9.1. General Rules

- Each logical request/job is counted once.
- Retry attempts are diagnostic metrics, never creating extra good journeys.
- Requests that have not reached their deadline cannot be counted good prematurely.
- Requests past deadline while still pending must count as bad/late.
- User cancellations are excluded if clearly defined by policy and not abused to hide errors.
- Legitimate policy rejections are tracked separately.
- Platform misconfigurations, identity outages, or policy engine errors blocking valid users must count against the experience.
- Do not exclude provider failures if the provider is a dependency the IDP commits to providing.
- Do not merge staging, production, and preview if their objectives differ.

### 9.2. Reason Taxonomy

| Reason | Example | Classification |
|---|---|---|
| INVALID_INPUT | Missing required field | Client/input outcome |
| POLICY_DENIED | Actor lacks permission per policy | Policy outcome |
| POLICY_ENGINE_UNAVAILABLE | Cannot decide due to engine outage | Platform bad |
| QUOTA_EXCEEDED | Published quota exceeded | Policy/capacity per contract |
| PROVIDER_RATE_LIMITED | Cloud/Git API returned 429 | Dependency failure if within commitment |
| WORKER_TIMEOUT | Job exceeded deadline | Bad |
| USER_CANCELLED | User cancelled prior to execution | Excluded per rule |
| CATALOG_RECONCILE_FAILED | Resource created yet catalog wrong | Bad/needs attention |
| UNKNOWN | Missing terminal evidence | Evaluator/data-quality issue |

Do not leave reason codes as free-form labels; use a bounded, owned, versioned enum.

## 10. SLO Windows, Targets, and Error Budgets

An SLO must specify:
- SLI definition/version.
- Target.
- Rolling or calendar window.
- Eligible population.
- Exclusions.
- Data source and freshness requirements.
- Owner.

Example 99.9% availability SLO over 30 days:
- Allowed bad fraction = \(1 - 0.999 = 0.001\), or 0.1%.
- With 1,000,000 eligible requests, the error budget equals 1,000 bad requests.
- If 2,000 bad events are observed, the objective has exceeded its budget.

\[
\text{Error budget} = (1 - \text{SLO target}) \times \text{eligible events}
\]

For a 99% workflow completion SLO, the allowed bad fraction is 1%; calculate according to each journey's exact target.

### 10.1. Rolling Window or Calendar Window?

| Window | Pros | Considerations |
|---|---|---|
| Rolling 7/28/30 days | Reflects recent reliability continuously | Requires accurate queries/evaluators |
| Calendar month | Easy periodic reporting | Start-of-month resets can mask trends |
| Business hours | Suits workflows with support hours | Requires clear timezone/calendar rules |
| Per-run/per-release | Fits batch/deployments | Does not replace long-term trends |

Do not pick a window just to make a dashboard look tidy. Choose based on impact and decision-making needs.

### 10.2. Do Not Set Arbitrary 100% Targets

100% is usually unrealistic for systems spanning multiple providers and networks. Overly strict targets drive excessive cost; overly loose targets expose users to prolonged outages. Use baselines and user impact to negotiate targets.

## 11. Latency SLOs Differ from p95 Dashboards

A dashboard showing p95 at 400 ms does not mean 95% of requests meet the SLO if:
- The SLO threshold is 300 ms.
- Some timed-out requests failed to record durations.
- The denominators differ.
- The query only includes successful requests.
- The dashboard aggregates routes with different objectives.

Define latency SLIs by the fraction of requests under threshold and show p95/p99 as diagnostic percentiles. Both should share consistent semantics.

### 11.1. Multi-Window Latency

An API may see a 5-minute p95 spike while the rolling SLO still has plenty of budget. There is no need to page on every brief spike. Use symptom alerts for sustained user impact or SLO burn, paired with diagnostic alerts for saturation/dependencies.

### 11.2. Tail Latency and Failed Requests

Do not compute latency only on successful requests. If slow requests time out before histogram observation, the system appears artificially fast. Do the following:
- Record timeout/error durations.
- Track request counts and timeout counts separately.
- Measure completion within deadline.
- Display latency broken down by outcome.
- Check instrumentation behavior when server processes are killed.

## 12. Error Budgets and Burn Rate

Burn rate measures how fast the error budget is being consumed relative to the sustainable rate.

\[
\text{Burn rate} =
\frac{\text{Observed bad-event ratio}}
{1 - \text{SLO target}}
\]

With a 99.9% target and a current bad ratio of 1.44%, the burn rate is 14.4x the allowed rate. If sustained, the budget will exhaust rapidly.

### 12.1. Why Use Multiple Windows?

Short windows react quickly but are noisy. Long windows are steadier but slow to detect issues. Combining a short window and a long window ensures paging occurs only when:
- Budget consumption speed is significant.
- Impact persists long enough.
- The long window confirms it is not merely a fleeting spike.

### 12.2. Illustrative Burn-Rate Bands

| Level | Illustrative burn rate | Response |
|---|---:|---|
| Fast burn | 14.4x | Page, investigate immediately |
| High burn | 6x | Page or urgent escalation depending on tier |
| Moderate burn | 3x | Ticket/working-hours alert |
| Slow burn | Sustained 1x | Review trends and capacity |
| Healthy | Below 1x | Routine monitoring |

These values are examples for specific window/SLO patterns, not universal thresholds. Compute them based on error budget, windows, and your organization's response expectations.

## 13. Designing Alert Conditions for APIs

A good API alert combines symptom and diagnostic signals.

### 13.1. Symptom Alerts

- Availability SLI burn exceeds threshold.
- Sustained latency SLI burn.
- p95/p99 exceeds objective with sufficient traffic samples.
- Rising timeout or 5xx ratios.
- A critical route has no data when traffic/synthetics are expected.
- Rising response correctness/schema failures.

### 13.2. Diagnostic Alerts

- CPU/memory saturation.
- Connection pool exhaustion.
- Thread/worker pool queueing.
- Database/provider latency.
- Dependency timeouts.
- Rate limits/throttling.
- Pod restarts/unschedulable pods.
- Network/DNS/TLS errors.

Diagnostic alerts help locate causes; symptom alerts verify users are impacted. Do not page on every diagnostic alert unless user impact is occurring or imminent.

### 13.3. Example PromQL: API Error Ratio

Assuming a metric counts requests by normalized route and status class:

~~~promql
sum(rate(idp_api_requests_total{
  service="catalog-api",
  environment="production",
  outcome="bad"
}[5m]))
/
clamp_min(
  sum(rate(idp_api_requests_total{
    service="catalog-api",
    environment="production"
  }[5m])),
  0.000001
)
~~~

This gives the bad-request ratio over a 5-minute window. Outcomes must be assigned per contract, not merely by status code. If traffic is zero, the fallback result must not be interpreted as 0% error; verify sample counts/expected traffic and synthetic states separately.

### 13.4. Example PromQL: p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(idp_api_request_duration_seconds_bucket{
      service="catalog-api",
      environment="production"
    }[5m])
  )
)
~~~

The query requires appropriate histogram buckets and sufficient samples. Under low traffic, p95 is unstable; display request counts and use synthetics/canaries or longer windows.

## 14. Alert Conditions for Background Jobs

A job may not generate continuous requests. Alerts must rely on schedules, deadlines, and queue behavior.

### 14.1. Key Signals

| Signal | Meaning | Suggested alert condition |
|---|---|---|
| Queue oldest age | Longest-waiting job | Exceeds warning/hard deadline |
| Queue growth | Backlog expanding | Arrival rate exceeds completion rate persistently |
| Completion ratio | Jobs reaching terminal success | SLO burn exceeds threshold |
| Job duration | Execution time | p95/p99 rises above objective |
| Retry exhaustion | No retries left | Increasing by job type |
| Dead-letter count | Jobs unable to proceed | Any critical job or unusual spike |
| Scheduled run freshness | Latest run/output | Past deadline/grace period |
| Reconciliation lag | Provider and catalog out of sync | Exceeds consistency window |
| In-flight age | Job running too long | Exceeds max execution time |
| Worker availability | Workers claiming jobs | No active workers when queue expected |

### 14.2. Queue Depth Is Not an Independent Page Condition

Examples:
- Queue depth 2,000 during a scheduled import, oldest age 20 seconds, high completion rate: monitor only.
- Queue depth 50, yet oldest age is 25 minutes against a 10-minute deadline: likely a severe outage.
- Queue depth 0 while producers stop sending jobs during expected peak traffic: likely an upstream failure.

Alerts must evaluate queue age, arrival/completion rates, job deadlines, and workload schedules.

### 14.3. PromQL: Oldest Queued Age

Assuming an exporter emits a gauge for the oldest job age:

~~~promql
max by (queue, job_type, environment) (
  idp_queue_oldest_message_age_seconds{
    environment="production"
  }
)
~~~

Do not use arbitrary job IDs or tenant IDs as labels. To inspect a specific job, use authorized workflow UIs/logs.

### 14.4. PromQL: Completion Ratio

Assuming an evaluator records only logical jobs eligible for evaluation:

~~~promql
sum(increase(idp_jobs_evaluated_total{
  job_type="provision-database",
  environment="production",
  outcome="good"
}[30d]))
/
clamp_min(
  sum(increase(idp_jobs_evaluated_total{
    job_type="provision-database",
    environment="production"
  }[30d])),
  1
)
~~~

The metric evaluator must count each logical job once, counting pending jobs past deadline as bad. Do not divide `completed_total` by `started_total` in the same window if many jobs have not yet reached their deadlines; that introduces cohort bias.

## 15. Alerting for Scheduled Jobs and Freshness

For nightly jobs, having no samples before the scheduled run time is not an incident. Alerts should use a scheduler registry as the source of expectations.

Example:
- Run scheduled at 02:00 UTC.
- Deadline 04:00 UTC.
- Grace period 15 minutes.
- After 04:15 without terminal success: fire late/missing alert.
- Run completes yet output watermark is stale or partition missing: fire data freshness/completeness alert.

Do not rely solely on an in-process heartbeat; if the process fails to start, no heartbeat exists either. The scheduler or control-plane registry must provide independent expected run tracking.

### 15.1. Distinguishing Run Failures from Output Failures

| Situation | Run state | Data state |
|---|---|---|
| Job fails to start | Missing run | Stale/missing output |
| Job runs and exits non-zero | Failed | Output may not be updated |
| Job exits 0, missing partition | Succeeded process | Incomplete output |
| Job exits 0, stale output timestamp | Succeeded process | Stale data |
| Job finishes on time, valid output | Success | Fresh/complete |
| Job finishes late yet valid output | Late | Fresh now, timeliness SLI bad |

Measure both execution reliability and output quality.

## 16. Alert Policy: Page, Ticket, Warning, and Informational

Not every SLO breach requires an immediate page.

| Level | When to use | Channel/action |
|---|---|---|
| **Page** | Major user impact, fast budget burn, critical recovery workflow down | Immediate on-call |
| **Urgent ticket** | High burn with workaround or below paging severity | Ticket with SLA deadline |
| **Warning** | Diagnostic trend or approaching threshold | Dashboard/chat notification per policy |
| **Informational** | Expected maintenance, validly skipped job, normal policy rejection | Event/audit, never wake on-call |
| **Unknown/degraded** | Evaluator/query/telemetry lacks sufficient evidence | Route to monitoring path owner |

A page must include:
- Service/journey and environment.
- SLI/SLO and burn rate.
- Sample count, window, and freshness.
- Impact/affected cohort.
- Current owner/on-call.
- Runbook and safe first actions.
- Scoped links to dashboards/logs/traces.
- Dependency/related alert context.

## 17. Multi-Window, Multi-Burn-Rate Alerting

A reference pattern for a 30-day rolling SLO uses two windows per burn-rate threshold.

| Illustrative pattern | Long window | Short window | Purpose |
|---|---|---|---|
| Fast burn | 1 hour | 5 minutes | Detect rapid budget consumption |
| High burn | 6 hours | 30 minutes | Detect prolonged outages |
| Moderate burn | 1 day | 2 hours | Warn on actionable trends |
| Slow burn | 3 days | 6 hours | Monitor long-term budget burn |

An alert can require both long and short windows to cross the same threshold. This reduces paging from brief spikes. Windows and thresholds must be calculated from your SLO target, window length, traffic volume, and response expectations.

### 17.1. Do Not Copy Burn-Rate Rules Without Checking Traffic

Under low traffic, a single failed request can produce a massive error ratio while affecting only one user. You can:
- Enforce a minimum event count.
- Combine with synthetic checks.
- Use absolute failure counts for critical workflows.
- Use longer windows.
- Classify alerts by tier and user impact.

Conversely, do not ignore low-traffic services if every single request is critical, such as credential revocation or emergency rollback.

### 17.2. Burn Rate Does Not Replace Diagnostic Alerts

Burn rate tells you the budget is draining fast; it does not tell you whether the policy engine, provider, or queue worker is at fault. Use labels/links and correlated findings to aid triage, without cramming every root cause into one giant alert.

## 18. Example SLO Contract for an IDP

A service can register multiple SLOs per workload profile.

~~~yaml
# Pseudoconfiguration; requires validator and evaluator enforcement.
slos:
  - id: catalog-search-availability
    owner: developer-platform
    sli:
      type: request-success-ratio
      metric: idp_api_requests_total
      goodOutcome: valid-success
      eligiblePopulation: valid-authorized-requests
    target: 99.9
    window: 30d
    alertPolicy: slo-fast-burn-v1

  - id: provision-database-on-time
    owner: resource-provisioning
    sli:
      type: logical-job-completion-within-deadline
      metric: idp_jobs_evaluated_total
      goodOutcome: ready-and-catalog-reconciled
      deadlineSeconds: 900
    target: 99.0
    window: 30d
    alertPolicy: async-workflow-burn-v1

  - id: nightly-catalog-reconciliation
    owner: service-catalog
    sli:
      type: scheduled-run-on-time-and-complete
      deadline: "04:00 UTC"
      gracePeriodMinutes: 15
    target: 99.5
    window: 90d
    alertPolicy: scheduled-job-late-v1
~~~

The schema above is illustrative. Production definitions require targets with explicit units/precision, window semantics, eligibility, exclusions, missing-data behavior, sources, versions, and owners. Avoid storing targets as unvalidated strings or overloading one metric with multiple semantics.

## 19. Alert Rule and Routing Contract

An alert rule needs metadata for routing and runbooks to work.

~~~yaml
# Illustrative alert payload.
alert:
  id: idp.provision-db.slo-fast-burn
  severity: page
  ownerTeam: team-resource-provisioning
  serviceId: idp-resource-provisioner
  environment: production
  sloRef: slo://idp/provision-database-on-time
  condition:
    burnRateAbove: 14.4
    longWindow: 1h
    shortWindow: 5m
    requireBothWindows: true
    minimumEvaluatedJobs: 20
  annotations:
    summary: Database provisioning SLO is burning fast
    runbook: runbook://idp/provisioning/slo-burn
    action: Check queue age, provider throttling and reconciliation
  routing:
    primary: oncall://resource-provisioning
    fallback: oncall://developer-platform
~~~

This is pseudoconfiguration. The alert engine must validate owner, policy, SLO reference, and runbook before enabling. If the owner resolver fails, the alert must route to fallback and emit a metadata-quality finding.

### 19.1. Routing by Failure Domain

- API gateway/authentication → API/identity owner.
- Workflow queue/worker → workflow owner.
- Cloud/Git/Kubernetes provider integration → integration owner.
- Catalog reconciliation → catalog owner.
- SLO evaluator/alert engine → reliability/observability platform.
- Business SLI definition/source → service/domain owner.

An alert may have secondary recipients, yet needs one primary owner accountable for coordination.

## 20. Dashboards for SLIs/SLOs

A useful dashboard should display:
- Current SLI and target.
- Rolling window and sample count.
- Error budget remaining and burn rate.
- Availability/error ratio.
- Latency histogram, p50/p95/p99.
- Queue depth, oldest age, arrival/completion rate.
- In-flight jobs and deadline breaches.
- Job success/failure/retry/dead-letter counts.
- Scheduled run status and output freshness.
- Dependency latency/throttling.
- Evaluator/query freshness.
- Owner, on-call, and runbook.

### 20.1. Separating Overview and Diagnostic Views

Overview answers "are developers completing their work?". Diagnostic views answer "which step is failing?". Do not cram every metric onto one page. Support drill-down from SLO → journey → step → dependency → authorized logs/traces.

### 20.2. Displaying No-Data Semantically

If the evaluator has no samples:
- Display UNKNOWN/NO DATA.
- Record the last evaluation timestamp.
- Check expected workload and traffic.
- Never display 100% good just because the denominator is 0.
- Alert separately if the evaluator or telemetry path goes stale.

## 21. Runbooks When SLOs or Alerts Breach

A good runbook guides on-call engineers to evidence and safe actions.

### 21.1. API SLO Burn

1. Verify service, route, environment, cohort, and sample count.
2. Check freshness of metrics/evaluator.
3. Classify 4xx, 429, 5xx, timeouts, and correctness failures.
4. Check dependency latency/errors and deployment markers.
5. Check saturation, connection pools, and rate limits.
6. Determine blast radius and user impact.
7. Execute approved mitigation: rollback, failover, traffic shaping, or disable feature.
8. Verify SLI recovery across a verification window.
9. Record budget impact and follow-ups.

### 21.2. Background Workflow SLO Burn

1. Check oldest pending age and jobs nearing deadline.
2. Separate queue wait, execution, approval, provider, and reconciliation.
3. Check arrival rate, worker capacity, and retry storms.
4. Check provider throttling/quotas.
5. Inspect dead-letter queues and partial resource states.
6. Halt unsafe retries or reduce concurrency if the provider is overloaded.
7. Reconcile before replaying to avoid duplicate resources.
8. Prioritize critical jobs per policy.
9. Verify terminal outcomes and queue age post-recovery.

### 21.3. Do Not Autoscale Solely Because Queue Depth Grows

If a provider rate limit is the bottleneck, increasing worker concurrency triggers even more 429s and prolongs recovery. Pick actions based on the limiting dependency: scale workers when worker capacity is the bottleneck; reduce concurrency/backoff during provider throttling; fix catalog sync when reconciliation stalls.

## 22. Testing SLIs, SLOs, and Alert Rules

Alert rules must be tested like code. Test firing, pending, resolving, no-data, and owner routing.

| Test case | Data/scenario | Expected outcome |
|---|---|---|
| API success baseline | Valid requests return good outcomes | Good events |
| API 5xx spike | Server errors rise | Error SLI bad, burn alert |
| API 4xx invalid input | Bad input | Separate user/input outcome |
| Identity outage | Valid users get 401/403 | Platform bad |
| Valid policy deny | Actor lacks permission | Policy outcome, not masked as generic success |
| API timeout | Request fails to complete | Bad/timeout count |
| Latency threshold | Request exceeds T | Latency SLI bad |
| No traffic | No requests yet synthetics healthy | No-data/low-traffic, not auto 100% |
| Query/evaluator outage | SLI data stops updating | UNKNOWN and monitoring alert |
| Job success | Logical job finishes on time | One good outcome |
| Job retry | Multiple attempts for one job | One logical journey |
| Job pending past deadline | No terminal success | Bad/late |
| User cancellation | Cancelled per rule | Excluded and audited |
| Provider 429 | Dependency throttle | Dependency reason, journey impact |
| Queue depth burst | Depth rises while age stays low | Do not page on depth alone |
| Queue oldest age breach | Oldest job passes deadline | Workflow alert |
| Scheduled job late | Not completed past grace period | Late/missing alert |
| Job exits 0, stale output | Process succeeds, data old | Freshness SLI bad |
| Duplicate event | Event replayed | Deduped, no double-count |
| Owner resolver failure | Catalog missing on-call | Fallback routing |
| Short burn-rate spike | Short window breaches, long does not | No page per multi-window policy |
| Sustained burn | Both windows breach | Alert fires |
| Alert recovery | SLI recovers steadily | Resolves after verification |
| Low sample count | One failed request on low traffic | Minimum sample/synthetic policy applied |
| Histogram aggregation | Multiple replicas | Global percentile from bucket sum |
| Deadline evaluator drift | Job cohort evaluated at wrong time | Contract test fails |

### 22.1. Unit and Rule Tests

- Test status/reason → good/bad/excluded mapping.
- Test eligibility and cohort deadlines.
- Test retry/idempotency and duplicate events.
- Test PromQL/recording rules with fixtures.
- Test multi-window alert firing/resolution.
- Test no-data and stale evaluator handling.
- Test owner routing/fallback/runbook links.

### 22.2. End-to-End Fault Injection

In staging:
- Induce provider latency and 429s.
- Stop workers while the queue receives jobs.
- Trigger dead-lettering and retry exhaustion.
- Slow down catalog reconciliation.
- Force policy engine timeouts.
- Push a batch past its deadline.
- Emit duplicate/out-of-order workflow events.
- Stop the SLO evaluator.
- Make the metrics backend stale.
- Recover dependencies and verify queue drains without a retry storm.

Do not inject faults in production without scope, approvals, abort conditions, and blast-radius controls.

## 23. SLO Ownership and Governance

| Activity | Primary owner | Collaborating roles |
|---|---|---|
| Define API SLI | API/service owner | Platform reliability |
| Define job outcome | Workflow/domain owner | Provider integration |
| Set SLO targets | Service owner/product stakeholders | Platform/SRE |
| Instrumentation and metric schema | Platform provides standard; service team emits semantics | Observability |
| SLI evaluator/recording rules | Reliability/observability platform | Service owner |
| Business alert rules | Journey/service owner | On-call |
| Alert engine/routing | Observability platform | Catalog owner |
| Runbooks | Alert owner | Dependency owner |
| Error budget reviews | Service owner | Engineering leadership |
| Exception/exclusion approvals | SLO governance owner | Security/data owner where relevant |
| SLO versioning | SLI owner | Platform tooling |

The Platform Team can provide the framework and validator, but does not define good outcomes for business workflows alone. Service owners are accountable for semantics, denominators, and actions when budgets burn.

### 23.1. SLO Review Cadence

- Continuously monitor burn rates and critical alerts.
- Review SLIs/SLOs on an operational cadence (e.g., monthly).
- Review after major incidents or contract changes.
- Audit exclusions and data quality.
- Compare targets against baselines and developer feedback.
- Version target updates with effective dates; never rewrite history silently.

### 23.2. Do Not Use SLOs as a Leaderboard

SLOs drive reliability decisions and trade-offs. A low-traffic service, a batch job, and a public API have different populations and impacts. Comparing raw percentages invites gaming by excluding hard requests or setting low targets. Evaluations require context and user impact.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only HTTP 202 responses | Hung workflows still count as success | Completion SLI |
| Undefined denominator | SLI shifts depending on query | Eligibility contract |
| Counting retries as multiple jobs | Skewed good/bad ratio | Logical job ID |
| Not counting pending jobs as bad past deadline | Artificially clean SLI | Cohort/deadline evaluator |
| Excluding all 4xx | Masks platform auth/config bugs | Reason taxonomy |
| Treating all 429s as expected | Masks capacity/rate-limit failures | Quota contract |
| Using only average latency | Masks tail latency | Histograms/percentiles |
| Averaging per-pod p95 | Inaccurate global percentile | Aggregate histogram buckets |
| Alerting only on queue depth | False positives/negatives | Oldest age + rates + deadlines |
| Paging on every failed job | Alert fatigue | SLO burn and systemic impact |
| Measuring only successful latency | Timeouts/slow requests excluded | Completion and timeout SLIs |
| Paging scheduled jobs lacking continuous heartbeats | Out-of-schedule alerts | Schedule-aware expectations |
| Unmonitored SLO evaluator | Stale SLIs stay green | Evaluator freshness SLI |
| Empty vectors turning into 100% | No data falsely shown healthy | UNKNOWN/no-data semantics |
| Copying burn rates ignoring traffic | Noisy alerts on low volume | Minimum samples/synthetics |
| Excluding provider failures | Masks end-to-end experience | Journey SLI + attribution |
| Missing owner/runbook | Alerts lead to no action | Catalog validation |
| Unversioned target changes | Broken historical reporting | Versioned SLO contracts |
| Exhausted budget with no policy | Unclear feature/reliability priority | Error budget policy |
| Alerting causes instead of symptoms | Many alerts with unclear impact | Symptom + diagnostic layers |

## 25. SLI/SLO and Alert Policy Release Checklist

Before enabling SLOs for a platform API or job, confirm:

1. **User outcome:** Which developer-needed result does the SLI measure?
2. **Scope:** Service, route, job type, environment, region, and workload profile?
3. **Eligibility:** Numerator/denominator, exclusions, and policy outcomes?
4. **Correctness:** Is response/job success semantically verified?
5. **Latency:** API response, queue wait, execution, approval, reconciliation, and time-to-ready?
6. **Deadlines:** Which jobs have deadlines, grace periods, and terminal states?
7. **Retries:** Logical requests, attempts, idempotency, and duplicate handling?
8. **Freshness:** Are events, ingest, evaluator, and query data fresh enough?
9. **Histograms:** Appropriate buckets, sample counts, and accurate aggregation?
10. **SLOs:** Target, window, owner, version, and error budget?
11. **Alerts:** Page/ticket/warning, burn rate, multi-window, and minimum samples?
12. **No data:** Are UNKNOWN, NOT_EXPECTED, zero, and absent distinguished?
13. **Queues:** Oldest age, arrival/completion rates, backlog, and worker capacity?
14. **Scheduled jobs:** Schedule/timezone/deadline and output completeness?
15. **Routing:** Primary owner, fallback, runbook, and escalation?
16. **Dashboards:** SLIs, targets, burn, latency, queues, freshness, and dependencies?
17. **Testing:** Rule tests, fault injection, firing/resolution, and no-data?
18. **Governance:** Review cadence, exclusions, exceptions, and change history?

### Hands-On Exercise: Setting SLOs for Service Provisioning and Catalog APIs

An IDP serves 40 development teams. Core operations include:
- GET service catalog and template search.
- POST create service, returning 202 and running a workflow.
- Provisioning PostgreSQL and message queues.
- Deploying services to staging/production.
- Cleaning up preview environments.
- Nightly catalog reconciliation at 02:00 UTC.

Over a month, the catalog API shows a 350 ms p95 yet some requests time out. The provisioning API returns 202 in 100 ms, while 4% of jobs wait over 15 minutes; provider 429s spike for two days. Nightly reconciliation exits 0 yet one region fails to update. Queue depth spikes 5x during a planned onboarding batch while oldest age remains low.

Design:

**A — SLI inventory:** Define availability/latency for catalog API, request acceptance, provisioning completion, deploy completion, cleanup, and nightly reconciliation.

**B — Eligibility:** Classify success, 4xx, 403 policy deny, policy outage, 429, timeout, user cancel, retry, duplicate, and pending past deadline.

**C — SLO:** Select targets/windows, deadlines, error budgets, and owners for each critical workflow; explain trade-offs.

**D — Instrumentation:** Propose bounded metrics, histogram buckets, logical job IDs, attempts, queue age, provider latency, and output freshness.

**E — PromQL:** Write queries for API error ratio, p95 latency, job completion ratio, oldest queue age, and burn rate; handle no-data semantically.

**F — Alerting:** Design pages/tickets/warnings with multi-window burn, minimum samples, queue deadlines, provider throttling, and scheduled job freshness.

**G — Dashboard/runbook:** Present SLIs, SLOs, budgets, queues, latency, retries, dependencies, owners, and first actions.

**H — Validation:** Create at least fifteen tests covering API 5xx, 4xx, timeouts, low traffic, job retries, pending deadlines, duplicates, provider 429s, queue bursts, late scheduled runs, stale outputs, evaluator outages, burn firing/resolution, and owner fallback.

Deliverables should include an SLI catalog, SLO YAML, metric/event contract, PromQL examples, alert policy, routing matrix, dashboard outline, runbooks, and a test matrix. Success is achieved when the platform team can answer **whether APIs respond correctly, whether workflows finish on time, how much error budget remains, where root causes lie, and who needs to act**.

**SLIs, SLOs, and alerts only hold value when they reflect true developer outcomes and drive concrete actions.** For APIs, measure response correctness, availability, and latency; for platform jobs, measure logical completion, queue wait, deadlines, retries, and reconciliation. When denominators are clear, error budgets have owners, burn-rate alerts are tested, and no-data is treated honestly, an IDP can prioritize reliability using evidence instead of reacting to isolated component numbers.
