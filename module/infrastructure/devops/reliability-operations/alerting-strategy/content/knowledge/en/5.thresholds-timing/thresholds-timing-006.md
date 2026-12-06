# Reducing Alert Flapping with Distinct Activation and Recovery Thresholds

An operational alert can repeatedly switch between `firing` and `resolved` when a metric oscillates around a single threshold. This phenomenon is commonly called *alert flapping* or *chattering*. On-call responders receive repeated notifications, struggle to tell a new incident from an ongoing one, and may lose trust in the alerting system.

One way to reduce this is to use distinct **activation** and **recovery** thresholds. When a metric worsens, the alert activates only after reaching the activation threshold. When the metric improves, the alert recovers only after dropping well into the safe zone, passing a separate recovery threshold, and staying there long enough. The gap between the two thresholds forms a hysteresis band, keeping state stable during minor signal fluctuations.

In `DEVOPS_ALERTING_STRATEGY`, this technique should be tied to SLIs, SLOs, and user impact. The goal is to trigger alerts on time, keep them active while the issue remains concerning, and end them only once service recovery is sufficiently certain.

## 1. Why a Single Threshold Easily Causes Flapping

Real-world metrics rarely sit still. Latency rises and falls with traffic; queue depth fluctuates with producer and worker cadence; error ratios swing when request counts in a window are small. If the same threshold governs both activation and recovery, even a tiny change near the boundary can toggle the alert state on and off repeatedly.

For example, suppose an alert triggers when p95 latency exceeds 800 ms and resolves immediately when p95 drops below 800 ms. If measurements change as follows:

| Time | p95 | State with a single 800 ms threshold |
| --- | ---: | --- |
| 10:00 | 790 ms | Normal |
| 10:01 | 805 ms | Firing |
| 10:02 | 798 ms | Resolved |
| 10:03 | 812 ms | Firing |
| 10:04 | 799 ms | Resolved |
| 10:05 | 808 ms | Firing |

The responder may receive three pages in a few minutes even though the service is hovering right on the boundary without evidence of stable recovery. If the system sends both firing and resolved notifications, chat channels or pagers become even noisier.

Chattering can stem from several causes:

- Natural metric oscillation around the threshold, especially at low traffic or with too short a calculation window.
- Periodic load swings causing values to cross the threshold repeatedly.
- Small sample counts making error ratios or latency quantiles volatile.
- Irregular arrivals, delayed scrapes, or gaps in the telemetry pipeline.
- Thresholds set too close to normal levels or ignoring real recovery lag.

Before changing thresholds, verify the metric itself has adequate quality. Hysteresis stabilizes state transitions; it cannot fix wrong, missing, or unrepresentative data.

## 2. What Is Hysteresis?

Hysteresis is a mechanism where the current state depends on both the signal value and the previous state. For a metric where higher values indicate worse health, you typically set:

- **Activation threshold** `T_on`: when the metric reaches or exceeds this threshold, the system begins evaluating alert activation.
- **Recovery threshold** `T_off`: when the metric drops to or below this threshold, the system begins evaluating alert resolution.
- **Hysteresis band:** the interval between `T_off` and `T_on`. While the metric sits inside this band, the system retains its prior state.

When degradation corresponds to increasing values:

\[
T_{off} < T_{on}
\]

For example, p95 latency has `T_on = 800 ms` and `T_off = 600 ms`. When the service is normal and p95 climbs to 810 ms, the alert can activate. If p95 later drops to 700 ms, the alert keeps firing because the metric has not dropped below 600 ms. Only when p95 stays at or below 600 ms long enough does the system transition to resolved.

Simplified state diagram for a higher-is-worse metric:

```mermaid
flowchart LR
    N["NORMAL"] -->|"metric >= T_on long enough"| F["FIRING"]
    F -->|"metric <= T_off"| R["RECOVERY_PENDING"]
    R -->|"metric > T_off: reset timer"| F
    R -->|"metric <= T_off long enough"| N
    F -->|"metric inside hysteresis band"| F
    N -->|"metric below T_on"| N
```

When the metric sits between `T_off` and `T_on`, the alert preserves its prior state. The metric must climb past `T_on` to activate; afterward, it must drop past `T_off` and remain there long enough to return to `NORMAL`.

For metrics where lower values indicate worse health, the direction reverses. For example, free disk space: activate when free percentage drops below 10%, and recover only when it rises above 15%. Between 10% and 15%, maintain the current state.

## 3. Building a State Machine for Alerts

To implement this reliably, model the alert as a state machine rather than a single comparison expression. For a higher-is-worse metric, you can use four states:

| State | Meaning | Transition condition |
| --- | --- | --- |
| `NORMAL` | No alert condition present | Metric reaches or exceeds `T_on` -> move to `PENDING` |
| `PENDING` | Activation condition under verification | Metric stays above `T_on` long enough -> move to `FIRING`; drops below `T_on` early -> return to `NORMAL` |
| `FIRING` | Alert is active | Metric drops to or below `T_off` -> move to `RECOVERY_PENDING`; stays higher -> remain `FIRING` |
| `RECOVERY_PENDING` | Recovery condition under verification | Metric stays below `T_off` long enough -> move to `NORMAL`; rises back above `T_off` -> return to `FIRING` |

Inside the band between the two thresholds, the state machine retains its current state. Consequently, a slight dip after firing does not prematurely close the alert. Likewise, a slight rise while normal that stays below the activation threshold does not trigger an alert.

Illustrative pseudocode:

```text
state = NORMAL
activation_timer = 0
recovery_timer = 0

for each evaluation_interval:
    value = current_metric()

    if value is missing or stale:
        activation_timer = NONE
        recovery_timer = NONE
        emit_telemetry_quality_alert()
        continue  # preserve alert state; do not fire/resolve on missing data

    if state == NORMAL:
        if value >= T_on:
            state = PENDING
            activation_timer = now()

    elif state == PENDING:
        if value < T_on:
            state = NORMAL
            activation_timer = NONE
        elif activation_timer is NONE:
            activation_timer = now()
        elif now() - activation_timer >= activation_duration:
            state = FIRING
            send_firing_notification()

    elif state == FIRING:
        if value <= T_off:
            state = RECOVERY_PENDING
            recovery_timer = now()

    elif state == RECOVERY_PENDING:
        if value > T_off:
            state = FIRING
            recovery_timer = NONE
        elif recovery_timer is NONE:
            recovery_timer = now()
        elif now() - recovery_timer >= recovery_duration:
            state = NORMAL
            send_resolved_notification()
```

This pseudocode illustrates the core logic. Production implementations must handle missing metric values, stalled timestamps, evaluator restarts, and durable state storage. Never treat `missing` as a low value to auto-resolve; when data disappears, use a dedicated data-state or telemetry monitoring alert.

For lower-is-worse metrics, activation and recovery comparisons flip. For example, transition from `NORMAL` to `PENDING` when `value <= T_on`, and from `FIRING` to `RECOVERY_PENDING` when `value >= T_off`, where `T_off > T_on`.

## 4. Choosing the Gap Between the Two Thresholds

The separation between `T_on` and `T_off` must be wide enough to ignore normal jitter, yet not so wide that alerts stay firing long after the service has meaningfully recovered.

Consider these factors:

- **Normal noise amplitude:** observe the metric distribution during healthy periods, covering both peak and off-peak hours.
- **User impact level:** determine where experience becomes unacceptable and where it can safely be deemed recovered.
- **SLOs and error budgets:** the activation threshold must catch issues early enough to act; the recovery threshold must avoid closing alerts while the SLO remains threatened.
- **System latencies:** account for scrape interval, evaluation interval, query window, and notification delivery times.
- **Recovery speed:** some metrics naturally decay slowly after an incident ends; understand normal lag before setting recovery thresholds.
- **Cost of repeated alerts:** constant paging causes fatigue, while holding firing too long makes it harder to spot new incidents.

Do not pick the gap by an arbitrary percentage, such as always placing recovery 10% lower. Use historical data to map normal fluctuation bands and test boundary scenarios. You can start with a conservative band, measure chattering frequency and post-recovery firing linger time, and tune from there.

For systems with seasonal or time-of-day load variations, thresholds can derive from time-of-day baselines. However, bound the adjustment range, prevent baselines from learning from ongoing incidents, and retain absolute SLO-protecting limits. Hysteresis does not replace solid baseline definition.

## 5. Combining Hysteresis with Pending Durations

Two thresholds address oscillation in value; pending durations address oscillation in time. Design both:

- **Activation duration:** how long the condition above `T_on` must persist before raising the alert.
- **Recovery duration:** how long the condition below `T_off` must persist before sending resolved.

Example for checkout:

| Parameter | Illustrative value | Purpose |
| --- | ---: | --- |
| p95 activation threshold | Above 800 ms | Identify clear degradation |
| Activation duration | 5 minutes continuously | Filter brief spikes |
| p95 recovery threshold | At or below 600 ms | Confirm return to a healthier band |
| Recovery duration | 10 minutes continuously | Avoid resolving on a brief dip |
| p95 measurement window | 5 minutes | Smooth metric and reduce sample noise |

If p95 stays above 800 ms for 5 minutes, the alert transitions to firing. When p95 drops to 700 ms, the alert stays firing. If p95 drops to 580 ms for 4 minutes and climbs back to 650 ms, the recovery timer resets. Only when p95 remains at or below 600 ms for a full 10 minutes does the alert resolve.

Recovery duration can be longer than activation duration because you need confidence the service has stabilized before closing the incident. However, if recovery duration is too long, alerts remain open after impact has stopped. Measure real recovery times and separate metric recovery lag from when users stop experiencing impact.

## 6. Applying Hysteresis to Lower-Is-Worse Metrics

For metrics such as free disk space, ready workers, or healthy replica percentage, falling values indicate trouble. Here, the activation threshold must be lower than the recovery threshold.

Example tracking free disk percentage:

| Condition | Action |
| --- | --- |
| Free space above 15% | Normal if no alert is open |
| Drops to 10% or lower for 5 minutes | Activate low-space alert |
| Firing and free space rises to 12% | Keep alert open |
| Rises to at least 15% for 10 minutes | Eligible for recovery |
| Disk metric disappears | Mark telemetry unknown and inspect pipeline |

The 10–15% band stops alerts from toggling while usage hovers near 10%. Exact thresholds must consider data growth rate, volume expansion speed, cleanup or resize duration, and workload criticality. If a disk can fill within minutes, add rate-of-growth forecasting alerts instead of waiting solely for a low-space threshold.

Another example is healthy replica ratio: activate below 80%, and recover only once it stays at or above 95% continuously for a defined period. The band keeps firing active while the system recreates replicas.

## 7. Configuration Examples and Prometheus Limitations

Prometheus alerting rules support expression conditions, `for` duration before firing, and `keep_firing_for` to hold an alert firing briefly after the expression stops evaluating true. Example:

```yaml
groups:
  - name: checkout-latency
    rules:
      - alert: CheckoutHighLatency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(http_request_duration_seconds_bucket{
                service="checkout"
              }[5m])
            )
          ) > 0.8
        for: 5m
        keep_firing_for: 10m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Checkout p95 latency is high"
          description: "p95 exceeded 800 ms for at least 5 minutes."
```

In this example, `0.8` corresponds to 800 ms since histogram buckets are in seconds. `for: 5m` requires the expression to stay continuously true before firing. `keep_firing_for: 10m` keeps the alert firing for up to 10 minutes after the expression becomes false, preventing immediate resolution when a condition temporarily disappears. This mechanism does not distinguish a recovered metric from a missing metric; if the series disappears, the alert can also be held for this span and then resolve. Therefore, add separate alerts for missing data and do not rely on `keep_firing_for` to guarantee an alert remains open during telemetry outages.

A key distinction: `keep_firing_for` is a **time-based** hold mechanism, not a separate recovery threshold. Standard Prometheus alerting rules have no `recover_when` field to declare a lower p95 value such as 600 ms. If true dual-threshold hysteresis is required, you need a stateful evaluator/controller that tracks prior state, or a proven equivalent mechanism. Alertmanager handles grouping, routing, inhibition, and notifications; it does not evaluate metric recovery thresholds itself.

A descriptive policy can be written as follows so implementation teams share exact requirements:

```yaml
alert_policy:
  name: CheckoutHighLatency
  metric: checkout_p95_latency_seconds
  activation:
    condition: greater_than
    threshold: 0.8
    for: 5m
  recovery:
    condition: less_than_or_equal
    threshold: 0.6
    for: 10m
  on_missing_data: unknown
```

This YAML describes policy intent, not native Prometheus or Alertmanager configuration. Any execution component must persist state across restarts without losing open alerts, handle missing data cleanly, and emit state-transition notifications exactly once. If choosing `keep_firing_for` instead of a stateful evaluator, document clearly that it provides time-based firing retention rather than enforcing a 600 ms recovery threshold.

## 8. Hysteresis Does Not Replace Other Noise-Reduction Mechanisms

Hysteresis addresses a metric crossing activation and recovery boundaries. It is typically combined with other techniques:

- **Smoothing / rolling windows:** use averages, quantiles, or rates over an appropriate window to dampen single outlier samples. Longer windows steady the signal at the expense of detection latency.
- **`for` or debounce:** require the condition to hold long enough before transitioning states. This filters brief spikes but creates no separate recovery threshold.
- **Grouping and deduplication:** bundle alerts from the same incident and avoid re-sending notifications with identical fingerprints. These cut notification volume without fixing firing/resolved logic.
- **Inhibition:** mute dependent alerts when a root-cause alert already signals a broader outage. Match service, region, and relevant labels accurately.
- **Silence:** pause notifications during controlled maintenance windows. Silences are not a long-term fix for flapping thresholds.

Do not use grouping or inhibition to mask a chattering rule. Fix the rule's conditions and state transitions first, then apply notification-layer noise reduction for correlated alerts.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thresholds set too close together | Minor noise still toggles states | Measure healthy metric distributions and widen the hysteresis band appropriately |
| Recovery threshold too low or too high | Alerts linger after impact ends, or resolve prematurely | Tie recovery thresholds to SLIs/SLOs and observed recovery times |
| `for` duration too short | Brief spikes cause pages | Choose windows and durations from data while still meeting detection targets |
| Recovery duration too long | Alerts stay firing long after service stabilizes | Measure recovery times and calibrate by service tier |
| Treating missing as healthy | Telemetry loss auto-resolves alerts | Use unknown state and dedicated alerts for telemetry pipelines |
| Not persisting state across restarts | Open alerts lose history or transition wrongly | Persist state durably or reconstruct safely from data and alert history |
| Treating `keep_firing_for` as a recovery threshold | Misunderstood behavior and resolved timing | Distinguish time-based retention from value-based hysteresis |
| Inspecting only global aggregates | One region or cohort stays broken while global metrics recover | Evaluate across operationally meaningful dimensions |

## 10. Testing Activation and Recovery Logic

Do not promote hysteresis rules to production based solely on a single normal example. Test state transition paths, especially boundary cases.

For a higher-is-worse metric, your test dataset should include:

1. Value always below `T_on`: alert never activates.
2. Value above `T_on` for less than activation duration: alert does not fire.
3. Value above `T_on` long enough: alert fires exactly once.
4. After firing, value drops yet stays above `T_off`: alert remains open.
5. Value drops below `T_off` for less than recovery duration: alert remains open.
6. Value rises back above `T_off` during recovery window: recovery timer resets and alert stays firing.
7. Value stays below `T_off` long enough: alert resolves exactly once.
8. Metric missing or stale while firing: alert does not auto-resolve merely because data vanished.
9. Evaluator restarts while firing or recovery-pending: state recovers per defined policy.
10. Two separate incidents occur close together: notifications and fingerprints clearly distinguish them.

Also test diurnal/nocturnal cycles, low traffic, new deploys, and regions with differing load. For quantile metrics, ensure sample counts are large enough for p95 to be meaningful. For ratio SLIs, verify zero denominators and retries do not skew results.

After rollout, track at least: firing/resolved transitions over time, alert re-open counts, firing-to-resolved duration, actionable page ratio, and late-detected real incidents. If state transitions drop while detection time exceeds targets, recalibrate the hysteresis band or pending durations.

## 11. End-to-End Example: Stabilizing Checkout Latency Alerts

Suppose checkout has latency and success-rate SLOs. Operations observes p95 latency normally fluctuates between 450 and 650 ms as traffic shifts. When p95 exceeds 800 ms persistently, transaction abandonment rises. When p95 drops below 600 ms, user experience typically returns to acceptable territory.

The team designs the policy:

1. Compute p95 over a 5-minute window, requiring enough requests for a meaningful quantile.
2. Transition alert to firing when p95 exceeds 800 ms continuously for 5 minutes.
3. Keep alert firing while p95 sits in the 600–800 ms band; do not send resolved just because it dipped under 800 ms.
4. Begin recovery verification when p95 is at or below 600 ms, resolving only after 10 continuous minutes in this zone.
5. If p95 rises above 600 ms during recovery wait, cancel the timer and keep the alert open.
6. If p95 data disappears, mark telemetry state unknown and alert the responsible data/observability team.
7. After resolution, continue monitoring SLIs and burn rates to confirm stability, and review the incident if alerts reopen repeatedly.

With this policy, a brief p95 dip from 850 ms to 700 ms does not close the alert. The responder sees one continuous incident and can focus on root cause. Only once p95 enters the healthy band and holds steady does the resolved notification go out. Validate outcomes against real data and tune for SLOs, traffic, deployment regions, and user behavior.

## 12. Key Principles to Remember

- For higher-is-worse metrics, set the recovery threshold lower than the activation threshold; for lower-is-worse metrics, set the recovery threshold higher than the activation threshold.
- Preserve existing state when the metric lies between the two thresholds; this is the core of hysteresis.
- Combine threshold separation with activation and recovery durations to handle fluctuations in both value and time.
- Derive thresholds from SLIs, SLOs, historical data, and user impact; avoid arbitrary ratios across all metrics.
- Distinguish value-based hysteresis from time-based `for`, debounce, and `keep_firing_for`.
- Do not auto-resolve on telemetry loss; unknown data requires its own state and alerts.
- Thoroughly test state transitions, boundary conditions, evaluator restarts, and recovery criteria.
- Evaluate flapping reduction alongside detection latency, open alert duration, and on-call response capability.
