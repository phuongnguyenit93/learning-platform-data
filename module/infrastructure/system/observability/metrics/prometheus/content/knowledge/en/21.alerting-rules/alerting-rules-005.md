# Each Output Label Set Creates One Alert Instance

## 1. One Rule, Many Alert Instances: The Most Misunderstood Concept

In the **Alerting Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a service often has multiple instances, pods, mountpoints, routes, and clusters. A single Prometheus alerting rule can evaluate all of those entities simultaneously. **One rule does not mean a single alert**: each distinct element in the resulting instant vector, after rule labels are applied, can create **one independent alert instance**.

Suppose three queue partitions of the checkout service have values:

```text
lab_queue_depth{service="checkout",node="a"} 14
lab_queue_depth{service="checkout",node="b"} 16
lab_queue_depth{service="checkout",node="c"}  4
```

A rule:

```yaml
groups:
  - name: checkout-queue-alerts
    rules:
      - alert: QueueAboveTen
        expr: lab_queue_depth{service="checkout"} > 10
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "A checkout queue exceeded threshold 10"
```

does not produce a single service-wide message. The `> 10` comparison keeps **two series** `node="a"` and `node="b"`. Once the time condition is satisfied, Prometheus holds **two firing alert instances** sharing `alertname="QueueAboveTen"` but with distinct label sets. `node="c"` does not exceed the threshold and thus **creates no active alert instance**.

### Numbers to Remember

| Item | Count |
| --- | ---: |
| YAML rule named `QueueAboveTen` | 1 |
| Instant vector elements satisfying `>10` | 2 |
| Alert instances eligible for pending/firing state | 2 |
| Notifications Alertmanager sends to on-call | **Not directly inferred** from the two numbers above |

Alertmanager can **group** both instances into one notification, split them into multiple notifications by receiver, or hold them due to `group_wait`, silence/inhibition, and routing rules. **Grouping notifications does not erase the separate identity and state of each alert instance**.

### Learning Objectives

After this lesson, you will be able to:

1. Given a PromQL expression, count exactly **how many resulting label sets** and **how many alert instances** exist.
2. Explain the `inactive → pending → firing → resolved/inactive` lifecycle **per label set**, not merely at rule level.
3. Understand why value 0 from `bool` is still a **present vector element** that can activate an alert.
4. Distinguish **identity labels** (`labels`) from **descriptive metadata** (`annotations`) and `$value`.
5. Predict what happens when adding/dropping `node, instance, pod, route, severity`, or applying `sum by(service)`.
6. Separate **Prometheus alert instance** from **Alertmanager notification group/fingerprint/dedup**.
7. Practice using Docker Compose, an exporter with three logical nodes, PromQL, API, and `promtool test rules`.
8. Write specific alert rules that avoid cardinality explosion, preserve no-data signals, and limit alert flapping.

## 2. Alerting Rule Input Is an Instant Vector, Not a Single Boolean

Prometheus evaluates an alerting rule's `expr` at each **evaluation timestamp** of the rule group. For alerting, the result must be viewed as an **instant vector of 0, 1, or more elements**.

Example:

```promql
lab_queue_depth{service="checkout"} > 10
```

returns a vector of elements with labels and values. Given `a=14, b=16, c=4`, the expression **without `bool`** returns:

```text
{service="checkout",node="a"} 14
{service="checkout",node="b"} 16
```

Retained values are **LHS values (14 and 16)**, not two 1s. `c` is dropped because the comparison is false.

### A Formal Way to View It

Suppose at time `t`:

\[
V(t)=\bigl\{(\ell_i,v_i)\bigr\}_{i=1}^{n}
\]

where `ℓ_i` is an element's label set after the expression is evaluated and `v_i` is its sample value. Prometheus applies labels configured on the alerting rule plus the alert name to form the **final alert label set**.

**Each distinct final alert label set** identifies **one alert instance**. For each instance, Prometheus maintains `pending/firing` state over time. It never merges elements simply because they came from the same expression, share the same severity, or route to the same receiver.

### Is the Original Metric Name an Alert Identity Label?

The source metric has `__name__`, whereas the alert carries **`alertname`** taken from the `alert` field. Content labels like `service,job,instance,node,route` carry into the alert instance if preserved by the expression and rule; do not rely on the original metric name to distinguish alert instances.

With filtering comparisons and label-processing rules, **the final alert identity** is what you must inspect in `/api/v1/alerts`, rather than reading the metric selector text alone.

## 3. Which Label Set Actually Creates an Alert Instance?

At a given moment, imagine the expression:

```promql
lab_queue_depth{job="queue-lab"} > 10
```

returns:

```text
{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="a"} 14
{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="b"} 16
```

Rule:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Checkout queue exceeded threshold"
```

yields two typical **alert labelsets**:

```text
{alertname="QueueAboveTen",
 job="queue-lab",
 instance="demo-exporter:8000",
 service="checkout",node="a",
 severity="warning",team="platform"}

{alertname="QueueAboveTen",
 job="queue-lab",
 instance="demo-exporter:8000",
 service="checkout",node="b",
 severity="warning",team="platform"}
```

They differ only in `node` yet remain **two separate identities**. They can:

- Start `pending` at different timestamps.
- Reach `for` at different timestamps.
- Be handled independently by an on-call engineer.
- Fire and resolve on different evaluation cycles.

### Labels Matter More Than Sample Values for Identity

If `node="a"` rises from 14 to 30 while **labels remain unchanged**, it is still the **same alert instance**; `pending/firing` state does not reset merely because `$value` changes while the condition remains true.

Conversely, if `node="a"` changes a label from `revision="v1"` to `revision="v2"` in alert labels, Prometheus can treat them as **two distinct alert identities**; the new instance does not automatically inherit pending time from the old instance.

### Quick Comparison Table

| What changed | Same alert instance? | What to verify |
| --- | --- | --- |
| Value rises from 14 to 30, labels unchanged | **Yes** | Whether it still exceeds threshold |
| `node=a` vs. `node=b` | No | Two distinct logical entities |
| `instance` changes after Pod rollout | Usually no | Should alert be per-service instead of per-Pod? |
| `severity` flips from warning to critical | No if final label differs | Does that split the alert identity? |
| Only annotation `summary` changes | **Yes** if labels stay identical | Notification text may update |
| Rule `alert` renamed | No | `alertname` changed |
| Rule keeps `node` yet drops `pod_uid` via aggregation | Can reduce instance count | Does the new grouping match action scope? |

## 4. Separating Three Layers: Vector Output, Alert Instance, and Notification

```mermaid
flowchart TD
  Q["PromQL expression: queue_depth > 10"] --> V["Instant vector: node a, node b"]
  V --> A["Alert instance: QueueAboveTen / node=a"]
  V --> B["Alert instance: QueueAboveTen / node=b"]
  A --> AM["Alertmanager"]
  B --> AM
  AM --> G["Notification group by alertname + service"]
  G --> N["One notification can contain both a and b"]
```

**Layer 1 — PromQL:** Determines which elements satisfy the expression; output carries labels and values.

**Layer 2 — Prometheus alerting engine:** Per final alert label set, tracks `activeAt`, `pending`, `firing`, and clears when the element disappears/stops matching.

**Layer 3 — Alertmanager:** Receives alerts from Prometheus, handles routing, grouping, deduplication, silences, inhibition, timing, and notification delivery. One notification can hold multiple alert instances; one alert instance can appear across repeated notifications or multiple receivers depending on config.

**Do not conflate the three layers.** A dashboard counting 2 firing alert instances in Prometheus does not prove 2 Slack/email messages were sent. And one Slack message listing 6 incidents does not mean Prometheus created only 1 alert instance.

## 5. Non-`bool` Comparisons and the `bool` Trap in Alerting

This is a very dangerous bug:

```promql
lab_queue_depth{job="queue-lab"} > bool 10
```

Given `a=14, b=16, c=4`, this expression can return:

```text
{node="a",...} 1
{node="b",...} 1
{node="c",...} 0
```

**Prometheus alerting rules treat any element in the instant vector result as an active condition**, without requiring the sample value to equal 1. If you use `> bool 10` as the **final expression of an alerting rule**, even `node="c"` with sample 0 can enter `pending` and then `firing`.

Comparison:

| Expression | Result `a` | `b` | `c` |
| --- | ---: | ---: | --- |
| `lab_queue_depth > 10` | 14 | 16 | **No element** |
| `lab_queue_depth > bool 10` | 1 | 1 | **0, yet still an element** |
| `(lab_queue_depth > bool 10) == 1` | 1 | 1 | **No element** |

**Recommendation:** use **filtering** comparison expressions (`> 10`) in alerting rules. Use `bool` mainly when 0/1 values are needed in intermediate math, and **filter the result again** before alerting.

### `vector(0)` Is Not a "Safe" Alert Expression Either

```promql
vector(0)
```

returns one element with value 0 and an empty label set. If an alert rule has `expr: vector(0)`, it can become an active/firing alert instance—because **the vector has an element**, not because 0 means true.

By contrast:

```promql
vector(0) > 0
```

returns an empty vector because the filtering comparison is false.

### When Results Are NaN or Inf

A division by zero can yield `NaN`/`Inf` samples when both numerator and denominator exist. Those samples are still **elements of the instant vector** unless excluded by another condition. Design appropriate metric contracts/denominator guards; never write alerts assuming "only samples >0 count as active."

## 6. Alerting Rule Structure: group, alert, expr, for, labels, annotations

Complete example:

```yaml
groups:
  - name: checkout-queue-alerts
    interval: 15s
    rules:
      - alert: QueueAboveTen
        expr: |
          lab_queue_depth{
            job="queue-lab",
            service="checkout"
          } > 10
        for: 45s
        keep_firing_for: 45s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Checkout queue exceeded 10 items"
          description: "Check node label, workload, and exporter."
```

### Field Reference

| Field | Meaning | Changes alert identity? |
| --- | --- | --- |
| `groups[].name` | Evaluation group name for organization | Does not automatically add a label to instances |
| `groups[].interval` | Engine cadence for evaluating rules in the group | Not directly |
| `rules[].alert` | Alert name; becomes `alertname` | **Yes** |
| `rules[].expr` | PromQL returning an instant vector | **Yes**, determines output labels |
| `rules[].for` | How long condition must stay true before firing | No, though affects state |
| `rules[].keep_firing_for` | Holds firing briefly after condition clears | No, though affects resolve timing |
| `rules[].labels` | Adds/overrides alert labels | **Yes** |
| `rules[].annotations` | Description/runbook/summary info | **No**, though affects notification text |

**`for` and `keep_firing_for` belong to alerting rules**, not recording rules. `for: 45s` is the wait period **per label set**; it does not combine three nodes into one shared alert.

## 7. `for` Is Tracked Separately Per Label Set

Suppose `evaluation_interval=15s` and `for: 45s`. Two nodes cross the threshold at different times:

| Time | Node a | Node b | Node c |
| --- | --- | --- | --- |
| 00:00 | `14`, starts **pending** | `5`, inactive | `4`, inactive |
| 00:15 | `14`, pending | `5`, inactive | inactive |
| 00:30 | `14`, pending | `5`, inactive | inactive |
| 00:45 | `14`, **firing** | `5`, inactive | inactive |
| 01:15 | `14`, firing | `16`, starts **pending** | inactive |
| 01:30 | `14`, firing | `16`, pending | inactive |
| 02:00 | `14`, firing | `16`, **firing** | inactive |

This is an **ideal model when evaluation ticks happen exactly on table boundaries**. In real operations, scrape timing, scheduler jitter, evaluation errors, rule reloads, and stale data affect exact transition times. Never assume `for: 45s` always dispatches notifications precisely 45 seconds after an application fault.

### What Resets `pending`?

- The condition stops holding so the element disappears from the rule's instant vector.
- The **final alert label set** changes, ending the old instance and starting a new one.
- The rule is deleted/renamed or rule-engine lifecycle resets on reload/restart; account for version semantics and `for` state restoration when operating HA.

**Pending does not reset merely because the sample value changes** from 14 to 20 while the expression stays true and labels stay unchanged.

### What About `for: 0s`?

Omitting `for` or setting `for: 0s` allows an element satisfying the expression to turn **firing on the very first evaluation**. This suits conditions requiring immediate reaction such as critical checks, yet easily flaps on noisy measurements or label churn. Choose `for` based on operational sensitivity, not habit.

## 8. When an Instance Stops Matching: `keep_firing_for` and Resolved

`keep_firing_for` holds an alert in **firing** after the expression stops returning that element, curbing flapping during brief metric dips or short scrape gaps. Example:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  keep_firing_for: 45s
```

Suppose node b was firing, then its queue drops to 5:

```text
03:00  node b still >10 -> firing
03:15  node b <=10       -> can be held firing (grace period)
03:30  node b <=10       -> continues within grace period
...
After grace period expires without condition returning -> resolved/inactive
```

**Distinguish two cases:**

- A **pending** instance whose condition turns false returns to inactive; `keep_firing_for` grace period does not promote it to firing.
- An **already firing** instance whose condition turns false can be kept firing by `keep_firing_for` until the configured window expires.

When conditions truly return to normal, this hold period **delays resolved notifications**. If the condition turns false due to **lost telemetry**, holding firing can mask a measurement failure. Maintain separate alerts for `up`, expected targets, and missing metrics; never use keep-firing to replace no-data monitoring.

### Where Does `resolved` Live?

In Prometheus API and UI, an alerting rule shows active alerts as `pending` or `firing`. Once inactive, they generally **leave the active alerts list**. Alertmanager maintains an extra lifecycle receiving resolved info and sending resolved notifications if routes/receivers support it; do not expect a `state="resolved"` element to remain indefinitely in Prometheus's `/api/v1/alerts`.

### Why Does Each Node Resolve at a Different Time?

Node a stays `14` while node b drops to `5`: b can resolve after the grace period while a keeps firing. Prometheus does not wait for **all nodes to become healthy** before resolving one instance, unless your expression already aggregated them into **one service label set**.

## 9. `labels` and `annotations`: Two Roles Never to Confuse

In alerting rules, **labels** identify the entity, severity, and routing; **annotations** supply readable context, runbook links, dashboards, or measured values at evaluation time. Both can use Prometheus Go templating with `$labels` and `$value`, yet their effects differ sharply.

Example:

```yaml
- alert: QueueAboveTen
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  labels:
    severity: warning
    team: platform
  annotations:
    summary: 'Queue on node {{ $labels.node }} exceeded 10'
    description: 'Latest value: {{ $value }} items; service={{ $labels.service }}'
    runbook_url: 'https://example.invalid/runbooks/checkout-queue'
```

`example.invalid` is a **non-functional illustrative domain** that must be replaced with a trusted internal runbook URL before production. Sensitive data such as tokens, PII, and customer data should not be placed in alert labels/annotations unless access is properly scoped and audited.

### Why Should `$value` Usually Go in Annotations?

Suppose node a has queue depth:

```text
15 -> 17 -> 22 -> 19 -> 30
```

If labels stay `alertname,job,instance,service,node,severity,team`, it remains the **same instance** across evaluations. Annotation `description` can update `$value` without generating a new identity.

Configuration **to avoid**:

```yaml
- alert: QueueAboveTenBadIdentity
  expr: lab_queue_depth{job="queue-lab"} > 10
  for: 45s
  labels:
    severity: warning
    current_value: '{{ $value }}'
```

Whenever `$value` changes, the `current_value` label changes and **a new label set** can start `pending`. This causes alert churn, spawns extra alert identities, breaks `for` continuity, and hinders Alertmanager deduplication.

### Templating Can Change Severity

Example severity dependent on value:

```yaml
labels:
  severity: '{{ if gt $value 20.0 }}critical{{ else }}warning{{ end }}'
```

This is illustrative template syntax, **not a default recommendation**. When queue climbs from 19 to 21, `severity` switches from warning to critical, changing **the alert label set**. `for` may have to restart for the new critical instance. When two tiers are needed, it is usually easier to control by defining **two alerting rules with explicit conditions and `for`**, or a tested escalation policy.

### Rules for Choosing Stable Labels

Include in labels: `alertname`, `service`, `cluster`, `namespace`, `node` or `instance` (when identifying the target to remediate), `severity`, `team`.

Keep out of labels: `$value`, current timestamp, request ID, trace ID, fluctuating error lists, or strings changing on every evaluation. Values/descriptive info belong in **annotations**; log/tracing links can go in annotations too.

## 10. Aggregation Determines Whether You Get One or Many Alert Instances

Consider three nodes:

```text
node=a 14
node=b 16
node=c  4
```

### Case A — Alert Per Node

```promql
lab_queue_depth{job="queue-lab"} > 10
```

Output preserves `node`; there are **two instances** a and b.

### Case B — Alert at Service Level When Any Node Crosses Threshold

```promql
max by (service) (
  lab_queue_depth{job="queue-lab"}
) > 10
```

Output:

```text
{service="checkout"} 16
```

There is **one service-level alert instance**, because `max by(service)` drops `node`, `job`, and `instance` before comparison. The alert says "at least one node exceeded 10" yet **does not directly say which node**; the on-call engineer must drill down into raw metrics.

### Case C — Alert When at Least Two Nodes Exceed Threshold

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

Result on the data above:

```text
{service="checkout"} 2
```

There is **one alert instance for the service**; `count` here counts series retained after the **filtering** comparison `> 10`. Writing `> bool 10` inside `count` would keep node c with value 0 as an element, yielding 3 and breaking the logic.

### Case D — Alert on Total Service Queue

```promql
sum by (service) (
  lab_queue_depth{job="queue-lab"}
) > 20
```

Sum = 14 + 16 + 4 = **34**, one service alert. Yet its meaning is completely different from "a node exceeded 10": total queue can be high due to many slightly elevated nodes, while one severely overloaded node can be masked when a rule only checks sum/average.

| Expression | Output label set | Instance count (sample data) | Question asked |
| --- | --- | ---: | --- |
| `queue > 10` | Per node | 2 | Which nodes exceeded 10? |
| `max by(service)(queue) > 10` | Per service | 1 | Does the service have any node exceeding 10? |
| `count by(service)(queue>10) >= 2` | Per service | 1 | Are at least two nodes exceeding 10? |
| `sum by(service)(queue) > 20` | Per service | 1 | Does total service queue exceed 20? |

**Never pick aggregation merely to cut notification counts.** It changes the **business condition** of the alert. If you want per-node incidents while reducing Slack noise, consider grouping in Alertmanager instead of erasing the `node` dimension in PromQL.

## 11. Unstable Labels Cause Instance Counts to Fluctuate

In Kubernetes, service discovery and relabeling can attach many labels:

```text
cluster
namespace
deployment
pod
pod_uid
instance
container
revision
node
job
team
```

For example, when a Pod is replaced:

```text
Before rollout:
{service="checkout",pod="checkout-7caa",pod_uid="uid-111"} 14

After rollout:
{service="checkout",pod="checkout-8dbb",pod_uid="uid-222"} 14
```

If the alert preserves `pod` and `pod_uid`, Prometheus treats these as **two different instances**; the new Pod's high queue does not automatically inherit `pending` time from the old Pod. A service-level alert aggregating by `service,cluster,namespace` maintains a stabler identity across rollouts, at the cost of losing per-Pod alert detail.

### Sensible Strategies

- **Alerts requiring action on a specific Pod**: keep `cluster,namespace,pod` (and `container` if needed), accepting Pod churn with suitable notification grouping/waits.
- **Alerts for SLOs or service health**: aggregate by `cluster,namespace,service`, dropping Pod UID.
- **Host/disk alerts**: keep `instance,device,mountpoint`; do not merge non-interchangeable filesystems.
- **Per-route alerts**: keep `service,route` when owners fix specific routes, provided **`route` is a template**, not a URL containing dynamic IDs.
- **Overall error-rate alerts**: aggregate counters across identical labels before dividing; never leave `code` on one side and accidentally produce unmatched vectors.

### Watch Out for High Cardinality

An application emitting 50,000 distinct `request_id` values on a metric can spawn **a huge number of alert instances** if the expression preserves that label and crosses threshold. Consequences include high evaluation cost, Alertmanager overload, log/notification noise, and unmanageable identity churn.

**Fix it in instrumentation/relabeling/aggregation** per your label contract; do not rely on `group_by: ['alertname']` in Alertmanager to "patch" tens of thousands of alert instances from the source.

## 12. Vector Matching When Alerts Use Two Metrics

Alerting rules rarely just compare one Gauge against a scalar. Example error ratio from two Counters:

```promql
sum by (service, node) (
  rate(lab_requests_total{job="queue-lab",code="500"}[2m])
)
/
sum by (service, node) (
  rate(lab_requests_total{job="queue-lab"}[2m])
)
> 0.05
```

If both sides yield matching `service,node` labels, Prometheus pairs them **one-to-one** on those labels and keeps only nodes exceeding 5%. **The number of alert instances equals the number of label sets exceeding 5%**, not raw Counter lines or the combined timeseries count of both metrics.

### Mistake 1 — Unpaired Division

```promql
rate(lab_requests_total{code="500"}[2m])
/
rate(lab_requests_total[2m])
```

These two instant vectors differ on `code` across most elements (500 vs. 200), so default division pairs `code="500"` only with `code="500"`—yielding **1**—rather than errors/all requests. If numerator and denominator differ on other labels too, no pairs may match at all. You must aggregate **all codes** in the denominator and **only code 500** in the numerator before dividing.

### Mistake 2 — `or vector(0)` Masks Missing Data

If no 500-error Counter was ever emitted for a node, the numerator may **have no series**. Division returns an empty vector for that node, which does not mean ratio is 0. `or vector(0)` creates an unlabeled element rather than synthesizing missing `service,node` pairs.

When the metric contract guarantees zero-error Counters always exist, initialize 0 series at the source. If you conditionally fall back to zero based on the denominator, verify full ingestion, matching keys, target health, and accept that policy in your SLO.

### Mistake 3 — `bool` Turns Healthy Nodes into Alert Instances

```promql
(
  sum by (service,node)(rate(lab_requests_total{code="500"}[2m]))
  /
  sum by (service,node)(rate(lab_requests_total[2m]))
) > bool 0.05
```

This yields a 0/1 vector for **all matched pairs**. Do not use that output directly as an alerting expression, because nodes under 5% still spawn alert instances with value 0. Choose comparisons **without `bool`** when filtering.

## 13. Missing Metrics, Missing Targets, and Empty Alert Results

An alert not firing can have **at least three causes**:

1. The service is genuinely healthy: the filtering comparison dropped all elements.
2. Source metrics are missing: selector is empty, leaving no data to evaluate threshold.
3. Query evaluation failed or the alert engine did not evaluate on schedule.

These situations **are not equivalent**. Check `up`, raw metrics, `/api/v1/rules`, and self-monitoring metrics.

### Target Active Yet Scrape DOWN

```promql
up{job="queue-lab"} == 0
```

flags targets **known to Prometheus** whose scrapes failed.

### Required Job Completely Missing

```promql
absent(up{job="queue-lab"})
```

shows **no `up` series remain** for that job in the instant view. It typically creates **one summary element**, not one alert per missing target. If a job has 10 targets and 1 disappears, `absent(up{job=...})` returns nothing because 9 remain; you need an **expected target inventory** or desired-count checks along key labels.

### Exporter UP Yet Required Metric Missing

```promql
(up{job="queue-lab"} == 1)
unless on (job, instance)
lab_queue_depth{job="queue-lab"}
```

This expression identifies a **target that is UP yet emits no `lab_queue_depth` at all**; it will not spot a **specific missing logical node** if the exporter still emits other nodes.

### Some Nodes Missing While Exporter Still Emits Metrics

If `node=a,b,c` are always required, you need an **expected inventory** source carrying those label sets and `unless on(...)` to catch each missing node. You cannot reconstruct a vanished node's name from remaining node Gauges/histograms alone. Inventory and expected label sets must be designed explicitly with ownership and refresh policies.

### Range Queries Can Retain Old Data

`max_over_time(lab_queue_depth[5m])` can still return a high value from minutes ago after the metric stopped emitting. It does not prove the node is currently being scraped. When using range windows to damp noise, pair with target/metric presence checks per alert goal.

## 14. Alertmanager Grouping Does Not Reduce Alert Instances in Prometheus

Suppose Prometheus fires two alerts:

```text
QueueAboveTen{service="checkout",node="a",severity="warning"}
QueueAboveTen{service="checkout",node="b",severity="warning"}
```

An **illustrative** Alertmanager config:

```yaml
route:
  receiver: platform-oncall
  group_by: ['alertname', 'service']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: http://example-webhook:8080/alerts
```

This is a **fragment** of Alertmanager config, not a production-ready notification system. The endpoint is a local example that must be replaced by a real receiver with proper authentication/networking and access controls.

With `group_by: ['alertname','service']`, two alert instances differing in `node` can be placed into **the same notification group**, because they share `alertname` and `service`. Yet Prometheus still maintains **two active alert instances**, each with its own labels, fingerprint, start/end, and lifecycle.

### Role of Each Field Group

| Alertmanager field | Meaning | Merges alert instance identities? |
| --- | --- | --- |
| `group_by` | Labels used to batch alerts into a notification group | **No** |
| `group_wait` | Waits before sending a new group's notification | No |
| `group_interval` | Minimum time between group update notifications per Alertmanager semantics | No |
| `repeat_interval` | Reminder cadence while alerts remain firing with no other changes | No |
| `receiver` | Destination chosen by routing | No |
| Silence/inhibition | Suppresses notifications under specified conditions | Does not delete alert instances in Prometheus |

### Operational Consequence

If Alertmanager sends **one message covering two nodes**, on-call may fix node a while node b stays firing. Resolved notifications and silences also depend on **labels and grouping config**. Never count messages to infer active incident counts or count SLO violations.

### Alertmanager Can Encounter an Extra Label Layer

When Prometheus sends alerts, configured **external labels** on Prometheus and labels added along the delivery path can impact routing/dedup across HA Prometheus replicas. Inspect label sets **after forwarding to Alertmanager**, especially `cluster` and `replica`, rather than assuming they match raw metric labels identically.

With HA, external labels/dedup design prevents two Prometheus replicas from firing duplicate notifications for one logical incident. Never blindly strip `cluster` to "dedup" when distinct clusters suffer independent incidents.

## 15. Observing Alert Instances in UI, HTTP API, and Metrics

Prometheus provides **Alerts**, **Status → Rules**, and APIs such as:

```text
/api/v1/rules?type=alert
/api/v1/alerts
```

`/api/v1/rules` shows groups, expression definitions, health, evaluation metadata, and alerts per rule. `/api/v1/alerts` returns **active alert instances** with their labels and states.

For example, when node a is firing and node b is pending:

```text
QueueAboveTen{service="checkout",node="a"} state=firing
QueueAboveTen{service="checkout",node="b"} state=pending
```

These are **two alert instances**, even though the YAML group contains only one `QueueAboveTen` rule.

### Synthetic Metric `ALERTS`

Prometheus also exposes a time series named `ALERTS` to query alerting rule states:

```promql
ALERTS{alertname="QueueAboveTen",alertstate="pending"}
```

```promql
ALERTS{alertname="QueueAboveTen",alertstate="firing"}
```

`ALERTS` series normally carry the alert's label set plus `alertname` and `alertstate`, with sample value **1** while active; corresponding series go stale when the state ends or transitions. Never interpret `ALERTS=1` as an alert count—it is the value of **one series**.

Count firing instances at evaluation time:

```promql
count(ALERTS{alertname="QueueAboveTen",alertstate="firing"})
```

Count by service:

```promql
count by (service) (
  ALERTS{alertname="QueueAboveTen",alertstate="firing"}
)
```

If no elements exist, `count(...)` can return an empty vector in some scopes rather than a 0 per expected service. When building dashboards, distinguish **zero active alerts** from telemetry/query failures, and check both the rule engine and target health.

### Querying the Prometheus API

In a local lab environment:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Inspect the JSON API's `status` field, plus `labels` and `state` of each alert; if `status="error"`, never treat the response as an empty healthy alert list.

### Alertmanager UI Is Not Prometheus Rules UI

Alertmanager displays received alerts with grouping/routing/silences applied. It will not show an instance currently **pending**, since Prometheus primarily sends firing alerts to Alertmanager. To verify `for` timers, inspect **Prometheus Alerts/Rules** before concluding "Alertmanager lost the alert."

## 16. How Does Alert Instance Count Change Across Rule Evaluations?

With rule `QueueAboveTen` and a value change on node b:

```text
                 node a         node b        node c
00:00            pending        inactive      inactive
00:45            firing         inactive      inactive
01:15            firing         pending       inactive
02:00            firing         firing        inactive
03:15            firing         held firing   inactive
04:00            firing         inactive      inactive
```

Firing instance counts across ideal ticks follow `0 → 1 → 2 → 2 → 1`. These changes **do not create new rules**; they simply reflect instances with distinct label sets under the same rule.

If node b crosses back above threshold during `keep_firing_for`, it can stay firing without restarting pending. If it crosses back after resolving, it must satisfy `for` over a fresh cycle.

### "One Firing Alert" Says Nothing About Pod Count

A service-level aggregated alert can be firing across thousands of pods because only the `service` label remains. Conversely, a per-pod alert can fire 300 instances during a single dependency outage. Alert instance count reflects **how label sets are structured in the expression**, not directly affected user counts or needed capacity.

## 17. Self-Contained Lab: Three Nodes, One Alert Rule, Two Alert Instances

The lab uses:

- A Python exporter simulating three **logical nodes** `a`, `b`, `c` inside **one exporter process**.
- Prometheus scraping every 5 seconds and evaluating a rule group every 15 seconds.
- An alert `LabNodeQueueAboveTen` with `for: 45s` and `keep_firing_for: 45s`.
- A **service-level** error ratio alert to compare instance counts when aggregation removes `node`.
- Two telemetry quality alerts: exporter scrape DOWN and queue metric missing while exporter UP.
- `promtool test rules` unit tests to inspect exact pending/firing/resolved timestamps per label set rather than guessing in the UI.

**The nodes are simulated labels**, not three real Pods or targets. Since there is only one endpoint, `up` in the lab has one series for the exporter—there is no `up{node="a"}`, `up{node="b"}`, `up{node="c"}`. This intentionally highlights the difference between **metric labels** and **target labels**.

### Queue Depth Scenario

The exporter measures seconds elapsed since startup:

| Elapsed interval since exporter start | `node=a` | `node=b` | `node=c` |
| --- | ---: | ---: | ---: |
| 0 to under 75 seconds | 14 | 5 | 4 |
| 75 to under 195 seconds | 14 | 16 | 4 |
| 195 seconds onward | 14 | 5 | 4 |

When `node=b` jumps from 5 to 16, Prometheus starts a **new pending instance** for b. When b drops, only b enters grace period/resolves; a stays firing. Results follow the `0 → 1 → 2 → 2 → 1` firing instance pattern across phases, subject to actual scrape/evaluation ticks.

### Counter Data to Contrast Service-Level Alerting

| Node | HTTP 200 / sec | HTTP 500 / sec | Total requests/sec | 500 ratio |
| --- | ---: | ---: | ---: | ---: |
| a | 18 | 2 | 20 | 10% |
| b | 15 | 1 | 16 | 6.25% |
| c | 10 | 0 | 10 | 0% |
| **Service** | **43** | **3** | **46** | **≈6.52%** |

If the rule computes per-node `>5%`, it produces **two instances** (a/b). If the rule aggregates `sum by(service)` on both numerator and denominator and checks `>6%`, output is **one service instance**, even though two nodes contribute errors.

### Lab Directory Tree

In an isolated lab folder on Linux/macOS or a POSIX shell:

```bash
mkdir -p prometheus-alert-instances-lab/config
mkdir -p prometheus-alert-instances-lab/exporter
mkdir -p prometheus-alert-instances-lab/rules
mkdir -p prometheus-alert-instances-lab/tests
cd prometheus-alert-instances-lab
```

Files learners will create:

```text
prometheus-alert-instances-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── exporter/
│   └── exporter.py
├── rules/
│   └── queue.rules.yml
└── tests/
    └── queue.test.yml
```

On Windows/PowerShell, create the corresponding directories with appropriate commands. These examples are **instructions only**; this lesson does not create files outside the assigned Markdown.

## 18. Lab Python Exporter: Stable Labels and Time-Varying Values

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()

# Fixed rates per second for each logical node and HTTP status code.
HTTP_RATES = [
    ("a", "200", 18),
    ("a", "500", 2),
    ("b", "200", 15),
    ("b", "500", 1),
    ("c", "200", 10),
    ("c", "500", 0),
]


def queue_depths(elapsed: float):
    if elapsed < 75:
        b = 5
    elif elapsed < 195:
        b = 16
    else:
        b = 5
    return {"a": 14, "b": b, "c": 4}


def exposition():
    elapsed = max(0.0, monotonic() - STARTED)
    rows = [
        "# HELP lab_queue_depth Simulated queued items by logical node.",
        "# TYPE lab_queue_depth gauge",
    ]

    for node, depth in queue_depths(elapsed).items():
        rows.append(
            f'lab_queue_depth{{service="checkout",node="{node}"}} '
            f"{depth}"
        )

    rows += [
        "# HELP lab_requests_total Simulated cumulative HTTP requests.",
        "# TYPE lab_requests_total counter",
    ]
    for node, code, rate in HTTP_RATES:
        rows.append(
            f'lab_requests_total{{service="checkout",node="{node}",'
            f'code="{code}"}} {int(elapsed * rate)}'
        )

    rows.append("")
    return "\n".join(rows).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return
        body = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Points to note:

1. `lab_queue_depth` is a **Gauge**; a and c stay fixed while b changes with elapsed time.
2. `lab_requests_total` is a **Counter**; rates reflect cumulative totals over process uptime and reset on exporter restart.
3. Labels `service` and `node` use a fixed set of values—no timestamps or `$value` as labels.
4. `job` and `instance` are attached by Prometheus when scraping the target. They are target-level labels, not exporter internal variables.
5. All three logical nodes share one endpoint: if the exporter process goes DOWN, all metrics drop together.

**Lab safety:** the exporter has no TLS/auth and is not for production. All data is simulated; firing alert counts in the lab do not reflect real checkout SLAs.

## 19. Prometheus and Docker Compose Configuration

### 19.1. Create `config/prometheus.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: queue-lab
    metrics_path: /metrics
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

`scrape_interval` collects metrics; `evaluation_interval` sets the default for rule groups. In the rules file, the group will explicitly specify `interval: 15s` to clarify the lesson's evaluation cadence.

### 19.2. Create `compose.yaml`

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Image tags are **examples for reproducing the lab**, not guaranteed to be latest or security-supported indefinitely. Before production, verify release notes/registries and pin image digests if policy requires.

Prometheus binds to host loopback to avoid exposing the API externally. The exporter publishes no host port; Prometheus accesses it over the Docker Compose network. `depends_on` does not ensure the exporter is **ready**, so the very first scrape may report DOWN.

## 20. Rules File: Per-Node, Per-Service, and Telemetry Alerts

Create `rules/queue.rules.yml`:

```yaml
groups:
  - name: checkout-queue-demo
    interval: 15s
    rules:
      - alert: LabNodeQueueAboveTen
        expr: |
          lab_queue_depth{job="queue-lab"} > 10
        for: 45s
        keep_firing_for: 45s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Checkout queue exceeded 10 items"
          description: "Check lab_queue_depth and node label"

      - alert: LabServiceErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(lab_requests_total{
                job="queue-lab",code="500"
              }[2m])
            )
            /
            sum by (service) (
              rate(lab_requests_total{
                job="queue-lab"
              }[2m])
            )
          ) > 0.06
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Service-level HTTP 500 ratio above 6%"

      - alert: LabExporterDown
        expr: up{job="queue-lab"} == 0
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Failed to scrape lab exporter"

      - alert: LabQueueMetricMissingWhileUp
        expr: |
          (up{job="queue-lab"} == 1)
          unless on (job, instance)
          lab_queue_depth{job="queue-lab"}
        for: 30s
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Exporter UP yet queue metric completely missing"
```

### Four Rules, Four Different Meanings

| Rule | Which labels does `expr` return? | Expected instance count |
| --- | --- | --- |
| `LabNodeQueueAboveTen` | `job,instance,service,node`, plus `severity,team,alertname` | Initially **1** once a fires, potentially **2** when b fires |
| `LabServiceErrorRatioHigh` | `service`, plus rule labels and alertname | **1** once rate samples suffice and ratio >6% |
| `LabExporterDown` | `job,instance`, plus rule labels and alertname | **0** when exporter is UP; at most **1** for the single target when DOWN |
| `LabQueueMetricMissingWhileUp` | `job,instance` from `up`, plus rule labels and alertname | **0** while at least one queue metric exists; **1** if exporter is UP with no metric family |

**Note:** actual instance counts also depend on `for` duration and sample state. The table describes **elements qualifying by expression** and potential instances once timers are met; it makes no guarantees on notification delivery.

### Why Not Add `node` to the Service-Level Alert?

Rule `LabServiceErrorRatioHigh` uses `sum by(service)` on both sides; after aggregation **there is no `node` label left**. You cannot reference `$labels.node` to pinpoint the failing node: it does not exist in the output. To diagnose, view raw per-node rates; to alert per node, use `sum by(service,node)` on both numerator and denominator (though alert instance counts will differ).

### Why Doesn't the Missing-Metric Alert Catch Only `node=b` Disappearing?

The expression `unless on(job,instance)` compares target-level `up` against **metric family presence**. As long as nodes a and c still emit metrics, the target still has the metric. Detecting `node=b` specifically missing requires an independent `node=b` inventory or expected-labels contract.

## 21. Running the Lab and Observing Individual Instance States

From inside `prometheus-alert-instances-lab`, after creating the files:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/queue.rules.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Open `http://127.0.0.1:9090`:

1. **Status → Targets:** confirm job `queue-lab` is UP.
2. **Status → Rules:** find group `checkout-queue-demo` and the four alerting rules.
3. **Alerts:** expand `LabNodeQueueAboveTen`; observe a/b separately with pending/firing states.
4. **Query UI:** compare the raw expression against `ALERTS` per node label.

### Querying Raw Data

```promql
up{job="queue-lab"}
```

```promql
lab_queue_depth{job="queue-lab"}
```

```promql
lab_queue_depth{job="queue-lab"} > 10
```

```promql
lab_queue_depth{job="queue-lab"} > bool 10
```

**Expected:** during b's low phase, the **non-bool** expression shows only a; the **bool** expression shows all a/b/c with a=1, b=0, c=0. When b rises to 16, non-bool shows a/b; bool returns a=1, b=1, c=0.

### Querying Firing Instance Counts

```promql
ALERTS{alertname="LabNodeQueueAboveTen",alertstate="pending"}
```

```promql
ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
```

```promql
count by (service) (
  ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
)
```

During b's high phase past `for`, you can see two series `node=a`/`node=b` firing together. Once b drops, `keep_firing_for` holds b firing briefly before b resolves; a stays firing. **Alert instance count changes while rule name and group stay unchanged.**

### Tracking the Service-Level Alert

```promql
sum by (service) (
  rate(lab_requests_total{job="queue-lab",code="500"}[2m])
)
/
sum by (service) (
  rate(lab_requests_total{job="queue-lab"}[2m])
)
```

Expected once Counter samples suffice: service checkout has error ratio ≈ `3/46=0.065217`, exceeding `0.06`, yielding **one service-level alert instance** after `for`. Not a separate alert per status code, worker, or HTTP 200 series.

### Inspecting the API

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

The API returns `state="pending"`/`"firing"` and exact instance labels. Lab timings depend on when exporter/Prometheus actually start, scrape, and tick; do not treat the ideal timeline table as second-accurate wall-clock behavior.

### Stopping the Lab

```bash
docker compose down
```

This stops/removes project containers without deleting named volumes by default. **Never run `docker compose down --volumes` on environments holding important TSDB data** without explicit intent and backups.

## 22. `promtool` Unit Tests: Counting Exact Instances at Every Timestamp

Syntax validation with `promtool check rules` is necessary, yet **does not prove** `for` and `keep_firing_for` lifecycles behave as expected. You can use `promtool test rules` to simulate label sets and samples at exact timestamps.

### 22.1. Create `tests/queue.test.yml`

This test only exercises `LabNodeQueueAboveTen`. Even though the test points to a file containing four rules, other inputs may not appear; that does not make the unit test below a complete test suite for all four rules.

```yaml
rule_files:
  - /etc/prometheus/rules/queue.rules.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="a"}'
        values: '14 14 14 14 14 14 14 14 14 14 14 14 14 14 14 14 14'

      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="b"}'
        values: '5 5 5 5 5 16 16 16 16 16 16 16 16 5 5 5 5'

      - series: 'lab_queue_depth{job="queue-lab",instance="demo-exporter:8000",service="checkout",node="c"}'
        values: '4 4 4 4 4 4 4 4 4 4 4 4 4 4 4 4 4'

    alert_rule_test:
      # t=30s: a has not satisfied for:45s yet.
      - eval_time: 30s
        alertname: LabNodeQueueAboveTen
        exp_alerts: []

      # t=45s: a fires; b and c are below threshold.
      - eval_time: 45s
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"

      # t=2m: a and b have each satisfied their own for:45s.
      - eval_time: 2m
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: b
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"

      # t=3m30s: b fell below 10 after t=3m; keep_firing_for applies.
      - eval_time: 3m30s
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: b
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"

      # t=4m: b has passed its keep-firing grace period; only a fires.
      - eval_time: 4m
        alertname: LabNodeQueueAboveTen
        exp_alerts:
          - exp_labels:
              job: queue-lab
              instance: demo-exporter:8000
              service: checkout
              node: a
              severity: warning
              team: platform
            exp_annotations:
              summary: "Checkout queue exceeded 10 items"
              description: "Check lab_queue_depth and node label"
```

### Reading the Input Series

17 values from index 0 to 16, each 15 seconds apart, spanning 0 to 4 minutes:

```text
index  0.. 4  => 00:00..01:00: node b = 5
index  5..12  => 01:15..03:00: node b = 16
index 13..16  => 03:15..04:00: node b = 5

node a = 14 at all times
node c =  4 at all times
```

With `for: 45s`, a is expected to fire starting at `00:45`; b starting at `02:00`. Node b drops below threshold at `03:15` after having fired, so `keep_firing_for: 45s` holds b across part of the remaining span. At `03:30` it is still firing; by `04:00` it is not.

### 22.2. Running the Test

Inside the lab folder:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/queue.test.yml
```

When the test PASSES, it confirms the **declared assertions** on labels and firing states at those timestamps under synthetic data. It does **not** verify real production alerts, networking, Alertmanager routing, or real exporter timing.

If the test FAILS, read `expected`/`got`, check image version, and verify:

- Does `evaluation_interval` in the test match the rule group schedule?
- Do labels `job,instance,service,node,severity,team` match after rule-level label overrides?
- Does `for` require pending before firing?
- Does `keep_firing_for` apply only to instances that **already fired**?
- Do input time series have enough samples at the tested timestamps?

### 22.3. A Second Test Catching the `bool` Bug

Create a **test-only variant** of the rule:

```yaml
- alert: LabBadBoolQueue
  expr: lab_queue_depth{job="queue-lab"} > bool 10
  for: 45s
```

If metrics a/b/c **all exist**, the test should predict **even node c** spawns a firing instance after `for`, despite its sample value of 0. That is something to catch before rollout, not desired behavior. **Never deploy this buggy rule to production**; after observing, replace `> bool 10` with `> 10`.

## 23. Identity Experiments: Label Transformations and Aggregation

The following queries can run in the lab's **Prometheus expression browser** without editing the exporter.

### 23.1. Counting Threshold-Breaching Elements Per Node

```promql
count(
  lab_queue_depth{job="queue-lab"} > 10
)
```

During b's low phase, `count` returns **1**; during b's high phase, **2**. This is the count of **PromQL elements satisfying the condition** at query time, **not the count of firing alert instances** since `for` and `keep_firing_for` can make those two counts diverge.

### 23.2. Counting After Aggregating to Service

```promql
count(
  max by (service) (
    lab_queue_depth{job="queue-lab"}
  ) > 10
)
```

Result is typically **1**, because `max by(service)` collapses three nodes into one series `{service="checkout"}`. It no longer carries `node` to spawn multiple alert instances.

### 23.3. Comparing Group Count Against Alert Instances

```promql
count by (service) (
  ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}
)
```

This shows the actual count of **firing instances managed by Prometheus** per service right now. It can equal 1 while b is still pending or after b resolves, and 2 when a and b fire together.

### 23.4. Alert Only If at Least Two Nodes Exceed 10

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

When b is low: no service output. When b is high: one element `service="checkout"` carrying count **2**. A rule using this expression creates **one alert instance**, not two per-node incidents.

### 23.5. Testing Dynamic-Value Label Bugs

A template:

```yaml
labels:
  current_value: '{{ $value }}'
```

inside a real alert rule is an **anti-pattern**. Whenever the value changes across evaluations, the alert key changes. A single incident can generate repeated pending instances or repeated notifications treated as brand-new incidents. Replace with:

```yaml
annotations:
  observed_value: '{{ $value }}'
```

to keep identity anchored to entity labels.

### 23.6. Selectors Retaining Extra Labels Multiply Instances

Suppose you add `route` to a metric and alert per route:

```text
{service="checkout",node="a",route="/orders"}
{service="checkout",node="a",route="/payments"}
```

When both cross threshold, the same `node=a` spawns **two alert instances** because their label sets differ on `route`. To get one alert per node, consider:

```promql
max by (service, node) (
  lab_queue_depth
) > 10
```

Use this expression only if the metric is defined per route and `max` truly reflects "node has at least one overloaded route." If you want **total queue across all routes**, `sum by(service,node)` has a different meaning; never swap in `max` just to lower alert counts.

## 24. Designing Alert Labels in Multi-Cluster and HA Environments

A production alert must identify the **remediation target** and **ownership boundary**. Too few labels merge independent incidents; too many labels cause churn and overhead.

### Example Label Contract

| Label | Sensible source | Purpose |
| --- | --- | --- |
| `alertname` | Rule `alert` | Incident class |
| `cluster` | Target/external labels or metric instrumentation | Distinguishes clusters |
| `namespace` | Discovery/metric | Separates workloads |
| `service` | Application/aggregation | Business grouping |
| `node` or `pod` | Metric/target | Remediation entity |
| `severity` | Stable rule-level label | Routing/priority |
| `team` | Stable rule-level or metadata | Ownership |
| `route` | Bounded-cardinality route template | Endpoint diagnosis when needed |

Never append `cluster="prod"` after `sum by(service)` has already merged prod and staging. Never drop `cluster` from aggregation assuming Alertmanager grouping will "combine" alerts. **Grouping cannot restore data boundaries erased in PromQL.**

### Two Prometheus Replicas Evaluating the Same Rule

In HA, two Prometheus instances may both evaluate `QueueAboveTen` over identical targets. Configure **external labels, Alertmanager deduplication, and routing** to avoid duplicate notifications for one logical event where appropriate.

Yet if two clusters are genuinely distinct, keep distinct `cluster` labels so independent incidents are not deduplicated together. HA label contracts must be tested end-to-end across **Prometheus → Alertmanager → receiver**, not merely by counting `ALERTS` on one Prometheus.

### Silences and Inhibition

Silences match alerts using **label matchers**; inhibition suppresses notifications for target alerts covered by a higher-severity alert per equality/matching rules. Both operate in **Alertmanager** and do not delete rules or alert instances tracked by Prometheus.

If a notification is silenced, inspect Alertmanager before editing PromQL; if an instance is missing from Prometheus's `/api/v1/alerts`, inspect the expression, label sets, `for`, rule health, and scrapes.

## 25. Diagnostic Runbook: Unexpected Alert Instance or Notification Counts

| Symptom | Possible cause | Investigation |
| --- | --- | --- |
| One rule yet multiple firing alerts | Expression returns multiple label sets | Check `/api/v1/alerts` and `node/pod/route` labels |
| Multiple nodes over threshold yet only one instance | `sum/max by(service)` dropped `node` | Run `expr` directly, inspect output labels |
| Healthy node c still firing | `> bool 10` kept value-0 sample | Switch to filtering comparison `>10` |
| Changing value keeps alert forever pending | `$value`/timestamp placed in `labels` | Move to `annotations`; keep stable identity |
| Firing vanishes when Pod is replaced | `pod`/`pod_uid`/`instance` changed | Inspect label churn/rollout and alert scope |
| b not firing despite >10 | `for` not yet met or evaluation failed | Check `activeAt`, timestamps, group health |
| b still firing after queue normalized | `keep_firing_for` not yet expired | Inspect rule config, last active, evaluations |
| Exporter lost yet queue alert stopped firing | Input vector gone and keep-firing expired | Separate `up`/presence/expected inventory alerts |
| `up=0` fails to fire when target is removed | `up` series no longer exists | Check inventory, expected count, job-level `absent` |
| Error ratio alert spawns too many node instances | Aggregation retains `node`/`instance` | Decide per-node vs. per-service before editing query |
| Error ratio empty when only healthy requests exist | Missing numerator metric / mismatched labels | Read raw Counters and label sets; handle missing separately from 0 |
| One Slack message lists multiple nodes | Alertmanager `group_by` combined notifications | Open message group / Alertmanager alerts |
| Prometheus firing yet Slack silent | `group_wait`, silence, inhibition, receiver/routing error | Alertmanager UI/logs, routing tree |
| Two Prometheus replicas send duplicate notifications | HA dedup / external labels inconsistent | Check source labels and Alertmanager dedup |
| Critical alert reaches wrong team | `severity` or `team` overwritten/missing | Rule labels, templates, Alertmanager routing |
| `ALERTS` no longer shows resolved instance | Series became inactive/stale | Check range history and Alertmanager resolved |
| Alert suddenly spawns thousands of instances | Dynamic labels, raw URL, request ID | Cardinality and output label set |
| Rule group exists yet zero alerts | Empty query input, bad expression, rule eval error | `/api/v1/rules` health, run `expr` directly |
| Dashboard counts 2 yet Alertmanager shows 1 | One is still Pending or grouped/deduplicated | Distinguish counts across all three layers |

### Diagnostic Flow from Source to Notification

**Step 1 — Read the exact alerting expression:** check for `bool`, aggregations, vector matching, regexes, and retained labels.

**Step 2 — Run the query at the exact evaluation time:** inspect **every output element**, its value, and labels. If output has two label sets, one alert rule can spawn two instances.

**Step 3 — Check labels after rule-level labels:** did anything overwrite `service`/`cluster` or inject dynamic `$value` into labels? Could that collide keys or create identity churn?

**Step 4 — Check Prometheus state:** in Alerts UI / `/api/v1/alerts`, distinguish pending/firing, `activeAt`, value, and labels per instance.

**Step 5 — Check schedules:** `for`, `keep_firing_for`, group interval, missed evaluations, rule reloads, and Counter/Gauge sampling.

**Step 6 — Check source telemetry:** `up`, raw metrics, missing series, staleness, expected inventory; an inactive alert can result from lost inputs.

**Step 7 — Check Alertmanager:** routing, grouping, `group_wait`, `repeat_interval`, silences, inhibition, receiver errors, and labels after external labels.

**Step 8 — Verify what on-call receives:** how many alert instances per notification, which incidents are active, and whether resolved messages arrive.

**Step 9 — Control cardinality:** are active instance counts by `alertname,service,cluster,team` reasonable; did dynamic labels appear after a rollout?

**Step 10 — Save a regression test:** add unit tests for label sets, lifecycle, and calculations encountered; re-run after changing instrumentation or alert rules.

### Prometheus Self-Monitoring for Alert Rule Evaluation

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

Metric names and labels can differ across Prometheus versions; verify against raw metrics actually exposed in your system. When rule engine evaluation fails, alerts can go stale/un-updated; **never** treat "no firing alerts" as proof that the system is healthy.

## 26. Practice Exercises and Answers

### Exercise 1 — One Rule with Three Sample Outputs

An alert rule `expr: lab_queue_depth > 10` returns three elements with `node=a,b,c`. How many instances can become active?

**Answer:** up to **3**, assuming all three elements appear in the **final expression result** with distinct label sets. If this is the output after the filtering comparison, nodes not exceeding 10 **are not in the result**. Count instances on the **output vector**, not on raw input series before filtering.

### Exercise 2 — Data `a=14, b=16, c=4`

With `lab_queue_depth > 10` without `bool`, how many elements remain?

**Answer:** **2 elements**, labeled `node=a` and `node=b`, keeping values 14 and 16 respectively. Node c is filtered out.

### Exercise 3 — With `bool`

With the same data, how many elements does `lab_queue_depth > bool 10` return? What happens if used directly as an alert expression?

**Answer:** **3 elements**: a=1, b=1, c=0. In alerting rules, **sample 0 is still an active element**. Node c can go pending/firing even though its queue is below threshold. Use a non-`bool` comparison to filter.

### Exercise 4 — Value Changes, Labels Unchanged

Node a increases `14→19→30` while staying above 10 with unchanged labels. Are there three different alert instances?

**Answer:** **No**. One final alert label set still identifies the same alert instance, with annotation/`$value` updating per evaluation. `for` does not reset merely because the value changes while the condition remains true.

### Exercise 5 — Two Nodes Sharing `alertname`

Are `QueueAboveTen{service="checkout",node="a"}` and `QueueAboveTen{service="checkout",node="b"}` the same instance?

**Answer:** No. `node` differs, so they are **two separate label sets**. They can share a rule, severity, and notification group, yet each instance keeps its own lifecycle.

### Exercise 6 — `for: 45s`

Node a stays over threshold from evaluation `t=0`, with group interval 15 seconds. With `for: 45s`, which evaluation can first fire?

**Answer:** on the ideal schedule, at `t=45s`: t=0, 15, 30 are pending, and t=45 reaches 45 seconds. In reality this depends on the first evaluation containing a sample, the scheduler, and source data.

### Exercise 7 — Node b Enters Later

Node a is already firing; node b first crosses threshold at t=75s. Both share `for: 45s`. Does b fire immediately because a is already firing?

**Answer:** **No**. b must satisfy `for` on its own; on the ideal schedule b fires at t=120s. `for` does not apply globally at group level across all nodes.

### Exercise 8 — Grace Period

Node b is firing and then drops below threshold; the rule has `keep_firing_for: 45s`. Does it resolve immediately?

**Answer:** Not necessarily. Because the instance already fired, Prometheus can keep it firing for `keep_firing_for` after it was last active. Once the grace period ends without returning, the instance closes. Do not use this grace period to hide telemetry loss.

### Exercise 9 — Does `keep_firing_for` Save Pending?

Node c has been pending for 30s with `for: 45s` and then drops below threshold. Will it be held so it fires 15s later?

**Answer:** **No**, by design of `keep_firing_for`: it maintains **firing instances**, rather than promoting a cleared pending incident to firing.

### Exercise 10 — Alertmanager Grouping

Prometheus has two firing instances `node=a` and `node=b`. Alertmanager `group_by: ['alertname','service']` sends one message containing both. How many instances remain in Prometheus?

**Answer:** Still **2**. One notification group is not one alert instance; each node maintains its own labels and state.

### Exercise 11 — One Service-Level Alert

`max by(service)(lab_queue_depth) > 10` over a=14, b=16, c=4 returns how many instances?

**Answer:** **1** element `{service="checkout"}`, value 16. This asks "is at least one node above 10?" without keeping `node` to identify which one.

### Exercise 12 — At Least Two Nodes Violating

Write a query firing one service-level alert only when at least two nodes have `queue>10`.

**Answer:**

```promql
count by (service) (
  lab_queue_depth{job="queue-lab"} > 10
) >= 2
```

Do not change the inner comparison to `> bool 10`; otherwise `count` counts nodes with value 0 too and misfires.

### Exercise 13 — Does Aggregation Fix Notification Noise?

Operations wants separate incidents per node while Slack receives one message per service. Should you remove `node` from PromQL?

**Answer:** Not necessarily. If you still need per-node investigation/resolution, **keep `node`** to preserve separate alert instances. Use Alertmanager grouping on `alertname,service` to batch notifications, paired with suitable routing.

### Exercise 14 — `$value` in Labels

A rule uses `labels: {current_value: '{{ $value }}'}` and queue a fluctuates continuously. Consequence?

**Answer:** Alert identity changes with value, causing churn, pending resets, and broken notification deduplication. Move the current value to **annotations**; keep labels stable to identify the entity.

### Exercise 15 — Changing Severity

A rule template switches `severity` from warning to critical when `$value` rises from 19 to 21. Can the same alert instance persist continuously across the switch?

**Answer:** No, because `severity` is an alert **label**, so changing severity alters the final label set. If escalation is needed, design two rules/tiers or a tested routing strategy to prevent unintended `for` restarts.

### Exercise 16 — Pod Replacement

A new Pod gets a different `pod_uid` yet belongs to the same service with queue >10. The rule keeps `pod_uid`. Does it inherit the old Pod's pending state?

**Answer:** **No**. The new label set creates a new alert identity. For a stable service-level alert, aggregate by `cluster,namespace,service`, accepting that this changes alert semantics and sacrifices per-Pod detail.

### Exercise 17 — Lost Exporter

Does `up{job="queue-lab"}==0` always detect a job completely removed from discovery?

**Answer:** **No**. Once a target leaves active inventory, its `up` series can disappear; `==0` has no input. Use independent expected inventory/desired counts and `absent(up{job="..."})` for mandatory jobs, noting `absent` does not catch individual missing targets while others remain.

### Exercise 18 — Per-Node Metric Disappears

The exporter emits metrics for a/c yet stops emitting node b. Does `(up==1) unless on(job,instance) lab_queue_depth` detect b missing?

**Answer:** **No**. It only checks whether an UP target emits **at least one** queue series. Checking b specifically requires an inventory containing `node=b` compared against metric presence on matching identity labels.

### Exercise 19 — Missing Numerator

A ratio alert computes `rate(errors[5m]) / rate(requests[5m]) > 0.05`. When `errors` has no series at all, the alert does not fire. Does that prove 0% errors?

**Answer:** **No**. Missing numerator makes the query empty via vector matching; you need an explicit telemetry/data contract and proper zero-series initialization. Missing differs from zero.

### Exercise 20 — Same Alert Name Across Two Clusters

Two clusters `prod-eu` and `prod-apac` both have `service="checkout"`. If an alert expression aggregates `sum by(service)`, what can happen?

**Answer:** If both clusters' data is queried together without keeping `cluster`, PromQL merges them into **one service label set**, hiding per-cluster incidents. Preserve `cluster` or filter scope by contract. Alertmanager grouping cannot repair a flawed PromQL aggregation.

### Exercise 21 — Counting `ALERTS`

`ALERTS{alertname="LabNodeQueueAboveTen",alertstate="firing"}` returns two series with value 1. Is the firing instance count 2 or 1?

**Answer:** **2**. Two 1 samples belong to two distinct label sets; `count(ALERTS{...})` returns the count of matching present elements. Do not mistake each series' value of 1 for "the whole rule has only one alert."

### Exercise 22 — Prometheus vs. Alertmanager APIs

Prometheus has one pending instance yet Alertmanager UI does not show it. Must Alertmanager be broken?

**Answer:** Not yet. Prometheus manages pending internally; Alertmanager normally receives alerts once **firing**, then applies grouping/wait and routing. Check `for` and the Prometheus API before investigating delivery.

### Exercise 23 — Per-Node Error Rate

Lab has HTTP 500 rates a=2, b=1, c=0 and total requests a=20, b=16, c=10. If alerting per node at ratio >5%, which nodes match?

**Answer:** **a=10%**, **b=6.25%**; c=0% does not match. The query must aggregate both numerator and denominator by **`service,node`** so matching works properly, rather than dividing raw Counters by `code` and calling that an error ratio.

### Exercise 24 — Service-Level Error Rate

With the same data as Exercise 23, after `sum by(service)` across all nodes, what are the ratio and alert instance count if threshold is >6%?

**Answer:** `3/46≈6.52%`, giving **one** alert instance `service="checkout"` once `for` is satisfied. This is one service-level incident, not three or two per-node incidents.

### Exercise 25 — Monitoring Broken Rules

Prometheus shows zero active alerts yet `prometheus_rule_evaluation_failures_total` is rising. Can you conclude there are no outages?

**Answer:** No. The rule engine may be failing to evaluate expressions. Check `/api/v1/rules` health/errors, raw metrics, scheduler, PromQL, and maintain a dedicated alert for rule evaluation failures.

## 27. Common Design Patterns and Anti-Patterns

| Goal | Suitable pattern | Anti-pattern to avoid |
| --- | --- | --- |
| One alert instance per Pod | Keep `cluster,namespace,pod` | Putting `$value`/timestamp in labels |
| One alert instance per service | `sum/max/count by(cluster,service)` matching intended semantics | Dropping `cluster` unintentionally, merging environments |
| Alert on multiple nodes over threshold | `count by(service)(queue>10)>=2` | Using `queue>bool10` inside `count` |
| Keep alert lifecycle stable | Stable labels; value in annotations | Severity/template flipping continuously |
| Reduce notifications when many nodes fire | Sensible Alertmanager `group_by` | Stripping `node` from identity when per-node diagnosis is needed |
| Curb flapping | Tested `for` and `keep_firing_for` | Overly long grace hiding resolved incidents/lost telemetry |
| Ratio alerts | `rate` before aggregating; matching keys on both sides | Directly dividing series with differing `code` labels |
| Track no-data | `up`, presence, expected inventory | Treating not-firing as 0 incidents |
| Verify state transitions | `promtool test rules` with labels/timestamps | Running `check rules` alone and assuming logic works |
| HA Prometheus | Clear-scope external labels/dedup | Deduplicating two independent clusters just because they share a service |
| Observe firing count | `count(ALERTS{alertstate="firing"})` | Counting Slack messages as incident count |

### Decisions That Must Be Documented in the Runbook

**Scope:** should on-call remediate this fault per node, pod, route, or service? Changing `sum by` on the same rule expression can completely shift ownership boundaries.

**Threshold:** instant Gauge, 5-minute average, or Counter rate? Each data type carries distinct meaning and latency; never apply `rate` blindly to non-monotonic Gauges across rules.

**Lifecycle:** how long `for` fits sensitivity; whether `keep_firing_for` is needed; how telemetry loss is alerted independently of business logic?

**Routing:** are `team`/`severity` stable in labels; which dimensions does Alertmanager `group_by` use; when multiple nodes fail together, does it create one message while preserving individual label sets?

**Testing:** are there unit tests covering single instance, multiple instances, missing, label churn, zero, recovery, and HA? Without them, a relabeling rollout can alter alert counts unexpectedly.

## 28. Deployment Checklists and References

### Checklist A — PromQL Expressions and Instance Counts

- [ ] Run `expr` on its own as an **instant query** at the same evaluation timestamp.
- [ ] List all **output labelsets** and sample values; never infer incident counts from rule names.
- [ ] Understand **each distinct final alert labelset** defines an independent alert instance.
- [ ] Understand a single rule can spawn **0, 1, or many instances** depending on PromQL output.
- [ ] Know a sample value of **0** is still a **present vector element**.
- [ ] Avoid `> bool` as the final alerting expression when filtering violating series.
- [ ] If using `bool` for intermediate math, filter 0/1 properly before alerting.
- [ ] For Counter ratios, apply `rate` to each raw Counter before aggregating, checking units and matching labels.
- [ ] Distinguish zero, absent, NaN/Inf, staleness, and query execution errors.
- [ ] When numerator metrics are missing, never conclude ratio is 0 without a data contract.
- [ ] Decide whether per `node/pod`, `route`, `service`, or `cluster` is the true operational target.
- [ ] Choose `sum/max/count by(...)` aggregation for **condition semantics**, not merely to trim notifications.
- [ ] When using `count(queue>threshold)`, ensure the inner comparison actually **filters out** non-violating elements.

### Checklist B — Alert Identity, Labels, and Lifecycle

- [ ] Keep `alertname` and primary identifying labels **stable**.
- [ ] Put `$value`, timestamps, and diagnostic strings in **annotations**, never in labels.
- [ ] Ensure rule-level `labels` do not overwrite `cluster/service/namespace` and corrupt scope.
- [ ] Align `severity`/`team` with routing without flipping continuously on sample values.
- [ ] Explicitly decide whether to retain `instance`, `pod`, `pod_uid`, or only service labels across rollouts.
- [ ] Prevent raw `request_id`, `user_id`, trace IDs, or dynamic URL paths from spawning thousands of alert instances.
- [ ] Understand `for` is tracked **separately per alert instance** from when it first appears.
- [ ] Test a new node entering pending while another node is already firing.
- [ ] Test the same label set changing sample value without losing state while the condition holds.
- [ ] Test a changing label set starting a fresh lifecycle for the new instance.
- [ ] Use `keep_firing_for` only to curb flapping with acceptable resolve delay; never as a substitute for missing-metric alerts.
- [ ] Do not expect resolved instances to remain indefinitely in Prometheus's active alerts API.
- [ ] Choose `for`/`keep_firing_for`/group interval based on SLOs, scrape cadence, response latency, and noise.

### Checklist C — Prometheus, Alertmanager, and HA

- [ ] `rule_files` points to exact files loaded by Prometheus inside the container/host.
- [ ] `promtool check config` and `promtool check rules` PASS before reload/rollout.
- [ ] `promtool test rules` unit tests assert **exp_labels**, **exp_annotations**, and firing state across timestamps.
- [ ] Test below-threshold nodes, over-threshold nodes, pending, firing, grace period, and resolved.
- [ ] Inspect `/api/v1/rules?type=alert` to verify rule health and queries post-reload.
- [ ] Inspect `/api/v1/alerts` to count actual pending/firing instances.
- [ ] Understand `ALERTS` is a metric **per instance/state**, not Alertmanager sent-message count.
- [ ] Maintain independent alerts for exporter DOWN, metric missing while UP, and expected targets dropped from discovery.
- [ ] Never use `absent(up{job=...})` to detect individual target loss while other targets remain in the job.
- [ ] Test Alertmanager `group_by`/routing/silences/inhibition without mistaking them for Prometheus instance-count changes.
- [ ] Configure `group_wait`, `group_interval`, and `repeat_interval` to match operational on-call needs.
- [ ] Verify external labels/dedup in HA while preserving independent cluster boundaries.
- [ ] Remember a pending instance will not yet appear in Alertmanager.
- [ ] Verify notification delivery/receiver errors independently of firing state.
- [ ] Monitor rule evaluation failures and missed iterations; "nothing firing" does not automatically mean the system is safe.

### Checklist D — Documentation and Operations

- [ ] Every alert has an owner, severity, recommended action, and suitable runbook.
- [ ] Grafana distinguishes **raw metrics**, **expression output**, **firing instances**, and **Alertmanager notifications**.
- [ ] Document which labels define identity and which are purely extra analytical dimensions.
- [ ] Service-level alerts can trace contributing nodes/routes via raw metrics or drill-down dashboards.
- [ ] Error-ratio and histogram queries are verified for no-data, Counter resets, vector matching, and cardinality.
- [ ] Maintain regression tests for exporter changes, relabeling, Pod rollouts, new routes, and severity updates.
- [ ] Complete the a/b/c lab and verify **one rule, many instances** via UI and `promtool`.
- [ ] Maintain a rule rollback process, reload verification, and avoid deleting TSDB data when a bug is only in an alert expression.

### Official Prometheus and Alertmanager Documentation

- **Alerting rules — syntax, `for`, `keep_firing_for`, templating:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Unit testing for recording and alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL operators — filtering, `bool`, set operators:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL basics — instant vectors, labels, staleness:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus HTTP API — alerts and rules:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus configuration — rule files, evaluation interval, external labels:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Alertmanager overview — grouping, deduplication, silences, routing:** https://prometheus.io/docs/alerting/latest/alertmanager/
- **Best practices for alerting:** https://prometheus.io/docs/practices/alerting/

Prometheus/Alertmanager servers vary by version in supported configuration fields and metadata rendering. Cross-check **your running version** against corresponding documentation, verify actual expressions against your endpoints, and never treat a lab example as a guarantee that production notifications will reach the right person.

**Conclusion:** The core unit of an alerting rule **is not just the `alert` name**, but **each final alert label set** produced from an instant vector element combined with rule labels. Two different nodes can fire the same alert type while maintaining separate pending, firing, and resolved timestamps. A value of 0 can still be an **active element** if an expression misuses `bool`; a lost metric can make an alert **vanish** rather than turn "healthy." Aggregation changes **meaning and instance counts**, whereas Alertmanager grouping only changes **how notifications are delivered**. Only with proper label contracts, `for/keep_firing_for` lifecycles, telemetry presence checks, alert grouping, and unit tests will Prometheus faithfully reflect every incident requiring operational action without duplicating alerts or falling silent on missing data.
