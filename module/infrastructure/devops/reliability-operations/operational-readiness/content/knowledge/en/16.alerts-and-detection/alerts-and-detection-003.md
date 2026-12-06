# Choosing Appropriate Thresholds, Evaluation Windows, and Recovery Conditions

A useful alert must detect in time when a service is causing impact or approaching safety limits, while also letting on-call engineers know when conditions have recovered. If thresholds are too sensitive, the system emits brief alerts that on-call gradually ignores. If thresholds are too loose or evaluation windows too long, incidents drag on before detection. If the recovery condition is identical to the firing condition, an alert can continuously toggle on and off as a metric fluctuates around the boundary.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, alert design is part of observability, incident detection, and operational on-call handoff. This lesson explains how to select signals reflecting user impact, derive thresholds from SLIs/SLOs and service capacity, pick suitable evaluation windows, use hold durations and hysteresis to prevent flapping, design clear recovery conditions, and validate the entire alert lifecycle ahead of an Operational Readiness Review (ORR).

## 1. What operational questions must an alert answer?

An alert rule is not merely comparing a metric against a number. It is an operational decision: which signal indicates action is required, who must respond, within what timeframe, and when the issue can be considered resolved.

For every alert, answer:

- **What impact is occurring?** Are users unable to complete journeys, is latency breaching an SLO, is data delayed, or are resources running out?
- **Which signal proves it?** An SLI, error budget burn, queue age, saturation, dependency errors, or a safety invariant?
- **What is the threshold grounded in?** An SLO, baseline, capacity test, contract, or technical limit?
- **Over what timeframe is it measured?** Does a spike lasting a few seconds justify a page, or must it persist for several minutes?
- **What response level is required?** Page on-call immediately, open a ticket, notify a channel, or only log?
- **When does the alert recover?** How long must the metric stay below threshold, and must functional recovery also be verified?
- **What must the recipient do?** Are a runbook, dashboard, and owner ready?

Good alerts tie directly to actionable symptoms or risks. Cause metrics like high CPU help with investigation, but if CPU rises while users are still served normally, a page is not always warranted. Conversely, checkout failure rates can climb even when CPU is low; alerts should prioritize that impact signal.

### 1.1. Distinguishing metrics, SLIs, SLOs, and alerts

| Concept | Meaning | Example |
|---|---|---|
| Metric | A measurement of the system or activity. | CPU utilization, request count, latency histogram. |
| SLI | An indicator measuring the service quality users receive. | Ratio of valid requests succeeding, checkout API latency. |
| SLO | The quality target to meet over an evaluation window. | 99.9% of checkout requests succeed over 30 days. |
| Error budget | The permissible share of errors under the SLO within the window. | For a 99.9% SLO, the error budget is 0.1% of eligible events. |
| Alert | A rule detecting a condition requiring action. | Error budget burn exceeding thresholds across multiple evaluation windows. |
| Recovery condition | A rule determining when conditions have stabilized. | Burn rate stays below the recovery threshold continuously for 10 minutes. |

A technical metric can serve as an alert signal, but not every metric should be treated as an SLI. An SLI must reflect how users perceive quality and define eligible events, success criteria, latency bounds, exclusions, and measurement points.

## 2. Choose the signal before choosing the threshold

Thresholds are meaningful only when the underlying signal is measured accurately. Before choosing `> 80%` or `p95 > 500 ms`, confirm that the metric reflects the right service, route, tenant, region, and user journey.

### 2.1. Prioritize user-impact signals

Common signal groups:

| Group | Examples | When to alert |
|---|---|---|
| Availability / success | Request success ratio, completed transactions. | Critical journeys fail beyond target. |
| Latency | p95/p99, timeouts, workflow completion time. | Users wait longer than the SLO or business deadline. |
| Traffic | Request rate, throughput, transaction count. | Abnormal load or unexpected drop to zero traffic. |
| Errors | 5xx responses, exceptions, failed jobs, payment failures. | Error ratio or absolute error count causes impact. |
| Saturation | Queue age, pending connections, disk headroom. | Capacity nears exhaustion or backlogs threaten SLOs. |
| Freshness / consistency | Consumer lag, replication lag, stale data. | Data exceeds freshness objectives or invariants break. |
| Security / safety | Unauthorized access, key disabled, backup deletion. | Action or state requires immediate response per policy. |

### 2.2. Select the right scope and denominator

An error ratio needs a proper denominator. Computing 5xx across all requests lets health checks or internal endpoints dilute failures on critical journeys. Measuring a single low-traffic route lets one failed request push the ratio to 100%.

Explicitly document:

- Service, route, operation, and environment.
- Which requests/events enter the denominator.
- Which error types count as failures.
- Whether synthetic checks, health checks, or internal clients are excluded.
- Whether tenants/tiers/regions are separated.
- Minimum sample size required before using a ratio.
- How zero traffic or missing metrics are handled.

Avoid creating unbounded-cardinality labels such as user ID, request ID, or raw URL. Use controlled route templates, service, region, priority class, or tenant tier.

### 2.3. Do not rely on ratios alone at low traffic

A 100% error ratio from a single request in a 5-minute window can emit a false page if a service received only one request. Pair ratio conditions with minimum error counts or minimum traffic thresholds. However, for critical journeys, even a single failure may warrant an alert if it signals broken core functionality or an unsafe transaction.

For instance, a rule might require both conditions:

- Error ratio exceeds the threshold over the evaluation window.
- Eligible request count or absolute error count exceeds a minimum floor.

For low-traffic services, synthetic probes or periodic transaction checks provide complementary signals. Do not simply stretch the window to hours to stabilize ratios if doing so delays detection too much.

## 3. Derive thresholds from SLOs and baselines

Alert thresholds should come from service objectives, historical data, load testing, and safety limits. A popular rule of thumb found online cannot replace knowledge of your workload and the consequences of crossing a boundary.

### 3.1. Absolute thresholds

Absolute thresholds compare a metric against a fixed number, for example:

- Free disk space below 15%.
- Queue age over 5 minutes.
- p95 latency above 800 ms.
- Pending connection pool requests over 20.

This type is easy to understand and fits clear physical or contractual limits. However, it may perform poorly when load varies seasonally, capacity differs across instances, or baseline metrics fluctuate widely.

### 3.2. Rate or ratio thresholds

Ratio thresholds measure error ratios, utilization, cache miss rates, or quota consumption. Check the denominator, window duration, and minimum sample count.

For example:

\[
Error\ ratio = \frac{Failed\ eligible\ requests}{All\ eligible\ requests}
\]

If a success SLO is 99.9%, the maximum target error ratio is 0.1% across the SLO window. You should not simply set an alert at `error ratio > 0.1%` on every short window without considering noise and error budget burn.

### 3.3. Dynamic baseline thresholds

Dynamic thresholds can use time-of-day/day-of-week baselines, seasonal patterns, rolling averages, or statistical models to detect anomalies. For example, request rates often spike at 12:00 and 20:00; a static threshold might emit unnecessary alerts.

When using dynamic thresholds, document:

- Which historical period the baseline is learned from and whether it is representative.
- How seasonality, holidays, campaigns, or legitimate traffic shifts are handled.
- Deviation margins and hold durations before alerting.
- How to prevent the baseline from learning a prolonged incident as normal.
- How false positives and false negatives are evaluated.
- Fallback behavior when historical data is insufficient or the model is unavailable.

Dynamic thresholds are not automatically superior to static thresholds. For hard safety limits like disk exhaustion, queue maximums, or key expiration, an absolute threshold remains essential. You can pair anomaly detection to catch unusual shifts with hard thresholds to guard physical limits.

### 3.4. Capacity-test-derived thresholds

Capacity tests reveal at what concurrency latency begins climbing steeply, where connection pools saturate, or what arrival rate exceeds queue drain capacity. Place alerts early enough to allow time to scale, shed load, or reroute traffic before hitting hard limits.

For example, if load testing shows a database connection pool starts timing out at 90% of max active connections, place a warning lower so the team has time to respond. Real thresholds must account for replica counts, other workloads sharing the database, and burst/failover scenarios.

### 3.5. Method selection table

| Signal | Appropriate threshold basis | Notes |
|---|---|---|
| Error ratio / availability | SLO and error budget burn. | Use eligible events and guard low traffic. |
| Latency | SLO percentiles or business deadlines. | Histograms need suitable bucket boundaries; p99 needs enough samples. |
| Disk / storage | Hard limit, growth rate, and time-to-full. | Alert early on growth rate; do not wait for disk full. |
| Queue age | Freshness/task deadline. | Age usually reflects impact better than depth alone. |
| CPU / memory | Capacity tests, saturation, and headroom. | Combine multiple signals; do not page on transient CPU spikes. |
| Dependency quota | Contractual quota and consumption rate. | Estimate time until quota exhaustion. |
| Certificate expiry | Time required for renewal and rollout. | Use tiered warning/page milestones; assign owners. |
| Replication lag | Freshness objective and recovery tolerance. | Use sequence/offset if timestamps are unreliable. |

## 4. Evaluation windows and hold durations

An evaluation window is the time range of data over which an alert condition is computed. Hold duration (or `for`) is how long the condition must remain continuously true before transitioning to firing. These two concepts are related but distinct.

### 4.1. Short and long windows

- **Short window:** reacts quickly to spikes, suited for sudden incidents but prone to noise.
- **Long window:** smooths fluctuations, suited for sustained trends but slower to detect.
- **Multi-window:** combines short and long windows to confirm both recent impact and a sufficiently serious trend.

For example, error ratio can be evaluated over 5 minutes to catch rapid shifts and 1 hour to confirm sustained impact. An alert can require both windows to breach before firing. Specific combinations depend on traffic, SLOs, and response capacity.

### 4.2. Evaluation interval and scrape interval

In metric systems, scrape interval is the data collection cadence; evaluation interval is how often rules run. If scrapes run every 60 seconds while an alert tries to detect a 20-second spike, the system may miss samples. Evaluating far more frequently than data arrives burns query compute without adding precision.

Choose these intervals based on:

- How fast the signal changes.
- Metric collection and ingestion delay.
- Query cost and cardinality.
- Time needed for on-call to take action.
- Severity of delayed detection.

### 4.3. `for` / hold duration

Hold duration prevents paging on brief spikes. For instance, `for: 5m` requires the condition to stay true continuously for 5 minutes before firing. If a metric oscillates and repeatedly resets the condition, the alert might never fire despite recurring trouble. Therefore, do not increase hold duration solely to suppress alert counts.

For hard safety limits, hold duration can be short or zero if crossing the threshold poses immediate danger. For saturation that may self-recover, choose enough time to separate spikes from sustained strain. For SLO burn rates, multiple windows can replace a long `for` duration.

### 4.4. Calculating detection delay

Time from incident start to alert firing includes:

\[
Detection\ delay \approx Data\ collection\ delay + Evaluation\ delay + Hold\ duration + Notification\ delay
\]

This is an estimation model. Measure end-to-end time from initial breach to on-call page delivery in practice. If detection delay exceeds what users can tolerate or violates recovery objectives, adjust windows or detection mechanisms.

## 5. Using error budget burn rate for SLO alerting

For success-ratio SLOs, the error budget is the allowed failure share in the evaluation window. Burn rate describes how fast the error budget is consumed relative to a uniform burn across the entire SLO window.

### 5.1. Formulas

If the success SLO is \(S\), the error allowance is:

\[
E = 1 - S
\]

Given an observed error ratio \(e\), the burn rate is:

\[
Burn\ rate = \frac{e}{E}
\]

For example, a 99.9% SLO has an error allowance of 0.1% (0.001). If the error ratio over an evaluation window is 1.44%, the burn rate is 14.4 times the sustainable budget consumption rate.

High burn rate does not just indicate a large error ratio; it tells you how rapidly the error budget will be depleted if the condition persists.

### 5.2. Budget consumption example

Suppose an SLO is measured over 30 days (720 hours) and burn rate holds steady at 14.4. In one hour, the share of error budget consumed is approximately:

\[
14.4 \times \frac{1}{720} = 2\%
\]

This explains why a high burn rate in a short window can justify an immediate page even when the monthly cumulative error ratio still looks small. These illustrative numbers assume a 30-day SLO; different SLO windows yield different consumption shares.

### 5.3. Multi-window, multi-burn-rate alerts

A common pattern pairs a long window and a short window:

- The long window proves the issue is sustained enough to cause material impact.
- The short window confirms the issue is still occurring right now.
- Both must exceed the burn-rate threshold before firing.

Reference examples for a 30-day SLO:

| Level | Long window | Short window | Illustrative burn rate | Meaning |
|---|---:|---:|---:|---|
| Fast burn | 1 hour | 5 minutes | 14.4x | Consumes ~2% of budget in 1 hour if sustained. |
| Sustained burn | 6 hours | 30 minutes | 6x | Consumes ~5% of budget in 6 hours if sustained. |
| Slow burn | 24 hours | 2 hours | 3x | Consumes ~10% of budget in 24 hours if sustained. |

These are reference points, not mandatory thresholds. Tune for severity, actionable response options, traffic, and error budget policies. For critical journeys, you may still need direct alerts when an invariant breaks even before burn rates accumulate enough samples.

### 5.4. Error-budget alerts vs. absolute-error alerts

An API might see 10 errors in 5 minutes on tiny traffic, producing a huge error ratio. Another API might see 1,000 errors during a 100x traffic surge while staying within its SLO. Evaluate ratio, absolute count, user impact, and business criticality together.

Do not force burn-rate alerting onto every alert type. Full disks, expiring certificates, or deleted backups require dedicated rules because they are not request-success SLIs.

## 6. Choosing windows by signal type

No single evaluation window works for every metric. Windows must match signal dynamics and required reaction time.

| Signal | Common windows to consider | Rationale |
|---|---|---|
| API error ratio | 5 minutes and 1 hour; optionally 6 hours. | Catches spikes and confirms sustained burn. |
| API latency percentile | 5–15 minutes plus longer SLO window. | Balances sensitivity and sample volume. |
| CPU saturation | 5–10 minutes paired with queue/latency. | Avoids paging on brief spikes; catches sustained strain. |
| Memory / OOM risk | 5 minutes, growth rate, and time-to-limit forecast. | OOM can hit quickly during leaks or bursts. |
| Disk capacity | 5–15 minutes and rate of change. | Needed to project time-to-full. |
| Queue age | 1–5 minutes or tied to task deadline. | Aged messages quickly breach freshness. |
| Consumer lag | 5–15 minutes with slope and oldest event age. | Brief lag may self-heal; rising trends demand action. |
| Certificate expiry | Multi-stage milestones in days/hours. | Renewal, approval, and rollout take longer than standard metric windows. |
| Backup freshness | Tied to backup schedule and RPO. | A single missed run can breach recovery objectives. |
| Security events | Near real-time by severity. | Certain behaviors demand immediate response without waiting on long windows. |

These intervals are indicative only. A transaction queue with a 30-second SLA cannot use a 15-minute window to detect impact; an overnight batch job may need longer windows and deadline-based alerting.

## 7. Designing recovery conditions and hysteresis

Firing conditions determine when an alert begins. Recovery conditions determine when stability is restored. Using the exact same threshold for both directions causes alerts to repeatedly open and close (flapping) when metrics oscillate around the line.

### 7.1. Hysteresis

Hysteresis creates a gap between the firing threshold and the recovery threshold.

Example:

- Fire when queue age exceeds 300 seconds continuously for 3 minutes.
- Recover only when queue age stays below 120 seconds continuously for 10 minutes.

The gap between 300 and 120 seconds prevents state flips just because a metric dips briefly to 299 seconds and climbs back up. A longer recovery period verifies the backlog has genuinely drained.

### 7.2. Recovery hold-down

Recovery hold-down requires the metric to stay inside the safe zone long enough before transitioning the alert to resolved. This duration should reflect recurrence risk and signal latency.

For instance, pending connections in a pool might drop for 30 seconds after a batch finishes and then saturate again. Resolving immediately sends on-call a resolved notice followed quickly by another firing page. A 5–10 minute confirmation window may fit better, grounded in data and impact.

### 7.3. Directional recovery thresholds

For lower-is-worse metrics like free disk space, fire when free space drops below 10% and recover when free space stays above 18% for 10 minutes. For higher-is-worse metrics like latency, fire above 800 ms and recover below 600 ms over a stabilization period.

For SLO burn rates, recovery can require both short and long windows to drop below the recovery threshold. Do not resolve simply because the short window dipped if the long window still shows rapid budget burn.

### 7.4. Recovery must consider functionality

Metrics can recover before users can actually use the service again. Examples:

- CPU drops, yet requests still fail because connection pools have not recovered.
- API success climbs, yet queues still hold aged unprocessed transactions.
- Primary database is up, yet replica lag still exceeds freshness targets.
- A new certificate is installed, yet some clients still rely on old trust stores.
- A backup job turns green, yet the prior failed backup has not been replaced.

For critical alerts, recovery should pair technical metrics with synthetic checks, queue drain, data invariants, or owner confirmation. An alert may resolve once technical criteria pass while the incident stays open until business recovery tasks complete.

## 8. Preventing alert flapping and noise

Flapping happens when an alert toggles repeatedly between firing and resolved due to noisy signals, delayed data, or unstable rules. Flapping floods on-call with notifications and obscures new incidents.

Mitigations:

- Use appropriate evaluation windows and hold durations.
- Apply hysteresis between firing and recovery thresholds.
- Use moving averages or percentiles when signals experience brief spikes.
- Pair ratio conditions with minimum sample counts.
- Avoid per-replica alerting when issues belong at the service level; retain instance-level alerts only for meaningful local failures.
- Use grouping, deduplication, and inhibition to eliminate duplicate pages from one incident.
- Handle missing data explicitly rather than defaulting missing values to zero.
- Check scrape/ingest lag and clock skew.
- Never auto-adjust thresholds using baselines skewed by ongoing incidents.

### 8.1. Grouping and deduplication

Multiple replicas often emit the same symptom when a shared dependency fails. Alertmanager or an equivalent router can group by service, cluster, region, or incident key. Retain enough context for on-call to see blast radius without sending hundreds of identical pages.

### 8.2. Inhibition and dependency alerts

When a major database outage breaks multiple APIs simultaneously, prioritize the root database or dependency alert and suppress duplicate downstream symptom pages. However, inhibition must never hide distinct user impact or mask independent incidents. Document dependency relationships, timeouts, and conditions for lifting inhibition.

### 8.3. Maintenance and silencing

Silences apply to planned maintenance or controlled investigations. Every silence needs an owner, reason, scope, expiration time, and linked change/incident. Never create indefinite silences just to turn dashboards green. Security or data integrity alerts may follow stricter rules than ordinary performance alerts.

## 9. Behavior when metric data is missing

No data does not mean zero or a healthy system. Metrics can disappear due to a dead exporter, failed scrapes, network partitions, label changes, or zero incoming traffic.

For every alert, define:

- When no samples arrive, does the rule transition to `No Data`, retain its prior state, or treat it as an error?
- Is there a dead-man's switch or heartbeat to detect if the metric pipeline stops?
- Do low-traffic services experience normal zero-data intervals?
- How long can data be missing before an alert fires?
- Is an alternate telemetry source or synthetic probe available?
- When the metrics backend fails, who gets notified and via what fallback channel?

For example, a request rate of zero at night may be normal for a batch service, yet a critical warning for a 24/7 API. Combine service schedules, expected traffic profiles, and heartbeats.

## 10. Example alert rule designs

The examples below illustrate how to express rules and metrics. Exact syntax depends on Prometheus, Alertmanager, or your observability platform.

### 10.1. SLI-based error ratio

Assume `http_requests_total` has `service`, `route`, and `status` labels. A 5-minute error ratio can be computed as:

```promql
sum(rate(http_requests_total{
  service="checkout",
  route="/checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  route="/checkout"
}[5m]))
```

In production, explicitly define which statuses count as failures, exclude health checks properly, and guard against division by zero. Rules can pair error ratio with request volume or use SLO burn-rate queries.

### 10.2. Latency percentile

From a histogram metric, p95 can be computed as:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      route="/checkout"
    }[5m])
  )
)
```

Thresholds must come from latency SLOs or business deadlines. Ensure histogram buckets have adequate resolution around the threshold; otherwise, quantile interpolation loses accuracy.

### 10.3. Alert rule with hold duration

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: Checkout error ratio exceeds threshold
          runbook_url: https://runbooks.example.invalid/checkout-errors
```

The `2%` example illustrates syntax only. Real thresholds must derive from SLOs, traffic, and multi-window burn rates. This alert also needs an explicit recovery policy if the platform supports separate resolve thresholds/hold durations.

### 10.4. Firing and recovery with hysteresis

Queue age example:

```yaml
queue_age_alert:
  firing:
    threshold_seconds: 300
    evaluation_window: 3m
    hold_duration: 2m
  recovery:
    threshold_seconds: 120
    hold_duration: 10m
  action:
    severity: warning
    owner: order-processing-oncall
```

This rule illustrates separating firing and recovery thresholds. If a tool lacks native separate recovery thresholds, use a state machine, composite alert, or controlled automation to achieve hysteresis. Do not deploy custom resolve logic without audits and tests.

### 10.5. Disk alerting by time-to-full

Alerting solely when free disk falls below a percentage may fail when usage grows rapidly. Estimate time remaining:

\[
Time\ to\ full \approx \frac{Available\ capacity}{Observed\ consumption\ rate}
\]

If 100 GB remain and consumption grows at 10 GB/hour, time-to-full is roughly 10 hours. Apply smoothing and handle negative/fluctuating rates; alert when remaining time falls below the lead time needed to expand storage or perform safe cleanup.

## 11. Classifying severity and action

Thresholds alone do not dictate severity. Severity depends on impact, scope, urgency, and whether remediation can finish before an SLO breach.

| Reference severity | Condition | Action |
|---|---|---|
| Page / Critical | Major ongoing impact, fast SLO burn, data integrity or security risk requiring immediate action. | Page on-call, open incident, and follow runbook. |
| Warning | Rising risk without severe impact yet, or sufficient lead time to handle. | Notify owner, create task/ticket, or handle during shift. |
| Info | Observed event, state change, or informational trend. | Log to dashboard/logs; do not page. |

Severity must map to clear recipients and expected response times. A warning without an owner or follow-up process is easily forgotten. A page without a concrete action breeds alert fatigue.

## 12. Step-by-step workflow for tuning a new alert

### Step 1: Identify journey and impact

Document the service, route/workflow, affected users, and failed outcome. Prefer symptoms reflecting direct user impact whenever possible.

### Step 2: Define the metric/SLI

Specify numerator, denominator, units, scope, exclusions, aggregation, and missing-data handling. Verify sufficient sample volume and continuous observability.

### Step 3: Gather baselines

Review normal data across days/weeks, peak hours, releases, batches, failovers, and seasonality. Use load/capacity tests to pinpoint where degradation starts.

### Step 4: Link to SLOs and error budgets

For SLO-backed SLIs, compute error allowance and burn rates. Determine what consumption pace warrants a page, warning, or watch.

### Step 5: Choose evaluation windows

Select short/long windows matching signal velocity, traffic, and detection objectives. Verify collection/evaluation intervals have sufficient resolution.

### Step 6: Choose hold duration

Define how long conditions must persist to filter insignificant spikes while keeping detection delay within target.

### Step 7: Choose recovery conditions

Set a distinct recovery threshold where hysteresis is needed; add recovery hold-down and functional checks for critical alerts.

### Step 8: Set severity, owner, and routing

Define recipients, channels, support hours, escalation, and runbooks. Group shared-cause alerts without hiding independent symptoms.

### Step 9: Test the rule

Replay historical data or inject test metrics to measure false positives, false negatives, detection delay, recovery delay, and flapping. Test missing data and low traffic too.

### Step 10: Review and calibrate

In production, review firing counts, actionable rates, response times, ignored alerts, and missed incidents. Threshold changes require an owner, rationale, and audit trail.

## 13. Testing alerts and recovery

You cannot validate an alert merely by reading YAML or seeing the rule on a dashboard. Prove the full path from metric to notification and back to resolved state.

Scenarios to test:

- Metric exceeds firing threshold for less than hold duration: alert does not page unexpectedly.
- Metric stays above threshold long enough: alert fires on schedule.
- Metric oscillates around firing threshold: no excessive flapping.
- Metric drops below recovery threshold: alert resolves only after recovery hold-down.
- Long window remains in breach even as short window recovers: alert does not resolve prematurely if policy forbids.
- Low traffic or zero denominator: rule handles safely.
- Missing metric or failed scrape: `No Data`/dead-man behavior works properly.
- Broken notification route or unavailable receiver: fallback/escalation engages.
- Silence/maintenance expires: alert resumes working.
- Grouped/inhibited alerts: independent impact information is preserved.

### 13.1. Alert quality metrics

Track:

- Precision/actionable rate: share of alerts requiring real action.
- False positive rate: alerts not reflecting an actionable problem.
- False negatives: real incidents without an appropriate alert.
- Detection delay: time from breach onset to on-call notification.
- Recovery delay: time from system stabilization to alert resolution.
- Flap count: repeated firing/resolved transitions within a single event.
- Acknowledgement/response time and escalation rate.
- Count of alerts missing owners/runbooks or lacking actions.

Do not optimize by blindly cutting alert counts. The goal is accurate, timely, actionable detection.

## 14. Evidence required for ORR dossiers

| Category | Evidence | What reviewers verify |
|---|---|---|
| SLI definition | Formulas, scope, numerator/denominator, exclusions. | Metrics accurately reflect user journeys. |
| SLO/error budget | SLO targets, windows, burn-rate policy. | Alert thresholds are grounded in service goals. |
| Threshold rationale | Baselines, capacity tests, contracts, hard limits. | Values were not picked arbitrarily. |
| Window design | Scrape/evaluation intervals, short/long windows, hold duration. | Detection delay matches operational risk. |
| Recovery policy | Recovery thresholds, hysteresis, hold-down, functional checks. | Alerts do not resolve prematurely or flap. |
| Missing data | `No Data`, heartbeats, and dead-man behavior. | Telemetry outages are not mistaken for healthy states. |
| Severity/routing | Severity, owners, receivers, escalations, runbooks. | Alerts reach people who can act. |
| Test evidence | Replay/injection tests, notification tests, recovery tests. | Rules work across both firing and resolved paths. |
| Alert quality | Actionable rate, false positives, detection/recovery delays. | Alerts maintain quality and undergo calibration. |
| Change governance | Rule owners, versions, approvals, review dates. | Thresholds are managed as production configuration. |

Evidence should capture timestamps, environments, rule versions, dashboard/query references, testers, and limitations. Never place credentials or sensitive data in alert annotations.

### 14.1. Sample alert specification

```yaml
alert:
  id: ALT-CHECKOUT-ERROR-01
  name: CheckoutFastBurn
  service: checkout
  symptom: checkout_success_sli_degradation
  sli:
    numerator: eligible_failed_requests
    denominator: eligible_requests
    slo_success: 0.999
    window: 30d
  trigger:
    type: multi_window_burn_rate
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    hold_duration: 1m
  recovery:
    burn_rate_threshold: 2
    hold_duration: 10m
    require_synthetic_check: true
  severity: page
  owner: checkout-oncall
  runbook: runbooks/checkout-fast-burn
  missing_data: alert_on_telemetry_gap
  reviewed_at: "2026-12-01"
```

This is an illustrative template, not a complete rule for every system. You must define burn-rate calculation across both windows, low-traffic handling, query sources, grouping, routing, and synthetic check verification. Illustrative recovery thresholds must be tuned to SLO policies and alerting tools.

## 15. Maintaining and recalibrating alerts

Thresholds grow stale as traffic, architecture, SLOs, capacity, or dependencies evolve. Every alert needs an owner and a review cadence.

Triggers for re-review:

- Changes to SLOs, user journeys, or eligible-event definitions.
- Shifts in traffic patterns, tenant mix, or seasonality.
- Scaling replicas, connection pools, queues, or storage.
- Changes to dependencies, quotas, timeouts, or retry policies.
- Changes to metric instrumentation, labels, histogram buckets, or scrape intervals.
- Frequent false positives, flapping, or missed incidents.
- Changes to on-call ownership, severity policies, or runbooks.
- Gaps surfaced by incidents, postmortems, or game days.

Threshold edits must be reviewed like production config changes: documented rationale, owner, versioning, proper approval, testing, and rollback capability. Never relax thresholds just to lower page counts without assessing late-detection risk.

## 16. Acceptance criteria for thresholds, windows, and recovery

| ID | Acceptance criterion | Evidence |
|---|---|---|
| ALERT-SLI-01 | Critical alerts tie to clear symptoms/SLIs and scopes. | SLI definitions, queries, and route/operation mappings. |
| ALERT-THR-02 | Thresholds derive from SLOs, baselines, capacity tests, or hard limits. | Threshold rationale and supporting data. |
| ALERT-WIN-03 | Evaluation windows, scrape/evaluation intervals, and hold durations meet detection objectives. | Rule configs and detection delay measurements. |
| ALERT-BURN-04 | SLO alerts follow an appropriate error budget/burn-rate policy. | SLO math, multi-window queries, and tests. |
| ALERT-REC-05 | Recovery conditions have suitable hysteresis/hold-down and avoid premature resolve. | Recovery tests and alert state history. |
| ALERT-DATA-06 | Low traffic, zero denominators, and missing data have defined behavior. | `No Data`/dead-man tests. |
| ALERT-ROUTE-07 | Severity, owners, notification routes, and escalation work. | Notification tests, receiver acknowledgements, and runbooks. |
| ALERT-QUAL-08 | False positives, flapping, and actionable rates are reviewed. | Alert quality reports or game day results. |
| ALERT-GOV-09 | Rules have owners, versions, approvals, and review schedules. | Repository/change records and ownership metadata. |
| ALERT-ORR-10 | On-call can verify firing, recovery, and follow-up actions. | Runbook exercises and ORR evidence register. |

Thresholds, windows, and recovery durations must be tailored to each service's SLOs and characteristics. Do not treat example numbers in this article as universal standards. Criteria pass only when rules are tested against realistic data and routing in an appropriate environment.

## 17. Common mistakes

**Picking thresholds from popular numbers.** An 80% CPU or 1% error ratio threshold means nothing without linking to SLOs, baselines, and capacity. Document the rationale.

**Using windows that are too short.** Tiny spikes create endless pages. Evaluate hold durations, multi-window conditions, and impact.

**Using windows that are too long.** Detection arrives later than recovery objectives. Measure detection delay and adjust.

**Using long `for` durations to mask flapping.** Conditions keep resetting and alerts never fire. Fix the root oscillation, add hysteresis, or improve the signal.

**Resolving as soon as metrics dip below firing threshold.** The system may not yet be stable. Use recovery thresholds and hold-down periods.

**Ignoring low traffic.** One failed request yields a 100% error ratio. Pair with minimum samples or synthetic checks based on criticality.

**Treating `No Data` as zero.** Telemetry pipelines can die while dashboards look error-free. Define missing-data behavior and heartbeats.

**Alerting only on CPU.** CPU misses many bottlenecks. Combine latency, queues, connection pools, dependencies, and SLOs.

**Alerts missing owners/runbooks.** Recipients do not know how to respond. Attach routing and remediation instructions.

**Indefinite silences.** Alerts remain hidden long after maintenance ends. Require owners, reasons, and expirations.

**Testing only firing, never recovery.** Alerts may fail to resolve or flap uncontrollably. Test both state transitions and notifications.

## 18. Pre-ORR practical checklist

- [ ] Every critical alert maps to a clear symptom, journey, and owner.
- [ ] SLIs clearly define numerator, denominator, scope, exclusions, and missing-data behavior.
- [ ] Thresholds have rationale from SLOs/error budgets, baselines, capacity tests, or hard limits.
- [ ] Low traffic and minimum sample floors are handled properly.
- [ ] Scrape intervals, evaluation intervals, and windows offer adequate resolution.
- [ ] Hold durations balance noise reduction against detection delay.
- [ ] SLO alerts use burn rates/multi-windows where appropriate.
- [ ] Recovery thresholds and hold-downs include hysteresis to prevent flapping.
- [ ] Critical alerts incorporate functional/synthetic checks or business invariants when appropriate.
- [ ] `No Data`, heartbeats, and telemetry pipeline failures have explicit behavior.
- [ ] Severity, routing, escalation, owners, and runbooks are verified.
- [ ] Grouping/inhibition does not obscure independent impact.
- [ ] Silences carry owners, scopes, reasons, and expirations.
- [ ] Firing, recovery, flapping, low traffic, missing data, and notification routes have been tested.
- [ ] Actionable rate, false positives, detection delay, and recovery delay are tracked.
- [ ] Rules have versions, approvals, review dates, and change history.
- [ ] Evidence records environment, query/rule version, timestamps, results, and limitations.

An alerting system is ready when thresholds reflect actual service risk, evaluation windows catch issues early enough, recovery conditions confirm steady stability, and notifications reach people empowered to act. Validate rules across both firing and recovery transitions, monitor alert quality in operations, and recalibrate whenever SLOs, traffic, or architecture evolve.
