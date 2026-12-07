# Structure of alert, expr, for, labels, and annotations

## 1. What Problem Do Alerting Rules Solve?

Within the scope of **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus periodically scrapes metrics from applications/exporters, discovers targets, relabels data, writes to TSDB, and evaluates PromQL. To turn measured numbers into operational signals, Prometheus provides **alerting rules**: rules defining when an abnormal condition becomes an **alert instance**.

An alerting rule can check:

- API targets failing to scrape (`up == 0`).
- Error ratio exceeding a threshold over a window (`rate` on a Counter, then aggregate).
- Disk nearly full, sustained CPU saturation, growing queue backlog.
- Batch jobs overdue while the last success timestamp metric remains valid.
- A required target or metric **disappearing** from the monitored set.

**Prometheus is responsible for detecting conditions and evaluating alert state**. Grouping, deduplication, muting, silencing, inhibition, routing, and delivering notifications to email/chat/on-call are typically handled by **Alertmanager**. A **firing** alert in Prometheus does not guarantee someone received a notification; you must monitor both the delivery path and Alertmanager.

### Learning Objectives

After this lesson, learners will be able to:

1. Create an alerting rules YAML file with valid `groups → rules → alert/expr/for/labels/annotations` structure.
2. Distinguish the roles of `alert`, `expr`, `for`, `keep_firing_for`, `labels`, and `annotations`.
3. Predict the number of alert instances and `inactive → pending → firing` states across evaluation cycles.
4. Use PromQL correctly with Counters, Gauges, labels, and **No data** cases.
5. Design stable labels for identification/routing and useful annotations for incident handling.
6. Validate syntax with `promtool check rules`, test behavior with `promtool test rules`, and observe `ALERTS`.

## 2. Role of Rules in the Prometheus Pipeline

```mermaid
flowchart LR
    A["Application / exporter"] --> B["Prometheus scrape + TSDB"]
    B --> C["Alerting rule PromQL expr"]
    C --> D{"Instant vector<br/>has elements?"}
    D -->|No| E["Alert inactive<br/>or condition cleared"]
    D -->|Yes| F["Alert instance<br/>pending / firing"]
    F --> G["Prometheus sends alert<br/>with labels + annotations"]
    G --> H["Alertmanager<br/>route / group / silence / inhibit"]
    H --> I["Pager / chat / email"]
```

Key point: **each element** in the instant vector returned by `expr` can become **one alert instance**, with its corresponding label set. For instance, if `up{job="api"} == 0` returns two down targets, it can create **two alert instances** with the same name but different `instance` labels.

### Alert Rules vs. Recording Rules

| Rule type | Identifying field | Result |
| --- | --- | --- |
| Recording rule | `record: metric_name` | Writes a new metric into TSDB from a PromQL expression |
| Alerting rule | `alert: AlertName` | Creates/tracks alert instances from vector elements |

Both rule types can coexist in a `groups:` file and be evaluated periodically by Prometheus. **Do not use `record` expecting the system to send notifications**, and do not treat `alert` as a new metric name for `rate()`.

## 3. First Complete YAML File

The following example is a standalone rules file with two alerts:

```yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
          team: platform
          service: api
        annotations:
          summary: "Failed to scrape API {{ $labels.instance }}"
          description: |
            Target {{ $labels.instance }} of job {{ $labels.job }}
            continuously reported up=0 for at least 3 minutes.
          runbook_url: "https://runbooks.example.org/api/scrape-down"

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api",status=~"5.."}[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "High 5xx ratio on {{ $labels.service }}"
          description: "Measured error ratio is {{ $value }} (>0.05)."
          runbook_url: "https://runbooks.example.org/api/high-5xx"
```

**Runbook addresses are examples, not real operational URLs.** Replace them with approved internal documentation. The `http_requests_total` Counter and `status`, `cluster`, `service` labels only hold if your system actually exposes those exact names and label sets.

### Structure Tree

```text
<rules-file>.yml
└── groups:
    └── - name: api-availability
        ├── interval: 30s
        └── rules:
            ├── - alert: ApiScrapeDown
            │   ├── expr: ...
            │   ├── for: 3m
            │   ├── labels:
            │   └── annotations:
            └── - alert: ApiHighErrorRatio
                ├── expr: ...
                ├── for: 10m
                ├── labels:
                └── annotations:
```

`api-availability` is the **rule group name**, `ApiScrapeDown` is the **alert name**, `severity` is a **label**, and `summary` is an **annotation**. They serve different functional layers; do not mix them up.

## 4. Rule Groups: `groups`, `name`, `interval`, `rules`

A rules file contains a list of `groups`. Each group gathers recording/alerting rules evaluated on that group's schedule.

```yaml
groups:
  - name: api-health
    interval: 15s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 2m

  - name: slow-slo-analysis
    interval: 1m
    rules:
      - alert: ApiLongTermErrorBurn
        expr: |
          (
            sum(rate(http_requests_total{job="api",status=~"5.."}[1h]))
            /
            sum(rate(http_requests_total{job="api"}[1h]))
          ) > 0.0144
        for: 5m
```

| Field | Level | Role | Notes |
| --- | --- | --- | --- |
| `groups` | File | List of rule groups | Required |
| `name` | Group | Group name | Must be unique **within the same rules file** |
| `interval` | Group | Evaluation period | If omitted, uses `global.evaluation_interval` |
| `rules` | Group | List of rules | Includes alerting and recording rules |
| `limit` | Group | Caps alerts/series produced by a rule | Optional; understand errors when limit is exceeded |
| `query_offset` | Group | Shifts evaluation timestamp into the past | Optional; used when ingested data arrives with controlled delay |
| `labels` | Group | Common labels for rules in the group | Can be overridden by rule-level labels on conflict |

### `interval` vs. `for`

`interval: 30s` means Prometheus **evaluates `expr` every 30 seconds**. `for: 3m` means a label set must stay active for at least **3 minutes** before transitioning to firing.

**Do not measure `for` in scrape counts**. Prometheus scraping has its own `scrape_interval`; if a rule runs every 30 seconds and scrapes run every 15 seconds, two new samples can arrive between rule evaluations. If a scrape fails or data goes stale, the expression may disappear, preventing pending from lasting long enough.

## 5. The `alert` Field: Alert Type Name, Not a Unique ID

`alert` declares the rule's name:

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
```

Names usually follow **PascalCase** clearly stating subject/issue: `ApiScrapeDown`, `NodeFilesystemNearlyFull`, `BatchLastSuccessTooOld`. This is a style convention, not a parser requirement for PascalCase.

Prometheus attaches the special label **`alertname`** with the corresponding value to the alert instance. If two targets are down together:

```text
{alertname="ApiScrapeDown",job="api",instance="api-1:8080",severity="page"}  -> alert A
{alertname="ApiScrapeDown",job="api",instance="api-2:8080",severity="page"}  -> alert B
```

**Alert identity consists of its labels**, not just `alertname`. Therefore:

- Multiple alert instances can share the same `alertname`.
- Changing `instance`, `cluster`, or `severity` can alter identity/routing.
- Never put a continuously changing value like `current_value`, `timestamp`, or `request_id` into labels, because each evaluation can create a **new alert**, breaking `for` and causing notification churn.

Fluctuating information such as current CPU level belongs in **annotations**, since it does not need to be an identity key.

## 6. The `expr` Field: The Condition That Actually Creates Alert Instances

`expr` is a PromQL expression evaluated **as an instant query** on every rule evaluation cycle.

```yaml
- alert: NodeLowDiskSpace
  expr: |
    (
      node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay"}
      /
      node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay"}
    ) < 0.10
  for: 10m
```

The expression produces an instant vector of filesystems with available ratio **below 10%**. Each returned element can become an independent alert instance based on its labels (e.g., `instance`, `device`, `mountpoint`). If the query returns an **empty** vector, no new alerts are active.

### Crucial Rule: Presence, Not Boolean Value

Prometheus checks **element presence** in `expr`. An element with **value=0** that still exists in the vector **is still an active condition**.

```promql
# RIGHT: filtering comparison; keeps only targets with up=0.
up{job="api"} == 0

# WRONG for a "target down" alert: returns both up=1 and up=0.
up{job="api"} == bool 0
```

With `up == bool 0`:

| Target | `up` | Value after `== bool 0` | Present in `expr`? |
| --- | ---: | ---: | --- |
| Healthy API A | 1 | 0 | **Yes** |
| Scrape-failed API B | 0 | 1 | **Yes** |
| API C missing from discovery | No series | No element | **No** |

Thus an alerting rule using `up == bool 0` can alert on **healthy targets as well**. **A 0 in `expr` output does not mean false to the alerting engine**; to drop elements, use a comparison **without `bool`** or an equivalent filter.

## 7. `expr` and Data Types: Why Must the Result Be a Vector?

Common expressions:

| Example | Type | Suitable for alerting? |
| --- | --- | --- |
| `up{job="api"} == 0` | Instant vector | Yes |
| `rate(http_requests_total[5m]) > 100` | Instant vector | Yes |
| `sum(rate(http_requests_total[5m])) > 100` | Instant vector | Yes |
| `absent(up{job="api"})` | Instant vector or empty | Yes, to detect an entire job missing |
| `time()` | Scalar | Do not use directly; not a conditional vector |
| `vector(1)` | Single-element instant vector | Syntactically valid, but **always active** |
| `metric[5m]` | Range vector | Not a valid direct output for an alerting condition |

An ideal alerting `expr` yields **one meaningful float/histogram value per target label set**, returning elements only when the condition is violated. For histogram samples, comparison operators have type constraints; typically you compute a **float** such as error ratio or p95 before comparing against a threshold.

### Multiple Output Series Mean Multiple Alerts

```promql
rate(http_requests_total{job="api",status=~"5.."}[5m]) > 10
```

This query can spawn separate alerts for each `job,instance,method,status,route`. If you want **one alert per service**, aggregate rates first:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
) > 10
```

Now `instance` and `status` are no longer in the output. Annotations cannot use `{{ $labels.instance }}` to display the instance once that label has been aggregated away.

## 8. The `for` Field: From PENDING to FIRING

`for` is how long the condition must **continue to be returned** across rule evaluation cycles before the alert is considered firing.

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
```

If the condition is first seen at 10:00:00 and the group evaluates every 30 seconds:

| Evaluation timestamp | `up == 0` result | State |
| --- | --- | --- |
| 09:59:30 | Empty | INACTIVE |
| 10:00:00 | Series A present | **PENDING** (starts counting) |
| 10:00:30 | A still present | PENDING |
| 10:01:00 | A still present | PENDING |
| 10:02:30 | A still present | PENDING |
| 10:03:00 | A still present | **FIRING** |

This example assumes evaluations occur on schedule and the series keeps the **same identity labels**. In practice, the firing timestamp is quantized to evaluation intervals and can be delayed by the scheduler/load.

### `for` Is Not Millisecond-Accurate Scrape Continuity

It does not mean Prometheus proves the failure lasted **continuously for every millisecond** of those three minutes. It only observes `expr` output at the evaluations that ran. If a short failure starts and finishes entirely between two evaluation ticks, the rule may miss it.

### What If `for` Is Omitted?

`for` defaults to `0s`. When `expr` returns an element for the first time, the alert can transition to **FIRING on the very first evaluation cycle**, rather than waiting through a Pending phase.

```yaml
- alert: ApiNoDiscoveredTargets
  expr: absent(up{job="api"})
  labels:
    severity: warning
```

Do not use `for: 0s` indiscriminately on noisy metrics; however, for critical conditions or disappearing inventory state, immediate reaction can be intentional.

## 9. What Happens to `for` If an Evaluation Returns No Element?

Suppose in the `for: 3m` example:

```text
10:00  A violates -> PENDING
10:01  A violates -> PENDING
10:02  A does NOT appear in expr result -> INACTIVE
10:03  A violates again -> new PENDING, does not inherit from 10:00
10:06  A still violates -> FIRING
```

When the condition **is no longer returned**, an alert that has not fired stops accumulating Pending time. This happens when:

- The value returns within normal thresholds.
- The metric becomes an **empty** vector due to scrape/discovery, staleness, or missing samples.
- Labels in the output change, creating a **different alert instance**.
- The query temporarily produces no element due to a 0/NaN denominator or failed vector matching.

**No data does not automatically mean "healthy."** Yet as far as that specific alert rule is concerned, if `expr` stops returning the label set, the engine no longer sees that alert instance as active. That is why separate alerts are needed for scrape/metric absence and for Prometheus's own health.

## 10. `keep_firing_for`: Keeping FIRING After the Condition Clears

Prometheus supports:

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{job="api",status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total{job="api"}[5m])
      )
    ) > 0.05
  for: 5m
  keep_firing_for: 2m
  labels:
    severity: warning
```

`keep_firing_for: 2m` means: **after the alert is already FIRING**, if the expression stops returning the condition, Prometheus can keep it in the FIRING state for two minutes from when the condition last held. This reduces flapping and false resolves caused by brief data loss.

| Time | Condition | Illustrative state |
| --- | --- | --- |
| 10:00–10:05 | Continuously violating | PENDING then FIRING |
| 10:06 | No longer violating | Still FIRING within keep window |
| 10:07 | Still not violating, keep window elapsed | INACTIVE/RESOLVED |
| 10:07 | Violating again within keep window | Can stay FIRING without starting a new Pending |

This is a **mechanism to hold an already-FIRING state**, not a way to shorten `for` and not something that promotes a pending alert to firing when the condition disappears. Both `for` and `keep_firing_for` can be disrupted by identity label changes.

### When Should You Avoid Long Firing Hold-Downs?

- Alerts requiring **near-real-time recovery** visibility.
- Alerts driving automated actions or high on-call cost while held active.
- When the root cause is prolonged missing metrics; holding firing too long can **mask a telemetry outage**.

Choose a small keep window grounded in actual flapping behavior; still maintain separate **No data** alerts. Alertmanager's `group_wait`/`repeat_interval` behavior is a separate layer and does not replace Prometheus `keep_firing_for`.

## 11. Lifecycle Diagram of an Alert Instance

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr returns labelset\n(for > 0)
    Inactive --> Firing: expr returns labelset\n(for = 0)
    Pending --> Firing: continuously active for >= for
    Pending --> Inactive: expr drops labelset
    Firing --> Inactive: condition cleared,\nno keep firing
    Firing --> Keeping: condition cleared,\nkeep_firing_for > 0
    Keeping --> Firing: violation returns\nwithin keep window
    Keeping --> Inactive: keep window expired
```

`Keeping` in the diagram is purely an **illustrative state for the FIRING hold-down period**, not a new `alertstate` value emitted by Prometheus. The state exposed in `ALERTS` remains `pending` or `firing` while active.

### An Alert Can Be Firing Yet Alertmanager Sends No Notification

Possible causes include:

- Silence or inhibition suppressing the notification.
- Route does not match the expected receiver.
- `group_wait` has not elapsed yet or alerts were grouped.
- Receiver/credential/network error.
- Prometheus is not configured with or cannot reach Alertmanager.

Never rely solely on `ALERTS{alertstate="firing"}` to conclude a notification reached the pager. Check Alertmanager UI/API and the delivery pipeline.

## 12. `labels`: Identity, Routing, and Alert Grouping

`labels` attaches extra labels or overrides matching labels on the alert instance:

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
  labels:
    severity: page
    team: platform
    service: api
    environment: prod
```

Commonly useful labels:

| Label | Role | Example |
| --- | --- | --- |
| `alertname` | Alert type (set automatically by Prometheus from `alert`) | `ApiScrapeDown` |
| `cluster` | Distinguishes cluster | `prod-hcm` |
| `environment` | Production/staging | `prod` |
| `service` | Service unit | `orders` |
| `team` | Owner/receiver routing | `platform` |
| `severity` | Priority tier per convention | `page`, `warning` |
| `instance` | Specific target | `api-1:8080` |
| `namespace` | Kubernetes namespace where applicable | `payments` |

**Do not invent arbitrary severity values**: Alertmanager routes must share the same contract. If a receiver matches `severity="critical"` while the rule emits `severity="page"`, routing will not behave as intended.

### New Labels Can Override Existing Labels

If `expr` already returned `service="orders"` but the rule sets:

```yaml
labels:
  service: api
```

the `service` label on the alert output is overwritten to `api`. If the rule aggregates multiple services, this can **merge alert instances from different services**, breaking identity and routing. Avoid overriding meaningful source labels unless intentionally normalizing.

### Labels Are Not the Place for Long Content

Do not put stack traces, exception messages, request IDs, usernames, raw URLs, or current float values into labels. They cause cardinality/alert identity churn and may expose sensitive data. Use generalized annotations, appropriate logs/traces, or authorized runbook links.

## 13. `annotations`: Descriptions for Responders, Not Identity Keys

Annotations typically hold incident response context:

```yaml
annotations:
  summary: "High 5xx error ratio on {{ $labels.service }}"
  description: |
    Error ratio >5% for at least 10 minutes.
    Value at most recent evaluation: {{ $value }}.
    Check gateway metrics, instances, and recent deployments.
  runbook_url: "https://runbooks.example.org/api/high-error-ratio"
  dashboard_url: "https://grafana.example.org/d/api-health"
```

| Annotation | Purpose |
| --- | --- |
| `summary` | One short line summarizing what is wrong |
| `description` | Measured evidence, threshold, meaning, investigation steps |
| `runbook_url` | Approved remediation procedure |
| `dashboard_url` | Panel helping isolate scope |
| `impact` | Known scope of impact; **never fabricate** severity |

Annotation key names are not a rigid mandatory set: `summary`/`description` is a widespread convention. Receiver templates may expect specific keys, so operations teams should standardize a schema.

### Difference from Labels

- **Labels** participate in alert identification/routing/grouping/silences.
- **Annotations** are for **explanation** and can change value between evaluations without creating a new identity.
- Annotations are also sent to notification systems, so avoid secrets/PII and unauthorized URLs.

**Anti-pattern example:**

```yaml
# NOT RECOMMENDED:
labels:
  current_error_ratio: "{{ $value }}"
```

Because error ratio fluctuates every evaluation cycle, labels keep changing. Move it to:

```yaml
annotations:
  current_error_ratio: "{{ $value }}"
```

## 14. Template Variables: `$labels`, `$value`, `$externalLabels`

Prometheus supports **Go template syntax** in alert `labels` and `annotations` values:

```yaml
annotations:
  summary: "Target {{ $labels.instance }} scrape failed"
  description: |
    job={{ $labels.job }}
    value={{ $value }}
    prometheus_cluster={{ $externalLabels.cluster }}
```

| Variable | Content | Caveat |
| --- | --- | --- |
| `$labels.<key>` | Label from **result element of `expr`** | Key absent if aggregated away |
| `$value` | Sample value of result element | Carries no automatic unit; depends on `expr` (ratio, bytes, seconds...) |
| `$externalLabels.<key>` | Configured external labels of Prometheus | Available if configured; do not confuse with metric labels |
| `$externalURL` | Configured external URL of Prometheus | Useful for linking back to the right server |

If `expr` is `up == 0`, `$value` is typically **0**, not 1 representing Boolean true. If `expr` is `ratio > 0.05` without `bool`, `$value` is the **original ratio** of the element (e.g., 0.08), not 1.

### Labels Lost Due to Aggregation

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
) > 10
```

Output keeps only `cluster`/`service`. In annotations:

```yaml
annotations:
  summary: "{{ $labels.cluster }}/{{ $labels.service }} has high 5xx rate"
```

makes sense. Meanwhile `{{ $labels.instance }}` cannot infer the original instance after aggregation. To find the failing instance, include a dashboard/runbook link or a separate instance-level alert.

### Templates Can Run Extra Queries, But Use Restraint

Prometheus Go templates can support functions like `query`, `humanize`, and conditionals. However, Prometheus **renders templates on every evaluation for every alert instance**; expensive secondary queries can make rule evaluation costly and trigger errors when data is missing. For operational alerts, prefer concise text directly from `$labels`/`$value`; offload deep analysis to dashboards/runbooks.

## 15. YAML Quoting, Multiline Strings, and Template Characters

YAML is a configuration format, not the PromQL language. A few rules prevent syntax errors:

### Use `|` for Multiline Expressions

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (service) (
        rate(http_requests_total{status=~"5.."}[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
  for: 5m
```

`expr: |` joins lines into **a single valid multiline string**; the PromQL parser handles whitespace normally.

### Quote Template-Containing Strings

```yaml
annotations:
  summary: "Target {{ $labels.instance }} down"
  description: |
    Value {{ $value }}.
    Check dashboard and runbook before taking action.
```

`{{ ... }}` is template syntax **inside a YAML string**. Double quotes or block scalars prevent YAML from misinterpreting special characters.

### Do Not Mix `alert` and `record`

```yaml
# Misconfigured: do not define a single rule as both record and alert.
- alert: ApiScrapeDown
  record: api:up:state
  expr: up == 0
```

A rule is either **alerting** or **recording**, never both. Before deploying to production, run `promtool check rules`.

## 16. Sample Counter Alert: Error Ratio

Suppose a Counter has schema:

```text
http_requests_total{cluster="prod",service="orders",instance="api-1",status="200"}
http_requests_total{cluster="prod",service="orders",instance="api-1",status="500"}
http_requests_total{cluster="prod",service="orders",instance="api-2",status="200"}
http_requests_total{cluster="prod",service="orders",instance="api-2",status="503"}
```

5xx ratio over five minutes:

```promql
sum by (cluster, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

If the result is:

```text
{cluster="prod",service="orders"} 0.08
{cluster="prod",service="catalog"} 0.02
```

then `> 0.05` keeps only **orders**, with value **0.08**, not 1. Alert:

```yaml
- alert: ApiHighErrorRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
  for: 10m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "5xx > 5% on {{ $labels.service }}"
    description: "Observed ratio: {{ $value }}; check traffic and data coverage."
```

### Why Must `rate` Come Before `sum`?

Each instance's Counter can reset independently on restart. `sum(rate(counter[5m]))` lets Prometheus detect resets on **each individual series**, then sums the rates. Aggregating raw Counters first and taking `rate` afterward can turn one instance's reset into a fake spike or hide it behind other instances.

### Limitations of a 5xx Ratio

- If the denominator is 0, the result can be `NaN`.
- If the whole metric is missing/stale, `expr` may be empty → alert **does not fire**.
- `5xx` is not a complete definition of a **bad request** for all SLOs: client timeouts, gateway drops, or business errors returning 200 can be missed.
- Low traffic causes high ratio volatility; set `for`/thresholds to match real goals and inspect request volume too.

## 17. Gauge Alerts: Available Disk and Event Age

### Available Disk Below 10%

```yaml
- alert: NodeFilesystemLowAvailable
  expr: |
    (
      node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay"}
      /
      node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay"}
    ) < 0.10
    and on (job, instance, device, mountpoint, fstype)
    node_filesystem_readonly{job="node",fstype!~"tmpfs|overlay"} == 0
  for: 15m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Filesystem nearly full: {{ $labels.instance }} {{ $labels.mountpoint }}"
    description: "Low available ratio; check disk usage and writing processes."
```

The example filters read-write filesystems using `node_filesystem_readonly` (0 means writable), depending on actual filesystem/device inventory and labels. If the readonly metric is missing, `and` can drop elements. Before deploying, inspect the label sets of both vectors and ensure the query returns the intended filesystems.

### Batch Overdue by Event Timestamp

Suppose Gauge `batch_last_success_timestamp_seconds` stores **Unix seconds of the last successful event**, not the sample timestamp:

```yaml
- alert: BatchSuccessOverdue
  expr: |
    (
      time() -
      batch_last_success_timestamp_seconds{job="batch",task="import_orders"}
    ) > 900
  for: 2m
  labels:
    severity: warning
    team: data-platform
  annotations:
    summary: "Batch import_orders has not succeeded for > 15 minutes"
    description: "Age of latest success event: {{ $value }} seconds."
```

**Trap:** if the Gauge **has never existed** or went stale, `time()-metric` yields an empty vector; the alert will not fire. You need a separate signal for "job has never succeeded" or missing mandatory metrics, per your instrumentation contract.

## 18. `absent`, `up`, and No Data: Three Different Cases

### A. Target Is Monitored, Yet Scrape Fails

```yaml
- alert: ApiScrapeDown
  expr: up{job="api"} == 0
  for: 3m
```

### B. Entire Job Has No Selected Targets

```yaml
- alert: ApiNoTargets
  expr: absent(up{job="api"})
  for: 5m
```

`absent(up{job="api"})` only detects **no series at all** for that selector. If a job has 10 replicas and 9 vanish leaving 1 replica, `absent` **will not fire**.

### C. Target Is UP, Yet Required Metric Is Missing

Suppose every API target instruments `api_requests_total` immediately on startup:

```yaml
- alert: ApiRequiredCounterMissing
  expr: |
    (up{job="api"} == 1)
    unless on (job, instance)
    api_requests_total{job="api"}
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Missing Counter on {{ $labels.instance }}"
```

`unless` keeps the left-hand `up=1` element if no `api_requests_total` series shares the same `job,instance`. It checks presence, **not whether the Counter is increasing**.

### D. Losing Some Replicas

When there is a contract of **at least 3 targets**:

```promql
(count(up{job="api"}) or vector(0)) < 3
```

This can alert on the **number of monitored targets**, not the number of healthy targets. With autoscaling, expected replicas change; compare against the orchestrator's desired replicas rather than hardcoding 3.

**Do not conflate them:** `up=0` (scrape failure), `up` absent (not selected/target lost), and application metric absent when `up=1` (instrumentation/metric relabeling).

## 19. Stable Labels: Avoiding Alert Flapping When Values Change

### Anti-Pattern 1 — Dynamic Severity Based on `$value`

```yaml
labels:
  severity: "{{ if gt $value 0.20 }}page{{ else }}warning{{ end }}"
```

Templating can switch severity by threshold, but it causes the **label set to change** when the value oscillates around 0.20. This can spawn **a new alert identity**, reset `for`, change routing, and increase notification churn. Do not use this pattern without a clear design.

**More stable approach:** use **two alert rules** with separate thresholds, `for`, and static severity labels:

```yaml
- alert: ApiErrorRatioWarning
  expr: api:error_ratio5m > 0.05
  for: 10m
  labels:
    severity: warning

- alert: ApiErrorRatioCritical
  expr: api:error_ratio5m > 0.20
  for: 3m
  labels:
    severity: page
```

Here `api:error_ratio5m` is a **hypothetical recording rule name** defined separately. Without that rule, the expression creates no alert. Design appropriate Alertmanager inhibition so warning does not send duplicate notifications when critical fires for the same incident.

### Anti-Pattern 2 — Label Changes Between Cycles

Suppose a source expression contains `pod`, which changes after a rollout:

```text
Cycle 1: {alertname="ApiErrorRatioHigh",pod="api-abc"} -> PENDING
Cycle 2: {alertname="ApiErrorRatioHigh",pod="api-def"} -> different alert
```

If you want a **per-service** alert, aggregate `sum by(cluster,service)` to drop `pod`/`instance` from the output, and set stable labels. If you truly need per-pod detection, keep `pod` and accept that a new identity is appropriate when a pod is replaced.

## 20. Label Precedence by Level: Source, Group, Rule, and External Labels

An alert's labels can originate from:

1. **Labels of elements in the `expr` result** (after aggregation/vector matching).
2. **Group-level labels** (if supported by configuration).
3. **Rule-level labels**, which can override conflicting group/input labels.
4. **Prometheus external labels**, attached when communicating with external systems such as Alertmanager where appropriate.

Example:

```yaml
groups:
  - name: api-health
    labels:
      team: shared-platform
      environment: prod
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        labels:
          team: api-platform
          severity: page
```

In the alert output, rule-level `team="api-platform"` takes precedence over group-level `team="shared-platform"`.

### `external_labels` Does Not Replace Source Metadata

`external_labels` are commonly used to distinguish Prometheus replicas/clusters when sending alerts or remote-writing externally. For example, a server has `cluster="hcm-prod"`. However, if you want to **aggregate per-cluster inside `expr`**, you need to know whether the `cluster` label exists in the **TSDB input series** or is only added externally. Do not assume `sum by(cluster)` sees `external_labels.cluster` if target metrics were not labeled with it at ingest.

### Avoid Label Collisions That Corrupt Identity

If two HA Prometheus replicas send the same alert to an Alertmanager, design external labels and deduplication to fit the HA model; do not strip `replica`/`prometheus` labels without understanding how AM groups/deduplicates. Labels determine whether alert instances are treated as the same incident.

## 21. Alertmanager: A Rule Is Not a Notification Policy

Relationship:

| Question | Prometheus alerting rule | Alertmanager |
| --- | --- | --- |
| What is the bad condition? | `expr` | Does not redefine PromQL condition |
| How long must fault persist before firing? | `for` | Does not change `for` |
| Hold firing state after `expr` clears? | `keep_firing_for` | Does not alter directly |
| Who receives the alert? | Attaches labels like `team`/`severity` | Routes to receiver |
| Batch alerts into groups? | Output labels affect grouping | `group_by` and grouping intervals |
| Silence/schedule quiet hours? | No | Silences |
| Critical suppresses warning? | Not a single rule's job | Inhibition |
| Re-notify while still firing? | Evaluates and transitions alert states | `repeat_interval` and notification log |

### Condensed Alertmanager Route Example

```yaml
route:
  receiver: general
  group_by: ["alertname", "cluster", "service"]
  routes:
    - receiver: platform-oncall
      matchers:
        - team="platform"
        - severity="page"
receivers:
  - name: general
  - name: platform-oncall
```

This is an **example of routing labels**, not a complete deployable Alertmanager file: receivers have no webhook/email/chat integrations, authentication, or secrets configured. Do not deploy this file to production expecting messages to go out.

### `for` and `group_wait` Are Different

If `for=5m`, Prometheus waits 5 minutes for the condition before firing. Afterward, Alertmanager may wait an additional `group_wait` before sending the first notification. Therefore, latency from incident start to on-call receipt can exceed `for`.

## 22. Monitoring the Alerting Engine Itself with `ALERTS`

Prometheus exposes aggregated state series:

```promql
ALERTS{alertname="ApiScrapeDown",alertstate="pending"}

ALERTS{alertname="ApiScrapeDown",alertstate="firing"}

sum by (alertname, alertstate) (
  ALERTS
)
```

`ALERTS` usually has value **1** while an alert instance is in the corresponding state, and the series becomes stale when that state ends. Thus `sum(ALERTS)` can **count active alert instances** in a group, assuming input series have value 1.

### Check Rule-Group Metrics Too

```promql
# Missed rule group evaluation iterations (if metric exists in version).
rule_group_iterations_missed_total

# Recent execution duration of a rule group, depending on metric/version.
prometheus_rule_group_last_duration_seconds
```

For evaluation errors, inspect Prometheus UI **Status → Rules**, logs, and self-metrics of your running version. **Never assume** every self-monitoring metric has identical labels across versions.

### Alert Firing Yet `ALERTS` Disappears?

This can happen due to Prometheus restart/failure, rule rename/label change, broken rule evaluation, or querying an unsuitable time range. Monitor Prometheus externally and run HA if services critically depend on alerting; self-monitoring from the down server alone is insufficient.

## 23. Group `limit` and `query_offset`: How Do They Relate?

### Limiting Number of Alert Instances

```yaml
groups:
  - name: api-health
    interval: 30s
    limit: 1000
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
```

`limit` caps the number of alerts created by **a single rule**. If exceeded, rule evaluation fails and **results are discarded**; this is a load-protection safeguard, **not a way to prioritize and keep the first 1000 alerts**. If a rule uses `group by(user_id)` or explodes in cardinality, fix the design rather than just raising the limit.

### Shifting Rule Evaluation for Slow Ingestion Sources

```yaml
groups:
  - name: delayed-batch-metrics
    interval: 30s
    query_offset: 1m
    rules:
      - alert: BatchProcessingRateLow
        expr: |
          sum by (job) (
            rate(batch_processed_total{job="batch"}[10m])
          ) < 1
        for: 5m
```

`query_offset` shifts the sample-selection timestamp used by PromQL into the **past** to wait for late data. This introduces **evaluation delay on current signals**; it does not fix bad source timestamps, missing ingestion, or rejected samples. **Do not use large offsets for time-sensitive alerts** like target down.

## 24. Syntax and Validation: `promtool check rules`

A rule file must not go to production merely because the YAML looks valid. Common bugs include bad indentation, missing `groups`, unparseable `expr`, invalid names/labels, wrong function signatures, or duplicate rule group names.

### Before Deployment

```bash
# Check syntax and structure of a rules file.
promtool check rules ./alerts.yml

# To also check Prometheus config and rule_files:
promtool check config ./prometheus.yml
```

`promtool` must match the **target Prometheus version**; newer flags/functions may not be supported by older releases. `prometheus.yml` must include:

```yaml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/alerts.yml
```

This is an **illustrative snippet only**, not a complete file with scrape configs. The path must exist inside Prometheus's runtime environment (pod/container/host), not just on your laptop.

### After Deployment

1. Check load/last evaluation status in **Status → Rules**.
2. Inspect `/api/v1/rules` and `/api/v1/alerts` for automated verification.
3. Observe `ALERTS` in PromQL.
4. Test a controlled violation in staging.
5. Verify Alertmanager routing/test receiver per operational procedures.

If the server supports config reload via SIGHUP or HTTP lifecycle endpoint, use only **enabled and authorized mechanisms**. Never assume `POST /-/reload` works by default: HTTP reload requires the corresponding lifecycle flag to be enabled.

## 25. Unit Testing Alerting Rules: Verifying `for` and Templates with `promtool`

Suppose lab file `alerts.yml`:

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "API target {{ $labels.instance }} down"
```

Create **test rules file** `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml
evaluation_interval: 1m

tests:
  - name: api-down-for-two-minutes
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-1:8080"}'
        values: '0 0 0 0 1 1'
      - series: 'up{job="api",instance="api-2:8080"}'
        values: '1 1 1 1 1 1'

    alert_rule_test:
      # Cycle t=1m: api-1 is PENDING, not yet FIRING.
      - eval_time: 1m
        alertname: ApiScrapeDown
        exp_alerts: []

      # Cycle t=3m: api-1 has violated for >= for=2m.
      - eval_time: 3m
        alertname: ApiScrapeDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: "api-1:8080"
              severity: page
              team: platform
            exp_annotations:
              summary: "API target api-1:8080 down"

      # Cycle t=5m: api-1 is back up=1, so no longer FIRING.
      - eval_time: 5m
        alertname: ApiScrapeDown
        exp_alerts: []
```

Run in the directory containing both rule and test files:

```bash
promtool check rules alerts.yml
promtool test rules alerts_test.yml
```

**Why does testing matter?** `promtool test rules` evaluates rules against **synthetic `input_series`**, verifying firing alerts and expanded labels/annotations at given timestamps. With `for`, tests should check at least one point **before** and one **after** the threshold duration.

### Reading Evaluation Cycles Precisely

At `t=0m`, the expression already returns `up=0` for api-1 → Pending. At `t=1m` it is still pending, and from `t=2m` onward it can fire. The test checks `3m` to avoid relying on exact boundary edge behavior. At `t=4m`, `up` returns to 1 so by `t=5m` it is no longer firing; `keep_firing_for` defaults to 0.

You do not need to take down production targets to practice; unit tests run on simulated data without touching real traffic.

## 26. Debugging Five Common Failure Categories

| Symptom | Common cause | Check |
| --- | --- | --- |
| Rule missing from Status → Rules | `rule_files` not declared, path not mounted, reload/load failed | Config, logs, `promtool check config` |
| Expression browser shows value, yet alert inactive | Different eval timestamp/labels, `expr` uses `bool`, or bad filter | Run exact `expr` at the same timestamp |
| Alert stuck PENDING | Condition drops between cycles, labels change, long `for`, scrape gaps | `ALERTS{alertstate="pending"}`, input timeline |
| Too many alert instances | Missing aggregation, kept `route/status/instance`, or high cardinality | `count by(...)`, output labels |
| Alert firing, yet no page | Alertmanager route, silence, inhibition, receiver/network | AM UI, config, logs |
| Empty `instance` in annotation | `sum by(service)` removed `instance` | Check `expr` output labels |
| `severity` label keeps flipping | Templated on `$value` | Stabilize labels, move value to annotation |
| Target vanishes yet `up==0` doesn't fire | Absent `up` is not 0 | Add `absent(up{...})` / replica inventory |
| Error ratio NaN/empty | Zero denominator, absent numerator, missing samples | Check good/bad counts, traffic, health |
| Alert resolves prematurely after data gap | Unsuitable `for`/`keep_firing_for` and data coverage | Check staleness, missing-data alerts |
| Rule query slow / missed evaluations | High cardinality / heavy query window | Query profiling, group metrics, recordings |
| Template error | Missing variable, Go template syntax error, expensive subquery | `promtool test rules`, logs |

### Sequential Diagnostic Checklist

**Step 1:** Check that the rules file loaded and evaluations have no errors.

**Step 2:** Copy **`expr` verbatim** into Prometheus Table at the same evaluation time to see which series remain.

**Step 3:** Inspect actual output labels; cross-check against `$labels` in annotations and PromQL `on/by`.

**Step 4:** Use `ALERTS{alertname="..."}` to separate pending/firing against the `for` timeline.

**Step 5:** Check `up`, missing targets, missing metrics, scrape duration, and remote-write lag if the expression is empty.

**Step 6:** If the alert is firing yet no notification arrives, move to Alertmanager UI/routes/silences—do not randomly tweak `expr` thresholds.

**Step 7:** Write a regression test in `promtool test rules` for the issue encountered before rolling out the fix.

## 27. Multi-Level Reference Config with Separate No-Data Handling

Example file illustrating different layers:

```yaml
groups:
  - name: api-critical-health
    interval: 30s
    labels:
      environment: prod
      team: platform
    rules:
      # When target still exists but scrape fails.
      - alert: ApiTargetScrapeFailed
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: page
        annotations:
          summary: "Scrape fail: {{ $labels.instance }}"
          description: "Check network, TLS, auth, port, and exporter."

      # When the entire job disappears from the instant selector.
      - alert: ApiJobNoTargets
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: page
        annotations:
          summary: "No targets remaining for job api"

      # Target is UP yet required Counter is missing.
      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Missing Counter on {{ $labels.instance }}"

  - name: api-quality
    interval: 1m
    labels:
      environment: prod
      team: api
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{job="api",status=~"5.."}[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{job="api"}[5m])
            )
          ) > 0.05
        for: 10m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "5xx ratio > 5%: {{ $labels.service }}"
          description: "Currently measured ratio: {{ $value }}."
          runbook_url: "https://runbooks.example.org/api/5xx"
```

**This configuration is an academic template, not a drop-in file**: it assumes `api_requests_total`, `http_requests_total`, and specific labels exist, alongside matching Alertmanager and runbooks. Every alert must be validated against your project's actual metric contract.

### Four Takeaways from This Configuration

1. A **ScrapeDown** alert does not handle targets **lost from discovery**.
2. An **ErrorRatio** alert can be empty when data is absent; separate **MetricMissing/JobNoTargets** alerts are needed.
3. `labels` define severity, owner, and identity; `annotations` explain.
4. `for` and `keep_firing_for` control Prometheus state transitions; Alertmanager is the routing/notifying layer afterward.

## 28. Practice Exercises with Answers

### Exercise 1 — Identifying Fields

**Prompt:** In `groups[].rules[]`, which fields specify the alert name, condition expression, wait duration, routing labels, and descriptions?

**Answer:** `alert`, `expr`, `for`, `labels`, `annotations` in order. Group `name` is the group name, not the alert name.

### Exercise 2 — One Rule, Three Targets Down

**Prompt:** `up{job="api"} == 0` returns three label sets with different `instance` labels.

**Answer:** Prometheus can create **three alert instances** sharing `alertname` but differing in `instance`, assuming no other label overrides collide their identities.

### Exercise 3 — Can `bool` Be Used for a Down Alert?

**Prompt:** A rule uses `expr: up == bool 0`, with many healthy targets.

**Answer:** Unsuitable. `== bool 0` still **returns elements for healthy targets** with value 0; the alert engine sees present elements and can treat the condition as active. Use `up == 0` without `bool`.

### Exercise 4 — State with `for: 3m`

**Prompt:** Group evaluates every 30 seconds. Condition appears at 10:00:00 and keeps returning the same label set through 10:03:00.

**Answer:** Pending from 10:00:00, eligible to fire at the 10:03:00 cycle. If the label set is lost at 10:02:30, Pending resets and will not fire at 10:03 from the original start time.

### Exercise 5 — Omitting `for`

**Answer:** Defaults to `for=0s`. The first element in `expr` can produce a firing alert on the first evaluation cycle, without waiting three minutes in Pending.

### Exercise 6 — What Does `keep_firing_for` Hold?

**Prompt:** Alert is FIRING, then the condition clears; `keep_firing_for: 2m` is set.

**Answer:** Prometheus keeps the alert **FIRING for up to roughly two minutes after the condition last held**; it does not make a new Pending alert fire on its own. It does not fix prolonged telemetry loss.

### Exercise 7 — Instance Name Empty in Annotations

**Prompt:** `expr: sum by(service)(rate(...)) > 10`, annotation `{{ $labels.instance }}` is empty.

**Answer:** `sum by(service)` dropped the `instance` label. Use `$labels.service` or link to a per-instance view; if per-instance alerting is desired, change the aggregation.

### Exercise 8 — Changing Severity by Value

**Prompt:** `severity: "{{ $value }}"` changes every 30 seconds.

**Answer:** This is an **unstable label**, changing alert identity/routing and potentially causing flapping. Move the value to an annotation, keep severity static, or create separate rules with fixed thresholds.

### Exercise 9 — Why Doesn't `up==0` Catch a Disappeared Job?

**Answer:** When targets leave discovery, `up` may **no longer have series**; the comparison produces no 0 element. Use `absent(up{job="api"})` for the whole job and inventory/desired replica count when tracking individual targets.

### Exercise 10 — Error Ratio 8%, Rule Threshold 5%

**Prompt:** `expr: ratio > 0.05`, sample ratio is 0.08. What is `$value`?

**Answer:** **0.08**, because comparison without `bool` filters while preserving the original ratio value rather than converting it to 1.

### Exercise 11 — Firing Yet No Notification

**Answer:** Check whether Prometheus is sending alerts to Alertmanager, then check routes, silences, inhibition, `group_wait`, and receiver credentials/network. Do not lower `for` or alter `expr` just to "trigger a notification."

### Exercise 12 — Setting `instance` to a Constant for Every Alert

**Prompt:** Rule `up == 0` has `labels: {instance: api}`.

**Answer:** Overriding source `instance` can cause multiple alert instances to collide on the same label set, losing target distinction and breaking routing/dedup. Never overwrite a source identifying label to fabricate "one summary alert"; to aggregate, write PromQL at the intended group level.

### Exercise 13 — Distinguishing `interval` and `for`

**Answer:** `interval` is the **group evaluation cadence**; `for` is **how long a label set must remain active** before firing. Neither is measured in scrape counts.

### Exercise 14 — Which Timestamps Should a Unit Test Check?

**Prompt:** Rule has `for: 2m`, `expr` starts returning the label set at t=0 and holds until t=3m.

**Answer:** Test a **pending** point (e.g., t=1m, `exp_alerts: []` since unit tests only check FIRING), a **firing** point (t=3m), and a point after the condition clears to verify resolution.

### Exercise 15 — `labels` or `annotations` for Runbooks?

**Answer:** `runbook_url` typically belongs in **annotations**, because it assists responders rather than acting as an identity/routing key. Even though annotations can change, keep the URL safe and accurate.

## 29. Pre-Deployment Checklist for Alerting Rules

1. Is the rule inside `groups[].rules[]` with a unique group name in the file?
2. Did you use `alert` for alerting without mixing in `record`?
3. Does `expr` return a **properly filtered instant vector**, without accidental `bool`?
4. Have you inspected actual **label sets and values** in Prometheus Table?
5. For per-service alerts, does `sum by(cluster,service)` strip per-instance labels intentionally?
6. For per-instance alerts, are `instance`/`pod` preserved enough to identify the source?
7. Do Counters apply `rate()` **before aggregating** and have enough samples in range?
8. Is there a policy for zero/NaN denominators rather than silently assuming 0% errors?
9. Do `up=0`, absent targets, and absent metrics have appropriate dedicated alerts?
10. Does `for` fit `evaluation_interval`, acceptable detection lag, and metric noise?
11. Does `keep_firing_for` curb flapping without hiding telemetry outages or holding pages too long?
12. Are labels **stable across evaluation cycles**, free of `$value` or changing timestamps?
13. Are severity/owner/environment/cluster labels consistent with Alertmanager routes?
14. Do rule-level labels accidentally override source `service`/`instance`?
15. Do annotations include a short summary, a description with condition/threshold, and a runbook?
16. Do all `{{ $labels.* }}` actually exist in **`expr` output** after aggregation?
17. Is `$value` documented with the right unit: ratio, seconds, bytes, percent, or requests/s?
18. Are labels/annotations free of tokens, secrets, PII, or raw request identifiers?
19. Are `rule_files` mounted at the exact path **on the Prometheus side**?
20. Have you run `promtool check rules` and `promtool check config` with the right version?
21. Have you run `promtool test rules` for Pending/Firing/Resolved and template expansion?
22. Have you checked rule group `interval`, missed evaluations, `limit`, and `query_offset`?
23. Have you verified the alert appears in **Status → Rules/Alerts** and `ALERTS`?
24. Have you tested Alertmanager routes/silences/inhibition/receivers in an authorized environment?
25. Do you have independent monitoring for Prometheus and Alertmanager disconnects/downtime?
26. Are there an owner, escalation policy, and after-hours handling rules?
27. If a new alert turns noisy, is there a rollback plan and feedback/tuning loop?
28. Do reports distinguish "alert firing" from "notification sent/received"?

**Summary:** An alerting rule in Prometheus is more than a threshold. `alert` names the alert class; `expr` selects **violating label sets**; `for` sets the wait before **FIRING**; `keep_firing_for` holds firing state briefly after clearing; `labels` define identity/routing; and `annotations` supply response context. Designing rules properly requires understanding PromQL vector semantics, lookback/staleness, output labels, evaluation schedules, and the relationship with Alertmanager. Validating both **syntax and Pending/Firing/Resolved behavior** is mandatory before letting a rule page on-call engineers.

### Official References

- [Prometheus – Alerting rules: alert, expr, for, keep_firing_for, labels, annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Defining recording rules and rule group schema](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus – Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/)
- [Prometheus – Querying basics: instant vectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Operators: bool, vector matching, aggregations](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus – Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus – promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
