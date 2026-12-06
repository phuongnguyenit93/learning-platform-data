# Confirming Resolution Conditions Instead of Recovering Prematurely

An alert transitions to resolved when its trigger condition stops evaluating true under system logic. Yet that does not guarantee the service has stably recovered. A metric might dip below the threshold for a couple of scrapes before climbing back up; a dependency might respond momentarily; or telemetry might stop updating so the expression returns no time series. Closing an alert the instant the trigger disappears can cause responders to miss an ongoing outage.

In the operational alerting strategy `DEVOPS_ALERTING_STRATEGY`, resolution conditions must be engineered as deliberately as activation conditions. An alert should only be considered recovered once health signals remain stable long enough, observation data is fresh, user impact has subsided, and critical risks have been verified. This limits on/off alert flapping, prevents premature resolved notifications, and keeps responders aligned on actual service status.

After this lesson, you will be able to:

- Distinguish trigger clearance from evidence of stable service recovery.
- Design recovery verification windows and hysteresis bands.
- Understand the distinct roles of `for` and `keep_firing_for` in Prometheus.
- Verify data freshness, traffic volume, SLIs, and resource signals before closing an alert.
- Handle partial recovery, missing metrics, and recurring incidents.
- Write checklists and tests covering both firing and resolved states.

## 1. Why Alerts Can Resolve Prematurely

Suppose an API's p95 latency rises above 800 ms and a rule fires. On-call restarts an instance. Over the next two scrapes, p95 dips to 700 ms so the expression no longer matches. The alert resolves. Yet traffic is still shifting back to the restarted instance; a minute later, p95 jumps past 800 ms again.

Common reasons an alert closes before the service actually recovers:

- **Metric oscillating near the threshold:** values dip under the limit briefly and rebound.
- **Incomplete recovery:** some instances or regions are healthy while others remain broken.
- **Symptom temporarily relieved:** error rate drops while queue backlogs keep growing or a dependency stays overloaded.
- **Too small a sample size:** a few successful requests make ratios look good without being representative.
- **Telemetry interruption:** an exporter, scrape target, or metrics pipeline stops sending data; the expression sees no series and the alert vanishes.
- **Short-lived mitigation:** a rollback or failover helps briefly while the root cause persists.

Therefore, separate two questions:

1. Is the condition that originally triggered the alert still true?
2. Is there sufficient evidence that the service has recovered stably?

The answer to the first question can be "no" while the second remains "unconfirmed."

## 2. Distinguishing Alert State from Service State

In Prometheus, an alert rule typically has three states:

- **Inactive:** the expression returns no matching time series.
- **Pending:** the condition is true, but has not held for `for`.
- **Firing:** the condition held long enough and the alert is active.

When the expression turns false, the alert normally returns to inactive. This describes rule evaluation state, not comprehensive confirmation of service health. Notification routing can hold, group, or dispatch resolved messages according to its own settings.

You can model the full operational lifecycle more thoroughly:

    Normal
       |
       | Incident condition appears
       v
    Confirming incident (pending)
       |
       | Condition persists long enough
       v
    Alerting (firing)
       |
       | Metrics begin improving
       v
    Confirming recovery
       |
       | Healthy SLI, fresh data, stable long enough
       v
    Recovered (resolved)

If bad conditions return during recovery verification, the alert stays firing or re-triggers according to system mechanics. This model reminds responders that recovery also requires proof.

Distinguish three milestones:

- **Alert resolved:** the alert condition has cleared per rule and state-retention policy.
- **Service recovered:** the service once again meets user experience and operational expectations.
- **Incident closed:** the team has finished investigating and recorded impact, root cause, and follow-up items.

These three milestones can occur at different times. An alert may resolve while the incident stays open for monitoring or post-incident analysis.

## 3. Defining Recovery Criteria Before Choosing Timing

Every alert needs an explicit definition of healthy state. Do not simply write "metric returns to normal." Answer:

1. **Which signals must recover?** Success-rate SLIs, latency, message age, or resource metrics?
2. **Which scope must recover?** Entire service, each region, endpoint, shard, instance, or tenant?
3. **Is data fresh and sample size sufficient?** A window with zero requests does not prove a 100% success rate.
4. **How long must health hold?** A few minutes, a batch cycle, or a span covering normal traffic patterns?
5. **Which dependencies must be verified?** Queues, databases, connection pools, or downstream services may still be under pressure.
6. **Who confirms closure?** Automated via rule, confirmed by on-call, or both?

For example, with a high API error-ratio alert, recovery criteria might include:

- Error ratio below the recovery threshold for 10 continuous minutes.
- Request rate high enough for the ratio to be meaningful, or synthetic checks passing.
- p95 latency back within target.
- No critical region or route still failing.
- Scrape data and source metrics still fresh.

For a queue backlog alert, recovery criteria should inspect both queue depth and oldest message age. Depth can shrink while stuck old messages remain unprocessed; watching only count closes the alert too early.

## 4. Hysteresis: Separating Activation and Recovery Thresholds

Hysteresis builds a gap between the threshold that starts an alert and the threshold that closes it. This keeps alerts from flapping when metrics bounce around one value.

Example with p95 latency:

- Activate when p95 exceeds 800 ms.
- Begin checking recovery when p95 drops below 600 ms.
- Confirm recovery only if staying below 600 ms continuously for 10 minutes with fresh telemetry.

The 600 to 800 ms span is a buffer zone. When latency drops from 900 to 750 ms, the service improved yet is not healthy enough to resolve the alert. When latency drops under 600 ms for only one minute, verification time is not met yet.

Another example with filesystem capacity:

- Activate when free space falls below 10 GB.
- Recover only when free space exceeds 12 GB.
- Also confirm growth rate does not project hitting the limit again soon.

Hysteresis width must reflect noise, rate of change, and risk. Too narrow a gap leaves alerts flapping; too wide a gap keeps alerts lingering after the service settles into acceptable health.

### Hysteresis Differs from Wait Durations

Hysteresis alters the value thresholds needed for activation and recovery. Verification durations require conditions to stay stable long enough. Both techniques address different kinds of instability:

| Technique | What it controls | Example |
|---|---|---|
| Hysteresis | Value margin between bad and healthy | Activate above 800 ms, recover below 600 ms |
| Verification duration | State persistence over time | Must stay healthy continuously for 10 minutes |
| Window smoothing | Short-term jitter in data | 5-minute average or quantile |
| Freshness check | Whether data is still updating | Latest sample no older than 2 minutes |

Do not use one technique to completely replace all the others.

## 5. `for` and `keep_firing_for` in Prometheus

Prometheus supports a pending wait before firing and a hold duration after an expression stops matching. Both fields serve different roles.

- **`for`:** the condition must stay continuously true for this duration before transitioning from pending to firing.
- **`keep_firing_for`:** after the condition clears, the alert keeps firing for the configured duration before ending, provided the condition does not reappear.

Example:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighLatency
            expr: |
              histogram_quantile(
                0.95,
                sum by (le, service) (
                  rate(http_server_request_duration_seconds_bucket{
                    service="checkout"
                  }[5m])
                )
              ) > 0.8
            for: 3m
            keep_firing_for: 10m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout p95 latency is high
              description: Check the SLI, affected routes and downstream dependencies.

In this example, p95 must exceed 0.8 seconds for 3 minutes before firing. Once the expression stops matching, the alert keeps firing for 10 more minutes. If the condition returns during the hold window, the alert stays firing. This reduces flapping and avoids firing a resolved notice immediately upon brief relief.

**Key limitation:** `keep_firing_for` holds an alert for a period after the expression clears. It does not automatically create a lower recovery threshold than the activation threshold. If you must trigger at 800 ms and resolve only below 600 ms for 10 continuous minutes, you need dedicated recovery logic or a stateful evaluator retaining prior alert context. Never read `keep_firing_for: 10m` as "p95 must stay below 600 ms for 10 minutes."

Nor is `for` a recovery verification timer. It delays firing when bad conditions start; `keep_firing_for` delays ending after the expression clears. Tune both for desired detection and resolution timing.

Support and exact behavior for `keep_firing_for` depend on your Prometheus version. Verify your version and test rules in the target environment before use.

## 6. Confirming Recovery with Continuous Healthy Windows

To avoid resolving on a single clean scrape, require recent samples across a window to remain inside the healthy band. Using a recording rule computing service error ratio, for example:

    max_over_time(checkout:error_ratio:rate5m[10m]) < 0.01

This condition means the maximum recorded error ratio over the last 10 minutes stayed below 1%. If even one sample exceeded 1% in that window, the check fails. Ensure the recording rule updates steadily and the window holds sufficient data.

Similarly, for p95 latency:

    max_over_time(checkout:p95_latency_seconds[10m]) < 0.6

This requires every recorded p95 sample over the last 10 minutes to be under 600 ms, making it suitable input for a recovery confirmation mechanism.

For queues, check both backlog and message age:

    max_over_time(queue_oldest_message_age_seconds{
      queue="orders"
    }[10m]) < 60

However, `max_over_time()` only evaluates existing samples. If updates stop, the expression can fail to reflect current reality. Pair it with freshness or no-data checks.

These continuous-healthy expressions are measurement conditions; they do not inherently track whether an alert was previously firing. To enforce a recovery threshold different from the activation threshold, you need a stateful component or an alert engine supporting explicit recovery conditions. For instance, an SLO evaluator can track a `recovery_ready` flag once an alert opens, setting it to 1 only when the SLI stays healthy for 10 minutes, data is fresh, and denominator volume is sufficient. The alert manager or state controller uses that flag to allow alert closure.

Without a dedicated stateful evaluator, `keep_firing_for` can act as a hold period after an expression clears, bearing in mind it enforces time retention rather than a lower recovery threshold.

## 7. Do Not Mistake Missing Data for Recovery

One of the most dangerous mistakes is treating a vanished metric as proof an outage ended. In Prometheus, an alert expression can stop returning series if metrics disappear or scraping stops. Alerts built on that expression can turn inactive once any hold timer expires.

Monitor at least three independent conditions:

- **Service health:** SLIs, errors, latency, and business signals.
- **Telemetry health:** scrape targets, exporters, pipelines, and sample freshness.
- **Traffic volume:** enough requests or tasks to make quality metrics meaningful.

For example, you can alert on failing scrape targets:

    up{job="checkout"} == 0

If the target drops out of service discovery completely, that expression may have no series. You can add an `absent` check for critical jobs:

    absent(up{job="checkout"})

Consider label scope and service discovery behavior so you do not generate false alerts when jobs are intentionally scaled down or retired.

An illustrative freshness signal for metrics with sample timestamps:

    time() - timestamp(checkout:error_ratio:rate5m) > 120

This finds samples whose timestamp is older than 120 seconds. Still, if the series disappears altogether, this expression may also yield nothing; pair it with `absent` or corresponding telemetry checks. For low-traffic services, interpret counter freshness and sample existence against real update intervals.

Do not auto-close user-impact alerts just because `up` returns to 1. An exporter can be up while the API still throws errors. Conversely, the API might have recovered while dashboards lack fresh data. Both health layers must be checked independently.

## 8. Partial Recovery and Alert Scope

A service can recover in one slice while remaining degraded in another:

- One region is healthy; another region is still failing.
- One route works; the payment route still times out.
- Most instances stabilize; one instance stays throttled.
- The API returns success while old queued jobs remain unprocessed.
- A primary dependency recovers while retry backlogs still cause heavy load.

If an alert aggregates too broadly, healthy signals from one slice can mask remaining failures elsewhere. Keep scope labels granular enough to evaluate each target needing recovery. Close alerts only for the specific instance, route, region, or cohort that actually meets recovery criteria.

For instance, if alerts group by service and region, evaluate each region separately. If payment routes and lookup routes carry different SLOs, never use a single combined ratio as proof for both.

Also distinguish technical recovery from business recovery. An API may return HTTP 200 without committing transactions, or messages may leave a queue without finishing downstream work. For critical journeys, verify business outcomes at the appropriate endpoint.

## 9. Recovery Verification Runbook

Runbooks should walk responders through recovery verification in an executable order:

1. **Identify alert scope:** service, region, route, instance, dependency, and start time.
2. **Check primary SLIs:** error ratio, latency, availability, or business metrics that triggered the alert.
3. **Confirm sufficient samples:** request rate, transactions, or messages must support a valid conclusion. If traffic is absent, use synthetic checks or explicit validation.
4. **Check telemetry freshness:** sample timestamps, scrape targets, exporters, and data pipelines.
5. **Check secondary signals:** queue depth, message age, saturation, connection pools, and dependencies.
6. **Observe through the recovery window:** keep metrics inside the healthy band continuously as required by policy.
7. **Verify mitigation effectiveness:** ensure rollbacks, failovers, capacity additions, or config changes introduced no new regressions.
8. **Allow rule resolution or confirm per process:** record resolution timestamp and recovery evidence.
9. **Continue incident tracking:** document impact, root cause, follow-up work, and decide when to close the incident.

A useful resolved notification should name the closed alert, recovered scope, resolution time, metrics meeting criteria, and links to the incident or dashboard. Avoid sending a bare "OK" message with no context.

## 10. Tailoring Policies by Alert Type

Not every alert needs the same recovery duration:

| Alert type | Suggested recovery criteria | Rationale |
|---|---|---|
| High error ratio | Ratio below recovery threshold for several minutes with sufficient requests | Prevents a handful of good requests from resolving |
| High p95 latency | Quantile back in healthy zone and stable over window | Prevents brief relief during traffic dips |
| Filesystem nearly full | Free space above recovery threshold and growth rate stabilized | Deleting one small file may bring only brief relief |
| High queue backlog | Backlog below safe limit and oldest message age back on target | Smaller queue does not prove old stuck items cleared |
| CPU saturation | Run queue or throttling down, SLIs stably healthy | CPU drop might mean traffic stopped rather than healthy recovery |
| Dependency timeout | Dependency success rate and latency stable, retry backlog drained | A freshly reconnected dependency may still wobble |
| Telemetry unavailable | Scrapes and fresh samples back, primary metrics verified | Running exporter does not guarantee healthy service |

Policy durations must calibrate to volatility, traffic, and recovery times. Transactional services may require verifying a minimum transaction volume; batch systems must verify completion of a scheduled job cycle.

## 11. Testing Resolution Conditions

Testing only that an alert fires is insufficient. Also verify scenarios where an alert must **not** resolve:

| Scenario | How to test | Expected result |
|---|---|---|
| Metric drops below threshold for one sample | Simulate one healthy scrape followed by bad scrapes | Alert keeps firing or sends no resolved |
| Metric stays healthy long enough | Hold SLI below recovery threshold for full window | Alert resolves after confirmation period |
| Metric sits between activation and recovery thresholds | Hold value inside hysteresis band | Alert remains open |
| Telemetry stops updating | Stop exporter or scrape target in test environment | Missing-data alert fires; not treated as service recovered |
| One region remains broken | Recover other regions, leave one failing | Only recovered scopes resolve |
| Queue shrinks while old messages linger | Let workers drain part of backlog | Alert clears only once both depth and oldest age pass |
| Dependency recovers briefly then fails | Create short healthy/unhealthy bursts | Alert does not flap resolved/firing repeatedly |
| Insufficient metric samples | Lower test traffic | Low error ratio is not concluded from tiny denominator |
| Rule or evaluator restarts | Restart component in test environment | Alert state and data follow defined policy |
| Resolved notification | Watch receiver after condition clears | Right recipients get clear scope and timestamp |

Measure actual elapsed time from when recovery begins until resolution. This delay is shaped by scrape interval, evaluation interval, range window, pending or keep-firing duration, and notification grouping. Document these timing parts so operators understand why notifications arrive when they do.

## 12. Common Mistakes

- **Resolving the instant a metric dips below threshold.** One healthy sample does not prove stable service recovery.
- **Using `for` to confirm recovery.** `for` delays firing; it does not delay resolution.
- **Confusing `keep_firing_for` with a recovery threshold.** It holds alerts after the expression clears rather than enforcing a lower threshold.
- **Watching only one metric.** Error ratios can improve while latency, backlogs, or business logic remain broken.
- **Treating missing data as healthy.** Vanished series stop expressions from matching.
- **Aggregating across regions or routes.** Service-wide averages hide broken slices.
- **Setting confirmation windows too short.** Alerts flap and emit repeated resolved/firing cycles.
- **Setting confirmation windows too long.** Responders miss timely recovery status; new incidents can get grouped under stale alerts.
- **Closing incidents the moment alerts resolve.** Investigation, impact assessment, and follow-up work may remain.
- **Not testing resolved notifications.** Responders may not realize alerts closed or which scopes actually recovered.

## 13. Self-Check

1. Why is trigger clearance insufficient to conclude a service has recovered?
2. How do `for` and `keep_firing_for` differ in role?
3. For a p95 alert activating above 800 ms, why might you choose a 600 ms recovery threshold?
4. Why check freshness and no-data before sending resolved?
5. A service runs in three regions: two are healthy and one is still failing. How should alerts behave?
6. Queue depth dropped, yet oldest message age remains high. Should the alert close?
7. How does "alert resolved" differ from "incident closed"?
8. Which scenarios belong in recovery testing?

**Answer hints:** Trigger conditions can vanish due to brief dips or missing data, so SLIs, telemetry, and downstream state must be confirmed over a stable window. `for` delays firing; `keep_firing_for` holds alerts after the expression stops matching. A lower recovery threshold creates a hysteresis band so partial improvement does not resolve the alert. Freshness and no-data checks distinguish healthy services from broken observability pipelines. Across three regions, resolve only healthy scopes and keep alerts active for the failing region. A queue has not fully recovered if aged messages still breach targets. Alert resolved is merely alert status; an incident can stay open until post-incident tasks conclude.

Confirming resolution conditions is part of alert design, not an afterthought once an incident passes. By explicitly defining recovery thresholds, stabilization durations, data freshness requirements, and required healthy scopes, operations teams avoid closing alerts prematurely and can communicate service status reliably.
