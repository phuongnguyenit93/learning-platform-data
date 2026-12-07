# `for` and `keep_firing_for` in Controlling Flapping Alerts

A pod becomes slow for 40 seconds, recovers, and then slows down again for 20 seconds. If a Prometheus alert immediately switches **Firing** and **Resolved** on every fluctuation, on-call engineers receive a noisy stream of hard-to-handle notifications. Conversely, requiring a condition to persist for too long risks missing a critical outage when it matters. The two properties <code>for</code> and <code>keep_firing_for</code> solve **opposite sides** of this problem: **waiting before alerting** and **waiting before concluding recovery**.

Within the **Alerting Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson explains the alert lifecycle from PromQL, rule evaluation, and Pending/Firing states through Alertmanager, Grafana, and runbooks. Examples use API services, scraped metrics, Counters/`rate`, histograms, recording rules, labels, and TSDB so you can pinpoint exactly when an alert opens, holds, closes, and why a graph turning "green" does not guarantee the alert is Resolved.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain <code>for</code> and <code>keep_firing_for</code> accurately, including when their timers start and what they apply to.
2. Distinguish **Inactive**, **Pending**, **Firing**, and **Held Firing** phases right after a condition clears.
3. Hand-calculate timelines across <code>evaluation_interval</code>, including interrupted conditions, recurrences, and hold-time expiration.
4. Know that <code>for</code> is not the `rate()` window, and <code>keep_firing_for</code> is not Alertmanager's <code>repeat_interval</code>.
5. Design stable alert labels to avoid creating new alerts just because an instance/route/value changes.
6. Recognize false resolutions caused by lost scrapes, staleness, missing data, or Counters needing enough samples.
7. Write and test alerting rules with PromQL, <code>for</code>, <code>keep_firing_for</code>, labels, and annotations.
8. Inspect state via Prometheus UI/API and <code>ALERTS</code>, and spot errors when rules miss their evaluation schedule.
9. Pick durations matched to incident severity—reducing alert fatigue without hiding real faults.
10. Separate Prometheus responsibilities from Alertmanager grouping, deduplication, inhibition, silences, and notification policies.

## 2. Concise Definition and First Configuration

Valid YAML rule example:

~~~yaml
groups:
  - name: api-latency
    interval: 1m
    rules:
      - alert: ApiMeanLatencyHigh
        expr: |
          service:http_request_duration_seconds:mean5m{
            service="checkout", environment="prod"
          } > 0.5
        for: 5m
        keep_firing_for: 3m
        labels:
          severity: warning
          owner_team: checkout
        annotations:
          summary: "High mean latency on {{ $labels.service }}"
          description: "Check checkout service, source data, and recent fluctuations."
~~~

Here <code>service:http_request_duration_seconds:mean5m</code> **is a hypothetical recording metric** created beforehand to return 5-minute mean latency in seconds; this name **does not exist automatically** in Prometheus. Without a pre-recorded metric, replace it with PromQL computing mean duration properly as in Section 13.

- <code>expr</code>: on each evaluation, Prometheus receives the **present vector elements** after applying the condition. Each resulting label set corresponds to one alert instance.
- <code>for: 5m</code>: an instance must **keep appearing with the matching condition across evaluations** for 5 minutes before becoming Firing. While waiting, it stays **Pending**.
- <code>keep_firing_for: 3m</code>: **after already Firing**, if the condition no longer holds, Prometheus **continues holding the Firing state** for an additional configured duration. Current Prometheus begins counting the hold window at **the first evaluation where that element is no longer seen**; thus the Resolved timestamp is quantized to the evaluation schedule, so do not simply add/subtract from the last raw sample.
- If <code>for</code> is omitted, the alert becomes Firing on **the first evaluation satisfying the condition**.
- If <code>keep_firing_for</code> is omitted, Firing ends on **the first evaluation where the condition stops holding**.

**Do not invert their roles:** <code>keep_firing_for</code> **never helps a Pending alert bypass the <code>for</code> requirement**. It only applies after the instance has entered Firing.

Official documentation: [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## 3. State Model of an Alert Instance

~~~mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr returns element / for > 0
    Inactive --> Firing: expr returns element / for = 0
    Pending --> Firing: element persists for >= for
    Pending --> Inactive: element disappears before for
    Firing --> Firing: expr still true
    Firing --> Hold: expr false / keep_firing_for > 0
    Firing --> Inactive: expr false / keep_firing_for = 0
    Hold --> Firing: expr becomes true again before expiry
    Hold --> Inactive: keep_firing_for expired and expr still false
    Hold --> Hold: expr still false, not yet expired
~~~

**Note:** <code>Hold</code> in the diagram is an **illustrative name for analysis**. Prometheus **does not have a separate <code>alertstate="hold"</code> value**; a held alert still appears as <code>Firing</code>. Useful visible states in UI/state series remain **Pending** and **Firing**; when inactive, the instance leaves the active alerts set.

| State | Current PromQL condition | <code>for</code> status | Observable Prometheus state |
|---|---|---|---|
| Inactive | No matching element | Not started / wait progress cleared | Not present in active alerts |
| Pending | Matching element present | Duration not yet reached | <code>pending</code> |
| Firing | Matching element present | Duration met or <code>for: 0s</code> | <code>firing</code> |
| Held Firing | Temporarily no matching element | Previously Firing, within <code>keep_firing_for</code> | **Still <code>firing</code>** |
| Resolved / inactive | Condition cleared and hold time elapsed | No longer active | Alertmanager may receive end event |

"Resolved" in Alertmanager or Grafana represents the end of an alert; it does **not** mean all raw samples are healthy or verified recovered by an independent health check.

## 4. Timeline 1: <code>for</code> Blocks Noise at the Start

Assumption:

~~~yaml
global:
  evaluation_interval: 1m
~~~

An alert:

~~~yaml
- alert: ApiLatencyTooHigh
  expr: service_latency_seconds{service="checkout"} > 0.5
  for: 3m
  labels:
    severity: warning
~~~

Metric <code>service_latency_seconds</code> is an illustrative Gauge. An instance with label <code>service="checkout"</code> is evaluated **every minute** and the condition remains true from 12:00 to 12:03:

| Evaluation timestamp | Condition result | Elapsed time since Pending started | State after evaluation |
|---|---|---|---|
| 11:59 | False | — | Inactive |
| 12:00 | True, first time | 0m | Pending |
| 12:01 | True | 1m | Pending |
| 12:02 | True | 2m | Pending |
| 12:03 | True | 3m | **Firing** |
| 12:04 | True | 4m | Firing |
| 12:05 | False | — | Inactive (no hold time) |

It is not "Prometheus waits exactly 3 minutes and fires a notification at 12:03 on an independent clock." **State updates only when the group evaluates.** 12:03 is the Firing time in the example because it is the first cycle reaching at least 3 minutes since 12:00; actual notification timing also depends on alert forwarding and Alertmanager configuration.

### Interruption While Still Pending

Keeping <code>for: 3m</code>, suppose the condition is false at 12:02:

| Time | Condition | State |
|---|---|---|
| 12:00 | True | Pending, starts cycle A |
| 12:01 | True | Pending |
| 12:02 | **False** | **Inactive; cancels cycle A** |
| 12:03 | True | Pending, starts **cycle B** |
| 12:04 | True | Pending |
| 12:05 | True | Pending |
| 12:06 | True | **Firing** if continuous across ticks |

**A single false evaluation before Firing wipes that instance's pending progress.** <code>keep_firing_for</code> does not rescue Pending; to handle scrape gaps during Pending, improve inputs and continuity definitions rather than merely extending hold duration.

## 5. Timeline 2: <code>keep_firing_for</code> Blocks Noise at the End

Suppose the alert **already reached Firing** at 12:03, from rule:

~~~yaml
for: 3m
keep_firing_for: 2m
~~~

At 12:03 the condition still held; **12:04** is the first evaluation confirming the condition no longer holds, so the engine starts the hold timer at 12:04:

| Time | Condition | Elapsed since first false evaluation | State |
|---|---|---|---|
| 12:03 | True | Hold not started | Firing |
| 12:04 | **False, first time** | **0m** (hold starts) | **Held Firing** |
| 12:05 | **False** | 1m | **Held Firing** |
| 12:06 | **False** | 2m | **Inactive/Resolved** upon expiry |

Another scenario: the condition becomes true again **before the hold timer expires**:

| Time | Condition | State |
|---|---|---|
| 12:03 | True | Firing |
| 12:04 | False | Held Firing; starts counting from 12:04 |
| 12:05 | **True** | **Continues Firing**, clears old hold timer |
| 12:06 | False | Held Firing; starts new hold timer |
| 12:07 | False | Still Held Firing |
| 12:08 | False | Inactive/Resolved if no new true evaluation |

If the condition returns during the hold period, **<code>for: 3m</code> does not restart from zero** for that same alert instance: it stays Firing. This prevents *Firing → Resolved → Pending → Firing* cycles when a signal dips below threshold momentarily.

**Actual timestamps align to evaluation ticks**, since Prometheus only confirms state at evaluation timestamps. In the referenced Prometheus engine implementation, the hold timer starts at **the first evaluation where the condition stops matching**; this can be one tick later than a casual reading of "counted from the last true evaluation." If a cycle is skipped, never deduce second-accurate state changes from arithmetic alone. Use <code>promtool test rules</code> matching your deployed version to pin down boundary behavior.

## 6. Timeline 3: Combining Both—A Hand Calculation Exercise

A single rule:

~~~yaml
- alert: DemoFlappingSignal
  expr: demo_fault{service="checkout",environment="lab"} == 1
  for: 3m
  keep_firing_for: 2m
  labels:
    severity: warning
~~~

Suppose the group evaluates every minute, and Gauge metric <code>demo_fault</code> has one series with **the exact same label set** throughout:

| Minute | <code>demo_fault</code> | Does `expr` have element? | State and explanation |
|---|---:|---|---|
| 0 | 1 | Yes | Pending, starts at 0m |
| 1 | 1 | Yes | Pending |
| 2 | 1 | Yes | Pending |
| 3 | 1 | Yes | **Firing** (3m reached) |
| 4 | 1 | Yes | Firing |
| 5 | 1 | Yes | Firing, condition last true at 5m |
| 6 | 0 | No | **Held Firing**, hold timer starts at 6m |
| 7 | 0 | No | **Held Firing**, 1m elapsed |
| 8 | 0 | No | **Resolved**, 2m elapsed since 6m |
| 9 | 1 | Yes | **New** Pending |
| 10 | 1 | Yes | Pending |
| 11 | 1 | Yes | Pending |
| 12 | 1 | Yes | **Firing again** |
| 13 | 0 | No | Held Firing, new timer from 13m |
| 14 | 0 | No | Held Firing, 1m elapsed |
| 15 | 0 | No | Resolved, 2m elapsed |

Each state transition in the table applies **after evaluation** at the corresponding minute. This dataset works directly as the <code>promtool test rules</code> unit test in Section 26.

### What If Neither <code>for</code> Nor <code>keep_firing_for</code> Is Set?

| Rule | Incident start | Incident end |
|---|---|---|
| Neither field | Firing on first true evaluation | Resolved on first false evaluation |
| Only <code>for: 3m</code> | 3-minute Pending phase | Ends immediately on first false evaluation |
| Only <code>keep_firing_for: 2m</code> | Fires immediately when true | Keeps Firing until hold expires |
| Both | Pending for 3 minutes then Firing | Holds Firing across false evaluations; hold measured from first evaluation observing condition cleared |

These two mechanisms are **not mutually exclusive**; they handle two distinct forms of noise on the same signal.

## 7. What Is Alert Flapping?

An alert flaps when its state repeatedly flips between Firing and Resolved over short intervals, caused by:

- Real values oscillating near a threshold: CPU 79%, 81%, 78%, 83% against an 80% threshold.
- A service self-recovering for tens of seconds and failing again.
- Scrape timeouts making series appear and disappear erratically.
- A pod being deleted/recreated, changing the `instance` label.
- A brand-new Counter lacking enough samples for <code>rate()</code>; data only appears after several scrapes.
- A query over a low-traffic slice where a couple of HTTP errors swing the ratio from 0% to 100%.
- Recording rule evaluation running too slowly, skipping cycles, or lacking fresh results.
- Alert label changes inside <code>labels</code> causing Prometheus to treat it as a **different alert instance**.

Only some of these causes are **noise that should be damped with timers**. If the root cause is lost scrapes or unstable metadata, extending <code>keep_firing_for</code> can **mask broken observability**. Understand why the condition became false before increasing wait times.

## 8. <code>for</code> Operates on **Expression Results**, Not Raw Samples

Example:

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    (
      sum by (service, environment) (
        rate(http_requests_total{code=~"5..",environment="prod"}[5m])
      )
      /
      sum by (service, environment) (
        rate(http_requests_total{environment="prod"}[5m])
      )
    ) > 0.05
  for: 10m
~~~

Suppose <code>rate(...[5m])</code> evaluates every minute. Every minute, the engine computes the 5xx ratio over the **sliding 5-minute data window**, then compares against 5%. <code>for: 10m</code> requires **expression results** to keep satisfying the condition across evaluations for 10 minutes. It does **not** require 5xx responses every second, nor does it sum 10 minutes of raw requests.

### Three Durations to Read Correctly

~~~text
scrape_interval = 15s     → collect raw HTTP Counter samples every 15s
rate(...[5m])             → each query looks back 5 minutes of Counter data
evaluation_interval = 1m  → check the condition every 1 minute
for: 10m                  → stay active for 10 minutes
~~~

If the threshold is crossed between two evaluations, Prometheus only sees it **at the next evaluation**. Scrape cadence, observation counts, `rate` windows, and rule intervals all affect detection latency.

## 9. <code>keep_firing_for</code> Does Not Replace Real Recovery Logic

Example CPU usage near 80%:

~~~yaml
- alert: WorkerCpuSaturation
  expr: worker_cpu_usage_ratio{environment="prod"} > 0.8
  for: 5m
  keep_firing_for: 3m
~~~

When CPU drops to 79%, the alert can remain Firing for up to 3 more minutes. That is **not** a measurement saying "CPU is actually still >80%"; it is an **operational hold state to prevent alerts from flipping too rapidly**.

Alternative or complementary approaches:

1. Use an appropriate measurement window, e.g., <code>avg_over_time(worker_cpu_usage_ratio[5m])</code> if the metric is a Gauge and you truly want average CPU.
2. Design dual open/close thresholds (*hysteresis*) with a verified stateful mechanism, rather than assuming <code>for</code> creates a separate recovery threshold.
3. Use a short <code>keep_firing_for</code> when ratios briefly cross and dip across only one or two evaluations.
4. Use Alertmanager grouping/inhibition to reduce duplicate notifications **without altering source conditions**.
5. Correlate deploy/restart events and scrape metrics to explain why graphs fluctuate.

There are no universally optimal values for <code>for</code> and <code>keep_firing_for</code>. Fit them to SLOs, the cost of missed incidents, and team response times.

## 10. Missing Data: False Is Not the Same as 0

A major PromQL misconception:

~~~promql
# Right: returns only targets with up equal to 0 (when series exists).
up{job="api"} == 0

# Broken alert: bool returns 0/1 for BOTH up=1 and up=0 targets.
# Using this directly in an alert keeps 0 elements ACTIVE.
up{job="api"} == bool 0
~~~

In an alerting rule, Prometheus treats **any element present in the output vector** as an active alert instance, **even if its sample value is 0**. Thus <code>expr: up == bool 0</code> is a trap: it keeps UP targets as value-0 elements and can trigger false Pending/Firing alerts. Use comparisons without <code>bool</code> when your goal is **filtering** violating elements.

### When a Target Disappears from Discovery

~~~promql
up{job="api"} == 0
~~~

only detects **targets that still have an <code>up</code> series and failed their scrape**. If a target is removed from service discovery and its <code>up</code> series becomes stale/absent, the query may **return no element for that target**. The alert can stop matching even with zero evidence that the instance recovered.

<code>keep_firing_for</code> can keep the alert Firing briefly during dropped samples, yet **does not guarantee detecting vanished targets**. Monitor inventory/expected replicas, service discovery health, and job/target absence separately.

~~~promql
# When the whole api job has no up series at evaluation time.
absent(up{job="api"})

# To alert only when the job is absent across an entire 10-minute window:
absent_over_time(up{job="api"}[10m])
~~~

Neither expression **proves an individual pod disappeared** while other pods remain; compare against expected target count/metadata. Also, <code>absent_over_time</code> is an independent calculation: an outer <code>for</code> **waits additionally** on top of, rather than overlapping into, the 10-minute window.

## 11. Alert-Identifying Label Sets and Why Label Changes Reset Wait Times

Prometheus tracks alert instances by **alert name plus output labels after rule labels are applied**. Two elements with identical numeric values but one differing label are treated as **two independent instances**, each with its own <code>for</code> timer.

Example:

~~~text
{alertname="CheckoutHighErrors",service="checkout",environment="prod",instance="pod-a"}
{alertname="CheckoutHighErrors",service="checkout",environment="prod",instance="pod-b"}
~~~

If the expression retains <code>instance</code>, Prometheus manages **two** alerts. If `pod-a` recovers while `pod-b` starts failing, alert A resolves while B enters Pending; a dashboard looking only at alert names may mistake this for flapping on **one** alert.

To alert at the service level:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)
~~~

drops the `instance` label before evaluating the condition, keeping the alert label set stable at service/environment granularity. Yet for per-pod investigation, you still need raw metrics or drill-down dashboards because dropped labels cannot be recovered.

### Never Put Changing Values Into <code>labels</code>

~~~yaml
# AVOID: every measurement change can alter labels,
# creating a new alert identity and restarting `for`.
- alert: CheckoutHighErrors
  expr: checkout_error_ratio > 0.05
  for: 10m
  labels:
    severity: warning
    current_value: "{{ $value }}"
~~~

Put dynamic values inside <code>annotations</code> for display:

~~~yaml
- alert: CheckoutHighErrors
  expr: checkout_error_ratio > 0.05
  for: 10m
  keep_firing_for: 3m
  labels:
    severity: warning
  annotations:
    summary: "Error ratio rising on {{ $labels.service }}"
    observed_ratio: "{{ $value }}"
~~~

**Annotations are display metadata; never use them as alert identity keys.** Avoid putting pod UIDs, restart timestamps, raw paths containing IDs, or <code>request_id</code> into labels on service-level rules.

## 12. Clock Effects: Two Fields Can Delay Notifications

An incident starts right after the 12:00 evaluation, so the group with <code>interval: 1m</code> only sees the condition true at 12:01. With <code>for: 5m</code>, 12:01 is Pending, and if every following evaluation sees true, it fires at **12:06**. Thus **actual elapsed time since fault start can exceed 5 minutes** due to alignment/input lag.

When the on-call engineer receives a notification is also affected by:

~~~text
Incident occurs
   ↓ delay for scrape/metric ingestion
PromQL expr begins returning matching element
   ↓ wait until next rule evaluation
Pending (if for > 0)
   ↓ persists for `for` across evaluations
Firing in Prometheus
   ↓ forward/sync state to Alertmanager
Alertmanager grouping, group_wait, routing, inhibition, silence...
   ↓
Email / PagerDuty / Webhook / alerting channel
~~~

Never add <code>for</code> and <code>group_wait</code> together to promise second-exact notification delivery. Real scrape latency, rule evaluation, networking, and grouping schedules vary.

## 13. Production Example: HTTP 5xx Ratio, Traffic Guard, and Stable Firing

Suppose an application emits Counter <code>http_requests_total</code> with labels <code>service</code>, <code>environment</code>, <code>instance</code>, <code>code</code>. To alert on a service when its 5xx ratio exceeds **5%** with more than **200 observations over 5 minutes**, sustained for 10 minutes and held Firing for 3 extra minutes if the signal briefly clears:

~~~yaml
groups:
  - name: api-reliability
    interval: 30s
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            (
              sum by (service, environment) (
                rate(http_requests_total{
                  job="api",environment="prod",code=~"5.."
                }[5m])
              )
              /
              sum by (service, environment) (
                rate(http_requests_total{
                  job="api",environment="prod"
                }[5m])
              )
            ) > 0.05
          )
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(http_requests_total{
                job="api",environment="prod"
              }[5m])
            ) > 200
          )
        for: 10m
        keep_firing_for: 3m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx elevated on {{ $labels.service }} / {{ $labels.environment }}"
          description: "Verify traffic, upstream, rollout, and scrape health."
~~~

### Why Is It Written This Way?

- <code>rate(...[5m])</code> computes per-second rate on **each Counter** before aggregating, handling pod restart resets.
- The 5xx numerator is a subset of the denominator covering all HTTP requests in the same job/environment.
- <code>sum by(service,environment)</code> applies on **both sides** so binary vector matching aligns consistently without dropping or mismatching groups.
- <code>increase(total[5m]) > 200</code> filters low-traffic slices where just a few errors swing the ratio wildly.
- <code>for: 10m</code> avoids alerting on brief 5xx spikes lasting only a couple of evaluations.
- <code>keep_firing_for: 3m</code> prevents a short recovery dip from immediately closing the incident.

**Thresholds 5%, 200 observations, 10m, and 3m are all examples**, not industry-wide SLOs. If your system serves urgent traffic or has tighter/looser error budgets, pick thresholds/windows per your own policy.

### The Traffic Guard Trap

When total new requests in the window drop below 200, **the entire expression stops returning matching elements**. If the alert was already Firing, it enters the hold phase even though the underlying error condition was never resolved. Therefore you need a separate alert for **traffic collapse / data absence** if abnormally low volume itself signals an outage. Never treat low traffic as proof of health.

## 14. Latency Alerts: Choosing Between Mean, Histograms, and Recording Rules

If mean latency (seconds/operation) per service is already recorded:

~~~promql
service:http_request_duration_seconds:mean5m{environment="prod"} > 0.4
~~~

then a rule can be:

~~~yaml
- alert: ApiMeanLatencyHigh
  expr: |
    service:http_request_duration_seconds:mean5m{
      environment="prod"
    } > 0.4
  for: 5m
  keep_firing_for: 2m
  labels:
    severity: warning
  annotations:
    summary: "High mean latency on {{ $labels.service }}"
~~~

With raw classic histogram metrics (non-negative durations), properly weighted mean latency can be computed directly:

~~~promql
(
  sum by (service, environment) (
    rate(http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service, environment) (
    rate(http_request_duration_seconds_count[5m])
  )
) > 0.4
~~~

Never take <code>avg by(service)</code> of per-pod means as a service-wide mean when pod traffic differs. Never use <code>for: 5m</code> as a substitute for minimum traffic volume: a service with a single slow request in five minutes can distort the mean and sustain a statistically baseless alert.

### p95 with Classic Histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.8
~~~

The <code>le</code> label **must** be preserved when aggregating classic buckets. <code>histogram_quantile</code> estimates the 95th percentile of observations across buckets; <code>for</code> only controls **alert state**, not quantile estimation accuracy. If the source is a native histogram, PromQL must sum/rate histogram samples by service **without <code>le</code>**.

## 15. Choosing <code>for</code> by Signal Type and Severity

Decision guidelines, not mandatory defaults:

| Scenario | How to think about <code>for</code> | Risk if set too long |
|---|---|---|
| Instance scrape down | Choose 1–5 minutes to ignore brief restarts | Slow detection of real infrastructure disconnects |
| Entire service has zero healthy endpoints | Very short, or immediate Firing depending on requirements | Hides user-facing outages |
| CPU/Gauge oscillating near threshold | Duration long enough to separate brief spikes from saturation | Misses short incidents that still hurt latency |
| High-traffic HTTP error ratio | Usually needs persistence, possibly multi-window burn rate | Burns error budget before paging |
| Low-traffic HTTP error ratio | Set sensible traffic guard/window first, then choose <code>for</code> | Fails to alert on small slices despite critical errors |
| Disk nearly full and filling fast | May need predictive alerting via <code>predict_linear</code> with short <code>for</code> | Runs out of disk before Firing |
| Security/safety-critical event | Needs dedicated policy, possibly zero delay | Critical events detected too late |

**Principle:** <code>for</code> should answer "How long must this fault persist before opening an incident?", not "How do I get fewer emails on call?" If an alert represents immediate critical impact, delaying it purely to suppress noise may be wrong.

## 16. Choosing <code>keep_firing_for</code> by Recovery Conditions

<code>keep_firing_for</code> is appropriate when:

- Metrics drop for 1–2 scrapes without sufficient evidence that the system recovered.
- An error rate dips below threshold for a single cycle and immediately bounces back.
- A pod group rolls over to new replicas, briefly interrupting the data stream.
- You want to avoid short incident open/close churn without delaying initial Firing.

Avoid overusing it when:

- The alert is critical and must close immediately once independent recovery is verified.
- Hold time vastly exceeds detection time, leaving dashboards Firing long after metrics turn healthy.
- Dynamic labels spawn a **new instance** on every wobble: holding the old instance does not fix the root issue.
- Metric sources suffer prolonged outages: holding Firing can mask the fact that TSDB stopped receiving fresh data.
- Operations teams mistake hold time for actual SLO violation time.

### Impact on Duration Reporting

If you treat **Firing duration in the alerting system** as outage duration, <code>keep_firing_for</code> **intentionally extends** that span beyond the ticks where PromQL actually breached the threshold. For SLO/error-budget analysis, compute directly from event/observation metrics and dedicated SLO contracts—never conclude "3 extra minutes of Firing = 3 minutes of real errors."

## 17. <code>for</code>/<code>keep_firing_for</code> Differ from Alertmanager Timings

Alertmanager also has timing parameters:

~~~yaml
route:
  receiver: "oncall"
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

These names **do not belong in Prometheus alerting rule YAML**; they live in **Alertmanager configuration**. The snippet illustrates a single route; real deployments require a valid <code>oncall</code> receiver configuration.

| Property | Component | Purpose |
|---|---|---|
| <code>for</code> | Prometheus alerting rule | Waits for condition persistence **before initial Firing** |
| <code>keep_firing_for</code> | Prometheus alerting rule | Holds Firing after condition clears, curbing false resolves |
| <code>group_wait</code> | Alertmanager | Waits before a group's **first notification** to batch alerts |
| <code>group_interval</code> | Alertmanager | Cadence for checking/notifying updates in an already-notified group |
| <code>repeat_interval</code> | Alertmanager | Cadence for re-sending reminders on still-active alerts/groups when eligible |
| Silence / inhibition | Alertmanager | Suppresses/reduces notifications per rules **without altering source PromQL** |

If Prometheus is Firing while Alertmanager is in <code>group_wait</code>, the on-call engineer may **not have received a notification yet**. If Prometheus stays Firing due to <code>keep_firing_for</code>, Alertmanager may **not see a resolved event yet** even though the metric dropped below threshold.

**Never use <code>repeat_interval: 4h</code> to replace <code>keep_firing_for: 3m</code>.** One governs notification **re-delivery**; the other governs the alert's **source state**.

## 18. Decision Table: Which Tool for Which Problem?

| Observed issue | Preferred measure | Why |
|---|---|---|
| 10-second CPU spike shouldn't wake on-call | Short <code>for</code> or an appropriately windowed average metric | Filters unsustainable transient spikes |
| Already Firing alert dips below threshold for 1 cycle then rebounds | Short <code>keep_firing_for</code> | Prevents false resolve/reopen churn |
| Multiple alerts for the same service fire together | Alertmanager <code>group_by</code>/<code>group_wait</code> | Batches notifications without altering source state |
| DatabaseDown triggers many dependent app alerts | Alertmanager inhibition | Suppresses secondary notifications when root cause is known |
| Planned maintenance | Approved silence or mute policy | Avoids hacking PromQL to hide scheduled work |
| One alert repeats notifications too often | Alertmanager <code>repeat_interval</code> | Controls reminders without altering fault definition |
| App loses raw samples when container dies | Dedicated scrape/discovery/absence alert | <code>keep_firing_for</code> only holds briefly; does not replace availability checks |
| Alert splits into multiple identities as metric changes | Normalize aggregation labels and alert labels | No timer can merge differing fingerprints |
| Query over 100,000 series causes missed rule cycles | Optimize query, cardinality, or use recording rules | Never fixed by lengthening <code>for</code> |
| Query has 0 denominator / insufficient traffic | Traffic guard, no-data checks, proper statistics | Timers do not manufacture missing observations |

Flapping issues usually require **combining multiple layers**: fixing data quality, designing clean signals, choosing rule timers, and organizing notification policies. Avoid treating <code>keep_firing_for</code> as a silver bullet.

## 19. Recording Rules Can Affect State Transition Timing

Suppose a recorded metric:

~~~yaml
groups:
  - name: api-rate-records
    interval: 1m
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

An alerting rule in another group:

~~~yaml
groups:
  - name: api-rate-alerts
    interval: 30s
    rules:
      - alert: Service5xxRateHigh
        expr: service:http_errors:rate5m{environment="prod"} > 5
        for: 5m
        keep_firing_for: 2m
~~~

In this example:

1. Raw Counters are scraped on an independent schedule.
2. The recording rule only **writes a new result once per minute**.
3. The alerting rule runs every 30 seconds and reads the latest valid recorded sample within lookback.
4. Two consecutive alert evaluations can read **the exact same recorded sample**, so evaluating the alert faster does not create fresher data.
5. If the recording group fails, lacks data, or runs slow, the alert expression can disappear or read stale samples; depending on prior state, <code>for</code>/<code>keep_firing_for</code> reacts differently.

When an alerting rule depends tightly on a recording rule, consider placing both in **the same group in sequential order** if organization/scope permits; Prometheus evaluates rules within the same group sequentially at the same evaluation timestamp. Never assume two separate groups always stay synchronized to the exact second.

### <code>query_offset</code> Is Another Timing Factor

A group can use <code>query_offset</code> to evaluate at a timestamp shifted into the past when raw samples arrive late. This shifts **which data timestamp is queried** without directly redefining <code>for</code> or <code>keep_firing_for</code>. An offset increases lag from real-world incident onset to alert detection; test it alongside group evaluations.

## 20. Thinking About Labels: Pod-Level vs. Service-Level Alerts

The same HTTP 5xx error supports two different goals:

~~~promql
# Pod-level: preserves instance.
sum by (service, environment, instance) (
  rate(http_requests_total{code=~"5.."}[5m])
)

# Service-level: aggregates across all pods.
sum by (service, environment) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

**Pod-level**:

- Can open multiple alert instances when multiple pods fail.
- If `pod-a` is replaced by `pod-b`, the new identity must accumulate <code>for</code> from scratch; the old alert may be held Firing separately during <code>keep_firing_for</code>.
- Good for diagnosing specific replicas, yet noisy during rollouts.

**Service-level**:

- More stable label set across pod replacements; alerts do not flap merely because instance UIDs change.
- Suitable for paging service owners and reducing duplicate notifications.
- Can mask one bad pod while healthy pods dilute it; requires raw-metric dashboards for drill-down.

To choose well, ask: "**At what level must the on-call engineer act?**" If a failing pod is auto-healed by the orchestrator, paging per pod may be excessive. If a service runs a single replica, pod-level and service-level behave nearly identically, though metadata labels still need clarity.

### Impact of <code>labels</code> in Rules

~~~yaml
- alert: CheckoutHigh5xx
  expr: sum by (service, environment) (rate(http_requests_total{code=~"5.."}[5m])) > 2
  for: 5m
  keep_firing_for: 3m
  labels:
    severity: warning
    owner_team: checkout
~~~

<code>owner_team</code> can be a static label **only if the rule applies exclusively to that team**. If multiple teams' services are aggregated, hardcoding <code>owner_team: checkout</code> misroutes alerts. Retain owner metadata via PromQL when backed by a trusted source, or split rules by ownership scope.

## 21. Flapping From Changing Groups/Labels Differs From Value Flapping

Suppose during a rollout, inputs change:

~~~text
Before: http_errors_total{service="checkout",pod="checkout-a",version="v1"}
After:  http_errors_total{service="checkout",pod="checkout-b",version="v2"}
~~~

If the alert expression keeps <code>pod</code>/<code>version</code>, Prometheus sees **two distinct label sets**; v1's Pending timer **does not transfer** to v2. With <code>keep_firing_for</code>, an already-Firing v1 alert may stay held while v2 begins Pending—the UI can show both alerts simultaneously even though both reflect one replica replacement.

Conversely, a <code>sum by(service,environment)</code> rule preserves identity across rollouts, yet shouldn't be assumed right everywhere. When you need to know which version caused errors, keep detailed labels in raw metrics or maintain a dedicated version-labeled diagnostic rule.

**Verify first:** check output labels in the Prometheus expression browser or <code>data.result[].metric</code> from the query API. <code>for</code> and <code>keep_firing_for</code> only work when **the same alert instance** persists across the expected cycles.

## 22. Observability of Alerting Rules Themselves

Prometheus exposes alert state series (synthesized by the rule engine):

~~~promql
# Pending alerts have sample value 1.
ALERTS{alertname="ApiHigh5xxRatio",alertstate="pending"}

# Firing alerts, including those held by keep_firing_for.
ALERTS{alertname="ApiHigh5xxRatio",alertstate="firing"}

# Count Firing alert instances by severity.
count by (severity) (ALERTS{alertstate="firing"})
~~~

**There is no** separate <code>alertstate="keep_firing"</code> state to query officially. An element kept Firing after its condition clears still shows <code>ALERTS{alertstate="firing"}</code> even while the underlying expression **returns no matching element**.

When an alert leaves Pending/Firing, its old state series is marked **stale**. Do not use <code>sum_over_time(ALERTS[1h])</code> to accurately measure incident minutes: that sums state samples, depending on interval and retention rather than integrating real time.

### Direct Inspection Endpoints

~~~bash
# Active alerts: typically includes Pending/Firing instances.
curl -fsS 'http://localhost:9090/api/v1/alerts'

# Loaded alerting rules and status details.
curl -fsS 'http://localhost:9090/api/v1/rules?type=alert'

# Active alert state via PromQL.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="ApiHigh5xxRatio"}'
~~~

With <code>/api/v1/rules</code>, inspect query, labels, duration fields, state, health, evaluation timing, and child alerts (exact fields vary by version). **Rule health=ok does not imply Firing**, and a rule emitting zero alerts may still be operating properly.

If an alert is **Firing in Prometheus yet on-call sees no notification**, inspect Alertmanager state, routes/receivers, silences/inhibition, `group_wait`, and delivery from Prometheus; never edit <code>for</code> before identifying where the notification was dropped.

## 23. Self-Monitoring Rule Evaluation and Missing-Monitoring Alerts

Commonly useful signals:

~~~promql
# If Prometheus exposes this self-monitoring metric,
# missed rule group evaluation cycles in 15 minutes.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Evaluation failure count; verify exact label/metric names for your version.
increase(prometheus_rule_evaluation_failures_total[15m])

# Most recent group evaluation duration; verify actual name/labels.
prometheus_rule_group_last_duration_seconds
~~~

If a rule group has <code>interval: 30s</code> yet evaluations routinely take over 30 seconds, Prometheus can skip cycles. **Never** reason that <code>for: 5m</code> always equals exactly 10 successful evaluations; state timing and query evaluation depend on the scheduler.

### Separating Application Alerts from Observability Alerts

Example three-layer separation:

1. **Service health**: error rates, latency, saturation, throughput against SLOs.
2. **Target/scrape health**: <code>up==0</code>, absent targets, exporter errors, or bad discovery.
3. **Prometheus/rule engine health**: missed evaluations, rule errors, Prometheus TSDB/CPU/memory.

If observability stops collecting data, the app may still be broken or healthy—there is **insufficient evidence** to conclude recovery from a recently Resolved latency alert. <code>keep_firing_for</code> only mitigates short-term false resolutions and cannot guarantee end-to-end observability availability.

## 24. Example Operational Rules File Covering Availability and Absence

Example <code>/etc/prometheus/rules/api.rules.yml</code> in a lab environment:

~~~yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      # Target still exists, yet scrape fails.
      - alert: ApiTargetScrapeDown
        expr: up{job="api"} == 0
        for: 2m
        keep_firing_for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape {{ $labels.instance }}"
          description: "Check endpoint, network, timeout, and service discovery."

      # Entire api job has zero up series.
      # Does not detect a single missing pod if other pods remain in the job.
      - alert: ApiJobMetricsAbsent
        expr: absent(up{job="api"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Job api has no up metrics remaining"
          description: "Check discovery, scrape config, TSDB, and deployment."
~~~

In the main Prometheus configuration, rule files are loaded via:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**This is a learning example, not a full production configuration.** <code>job="api"</code> must match real labels, and rule files must exist **on the filesystem visible to the Prometheus process** (e.g., mounted into the container). Paths in <code>rule_files</code> are not automatically created by Prometheus.

Notice the two alerts reflect distinct conditions:

- <code>ApiTargetScrapeDown</code> only produces instances when a monitored target has <code>up=0</code>.
- <code>ApiJobMetricsAbsent</code> produces an instance when selector <code>up{job="api"}</code> **returns no series at all**.

Do not assume losing all targets triggers both rules: once <code>up</code> vanishes, <code>up == 0</code> loses its elements; it is the <code>absent(...)</code> rule that catches the whole job disappearing.

## 25. Validating Configs and Avoiding a Common Reload Mistake

Prometheus provides <code>promtool</code> to validate rule syntax and main configs:

~~~bash
promtool check rules /etc/prometheus/rules/api.rules.yml
promtool check config /etc/prometheus/prometheus.yml
~~~

After deploying the file to the target path, reload per your runbook:

~~~bash
# Only when Prometheus has --web.enable-lifecycle enabled and the endpoint is secured.
curl -fsS -X POST 'http://localhost:9090/-/reload'
~~~

Another method is sending <code>SIGHUP</code> to the Prometheus process or using Prometheus Operator/Helm reload mechanisms in appropriate environments. **Never expose the lifecycle API publicly**; it is an administrative endpoint that mutates runtime configuration.

### Validation Is Only the First Step

<code>promtool check rules</code> does not prove:

- Expressions match metrics/labels present in TSDB.
- <code>for</code> and <code>keep_firing_for</code> produce the desired timeline on flapping data.
- Alertmanager has matching routes/receivers for output labels.
- Rules won't fail due to exceeding <code>groups[].limit</code>, query timeouts, or too many series.
- Raw histogram/Counter data accurately captures business semantics.

Add **stateful unit tests**, live query/API checks, and staging notification tests. Writing valid rule YAML without a successful reload leaves runtime executing the old rules.

## 26. The Most Important Unit Test: Testing Pending, Firing, and Held Firing

Prometheus supports <code>promtool test rules</code> using synthetic sample data without running real apps. The practice example uses **two files in a lab environment**. They are presented purely for study; do not assume external files were created outside this Markdown lesson.

**File <code>demo.rules.yml</code>:**

~~~yaml
groups:
  - name: demo-flapping
    interval: 1m
    rules:
      - alert: DemoFlappingSignal
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Demo flapping fault signal"
~~~

**File <code>demo.test.yml</code>:**

~~~yaml
rule_files:
  - demo.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'demo_fault{service="checkout",environment="lab"}'
        # Values at minutes 0..15:
        # 1 1 1 1 1 1 0 0 0 1 1 1 1 0 0 0
        values: '1 1 1 1 1 1 0 0 0 1 1 1 1 0 0 0'

    alert_rule_test:
      # Before `for` completes: no FIRING alert in exp_alerts.
      - eval_time: 2m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # 3m elapsed: first firing.
      - eval_time: 3m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo flapping fault signal"

      # Condition false at 6m, 7m yet still within hold window.
      - eval_time: 6m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo flapping fault signal"

      - eval_time: 7m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo flapping fault signal"

      # 2m elapsed since first evaluation seeing condition cleared (6m).
      - eval_time: 8m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # Condition reappears at 9m: fresh Pending, not yet firing at 11m.
      - eval_time: 11m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # Present for 3m since 9m: second firing.
      - eval_time: 12m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo flapping fault signal"

      - eval_time: 14m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo flapping fault signal"

      # Hold window expired from 13m to 15m.
      - eval_time: 15m
        alertname: DemoFlappingSignal
        exp_alerts: []
~~~

Run inside the directory containing both lab files:

~~~bash
promtool check rules demo.rules.yml
promtool test rules demo.test.yml
~~~

**Attention:** <code>alert_rule_test</code> verifies **Firing alerts**, and does not list Pending alerts in <code>exp_alerts</code>. Therefore <code>exp_alerts: []</code> at minute 2 or 11 **does not necessarily mean Inactive**; to verify Pending, also check series <code>ALERTS{alertstate="pending"}</code> or inspect the corresponding API/UI in a test environment.

Ticks 6/7/8 and 13/14/15 intentionally verify hold behavior along the evaluation cadence of current Prometheus versions. If running another version with differences in scheduling or internal state, record the version and test output rather than tweaking expectations intuitively and assuming correctness.

### Extended Experiment

Change the input to:

~~~text
1 1 0 1 1 1 1
~~~

With <code>for: 3m</code>, the Pending streak starting at 0m clears at 2m, restarts at 3m, and fires at 6m if the condition stays true. Try changing <code>keep_firing_for: 2m</code> to <code>0s</code>: the Firing alert ends on the very first evaluation with no matching element.

## 27. Hands-On Lab: Comparing Three Duration Policies on One Source

Suppose a lab environment exposes Gauge:

~~~text
demo_fault{service="checkout",environment="lab"} 0 or 1
~~~

Create three **differently named** rules sharing the same expression:

~~~yaml
groups:
  - name: compare-alert-duration
    interval: 1m
    rules:
      - alert: DemoImmediate
        expr: demo_fault{service="checkout",environment="lab"} == 1
        labels:
          severity: info

      - alert: DemoForOnly
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        labels:
          severity: info

      - alert: DemoForAndKeep
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: info
~~~

Test the <code>demo_fault</code> source in an authorized staging environment—never mutate production metrics/endpoints just to study:

1. Make the condition true for 1–2 cycles; observe <code>DemoImmediate</code> Firing while the two rules with <code>for</code> remain Pending.
2. Keep the condition true past 3 minutes; confirm all eventually fire.
3. Make the condition false for 1–2 cycles; confirm <code>DemoForAndKeep</code> stays temporarily Firing.
4. Make the condition true again **before the hold timer expires**; verify <code>DemoForAndKeep</code> does not restart Pending.
5. Keep the condition false long enough; verify the rule also Resolves rather than firing forever.
6. Compare input data, <code>ALERTS</code>, Prometheus API, and Alertmanager notification logs to see each layer's own timeline.

Prefer simulating with <code>promtool test rules</code> first, then staging if available. There is no need to send real pages to on-call engineers just to prove PromQL logic.

## 28. Optimizing Detection Time Instead of Arbitrarily Extending Both Timers

An alert with:

~~~text
scrape_interval = 30s
rate window     = 10m
rule interval   = 1m
for             = 15m
keep_firing_for = 10m
Alertmanager group_wait = 30s
~~~

does not simply mean "15 minutes to detect, 10 minutes to recover." The 10-minute rate window already smooths the signal; the rule may only enter Pending after several samples; <code>for: 15m</code> demands continued violations; Alertmanager adds notification delays. Consequently, a real incident can begin long before an engineer is paged.

Measure with an example:

| Assumed timestamp | Interpretation |
|---|---|
| 12:00 | Real error rate begins rising |
| 12:03 | Expression <code>rate(...[10m]) > threshold</code> starts returning a matching element |
| 12:03 | Alert Pending |
| 12:18 | Alert Firing if expression stays unbroken for 15m |
| After 12:18 | Alertmanager processes grouping/routing/notifications per config |

The 12:03 mark is an assumption about when the expression crosses threshold, **not a fixed constant** dictated by <code>[10m]</code>. To detect faster, consider:

- Shorter measurement windows with enough observations and raw samples.
- Multi-window burn-rate alerts tied to error budgets (if SLOs call for it).
- Shorter <code>for</code> for critical failures.
- Rule group evaluation intervals aligned with scrape intervals and compute cost.
- Alertmanager routes matched to severity rather than one paging policy for every alert.

Do not optimize solely for fewer notifications; weigh against **time-to-detect**, **time-to-triage**, error budget, and risk of missed outages.

## 29. Deploying, Verifying, and Rolling Back Stateful Rules

Staged checklist:

| Stage | Action | Gate check |
|---|---|---|
| Design | Define threshold, alerted entity, <code>for</code>, <code>keep_firing_for</code>, runbook | Responders know exact open and close behavior |
| Source data | Verify metrics, labels, scrapes, staleness, traffic guard | Never confuse missing with healthy |
| Unit tests | Simulate true/false streaks, gaps, brief recoveries | Consistent Pending/Firing/Resolved expectations |
| Config | <code>promtool check rules/config</code> | Valid YAML/PromQL |
| Staging | Load rules, inspect UI/API, test safe Alertmanager receiver | No paging production |
| Canary | Compare raw expression against alert state post-deploy | Intended label set and timings |
| Rollout | Release with owner via GitOps/Operator if present | Alertmanager routes/silences/inhibition verified |
| Monitor | Watch flapping alerts, missed evaluations, TSDB/cardinality | No abnormal noise or load increase |
| Rollback | Restore prior rule per procedure, inspect active state | Never claim an alert changed if reload didn't apply |

### Changing <code>for</code> or <code>keep_firing_for</code> Mid-Incident

Do not assume editing a rule while an alert is Pending/Firing always preserves prior wait/hold progress across all versions or reload methods. The engine has state-management and interruption-recovery mechanisms, yet content/schedule/label changes can affect identity and timestamps.

For a critical Firing alert, record current state first, inspect logs/UI/API after reload, and avoid tweaking timers merely to force-close an unverified incident. While an outage is being worked, use Alertmanager silence/acknowledgment workflows to manage notifications rather than distorting expressions to turn dashboards "green."

## 30. Common Errors and Fixes

| Symptom | Common cause | Check or fix |
|---|---|---|
| Alert not Firing despite metric above threshold for minutes | <code>for</code> not met; condition dropped an element; labels changed | Inspect Pending state, evaluation schedule, and label set |
| Alert still Firing while metric is now below threshold | <code>keep_firing_for</code> holding after condition cleared | Check last-true / first-false timestamps and hold duration |
| One incident spawns multiple alerts as pods recreate | Identity retains <code>instance/pod</code> | Consider service-level aggregation or Alertmanager grouping |
| <code>for</code> keeps restarting | Templated <code>$value</code> in <code>labels</code> or dynamic labels | Move dynamic values to annotations, stabilize labels |
| <code>up == bool 0</code> alerts on UP targets too | `bool` keeps value-0 elements active | Use <code>up == 0</code> |
| Target disappears from discovery yet <code>up==0</code> clears | Absent/stale series | Add dedicated absence / expected inventory alerts |
| Low-traffic slices keep opening/closing | Error ratio fluctuates on tiny sample sizes | Add traffic guard and proper window instead of extending hold |
| Alert resolves too quickly after scrape drop | Temporary empty `expr`; hold is 0 | Investigate scrapes; consider short hold plus data-health alert |
| Alert stays Firing long after recovery | Hold too long or `expr` uses long sliding window | Check window, hold, and fresh raw data |
| Prometheus Firing yet no notification | Alertmanager `group_wait`, silence, inhibition, routing, network | Check Alerts API on both sides, receiver, and logs |
| Repeated notifications without Prometheus state change | Alertmanager `repeat_interval` | Tune notification policy rather than editing <code>for</code> |
| Unit test shows <code>exp_alerts: []</code> while Pending | <code>alert_rule_test</code> lists Firing alerts only | Inspect Pending via <code>ALERTS</code>/API |
| Rule Health fails after config edit | Invalid YAML/PromQL, limit exceeded, timeout | <code>promtool</code>, logs, `/api/v1/rules` |
| Unpredictable Firing/Resolved after reload | Scheduler / alert identity / state restoration | Reproduce on target version, test timeline and rollout |
| Alert outage duration exceeds metric breach time | Hold extends Firing state | Compute SLOs from raw data, not Firing time |
| Alert missing <code>environment</code> for routing | <code>by(service)</code> dropped environment | Preserve environment or join valid metadata |

## 31. Runbook When an Alert Flaps "Red → Green → Red"

Follow these evidence-based steps in order:

1. **Verify alert name and label identity**: same <code>service/environment/region</code> or two distinct pods? If labels change, these are separate alerts.
2. **Pull raw PromQL expression** from <code>/api/v1/rules?type=alert</code> and query at specific timestamps before/after Firing.
3. **Compare state against metric**: is the alert Pending or Firing? Is <code>keep_firing_for</code> set, and when was the first false tick?
4. **Inspect raw targets**: <code>up</code>, scrape errors, staleness, discovery, and recent deployments.
5. **Inspect sample density**: do Counter <code>rate()</code> queries have enough samples, does denominator have traffic, are histogram buckets valid?
6. **Inspect evaluation schedules**: <code>scrape_interval</code>, rule group <code>interval</code>, PromQL window, <code>for</code>, <code>keep_firing_for</code>, query offset.
7. **Inspect rule engine health**: timeouts, missed iterations, rule evaluation failures, series limits, and TSDB pressure.
8. **Inspect Alertmanager**: `group_wait`, `group_interval`, `repeat_interval`, routes, receivers, silences/inhibition, and network.
9. **Reproduce with promtool**: feed true/false sequences at problematic timestamps; confirm Pending/Firing/Resolved behavior.
10. **Only after finding root cause**, adjust thresholds, windows, labels, timers, or notification policies. Assign an owner, test, roll out, and prepare a rollback plan.

### A Rule to Protect SLO Integrity

If a signal reflects a real issue oscillating with workload changes, increasing <code>keep_firing_for</code> can help responders track **one continuous incident**. However, never delete or alter data to turn a real error streak into "zero errors." Incident workflows and SLO analytics are **two separate layers**.

## 32. Self-Assessment Exercises with Answers

The questions below apply the exact <code>for</code>/<code>keep_firing_for</code> semantics and evaluation ticks from this lesson without requiring production access.

**1. An alert with <code>for: 5m</code> evaluates every minute. Condition is first true at 12:00. When can it fire earliest?**

**Answer:** around **12:05**, provided the condition keeps returning the same output element across evaluations up to that tick with no errors. First matching at 12:00 only enters Pending.

**2. Condition is true at 12:00, 12:01; false at 12:02; true again at 12:03. With <code>for: 3m</code>, when does counting restart?**

**Answer:** The first Pending cycle is cleared at 12:02; a fresh cycle starts at **12:03**, eligible to fire at **12:06** if continuously true.

**3. Does <code>keep_firing_for: 3m</code> hold an alert that was only Pending for one minute before the condition turned false?**

**Answer:** **No**. It only holds alerts **already Firing**; Pending alerts that haven't reached <code>for</code> are cleared as soon as the element disappears.

**4. Alert is Firing, <code>keep_firing_for: 2m</code>. Condition first fails to match at minute 6, and stays unmatched at minutes 7 and 8. Under current engine behavior, when does it Resolve?**

**Answer:** Kept Firing at minutes 6 and 7, **Resolved at minute 8** if still unmatched; the hold timer begins at the first non-matching evaluation at minute 6.

**5. Condition turns true again at minute 7 before the hold window expires. Must it wait <code>for: 3m</code> again?**

**Answer:** No, for the **same alert instance** still held Firing. The returning condition clears the hold timer, and the alert continues Firing.

**6. Is there a dedicated <code>alertstate="holding"</code> state on the <code>ALERTS</code> metric?**

**Answer:** No. A held alert still carries state **Firing**.

**7. If <code>for</code> is not configured, when does an alert start Firing?**

**Answer:** On the very first evaluation where the expression returns the matching element, equivalent to <code>for: 0s</code>.

**8. If <code>keep_firing_for</code> is not configured, when does Firing end?**

**Answer:** On the first evaluation where the condition stops returning that element, absent any hold policy.

**9. Why can <code>expr: up == bool 0</code> alert on UP targets too?**

**Answer:** Comparison with <code>bool</code> preserves elements with value **0**, and alerting rules still treat present elements as active. Use <code>up == 0</code> to filter DOWN targets.

**10. Does <code>up{job="api"} == 0</code> detect every pod that vanished from discovery?**

**Answer:** No. Once the <code>up</code> series is absent/stale, the expression has no element. Use appropriate absence / expected inventory monitoring.

**11. Does <code>for: 10m</code> on <code>rate(errors_total[5m]) > 2</code> mean errors occurred every single second for 10 minutes?**

**Answer:** No. It requires the expression to continue returning violating elements across evaluations for 10 minutes; each `rate` looks back over a 5-minute window.

**12. Grafana shows the metric below threshold yet Prometheus stays Firing. Must it be a bug?**

**Answer:** No. It may be due to <code>keep_firing_for</code>, differing query timestamps, sliding windows, or differing labels/datasources.

**13. Should you put <code>current_value: "{{ $value }}"</code> inside alert <code>labels</code>?**

**Answer:** No. Dynamic values mutate **alert identity**, restarting <code>for</code> and creating noise; use <code>annotations</code>.

**14. Can <code>group_wait: 30s</code> replace <code>for: 30s</code>?**

**Answer:** No. One batches notifications in Alertmanager; the other controls when Prometheus starts Firing.

**15. How does <code>repeat_interval</code> differ from <code>keep_firing_for</code>?**

**Answer:** Repeat governs **re-sending notifications**; keep governs **holding Firing state** after the condition clears.

**16. Why must <code>rate()</code> come before <code>sum()</code> for Counter alerts?**

**Answer:** Counters can reset independently per instance; summing raw counters before `rate` loses reset handling.

**17. To alert per service instead of per pod, where do you set labels?**

**Answer:** Aggregate properly in PromQL, e.g., <code>sum by(service,environment)(...)</code>, then manage rule labels and routing.

**18. Does increasing <code>keep_firing_for</code> fix a broken exporter/scraper?**

**Answer:** No. It does not restore raw samples; it only delays Resolved for already-Firing alerts.

**19. Does <code>for: 5m</code> plus <code>group_wait: 30s</code> guarantee notifications arrive at 5m30s after a real fault?**

**Answer:** No. Scrapes, windows, rule scheduling, forwarding, Alertmanager, and networks all add latency.

**20. In unit tests, does <code>exp_alerts: []</code> at minute 2 prove Inactive?**

**Answer:** No. <code>promtool alert_rule_test</code> checks **Firing** alerts; Pending alerts do not appear in <code>exp_alerts</code>.

**21. Do minutes with <code>ALERTS{alertstate="firing"}</code> equal SLO violation duration?**

**Answer:** Not necessarily. <code>for</code> delays the start and <code>keep_firing_for</code> extends the end. Compute SLOs from raw observations per contract.

**22. Do two alerts with the same name and different <code>instance</code> labels share a <code>for</code> timer?**

**Answer:** No. Distinct identifying label sets produce two independent alert instances.

**23. Can an extra-long <code>for</code> replace checking sample size in an error ratio?**

**Answer:** No. Low-traffic slices need observation thresholds, proper windows, and no-data policies; timers do not create new samples.

**24. An alert evaluates every 30s yet reads a recorded rate updated every minute. Is data fresh every 30s?**

**Answer:** No. Two alert evaluations can read the same latest valid recorded sample.

## 33. Pre-Release Alert Checklist

| Area to check | Acceptance question |
|---|---|
| **Event** | What failure does the alert represent, and what must on-call do? |
| **Metric type** | Are Counter/Gauge/histogram units and semantics correct? |
| **PromQL** | Does clearing the condition **drop the element** from the vector without misusing <code>bool</code>? |
| **Alert identity** | Is the label set stable across pod churn, with changing values kept in annotations? |
| **Scope** | Are prod/staging, services, regions, and owners kept cleanly separated? |
| **Rate/ratio** | Is <code>rate</code> before <code>sum</code>; does denominator have enough traffic; do numerator/denominator share labels? |
| **Scrape** | Are raw samples arriving steadily, with <code>up</code>/staleness/discovery monitored? |
| **Windows** | Is <code>[5m]</code> kept distinct from <code>for: 5m</code>? |
| **Rule interval** | Does evaluation cadence fit query cost without missed cycles? |
| **<code>for</code>** | Was Pending reset tested when the condition drops intermittently? |
| **<code>keep_firing_for</code>** | Applied only post-Firing, with first-false/Resolved timeline tested? |
| **Recovery** | If the condition returns during hold time, does the same identity keep Firing? |
| **No data** | Are zero traffic, target <code>up=0</code>, and absent/stale series distinguished? |
| **SLO** | Is Firing time avoided as a mechanical proxy for SLI violation time? |
| **Alertmanager** | Are grouping, repeat, inhibition, silences, routes, and receivers tested independently? |
| **Unit tests** | Does <code>promtool test rules</code> cover Pending/Firing/Resolved and hold boundaries? |
| **Runtime** | Do Alerts UI, <code>/api/v1/alerts</code>, <code>/api/v1/rules</code>, and <code>ALERTS</code> match? |
| **Rollout** | Do reload/rollout/rollback have an owner verified on the running version? |

## 34. Official References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): semantics of <code>for</code>, <code>keep_firing_for</code>, Pending/Firing, labels, annotations, and <code>ALERTS</code>.
- [Prometheus — Defining rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML rule/group schema, interval, limit, query offset, and defaults for both durations.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): <code>promtool test rules</code>, <code>input_series</code>, <code>alert_rule_test</code>, and evaluation timestamps.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): designing useful alerts with actionable context.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparisons with/without <code>bool</code>, vector matching, and aggregations.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): lookback, staleness, instant/range vectors, and timestamps.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>absent</code>, <code>absent_over_time</code>, histogram functions.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/alerts</code>, <code>/api/v1/rules</code>, instant/range queries.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, deduplication, routing, silences, and inhibition.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): <code>group_wait</code>, <code>group_interval</code>, <code>repeat_interval</code>.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reloading rule configurations.
- [Prometheus — Rule engine implementation](https://github.com/prometheus/prometheus/blob/main/rules/alerting.go): reference source for starting hold timing from the first non-matching evaluation; cross-check against your deployed version.

## 35. Conclusion

<code>for</code> and <code>keep_firing_for</code> are **asymmetric** timing mechanisms. <code>for</code> delays **initial Firing** until the same alert instance keeps returning a violating result long enough; if the condition disappears while still Pending, waiting progress is cleared. <code>keep_firing_for</code> applies only **after Firing**, holding the state briefly when the condition temporarily clears. If the same alert instance matches again before the hold expires, it continues Firing without waiting through <code>for</code> again.

Neither field **fixes broken scrapes, recreates lost data, stabilizes shifting label sets, or replaces Alertmanager notification delivery**. They work best when PromQL measures the right signal, alert identity stays stable, the rule engine evaluates cleanly, and timelines are verified. Simulate with <code>promtool test rules</code>, inspect <code>ALERTS</code> and the HTTP API, and validate no-data handling and notification policies before shipping. That way alerts reduce flapping while remaining faithful to real faults that on-call engineers must resolve.
