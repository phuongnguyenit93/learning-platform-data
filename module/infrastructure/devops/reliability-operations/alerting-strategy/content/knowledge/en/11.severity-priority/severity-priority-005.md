# Handling Proactive Degradation Alerts Before Users Are Affected

Not every operationally valuable alert appears after users encounter errors. A rapidly growing queue, nearly exhausted disk space, or a near-saturated connection pool can warn of an impending incident while success rate and latency still remain within SLO. If operations waits until users can no longer complete tasks before reacting, the team may have already lost most of the time needed for remediation.

These signals are **proactive degradation alerts** (leading indicators): they indicate a service is steadily losing headroom or risks running out of capacity before an estimable point in time. They must be taken seriously, yet the response level and channel must be based on remaining time, forecast confidence, recoverability, and consequences of inaction. An early warning often fits a ticket or monitoring channel; if the risk could impact users before the team can handle it on schedule, the response level must be raised.

## Learning Objectives

After this lesson, learners can:

- Identify leading indicators of degradation before SLIs or user experience worsen.
- Distinguish proactive alerts from symptom alerts and active-impact incidents.
- Evaluate severity, urgency, and priority based on current impact, potential risk, and remaining time.
- Design thresholds, sustained duration conditions, and confirmation criteria for early warnings.
- Choose appropriate notification channels, owners, and escalation conditions.
- Avoid excessive paging when a signal reflects only a brief fluctuation or a metric weakly tied to serving capacity.

## 1. What Is a Proactive Alert?

A proactive alert detects a condition approaching an operational limit even though the service currently meets user requests. It focuses on **the impending risk of losing serving capacity**, rather than merely reflecting errors that have already occurred.

Examples:

- A disk partition has 12% space left, and data growth rate indicates it could fill in roughly one hour.
- The order-processing queue grows steadily, and the oldest wait time is approaching the business deadline.
- Connection pool utilization stays at 85% over an extended period while p95 latency remains inside SLO.
- Workers process slower than incoming work rate, growing the backlog even though no tasks are overdue yet.
- Available memory declines steadily after every load wave, signaling OOM risk if the trend continues.

A good proactive alert pinpoints **what is losing headroom, the rate of degradation, estimated time to limit, and the required action**. Simply saying "CPU high" or "memory high" is rarely enough to determine risk or response level.

## 2. Distinguishing Three Alert Tiers

| Type | What Is Detected | Example | Primary Response |
|---|---|---|---|
| Proactive alert (leading indicator) | Capacity or safety margin is shrinking, but SLIs still pass | Disk may fill in 60 minutes; queue age rising | Investigate, add capacity, or remediate before impact hits |
| Symptom alert | Experience metrics or SLIs have breached thresholds | p95 latency exceeds target; request error ratio rising | Verify impact and mitigate immediately per severity |
| Incident / impact alert | Users or critical functionality are already affected | Mass payment failures; API unavailable | Activate incident process and coordinate urgently |

All three tiers can coexist. Proactive alerts do not replace symptom alerts, because forecasts can be wrong or sudden bugs can bypass gradual degradation. Conversely, symptom alerts do not replace proactive alerts, because certain resource limits are predictable well before users feel them.

## 3. Severity, Urgency, and Priority Without Current Impact

Do not assign levels solely based on whether users are currently affected. Consider both the potential consequences of inaction and how close that moment is.

- **Severity:** scale and consequences of actual or potential impact. A single dependency capable of halting all payment transactions can carry high potential severity even with zero failed requests right now.
- **Urgency:** how much time remains before action is needed to prevent impact. A disk forecast to fill in 20 minutes has higher urgency than one forecast to fill in 20 days.
- **Priority:** processing order determined by the organization from severity, urgency, scope, remediation feasibility, and competing work.

A proactive alert can have high potential severity but low urgency if days remain to address it. Another can have moderate severity yet high urgency because the limit will be hit before the shift ends. Labels like P1/P2/P3 or SEV1/SEV2 do not share universal meanings across organizations; use your published internal matrix.

### 3.1. Reference Decision Matrix

| Condition | Potential Severity | Urgency | Suggested Handling |
|---|---|---|---|
| Headroom declining slowly, ample time and simple remediation | Low to medium | Low | Ticket with owner and due date |
| Steady upward trend, may hit threshold within days | Medium | Medium | Notify owning team, schedule remediation |
| May hit limit within hours, requires multi-team coordination | High | High | Send to team's active channel or call owner during operating hours; set clear deadline |
| Could cause outage before the next scheduled response | High | Very high | Page on-call team and treat as imminent incident risk |
| SLIs already degraded or users beginning to feel impact | Per actual impact | Per tolerance window | Follow corresponding symptom/incident workflow |

This matrix is a starting point. Organizations must define who gets paged, response times per tier, and incident-opening criteria.

## 4. Assessing Risk Using Headroom and Time-to-Impact

A single current value is insufficient to evaluate a proactive alert. Examine both the distance to the limit and the rate of change.

**Headroom** is the remaining capacity before hitting a defined limit. For example, if a filesystem is 100 GB and 15 GB remain free, headroom is 15 GB or 15% of total capacity.

**Time-to-impact** is the estimated time before a limit is reached or an SLI risks degrading, based on the current rate of change. Given free space `A` and average consumption rate `r` bytes/second, a simple estimate is:

\[
\text{Time-to-full} \approx \frac{A}{r}
\]

For example, a filesystem has 18 GB left and grows by 300 MB per hour. If this rate holds steady, time to full is roughly 60 hours. If the growth rate jumps to 2 GB per hour, only about 9 hours remain.

This is an extrapolation, not a guarantee. Rates can shift by time of day, batch jobs, retention cycles, campaigns, or user behavior. When forecasting, state the data window, confidence, and assumptions; avoid presenting time-to-impact as a certainty.

### 4.1. Comparing Remaining Time Against Response Time

A practical rule is to compare expected time-to-limit against the total time required to receive the alert, verify, approve, and remediate:

\[
\text{Safety margin} = \text{Time-to-impact} - \text{Response time}
\]

If the safety margin is large, the team can handle it on schedule. If the margin is small or negative, raise the response level. Response time must include notification and escalation delays, not just the time to run a fix command.

Example: a queue is forecast to breach its limit in 90 minutes; the team needs 30 minutes to verify and 45 minutes to scale worker capacity. Safety margin is only 15 minutes. Even though users are not yet impacted, this likely requires handling within the current shift.

## 5. Selecting Meaningful Leading Indicators

Good leading indicators have a clear tie to a serving limit or an SLI. Not every steadily rising metric deserves an alert.

| Signal | Potential Risk Forecasted | Metrics to Cross-Reference |
|---|---|---|
| Decreasing available disk | Write failures, log or database outage | Data growth rate, absolute capacity, time-to-full |
| Rising queue depth/age | Delayed or overdue tasks | Enqueue/dequeue rate, processing time, age of oldest item |
| Connection pool near capacity | Requests queueing or timing out | Active connections, wait time, DB latency, timeout rate |
| Decreasing available memory | OOM kills or increased GC pauses | Working set, growth rate, restarts, GC pauses |
| Sustained high worker utilization | Inability to absorb traffic bursts | Throughput, backlog growth, processing time, spare capacity |
| Certificate nearing expiration | TLS handshakes fail upon expiry | Expiry date, renewal lead time, dependencies using the certificate |

Prefer signals that translate directly into action. 90% CPU at a point in time can be normal if the system is designed for high CPU utilization and latency remains stable. Steadily climbing queue age or shrinking time-to-full generally provides much more direct insight into risk.

## 6. Setting Thresholds for Proactive Alerts

Do not apply one blanket percentage threshold across all services. Thresholds must tie to technical limits, SLOs, traffic, and the time teams need to react.

Factors to consider:

- **Actual limits:** maximum capacity, connection limits, peak throughput, or task deadlines.
- **Minimum headroom:** capacity buffer needed to absorb bursts, failover, or unexpected growth.
- **Degradation rate:** how fast the metric is approaching the limit.
- **Signal persistence:** how long it must sustain to filter out brief spikes.
- **Seasonality and operational calendars:** peak hours, batch jobs, month-end, or campaigns can shift baselines.
- **Remediation lead time:** time needed to provision capacity, renew certificates, or drain a backlog.
- **SLO impact:** which limit will degrade latency, availability, or task completion first.

For example, a filesystem might have two tiers:

- Warning when available space drops below 20% for 15 minutes, to open a ticket and forecast time-to-full.
- Page when available space drops below 5% or is forecast to fill sooner than remediation time, especially on critical service data volumes.

These figures are illustrative only. Volumes grow at different speeds and scale differently, requiring calibration with real data.

## 7. Combining Conditions to Reduce False Alarms

A proactive alert can combine multiple conditions to separate meaningful signals from brief noise.

### 7.1. Combining Current Threshold and Sustained Duration

For example, queue depth must exceed 500 for 10 minutes before alerting. This fits metrics that oscillate briefly around a threshold.

### 7.2. Combining Current Level and Growth Rate

A queue depth of 600 that is steadily shrinking may carry less risk than a queue depth of 400 growing by 100 items per minute. Tracking both level and trend pinpoints when action is needed.

### 7.3. Combining with SLI Signals

If connection pool usage rises while p95 latency and error ratio remain normal, the alert stays at the proactive tier. If latency begins rising or requests wait on the pool beyond thresholds, escalate to a symptom alert.

### 7.4. Using Traffic or Activity Guards

A ratio or forecast metric can be meaningless during zero or negligible traffic. Evaluate only during expected active windows or when sample counts are sufficient. For queues, item count and item age typically remain meaningful even when current incoming request rate is low.

## 8. PromQL Examples for Pre-Impact Alerts

The following queries illustrate how to express these signals. Verify exact metrics, labels, units, and exporter behavior before using them.

### 8.1. Forecasting Filesystem Full Within One Hour

```promql
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/data", fstype!="tmpfs"}[30m],
  3600
) < 0
```

`predict_linear()` extrapolates the linear trend over the last 30 minutes forward by 3,600 seconds. A negative result suggests available space could drop below 0 within about an hour if the trend persists. Combine this with an absolute capacity threshold, a sustained duration (`for`), and exclusions for batch-heavy scratch volumes.

### 8.2. Detecting Persistent Queue Backlog

```promql
queue_depth{queue="orders"} > 500
```

In the alert rule, add `for: 10m`. For critical queues, also monitor oldest item age or estimated completion time, since a 500-item backlog may be normal for one system yet dangerous for another.

### 8.3. Detecting Queue Growth Rate

If `queue_depth` is a gauge, estimate rate of change via:

```promql
deriv(queue_depth{queue="orders"}[15m]) > 5
```

This condition indicates queue depth is growing on average faster than 5 items per second per linear regression slope over 15 minutes. Units and thresholds must be verified per system; if queue depth fluctuates heavily or processes in batches, choose appropriate windows and thresholds.

### 8.4. Connection Pool Near Limit

```promql
(
  db_pool_connections_active
  /
  db_pool_connections_max
) > 0.85
```

This expresses pool utilization above 85%. To make it a meaningful proactive alert, combine with sustained duration and cross-check wait time/timeouts. If the pool hits 95% while requests begin queuing, raise the response level.

## 9. Choosing Channels and Actions by Risk Level

Proactive notifications need an owner and an action deadline. Dropping them in a general chat without accountability often leads to them being ignored.

| Risk Level | Suggested Channel | Action |
|---|---|---|
| Low, ample headroom | Dashboard or digest | Monitor trend, include in capacity review |
| Medium, handle within days | Ticket with owner and due date | Plan capacity increase or optimization |
| High, may hit limit within current shift | Owning team's active channel, with acknowledgement | Investigate and resolve in-shift; update forecast |
| Very high, may impact before scheduled response | Pager/on-call and escalation | High-priority handling, prepare mitigations |
| SLI degraded or users impacted | Incident process per severity | Verify impact, coordinate, and recover |

A proactive alert must state a concrete response deadline, such as "review within 4 hours" or "resolve before 17:00 UTC," matching team conventions. Do not use `page` for every capacity alert, as constant paging dulls attention to genuine outages.

## 10. Escalation and Downgrade Conditions

Pre-define state transition conditions so proactive alerts neither hang open indefinitely nor escalate purely on gut feeling.

### Escalate When:

- Time-to-impact shrinks below remediation time plus safety margin.
- Headroom drops below critical thresholds or degradation speed climbs sharply.
- The leading indicator is corroborated by an independent metric, e.g., queue age rising alongside queue depth.
- SLIs begin degrading, latency climbs, or error ratio breaches thresholds.
- Mitigations become unavailable or multi-team coordination is required.

### Downgrade or Close When:

- The degradation trend stops and headroom stays recovered long enough.
- Data confirms the initial forecast no longer holds, e.g., a batch completes and backlog drains.
- Work has been assigned an owner, clear plan, and deadline; remaining risk is tracked through standard workflow.
- Metrics become unreliable; switch to a telemetry/data-quality alert rather than declaring the risk gone.

Closing an alert does not mean abandoning the work. If long-term remediation is needed, the ticket must retain its owner, due date, and completion criteria.

## 11. End-to-End Example: Order Processing Queue

A system receives 80 jobs per second and workers process 82 jobs per second. Backlog is stable. After a change, throughput drops to 70 jobs per second while input remains 80. Queue depth grows by roughly 10 jobs per second.

Initially, users still see order creation succeed because the API only enqueues events. However, if the backlog continues climbing, order processing times will breach business targets and downstream tasks may fall behind.

An alerting strategy could include:

1. Proactive alert when queue depth climbs continuously and queue age approaches 50% of the processing deadline.
2. Ticket to the worker-owning team if time-to-impact is still hours away.
3. Escalation to an active channel if forecast queue age will breach the deadline before scheduled handling.
4. Transition to symptom/incident alert when overdue job rate or user experience starts degrading.
5. Closure of the proactive alert once throughput recovers, backlog drains, and queue age returns to safe bounds for a confirmation window.

Do not monitor queue depth alone. A large backlog can be benign if workers drain fast and deadlines are far away; a small backlog with high queue age can be dangerous if a subset of jobs is stuck.

## 12. Required Content in a Proactive Alert

The notification should help recipients judge severity and remaining time:

- Service name and resource/journey losing headroom.
- Current value, limit, baseline, and measurement window.
- Growth/depletion rate and estimated time-to-impact.
- Forecast assumptions or confidence level.
- Current SLI/SLO status confirming users are not yet impacted.
- Owner, receiving channel, and response deadline.
- First verification step, dashboard, and runbook.
- Escalation condition if the trend persists or SLIs degrade.

Example title: `Warning: Orders queue headroom falling — production`. The description can state queue depth is 18,000, growing 10/s over 15 minutes, oldest item age is 4 minutes against a 20-minute deadline, forecast to breach in ~16 minutes, while the task completion SLI currently still passes. The recipient should inspect worker throughput and recent changes immediately during the shift.

## 13. Common Mistakes

- **Waiting until users are affected to act:** misses the lead time needed to remediate. Track headroom and time-to-impact.
- **Paging on every elevated metric:** CPU or memory can legitimately rise during peak hours. Tie signals to serving limits and SLOs.
- **Treating forecasts as hard facts:** rates of change can reverse. Document windows, assumptions, and confirmation criteria.
- **Ignoring response time:** one hour forecast to limit when remediation takes two hours is still an urgent situation.
- **Ignoring independent signals:** rising queue depth with flat queue age differs from a small backlog with stuck jobs. Combine complementary metrics.
- **Missing owner and due date:** proactive alerts get read and forgotten. Assign explicit accountability and deadlines.
- **No escalation rules:** alert stays low even as time-to-impact collapses. Set severity/priority transition thresholds.
- **Closing alerts on temporary metric dips:** the trend may resume or backlog remains unprocessed. Require recovery stability and completion criteria.
- **Confusing no current impact with no risk:** the system may be moments away from losing availability. Assess potential consequences and remaining time.

## 14. Pre-Enablement Checklist for Proactive Alerts

- [ ] Signal clearly relates to a serving limit or SLI/SLO.
- [ ] Headroom, limit, and rate of change are defined.
- [ ] Time-to-impact includes appropriate measurement windows, assumptions, and confidence.
- [ ] Remaining time has been compared against response and remediation time.
- [ ] Sustained conditions, minimum samples/traffic where needed, and confirmation criteria exist.
- [ ] Severity, urgency, and priority are separated per organizational conventions.
- [ ] Concrete owner, notification channel, and action deadline exist.
- [ ] Escalation rules exist when SLIs degrade or safety margin vanishes.
- [ ] Downgrade/resolve rules and follow-up tickets exist for long-term work.
- [ ] Tested against short spikes, sustained growth, missing data, and recovery.

### Applied Exercise

A worker cluster processes an order queue. Users still create orders successfully and SLIs currently meet targets. Oldest queue age is 6 minutes, with a 20-minute business deadline. Over the last 15 minutes, queue age has grown by an average of 0.5 minutes per minute. The team needs about 30 minutes to scale worker capacity after verification.

Answer the following:

1. Is this a proactive alert or a symptom alert?
2. Estimate the remaining time before queue age hits the deadline if the trend holds.
3. Is the safety margin sufficient for scheduled handling?
4. Should the alert route via ticket, active team channel, or pager? What conditions require escalation?

**Suggested Answer:** This is a proactive alert because SLIs and user tasks still meet targets while queue age is approaching the deadline. There are 14 minutes left before the deadline; with 30 minutes needed to increase capacity, the safety margin is negative by roughly 16 minutes, not counting notification and verification time. The response level must be raised to the on-call/active team immediately within the shift while verifying growth rate and worker throughput. If queue age keeps climbing, tasks start going overdue, or the task completion SLI degrades, transition to a symptom/incident alert according to severity.

## Conclusion

Proactive degradation alerts enable operations teams to act before users experience failures. Evaluate headroom, degradation rate, time-to-impact, and required response time; then classify severity, urgency, and priority using clear conventions. Use sustained thresholds, corroborating signals, and escalation rules to avoid paging on brief noise without missing imminent risks. Every alert needs an owner, action deadline, verification step, and recovery criteria to turn forecasts into accountable operational work.
