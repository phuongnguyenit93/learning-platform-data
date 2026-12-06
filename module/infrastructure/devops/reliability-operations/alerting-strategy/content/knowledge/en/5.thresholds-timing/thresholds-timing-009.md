# Controlling the Difference Between One-Off Alerts and Sustained Errors

Not every threshold crossing is an incident worth waking the on-call team. A latency spike lasting a few seconds can stem from a sudden load burst, a garbage collection pause, or an outlier sample. Conversely, minor degradation that persists quietly can burn through error budgets and hurt many users. An alerting strategy must distinguish transient signals from sustained degradation while still catching single events with severe consequences immediately.

In `DEVOPS_ALERTING_STRATEGY`, timing control is part of designing actionable alerts grounded in service health, SLOs, and user impact. The aim is to choose measurement windows, thresholds, pending durations, and notification timing fitted to each risk. No single `for` duration or window works for every alert.

## 1. Distinguishing Transient Signals from Sustained Errors

A transient signal is an abnormal condition that appears briefly and recovers on its own. A sustained error (sustained degradation) is a condition that persists long enough, repeats frequently enough, or accumulates enough impact to require human intervention.

| Characteristic | Transient signal | Sustained error |
|---|---|---|
| Duration | Brief, possibly just one or two evaluations | Persists across multiple evaluations or windows |
| Example | 20-second CPU spike while background task runs | Sustained high CPU slowing down live requests |
| Impact | Little or no user impact | Degrades SLIs, burns error budget, or causes outage |
| Typical response | Log, observe, or low-tier alert | Raise actionable alert to investigate; page if severe |
| Risk if mishandled | Excessive paging, noise | Late detection and prolonged outage |

Duration is not the sole criterion. A single failure in a critical data write, an accidental deletion, or a financial ledger mismatch can demand immediate action even if it happens once. Conversely, sustained high CPU with zero user impact, no headroom threat, and no immediate action needed may only warrant observation.

Evaluate every signal along three axes: **severity**, **persistence**, and **blast radius**. Pending durations filter short fluctuations; severity and impact decide whether waiting is acceptable.

## 2. Lifecycle of an Alert in Prometheus

In Prometheus alerting rules, a condition progresses through these states:

1. **Inactive:** the expression returns no matching series.
2. **Pending:** the expression matches, but has not held continuously for the `for` duration.
3. **Firing:** the condition remains true after `for`; the alert is sent to Alertmanager per configuration.

If the expression turns false before `for` elapses, the alert returns to `Inactive` without ever entering `Firing`. With no `for` field specified, an alert can transition straight to `Firing` on the first evaluation where the expression holds. Exact timing also depends on the rule evaluation interval and when Prometheus scrapes data.

Example:

```yaml
groups:
  - name: service-latency
    interval: 30s
    rules:
      - alert: CheckoutLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
            )
          ) > 0.8
        for: 4m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Checkout p95 latency sustained high"
          description: "p95 exceeded 800 ms over a 5m measurement window and persisted for 4m."
```

In this example, `[5m]` is the data window used to estimate p95; `for: 4m` requires the expression to hold continuously for four minutes; `interval: 30s` is the rule group evaluation interval. These three settings serve distinct roles. Never interpret `for: 4m` as "only measure 4 minutes of data."

`for` is helpful when a condition fluctuates naturally and requires action only when sustained. Yet it adds detection latency. If users suffer severe errors, waiting several minutes can worsen the outage. Pick wait times using SLO response budgets and the cost of delayed detection.

## 3. Choosing Measurement Windows and Pending Durations

Two parameters are commonly confused: the query window and the pending duration:

- **Measurement window** (range window), such as `[5m]`, sets the data span used to calculate rates, latencies, or error ratios.
- **Pending duration** (`for`), such as `for: 3m`, sets how long the rule expression must stay continuously true before firing.

Too short a window makes output sensitive to jitter, sparse samples, and noise. Too long a window smooths data but can mask fresh incidents or delay recovery signals. Too short a `for` pages on tiny anomalies; too long a `for` alerts the team too late.

When selecting values, consider:

1. **Scrape frequency:** windows need enough samples for functions like `rate()` to compute meaningfully. Windows barely longer than the scrape interval can be unstable.
2. **Rule evaluation interval:** `for` is checked on rule ticks; state transitions do not align down to the millisecond with when conditions began.
3. **Normal fluctuation cadence:** hourly traffic shifts, batch jobs, deploy schedules, autoscaling, and cron tasks create predictable swings.
4. **Tolerable delay:** determine how long the service can endure the condition before user or SLO harm becomes significant.
5. **Traffic volume:** percentages over very small request counts swing sharply. Add minimum traffic conditions where helpful, while maintaining separate detection for low-traffic services.
6. **Severity:** high-risk signals need shorter windows and wait times; resource signals far removed from user impact may tolerate longer persistence.

A practical approach is reviewing historical data across normal periods and known incidents. Place thresholds where normal jitter separates from actionable issues, then replay data or simulate scenarios to measure detection delay and false-positive rates.

## 4. Example: Filtering a Brief CPU Spike While Catching Sustained Errors

Suppose a worker occasionally spikes CPU during background tasks. Alerting immediately above 85% CPU can trigger unnecessary pages. You can use a longer pending duration at warning severity:

```yaml
groups:
  - name: worker-resource
    rules:
      - alert: WorkerCpuUsageHigh
        expr: |
          100 *
          (1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle", job="worker-nodes"}[5m])
          )) > 85
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Worker CPU sustained high"
          description: "CPU above 85% for at least 10m; inspect worker load and queues."
```

Meanwhile, checkout error rates may warrant faster response given direct user impact:

```yaml
groups:
  - name: checkout-errors
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Checkout error rate exceeded threshold"
          description: "HTTP 5xx ratio above 2% while traffic exceeds 1 req/s."
```

The thresholds 85%, 2%, 10 minutes, 2 minutes, and 1 req/s are illustrative only. Calibrate them to baselines, traffic, SLOs, and the actions responders can take. For low-traffic checkout flows, `> 1` req/s can hide a serious failure; add synthetic transaction checks or absolute error-count rules in those cases.

## 5. Single Events Requiring Immediate Alerting

Do not blindly apply `for` to every alert. Some events are severe enough on a single occurrence:

- A detected balance mismatch or data integrity violation.
- Failure of a critical backup or restore operation.
- Revocation of a security certificate or key.
- Activation of a safeguard indicating potential data loss.

In these cases, the condition must be detected as soon as data reaches the monitoring system. For example, if `critical_integrity_failures_total` increments on integrity errors, you can write:

```yaml
groups:
  - name: critical-events
    rules:
      - alert: DataIntegrityFailureDetected
        expr: increase(critical_integrity_failures_total[10m]) > 0
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Data integrity failure detected"
          description: "At least one integrity failure event occurred in the last 10m."
          runbook: "/runbooks/data/integrity-failure"
```

Omitting `for` skips waiting for additional persistence before firing. The `increase(...[10m])` window keeps the counter bump visible for a period even if the counter stops rising on subsequent ticks. However, this pattern depends on counters being scraped and preserved across process lifecycles. For events that must never be dropped, persist them reliably in an event/log store or queue with IDs and acknowledgements; metrics should act as a secondary signal. Test process restarts, scrape gaps, and late-arriving events.

A non-critical single event may only need logging or incrementing a metric. Reserve immediate paging for significant consequences where responders have a clear urgent action.

## 6. Using SLOs and Error Budgets to Choose Timing

SLOs quantify tolerable degradation and remaining response time. For a 99.9% availability SLO, the error budget permits a 0.1% error rate across the compliance window. When errors climb quickly, what matters is not only the instantaneous ratio but also the error budget burn rate.

Burn rate is the observed error rate divided by the allowed error rate. With a 99.9% SLO, the allowed rate is `1 - 0.999 = 0.001`. A burn rate of 10 means the service is consuming budget 10 times faster than its SLO pace.

A fast-burn alert can pair short and long windows to ignore tiny spikes while still catching serious trouble early. This example illustrates a 14.4x threshold for a 99.9% SLO:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.0144
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
          and
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[1h]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[1h])), 1)
          ) > 0.0144
          and
          sum(rate(http_requests_total{service="checkout"}[1h])) > 1
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Checkout is burning error budget rapidly"
          description: "Error rate exceeded 14.4x budget across both 5m and 1h windows."
```

Requiring both windows to match filters out very short spikes: the error ratio must be elevated over 5 minutes and still elevated across 1 hour. Requiring traffic above 1 req/s in both windows clarifies the scope where the denominator is clamped at 1; this is an illustrative threshold that must be tuned to real traffic. `for: 2m` adds a brief persistence check before paging. This is a simplified example; real implementations must align numerators and denominators with SLI definitions, handle low-traffic services separately, and choose window pairs fitting the SLO period.

For slower degradation, use lower burn-rate thresholds with longer windows, routing to tickets or warning-tier alerts. The aim is giving teams enough time to act before exhausting the budget, rather than waiting until the SLO is already breached.

## 7. Reducing Flapping Alerts with State-Holding Mechanisms

Flapping alerts toggle between firing and resolved as metrics bounce across a threshold. This triggers repeated notifications and leaves responders unsure if things have stabilized.

Controls include:

- **Using `for`:** requires continuous persistence before firing, filtering short spikes beforehand.
- **Using `keep_firing_for` if supported by your Prometheus version:** keeps an alert firing briefly after the expression stops matching, avoiding premature resolve/re-fire loops on brief dips. This holds state after firing, unlike `for` before firing.
- **Separating thresholds:** where hysteresis is supported, use distinct activation and recovery thresholds—for example, alerting above 80°C and resolving only below 75°C. In Prometheus, do not assume a single threshold expression creates hysteresis automatically; recording rules/state metrics or a stateful controller may be needed.
- **Appropriate smoothing:** use rates or windowed averages suited to the metric, without over-smoothing real outages.
- **Splitting severity tiers:** warnings for unusual trends, pages for severe impact, each with its own thresholds and pending times.

Example using `keep_firing_for`:

```yaml
- alert: ApiErrorRateElevated
  expr: api:error_ratio:rate5m > 0.02
  for: 3m
  keep_firing_for: 5m
  labels:
    severity: page
```

Here, the expression must hold for 3 minutes to fire. Once it turns false, the alert stays firing for 5 additional minutes before resolving. Confirm your Prometheus version supports this field before deploying; otherwise, manage state differently and test recovery behavior.

Do not extend firing hold durations excessively. If the service has already recovered while the alert stays firing, responders may waste time investigating or overlook a fresh incident.

## 8. Separating Detection Timing from Notification Timing

Prometheus rule evaluation and Alertmanager notification timing are distinct layers:

| Setting | Role | Effect |
|---|---|---|
| Scrape interval | Metric collection cadence | Determines data freshness and resolution |
| Rule `evaluation_interval` or group `interval` | Expression evaluation cadence | Controls when true/false transitions are spotted |
| Range window like `[5m]` | Data span for calculation | Tunes signal smoothness and sensitivity |
| `for` | Persistence required before firing | Filters brief anomalies while adding detection delay |
| `keep_firing_for` | Firing hold after expression clears | Cuts rapid resolve/firing cycles |
| Alertmanager `group_wait` | Wait before first alert of a new group | Lets related alerts arrive for batching |
| Alertmanager `group_interval` | Wait before sending updates for an already-notified group | Controls cadence of group updates |
| Alertmanager `repeat_interval` | Interval between reminders while alert stays firing | Prevents spam while reminding about unresolved issues |

Example Alertmanager config:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

`group_wait` does not replace `for`. Until a rule fires, Alertmanager has nothing to hold. Conversely, raising `group_wait` does not filter transient metric spikes in Prometheus; it only delays the first notification once Alertmanager receives the alert. Never raise `repeat_interval` to hide flapping or mask a bad threshold.

End-to-end time from problem onset to responder notification can include waiting for the next scrape, window accumulation lag, `for` duration, next rule evaluation, `group_wait`, and delivery channel latency. Measure the full path in tests instead of looking only at `for`.

## 9. Handling Missing or Stale Data

An expression returning no series does not mean the service is healthy. If metrics vanish, alerts based on them can drop back to inactive for lack of data. That is a different failure mode from crossing a threshold and requires dedicated detection.

For instance, `up == 0` catches targets Prometheus attempts to scrape but fails on. If the `up` series disappears entirely, check for absence over a time span:

```promql
absent_over_time(up{job="checkout"}[5m])
```

Missing-series rules must match how targets are discovered and expected labels. For business metrics, track last-emission timestamps or separate heartbeats. Distinguish "no requests because traffic is low" from "collector or app stopped exporting metrics."

Never backfill gaps with zero if zero signifies healthy or error-free. Represent and alert on an "unknown" state per a dedicated policy.

## 10. Testing Timing and Recovery Behavior

Before promoting a rule to production, verify both activation and recovery. Minimal test cases include:

1. Metric breaches threshold for less than `for`: alert must not fire.
2. Metric stays above threshold longer than `for`: alert goes pending, then firing.
3. Metric oscillates around threshold: verify whether alert flaps and whether `keep_firing_for` holds appropriately.
4. Severe single event: confirm the alert is not delayed by an unnecessary `for`.
5. Low or zero traffic: check error ratios and volume guards do not hide critical flows.
6. Metric stops arriving or scrape fails: confirm freshness/missing-series alerts trigger.
7. Incident spanning multiple windows: confirm SLO or burn-rate thresholds catch the right severity.
8. Service recovers: confirm alert resolves on time without spamming notifications.
9. Notification pipeline: verify rule, labels, routing, grouping, inhibition, `group_wait`, and final delivery channel.

Prometheus supports rule unit testing via `promtool test rules`. You can feed simulated time series for spikes, sustained failures, oscillations, and recovery to verify expressions and alert states. Also test Alertmanager and downstream receivers in staging to measure end-to-end timing.

## 11. Process for Choosing Timing on a New Alert

When creating an alert, follow these steps:

1. **Identify what to protect:** which SLI, SLO, business flow, data, or resource is at risk?
2. **Determine impact:** is a single occurrence already severe, or does only persistence matter? Are critical users, data, or workflows affected?
3. **Select signal and threshold:** pick a metric representing true meaning, specifying units, volume, and baseline.
4. **Choose measurement window:** ensure enough samples matching the signal's rate of change.
5. **Choose pending duration:** balance noise filtering against permitted response time; consider immediate detection for severe single events.
6. **Choose recovery behavior:** decide whether firing holds, hysteresis, or separate warning/page tiers are needed.
7. **Configure notification timing:** tune Alertmanager grouping and repeat cadence for responders.
8. **Test the full lifecycle:** measure time from event onset to notification receipt and alert resolution.

Every alert annotation should state what condition occurred, how long it persisted, potential impact, and the first action to take. Runbooks should explain how to confirm whether the issue is ongoing or resolved, how to check SLIs/SLOs, and what to do if the signal turns out to be transient.

## 12. Common Mistakes

- **Using overly long `for` on every alert:** delays catching severe outages. Classify by impact and permitted response window.
- **Omitting `for` on every metric:** causes pages on harmless short spikes. Omit wait times only when single events are severe enough or signals are already stabilized.
- **Confusing measurement windows with pending durations:** `[5m]` and `for: 5m` solve different problems; configure and explain them separately.
- **Using `group_wait` to filter metric noise:** Alertmanager delivery delays do not replace Prometheus detection logic.
- **Skipping recovery checks:** alerts can flap firing/resolved or stay firing long after recovery.
- **Relying on ratios at very low traffic:** one failed request creates a 100% rate; inspect counts, volume, and business flows.
- **Ignoring missing data:** vanished series stop expressions from alerting; monitor freshness and absence separately.
- **Not measuring end-to-end:** accurate rules still fail responders if scraping, evaluation, routing, or delivery lags.

## 13. Pre-Release Rule Self-Check

For every alert, be ready to answer:

- Is this a transient signal, a sustained error, or a severe single event?
- Does a single occurrence cause impact, or must it persist over time?
- Are the measurement window, scrape interval, evaluation interval, and `for` aligned?
- Does detection time plus notification time fit inside the SLO response budget?
- How are low traffic, missing metrics, and late data handled?
- Can the alert flap; are firing retention and recovery behaviors clear?
- Who receives the alert, what do they do first, and which runbook guides them?
- Have brief, sustained, oscillating, single-event, and recovery scenarios been tested?

Controlling the distinction between one-off alerts and sustained errors keeps responders focused on actionable issues. Measurement windows and `for` filter brief fluctuations; event-based alerts guard critical situations that cannot wait; state retention curtails flapping; and Alertmanager settings govern batching and delivery. When all layers align with SLOs and user impact, alerting becomes both sensitive enough for early detection and steady enough for on-call trust.
