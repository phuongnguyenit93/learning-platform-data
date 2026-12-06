# Designing State Transitions When Conditions Appear and Disappear

In **DEVOPS_ALERTING_STRATEGY**, an operational alert has a lifecycle that begins when a monitored condition appears, continues while the incident needs attention, and ends when the service recovers or the condition is no longer true. Good lifecycle design helps on-call responders know when to act, avoids pages from short fluctuations, and delivers clear notifications when the incident ends.

An alert rule must answer four questions: what condition starts the alert, how long it must persist before being treated as an incident, what condition confirms recovery, and at which state transitions the system sends notifications. These answers must align with user impact, SLOs, and the on-call team's ability to act.

## 1. Distinguishing Alert State from Notifications

Alert state describes the evaluation result of a monitoring condition. Notification is the action of sending information to a person or receiving system. The two are related but not identical:

- Alert rules evaluate expressions periodically and determine whether an alert is inactive, pending, or firing.
- Alertmanager receives active alerts, groups, deduplicates, routes, and sends notifications.
- When an alert stops being active, Alertmanager can send a resolved notification if the receiver is configured to send end notifications.

An alert transitioning from firing to resolved does not mean the incident is closed in the incident management system. The on-call team may still need to verify impact, finish recovery steps, or update the incident. Similarly, sending a notification does not change the state of the alert rule.

## 2. Basic States of an Alert Rule

In the common Prometheus model, an alert rule has three main evaluation states:

| State | Meaning | Next Transition Conditions |
|---|---|---|
| Inactive | The expression does not return an active alert condition | Transitions to pending when the expression starts evaluating true |
| Pending | The condition is true but has not met the `for` hold duration | Transitions to firing if the condition stays true through `for`; returns to inactive if the condition stops being true |
| Firing | The condition has stayed continuously true for the required duration | Returns to inactive when the condition clears and `keep_firing_for` (if configured) expires |

**Resolved** is usually the end state passed to Alertmanager or recipients after a previously firing alert stops being active. In other UIs or systems, this state may be displayed as a separate state; understand how your platform uses the terminology.

For example, a rule with `for: 5m`:

1. At 10:00, the error ratio exceeds the threshold. The alert moves from inactive to pending.
2. If the error ratio drops below the threshold at 10:03, the alert returns to inactive. No page is sent because the condition did not persist for 5 minutes.
3. If the error ratio remains above threshold through 10:05, the alert moves to firing and can be sent to on-call.
4. When the error ratio recovers, the alert ends according to the resolve condition and `keep_firing_for` if configured.

Lifecycle diagram:

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: Condition starts evaluating true
    Pending --> Inactive: Condition clears before `for`
    Pending --> Firing: Condition stays continuously true for `for`
    Firing --> Inactive: Condition clears and `keep_firing_for` expires
    Inactive --> Pending: Condition reappears
```

The diagram shows the evaluation lifecycle at a high level. Systems may retain transition history or emit a separate resolved event when an alert previously fired.

## 3. Using `for` to Filter Short Fluctuations

`for` is the duration a condition must stay continuously true before the alert moves to firing. It eliminates short spikes caused by sudden load bursts, staggered scrapes, or transient fluctuations.

For example, if the error ratio exceeds 5% for 20 seconds and recovers, `for: 3m` keeps the alert in pending and does not page. Only if the error ratio remains above 5% for 3 full minutes does the alert move to firing.

Choose `for` based on signal characteristics:

- **Fast, severe signals:** total checkout failure, loss of core service connectivity, or data-loss risk may need a very short `for` or no delay.
- **Noisy signals:** CPU, queue length, or error ratios with natural variance may require a hold duration to confirm a trend.
- **SLO signals:** consider measurement windows, burn rates, and impact time. If the query window already smooths data, do not add an overly long `for` that delays alerts too much.

`for` is not a fixed timer from any arbitrary metric sample. The condition must remain true across rule evaluations. If an evaluation fails to satisfy the condition, the pending timer can reset. Therefore, factor in scrape interval, rule evaluation interval, and data latency when estimating actual time-to-page.

## 4. Using `keep_firing_for` to Avoid Premature Resolution

`keep_firing_for` keeps an alert in the firing state for an extra duration after the expression stops evaluating true. It is useful when recovery signals are unstable or metrics oscillate near the threshold, causing alerts to repeatedly fire and resolve.

Example:

- Error condition crosses threshold and lasts for `for: 3m`; the alert begins firing.
- Error ratio dips slightly below threshold for 20 seconds and rises again.
- With `keep_firing_for: 2m`, the alert stays firing during that hold window; a very brief dip does not immediately create a resolve-then-repage cycle.
- If the condition stays normal through the hold duration, the alert finishes.

`for` and `keep_firing_for` address two different moments:

| Parameter | Effect | Question Answered |
|---|---|---|
| `for` | Delays transition to firing | How long must a bad condition persist before waking on-call? |
| `keep_firing_for` | Delays ending firing after condition clears | How long must a good condition remain stable before notifying recovery? |

Do not set `keep_firing_for` overly long just to reduce notification count. If a service has clearly recovered, holding the alert firing too long misleads on-call responders about current status. Choose a duration sufficient to prevent oscillation while matching the service's required stabilization time. This parameter requires a supporting Prometheus version; confirm your deployed version before using it.

## 5. Distinguishing Hold Duration from Hysteresis

`for` filters for a condition staying continuously true over time. `keep_firing_for` delays resolution. Neither fully replaces **hysteresis**.

Hysteresis uses different trigger and recovery thresholds to avoid rapid on/off toggling when a metric oscillates around a single threshold. Example:

- Trigger when CPU exceeds 85%.
- Only consider recovered when CPU drops below 70%.
- Between 70–85%, retain the previous state.

If the same 85% threshold is used for both trigger and recovery, CPU oscillating between 84–86% can cause constant state flips. The gap between the two thresholds creates a stability band.

In expression evaluation systems that do not store prior state, hysteresis must be implemented via stateful logic at the metric/application layer or an explicit alerting platform feature. Never assume two independent alert rules with two thresholds automatically form a safe state machine. Define clearly what holds state, how it resets, and how process restarts are handled.

## 6. Rule Example with Complete Lifecycle

The following example uses a Prometheus alerting rule to detect the 5xx error ratio of the checkout service in production:

```yaml
groups:
- name: checkout-alert-lifecycle
  interval: 30s
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      (
        sum(rate(http_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m]))
        /
        sum(rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    keep_firing_for: 2m
    labels:
      severity: page
      service: checkout
      team: commerce
    annotations:
      summary: "Checkout error ratio exceeded 5%"
      description: "Condition has persisted long enough to require on-call inspection."
      runbook_url: "https://runbooks.example.invalid/checkout"
```

This illustrative rule uses a 5-minute error ratio window, requires the condition to stay true continuously for 3 minutes before firing, and holds firing for an extra 2 minutes after the expression recovers. Values must be tuned to your traffic, SLO, response targets, and Prometheus version. Add a minimum request sample condition and a separate no-data alert so the ratio is not mis-evaluated when the denominator is 0 or metrics disappear.

If an incident requires immediate paging when all requests fail, create a dedicated condition with appropriate sensitivity instead of applying a blanket `for: 3m` to every scenario. Severity and delay durations must reflect real impact.

## 7. Handling No-Data and Query Errors as a Separate Branch

Missing data does not mean the condition has recovered. A query returning an empty vector can make an alert stop evaluating as firing even though the service is actually failing or the metric pipeline has stopped working.

Distinguish at least three situations:

1. **Condition false:** data exists, the query is valid, and values show the service has returned to normal.
2. **No data:** required samples or series are absent to draw a conclusion. This could be because the service has no traffic, targets disappeared, or instrumentation stopped emitting.
3. **Query/evaluation error:** the system could not evaluate the expression due to query errors, timeouts, or datasource failures.

In Prometheus, you can create a separate alert when scrape series stop appearing for a period:

```yaml
- alert: CheckoutMetricsMissing
  expr: absent_over_time(up{job="checkout", environment="production"}[5m])
  for: 1m
  labels:
    severity: warning
    service: checkout
    team: platform
  annotations:
    summary: "Checkout scrape metrics not received"
    description: "Check targets, exporter, scrape config, and telemetry pipeline."
```

This example detects that `up` series did not appear within a 5-minute window. If the target still exists but `up == 0`, a separate rule is needed for scrape failure. In practice, label filters and missing-target detection must match your monitoring topology; `absent_over_time` cannot know an expected target without a way to represent that expectation.

On query errors or no-data, do not send a "service recovered" notification. Route to the team owning telemetry or the observability platform, attaching the query/datasource name and the last data timestamp. If missing data prevents verifying a core service, have an independent verification procedure.

## 8. Controlling Notifications Across State Transitions

When an alert moves to firing, Alertmanager ingests it and decides to send notifications based on routes. When the alert moves to resolved, it can send an end notification if the receiver enables `send_resolved`. Receiver configuration example:

```yaml
receivers:
- name: checkout-oncall
  webhook_configs:
  - url: "https://notify.example.invalid/checkout"
    send_resolved: true
```

The URL is illustrative; production systems must use securely managed endpoints. Never place tokens or credentials inside annotations or public rule files.

Common notification parameters that must be understood properly:

- `group_by`: groups alerts by service, cluster, or incident to avoid sending one notification per instance.
- `group_wait`: wait time to collect new alerts before the first notification, letting related alerts appear together.
- `group_interval`: wait interval before sending the next update for an existing group.
- `repeat_interval`: interval between reminder notifications while an alert stays firing.
- `send_resolved`: whether to send a notification when the alert ends.

These wait intervals control notifications; they do not replace `for` or `keep_firing_for` on the alert rule. `for` determines when the alert begins firing; `group_wait` determines when the alert group is notified. Adding these times without accounting for them can cause on-call responders to receive pages later than the response target.

Keep identifying labels stable throughout the alert lifecycle. If labels change on every evaluation, the system may treat it as a new alert, producing multiple notifications and making incident correlation difficult. Put volatile information like metric values or timestamps in annotations rather than identifying labels unless needed for routing or grouping.

## 9. Reducing Flapping and Avoiding Noisy Notifications

Flapping occurs when an alert repeatedly switches between firing and resolved within a short period. It floods on-call responders with notifications, obscures current status, and risks missing severe incidents.

Appropriate mitigations include:

- Tuning thresholds based on normal metric distributions rather than arbitrary numbers.
- Using `for` to filter short spikes and `keep_firing_for` to prevent premature resolution.
- Using hysteresis when separate trigger and recovery thresholds are needed.
- Choosing appropriate measurement windows and avoiding overly short windows on noisy metrics.
- Using grouping and deduplication to combine alerts from the same incident.
- Choosing an appropriate `repeat_interval` to remind without spamming.
- Tracking flapping alert rates, resolve/re-fire counts, and unactionable notifications.

Do not solve flapping by setting every wait timer to very long durations. That can hide recovery or delay real pages. Identify the source of oscillation: signal, threshold, telemetry lag, changing labels, or notification policy.

## 10. Lifecycle Testing Before Production Rollout

Every alert rule should be tested across state transition scenarios, not just whether the expression evaluates true.

| Scenario | Expected Outcome |
|---|---|
| Condition never crosses threshold | Alert stays inactive, no notification |
| Condition true for shorter than `for` | Alert goes pending then returns to inactive, no page |
| Condition continuously true longer than `for` | Alert moves to firing and sends notification per route |
| Condition recovers stably | Alert finishes after `keep_firing_for` and sends resolved if configured |
| Condition oscillates near threshold | Does not produce dense firing/resolved cycles; hysteresis or hold durations work correctly |
| Metric disappears | No-data/telemetry-missing alert triggers; does not assume service is healthy |
| Query or datasource error | Evaluation error signal emitted and routed to telemetry owner |
| Multiple instances fail together | Notifications are grouped reasonably while preserving affected-scope details |
| Alert stays firing long | Repeated per `repeat_interval` and escalated per on-call policy |

You can test using synthetic data, rule unit tests, or a staging environment. With Prometheus, `promtool test rules` verifies alert state over time-series sample sequences; verify pending start time, firing time, and resolve time. Afterward, test the notification pipeline to the receiving channel, including acknowledgment, escalation, and resolved messages.

Checklist before enabling a rule:

- [ ] Start and recovery conditions are clearly defined.
- [ ] `for` matches noise level and response-time targets.
- [ ] `keep_firing_for` does not hold alerts firing longer than necessary.
- [ ] Hysteresis is present if the metric oscillates near the threshold.
- [ ] No-data and query errors are separated from condition false.
- [ ] Alert has owner, severity, dashboard, and runbook.
- [ ] Grouping, repeat, and resolved notifications are tested.
- [ ] Time from incident onset to on-call page receipt is verified.
- [ ] Flapping measurement and unactionable-alert review are in place.

## 11. Monitoring and Improving the Lifecycle Post-Deployment

After the rule runs in production, track operational metrics of the alerting system itself:

- **Detection time:** from when the real condition appears to when the alert moves to firing.
- **Notification time:** from firing to when the notification is sent and received.
- **Recorded recovery time:** from when the service actually recovers to when the alert resolves.
- **Flapping rate:** how often an alert re-fires shortly after resolving.
- **Unactionable notification rate:** notifications sent that required no action or did not help recipients.
- **No-data rate:** how often the pipeline fails to provide enough data for evaluation.

If alerts frequently fire too late, review `for`, query windows, and evaluation intervals. If alerts resolve too late, review `keep_firing_for` and signal stability. If notifications arrive late even though alerts fired on time, check `group_wait`, routes, receivers, and delivery channels. If data is missing, investigate the pipeline separately instead of loosening service alert thresholds.

A well-designed alert lifecycle gives operations teams a meaningful progression of states: the condition appears, is confirmed over enough time, demands action, and then recovers with evidence. When every state transition has clear rules and notifications, the alerting system becomes more trustworthy and on-call responders can focus on incidents truly affecting users.
