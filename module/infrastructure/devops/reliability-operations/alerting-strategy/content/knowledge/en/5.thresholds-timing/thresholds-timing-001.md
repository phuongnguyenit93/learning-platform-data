# Choosing Thresholds Based on Real Impact and Response Capability

An alert threshold is the boundary at which the operations team needs to change how they respond. A number like 85% CPU, a 2% error rate, or a 10-minute queue age only makes sense when you know what will happen if it is crossed, which users are affected, how much time remains to mitigate, and what the on-call team can do. If thresholds are set purely out of habit or copied from another service, alerts may arrive too early and create noise, or too late to prevent an incident.

In the `DEVOPS_ALERTING_STRATEGY` module, choosing thresholds must be tied to service health, SLOs, and the level of user impact. Thresholds need to reflect both the degree of degradation and response capability: detection time, time to notify the right person, time to execute mitigation, and time remaining before service commitments are severely breached.

## 1. A Threshold Is an Operational Decision

A metric describes state; a threshold turns that state into a decision. Before choosing a value, answer the following:

1. **What needs to be protected?** Which user journey, SLI, SLO, data, or technical limit?
2. **When does the condition become unacceptable?** What level of degradation causes significant impact or threatens commitments?
3. **How much time is left to act?** How long is it from detection until impact becomes severe?
4. **Who can handle it?** Does the on-call team have the right access, tools, runbooks, and mitigation capability?
5. **What action needs to happen?** Acknowledge, investigate, scale, shift traffic, roll back, disable a feature, or page a dependent team?

A good threshold provides enough time for the responsible person to act before impact exceeds acceptable levels. A threshold must be sensitive enough for early detection, while also having sufficiently reliable evidence to avoid paging for fluctuations that do not require intervention.

Three levels should be distinguished:

- **Observation threshold:** a signal indicating a trend that needs monitoring or planning.
- **Warning/ticket threshold:** a level that requires creating a ticket, notifying, or requesting investigation within a defined timeframe.
- **Critical/page threshold:** a condition requiring immediate on-call intervention because users, SLOs, or data are at significant risk.

These levels can be based on the same metric, while triggering different actions and reaching different recipients.

## 2. Start from Impact and Service Commitments

Thresholds should derive from the consequences if the condition continues to worsen. Define the blast radius across these dimensions:

- **Severity:** is a secondary operation slow, or is a core function unusable?
- **Scope:** one instance, one endpoint, one region, or all users?
- **Duration:** does the impact last only a few seconds, or long enough to break a user journey?
- **Volume:** how many requests, transactions, or users are affected?
- **Irreversibility:** is there a risk of data loss, duplicate transactions, or corrupted state?

A single error on a non-critical operation may be appropriate for a ticket. A rapidly rising payment failure rate or corrupted order data may require an urgent response, even when total traffic is still small. Similarly, an outage in a single region may require a page if that region serves a large user group and traffic cannot be shifted.

### Connection to SLIs and SLOs

SLIs measure actual quality, while SLOs define quality targets over a time window. Alert thresholds should be based on the gap between the current SLI and the target, along with the rate of degradation.

For example, a service with a 99.9% availability SLO over 30 days allows an error rate of 0.1% within that window. If the current error rate is 0.2%, that does not automatically mean a page is needed. What matters is how long this rate persists, how much traffic there is, how many users are affected, and how fast the error budget is being consumed.

Error budgets help turn long-term targets into operational decisions. When the budget is consumed quickly, the team needs to prioritize reliability, potentially pausing risky releases or focusing on resolving the root cause of errors.

### Burn Rate as a Basis for SLO Thresholds

Burn rate is the rate of error budget consumption relative to the rate allowed by the SLO:

`burn rate = observed error rate / SLO-allowed error rate`

With a 99.9% SLO, the allowed error rate is 0.1%. If the observed error rate is 1.44%, the burn rate is 14.4x. If this rate persists, the error budget will be exhausted much faster than planned.

A common implementation is combining long and short windows to avoid alerting on a brief spike alone. For example, a fast-burn alert might require the burn rate to exceed 14.4x over both a 1-hour window and a 5-minute window. For a 30-day SLO, this corresponds to roughly 2% of the error budget consumed in one hour. This is a reference example; thresholds must be tuned according to the service's SLO window, criticality, and response capability.

## 3. Work Backward from the Time Needed to Mitigate

Response capability is part of the threshold decision. A signal may not cause immediate impact yet, but if the rate of degradation is faster than the time the on-call team needs to respond, the threshold must trigger earlier.

This can be analyzed as a time chain:

`T_total = T_detect + T_notify + T_acknowledge + T_mitigate`

Where:

- `T_detect`: time from when the issue starts until the rule detects it.
- `T_notify`: time for the notification to reach the right person or on-call system.
- `T_acknowledge`: time for the on-call responder to acknowledge and begin handling it.
- `T_mitigate`: time to execute a mitigation measure until it takes effect.

If a queue will miss its deadline in 12 minutes, but the on-call team needs 5 minutes to receive the notification and 10 minutes to scale up workers, alerting at minute 11 is too late. You need earlier detection, autoscaling, load shedding/rate limiting, or another way to shorten mitigation time.

A useful principle:

`required early warning lead time >= response time + safety margin`

The safety margin depends on load uncertainty, notification delay, change rollout time, and the risk of the action. Do not assume every incident is handled in the average time; look at high percentiles of acknowledgement and mitigation times.

### Distinguishing Detection Thresholds from Actionable Thresholds

You can have multiple thresholds on the same metric:

- When queue age exceeds 2 minutes, create a ticket to inspect the trend.
- When queue age exceeds 5 minutes and continues rising, notify the operations team.
- When queue age approaches the 10-minute deadline, page the on-call responder or trigger automated mitigation.

These numbers are illustrative. If the system has a 10-minute completion commitment, the page threshold must account for the remaining time needed for workers to drain the backlog. An alert that only fires after the deadline is already breached may be useful for SLO reporting, but it is not enough to prevent subsequent breaches.

## 4. Choosing Thresholds by Signal Type

Do not apply a single percentage or pending duration to every metric. Each signal has different units, fluctuation patterns, and relationships to impact.

| Signal | How to choose thresholds | Impact to consider |
|---|---|---|
| Error rate | Based on SLO, burn rate, minimum sample count, and evaluation window | Failed requests or transactions |
| Latency | Based on time targets and percentiles at the true user boundary | Users waiting or timing out |
| Queue age | Based on completion deadline and backlog processing time | Delayed jobs, stale data, or late confirmations |
| Disk capacity | Based on remaining capacity, growth rate, and expansion time | Write failures, service outage |
| CPU / saturation | Combine utilization, throttling, latency, queue, and scaling headroom | Insufficient serving capacity |
| Dependency availability | Based on how strongly user journeys depend on it and fallback capability | Disrupted business workflows |

### Error Rate and Burn Rate

A high error rate over very few requests may not represent the entire service. You should look at the ratio, absolute error count, request volume, and business error classification together. For services with SLOs, burn rate helps alert when the error budget is being consumed faster than permitted.

An illustrative Prometheus rule for fast burn on checkout with a 99.9% SLO:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            (
              sum(rate(http_requests_total{
                service="checkout", outcome="bad"
              }[5m]))
              /
              clamp_min(sum(rate(http_requests_total{
                service="checkout", outcome=~"good|bad"
              }[5m])), 0.000001)
            ) / 0.001 > 14.4
          )
          and
          (
            (
              sum(rate(http_requests_total{
                service="checkout", outcome="bad"
              }[1h]))
              /
              clamp_min(sum(rate(http_requests_total{
                service="checkout", outcome=~"good|bad"
              }[1h])), 0.000001)
            ) / 0.001 > 14.4
          )
        for: 2m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Checkout is burning error budget very quickly"
          description: "Burn rate exceeded 14.4x over both the 5m and 1h windows."
```

The metric and labels are examples. The denominator `0.001` represents the allowed error rate for a 99.9% SLO. The expression must be tested against real data and your good/bad event classification conventions. When no data is present, the expression may return no time series; separate alerts are needed for scrape failures or missing telemetry. Do not use `clamp` to conclude a service is healthy when data is missing.

### Latency

Latency thresholds need to align with user-acceptable wait times and agreed SLOs. If an SLO requires 99% of requests to complete within 500 ms, alerts should observe a distribution matching that SLI definition—for example, the percentage of requests exceeding 500 ms or the chosen percentile. Looking only at averages can miss the slow tail.

Thresholds must be placed at the right boundary. If you measure an internal service handler while users wait on a gateway and downstream dependencies, that value does not represent the end-to-end journey. For asynchronous tasks, measure from when the job is accepted until the result is ready.

### Queue Age and Deadlines

Queue depth tells you how many jobs are waiting, whereas queue age tells you how long the oldest job has been waiting. If the system has a deadline, queue age is usually tied more directly to impact. Alert thresholds need to leave enough time to drain the backlog before jobs breach their deadline.

For example, if the completion commitment is 15 minutes and the p95 processing time per job is 4 minutes, the operations team needs to account for wait time, retries, and backlog growth rate. A 12-minute threshold may already be too late; you need to detect rising queue age earlier and also watch job arrival versus completion rates.

### Disk and Time Remaining Until Full

Percentage utilization alone is not enough to determine urgency. A large volume at 90% may still have plenty of absolute space; a small volume at 70% can fill up in minutes if write rates spike.

You can estimate time remaining:

`time_to_full = available space / space growth rate`

If a volume has 20 GB left and grows by 2 GB per hour, estimated time to full is roughly 10 hours, assuming the growth rate stays constant. A ticket threshold can trigger when time remaining falls below the time needed to expand; a page triggers when time remaining falls below emergency mitigation time plus a safety margin.

Forecasts are only reliable when the growth rate is relatively stable. You must account for batch jobs, retention, compaction, log rotation, and backup schedules; do not extrapolate a short segment of data across every load regime.

### CPU, Memory, and Saturation

90% CPU does not automatically mean an incident. If autoscaling still has headroom and SLIs are met, observation alone may be enough. However, if CPU throttling rises, request latency breaches the SLO, queue age climbs, and replicas have hit scaling limits, that threshold indicates serving capacity is threatened.

For memory, distinguish reclaimable cache usage from memory pressure leading to OOM kills or paging. For connection pools, check connection wait time and timed-out requests, not just the percentage of the pool in use.

## 5. Tiering Thresholds and Response Levels

A single metric often needs multiple tiers so the operations team has time to prepare and respond according to the level of impact.

| Response level | Purpose | Sample channel and timeframe |
|---|---|---|
| Observe | Track trends; no immediate on-call action needed | Dashboard or report |
| Ticket / Warning | Requires investigation or planning during business hours | Ticket with an owner and SLA/due date |
| Page / Critical | Impact is occurring or about to cross an unacceptable limit | On-call, fast acknowledgement and immediate response |
| Automated mitigation | Proven, safe automated action is available | Policy-driven scaling, failover, or load shedding |

The tier names and timeframes are illustrative conventions. Each organization must agree on severity definitions, acknowledgement times, and escalation policies. Avoid creating many levels where recipients cannot tell how the expected actions differ.

Observe and Ticket thresholds help catch early trends like shrinking disk space or growing backlogs. Page is reserved for conditions carrying major impact risk that need immediate intervention. Automated mitigation suits actions with clear scope, safety guards, resource limits, and rollback mechanisms.

Do not lower severity just because the on-call rotation is understaffed or lacks a runbook. If actual impact is severe, improve on-call schedules, access permissions, automation, and fallbacks to match the risk. Response capability shapes threshold design and routing, not the severity of harm users experience.

## 6. Setting Thresholds Around Team Capability and Limits

A page threshold is only useful when it notifies the right person and that person can act. During design, verify:

- Are the owning team and dependent teams clearly identified?
- Are there an on-call schedule and backup escalation path?
- Does the on-call responder have access to dashboards, logs, traces, deployment systems, and mitigation tools?
- Does the runbook state first steps, rollback conditions, and escalation points?
- How long does it take for mitigation to take effect?
- Are there safety limits for autoscaling, failover, or rate limiting?

If actual response time is long, early warning thresholds must leave enough lead time. You can shorten response time by automating repetitive tasks, preparing runbooks, streamlining escalation paths, or adding predictive alerts. Measure actual response times from real incidents and drills rather than relying on assumptions.

### Automated Mitigation Capability

An automated action can reduce response time—for example, scaling up workers when queue age increases. However, automation needs guardrails to avoid making things worse:

- Cap maximum replica count and scaling velocity.
- Verify downstream dependencies have sufficient capacity before increasing load.
- Enforce cooldowns to prevent continuous scale-up/scale-down oscillation.
- Define stop or rollback conditions when health checks fail.
- Log actions and outcomes so the on-call responder can inspect them.

If scaling up workers increases load on an already overloaded database, automation can amplify the incident. Runbooks must state the conditions under which scaling must not occur and how to verify the action is effective.

## 7. Avoiding Noisy Thresholds and Thresholds That Never Fire

A threshold can be too sensitive, generating repeated pages during normal fluctuations. Conversely, a threshold that is too high or a pending duration that is too long may never fire before users are already impacted.

Evaluate:

- Firing frequency under normal operating conditions.
- Number of alerts confirmed as actionable.
- Real incidents that went undetected.
- Time from when impact began until the alert fired.
- Percentage of alerts closed with no action taken.
- Whether the alert flaps around the threshold.

Use short and long windows suited to the goal. Short windows catch severe ongoing conditions; long windows confirm the trend is not transient noise. For recovery conditions, use hysteresis or a separate recovery threshold to avoid continuous firing/resolved flapping.

Do not stack too many AND conditions to reduce false positives if doing so causes real incidents to be missed. Test scenarios where a signal is lost, a dependency stops emitting metrics, or one region fails while the global aggregate still looks normal.

## 8. Process for Choosing and Tuning Thresholds

You can apply the following process for each new alert:

1. **Identify the commitment to protect:** user behavior, SLI, SLO, deadline, or technical limit.
2. **Quantify impact:** blast radius, number of users/transactions, duration, and potential data loss.
3. **Select signals:** prefer measurements close to user impact; add diagnostic signals where needed.
4. **Analyze baseline data:** inspect load cycles, distributions, denominators, seasonality, and missing-data cases.
5. **Calculate lead time:** estimate detection, notification, acknowledgement, and mitigation times; add a safety margin.
6. **Choose response levels:** dashboard, ticket, page, or automated action.
7. **Write the runbook and routing:** define the owner, backup path, first steps, and escalation criteria.
8. **Test:** use normal data, boundary data, synthetic incidents, low traffic, and telemetry loss.
9. **Monitor and tune:** evaluate false positives, false negatives, detection delay, and actionability after rollout.

A threshold should be reviewed whenever the SLO changes, traffic grows significantly, architecture shifts to asynchronous processing, a new dependency is added, or on-call/mitigation times change. Document the rationale behind the threshold and its owner so future reviews have a baseline for comparison.

## 9. Example Impact-Based Threshold Specification

Suppose a payment processing service has a commitment that valid transactions are confirmed within 2 minutes. The operations team has measured that paging the on-call responder typically takes under 1 minute, acknowledgement takes about 3 minutes, and mitigation takes another 4 minutes to take effect. Expected total response time is about 8 minutes, excluding safety margin.

A threshold design could look like this:

| Signal | Observe / Ticket | Page | Action |
|---|---|---|---|
| Failed transaction rate | Unusual increase over a long window; moderate error budget burn | High burn rate over both short and long windows | Inspect payment provider, roll back recent change, or enable fallback |
| Queue age | Rising steadily with enough time left before deadline | Approaching deadline after subtracting processing time | Inspect workers, backlog, dependencies, and scaling limits |
| Provider latency | Above baseline without impacting the SLI yet | Pushes payment SLI past target or causes clear spike in timeouts | Switch to fallback route if supported |
| Disk / storage | Forecasted few hours left before full | Time remaining below expansion time plus safety margin | Expand capacity or shed write load per runbook |

This table is not a universal threshold template. Real values must come from SLOs, historical data, and measured response times. If the team cannot complete mitigation before the deadline, you must shorten response time through automation or redesign the processing path.

## 10. Reviewing Thresholds as Part of Continuous Operations

Thresholds are not set-and-forget configuration. After every incident, compare the timestamp when the metric crossed the threshold, when the alert fired, when the on-call responder acknowledged, when mitigation took effect, and when the SLI recovered.

If the alert arrived too late, inspect the evaluation window, pending duration, lead time, and whether the signal reflects impact early enough. If the alert fires too often, review the baseline, denominator, scope, severity level, and recovery conditions. If the responder receives the notification without an actionable step, fix the runbook, permissions, or system design.

A good review does not just ask "what is the right threshold number?"—it also asks "does the team have enough time and capability to act after the threshold is crossed?" When thresholds are anchored to real impact, error budgets, deadlines, and response capacity, alerts arrive in time to protect users and focus operational attention where it matters most.
