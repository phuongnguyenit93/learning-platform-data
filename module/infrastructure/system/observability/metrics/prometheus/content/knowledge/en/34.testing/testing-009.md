# Testing Alerts Through Pending, Firing, and Recovery Transitions

## Lesson Objectives

A Prometheus rule alerts when a service fails to respond continuously for 5 minutes. In one test, the service stayed down for 4 minutes and recovered, yet operators still got paged; another time, the service failed for 8 minutes while the alert showed **firing**, yet Slack received zero messages. Sometimes the condition cleared while Alertmanager still displayed an earlier notification; conversely, a Grafana panel showed 0 while the Prometheus rule never even entered pending.

These behaviors only make sense when you separate **four concepts**:

1. **Did the PromQL expression return a vector element** at each evaluation?
2. Is the **Prometheus alert rule** **inactive, pending, or firing**?
3. If the rule sets `keep_firing_for`, how long does it keep firing after the condition stops holding?
4. How did **Alertmanager** receive, group, delay, silence, inhibit, dispatch, or resolve the notification?

This lesson belongs to the **Testing** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, covering Prometheus operations from scraping/discovery/relabeling, PromQL, and recording/alerting rules through TSDB, Grafana, performance, and cardinality. The focus is **testing alert timing logic with repeatable data**, rather than simply breaking a service and waiting for an email.

After completing this lesson, you will be able to:

1. Trace the exact **inactive → pending → firing → resolved/inactive** lifecycle of an alert instance.
2. Calculate firing times from `for`, `evaluation_interval`, the first matching evaluation, and consecutive evaluations.
3. Understand `for: 0m` / omitted `for`, `keep_firing_for`, and how they behave under flapping conditions.
4. Design test cases covering **before threshold, at threshold, after threshold, recovery, reoccurrence, missing series, and stale markers**.
5. Use `promtool check rules` and `promtool test rules` to verify rule definitions, PromQL expressions, and **firing alert sets** at exact timestamps.
6. Avoid misreading `alert_rule_test.exp_alerts: []` as proof of **pending**: it only proves **no alert is firing**, which can mean pending, inactive, or missing data.
7. Observe pending/firing runtime state via the **Alerts** UI, `/api/v1/alerts`, and synthetic `ALERTS{alertstate="pending"}` / `ALERTS{alertstate="firing"}` series.
8. Distinguish value **0**, **missing time series**, **stale**, **empty instant vector**, and **false comparison**, plus their impact on `for`.
9. Distinguish **Prometheus firing** from **Alertmanager notification delivered** amid `group_wait`, `group_interval`, `repeat_interval`, silences, inhibitions, and receiver errors.
10. Test label identity, annotation templates, multi-instance alerts, flapping, restarts/rule reloads, and query/rule evaluation errors.
11. Build test matrices, run safe labs, record expected/actual timelines, and integrate tests into CI.
12. Solve worked exercises and apply a pre-production alerting checklist.

> **Technical scope:** The Prometheus server/rule engine evaluates alert conditions; Alertmanager handles notifications. `promtool`, HTTP API, and YAML examples follow current official docs, though exact version/timing precision depends on evaluation cycles, scrape timing, and implementation details. Code snippets here are **examples for practice**, not pre-executed against your environment. Never stop production services, trigger live paging webhooks, or send synthetic incidents into production Alertmanager just to test.

## 1. Alerts Have Three Runtime States; Notification Is a Separate System

### 1.1. Consistent Terminology

| Concept | Meaning in Prometheus | Signal |
|---|---|---|
| **Inactive** | Expression returns no qualifying element for that label set; alert is no longer active | Not in active alerts API; prior `ALERTS` series goes stale |
| **Pending** | Expression returned an element, not yet held for full `for` duration | `ALERTS{alertstate="pending"} = 1` |
| **Firing** | Condition held for `for` (or no `for`); may stay firing via `keep_firing_for` | `ALERTS{alertstate="firing"} = 1` |
| **Resolved** | Formerly firing alert cleared its condition and left any firing hold window | Inactive in Prometheus; Alertmanager can track resolved state/event |
| **Notification** | Message dispatched by an Alertmanager receiver | Not synonymous with pending→firing transition |

“Resolved” mainly describes **the cleared-condition event/notification stream**; inside Prometheus's rule manager, an alert instance does not stay listed as “resolved” alongside pending/firing on the active alerts page once inactive.

### 1.2. Expressions Select Alert Instances as Vectors

```promql
up{job="api"} == 0
```

PromQL comparisons **without `bool`** act as filters:

- When `up=0`, the series remains in the instant vector (preserving value `0`).
- When `up=1`, the series **is dropped from the result**.
- When no `up` series exist, the expression returns an **empty vector**.

Prometheus alerting rules treat **every returned vector element** as active, **regardless of whether its sample value is nonzero**. Thus `up == 0` triggers even though the element's sample value is `0`.

### 1.3. Never Use `bool` as an Alert Filter Expression

```promql
up{job="api"} == bool 0
```

When `up=1`, a `bool` comparison still emits sample `0` **and keeps the series in the result**. Used as an alerting expression, Prometheus treats that series as **active**! That is a particularly severe condition bug.

**Correct:**

```promql
up{job="api"} == 0
```

**Use `bool` only** when you genuinely need 0/1 numeric values for math or display; if inside an alert rule, filter the result afterward per alerting semantics.

### 1.4. One Alert Rule Can Track Multiple Instances

```text
up{job="api",instance="api-a:8080"} = 0
up{job="api",instance="api-b:8080"} = 0
```

Rule `alert: InstanceDown` produces **two alert instances** with distinct label sets. Instance A might start pending at 10:00 while B starts at 10:03; they transition to firing independently despite sharing `alertname`.

Both `for` and `keep_firing_for` are tracked per **unique alert label-set identity**.

### 1.5. Basic Lifecycle State Diagram

```mermaid
stateDiagram-v2
  [*] --> Inactive
  Inactive --> Pending: expr returns element, for > 0
  Inactive --> Firing: expr returns element, for = 0
  Pending --> Firing: expr continuously returns element for `for`
  Pending --> Inactive: expr stops returning element
  Firing --> Inactive: expr stops returning element, keep_firing_for=0
  Firing --> Firing: still matching or within keep_firing_for
  Inactive --> Pending: condition reappears
```

This summarizes the core flow. If the condition flickers during `keep_firing_for`, an already-firing alert **remains firing** without cycling back through pending. If a rule changes alert labels, that creates a **new instance** rather than continuing the same state.

### 1.6. Why “No Notification Received” Does Not Mean “Rule Didn't Fire”

Once Prometheus enters firing:

```text
Prometheus rule
   │ firing
   ▼
Prometheus alert sender / Alertmanager discovery
   │ alerts with labels/StartsAt/EndsAt
   ▼
Alertmanager routing / grouping / dedup / silence / inhibition
   │ group_wait / group_interval / repeat_interval
   ▼
Receiver: email, chat, pager, webhook
```

Prometheus can fire cleanly while Alertmanager holds in `group_wait`, silences/inhibits the alert, or hits receiver retries. **Rule state testing** and **notification delivery testing** require separate evidence.

## 2. `for` and Timestamps: When Pending Becomes Firing

### 2.1. `for` Starts Counting at the First Matching Evaluation

Rule example:

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
        annotations:
          summary: 'API instance {{ $labels.instance }} unavailable'
```

At the 10:02 evaluation, the expression first returns an element for `api-a:8080`; assuming consecutive evaluations keep matching, the earliest firing timestamp in this example is **10:05** (10:02 + 3 minutes), not 10:04.

### 2.2. Reference Timeline Table at 1-Minute Interval

Simulated `up` inputs for API:

| Evaluation UTC | `up` | Does `up==0` Return Element? | State After Eval | Reason |
|---|---:|---|---|---|
| 10:00 | 1 | No | inactive | Service healthy |
| 10:01 | 1 | No | inactive | Not active |
| 10:02 | 0 | Yes | pending | `activeAt = 10:02` |
| 10:03 | 0 | Yes | pending | 1m elapsed |
| 10:04 | 0 | Yes | pending | 2m elapsed |
| 10:05 | 0 | Yes | **firing** | Full 3m reached |
| 10:06 | 1 | No | inactive | No `keep_firing_for` |

These are idealized evaluation ticks. The real failure likely occurred **between scrape/evaluation ticks**, so wall-clock lag from failure to firing **is rarely an exact flat 3 minutes**.

### 2.3. Progression Diagram

```text
Time:      10:00 10:01 10:02 10:03 10:04 10:05 10:06
up:           1     1     0     0     0     0     1
expr:         -     -    yes   yes   yes   yes     -
state:        I     I     P     P     P     F     I
duration:                 0m    1m    2m    3m

I = inactive, P = pending, F = firing
```

### 2.4. `for` Is Not a “Count of Bad Samples”

`for: 3m` does not mean “three `up=0` samples” or “three failed HTTP scrapes” universally. A rule on `evaluation_interval=1m` might query `rate(...[5m])` spanning dozens of scrapes. What matters is that the expression **continuously returns a matching element across rule evaluations for the configured duration**.

### 2.5. Note on Evaluation Cadence

With `evaluation_interval=30s` and `for: 3m`:

```text
first match at 10:02:00
pending evaluations: 10:02:00, :30, 10:03:00, ..., 10:04:30
earliest firing    : 10:05:00
```

If evaluations are missed, time out, or Prometheus restarts, the timeline shifts. Never treat paper timelines as proof of runtime execution without inspecting `activeAt` and rule health metrics.

### 2.6. Omitted `for` or `for: 0s`

```yaml
- alert: CriticalAPIUnavailable
  expr: up{job="api"} == 0
  labels:
    severity: critical
```

On the very first evaluation returning an element, the alert **fires immediately at that tick**. Even then, “firing immediately” differs from “paging immediately”: Alertmanager `group_wait`, routing, and receivers can delay delivery.

### 2.7. Difference Between `for` and PromQL Range Windows

```yaml
- alert: HTTPHighErrorRate
  expr: |
    sum(rate(http_requests_total{code=~"5.."}[5m]))
    /
    clamp_min(sum(rate(http_requests_total[5m])), 1)
    > 0.05
  for: 10m
```

`[5m]` is the **window computing `rate`** at each evaluation; `for: 10m` is **how long the threshold expression continuously returns elements**. They do not add up cleanly to “always 15 minutes from the first failing request”: ramping averages, scrape freshness, and evaluation alignment all affect timing.

### 2.8. `activeAt` Is the Anchor Timestamp

Prometheus `/api/v1/alerts` exposes `activeAt` per alert instance; for an unbroken active spell, that marks when pending started so Prometheus compares `for` against it. If the condition clears and returns later, a fresh active period starts with a new `activeAt`.

Never compute `for` from Alertmanager notification timestamps; Alertmanager adds grouping and routing delays on top.

## 3. Clearing Before `for`, After `for`, and Reoccurrence

### 3.1. Condition Clears While Pending

Rule `for: 3m`, evaluated every minute:

| t | `up` | Expr | State |
|---|---:|---|---|
| 00:00 | 1 | Empty | inactive |
| 01:00 | 0 | Match | pending |
| 02:00 | 0 | Match | pending |
| 03:00 | 1 | Empty | **inactive** |
| 04:00 | 0 | Match | **new pending** |
| 05:00 | 0 | Match | pending |
| 06:00 | 0 | Match | pending |
| 07:00 | 0 | Match | **firing** |

The first outage lasted 2 minutes before clearing and **never fired**. The second outage starts fresh at 04:00 and fires at 07:00.

### 3.2. Removing `for` Does Not Safely Fast-Forward Pending History

Changing `for: 3m` to `for: 0m` while alerts sit pending depends on rule-reload state restoration mechanics; never rely on live reloads as a “fast-forward” testing shortcut. Write dedicated test rules in lab/CI with recorded versions; production reloads need proper review and rollback.

### 3.3. Condition Clears After Firing

With `keep_firing_for` **omitted**:

```text
10:02 pending
10:05 firing
10:06 condition no longer matches
10:06 inactive/resolved in rule manager
```

This marks when the rule stops active evaluation; it **does not guarantee** Alertmanager sent a resolved notification at 10:06. Sender loops, `group_interval`, deduplication, `send_resolved`, delivery, and downstream channels all have independent schedules.

### 3.4. A Second Outage Does Not Accumulate `for` From the First

If an alert returns to inactive at 10:06 and re-matches at 10:07, the new instance gets `activeAt≈10:07` and `for` restarts from zero. You cannot add 2 pending minutes from before recovery to 1 minute afterward.

**Designed exception:** If `keep_firing_for` keeps an already-firing alert active across a brief false interval, that alert stays firing without starting a new `for` cycle.

### 3.5. “No Data” Is Not Always “Recovered”

Under `up==0`:

- `up=1` → condition false (series present, dropped by filter).
- `up` **missing** → expression empty.
- `up=0` → condition true.

From this rule's perspective, the first two both empty the vector, yet **their operational meanings differ sharply**. If a target **leaves service discovery**, `up==0` may **never fire** even though monitoring vanished.

Design separate discovery/coverage alerts, such as expected inventory checks or `absent_over_time` with explicit label scoping.

### 3.6. Condition Clearing Does Not Guarantee Alertmanager Sends “Resolved”

Resolved notifications depend on:

- Whether Alertmanager ever received and/or notified on the firing alert.
- Whether `send_resolved` is enabled on the receiver.
- Alertmanager grouping, dedup, and notification logs.
- Prometheus continuing to push updates/resolved ends per design.
- Network reachability and receiver health.

If an alert fired yet was silenced before `group_wait` expired, responders **never receive the firing notice**, so expecting paired “firing + resolved emails” in every test is wrong.

## 4. `keep_firing_for`: Condition Clears While Alert Stays Firing

### 4.1. Distinguishing the Two Durations

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        keep_firing_for: 5m
        labels:
          severity: page
        annotations:
          summary: 'API instance unavailable'
```

These durations control opposite ends:

- `for: 3m`: duration the condition must hold continuously before transitioning **pending → firing**.
- `keep_firing_for: 5m`: extra window an **already-firing** alert stays firing after its condition was last met, damping flapping and false recovery.

`keep_firing_for` never promotes an alert that has **not yet fired** into firing once its condition clears. It governs **firing → inactive**, not **pending → firing**.

### 4.2. Brief False Dip Example

```text
Evaluation cadence = 1m
for                  = 3m
keep_firing_for      = 5m

10:02 first match   → pending
10:05 match         → firing
10:06 no match      → still firing (inside grace period)
10:07 no match      → still firing
10:08 match again   → remains firing; hold timer cleared/reset
10:09 match         → firing
```

This models the behavior rather than proving an exact boundary tick. When the condition matches again at 10:08, the still-firing alert stays firing without starting a fresh `for` countdown.

### 4.3. Resolution After the Grace Window

Suppose the **last time the condition matched** was 10:05 with zero matches afterward. With `keep_firing_for: 5m` and 1m evaluations, the alert stays firing over subsequent ticks and turns inactive once the grace duration clears per implementation. Test the **exact boundary tick** with `promtool`/runtime APIs on your target version, since ticks and sample timestamps can diverge.

What is invariant semantically: it **does not resolve on the very first false tick** like `keep_firing_for: 0s`.

### 4.4. Never Add `for + keep_firing_for` as Detection Latency

A common misconception:

```text
for: 3m
keep_firing_for: 5m
→ "the alert will fire after 8 minutes"
```

False. Firing starts once the condition holds for `for`; `keep_firing_for` affects only **how long it lingers after the condition stops matching** once already firing.

### 4.5. Flapping Tests Must Cover Two Distinct Branches

| Branch | Data | Expected |
|---|---|---|
| Before firing | True 2m, false, then true again | Pending resets; grace does not make it fire |
| After firing | True ≥3m, false 2m, true again | Remains firing within `keep_firing_for: 5m` |
| After firing, long recovery | True ≥3m, false longer than grace | Eventually becomes inactive / resolved |
| After resolving | Condition true again | New pending cycle; requires full `for` again |

Those are four separate behaviors; testing only “condition turns false while firing” fails to test pending resets.

### 4.6. Do Not Use Grace Periods to Hide Extended Telemetry Outages

`keep_firing_for` absorbs occasional scrape hiccups, yet if metrics stop completely, Prometheus holds the alert for a few minutes and then silently resolves it even if the service remains broken. Pair with dedicated **missing-telemetry** and freshness/discovery alerts instead of expecting grace periods to cover data loss.

### 4.7. Changing Grace Alters Incident Behavior

Raising `keep_firing_for` from `0s` to `15m`:

- Reduces resolved/firing flapping noise.
- Makes Alertmanager see the alert firing longer post-recovery.
- Delays resolved notices for on-call responders.
- Extends active inhibitions over dependent alerts.

Review SLOs, escalation trees, and notification policies before rollout rather than copying another team's number.

## 5. Alert PromQL Conditions: Truthiness, Empty Vectors, and Comparisons

### 5.1. Alert Rules Expect an Instant Vector

Prometheus alerting rules evaluate an **instant vector**; each returned element spawns an alert instance for that label set. Scalar expressions require conversion if needed, while avoiding expressions that unconditionally emit elements.

Good examples:

```promql
up{job="api"} == 0

node_filesystem_avail_bytes{mountpoint="/data"} < 10 * 1024 * 1024 * 1024

sum by (job) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

### 5.2. Why `== bool 0` Is Dangerous

Suppose:

```text
up{instance="api-a"} = 1
up{instance="api-b"} = 0
```

Normal query:

```promql
up == 0
```

returns **only** `api-b` with sample value `0`. Boolean query:

```promql
up == bool 0
```

returns **both A and B**, A with value `0` and B with value `1`. Placed directly into an alert rule, **both A and B fire** because both remain vector elements!

### 5.3. `unless`, `and`, and Vector Matching Can Lose Identities

Example:

```promql
up{job="api"} == 0
unless on (instance)
maintenance_mode{job="api"} == 1
```

This suppresses alerts for instances in maintenance. However, if `maintenance_mode` duplicates labels or goes stale, results diverge from expectations. Unit tests must cover:

- With and without `maintenance` series.
- Maintenance = 0 vs. 1.
- Matching keys and cardinality.
- Multi-instance services.

### 5.4. `absent` and `absent_over_time`

If:

```promql
absent(up{job="api"})
```

emits an element when **zero `up{job="api"}` series exist**, it detects total job disappearance. It **does not** catch **one missing instance** while peers stay alive. Per-instance checks require expected target inventories or comparison recording rules.

Example:

```promql
absent_over_time(up{job="api"}[10m])
```

emits an element only when zero matching samples existed across all 10 minutes; never read it as “any failed scrape in the last 10m.”

### 5.5. `or vector(0)` Can Mask Missing Series

```promql
some_metric or vector(0)
```

replaces empty with an unlabeled `0`. That turns “missing telemetry” into “numeric 0” across alerts and charts. Never append zero fallbacks casually where missing metrics indicate failure.

### 5.6. Counter Alerts: `rate` and `increase`

```promql
rate(http_requests_total{job="api",code=~"5.."}[5m]) > 1
```

Each evaluation checks `rate` across `[5m]`, requiring at least two valid samples. Newly started targets may produce empty rates even while throwing errors—tests must include **warm-up periods** and insufficient-sample edge cases.

### 5.7. Ratios and Zero Denominators

Example:

```promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (job) (rate(http_requests_total[5m]))
> 0.05
```

With zero traffic, the denominator is 0 or empty, potentially yielding NaN/Inf. Enforce clear policy:

- Do not alert on error ratio below minimum traffic.
- Alert separately on unexpected traffic absence.
- Filter using a **minimum request rate** with matching keys.

Guarded version:

```promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job) (rate(http_requests_total[5m]))
  > 0.05
)
and on(job)
(
  sum by(job) (rate(http_requests_total[5m])) > 1
)
```

Avoid blindly applying `clamp_min(denominator,1)` because it alters semantics at low traffic.

### 5.8. `NaN`, `+Inf`, Stale, and Zero Are Distinct

| State | PromQL Representation | Effect |
|---|---|---|
| Sample 0 | Series present, value 0 | `metric == 0` keeps series |
| Sample 1 | Series present, value 1 | `metric == 0` drops series |
| Missing | No series in instant vector | Triggers no alert for that selector |
| Stale | Older sample superseded by stale marker | Instant vector drops series |
| NaN / Inf | Special numeric values | Comparison/filter semantics vary; test explicitly |
| `bool` filter | Retains elements with value 0 | Can trigger alerts unexpectedly |

### 5.9. Guard Self-Referencing Alert-Storm Rules

An alert counting firing alerts:

```promql
count(ALERTS{alertstate="firing"}) > 100
```

can help detect alert storms, though mind feedback loops and thresholds. Never use `ALERTS` queries to replace unit tests of application alert rules.

### 5.10. Two-Layer Validation

For every alert rule:

1. Test the **PromQL expression** across checkpoints (matching/empty, values, and labels).
2. Test **alert state** (`for`/`keep_firing_for`, label identity, evaluation cadence).

Testing both prevents confusing “PromQL matched at 10:05” with “the alert already fired at 10:05 when pending actually began at 10:04.”

## 6. Scrape Interval, Evaluation Interval, Lookback, and Staleness

### 6.1. Four Independent Clocks

```text
Application:         actual up/down failure times
Scrape interval:     when Prometheus polls target metrics
Evaluation interval: when PromQL rules evaluate
Alertmanager:        notification grouping and dispatch ticks
```

If an app fails at 10:00:10 with 30s scrapes and 1m rule evaluations, `up==0` may first be seen at 10:01:00, making `for: 5m` fire near 10:06:00 rather than 10:05:10.

### 6.2. Build a Verification Timeline Table

Log every stage for tests:

```text
t_event_down
t_scrape_detects_up_0
t_first_rule_evaluation_matching
t_pending_activeAt
t_firing
t_event_recovered
t_scrape_detects_up_1
t_first_rule_evaluation_without_match
t_resolved_or_keep_firing_expiry
t_alertmanager_receipt
t_notification_sent_or_suppressed
```

This is a genuine **end-to-end timeline**, not just “app stopped” and “email landed.”

### 6.3. Lookback Delta Does Not Mean Fresh Samples

Prometheus instant queries search backward within lookback for the newest valid sample when evaluation timestamps don't align with scrapes. If scraping stopped without a stale marker yet, an old sample lingers briefly, shifting when conditions turn true or false.

Never cite a lookback-carried value as proof a target is alive. Include `stale` and explicit missing slots in tests alongside 0/1 points.

### 6.4. Staleness Markers

Prometheus writes stale markers when series vanish or targets leave discovery, preventing instant selectors from reading stale values inside lookback. Edge cases exist across restarts and discovery transitions, so never assert a target vanishes **the exact millisecond** it shuts down.

### 6.5. Scrape Error vs. Target Removed from Discovery

**Scrape fails while target stays discovered:**

```text
up{job="api",instance="api-a"} = 0
```

**Target dropped from discovery:**

```text
up{job="api",instance="api-a"} may go stale or disappear
```

`up==0` treats these **differently**. In dynamic autoscaling/Kubernetes fleets, pair it with expected target counts and no-data alerts.

### 6.6. Empty Evaluations Reset `for`

Example:

```text
10:00 expr match     → pending
10:01 expr match     → pending
10:02 expr empty     → inactive (pending reset)
10:03 expr match     → new pending
```

Scrape gaps or staleness can cause this even while the app stays broken. `keep_firing_for` **never rescues pending alerts**; fix telemetry reliability, query robustness, or thresholds/timing instead.

### 6.7. Range Windows Must Hold Enough Samples

Alert:

```promql
rate(http_requests_total[1m]) > 100
```

under 60s scrapes frequently sees only one sample per evaluation window, making `rate` return empty and resetting pending continuously. Size range windows safely above scrape intervals and jitter (typically spanning multiple scrapes, verified in practice).

### 6.8. Missed Rule Evaluations

If overloaded queries stall a 30s rule group for 2 minutes, ticks get skipped. `for` still compares against `activeAt`, though missed intervals leave continuous matching unverified across that gap. Watch `prometheus_rule_group_iterations_missed_total` (or version equivalents), duration metrics, and logs.

Never promise textbook test timing as an SLA while rule groups lag.

### 6.9. Query Offset and Remote Ingestion Lag

Prometheus supports `query_offset` per group or `global.rule_query_offset` to lag evaluations while remote data settles. A 2m offset evaluates **data from 2 minutes prior**, shifting detection and recovery latencies accordingly; document effective offsets in tests.

### 6.10. End-to-End Latency Sums Every Stage

Latency model:

```text
Detection latency:
  event → next scrape/ingest → next rule evaluation

Persistence:
  for duration + evaluation quantization

Notification:
  Prometheus alert delivery → Alertmanager group_wait/group_interval
  → receiver retries/network/channel
```

Never promise “`for:5m` guarantees paging in 5m flat” without measuring the entire chain.

## 7. Label Identity, Annotations, and Churn That Resets Pending

### 7.1. Identity Equals `alertname` Plus Labels

Rule:

```yaml
- alert: APIHighLatency
  expr: |
    histogram_quantile(
      0.95,
      sum by (job, instance, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    ) > 0.5
  for: 10m
  labels:
    team: platform
    severity: warning
  annotations:
    summary: 'High p95 on {{ $labels.instance }}'
```

Expression output labels, `alertname`, and rule `labels` combine to identify each alert instance. Any label shift between ticks spawns a **new alert instance** and restarts `for`.

### 7.2. Never Put Changing `$value` Inside Labels

**Broken:**

```yaml
labels:
  severity: warning
  current_p95: '{{ $value }}'
```

`$value` shifts every evaluation, churning alert identity, resetting pending continuously, inflating `ALERTS` cardinality, and triggering notification floods.

**Correct:**

```yaml
labels:
  severity: warning
annotations:
  description: 'Current p95={{ $value }}s'
```

Annotations do not participate in identity; reserve them for dynamic context and runbook info.

### 7.3. Rule Labels Override Expression Labels

Rule-level `labels` override matching label names emitted by the expression. If the metric returns `team="payments"` while the rule sets `team: platform`, effective alert routing uses `platform`. Tests must assert **final alert labels**, not just raw metric selector labels.

### 7.4. Aggregation Changes Alert Granularity

```promql
sum(rate(http_requests_total{code=~"5.."}[5m])) > 10
```

Stripping `job`/`instance` collapses everything into one global alert. For per-job alerts:

```promql
sum by (job) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

Match aggregation keys to operational scope without keeping high-cardinality per-request labels.

### 7.5. Testing Staggered Instance Failures

Input:

```text
api-a unhealthy starting t=2m
api-b unhealthy starting t=4m
for=3m, evaluation interval=1m
```

Expected:

```text
api-a firing at t=5m
api-b firing at t=7m
```

Assert each distinct label set explicitly rather than grouping everything vaguely by `alertname`.

### 7.6. External Labels and Alertmanager Fingerprints

Prometheus attaches `external_labels` when forwarding alerts; HA replicas dedup cleanly in Alertmanager only when their resulting alert labels align properly. Leaving distinct `replica=a/b` labels unstripped causes Alertmanager to treat one outage as two alerts.

**Runtime Alertmanager tests** should capture final received labels post-relabeling.

### 7.7. Separate Roles of Severity, Team, and Annotations

- `severity`/`team`: stable identity labels driving routing and deduplication.
- `summary`/`description`/`runbook_url`: human-readable annotations.
- Dynamic measurements (latency, counts): belong in **annotations**.
- Dynamic labels cause identity churn and paging storms.

### 7.8. Keep Raw URLs and User IDs Out of Alert Labels

Grouping by `path="/order/12345"` explodes cardinality and churns pending state. Normalize route labels in instrumentation or aggregate to bounded dimensions:

```promql
sum by (job, route) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
```

using normalized templates like `/order/{id}` rather than masking cardinality blindly via `labeldrop`.

### 7.9. Rule Label Changes During Rollouts

Changing `severity: warning` to `severity: critical` alters alert identity: old alerts resolve while new ones start `for` fresh. Rollout testing must cover dual-label transition effects and Alertmanager routing changes.

### 7.10. Shared Alert Names Do Not Imply One Alert Instance

Multiple rules may share an `alertname` if their label sets stay distinct; `promtool` `alert_rule_test` expects the **union of all firing alerts** under that name. Avoid duplicate alert names across rule files unless operationally justified.

## 8. Building Your First `promtool test rules` Suite

### 8.1. Unit Tests Replace Live Fault Injection for Logic

`promtool test rules` replays synthetic input time series, evaluates rules, and asserts **firing alerts** (labels/annotations) alongside standalone PromQL expression checks—without touching live Prometheus servers or paging anyone.

### 8.2. Lab Layout

```text
lab/
├── rules.yml              # rules under test
└── rule-tests.yml         # input_series + assertions
```

Both files are **illustrative examples**; create them in an authorized lab workspace and review before promoting to production.

### 8.3. `rules.yml`

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
          team: platform
        annotations:
          summary: 'API instance {{ $labels.instance }} is unavailable'
          description: 'Prometheus has observed up=0 for 3 minutes.'
```

### 8.4. `rule-tests.yml` — Covering Two Outage Cycles

```yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: api-down-pending-firing-recovery-repeat
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t=0..12m, one token per minute
        values: '1 1 0 0 0 0 1 1 0 0 0 0 0'

    alert_rule_test:
      # T=0: healthy, not firing
      - eval_time: 0m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=2: just entered pending
      - eval_time: 2m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=4: under 3m still
      - eval_time: 4m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=5: full 3m continuous, firing
      - eval_time: 5m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'

      # T=6: recovery, no keep_firing_for set
      - eval_time: 6m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=8: second cycle, pending only
      - eval_time: 8m
        alertname: APIInstanceDown
        exp_alerts: []

      # T=11: full 3m in second cycle
      - eval_time: 11m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'

    promql_expr_test:
      - expr: 'up{job="api"} == 0'
        eval_time: 2m
        exp_samples:
          - labels: 'up{job="api",instance="api-a:8080"}'
            value: 0

      - expr: 'up{job="api"} == 0'
        eval_time: 6m
        exp_samples: []
```

### 8.5. Running the Tests

```bash
# Run in the lab directory holding both YAML files.
promtool check rules rules.yml
promtool test rules rule-tests.yml
```

`promtool check rules` checks syntax/PromQL while `promtool test rules` validates simulated evaluations. Neither proves Alertmanager received or delivered notifications.

### 8.6. Visual Fixture Timeline

```text
index:   0  1  2  3  4  5  6  7  8  9 10 11 12
time m:  0  1  2  3  4  5  6  7  8  9 10 11 12
up:      1  1  0  0  0  0  1  1  0  0  0  0  0
state:   I  I  P  P  P  F  I  I  P  P  P  F  F

I=inactive, P=pending, F=firing
```

**Caution:** `alert_rule_test.exp_alerts: []` asserts only **no firing alerts**. Both t2 (pending) and t6 (inactive) expect empty. To prove pending specifically, inspect live UI/`/api/v1/alerts`/`ALERTS` or version-specific state checks.

### 8.7. Regression Catching `for` Changes

Changing `for: 3m` to `for: 4m` without updating expectations breaks the t5m firing assertion—flagging an SLO-impacting behavioral shift for on-call review.

### 8.8. Multi-Instance Expected Outputs

If API A fails at t2 and API B fails at t4:

```text
at t5: A firing, B pending  → exp_alerts lists only A
at t7: A firing, B firing   → exp_alerts lists A and B
```

Never put regex matchers like `instance=~"api-.*"` into `exp_labels`; expected labels must be exact literal strings per instance.

## 9. Adding Negative Cases, Missing Samples, and PromQL Checks

### 9.1. Recovery Before Firing Resets Pending

Another case for the same `for:3m` rule:

```yaml
tests:
  - name: pending-recovery-reset
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        values: '1 0 0 1 0 0 0 0'
    alert_rule_test:
      - eval_time: 2m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 3m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 6m
        alertname: APIInstanceDown
        exp_alerts: []
      - eval_time: 7m
        alertname: APIInstanceDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: page
              team: platform
            exp_annotations:
              summary: 'API instance api-a:8080 is unavailable'
              description: 'Prometheus has observed up=0 for 3 minutes.'
```

t1→t2 lasts under 3m, t3 clears, t4 restarts a **fresh** pending period, and t7 fires.

### 9.2. `_` and `stale` in `promtool` Fixtures

Unit testing docs support:

- `_`: missing sample at that slot.
- `stale`: staleness marker.
- `1+0x3`: four values equal to 1.
- `0x3`: four values equal to 0.

Example:

```yaml
input_series:
  - series: 'up{job="api",instance="api-a:8080"}'
    values: '1 0 0 stale _ _ 0 0 0 0'
```

`_` does not guarantee an instant query becomes **immediately empty**, because lookback can carry prior samples; `stale` explicitly stops lookback. Verify expected PromQL query outputs at each tick rather than guessing from `_`.

### 9.3. Three Distinct Failure Cases to Separate

| Fixture | Real-World Meaning | Typical `up==0` Result |
|---|---|---|
| `up=0` | Target discovered, scrape failed | Matches → pending/firing |
| `up=1` | Target scraped cleanly | Dropped by filter → inactive |
| `up` stale/absent | Target vanished or stopped reporting | Often empty → does not alert |

That is why **discovery loss tests** must remain separate from **HTTP endpoint failure tests**.

### 9.4. PromQL Tests Are Not Alert State Tests

```yaml
promql_expr_test:
  - expr: 'up{job="api",instance="api-a:8080"} == 0'
    eval_time: 2m
    exp_samples:
      - labels: 'up{job="api",instance="api-a:8080"}'
        value: 0
```

This proves PromQL matched at t2, **not** that the alert fired at t2 when `for > 0`.

### 9.5. Time-Dependent Rules

Unit tests default to starting at the Unix epoch. Set `start_timestamp` when testing `hour()`, `day_of_week()`, or time-formatted labels:

```yaml
tests:
  - name: time-zone-boundary
    start_timestamp: '2026-12-01T00:00:00Z'
    interval: 1m
    input_series: []
    # eval_time remains relative offset from start_timestamp
```

Never pass wall-clock timestamps into `eval_time` after setting `start_timestamp`.

### 9.6. Floating-Point Fuzzy Compare

`fuzzy_compare: true` tolerates tiny ULP floating-point discrepancies. Never use it to waive large firing-time, label, severity, or value bugs.

### 9.7. Evaluation Order

If an alert reads a recording rule from another group, tests may specify:

```yaml
group_eval_order:
  - recording-group
  - alerting-group
```

Still test runtime lag risks too: separate groups in production can run at staggered intervals or offsets.

### 9.8. Duplicate Alertnames

When multiple rules share an `alertname`, `promtool` compares against the **union of all firing alerts** bearing that name. Listing only one rule's firing alerts will fail if another rule also fires under the same name.

### 9.9. Testing Templated Annotations

With input label `instance=api-a:8080` and annotation:

```yaml
summary: 'API instance {{ $labels.instance }} is unavailable'
```

Expected:

```yaml
exp_annotations:
  summary: 'API instance api-a:8080 is unavailable'
```

Keep dynamic `$value` strings inside annotations rather than labels so alert identity stays stable.

### 9.10. Assertions Before, At, and After Firing

A thorough suite covers:

```text
before first match   → not firing
first matching tick  → not firing if for>0
just before for      → not firing
at threshold         → firing
first recovered tick → not firing if keep=0
reoccurrence         → fresh pending
second threshold     → firing
```

Supplement “not firing” checks with runtime pending inspection when three-state verification is required.

## 10. Testing `keep_firing_for` with Dedicated Fixtures

### 10.1. Dedicated Grace-Period Rule

In the lab, `grace-rules.yml`:

```yaml
groups:
  - name: grace-test
    interval: 1m
    rules:
      - alert: APIInstanceDownWithGrace
        expr: up{job="api"} == 0
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: warning
```

Confirm your `promtool`/Prometheus version supports `keep_firing_for` before running; if not, note the limitation and upgrade rather than silently deleting the field.

### 10.2. `grace-tests.yml`

```yaml
rule_files:
  - grace-rules.yml

evaluation_interval: 1m

tests:
  - name: keep-firing-after-recovery
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t0=1; t1-t3=0; t4-t8=1; t9-t11=0
        values: '1 0 0 0 1 1 1 1 1 0 0 0'
    alert_rule_test:
      - eval_time: 2m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 3m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 4m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 5m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
      - eval_time: 8m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 10m
        alertname: APIInstanceDownWithGrace
        exp_alerts: []
      - eval_time: 11m
        alertname: APIInstanceDownWithGrace
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              severity: warning
            exp_annotations: {}
```

Explanation: t1 starts pending, t3 fires after 2m; t4/t5 are false yet held in grace; by t8 (>3m unmatched) it is inactive; t9 starts new pending; t11 fires again. Assertions avoid sitting right on exact boundary tick t6 to focus on core semantics independently of rounding details.

### 10.3. Two Essential Negative Tests

1. **Before firing:** true t1, false t2, true t3. Since it hadn't fired at t1, grace must not hold pending across the false gap.
2. **After grace:** fired, then false past grace expiry. Assert an unmistakably post-grace tick to prove it actually resolves instead of getting stuck firing forever.

### 10.4. Brief Recovery Followed by Re-Failure

```text
t1..t3 condition true  → fires at t3
t4..t5 condition false → grace holds firing
t6..t7 condition true  → continues firing
t8..N condition false  → grace re-starts from last-met time
```

Add explicit tests if flapping suppression is critical, documenting exact ticks and Prometheus versions at boundaries.

### 10.5. Why Grace Never Replaces Missing-Telemetry Alerts

If an exporter drops dead for minutes, a firing alert lingers briefly and then quietly resolves. That **does not mean the service recovered**. Run parallel telemetry-loss and discovery-absence alerts.

## 11. Verifying Pending and Firing at Prometheus Runtime

### 11.1. Three Runtime Observation Sources

| Source | Value | Limitations |
|---|---|---|
| Prometheus **Alerts** UI | Lists active pending/firing states and labels | Requires Prometheus UI access |
| `GET /api/v1/alerts` | JSON active alerts with `state` and `activeAt` | Point-in-time snapshot, not history |
| `ALERTS{alertstate="pending"|"firing"}` | Synthetic TSDB series | Active states only; turns stale once inactive |

### 11.2. Reading the Active Alerts API

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

**Illustrative** response:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "APIInstanceDown",
          "job": "api",
          "instance": "api-a:8080",
          "severity": "page",
          "team": "platform"
        },
        "annotations": {
          "summary": "API instance api-a:8080 is unavailable"
        },
        "state": "pending",
        "activeAt": "2026-12-01T10:02:00Z",
        "value": "0e+00"
      }
    ]
  }
}
```

This illustrates an **instant snapshot**, not live executed output. Once the rule fires at 10:05, `state` flips to `firing` while `activeAt` continues reflecting `10:02`.

### 11.3. Querying the Synthetic `ALERTS` Metric

```promql
ALERTS{alertname="APIInstanceDown",alertstate="pending"}

ALERTS{alertname="APIInstanceDown",alertstate="firing"}
```

Per Prometheus docs, sample value equals **1 while in that alert state**, turning stale when leaving it:

```text
10:02 pending: ALERTS{alertstate="pending"} = 1
10:05 firing:  ALERTS{alertstate="firing"}  = 1
10:06 resolved, keep=0: no active ALERTS series remains
```

Never query `ALERTS{alertstate="pending"} == 0` looking for ended pending—stale series vanish instead of flipping to 0.

### 11.4. Direct Query API Calls

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown",alertstate="pending"}'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown",alertstate="firing"}'
```

Run **while the lab fault is active**; otherwise instant queries return empty and will not replay past pending spells automatically.

### 11.5. Querying History with `query_range`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=ALERTS{alertname="APIInstanceDown"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:10:00Z' \
  --data-urlencode 'step=30s'
```

Each step in `query_range` evaluates the instant selector at that step rather than dumping raw sub-second rule ticks. Synthetic `ALERTS` tracks rule ticks and staleness; check both rule intervals and raw source timestamps around boundaries.

### 11.6. `ALERTS` Does Not Prove Notification Delivery

`ALERTS{alertstate="firing"}=1` proves Prometheus is firing (per internal state), **not that Alertmanager received or dispatched notifications**.

Likewise, an old Slack post stays visible after `ALERTS` goes stale without proving Prometheus is still firing.

### 11.7. Inspecting Loaded Rules and Health

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

`/api/v1/rules` shows loaded groups, rule state, and evaluation health depending on version. Confirm:

- Rules **loaded** from the expected file/config.
- Expression and `for` match expectations.
- Group `lastEvaluation`, `evaluationTime`, and health look clean.
- No evaluation errors or missed iterations occurred.

Never mistake YAML committed in Git for **currently loaded runtime config** in Prometheus.

### 11.8. Rule Errors and Missed Evaluations

Common internal metrics:

```promql
prometheus_rule_evaluation_failures_total

prometheus_rule_group_iterations_missed_total

prometheus_rule_group_last_duration_seconds
```

Inspect labels in your version. If evaluation failures climb, silence may reflect **broken evaluation**, not safe application state.

### 11.9. Auditing `activeAt` Checkpoints

Example log:

```text
first matching evaluation: 10:02
for: 3m
observed activeAt: 10:02
observed first firing: 10:05 (after evaluation)
first nonmatching evaluation: 10:06
keep_firing_for: absent
observed active alert removed: around 10:06
```

If timings diverge, inspect evaluation interval, scrape timestamps, rule expressions, reloads/restarts, labels, and server clocks before altering `for`.

### 11.10. Checking Pending in the Prometheus Alerts UI

Visit **Status → Rules/Alerts** (exact path varies by UI version) and expand the rule to view pending/firing states and current values. Always stamp screenshots with UTC timestamps, server/replica IDs, and labels.

## 12. Distinguishing Alertmanager Receipt from Notification Delivery

### 12.1. Why Test Both Systems?

Prometheus decides **whether a condition persisted long enough**. Alertmanager decides **whom to page, when, how to group, and whether silences, inhibitions, or deduplication suppress it**.

A firing Prometheus alert never reaches Slack directly without going through Alertmanager routing and receivers.

### 12.2. Alertmanager Timing Parameters

| Parameter | Role | Do Not Confuse With |
|---|---|---|
| `group_wait` | Initial wait before sending the first notice for a new group | `for` |
| `group_interval` | Wait before sending updates when a group changes | Rule evaluation interval |
| `repeat_interval` | Resend interval while alerts keep firing unchanged | `keep_firing_for` |
| `send_resolved` | Whether resolved notices get dispatched | Prometheus rule self-resolving |
| `resolve_timeout` | Fallback expiration when sender omits `EndsAt` | `keep_firing_for` or retention |

Internal schedulers, HA gossip dedup, and throttling influence exact dispatch times—never guarantee sub-second notification timestamps.

### 12.3. Lab Alertmanager Routing Example

```yaml
route:
  receiver: lab-webhook
  group_by: [alertname, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: 'http://notification-sink.lab:5001/alerts'
        send_resolved: true
```

`notification-sink.lab` represents an **authorized internal lab HTTP sink**, never live Slack/PagerDuty. Verify Alertmanager config schema and privacy controls on sink logs.

### 12.4. Example Notification Dispatch Timeline

```text
10:02 Prometheus alert pending
10:05 Prometheus alert firing
10:05 Alertmanager receives new firing alert
10:05:30 Earliest likely group notification (group_wait=30s, unmuted)
10:06 Prometheus condition clears, keep_firing_for=0
10:06+ Alertmanager may dispatch resolved notice per route/scheduler/receiver policy
```

`10:05:30` **illustrates a healthy lab sink with zero silencing/dedup**, not a guaranteed SLA everywhere.

### 12.5. Recovery Before `group_wait`

If an alert fires at 10:05 and clears at 10:05:15 while `group_wait=30s`, Alertmanager can suppress the firing notice entirely. Never demand “every firing alert must trigger an email” when routing intentionally batches out short spikes.

### 12.6. Silences, Inhibitions, and Mute Time Intervals

Alertmanager can hold a firing alert without paging due to:

- A matching **Silence**.
- **Inhibition** from a higher-priority alert (e.g., cluster down inhibiting pod down).
- Active **mute/active time intervals** on the route.
- Grouping/dedup history in the notification log.

Capture active silences/inhibitions during tests rather than modifying Prometheus rules when receivers are intentionally muted.

### 12.7. Alertmanager API v2

Key endpoints:

```text
GET /api/v2/alerts
GET /api/v2/alerts/groups
POST /api/v2/alerts
```

In authorized environments, use GET to inspect active alerts and groups. **Never POST synthetic alerts to production Alertmanager**—it pages real responders, corrupts dedup logs, and pollutes incident metrics. Test POSTs only in an isolated lab Alertmanager.

### 12.8. `StartsAt`, `EndsAt`, and `resolve_timeout`

Alertmanager APIv2 tracks `startsAt` and `endsAt`. Prometheus periodically refreshes firing alerts and sends `EndsAt` updates on resolution; `resolve_timeout` primarily handles senders that omit `EndsAt`. Never tune `resolve_timeout` trying to adjust Prometheus's `for`.

### 12.9. Why Resolved Notifications Can Lag

Transitioning firing → inactive passes through:

1. Prometheus evaluates and updates internal state.
2. Alert sender pushes updated state/`EndsAt` to Alertmanager.
3. Alertmanager updates the group.
4. Receiver `send_resolved`, dedup, and scheduler decide dispatch.

Network hiccups or Alertmanager downtime delay notices; audit API states and notification logs instead of guessing from one UI clock.

### 12.10. Three-Tier Result Reporting

Record separately:

```text
PROMETHEUS_RULE_STATE = FIRING at 10:05
ALERTMANAGER_RECEIVED  = YES at 10:05:03
NOTIFICATION_DELIVERED = NO (silenced intentionally)
```

Here **rule tests pass**, transport passes, and suppressed delivery is **EXPECTED**. Never mark the whole pipeline “FAIL” when policy intentionally muted delivery.

## 13. Testing Resolution, Notification, and Incident Closure

### 13.1. “Condition Cleared” Means Four Distinct Milestones

1. Raw input metric returned to normal (e.g., `up=1`).
2. Next rule evaluation returned zero vector elements.
3. Prometheus alert instance became inactive (past any grace hold).
4. Alertmanager and receiver updated resolved state/notification.

Always specify **which milestone** a test verifies rather than summarizing with one vague checkmark.

### 13.2. Resolution Milestones Table

| Milestone | Evidence to Collect | What It Confirms |
|---|---|---|
| Application recovered | Health checks, traffic, logs | Service truly healthy |
| Next clean scrape | `up=1`, sample timestamps | Prometheus ingested recovery |
| Next non-matching evaluation | Instant query returns empty | Rule condition cleared |
| Alert inactive | `/api/v1/alerts` or stale `ALERTS` | Prometheus dropped active alert |
| Alertmanager resolved | Alertmanager API / `EndsAt` | Alertmanager marked resolved |
| Resolved notice delivered | Receiver sink logs | On-call notified |

If `send_resolved=false`, log `NOT_APPLICABLE` / `EXPECTED_SUPPRESSED` instead of a fake PASS.

### 13.3. Recovery Before Firing (`for` Check)

```text
t1 pending
t2 pending
t3 condition false (for=3m not met)
```

Expected:

- Prometheus alert returns to inactive.
- No firing event sent.
- No resolved notice expected since it never fired/notified.

### 13.4. Firing Followed by Recovery

```text
t1 pending
t4 firing
t5 condition false
keep_firing_for=0
```

Expected:

- Prometheus transitions to inactive after t5 evaluation.
- Alertmanager updates resolved after transport/scheduler delay.
- Receiver sends resolved if configured and previously notified.

### 13.5. Firing with Grace Period

```text
t1 pending
t4 firing
t5 first false
keep_firing_for=5m
```

Expected: Prometheus **stays firing** during grace rather than resolving at t5. Also assert a tick well past grace to confirm eventual resolution.

### 13.6. Repeated Flapping

```text
bad (meets for) → firing
good 1m → still firing (grace)
bad 1m → still firing
good > grace → resolved
```

Count dispatched firing/resolved messages; grace suppression should yield fewer notifications than raw state toggles.

### 13.7. When Alertmanager Is Unreachable

Prometheus keeps firing while Alertmanager is down/partitioned: rule state works, delivery fails. Inspect `/api/v1/alertmanagers`, alert-sender metrics, and Alertmanager health/logs—never rewrite `up==0` trying to force pages through.

### 13.8. Testing Receivers via a Controlled Sink

A mock sink only needs to log:

```text
received_at_utc
group_key
receiver_name
alert labels/fingerprint
notification status (firing/resolved)
StartsAt/EndsAt
HTTP response status
```

Strip credentials, PII, tokens, and sensitive payloads. Keep sinks inside isolated lab networks with short retention, completely disconnected from live on-call paging.

### 13.9. “HTTP 200 Sent” Does Not Guarantee Human Receipt

A webhook returning HTTP 200 proves **HTTP transport succeeded**, yet downstream Slack/email/pager queues can still drop messages. End-to-end delivery requirements need verification at the target channel or downstream acks.

### 13.10. Where Does Resolution SLA Start?

Define explicitly:

- **Detection recovery latency:** app recovers → Prometheus inactive.
- **Notification recovery latency:** app recovers → resolved notice lands.
- **Incident close latency:** app recovers → responder/automation closes ticket.

Never blame scrape/rule intervals for Alertmanager queue delays without separating checkpoints.

## 14. Pitfalls That Break Alert Tests: Missing Data, Flapping, Restarts, and Reloads

### 14.1. Pending Resets Because Series Disappeared

An alert:

```promql
sum by (job) (
  rate(api_http_requests_total{code=~"5.."}[5m])
) > 10
```

sits pending. If the app loses all `api_http_requests_total` metrics, the query turns empty and pending **resets**—without errors dropping at all.

Prevent this by testing **no-data** inputs and maintaining independent telemetry-completeness alerts tied to expected job/target inventories.

### 14.2. Missing Ratio Denominators

In error ratios, losing total requests while errors still exist produces empty/`Inf`/`NaN`. Mitigate by:

- Aligning join keys cleanly.
- Enforcing minimum traffic floors.
- Alerting separately on missing data.
- Testing missing numerator and missing denominator individually.
- Never forcing 0 as proof of “100% healthy.”

### 14.3. Threshold Flapping

Rule:

```yaml
- alert: APIHighLatency
  expr: job:api_latency_p95:seconds > 0.5
  for: 5m
```

1m inputs:

```text
p95: 0.49 0.51 0.53 0.48 0.56 0.57 0.49 ...
```

The breach never lasts 5 uninterrupted minutes, leaving the alert **stuck oscillating pending → reset** without firing. That might be **intentional** for sustained-SLO policies.

To catch choppy spikes, adjust `for`, thresholds, or smoothing windows deliberately with tests guarding false positives.

### 14.4. Label Churn Prevents `for` Completion

```yaml
- alert: LatencyHigh
  expr: job:latency_p95:seconds > 0.5
  for: 10m
  labels:
    current_value: '{{ $value }}'
```

Changing `$value` generates a brand-new alert identity every tick, starving `for=10m` indefinitely even under continuous high latency. Move dynamic values into `annotations`.

### 14.5. Restarts May Preserve or Lose State

Prometheus persists `ALERTS` / evaluation checkpoints and can restore pending/firing state under compatible versions and configs. Never **guarantee** unbroken `for` across restarts/reloads, especially if source labels, rule names, expressions, external labels, or TSDB state changed.

Test rolling restarts in staging:

1. Drive an alert into pending.
2. Restart one replica per runbook.
3. Inspect `activeAt` and state post-recovery.
4. Watch for unexpected firing shifts.
5. Check peer HA replicas and Alertmanager dedup.

### 14.6. Syntax Errors Prevent Rule Reloads

Invalid YAML prevents `POST /-/reload` from loading updates, silently leaving older rules running (depending on reload behavior). An HTTP 200 reload response alone never guarantees new rules took effect.

Run:

```bash
promtool check rules rules.yml
```

and confirm loaded effective rules via `/api/v1/rules`, logs, and rule manager metrics. Only call `POST /-/reload` in authorized environments with lifecycle endpoints enabled.

### 14.7. Rule Group Limits

Rule groups can enforce output limits on alerts/series. Exceeding limits fails group evaluation and clears pending/firing state for that rule—which is **not** application recovery.

Test limit behavior safely in staging without exploding production cardinality, monitoring rule evaluation errors and dropped labels.

### 14.8. Query Errors and Timeouts

Heavy queries timing out fail evaluation rather than cleanly evaluating false. Track:

```text
rule lastEvaluation
rule health / lastError
evaluation duration
missed iterations
ALERTS transitions
Prometheus logs
```

Never call empty alert state “resolved” while rule evaluations fail.

### 14.9. Alertmanager Route Label Changes

Renaming `team=platform` → `team=backend` causes:

- New alert identity in Prometheus.
- Different Alertmanager receiver route.
- Different notification group key.
- Reset deduplication context.

Test both rule labels and Alertmanager routing configs together.

### 14.10. “Low Value in Grafana” ≠ False Rule Condition

Grafana uses downsampling, dynamic min steps, offsets, or different tenants/datasources. Rule evaluations run **strictly on the Prometheus hosting the rule** at exact rule ticks. Query the exact rule expression against that Prometheus timestamp when investigating disputes.

### 14.11. Native Histograms and PromQL Sample Compatibility

On p95 alerts, migrating classic `_bucket` metrics to native histograms empties legacy `_bucket` queries, resetting pending and dropping alerts silently. Test schema migrations explicitly:

```promql
# Classic histogram:
histogram_quantile(0.95,
  sum by (job, le) (rate(http_request_duration_seconds_bucket[5m])))

# Native histogram:
histogram_quantile(0.95,
  sum by (job) (rate(http_request_duration_seconds[5m])))
```

Run dual coverage deliberately during cutovers rather than overlapping blind changes, and test alerts on actual sample types.

### 14.12. `NaN` and Missing Denominator Samples in Ratios

Test both `denominator=0` and `denominator=missing` via `promql_expr_test` before testing alert transitions. Never equate both with numeric `0` when PromQL emits empty or `NaN`/`Inf`.

## 15. CI: Linting, Unit Tests, Regression Suites, and Policy Reviews

### 15.1. Four Testing Layers

| Layer | Check | Tool |
|---|---|---|
| Syntax | Valid YAML and PromQL syntax? | `promtool check rules` |
| Semantics | Expression matches/empties cleanly on fixtures? | `promtool` `promql_expr_test` |
| State | Alert fires at exact ticks with exact labels/annotations? | `promtool` `alert_rule_test` |
| Integration | Runtime pending/firing and Alertmanager delivery/resolution? | Lab Prometheus + API + Alertmanager sink |

Never merge four layers into “tests passed” when only syntax lint ran.

### 15.2. Recommended CI Flow

```text
Review changed alert rules
   ↓
promtool check rules
   ↓
promtool test rules
   ↓
Review test cases & expected labels
   ↓
Optional sandbox runtime state tests
   ↓
Alertmanager route/receiver integration tests
   ↓
Canary deployment
   ↓
Production monitored rollout
```

Every stage needs clear ownership and pass/fail evidence. Keep production Alertmanager credentials completely out of CI unit-test steps.

### 15.3. Example CI Commands

```bash
promtool check rules ./alerts/api.yml
promtool test rules ./tests/api-tests.yml
```

Paths are illustrative; real CI jobs fail builds on non-zero exit codes.

### 15.4. Validating Referenced Rule Paths

`rule_files` inside test YAMLs resolves relative to test location/command working directory per `promtool` rules. Moving folders breaks tests via **missing file paths**, distinct from logic regressions.

### 15.5. Change Test Matrix per Rule PR

Every PR editing `expr`, `for`, `keep_firing_for`, or `labels` should cover:

- Healthy input.
- First matching tick.
- Tick strictly before firing.
- Exact firing tick.
- Recovery before firing.
- Recovery after firing.
- Re-failure after recovery.
- Missing/stale input.
- Multi-instance label sets.
- Expected annotations and routing labels.
- Alertmanager routing impact if labels/severity changed.

### 15.6. Matching Binary Versions

Never test rules destined for an older Prometheus server using a much newer `promtool` that silently permits newer syntax/fields. Pin compatible versions in CI and record:

```text
prometheus version
promtool version
alertmanager version
unit test fixture version
rule file commit SHA
```

### 15.7. JUnit Reporting

Modern `promtool test` CLIs support `--junit` to export JUnit XML (verify exact flags via `promtool help test rules`). Treat it as **automated test reporting**, not a substitute for runtime pending observation.

### 15.8. Review `fuzzy_compare` Usage

If a PR switches `fuzzy_compare` from false to true, require reviewer sign-off explaining why—it only waives tiny floating-point ULP noise, never 10× threshold shifts or label changes.

### 15.9. Treat Alert Labels as API Contracts

Alertmanager routes on `team` and `severity`; changing them alters runtime behavior just as much as changing `expr`. Expected labels/annotations in unit tests catch unintended routing breaks early.

### 15.10. Avoid “Eventually Fires” Tests Without Negative Pre-Checks

Asserting firing at t20m alone fails to catch a missing `for` firing prematurely at t2m. Always assert **negative non-firing ticks prior to `for`**.

### 15.11. Never Run Destructive CI Faults Against Production

Never run `kubectl scale --replicas=0` on production namespaces, trigger real on-call routes, or POST synthetic alerts into live Alertmanager from CI. Use `promtool` fixtures in CI and isolated sandbox canaries.

### 15.12. Testing Notifications Starts Earlier Than Direct Alertmanager POSTs

POSTing to Alertmanager APIv2 tests **routing/receivers** directly, **bypassing** Prometheus `for`, `keep_firing_for`, and PromQL expressions. End-to-end validation runs from metrics through Prometheus state into Alertmanager—never mistake a synthetic POST test for rule correctness.

### 15.13. Writing Readable Fixtures

Use descriptive test names:

```text
api-down-pending-until-for
api-down-recovers-before-for
api-down-fires-after-for
api-down-stays-firing-during-grace
api-down-resolves-after-grace
api-down-missing-target
api-down-two-instances
api-down-label-identity-regression
```

Comment evaluation ticks and tables clearly alongside sequences instead of dumping unexplained number lines.

### 15.14. Monitoring the Rule Engine Itself

In production, watch:

```promql
rate(prometheus_rule_evaluation_failures_total[5m])

rate(prometheus_rule_group_iterations_missed_total[5m])
```

Labels vary by version. Passing unit tests alongside failing runtime group evaluations are **separate problems**; monitor rule engine health continuously.

## 16. Reference Test Matrix from Input to Resolved

### 16.1. Capture State Transitions Explicitly

Suggested report columns:

```text
Test ID | Input pattern | First matching eval | For | Keep firing |
Expected pending intervals | Expected firing timestamp |
Expected inactive timestamp | Expected Alertmanager receipt |
Expected notification/suppression | Actual evidence | Result
```

Where Alertmanager isn't run, mark `NOT_RUN` / `NOT_APPLICABLE`, never `PASS`.

### 16.2. Golden Rule-State Scenarios

Assuming 1m rule interval, `for: 3m`, `keep_firing_for: 0`:

| ID | Input | First Match | Expected Outcome |
|---|---|---|---|
| A01 | `up=1` continuously | None | Inactive, never fires |
| A02 | `up=0` t2–t4, t5=1 | t2 | Pending t2–t4, inactive t5, **never fires** |
| A03 | `up=0` t2–t5 | t2 | Pending t2–t4, fires t5 |
| A04 | `up=0` t2–t5, t6=1 | t2 | Fires t5, inactive t6 |
| A05 | A04 then `up=0` t8–t11 | t2 then t8 | Fires t5, inactive t6, pending t8–t10, fires t11 |
| A06 | Two instances; B fails t4 | A t2, B t4 | A fires t5; B fires t7 |
| A07 | `up` goes stale at t3 | t2 | Pending resets when expression turns empty |
| A08 | `for: 0`, matches t2 | t2 | Fires immediately at t2 |
| A09 | Label template churns each tick | Continuous t2 yet shifting identity | Pending keeps resetting |
| A10 | Rule timeout / missed ticks | Irregular | Cannot infer state purely from raw samples |

### 16.3. Golden `keep_firing_for` Cases

With `for: 2m`, `keep_firing_for: 3m`:

| ID | Input | Expected |
|---|---|---|
| G01 | True t1–t3, false t4–t5 | Fires t3–t5 |
| G02 | True t1–t3, false past t8 | Inactive by t8 |
| G03 | True t1, false t2 before firing | Grace skipped; inactive at t2 |
| G04 | True t1–t3, false t4–t5, true t6 | Continuously firing |
| G05 | After inactive, true again | Fresh pending; requires full `for` |

### 16.4. Golden Alertmanager Cases

| ID | Prometheus Rule State | Policy | Expected Notification |
|---|---|---|---|
| N01 | Sustained firing | Unsilenced, sink UP, past `group_wait` | Firing notification sent |
| N02 | Fires then resolves within `group_wait` | Wait exceeds firing duration | Often no firing notice sent |
| N03 | Firing | Matching Silence | Suppressed; still visible in API |
| N04 | Firing | Inhibited by cluster-down | Suppressed per inhibition rule |
| N05 | Sustained unchanged firing | Within `repeat_interval` | No premature repeat |
| N06 | Resolved | `send_resolved: true`, eligible | Resolved notice can be sent |
| N07 | Resolved | `send_resolved: false` | No resolved notice expected |
| N08 | Firing | Alertmanager unreachable | Prometheus firing; delivery fails |

### 16.5. Choosing Exact Assertion Timestamps

Never assert only `eval_time=5m` when `for:3m`. Check:

```text
t=2m: first match
t=4m: just before firing
t=5m: firing
t=6m: recovered
```

When strict tick-accurate SLAs require `keep_firing_for` boundary assertions, test **one tick before, the boundary tick, and one tick after** against your exact Prometheus binary version. Illustrative examples here stick to unambiguous interior ticks.

### 16.6. Exact Label Assertions

Assert full label maps per firing alert:

```yaml
exp_labels:
  job: api
  instance: api-a:8080
  severity: page
  team: platform
```

Checking `alertname` alone misses broken `severity`, `team`, or `instance` labels.

### 16.7. Test All Missing Modes Separately

- `metric==0`: numeric zero present.
- `metric=1`: value 1 present.
- Missing raw sample `_`: lookback may preserve prior sample.
- Stale marker: instant selector ignores prior sample.
- Discovered target scrape failure: `up=0`.
- Target removed from discovery: `up` vanishes.
- Rule execution error: no valid evaluation proving false.

### 16.8. Testing Rollbacks and Config Drift

When updating `for`, `keep_firing_for`, or `labels`:

1. Keep baseline assertions on the prior commit.
2. Run updated tests on the new commit.
3. Inspect loaded runtime config after deployment.
4. Check Alertmanager routing labels and delivery policies.
5. Watch a canary incident before broad rollout.

### 16.9. Offline vs. Runtime Requirements

| Verification Target | Offline `promtool` | Runtime Needed |
|---|---|---|
| YAML syntax & PromQL parse | Yes | No |
| Firing ticks on synthetic data | Yes | Only for integration |
| Live Pending exposed in API | Not directly via `alert_rule_test` | Yes |
| No-data / stale PromQL semantics | Yes, per fixtures | Yes, for scrape behavior |
| Alertmanager `group_wait` / silences | No | Lab Alertmanager |
| Receiver notification delivery | No | Isolated test sink |
| Production on-call escalation | Never test with fake prod incidents | Approved game-day drills |

### 16.10. Unambiguous PASS Criteria

```text
RULE_SYNTAX: PASS
PROMQL_CONDITION: PASS
PROMTOOL_FIRING_TIMELINE: PASS
PROMETHEUS_PENDING_RUNTIME: PASS
PROMETHEUS_FIRING_RUNTIME: PASS
PROMETHEUS_RESOLVED_RUNTIME: PASS
ALERTMANAGER_ROUTING: PASS
NOTIFICATION_DELIVERY: NOT_RUN
OVERALL: PARTIAL_ACCEPTANCE
```

Never claim overall PASS when end-to-end notification delivery remains unexecuted.

## 17. Safe End-to-End Lab: Pending → Firing → Recovered

> **Execute only in authorized lab/staging environments using an internal test sink.** Never page live Slack/PagerDuty, disable NetworkPolicies, enable unnecessary admin APIs, or scale live workloads to zero. Hostnames, paths, and container names below are placeholders; **none were run while authoring this doc**.

### 17.1. Lab Architecture

```mermaid
flowchart LR
  M["Mock exporter: up via scrape"] --> P["Lab Prometheus"]
  P --> A["Alerts UI / API"]
  P --> T["ALERTS time series"]
  P --> AM["Lab Alertmanager"]
  AM --> S["HTTP notification sink"]
  A --> R["Test report"]
  T --> R
  S --> R
```

To generate `up==0`, make the mock exporter **unreachable** while keeping it in target discovery. Dropping it from discovery clears `up` instead of setting 0—so always verify `up` explicitly first.

### 17.2. Prerequisites

1. Lab Prometheus server with documented `--version`.
2. Controllable HTTP metrics mock target for `job="api"` inside the lab.
3. Alert rule with `for: 3m` and 1m evaluation interval.
4. Lab Alertmanager routing to an internal webhook sink with `send_resolved: true`.
5. Synchronized UTC clocks and GET access to Prometheus/Alertmanager APIs.
6. Clear out conflicting legacy silences/inhibitions or document them in test preconditions.

### 17.3. Sample Prometheus Configuration

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/api-health.yml

scrape_configs:
  - job_name: api
    static_configs:
      - targets:
          - 'api-mock.lab:9200'
```

In a full lab setup, configure `alerting.alertmanagers` pointing at your lab Alertmanager endpoint; the snippet above shows **scrape and rule config only**.

### 17.4. Lab Rule File

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIInstanceDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'Lab API target {{ $labels.instance }} is down'
```

Keep labels static; exclude `$value` from labels.

### 17.5. Pre-Deploy Validation

```bash
promtool check rules api-health.yml
promtool check config prometheus.yml
```

Run in the lab config directory. Clean config checks don't guarantee the mock target is running—verify Targets UI/`up` live too.

### 17.6. Confirm Healthy Initial State

```bash
curl -G 'http://prometheus.lab:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

Expected:

```text
up{job="api",instance="api-mock.lab:9200"} = 1
```

Inspect `/api/v1/targets` to verify discovery and exact relabeled `instance` values before running checks.

### 17.7. Confirm Rule Loaded

```bash
curl -fsS 'http://prometheus.lab:9090/api/v1/rules?type=alert'
```

Verify `alertname`, `expr`, `for`, labels, group interval, and health. Stop and fix rule loading before injecting faults.

### 17.8. Inject Controlled Failure

Make the mock target **stop answering HTTP inside the lab** while remaining in Prometheus discovery (e.g., authorized shutdown of the test listener). Never repeat this pattern against production targets.

First confirm:

```promql
up{job="api"} == 0
```

actually returns a vector element. If `up` disappears completely, you aren't testing `APIInstanceDown` properly.

### 17.9. Record `t_first_match`

Poll Prometheus Alerts API / UI across evaluations:

```bash
curl -fsS 'http://prometheus.lab:9090/api/v1/alerts'
```

Record `activeAt` and `pending` state—measuring from **Prometheus rule evaluation**, not the moment you stopped the mock process.

### 17.10. Observe 3 Minutes of Pending

Across consecutive evaluations:

```promql
ALERTS{alertname="APIInstanceDown",alertstate="pending"}
```

Expected during pending: value `1`, exact alert labels, and no firing series for that identity **before `for` elapses**.

### 17.11. Verify Firing at Expected Tick

Once ≥3 minutes pass from `activeAt` across matching ticks:

```promql
ALERTS{alertname="APIInstanceDown",alertstate="firing"}
```

Confirm API `state="firing"` and record the first firing timestamp. Remember 1m evaluation ticks create natural offset relative to fault-injection seconds.

### 17.12. Confirm Alertmanager Receipt

Check lab Alertmanager API:

```text
GET http://alertmanager.lab:9093/api/v2/alerts
GET http://alertmanager.lab:9093/api/v2/alerts/groups
```

Inspect `alertname`, labels, `startsAt`/`endsAt`, silence/inhibition flags, and group assignment. Never POST fake alerts to live Alertmanager.

### 17.13. Inspect Receiver Sink

Expected sink payload:

```text
status=firing
alertname=APIInstanceDown
team=lab
received_at_utc=...
StartsAt/EndsAt=...
```

If missing, inspect `group_wait`, route matchers, receiver network/TLS/auth, and Alertmanager logs rather than blaming `for`.

### 17.14. Recovery After Firing

Bring the lab mock target back up, verify `up=1` scrapes cleanly, and confirm:

```promql
up{job="api"} == 0
```

returns empty. Without `keep_firing_for`, Prometheus clears the alert on the first non-matching tick; `ALERTS{alertstate="firing"}` turns stale/absent, and Prometheus pushes resolved status to Alertmanager.

### 17.15. Verify Resolved Notification

With `send_resolved: true` and an earlier firing notification, check the sink for resolved receipt. If missing, check grouping, dedup, and routing logs.

### 17.16. Second Run: Recovery **Before** Firing

Repeat in the lab:

1. Start healthy (`up=1`).
2. Stop mock target (`up=0`).
3. Log pending `activeAt`.
4. Restore mock target before 3m passes.
5. Confirm Prometheus never fires the alert.
6. Confirm zero out-of-policy pages hit the sink.

This explicitly proves `for` suppresses transient glitches.

### 17.17. Testing Grace Periods if Configured

In a dedicated run/review, set `keep_firing_for: 5m` and `for: 3m`. Let it fire, briefly restore the target to prove firing holds, then let recovery exceed grace to prove resolution. Capture intermediate state snapshots rather than jumping straight to the end.

### 17.18. Separate No-Data Test

Instead of stopping HTTP while discovered, remove the target from lab discovery to induce **stale/absent `up`**:

- Observe whether `up==0` emits any element.
- Check `absent_over_time(up{job="api"}[...])` over its window.
- Confirm `APIInstanceDown` stays silent when discovery drops.
- Document separate discovery/inventory alert coverage requirements.

Never use one fault-injection path for both `up=0` and discovery removal.

### 17.19. Test Evidence Log

| Milestone | Expected UTC | Actual UTC | Evidence |
|---|---|---|---|
| Mock down | (Record) | | Mock logs |
| Scrape sees `up=0` | | | `/api/v1/targets` / PromQL |
| First rule match | | | PromQL at eval |
| Pending `activeAt` | | | `/api/v1/alerts` |
| Firing | `activeAt + 3m` per tick | | API / `ALERTS` |
| Alertmanager receipt | After firing | | APIv2 / groups |
| Sink firing notice | After grouping/delivery | | Sink logs |
| Mock recovered | | | Mock health |
| Scrape sees `up=1` | | | PromQL |
| Rule inactive | First non-matching tick (no grace) | | API / `ALERTS` |
| Alertmanager resolved | Post propagation | | APIv2 |
| Sink resolved notice | Per policy | | Sink logs |

### 17.20. Lab Sign-Off Criteria

Learners should be able to explain why:

- Fault injection timestamps differ from `activeAt`.
- `for` counts continuous matching evaluation duration, not scrape counts.
- `exp_alerts=[]` does not prove pending state.
- Firing in Prometheus does not guarantee notification delivery.
- False ticks before firing reset pending.
- False ticks after firing resolve immediately unless `keep_firing_for` is set.
- Discovery disappearance differs from `up=0` scrape failures.
- Labs never touch live production workloads or real notification channels.

## 18. Troubleshooting: Alert Misses Expected Transitions

### 18.1. Quick Diagnostic Lookup

| Symptom | Common Cause | Verification |
|---|---|---|
| Valid rule YAML missing from UI | Rule not loaded / wrong Prometheus server | `/api/v1/rules?type=alert`, loaded config |
| Expression true in Grafana, rule inactive | Different datasource/time/eval/matchers | Query rule expression directly on rule server |
| `up=0` yet not pending | Rule hasn't evaluated yet; label mismatch | `/api/v1/alerts`, rule interval/health |
| Pending fails to reach `for` | Flapping/empty/stale series; label churn | `ALERTS`, raw series, `activeAt` |
| Pending past `for` without firing | Missed/failing evals; reset `activeAt` | Rule group metrics, API |
| Fires sooner than expected | `for` missing or different config loaded | Effective rule YAML/API |
| Fires on metric=0 when expected false | `bool` returned element with value 0 | Inspect raw PromQL vector |
| Target dropped discovery, `up==0` silent | `up` vanished rather than hitting 0 | Target inventory, stale/no-data tests |
| Keeps firing after `up=1` | `keep_firing_for` or lookback/lag | Rule config, `activeAt`, expression |
| Slow resolution | Grace hold, eval cadence, Alertmanager lag | Compare Prometheus vs. Alertmanager timestamps |
| Firing in Prometheus, no webhook | `group_wait`, silence/inhibit, route/transport error | Alertmanager APIv2 / receiver logs |
| Webhook got firing, missed resolved | `send_resolved=false`, grouping/dedup, sender error | Receiver config, Alertmanager groups |
| Two HA replicas send 2 pages | Divergent labels / broken HA dedup | Diff labels, fingerprints, external labels |
| Alert “changes instance” each minute | Dynamic templates / churning labels | Diff label snapshots over time |
| Alert storm on threshold breach | High-cardinality user/path labels | PromQL `by(...)`, cardinality audit |
| `promtool` passes yet prod misbehaves | Version skew, missed evals, routing mismatch | Versions, configs, integration checks |
| Unit `exp_alerts=[]` passes, no pending seen | Unit test only checks firing | Check runtime `ALERTS`/`/api/v1/alerts` |
| Rule state API vanished | Server down, auth failure, wrong tenant/URL | External health checks, logs, targets |

### 18.2. Runbook A — Fails to Enter Pending When Condition “Looks True”

1. Confirm rule is loaded on the target Prometheus process.
2. Query `expr` directly via `/api/v1/query` at the evaluation timestamp (not Grafana).
3. Confirm output elements carry the **exact expected labels**.
4. Check staleness/missing samples, `bool` semantics, aggregations, regexes, and lookback.
5. Check rule `lastEvaluation`, `health`/`lastError`, `evaluation_interval`, and `query_offset`.
6. Fix queries/labels and add a regression test.

### 18.3. Runbook B — Pending Keeps Resetting

1. Poll `activeAt` every evaluation.
2. Watch whether `ALERTS{alertstate="pending"}` flickers stale repeatedly.
3. Audit raw labels for dynamic values like `route=/order/12345` or `current_value`.
4. Check if expressions briefly return empty due to sparse `rate` windows.
5. Inspect scrape interval vs. range window, staleness, and inter-tick recoveries.
6. Stabilize labels, widen sample windows, or align `for`/thresholds with SLOs.

### 18.4. Runbook C — Firing Without Notifications

1. Capture Prometheus firing state, `activeAt`, and labels.
2. Confirm active Alertmanager connections in `/api/v1/alertmanagers`.
3. Inspect Alertmanager APIv2 alerts and groups.
4. Trace routing `matchers`, target receiver, and `group_wait`.
5. Check silences, inhibitions, and mute time intervals.
6. Check Alertmanager notification logs, failed attempts, network/TLS/auth.
7. If still inside `group_wait`, wait cleanly; if transport fails, fix delivery rather than slashing `for`.

### 18.5. Runbook D — Condition Cleared Yet Still Firing

1. Verify source recovery directly rather than trusting Grafana downsampling.
2. Query the exact rule expression—does it still return elements?
3. If yes, debug PromQL or source instrumentation.
4. If empty, check `keep_firing_for` and last-matched timestamp.
5. Inspect rule evaluation cadence and health.
6. If Prometheus already went inactive while Alertmanager keeps firing, audit sender/`EndsAt`, network links, and Alertmanager instance state.

### 18.6. Runbook E — Missing Resolved Notifications

1. Confirm Prometheus alert actually became inactive.
2. Confirm Alertmanager API updated resolved status.
3. Confirm `send_resolved: true` on the active receiver.
4. Check whether the firing alert ever left Alertmanager or got suppressed before `group_wait`.
5. Check group schedulers/dedup holds.
6. Check receiver delivery logs for errors.

Never expect a resolved notice for alerts that only touched pending before clearing.

### 18.7. Runbook F — Single Test Instance Yet HA Sends Duplicate Alerts

Diff every label across both Prometheus replicas, especially `external_labels`, `replica`, and `cluster`. Alertmanager deduplicates on final labels; mismatches split one incident in two. Fix via HA label normalization—**never** drop application `instance` labels and merge separate failures blindly.

### 18.8. Runbook G — Short Firing Suppressed by `group_wait`

Firing alerts clearing before `group_wait` expires are intentionally suppressed to cut noise. To page faster on severe alerts, tune `group_wait` per route/severity rather than hacking rule logic.

### 18.9. Runbook H — Sparse Simulation Fixtures

In `promtool`, sequences like:

```text
1 0 0 _ stale 0 0
```

require explicit verification because of lookback vs. stale semantics. Run `promql_expr_test` at key ticks alongside firing tests, and use a live lab `/api/v1/alerts` check when pending verification is required.

### 18.10. Runbook I — Failing Rule Evaluations

When alerts stop firing alongside climbing `prometheus_rule_evaluation_failures_total`:

- Query syntax/runtime errors, sample limits exceeded, or timeouts?
- Group duration exceeding interval / missed iterations?
- Retention, missing data, or bad label matchers?
- Un-evaluated dependent recording rules?

Never misread rule evaluation errors as application recovery.

### 18.11. Runbook J — Stuck Firing After Deployment

New deployments often rename metrics or alter labels. Legacy queries go stale while `keep_firing_for` holds old alerts alive. Verify the release's **telemetry contract**—never hide missing data behind `or vector(0)` or delete alerts blindly.

### 18.12. Runbook K — Lab Tests Caught by Existing Silences

If a lab sink misses expected notices while an active silence matches `alertname`/`team`, Alertmanager suppressed it properly. Check silences and inhibitions ahead of test runs (or record `EXPECTED_SUPPRESSED`)—never delete production silences to run a test.

### 18.13. Incident Record Template

```text
INCIDENT_ID:
PROMETHEUS_INSTANCE / VERSION:
RULE_GROUP / ALERTNAME / LABEL_SET:
SCRAPE_INTERVAL / EVALUATION_INTERVAL:
FOR / KEEP_FIRING_FOR / QUERY_OFFSET:
FIRST_BAD_SOURCE_TIMESTAMP:
FIRST_MATCH_EVALUATION:
PROMETHEUS_ACTIVE_AT / PENDING / FIRING:
FIRST_FALSE_EVALUATION / INACTIVE:
ALERTMANAGER_RECEIVED / GROUP / ROUTE:
SILENCE / INHIBITION / GROUP_WAIT:
NOTIFICATION_DELIVERED / RESOLVED:
DATA_MISSING / QUERY_ERROR / RESTART:
ROOT_CAUSE / MITIGATION / REGRESSION_TEST:
```

Log UTC timestamps and diagnostic labels only; keep tokens and PII out of tickets.

## 19. Twenty Worked Practice Exercises

**General conventions:** Timestamps `t0, t1, ...` represent **1-minute rule evaluations** over known inputs unless specified otherwise. “Condition true” means **the expression returns a matching vector element**; “condition false” means no element returns. Alertmanager notifications are **never** assumed automatically from Prometheus state. Unless stated otherwise, `keep_firing_for` defaults to `0`.

### 19.1. Exercise 1 — Computing First Firing Time

Rule:

```yaml
- alert: ServiceDown
  expr: up{job="payments"} == 0
  for: 4m
```

Condition first matches at evaluation 10:03:00 and holds every minute. Earliest firing tick?

**Solution:** **10:07:00** (`10:03 + 4m`) assuming uninterrupted matches and zero restarts/errors; 10:03–10:06 are pending. Do not count 10:03 itself as “1 minute already elapsed.”

### 19.2. Exercise 2 — Clearing Right Before Firing

`for=4m`, matching from t2 through t5; false at t6. Did the rule ever fire?

**Solution:** **No.** From t2 to t5 is only 3m elapsed; t6 false resets pending. `alert_rule_test` asserting empty firing alerts at t5/t6 passes, while proving pending at t2–t5 requires runtime API evidence.

### 19.3. Exercise 3 — Omitted `for`

```yaml
- alert: CriticalDown
  expr: up{job="payments"} == 0
```

First matching evaluation at t2. When does it fire?

**Solution:** **Immediately at t2**, since omitted `for` acts as duration 0. Alertmanager can still wait `group_wait` before dispatching notifications.

### 19.4. Exercise 4 — `for` Is Not Scrape Count

Scrape interval 15s, rule interval 1m, `for: 5m`. Target dies at 10:00:10; first `up=0` scrape hits at 10:00:15; rule first matches at 10:01. Earliest firing tick?

**Solution:** **10:06**, assuming uninterrupted evaluations. There is a 50s detection lag before the first matching rule evaluation plus `for`. It does not fire at 10:05:15 after 20 failed scrapes.

### 19.5. Exercise 5 — Pending or Inactive When `exp_alerts=[]`?

Unit test:

```yaml
- eval_time: 2m
  alertname: ServiceDown
  exp_alerts: []
```

What does PASS prove?

**Solution:** It proves only **no matching alert is firing at t2**. State could be pending, inactive, mismatched labels, or missing data. Check `/api/v1/alerts`, `ALERTS{alertstate="pending"}`, and the raw expression to confirm pending.

### 19.6. Exercise 6 — The `bool` Trap

`up{instance="api-a"}=1`. Rule:

```yaml
- alert: ServiceDown
  expr: up{instance="api-a"} == bool 0
```

Can this fire?

**Solution:** **Yes.** `bool` keeps `api-a` in the vector with value `0`; Prometheus alerts on **element presence**, not value `1`. Change to `up{instance="api-a"} == 0`.

### 19.7. Exercise 7 — Target Drops Out of Discovery

Initially `up{job="api",instance="api-a"}=1`. Deleting the Kubernetes Service drops the target from discovery; post-staleness `up` vanishes. Must `up==0` fire?

**Solution:** **No.** Once `up` vanishes, the expression returns empty, creating no alert and resetting any pending state. Add dedicated expected-inventory / no-data / discovery alerts alongside scrape-failure checks.

### 19.8. Exercise 8 — Missing `_` vs. `stale`

Fixture:

```yaml
values: '1 0 _ stale 0 0'
```

Why can't you assume `up==0` is definitely inactive at t2 (`_`)?

**Solution:** An omitted sample `_` lets instant selectors pull the **latest sample inside lookback**, whereas `stale` terminates lookback selection. Always verify PromQL evaluation at that tick before assuming rule state.

### 19.9. Exercise 9 — `keep_firing_for` Behavior

`for: 2m`, `keep_firing_for: 5m`. Matches starting t1, fires t3, false t4 and t5, true again t6. What happens during t4/t5?

**Solution:** Alert **keeps firing** inside the grace window; once true again at t6, it continues firing smoothly without re-running `for: 2m`. Compare that with **un-fired pending**, where false clears state immediately.

### 19.10. Exercise 10 — Pending Is Not Held by Grace

`for: 3m`, `keep_firing_for: 10m`. Matches t1–t2, false t3, true t4–t7. When does it first fire?

**Solution:** **t7** if matching uninterruptedly from t4. Grace never holds an alert that hadn't fired at t1–t2; t3 reset pending and t4 restarted fresh.

### 19.11. Exercise 11 — Dynamic Labels Reset Pending

```yaml
- alert: QueueHigh
  expr: queue_depth > 100
  for: 10m
  labels:
    current_depth: '{{ $value }}'
```

Queue stays >100 while exact values fluctuate every minute. Why might this alert never fire?

**Solution:** Putting `current_depth` in **labels** mutates alert identity on every value change, continually resetting pending. Keep identity labels static (`team`/`severity`/`instance`) and move changing values to **annotations**.

### 19.12. Exercise 12 — Two Instances Failing at Staggered Times

`for: 3m`, A matches from t2, B matches from t4. Expected alerts at t5 and t7?

**Solution:** At t5, **A firing, B pending**; at t7, **both A and B firing** assuming uninterrupted matches. Assert `exp_alerts` with A alone at t5, and both literal label sets A and B at t7.

### 19.13. Exercise 13 — High Error Rate and `[5m]`

`rate(errors_total[5m]) > 10` with `for: 10m`. An engineer claims it always fires “exactly 15 minutes after the first error request.” Correct?

**Solution:** **No.** `[5m]` evaluates the rate window per tick (subject to sample minimums and extrapolation), and `for: 10m` begins counting **at the first matching evaluation**. You cannot simply sum 5 + 10 from the first raw error request.

### 19.14. Exercise 14 — Metric Equals Zero vs. Completely Absent

Do `queue_depth=0` and missing `queue_depth` mean the same thing to `queue_depth > 100`?

**Solution:** Both yield an **empty match** for the threshold rule, yet operationally a `0` sample confirms healthy zero queue whereas absence signals scrape, discovery, or instrumentation failure. Monitor missing telemetry independently without blindly turning absent into 0.

### 19.15. Exercise 15 — Alertmanager `group_wait`

Prometheus fires from 10:05 to 10:05:15 while Alertmanager sets `group_wait: 30s`, healthy sink, zero silences. Must a firing notice be sent?

**Solution:** **No.** Alerts resolving before `group_wait` expires can be dropped intentionally without sending a firing notification. Silence downstream does not mean Prometheus failed to fire.

### 19.16. Exercise 16 — `resolve_timeout` vs. Grace

Alertmanager `resolve_timeout: 5m`, Prometheus `keep_firing_for: 0`. Condition clears at 10:06. Will Alertmanager definitely wait until 10:11 before resolving?

**Solution:** **No.** Prometheus pushes explicit `EndsAt` / resolved updates; `resolve_timeout` mainly expires alerts missing `EndsAt`. Delivery timing depends on Prometheus sender loops, group schedulers, `send_resolved`, and network state.

### 19.17. Exercise 17 — No Resolved Notice Sent

Prometheus is inactive, Alertmanager shows resolved, sink shows no resolved event, and receiver sets `send_resolved: false`. Bug?

**Solution:** **No**, if intentional by policy. Report resolved delivery as **EXPECTED_SUPPRESSED / NOT_APPLICABLE**, never as a Prometheus bug.

### 19.18. Exercise 18 — Changing Severity Label

PromQL stays untouched while `severity: warning` flips to `severity: critical`. Why re-test `for` and routing?

**Solution:** `severity` participates in **alert identity**; modifying it spawns a new alert instance, restarts `for`, and changes Alertmanager routes, groups, and deduplication.

### 19.19. Exercise 19 — Missed Evaluations

Rule interval 30s, query stalls 90s, `prometheus_rule_group_iterations_missed_total` climbs. Can the team rely on firing strictly `for: 2m` after app outage?

**Solution:** **No.** First matching evaluation slips, skipped ticks break continuous monitoring, and detection timelines drift. Monitor rule evaluation health/misses and measure real end-to-end SLA latency.

### 19.20. Exercise 20 — Unit Tests Pass Yet Delivery Fails

All `promtool test rules` cases pass; in staging Prometheus fires and Alertmanager receives the alert, yet the webhook sink returns HTTP 503. Does E2E pass?

**Solution:** **No.** Logic/rule state passed while notification delivery failed. Report distinctly:

```text
RULE_SYNTAX=PASS
PROMQL_CONDITION=PASS
FIRING_STATE=PASS
ALERTMANAGER_RECEIPT=PASS
NOTIFICATION_DELIVERY=FAIL
OVERALL=FAIL/PARTIAL (per acceptance contract)
```

Fix the sink/network/retry routing downstream—never tweak Prometheus `for` to compensate for downstream HTTP 503s.

### 19.21. Capstone Scenario — From Pending to Suppressed Notification

Staging setup:

```text
prometheus evaluation interval = 1m
scrape interval                = 15s
alert rule expr                = up{job="checkout"} == 0
for                            = 3m
keep_firing_for                = 2m
Alertmanager group_wait        = 30s
Alertmanager group_interval    = 5m
receiver                       = internal sink, send_resolved=true
```

Timeline:

```text
10:00:10 checkout-a fails in reality
10:00:15 first scrape sees up=0
10:01:00 first rule evaluation match → pending
10:02:00 still matching
10:03:00 still matching
10:04:00 still matching
10:04:05 service recovers in reality
10:04:15 scrape sees up=1
10:05:00 rule evaluation returns empty
10:06:00 rule evaluation still empty
10:07:00 rule evaluation still empty

Alertmanager holds active silence team=checkout
from 09:00 to 11:00.
```

**Questions:**

1. When does Prometheus enter pending and firing?
2. Is the alert inactive at 10:05?
3. Is it still firing at 10:07?
4. Must the sink receive a firing notification?
5. Which APIs/metrics verify all three states cleanly?
6. Should the team delete the silence to test directly in production?

**Worked Answers:**

1. First match **10:01**, pending 10:01–before 10:04; earliest firing **10:04** upon reaching `for: 3m`. Real outage began at 10:00:10, before the first matching rule evaluation.
2. **No.** The condition cleared at the **10:05** tick, yet `keep_firing_for: 2m` holds the firing alert past the last match at 10:04—so 10:05 sits inside grace.
3. 10:07 reaches/clears the 2m grace period measured from 10:04; semantically, by **10:07** the alert should be inactive if no match recurred. Verify exact boundary tick 10:06 against your target binary when tick-level precision matters.
4. **Not required.** Alertmanager holds a **silence on `team=checkout`**, suppressing notifications; even without a silence, `group_wait` delays dispatch. Correct rule state plus intentionally suppressed delivery still satisfies policy.
5. `/api/v1/alerts` (`activeAt`), `ALERTS{alertstate="pending"}` / `ALERTS{alertstate="firing"}`, raw `up==0` checks, `/api/v1/rules` health; Alertmanager `/api/v2/alerts/groups` and sink logs for delivery verification.
6. **No.** Keep production silences intact per governance, validate the scenario in staging Alertmanager with an isolated sink, and reserve any live exercises for approved change windows.

**Pass condition:** clearly trace detection lag → `for` → grace hold → Alertmanager routing/silencing without misattributing silent email to failed Prometheus firing.

## 20. Pre-Production Alert Testing Checklist

### 20.1. Rule Definition

- [ ] `alert` name clear and free of accidental collisions.
- [ ] `expr` returns an instant vector emitting elements precisely when the condition **holds**.
- [ ] Never uses `== bool` / `> bool` directly as an alert expression causing triggers on value 0.
- [ ] `for` duration matches SLOs without conflating scrape count with evaluation duration.
- [ ] `keep_firing_for` applied only where post-clear hold is desired, tested across short and long recoveries.
- [ ] `evaluation_interval` and `query_offset` (if used) aligned with source freshness.
- [ ] Group `limit`, evaluation health, and failure modes audited.
- [ ] `team`/`severity`/`instance` labels kept stable; no `$value` or request IDs in alert labels.
- [ ] Annotations include accurate summary, description, and runbook URL with zero secrets.
- [ ] Alert label sets uniquely identify instances and routing without causing cardinality spikes.

### 20.2. Test Input Coverage

- [ ] Healthy inputs return empty expression results.
- [ ] Failing inputs emit **matching vector elements**, including `0` where filters select 0 (like `up==0`).
- [ ] Tested first matching tick, prior to `for`, exact `for`, and post-`for`.
- [ ] Tested recovery prior to firing: resets pending without firing.
- [ ] Tested recovery post-firing: resolves cleanly when grace is absent.
- [ ] Tested `keep_firing_for`: holds across brief recovery, resolves after extended recovery.
- [ ] Tested re-failure post-inactive: `for` restarts cleanly.
- [ ] Tested staggered multi-instance start timestamps.
- [ ] Tested missing `_`, `stale`, absent metrics, and discovery-removed targets.
- [ ] Tested discovered scrape failure (`up=0`) independently from discovery loss.
- [ ] Tested range windows too close to/smaller than scrape interval causing empty `rate`.
- [ ] Tested 0/NaN/Inf denominators in ratios alongside minimum traffic floors.
- [ ] Tested relabeling/metric renames emptying selectors during rollouts.
- [ ] Tested label changes / dynamic label churn resetting pending.
- [ ] Tested threshold flapping and data jitter.

### 20.3. `promtool` Verification

- [ ] `promtool check rules` passes on rule YAML.
- [ ] `promtool test rules` passes against properly referenced fixtures.
- [ ] Both `evaluation_interval` and test `interval` explicitly declared.
- [ ] Negative non-firing assertions (`exp_alerts: []`) placed **before** threshold ticks.
- [ ] Firing expectations check complete exact labels and rendered annotations.
- [ ] Multi-instance tests assert exact union of firing instances per `alertname`.
- [ ] Separate `promql_expr_test` entries verify expression output at tricky timestamps.
- [ ] Clear understanding that `alert_rule_test` verifies **firing** rather than proving pending.
- [ ] Recovery, missing/no-data, and version-specific grace boundaries tested.
- [ ] Time-dependent rules specify `start_timestamp` explicitly.
- [ ] CI runs `promtool` matching live Prometheus server version.
- [ ] Fuzzy comparisons never abused to mask large value bugs.
- [ ] Non-zero CI exit codes block PR merge, even for “label-only edits.”

### 20.4. Runtime State Checks

- [ ] Rules verified loaded on the **target Prometheus** (`/api/v1/rules?type=alert`).
- [ ] PromQL expressions verified on the same server/datasource/time range used by rules.
- [ ] `/api/v1/alerts` observed showing `state="pending"` and accurate `activeAt`.
- [ ] `ALERTS{alertstate="pending"}` observed equal to `1` while pending.
- [ ] `ALERTS{alertstate="firing"}` observed equal to `1` while firing.
- [ ] Synthetic `ALERTS` series verified turning stale/absent once inactive (**never resetting to 0**).
- [ ] Missing `up` behavior checked independently (never assumed equal to `up=0`).
- [ ] Logged source outage, first scrape detection, first rule match, firing, and inactive timestamps.
- [ ] Rule evaluation error and missed-iteration metrics tracked.
- [ ] Runtime rule config/version evidence verified post-deploy, not merely Git commits.
- [ ] Restart/reload behavior tested if required across label or config updates.
- [ ] External watchdog monitors Prometheus itself in case server downtime silences self-metrics.

### 20.5. Alertmanager and Notifications

- [ ] Prometheus configured with accurate Alertmanager endpoints.
- [ ] Alertmanager receives firing alerts with expected labels and fingerprints.
- [ ] Routes, receivers, and `group_by` match service ownership.
- [ ] `group_wait` balances noise suppression against paging latency.
- [ ] `group_interval` and `repeat_interval` handled separately from `for`/`keep_firing_for`.
- [ ] Silences, inhibitions, and mute intervals reflected in expected outcomes.
- [ ] `send_resolved` honors policy rather than forcing notices when disabled.
- [ ] Quick recoveries inside `group_wait` accounted for as legitimately omitting firing notices.
- [ ] Alertmanager receipt kept distinct from downstream receiver delivery.
- [ ] Auth/TLS/tenant/network paths verified when transport fails.
- [ ] HA replica alert labels and dedup tested cleanly.
- [ ] Zero synthetic POST alerts sent into live production Alertmanager.
- [ ] Test receivers point strictly to privacy-controlled lab sinks, never live on-call pagers.

### 20.6. Operations and Reporting

- [ ] Test matrices track **expected** vs. **actual** state per evaluation tick.
- [ ] Consistent UTC timestamps, server/replica IDs, and alert label sets recorded.
- [ ] Tests cover both **positive** (firing) and **negative** (non-firing) checkpoints.
- [ ] Pending vs. inactive verified independently instead of inferred from `exp_alerts=[]`.
- [ ] Reports separate `PASS` / `FAIL` / `NOT_RUN` / `NOT_SUPPORTED` / `EXPECTED_SUPPRESSED`.
- [ ] Notification SLAs never quoted solely as equal to `for`.
- [ ] Firing alerts include clear, working runbook links.
- [ ] Rollback procedures ready if changes to `for` or labels degrade alerting.
- [ ] Telemetry completeness monitored to flag silence caused by missing metrics.
- [ ] Documentation explains suppressed notices resulting from grouping or silences.
- [ ] Zero unsafe modifications made to production workloads or permissions to stage tests.

## 21. Key Takeaways and Official References

### 21.1. Seven Questions to Answer Before Declaring an Alert Ready

1. **At which evaluation tick does the expression actually emit a vector element?** Without an element, alerts stay inactive regardless of what Grafana shows at intermediate timestamps.
2. **When is `activeAt` set and how long is `for`?** Firing requires continuous matches across evaluations for the full duration.
3. **Can pending state get reset?** Recoveries, staleness/no-data, label churn, and rule evaluation errors all break `for` continuity.
4. **Does the firing alert use `keep_firing_for`?** If set, cleared conditions keep firing until grace expires.
5. **What state does Prometheus API/UI report?** Never infer pending solely from `promtool exp_alerts=[]`.
6. **Did Alertmanager receive it?** Firing in Prometheus never guarantees delivered notifications due to grouping, silences/inhibitions, and transport failures.
7. **At which exact milestone is “cleared” measured?** App recovery, next scrape, next empty rule tick, Prometheus inactive, Alertmanager resolved, and resolved delivery are all distinct events.

### 21.2. Quick Reference Summary Table

| Question | Where to Verify |
|---|---|
| Is rule syntax valid? | `promtool check rules` |
| Does alert fire at expected fixture ticks? | `promtool test rules`, `alert_rule_test` |
| Does PromQL emit matching elements? | `promql_expr_test`, instant query |
| Is it currently pending? | `/api/v1/alerts` / `ALERTS{alertstate="pending"}` |
| Is it currently firing? | `/api/v1/alerts` / `ALERTS{alertstate="firing"}` |
| Has condition cleared? | Query expression at evaluation timestamp |
| Has it gone inactive after grace? | API / `ALERTS` past grace expiration |
| Did Alertmanager receive it? | `/api/v2/alerts` / `alerts/groups` |
| Why was delivery delayed or muted? | `group_wait` / silence / inhibition / route config |
| Did the receiver get the message? | Notification sink logs / acks |
| Did the target vanish completely? | `/api/v1/targets`, expected inventory, stale/no-data queries |
| Are rule evaluations failing? | `/api/v1/rules`, Prometheus rule self-metrics |

### 21.3. 10-Minute Reference Test Script to Retain

```text
Rule expression: up{job="api"} == 0
Rule evaluation: 1m
for: 3m
keep_firing_for: 0

t0: up=1 → inactive
t1: up=1 → inactive
t2: up=0 → pending (activeAt t2)
t3: up=0 → pending
t4: up=0 → pending
t5: up=0 → firing
t6: up=1 → inactive
t7: up=1 → inactive
t8: up=0 → new pending
t9: up=0 → pending
t10:up=0 → pending
t11:up=0 → firing
```

**Note:** `promtool` `alert_rule_test` asserts firing at t5/t11, whereas pending across t2–t4/t8–t10 requires runtime observation or dedicated state checks. All timestamps represent simulated evaluation ticks rather than email receipt times.

### 21.4. Official Prometheus Resources

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, label/annotation templates, synthetic `ALERTS`, pending/firing states, and Alertmanager integration.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `rule_files`, `evaluation_interval`, `input_series`, `values`, `_`/`stale`, `alert_rule_test`, `promql_expr_test`, `exp_alerts`, and `start_timestamp`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `test rules`, test debugging/execution, and JUnit output options.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `/api/v1/alerts`, `/api/v1/rules`, `/api/v1/targets`, and `/api/v1/alertmanagers`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, `alerting.alertmanagers`, `global.rule_query_offset`, and reload semantics.
- [Prometheus — Recording rules / alerting rule groups](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group intervals, query offsets, labels, per-group output limits, and missed evaluations.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, selectors, lookback, and staleness.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison filters/`bool`, vector matching, and `and`/`unless`.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`/`increase`, `absent`/`absent_over_time`, and range evaluation semantics.

### 21.5. Official Alertmanager Resources

- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing trees, `group_wait`, `group_interval`, `repeat_interval`, `mute_time_intervals`, receivers, and `send_resolved`.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): APIv2, labels/annotations, `startsAt`/`endsAt`, resend/resolve semantics, and `resolve_timeout`.
- [Alertmanager — High availability](https://prometheus.io/docs/alerting/latest/high_availability/): notification logs, gossip deduplication, and HA notification behavior.
- [Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): firing/resolved status, group labels, and template metadata.
- [Alertmanager — Management API](https://prometheus.io/docs/alerting/latest/management_api/): readiness/health and reload endpoints.

### 21.6. Important Boundaries to Remember

This document analyzes rule states under **Prometheus server** and dispatch under **Alertmanager**. Organizations running **Grafana-managed alert rules**, Mimir/Cortex rulers, managed cloud alerting, or custom notification engines face different state machines, no-data policies, schedulers, and APIs. Never drop `promtool` fixtures straight into another alerting engine assuming identical semantics.

Unit tests simulate input time series only; they **cannot replace** runtime integration checks for scrape failures, discovery removals, Alertmanager HA failovers, or rate-limited receivers. Confirm binary versions before adopting newer flags or fields.

**Conclusion:** Reliable alert testing means **pinning inputs onto a timeline**, proving expression matches, validating pending-to-firing `for` transitions, verifying recovery and `keep_firing_for`, and isolating Alertmanager routing/delivery checks. An alert is trustworthy when **state transitions hold, labels stay stable, no-data never silences failures undetected, and notifications follow policy**—never merely because a single email once arrived.
