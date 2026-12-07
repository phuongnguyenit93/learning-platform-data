# Inactive, Pending, Firing States and Recovery Conditions

## 1. Crossing a Threshold Does Not Mean an Immediate Notification

Imagine the `checkout` service fails a scrape for 30 seconds and then recovers. If you alert on every single `up=0` sample, on-call engineers may get paged for very brief blips. Conversely, if you wait too long, a real outage can drag on before anyone is alerted.

Prometheus solves this problem with **each alert instance's lifecycle**:

- **inactive**: the alerting expression currently returns no matching element for that label set; that alert is no longer active.
- **pending**: the expression returned an element, yet the wait duration declared in `for` has not elapsed.
- **firing**: the expression has kept returning the element long enough per `for`, or the rule has no `for`; Prometheus can send the firing alert to Alertmanager.
- **resolved**: describes a **transition event from firing back to normal** and the message sent to the notification system; it is not a persistent fourth active state of an alerting rule inside Prometheus.

A firing alert does not necessarily mean an email/Slack/PagerDuty message was sent. Prometheus determines **state**; Alertmanager decides **grouping, routing, delaying, silencing, or sending notifications**.

This lesson belongs to the **Alerting Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The knowledge connects Prometheus operations from scraping, discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, and Grafana to performance and cardinality.

### After This Lesson, You Will Be Able To

1. State the transition conditions between `inactive`, `pending`, and `firing`.
2. Distinguish an expression returning a sample with value `0` from an expression returning an **empty instant vector**.
3. Understand `for`, `keep_firing_for`, and rule group evaluation intervals accurately.
4. Build a timeline from first threshold breach to firing and recovery.
5. Explain when an alert loses state due to label changes or telemetry loss.
6. Distinguish Alertmanager silences/inhibition from recovery rules in Prometheus.
7. Inspect states via Prometheus UI, the `ALERTS` metric, HTTP API, and `promtool`.
8. Design alerts with runbooks, tests, and clear recovery behavior.

## 2. Reading an Alerting Rule Before Looking at the State Machine

Example rules file for the checkout service:

~~~yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Checkout scrape failed on {{ $labels.instance }}"
          description: "Prometheus observed up=0 continuously for at least 2 minutes."
          runbook_url: "https://example.com/runbooks/checkout-scrape"
~~~

The runbook URL is an example that must be replaced with real internal documentation. If your system does not have `job="checkout"`, this selector will produce no alerts.

Structure to read:

| Field | Role |
| --- | --- |
| `groups[].name` | Name of the rule group, not the identity of each alert instance |
| `interval: 30s` | Requests evaluating the group every 30 seconds (where configuration permits) |
| `alert: CheckoutScrapeDown` | Name of the alerting rule, becoming the `alertname` label |
| `expr` | PromQL expression returning an **instant vector** of active conditions |
| `for: 2m` | Must remain active across evaluations for at least 2 minutes |
| `labels` | Additional labels participating in alert identification/routing |
| `annotations` | Descriptive content and runbook URL; not used for instance identity |
| `keep_firing_for` | Optional; holds firing for an extra period after the condition stops holding |

### 2.1. One Rule Can Create Multiple Alert Instances

Suppose the result of:

~~~promql
up{job="checkout"} == 0
~~~

is:

~~~text
up{job="checkout",instance="10.0.1.10:8080"} 0
up{job="checkout",instance="10.0.1.11:8080"} 0
~~~

Prometheus tracks **two separate alert instances**, because their `instance` label sets differ. Each instance has its own pending start timestamp.

For example, the same rule can simultaneously have:

~~~text
checkout/10.0.1.10:8080  firing
checkout/10.0.1.11:8080  pending
checkout/10.0.1.12:8080  inactive
~~~

This is not a contradiction: **state belongs to each resulting label set**, not one mandatory shared state across all targets of a rule.

## 3. How Active Alerts Are Decided: Does the Vector Have Elements?

Prometheus does not evaluate an alert expression as a single global boolean variable. At each evaluation time, it **evaluates PromQL**, then checks **which elements are present** in the resulting instant vector.

### 3.1. Normal Comparison Filters Elements

~~~promql
up{job="checkout"} == 0
~~~

With input:

~~~text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
~~~

the expression returns only:

~~~text
{job="checkout",instance="b"} 0
~~~

Sample `b` **has value 0 yet still triggers the alert**, because it is an element of the result vector. The `up==0` condition already **filtered** for down targets; the retained value is the original sample value.

Distinguish:

- **Element exists**: rule considers it active, even if the sample value equals 0.
- **Empty vector**: no active alert instances from the expression at that tick.

### 3.2. The `bool` Trap: Value-0 Samples Still Create Alerts

A critical mistake:

~~~yaml
# Wrong if you intend to alert only on up=0 targets:
- alert: CheckoutScrapeWrong
  expr: up{job="checkout"} == bool 0
~~~

The expression `up == bool 0` returns:

~~~text
{job="checkout",instance="a"} 0
{job="checkout",instance="b"} 1
~~~

Both elements **are present**, so if used directly as an alert expression, **even healthy `a` can go pending/firing**. In Prometheus alerting, a sample with value 0 **is not treated as false** once the expression has finished evaluating.

Correct way:

~~~promql
up{job="checkout"} == 0
~~~

For ratios/thresholds, also use comparison **without `bool`**:

~~~promql
service:http_5xx_ratio:rate5m > 0.05
~~~

### 3.3. Missing Sample Differs from Value 0

| Scenario | `up{job="checkout",instance="a"}` | `up==0` | Consequence |
| --- | --- | --- | --- |
| Scrape succeeded | Value 1 | Empty vector | Down alert inactive |
| Known target, scrape failed | Value 0 | Has sample with value 0 | Down alert active |
| Target vanished from discovery | May have no sample | Empty vector | Down alert can become inactive |
| Prometheus/query rule error | Did not evaluate successfully | Cannot validly be treated as 0 or empty | Must monitor rule evaluation and monitoring itself |

**Operational risk:** when a target disappears from service discovery, `up == 0` may lose its sample. A previously firing alert can **revert to inactive** even though the target is still not serving traffic. You must have independent missing-target/telemetry alerts if the target is expected to exist.

### 3.4. `absent()` Detects Loss of an Entire Group, Not Individual Replicas

~~~promql
absent(up{job="checkout"})
~~~

This function returns a sample of 1 if **no `up` series exists** for the checkout job at evaluation time. As long as one replica remains up, the whole job is not absent, even if all other replicas disappeared.

For dynamic replica sets, you need inventory/desired replicas or an expected-coverage metric to detect **individual missing entities**. Do not assign `absent(up{job="checkout"})` the meaning "any single Pod disappeared."

## 4. State Machine of Each Alert Instance

### 4.1. Normal Flow

~~~mermaid
stateDiagram-v2
    [*] --> inactive
    inactive --> pending: expr returns element (for > 0)
    inactive --> firing: expr returns element (no for)
    pending --> pending: expr still active, for not yet met
    pending --> firing: expr active for >= for
    pending --> inactive: expr no longer returns element
    firing --> inactive: expr no longer returns element, no keep firing
    firing --> firing: expr still active
    inactive --> [*]
~~~

If `keep_firing_for` is configured, after firing stops matching `expr`, there is a **hold-firing** phase before returning to inactive. That is still **firing**, not a new Prometheus state named "recovering."

### 4.2. Meaning of Each State

| State | Expression at evaluation tick | `for` satisfied? | Can produce firing notification? |
| --- | --- | --- | --- |
| `inactive` | No element for label set | N/A | No new firing sent |
| `pending` | Element present | Not yet | Not yet sent as firing solely due to pending |
| `firing` | Element present long enough, or inside `keep_firing_for` | Yes / no `for` needed | Prometheus can send to Alertmanager |
| "resolved" | Previously firing, now no longer firing | N/A | Can send resolved info depending on pipeline |

Remember **a rule can appear inactive overall** if no pending/firing instances remain, even if many instances fired previously. Expression results vary over time.

### 4.3. State Transitions Are Not SQL Queries Saving Rows

Prometheus does not run a query "select all alert rows and assign states." The rule engine fetches the vector on each evaluation, matches label sets against active alert instances, and updates start timestamps and states.

If a label set disappears once while pending, **the pending streak breaks**. When an element with that same label set reappears on a later evaluation, it typically begins a fresh pending period (barring specially configured mechanisms, never assume pending state is preserved automatically).

## 5. `for`: Waiting for a Condition to Persist Across Evaluations

### 5.1. Timestamp-by-Timestamp Example

Suppose:

~~~yaml
- alert: CheckoutScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
~~~

The rule group has `interval: 30s`, with clock and execution aligned cleanly as shown in the table. The target flips to `up=0` right before the 10:00 evaluation.

| Evaluation tick | `up` value | Result of `up == 0` | State |
| --- | --- | --- | --- |
| 09:59:30 | 1 | Empty | inactive |
| 10:00:00 | 0 | Element present | pending, timer starts |
| 10:00:30 | 0 | Element present | pending, 30s elapsed |
| 10:01:00 | 0 | Element present | pending, 1m elapsed |
| 10:01:30 | 0 | Element present | pending, 1m 30s elapsed |
| 10:02:00 | 0 | Element present | firing, 2m reached |
| 10:02:30 | 0 | Element present | firing |
| 10:03:00 | 1 | Empty | inactive if no `keep_firing_for` |

**Note:** actual evaluation timestamps, jitter, and rule group intervals dictate state update timing. "`for: 2m`" **does not promise exactly 120 seconds from the instant the application actually failed**. You may have to wait for a new scrape to record 0 and the next evaluation cycle to update state.

### 5.2. If the Condition Recovers Before `for` Completes

For example, pending from 10:00, target returns to `up=1` at 10:01:30 before 10:02:

~~~text
10:00:00   pending
10:00:30   pending
10:01:00   pending
10:01:30   inactive (expr has no sample)
10:02:00   inactive
~~~

No firing occurs. If the target fails again at 10:02:30, it begins a **new pending** cycle without adding prior pending time.

`for` helps suppress notifications from transient glitches, though setting it too long delays detection of serious outages. Choose the duration based on business impact, scrape interval, and error budget.

### 5.3. If `for` Is Not Declared

~~~yaml
- alert: CheckoutScrapeDownImmediate
  expr: up{job="checkout"} == 0
~~~

The alert can transition to **firing on the first evaluation returning an element**, without waiting through an extended pending period. For ultra-high-severity incidents this can make sense; for single scrape glitches it easily creates noise.

Do not confuse Alertmanager's `group_wait` with `for`: `group_wait` only delays the **notification**; it does not turn firing into pending inside Prometheus.

## 6. `for` Is Not the PromQL `[5m]` Window

This is a widespread misconception.

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{job="checkout"}[5m]))
    > 0.05
  for: 10m
~~~

There are **two distinct durations**:

1. `[5m]`: on each evaluation, `rate()` uses samples in the **5-minute data window ending at evaluation time**. This is the metric calculation range.
2. `for: 10m`: the expression must continue producing matching elements **across at least 10 minutes of evaluations** before state flips to firing.

Because the `[5m]` window slides with each evaluation time, it can include requests from several minutes earlier. Even after all new requests are healthy, the 5-minute error ratio may stay above 5% for a while before dropping.

### 6.1. Duration Comparison Table

| Parameter | Where? | Controls what? |
| --- | --- | --- |
| `scrape_interval: 15s` | Scrape configuration | Metric collection cadence |
| `evaluation_interval: 30s` | Prometheus global or group interval | Rule evaluation cadence |
| `[5m]` | PromQL range selector | Sample window used for `rate`/`increase` |
| `for: 10m` | Alerting rule | Duration condition must stay active before firing |
| `keep_firing_for: 5m` | Alerting rule | Holds firing after condition last held |
| `group_wait: 30s` | Alertmanager route | Wait before sending a group's first notification |
| `group_interval: 5m` | Alertmanager route | Cadence for checking group updates to send next |
| `repeat_interval: 4h` | Alertmanager route | Re-sends notification when unchanged and interval elapsed |

Therefore **`[5m]` + `for: 10m`** does not automatically mean "exactly 15 minutes after the incident began"; when the condition first holds and evaluates depends on samples inside the window.

### 6.2. Overly Large Rule Intervals Cause Sparse State Updates

If `for: 2m` yet the group evaluates every 5 minutes, the alert may have to wait until an evaluation after **at least 5 minutes** to confirm elapsed time. Setting `for` does not insert extra evaluations in between.

Set the evaluation interval to match desired alert sensitivity without overloading queries with excessive frequency. When a rule group contains expensive queries, monitor execution duration and missed evaluations.

## 7. `keep_firing_for`: Holding Firing When Signals Briefly Drop

### 7.1. When Is It Needed?

A target may oscillate between `up=0` and `up=1`, or an application metric may miss a couple of scrapes while a real incident remains unresolved. Without a damping mechanism, the alert can repeatedly cycle:

~~~text
firing → inactive → pending → firing → inactive ...
~~~

Each return to firing can trigger a new notification and distract on-call engineers. Prometheus provides the `keep_firing_for` option:

~~~yaml
- alert: CheckoutScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
  keep_firing_for: 3m
  labels:
    severity: warning
~~~

It keeps the alert **in the firing state** for up to the configured duration after the expression was last active. If the expression becomes active again during the hold-down phase, the alert continues firing without restarting a pending cycle.

### 7.2. Illustrative Timeline

Suppose firing started at 10:02:

| Timestamp | Expression | State with `keep_firing_for: 3m` |
| --- | --- | --- |
| 10:02:00 | `up=0` element present | firing |
| 10:02:30 | `up=0` element present | firing, updates last-satisfied time |
| 10:03:00 | Empty because `up=1` | still firing, starts hold-down |
| 10:03:30 | Empty | still firing |
| 10:04:00 | Empty | still firing |
| 10:05:00 | Empty | still firing |
| 10:06:00 | Empty | returns to inactive once schedule confirms duration elapsed |
| 10:06:30 | Still empty | inactive |

The table assumes a 30-second evaluation interval, no skipped evaluations, and the last true condition falling near 10:03. If the condition becomes active again before 3 minutes expire, the hold timer resets relative to the new active timestamp.

### 7.3. Distinguishing "Incident Ended" from "Stopped Sending Firing"

With `keep_firing_for`, when `up=1` returns at 10:03:

- The **business expression** no longer reports a scrape failure.
- The **alert state** may remain firing until the hold duration expires.
- **Alertmanager** may continue treating the alert as firing and not send resolved yet.

This is intentional to prevent flapping, but has a side effect: dashboard viewers must know **firing does not necessarily mean the expression currently holds** when keep-firing is configured.

### 7.4. Apply with Caution

Do not set `keep_firing_for` longer than your recovery workflow can tolerate. An alert that has genuinely recovered can remain firing for a while, making on-call engineers think the system has not recovered.

`keep_firing_for` is designed to **hold an already-achieved firing state**, not to shorten `for` or manufacture an alert from a never-active vector. For a pending alert whose condition drops before reaching `for`, never assume `keep_firing_for` promotes pending to firing.

For telemetry-loss alerts, keep-firing can prevent false resolves during a few flaky scrapes, but you still need a separate alert detecting **complete Prometheus or metrics-pipeline outages**.

## 8. Recovery Condition: Expression Returns No Matching Samples

### 8.1. Recovery of a Scrape Down Alert

Rule:

~~~promql
up{job="checkout"} == 0
~~~

For a firing target, once an `up=1` sample is observed and the rule evaluates, the expression filters it out of the vector. If **no `keep_firing_for` is set**, the alert instance returns to inactive on that evaluation.

You **do not** need to declare a separate `up == 1` condition for the rule to resolve itself. Simply **no longer returning the element** is sufficient.

### 8.2. Recovery of a Threshold Alert

Example:

~~~promql
queue_depth{queue="payments"} > 1000
~~~

- When queue depth = 1200, expression returns the element; alert is pending/firing per `for`.
- When queue depth = 900, expression returns an empty vector for that queue; alert becomes inactive if no keep-firing.
- When queue depth = 1000, condition `>1000` is **false**, so no element is returned. It does not need to drop to 999.

A single-threshold alert can oscillate around the 1000 boundary. Use `for`, `keep_firing_for`, or appropriate dual-threshold/hysteresis designs if the workload demands it.

### 8.3. Hysteresis Is Not Built Into Comparisons

Suppose you want firing when queue depth > 1000, yet resolving only after depth < 600. A single `queue_depth > 1000` expression **does not natively provide** two different thresholds.

You can design stateful handling at an appropriate layer, recording rules/windows, or multi-signal rules, but test carefully. Do not claim `keep_firing_for` is **value-based** hysteresis: keep-firing holds for **time**, rather than waiting for the gauge to drop below 600.

### 8.4. When Data Vanishes, Alerts Can "Resolve" Falsely

Example high-latency alert:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
) > 0.5
~~~

If the histogram disappears from scrapes or a group stops receiving samples, the expression can return **empty**, making the alert inactive. That **does not prove latency improved**. Monitor alongside:

~~~promql
up{job="checkout"} == 0
~~~

and rules detecting missing metrics/targets such as:

~~~promql
absent(up{job="checkout"})
~~~

or an inventory of services required to emit telemetry.

**Distinguish three conclusions:**

- Threshold no longer breached **and data remains complete**: evidence of recovery.
- Threshold no longer breached because **there are no requests**: SLO may lack enough observations to conclude.
- Threshold has no samples because **telemetry is missing**: no evidence the application is normal.

## 9. Alert Identity Is Based on Labels, Not Sample Values

### 9.1. One Alert Instance Is One Label Set

Suppose rule:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: |
    sum by(cluster, service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by(cluster, service) (
      rate(http_requests_total[5m])
    )
    > 0.05
  for: 10m
  labels:
    severity: warning
    team: payments
~~~

Output includes:

~~~text
{alertname="HighCheckoutErrorRatio",cluster="prod",service="checkout",severity="warning",team="payments"}
~~~

Labels from the expression and `labels:` identify the alert instance (along with `alertname`). They must stay **stable** if pending/firing state is to be tracked continuously.

### 9.2. Pitfall: Injecting `$value` Into Labels

Do not do this:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: service:http_5xx_ratio:rate5m > 0.05
  for: 10m
  labels:
    severity: warning
    current_ratio: "{{ $value }}"
~~~

Because the error ratio usually changes on every evaluation, the `current_ratio` label changes too. Prometheus can treat that as a **new alert instance**, resetting `for` or producing a chain of distinct identities.

**Better:** keep labels stable and move dynamic values to annotations:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: service:http_5xx_ratio:rate5m > 0.05
  for: 10m
  labels:
    severity: warning
    team: payments
  annotations:
    summary: "Error ratio exceeded threshold"
    current_ratio: "{{ $value }}"
~~~

Annotations describe state without participating in alert identity the way labels do.

### 9.3. Losing Labels After Aggregation Also Affects Identity

When using:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

the result **no longer has** the `instance` label. In annotations, `{{ $labels.instance }}` will have no meaningful value to render.

If you want alerts by cluster and service, keep both labels in `sum by(cluster,service)`. Never keep per-request labels like `user_id` just for detailed notifications; high cardinality will spawn thousands of alert instances.

### 9.4. Label Changes During Rollouts

When pod labels change after a deployment, a pending alert for `instance="pod-old"` can vanish; a new pending alert for `instance="pod-new"` starts from scratch.

If the goal is alerting **service-wide**, aggregate to a stable label set like `cluster,namespace,service`. If the goal is **a specific Pod**, keep `instance/pod` and accept that instance lifecycles reset across rollouts.

Prometheus external labels also matter when Alertmanager identifies/deduplicates alerts across replicas; design HA labels intentionally rather than stripping all source labels and colliding two distinct incidents into one identity.

## 10. Differences Between Prometheus and Alertmanager

A common operational mistake: an engineer looks at the Alertmanager UI and concludes "Prometheus isn't firing" just because no Slack message arrived. These are two independent layers:

~~~mermaid
flowchart LR
    A["Scrape → TSDB"] --> B["PromQL expression"]
    B --> C["Prometheus rule engine<br/>inactive / pending / firing"]
    C -->|"firing / resolved"| D["Alertmanager"]
    D --> E["Group / Route / Deduplicate"]
    E --> F["Silence / Inhibition"]
    F --> G["Receiver<br/>Slack, email, pager"]
~~~

### 10.1. Alertmanager Does Not Decide `pending`

Pending belongs to Prometheus rule evaluation and `for`. Alertmanager primarily receives **firing/resolved** and handles notification delivery. Therefore, do not edit `group_wait` hoping to shorten pending time.

### 10.2. `group_wait`, `group_interval`, `repeat_interval`

| Alertmanager setting | Meaning |
| --- | --- |
| `group_wait` | Waits before sending the first notification of an alert group |
| `group_interval` | Cadence for checking changes in the group to send updates |
| `repeat_interval` | Re-sends notifications for an unchanged group after the interval |
| `send_resolved` | Receiver option; enables sending notifications when alerts resolve |
| Silence | Suppresses notifications matching matchers for an active window |
| Inhibition | Suppresses notifications for an alert when another alert matches an inhibition rule |

These timings **do not change** Prometheus's expression/`for`. Notifications can be delayed, grouped, or withheld even while the Prometheus alert is firing.

### 10.3. Example: Firing Yet No Notification Yet

Suppose:

~~~text
10:02:00 Prometheus transitions alert to firing
10:02:00 Alertmanager receives firing
group_wait: 30s
10:02:30 If alert still warrants notification, group can send for the first time
~~~

If the alert already resolved before `group_wait` ended, Alertmanager may **send no initial notification** for that alert. This is intentional noise reduction, not proof that Prometheus never fired.

### 10.4. Silence and Inhibition Are Not Recovery

An alert can stay firing in Prometheus while:

- Alertmanager has a silence for `service="checkout"` during maintenance.
- Alertmanager inhibition suppresses downstream alerts because a cluster-down alert is firing.
- A route lacks a valid receiver or notification delivery fails.

When the silence expires, the alert can be sent again if still firing. **Never claim an incident is resolved** just because Alertmanager is not sending notifications.

### 10.5. Resolved Notification Differs from Inactive State

Prometheus transitions an alert back to inactive when the condition stops holding and any keep-firing ends. Alertmanager must receive the end-of-alert update to dispatch a resolved notification if configured on the receiver. Resolved notifications can arrive late or be omitted per configuration; they do not create a new pending or firing state.

## 11. Easily Misunderstood Scenarios: Flapping, Missing Telemetry, Zero Traffic

### 11.1. Flapping Around a Threshold

With rule:

~~~promql
queue_depth{queue="payments"} > 1000
~~~

and samples:

~~~text
09:00  1200  active
09:01   950  inactive
09:02  1050  active
09:03   990  inactive
~~~

If `for: 5m`, it never fires because it never stays active long enough. If it was already firing and `keep_firing_for: 3m`, state can remain firing across brief dips below threshold.

**Recommendation:** choose windows/hysteresis tailored to the workload; avoid using long keep-firing solely to "smooth jitter" when the metric or threshold itself is poorly chosen.

### 11.2. Losing All Targets of a Job

~~~promql
up{job="checkout"} == 0
~~~

is insufficient to detect that the checkout job was **dropped from discovery**. Add:

~~~promql
absent(up{job="checkout"})
~~~

with an appropriate `for`, or inventory/expected replica metrics when monitoring individual services/targets.

### 11.3. Service Receiving No Requests

Example error-ratio alert:

~~~promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
> 0.05
~~~

When a service receives no requests, the denominator may be 0 or absent; the result is not necessarily ratio 0. The service might also not have created 5xx series yet. Never interpret an empty vector as "0% errors" without checking total traffic and availability.

An expression that alerts only when traffic is large enough:

~~~promql
(
  (
    sum by(service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by(service) (
      rate(http_requests_total[5m])
    )
  ) > 0.05
)
and on(service)
(
  sum by(service) (
    rate(http_requests_total[5m])
  ) > 1
)
~~~

The 1 request/s threshold is illustrative only. Target/telemetry presence and health must still be monitored separately.

### 11.4. Histogram p95 Loses Data After a Rollout

A rule:

~~~promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
) > 0.5
~~~

can lose samples if classic buckets disappear, the collector changes format, or the query lacks data. The p95 alert can go inactive **without proving latency recovered**. Combine with target counts, metric presence checks, and histogram schema compatibility checks.

### 11.5. Alerts on Recording Rules Depend on Data Writing

If an alert uses:

~~~promql
service:http_5xx_ratio:rate5m > 0.05
~~~

then the `service:http_5xx_ratio:rate5m` recording rule must evaluate successfully and have timely data. If the recording rule fails, loses series, or lags, the alert can be affected without reflecting real service health.

Monitor rule evaluation errors/missed evaluations and inspect raw rules whenever recording outputs vanish.

## 12. Observing State Directly in Prometheus

### 12.1. In the UI

In the Prometheus UI:

1. Open **Alerts** to see rules and currently **pending** or **firing** alert instances.
2. Inspect labels to identify the affected instance/service.
3. View `expr` and test it in **Query/Table**.
4. Check `for`, `keep_firing_for`, and the current evaluation.
5. For rule errors, inspect **Rules**, logs, and evaluation status instead of treating No data as recovery.

The Prometheus UI shows state managed by the **rule engine**, which differs from results after Alertmanager routing/silences.

### 12.2. The Synthetic `ALERTS` Metric

Prometheus generates synthetic series for active alerts:

~~~promql
ALERTS{alertname="CheckoutScrapeDown"}
~~~

Example:

~~~text
ALERTS{alertname="CheckoutScrapeDown",alertstate="pending",instance="a",job="checkout",...} 1
ALERTS{alertname="CheckoutScrapeDown",alertstate="firing",instance="b",job="checkout",...} 1
~~~

Series have sample value **1** while the alert is in the corresponding pending/firing state. When that state ends, the series is marked stale. Do not rely on `ALERTS` having a 0 sample as a persisted inactive state.

Count firing alert instances by name:

~~~promql
count by(alertname) (
  ALERTS{alertstate="firing"}
)
~~~

If no alerts are firing at all, `count by(alertname)` may return an empty vector rather than generating a list of every alertname equal to 0.

### 12.3. HTTP API

Common endpoints:

~~~bash
# Alert instances currently observed by Prometheus.
curl --get 'http://127.0.0.1:9090/api/v1/alerts'

# Rule groups, expressions, and alerts.
curl --get 'http://127.0.0.1:9090/api/v1/rules'
~~~

Filter responses with `jq`:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts[] | {labels, state, activeAt, value}'
~~~

These are example URLs when Prometheus is reachable on loopback; in production use proper URLs/TLS/auth. Never commit tokens/sensitive details in scripts or public dashboards.

JSON/API fields can vary by version and endpoint; confirm schemas against the Prometheus docs for your deployed release.

### 12.4. Monitoring the Rule Engine Itself

Internal Prometheus rule-evaluation metrics help identify failures:

~~~promql
prometheus_rule_evaluation_failures_total
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

Verify **actual labels of your Prometheus version** before building alerts, and apply `rate()` to failure counters when needed:

~~~promql
sum by(rule_group) (
  rate(prometheus_rule_evaluation_failures_total[5m])
)
~~~

The expression illustrates aggregation if real series carry `rule_group`; across deployments the label might be `rule_group` or another name, so check actual data before adopting verbatim.

A Prometheus server that stops running cannot evaluate its own rules; cross-monitoring/HA must be designed separately.

## 13. Testing an Alert Lifecycle Before Deployment

### 13.1. Syntax Checking

Use `promtool`:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

This checks rules formatting/syntax, **not** whether the alert transitions states properly on real data or matches expected label sets.

### 13.2. State Testing Example with `promtool test rules`

Suppose `checkout.rules.yml` defines a simple test rule:

~~~yaml
groups:
  - name: checkout-alert-tests
    interval: 1m
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout scrape failed"
~~~

Illustrative test file `checkout.test.yml`:

~~~yaml
rule_files:
  - checkout.rules.yml
evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '1x1 0x5 1x3'
    alert_rule_test:
      # Samples at 0m, 1m are 1; at 2m..7m are 0.
      # 3m: only active since 2m, not yet at for: 2m.
      - eval_time: 3m
        alertname: CheckoutScrapeDown
        exp_alerts: []

      # 4m: condition still active, 2m reached from 2m.
      - eval_time: 4m
        alertname: CheckoutScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: a
              severity: warning
            exp_annotations:
              summary: "Checkout scrape failed"

      # 8m: up returned to 1, no keep_firing_for configured.
      - eval_time: 8m
        alertname: CheckoutScrapeDown
        exp_alerts: []
~~~

Run:

~~~bash
promtool test rules checkout.test.yml
~~~

Test notation rule: `1x1` creates **two** samples of 1 at 0m, 1m; `0x5` creates **six** samples of 0 from 2m to 7m; `1x3` creates **four** samples of 1 from 8m to 11m.

The test at 3m sees no **firing** alert because it is still pending; `alert_rule_test` checks **firing alerts**, so an empty `exp_alerts` does not mean the rule was never active. At 4m the alert fires; at 8m it has recovered so it is no longer firing.

This unit test follows Prometheus's test format; if running an older `promtool`, verify syntax/semantics against the version bundled with your Prometheus.

### 13.3. Critical Additional Scenarios to Test

1. **Condition recovers before `for`**: never fires.
2. **Condition persists past `for`**: fires at the first evaluation meeting the duration.
3. **Sample drop mid-pending**: pending resets if the instance is inactive at that evaluation.
4. **Target disappears from discovery**: `up==0` loses samples; a separate absence alert is needed.
5. **`keep_firing_for`**: firing is held across a short gap and resolves after the hold period.
6. **Labels change**: e.g., `instance` changes after rollout; old and new instances have separate lifecycles.
7. **No traffic**: error-ratio denominator missing/0; confirm no-data is not treated as healthy.
8. **Alertmanager silence/grouping**: firing in Prometheus while notifications are handled as configured.
9. **`==`/`>` boundaries**: does a value exactly equal to threshold remain active?
10. **Rule evaluation failure**: verify monitoring catches rule engine failures.

### 13.4. Controlled Practice

Never intentionally take down a production target just to test an alert without safe test environments and procedures. Run unit tests or staging first, then observe real state using a test rule with a dedicated safe receiver.

## 14. Runbook: "Alert Not Firing" and "Alert Not Resolving"

### 14.1. When Alert Does Not Fire Despite Metric Crossing Threshold

Check in order:

1. **Is the rule loaded?** Inspect Prometheus UI / Rules and `promtool check rules`.
2. **Are evaluations succeeding?** Check errors/last evaluation and logs.
3. **Does the expression return elements?** Run the exact expression in Table mode at the same evaluation time.
4. **Is the label set stable?** Avoid dynamic labels changing identity every tick.
5. **Has `for` elapsed?** Use the evaluation timeline rather than guessing from deploy time.
6. **Is the metric stale/missing?** Check `up`, target discovery, and individual selectors.
7. **Is there a vector matching mismatch?** Both sides have samples individually yet division is empty due to differing labels.
8. **Was `bool` misused?** That usually causes **too many** firing alerts, yet still check.
9. **Firing in Prometheus yet no notification?** Investigate Alertmanager routes/silences/inhibition instead of editing `for`.

### 14.2. When Alert Keeps Firing Even After App Recovers

1. Check the expression at **actual** evaluation time (not just an app healthy indicator).
2. With `rate(...[5m])`, old error data remains in the sliding window; the threshold may still be exceeded.
3. Check `keep_firing_for`: the alert may be firing due to the hold timer even though the expression is empty.
4. Check annotations and labels: which alert instance are you viewing? One Pod may be healthy while another still errors.
5. Confirm Prometheus has ingested fresh scrapes, not merely that the app restarted.
6. If Prometheus is inactive yet Alertmanager still reports firing, check resolved-update pipeline, connectivity, and receiver.
7. If "repeat" notifications continue arriving, inspect Alertmanager `repeat_interval` and resolved routing.
8. With replicated Prometheus, check whether another replica is still sending firing.

### 14.3. When Alert "Clears" Automatically Yet the Incident Persists

This is typically **missing data** or changed labels:

- Target vanished from discovery so `up==0` has no elements.
- Metric was renamed or histogram buckets changed after rollout.
- Vector matching dropped series on numerator/denominator.
- Counter reset / recording rule stopped updating, leaving expression empty.
- Old Pod replaced by new Pod with a different instance label.
- Query `namespace`/`job` matcher no longer matches.

Distinguish **condition no longer holds** from **unable to measure condition**. For critical signals, also design **missing-telemetry** alerts.

## 15. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Rule has `for: 5m` yet not firing 5m into outage | Scrape/eval detected late, evaluation schedule not met yet | Check pending start time and evaluation interval |
| Alert goes pending then inactive when metric spikes briefly | Condition didn't stay active for `for` | Review metric window and suitable threshold |
| Alert firing on `up=1` target | Used `up == bool 0` as expression | Use `up == 0` to filter |
| `up==0` fails to alert when target deleted from discovery | `up` series no longer exists | Add absent / expected inventory |
| Alert becomes inactive during a real outage | Metric/recording output vanished or labels changed | Monitor no-data and labels; never treat empty as recovered |
| Alert fails to resolve after threshold returns to normal | `keep_firing_for` active or range window retains old errors | Inspect timer, expression, and fresh data |
| Alert spawns many instances with same name | One rule generates one alert per label set | Choose aggregation and grouping per service/instance |
| Alert never reaches `for` | Put `$value` or fluctuating timestamp in labels | Move dynamic values to annotations |
| Missing `$labels.instance` | `sum by(service)` stripped `instance` | Use labels actually present in output |
| No Slack when Prometheus is firing | Alertmanager `group_wait`, silence, inhibition, or route error | Inspect Alertmanager separately |
| Resolved notification missing | Receiver doesn't send resolved, keep-firing active, or pipeline lag | Check `send_resolved` and connectivity |
| p95 alert empty after rollout | Histogram missing/mismatched, query empty | Diagnose histogram and missing telemetry |
| Ratio alert not firing when service has no traffic | No valid denominator or missing numerator | Monitor availability/traffic separately |
| Alert rule group overly expensive | High metric cardinality, long rate windows, many rules | Use recording rules sensibly, reduce dynamic labels |
| `ALERTS` lacks inactive samples | Synthetic series go stale when inactive | Use Alerts UI or rule definitions to view all rules |
| Firing count shows No data | No `ALERTS{alertstate="firing"}` samples | Understand empty vector vs. alert count 0 |
| UI query works yet rule still fails | Query ran at different evaluation time/labels or rule failed to load | Compare exact `expr`, rule execution, and timestamps |
| Prometheus down yet emits no alert about itself | Rule engine also stopped | Cross-monitor / HA outside Prometheus |
| Silenced alert assumed recovered | Silence only suppresses notifications | Check Prometheus state and actual metrics |
| Alert constantly flapping | Threshold near noise, unstable scrapes, or unsuitable keep-firing | Adjust metric window, `for`, keep-firing, runbook |
| `promtool check rules` PASS yet alert still wrong | Syntax check differs from behavior check | Write unit tests and verify on real data |

## 16. Self-Assessment Exercises with Answers

### Exercise 1 — Inactive Condition

Rule `up{job="checkout"} == 0`, target has `up=1`. What is that alert instance's state?

**Answer:** inactive, because normal comparison filtering **returns no sample** for this target.

### Exercise 2 — What Does Value 0 Mean?

Rule `up == 0` returns an element with sample value=0. Does that element fail to trigger the alert?

**Answer:** No. Alerts activate on **vector element presence**. Value 0 is the original `up` value that passed the `==0` filter.

### Exercise 3 — The `bool` Trap

Why can `up == bool 0` alert even on healthy targets?

**Answer:** It returns sample 0 for healthy targets (still present) and 1 for failing targets. Alert rules do not treat sample 0 as "false" after expression evaluation; use `up==0` to filter.

### Exercise 4 — Pending Timeline

Group interval=30s, `for:2m`, expression first turns active at 10:00 and remains continuously active. When can it fire?

**Answer:** at the **10:02** evaluation in the example's ideal schedule; in reality it depends on scrape/evaluation scheduling and is not exactly two minutes from application failure.

### Exercise 5 — Interrupted Pending

Expression is active for 1 minute 30 seconds, then empty for one evaluation, then active again. With `for:2m`, does pending time accumulate?

**Answer:** No. The instance drops out of pending when inactive; next time it starts a fresh pending period for that label set.

### Exercise 6 — Recovery Without Keep-Firing

Alert is firing, target `up` flips from 0 to 1 and the rule evaluates. Without `keep_firing_for`, what happens?

**Answer:** The element leaves the expression vector and the alert instance returns to inactive on that evaluation.

### Exercise 7 — Hold-Firing Duration

Alert is firing, `keep_firing_for: 3m`, and expression stays empty continuously starting at 10:03. When does firing end?

**Answer:** at the first evaluation after the 3-minute hold expires from when the condition last held, roughly **10:06** in the ideal timeline.

### Exercise 8 — `[5m]` and `for:10m`

Are they the same? Can the sum be called "a 15-minute wait"?

**Answer:** No. `[5m]` is the sample window used to compute the metric; `for:10m` is how long the expression must stay active. The two durations do not automatically add into an exact waiting time.

### Exercise 9 — Resolved in Alertmanager

Prometheus already switched to inactive, yet on-call has not received a resolved notification. Is Prometheus still firing?

**Answer:** Not enough evidence. Check Prometheus state separately; Alertmanager has `group_interval`, receiver `send_resolved`, and notification mechanisms, so resolved messages can be delayed or omitted.

### Exercise 10 — Changing Labels

Rule has `for:10m` and label `current_error_ratio="{{ $value }}"`. Value changes every minute. What happens?

**Answer:** Changing labels create different identities, repeatedly restarting pending. Put dynamic values in `annotations`.

### Exercise 11 — One Pod Disappears

Job has three Pods a, b, c; c vanishes from discovery while a/b stay `up=1`. Does `absent(up{job="checkout"})` return 1?

**Answer:** No. Selector still has series a/b. Use expected inventory/replica metrics when detecting individual missing Pods.

### Exercise 12 — Unit Test Firing

Rule `for:2m`, metric `up=0` from 2m to 7m, returning to 1 at 8m. At 3m, 4m, 8m, is the alert firing?

**Answer:** At 3m not firing (pending); at 4m firing; at 8m not firing assuming no `keep_firing_for`.

### Exercise 13 — Firing Yet Silenced

Alertmanager silences `service="checkout"` while the Prometheus rule is firing. Is the incident resolved?

**Answer:** No. Silences suppress notifications per matcher and **do not alter** Prometheus state.

### Exercise 14 — Missing p95 Data

P95 rule stops firing after deploy, p95 expression returns an empty vector, and exporter `up` also disappeared. Can you conclude latency improved?

**Answer:** No. That indicates lost telemetry/target or metric changes, requiring separate investigation and missing-data alerts.

## 17. Alert Lifecycle Operations Checklist

- [ ] Clearly define the metric/condition the alert must detect.
- [ ] Verify the expression as an **instant vector** at evaluation time.
- [ ] Understand sample value 0 differs from **no sample**.
- [ ] Never use `bool` comparisons directly for threshold-filtering alerts.
- [ ] Distinguish `inactive`, `pending`, `firing`, and resolved messages.
- [ ] Choose `for` based on how long an outage may persist before firing.
- [ ] Check scrape interval, rule group interval, and range selector `[5m]`.
- [ ] Understand `for` counts consecutive active evaluations and does not accumulate across gaps.
- [ ] Use `keep_firing_for` only to hold firing over brief noise; accept delayed resolves.
- [ ] Never treat keep-firing as **value-based** hysteresis.
- [ ] Test both recovery before `for` and recovery after firing.
- [ ] Test absent metrics, staleness, label changes, and targets disappearing from discovery.
- [ ] Monitor missing telemetry separately from business threshold breaches.
- [ ] Use stable labels for alert identity and routing.
- [ ] Put `$value` and time-varying details into annotations.
- [ ] Keep `cluster,service,namespace` labels properly when alerting per service.
- [ ] Prevent high-cardinality request/user IDs from spawning excessive alert instances.
- [ ] Understand Alertmanager routes/silences/inhibition/`group_wait` do not alter pending/firing.
- [ ] Verify `send_resolved` and receiver health when recovery notifications are required.
- [ ] Inspect Alerts/Rules UI, `ALERTS`, and HTTP API when debugging.
- [ ] Monitor rule evaluation failure health and monitor Prometheus itself externally.
- [ ] Run `promtool check rules` and `promtool test rules` before production.
- [ ] Give every alert a clear owner/severity, annotations, and a runbook.
- [ ] Equip critical alerts with tests covering thresholds, pending, firing, recovery, and data loss.
- [ ] Cross-check application health against actual metrics rather than relying solely on notifications.

**Key takeaway:** An alerting rule does not evaluate "true/false" like an ordinary `if` statement. It produces an **instant vector of active elements**. When an element first appears, the alert enters **pending** if `for` is set; it becomes **firing** once the condition holds long enough. When the element vanishes, the alert returns to **inactive**, unless it was already firing and is held by `keep_firing_for`. "Resolved" is a forwarded recovery notification, **not a peer active state alongside pending/firing**. Alertmanager governs **notifications**, while alert reliability hinges on PromQL expressions, label identity, and distinguishing data loss from true recovery.

## References

- [Prometheus — Alerting rules: for, keep_firing_for, labels, and annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Unit testing for rules: promtool test rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules and promtool check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — PromQL operators: comparison, bool, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL basics: instant vectors, range selectors, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alertmanager concepts: grouping, silences, inhibition](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager configuration: group_wait, group_interval, repeat_interval](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus — HTTP API: alerts and rules](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/)
