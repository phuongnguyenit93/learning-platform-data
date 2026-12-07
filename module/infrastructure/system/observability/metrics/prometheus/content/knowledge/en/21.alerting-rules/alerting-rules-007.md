# Writing Annotations Using Label Data or Expression Values

## Lesson Objectives

In the **Alerting Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, the PromQL expression determines **when** something is wrong; **annotations** explain **where the issue is, what value was observed, what to inspect, and which runbook to open**. An alert with a precise condition that merely states "High CPU" rarely gives an on-call engineer enough to act. Worse, if an annotation references the wrong label or formats the wrong unit, it can send operations investigating the wrong entity.

This lesson focuses on **Go templates in the `annotations` field of Prometheus alerting rules**, distinct from Alertmanager notification template contexts. You will use `$labels`, `$value`, `$externalLabels`, and `$externalURL`; format numbers; design summaries, descriptions, and runbooks; verify labels after aggregation; and write unit tests asserting that annotations render accurately.

After this lesson, you will be able to:

1. Distinguish the `expr` expression, `labels` used for identity/routing, and `annotations` used for response context.
2. Write `{{ $labels.instance }}`, `{{ index $labels "job" }}`, `{{ $value }}`, and `{{ $externalLabels.cluster }}` from the right sources.
3. Understand that `$labels` comes from the **alert instance at evaluation time**; labels dropped by `sum by(...)` do not survive in annotations.
4. Understand that `$value` is the **output value of `expr`**, not automatically the threshold or raw metric.
5. Apply `printf`, `humanize`, `humanize1024`, `humanizeDuration`, and `humanizePercentage` with matching units, avoiding ratio 0–1 vs. percent 0–100 and seconds vs. milliseconds mix-ups.
6. Author realistic annotations for target down, CPU, disk, HTTP 5xx, latency histograms, absent metrics, and deployments.
7. Separate Prometheus alert rule templates from Alertmanager notification templates without mixing syntax between the two systems.
8. Recognize the risk of mutating alert identity when dynamic values are placed in `labels` instead of `annotations`.
9. Test using `promtool check rules`, `promtool test rules`, and `exp_annotations`, including pending/firing examples.
10. Read zero/No data, `bool`, template errors, security requirements, and the cost of auxiliary template queries accurately.

**Scope:** This is a standalone knowledge lesson supporting Prometheus operations from scraping/discovery through alerting. Example metrics, labels, URLs, and thresholds are hypothetical learning data and must be verified on real systems before production use.

## 1. Where Do Annotations Sit in the Alerting Pipeline?

An alerting rule contains a name, PromQL expression, wait duration, labels, and annotations:

```yaml
groups:
  - name: target-health
    interval: 30s
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="node"} == 0
        for: 5m
        labels:
          severity: warning
          team: infrastructure
        annotations:
          summary: 'Failed to scrape {{ $labels.instance }}'
          description: 'Job {{ $labels.job }} has up=0 for at least 5 minutes.'
          runbook_url: 'https://runbooks.example.org/prometheus/target-down'
```

This is a **rule group YAML** file that Prometheus loads via `rule_files`; it is not a complete `prometheus.yml` file.

```mermaid
flowchart LR
    M["PromQL expr<br/>instant vector"] --> E["Rule evaluation"]
    E --> L["labels: identity, routing"]
    E --> A["annotations: context, action"]
    L --> AM["Alertmanager"]
    A --> AM
    AM --> N["Notification to on-call team"]
    N --> R["Dashboard, logs, runbook"]
```

In Prometheus, each instant vector element returned by the expression at evaluation time can create an **alert instance**, identified by its labels. If the rule sets `for`, the alert can stay **pending** before **firing**; Alertmanager handles notifications, grouping, routing, silencing, and throttling afterward.

### 1.1. `expr` Defines Condition and Value

```promql
up{job="node"} == 0
```

Suppose:

```text
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 0
```

Comparing `== 0` **without `bool`** filters down to `node-b` and retains **its original sample value of 0**:

```text
up{job="node",instance="node-b:9100"} 0
```

For this alert, `$value` is **0**. It is **neither how many minutes the target has been DOWN** nor the count of DOWN targets; the 5-minute wait comes from `for: 5m`.

### 1.2. `labels` Identifies and Routes

```yaml
labels:
  severity: warning
  team: infrastructure
```

Labels from the expression such as `job` and `instance` combine with rule labels to form alert identity. Alertmanager uses labels like `severity` or `team` to route to the proper receiver. Adding or overriding labels in a rule alters the alert's label set; do not abuse labels solely to attach explanatory text.

**Do not do this:**

```yaml
labels:
  current_value: '{{ $value }}'
```

If `$value` fluctuates continuously, alert identity keeps changing, causing pending resets, fragmentation, and broken deduplication. Dynamic values belong in `annotations`.

### 1.3. `annotations` Gives Responders Actionable Context

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} cannot be scraped'
  description: 'Check DNS, network, exporter, authentication, and relabeling.'
  runbook_url: 'https://runbooks.example.org/prometheus/target-down'
```

`summary` is brief; `description` explains units, scope, thresholds, and initial checks; `runbook_url` points to the standard remediation guide. Annotations are never used for routing instead of `labels` and do not introduce new labels for PromQL calculations.

**Rule of thumb:** An annotation can change its rendered `$value` text across evaluations without creating a new alert identity, provided labels remain unchanged.

## 2. Variables Available in Prometheus Alert Rule Templates

Prometheus uses Go's **text/template** engine for `labels` and `annotations` values. Per the template reference documentation:

| Variable | Source | Meaning |
| --- | --- | --- |
| `$labels` | Alert instance labels after expression returns vector elements | `job`, `instance`, `cluster`, `service`, etc., if present |
| `$value` | Sample value of the alert expression | Float ratio, Counter rate, duration, etc., depending on expression |
| `$externalLabels` | `global.external_labels` configured on Prometheus | Cluster/region/replica if declared |
| `$externalURL` | External URL of Prometheus | Link back to Prometheus if configured on the server |

Corresponding fields can also be accessed via `.Labels`, `.Value`, `.ExternalLabels`, and `.ExternalURL` inside alert field templates; `$labels`/`$value` are more readable in most cases.

### 2.1. Injecting Labels Into `summary`

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} is unresponsive'
  description: 'Job {{ $labels.job }} has failing scrape status.'
```

With label set `{job="node",instance="node-b:9100"}`, illustrative output:

```text
summary: Target node-b:9100 is unresponsive
description: Job node has failing scrape status.
```

The text is only accurate if both `job` and `instance` actually exist on the **alert instance**. Never assume every metric automatically includes `service` or `namespace`.

### 2.2. Using `index` When Label Names Are Awkward

```yaml
annotations:
  summary: 'Target {{ index $labels "instance" }} of job {{ index $labels "job" }}'
```

`index` looks up a key in the map, handy when label names do not fit dot syntax. Avoid assuming standard names exist when the source actually emits `pod`, `kubernetes_pod_name`, or `exported_instance`.

### 2.3. `$externalLabels` Differs From `$labels`

Suppose Prometheus config includes:

```yaml
global:
  external_labels:
    cluster: prod-a
    region: ap-southeast-1
```

Annotations can use:

```yaml
annotations:
  summary: 'Incident on cluster {{ $externalLabels.cluster }}'
  description: 'Region {{ $externalLabels.region }}, target {{ $labels.instance }}.'
```

`$externalLabels.cluster` comes from global server configuration, **not** source metric labels. If external labels are missing or you run multiple HA Prometheus replicas/tenants, behavior may differ from expectations; inspect config and the final label set arriving at Alertmanager.

Never assume `$labels.cluster` and `$externalLabels.cluster` are always identical. Group-by and relabeling rules can strip metric labels while server external labels remain available in templates.

### 2.4. `$value` Is the Output of the Whole Expression

Example:

```yaml
- alert: CheckoutHigh5xxRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{service="checkout",status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    ) > 0.05
  for: 5m
  annotations:
    summary: 'High 5xx errors on {{ $labels.service }}'
    description: 'Error ratio {{ $value | humanizePercentage }} (5 minutes).'
```

If the expression evaluates to ratio `0.073`, `$value` is **0.073**, not the `0.05` threshold. Comparison `> 0.05` without `bool` retains the qualifying element's original sample value.

`humanizePercentage` expects a **0–1 ratio**; never multiply by 100 in the expression and then pass it to this formatter.

### 2.5. Labels Dropped by Aggregation Do Not Reappear

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 100
```

Example result:

```text
{cluster="prod-a",service="checkout"} 145.7
```

`$labels.service` and `$labels.cluster` exist; `$labels.instance`, `$labels.route`, and `$labels.status` were stripped by `sum by(...)`. An annotation saying "Instance {{ $labels.instance }} failing" will render empty—no template trick can recover dropped labels.

**If you want per-instance alerts**, change PromQL to `sum by(cluster,service,instance)(...)` if operationally justified, accepting more alert instances. **If you want per-service alerts**, keep the query and phrase the notification at service scope.

## 3. Go Template and YAML Syntax: Two Layers to Check

YAML stores **strings**, while Go templates render `{{ ... }}` blocks inside those strings at rule evaluation time.

### 3.1. Single-Quoted Strings and Block Scalars

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} failed'
  description: |
    Job: {{ $labels.job }}
    Target: {{ $labels.instance }}
    Expression value: {{ $value }}
    Check exporter logs, DNS, and scrape config.
```

`|` preserves line breaks in descriptions, whereas `>-` folds newlines into spaces:

```yaml
annotations:
  description: >-
    Service {{ $labels.service }} has elevated error rate.
    Check logs and recent deployments.
```

For templates containing quoted format strings like `"%.2f"`, wrap the YAML value in single quotes to avoid escaping internal quotes:

```yaml
annotations:
  description: 'Rate: {{ printf "%.2f" $value }} requests/s.'
```

### 3.2. You Must Use Double Braces

```text
{{ $labels.instance }}
{{ $value }}
{{ printf "%.2f" $value }}
```

Do not write `$labels.instance` as bare text or with single braces `{ ... }`. When using Helm/Terraform/CUE to generate rule YAML, ensure the **outer templating tool** does not consume Prometheus's `{{ ... }}`. Escaping syntax varies by tool and chart; do not copy one Helm snippet blindly across projects.

### 3.3. Pipelines and Formatting Inside Templates

```text
{{ $value | humanizePercentage }}
{{ printf "%.2f" $value }}
{{ index $labels "instance" }}
```

`|` pipes the left-hand value as the final argument to the function on the right. Template conditionals `if`, `else`, `with`, and `range` follow Go template rules; watch types and empty cases.

Example annotation with an optional label:

```yaml
annotations:
  description: >-
    {{ with $labels.namespace }}Namespace: {{ . }}.{{ else }}
    No namespace label on alert.{{ end }}
```

This is purely a **text fallback**; it never injects `namespace` into the PromQL expression or alters identity labels.

### 3.4. When to Use Conditional Logic?

```yaml
annotations:
  description: >-
    {{ if gt $value 0.9 }}Observed level is very high.{{ else }}
    Observed level requires investigation.{{ end }}
    Value: {{ printf "%.3f" $value }}.
```

`gt $value 0.9` only makes sense if `$value` shares the 0.9 scale (e.g., 0–1 ratio). If the expression already outputs 0–100%, that condition is nearly always true. More importantly, **annotation logic never controls firing**; `expr` does.

## 4. Formatting Numbers and Units in Annotations

Never turn a meaningful PromQL value into an alert message with the wrong unit.

### 4.1. `printf` for Explicit Precision

```yaml
annotations:
  summary: 'CPU threshold exceeded on {{ $labels.instance }}'
  description: 'CPU usage {{ printf "%.2f" $value }} cores (5m average).'
```

With:

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m]) > 0.8
```

`$value=0.92341` renders as roughly **0.92 CPU cores**. It is **not** 0.92% of host CPU. `printf "%.0f"` can round a small ratio down to 0, so pick precision appropriate for your threshold and unit.

### 4.2. `humanizePercentage` Is for 0–1 Ratios

```yaml
annotations:
  description: 'Error ratio {{ $value | humanizePercentage }} exceeds 5% threshold.'
```

Use when `$value=0.065` represents a 6.5% ratio. **Do not** apply it to `6.5` that PromQL already multiplied by 100, because the formatter will treat it as a ratio and display an inflated result.

If the expression returns a 0–100 scale:

```yaml
annotations:
  description: 'Error rate {{ printf "%.1f" $value }}%.'
```

### 4.3. `humanizeDuration` Is for Seconds

```yaml
annotations:
  description: 'Current p95 is {{ $value | humanizeDuration }} over a 5m window.'
```

Matches:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.5
```

`$value` is float **seconds**. If the expression already multiplied by 1000 into milliseconds, use `printf "%.0f" $value` with `"ms"` rather than a seconds-based duration formatter.

### 4.4. `humanize` and `humanize1024` for Magnitudes

```yaml
annotations:
  description: 'Current capacity {{ $value | humanize1024 }}B.'
```

`humanize1024` uses powers of 1024, usually fitting binary bytes; `humanize` uses powers of 1000. Neither function **inspects metric type**: if `expr` already divided by `/1024^3` to return GiB, applying the formatter and appending `B` prints wrong units.

`humanizeTimestamp` is for Unix timestamp seconds, not **ages in seconds**. For `time() - last_success_timestamp_seconds`, `$value` is a duration; use `humanizeDuration`.

### 4.5. Formatter Decision Table

| `expr` unit | How to format | Mistake to avoid |
| --- | --- | --- |
| Ratio 0–1 | `{{ $value | humanizePercentage }}` | Multiplying by 100 twice |
| Percentage 0–100 | `{{ printf "%.1f" $value }}%` | Calling `humanizePercentage` |
| Seconds | `{{ $value | humanizeDuration }}` | Passing milliseconds as input |
| Bytes | `{{ $value | humanize1024 }}B` | Passing pre-converted GiB |
| Requests/s | `{{ printf "%.2f" $value }} req/s` | Calling it total requests in window |
| CPU cores | `{{ printf "%.2f" $value }} cores` | Calling it host % without denominator |
| Target count | `{{ printf "%.0f" $value }} targets` | Mistaking one `up=0` sample for DOWN count |
| UNIX timestamp seconds | `{{ $value | humanizeTimestamp }}` | Applying to durations/ratios |

Prometheus notes that `humanize*` formatting can change across versions; when unit tests match exact strings, `printf` is usually more predictable.

## 5. Check Labels After Aggregation Before Writing Annotations

Annotations only see **labels of the result elements** returned by `expr`. PromQL can alter label sets substantially before an alert is created.

### 5.1. `sum by(...)` Keeps Listed Labels

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 120
```

Suppose inputs have `cluster`, `service`, `instance`, `route`, `status`. Aggregated result by cluster/service:

```text
{cluster="prod-a",service="checkout"} 145.7
```

Properly scoped message:

```yaml
annotations:
  summary: 'High checkout traffic on cluster {{ $labels.cluster }}'
  description: 'Service {{ $labels.service }} is at {{ printf "%.1f" $value }} req/s.'
```

Mis-scoped message:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} has high traffic'
```

Because `instance` **was aggregated away**. If you truly want per-instance alerts, switch to `sum by(cluster,service,instance)` as needed. If the goal is service-level, do not try to "recover" `instance` via templates.

### 5.2. `sum without(...)` Can Cause the Opposite Surprise

```promql
sum without (pod) (
  rate(http_requests_total[5m])
) > 100
```

Drops only `pod`; `route`, `status`, `method`, `instance`, and any other labels still split groups. Never assume `without(pod)` equals `by(service)`. When writing annotations, inspect **all labelsets** post-aggregation in the raw PromQL Table.

### 5.3. Vector Matching Does Not Automatically Copy RHS Labels Into LHS

```promql
(
  rate(http_requests_total{job="checkout"}[5m]) > 10
)
and on(job, instance)
(
  up{job="checkout"} == 1
)
```

`and` is a set operator returning LHS series with an RHS match; it does not carry labels from RHS into the result. If RHS has `team` while LHS lacks it, `$labels.team` in annotations **will not appear automatically** just from `and`.

To enrich labels, use metadata metrics with appropriate arithmetic/comparison vector matching and verify uniqueness; never expect set operators to join labels.

### 5.4. Source Labels Change Due to Discovery/Relabeling

`up` might carry `job`, `instance`, `cluster`, and `namespace` added by relabeling. Elsewhere, labels might be `kubernetes_namespace` or `exported_instance`. An annotation can render blank if the label name mismatches even though the expression fires.

Verification workflow:

```promql
up{job="checkout"}

count by (job,instance,cluster,namespace) (up{job="checkout"})
```

Read **Table** results at the same evaluation time. If your alert uses other aggregations, run **`expr` verbatim before comparison** to inspect exact output labels. Never guess labels from raw source metrics after `sum by`.

### 5.5. Rule-Added Alert Labels Affect Identity

```yaml
labels:
  severity: warning
  team: checkout
annotations:
  summary: 'Service {{ $labels.service }} has errors'
```

`severity` and `team` drive routing and grouping; they do not turn underlying metric series into new series with those labels. Avoid dynamic labels like `observed_value` or current timestamps just to add "context." Annotations can vary per evaluation while preserving stable identity.

## 6. Complete Alert Examples with Helpful Annotations

The rules below are **learning templates** using hypothetical metrics and labels. Confirm those metrics exist and load rules only after checking with `promtool`.

### 6.1. Target Scrape Failure

```yaml
groups:
  - name: exporter-scrape
    interval: 30s
    rules:
      - alert: ExporterScrapeFailed
        expr: up{job="node-exporter"} == 0
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Exporter cannot be scraped: {{ $labels.instance }}'
          description: >-
            Prometheus job {{ $labels.job }}, target {{ $labels.instance }}
            has up={{ printf "%.0f" $value }} continuously for at least 5 minutes.
            Check DNS, network, exporter port, HTTP/TLS, and scrape target.
          runbook_url: 'https://runbooks.example.org/prometheus/exporter-down'
```

**Annotation data:** `$labels.instance` is target identity, `$labels.job` is job; `$value` is 0 because `up==0` retains sample 0. To know "how many minutes DOWN," rely on alert `for`/history; `$value` does not carry duration.

**Limitation:** If a target is deleted from service discovery, it may lose `up` completely and `up==0` **will not trigger** for that target. You need a separate missing-inventory alert.

### 6.2. Loss of All Targets for a Job

```yaml
groups:
  - name: mandatory-targets
    rules:
      - alert: CheckoutTargetsAbsent
        expr: absent(up{job="checkout"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'No remaining targets for job checkout'
          description: >-
            Prometheus has not seen up{job="checkout"} for at least 2 minutes.
            Check service discovery, relabeling, scrape config,
            and expected endpoints.
          runbook_url: 'https://runbooks.example.org/prometheus/target-absent'
```

When `absent(...)` outputs an element, `$value` is usually 1—meaning **missing series**, not 1 target. Labels may be inferred from exact equality matchers in some expressions; **never assume `instance` exists** when a job has no targets. Therefore a job-level static summary is safer than `$labels.instance`.

### 6.3. High Process CPU

```yaml
groups:
  - name: cpu-pressure
    rules:
      - alert: CheckoutProcessHighCPU
        expr: |
          rate(
            process_cpu_seconds_total{job="checkout"}[5m]
          ) > 1.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: 'High CPU on {{ $labels.instance }}'
          description: >-
            Process {{ $labels.instance }} of job {{ $labels.job }}
            is using {{ printf "%.2f" $value }} CPU cores on average over 5 minutes,
            above >1.5 cores threshold. Check CPU quota, thread count, and workload.
          runbook_url: 'https://runbooks.example.org/runtime/process-cpu'
```

Because `process_cpu_seconds_total` is a Counter, `rate(...[5m])` has unit **CPU-seconds/second**, roughly equivalent to CPU cores consumed by the process. Values can exceed 1 on multi-threaded processes; **never append `%`** without normalizing by cores/quota.

### 6.4. Low Available Disk

```yaml
groups:
  - name: filesystem-capacity
    rules:
      - alert: NodeFilesystemAvailableLow
        expr: |
          100 * (
            node_filesystem_avail_bytes{
              job="node-exporter",
              fstype!~"tmpfs|overlay"
            }
            /
            node_filesystem_size_bytes{
              job="node-exporter",
              fstype!~"tmpfs|overlay"
            }
          ) < 10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'Disk nearly full: {{ $labels.instance }} / {{ $labels.mountpoint }}'
          description: >-
            Filesystem {{ $labels.device }} at {{ $labels.mountpoint }}
            has {{ printf "%.1f" $value }}% space available
            for non-root (<10% threshold, held 15 minutes).
            Check df, inode usage, reserved blocks, and mount.
          runbook_url: 'https://runbooks.example.org/linux/disk-available'
```

**Checks:**
- `$value` is already **0–100%**, so format with `printf` plus `%`, **not** `humanizePercentage`.
- `node_filesystem_avail_bytes` differs from `free_bytes` due to reserved blocks; do not call this "used bytes" without checking semantics.
- The alert can spawn multiple instances per device/mountpoint; `instance`/`mountpoint` must actually survive in output, and mounts shouldn't be duplicate container overlays.
- If filesystem size is zero or source loses samples, completeness needs separate checks.

### 6.5. Elevated HTTP 5xx Ratio Per Service

```yaml
groups:
  - name: http-sli
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{
                service="checkout",status=~"5.."
              }[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{
                service="checkout"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: warning
          owner: checkout
        annotations:
          summary: 'High 5xx on {{ $labels.service }} / {{ $labels.cluster }}'
          description: >-
            5xx ratio {{ $value | humanizePercentage }}
            over 5-minute window, threshold 5%.
            Check denominator traffic, logs, deployments, and downstream.
          runbook_url: 'https://runbooks.example.org/services/checkout/http-5xx'
          dashboard_url: 'https://grafana.example.org/d/checkout-sli'
```

**Crucial limitation:** If the Counter metric only creates series for HTTP status codes **that have occurred**, having zero 5xx errors leaves the **numerator empty**, rather than generating a 0 ratio sample. Never claim "no alert means 0% errors" when targets or denominator series could also be missing.

**Granularity:** Since `sum by(cluster,service)` removed `instance`/`route`, annotations cannot state "instance X is failing"; they report at service level and direct responders to logs/dashboards.

### 6.6. HTTP Latency p95 via Classic Histogram

```yaml
groups:
  - name: checkout-latency
    rules:
      - alert: CheckoutP95LatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, route, le) (
              rate(
                http_request_duration_seconds_bucket{
                  service="checkout"
                }[5m]
              )
            )
          ) > 0.75
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: 'High p95 latency: {{ $labels.service }} {{ $labels.route }}'
          description: >-
            Current p95 is {{ $value | humanizeDuration }}
            (estimated from classic histogram, 5m window),
            exceeding 0.75 seconds continuously for 10 minutes.
            Check traces, load, downstream errors, and bucket coverage.
          runbook_url: 'https://runbooks.example.org/services/checkout/latency'
```

The formula preserves `le` when summing bucket rates so `histogram_quantile` receives valid classic histogram buckets; output retains `service` and `route` without `le`. `$value` is in **seconds**. Never claim "a specific request took $value," since p95 is a **quantile estimate**, not one trace's duration.

For native histograms, use the native histogram metric directly without copying classic `_bucket` and `le`.

### 6.7. Backup Overdue

```yaml
groups:
  - name: backup-freshness
    rules:
      - alert: CheckoutBackupStale
        expr: |
          time() - backup_last_success_timestamp_seconds{
            service="checkout"
          } > 3600
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Checkout backup overdue on {{ $labels.instance }}'
          description: >-
            {{ $value | humanizeDuration }} elapsed
            since last successful backup (1 hour threshold).
            Check scheduler, storage backend, and backup job logs.
          runbook_url: 'https://runbooks.example.org/backup/stale'
```

`$value` is the **age in seconds since the last successful backup**, not the backup timestamp; hence `humanizeDuration` fits. However, if `backup_last_success_timestamp_seconds` **vanishes**, this alert produces no output. Monitor missing metrics/targets separately.

## 7. Separating Annotations From Labels and Alert Identity

### 7.1. What Changes Fingerprint/Identity

An alert instance is identified by its label set. Labels `alertname`, `severity`, `job`, `instance`, `cluster`, etc. affect identity and routing. Annotations like `summary` and `description` can change between evaluations without creating a new label set.

**Avoid:**

```yaml
- alert: HighCPU
  expr: rate(process_cpu_seconds_total[5m]) > 0.8
  labels:
    severity: warning
    cpu_level: '{{ printf "%.3f" $value }}'
```

Because `cpu_level` changes from 0.85 to 0.86 each query, it can create new alert identities, resetting `for` and breaking deduplication.

**Prefer:**

```yaml
- alert: HighCPU
  expr: rate(process_cpu_seconds_total[5m]) > 0.8
  labels:
    severity: warning
  annotations:
    current_cpu: '{{ printf "%.3f" $value }} cores'
```

### 7.2. Dynamic Severity Also Demands Extreme Care

Some people try writing:

```yaml
labels:
  severity: '{{ if gt $value 0.95 }}critical{{ else }}warning{{ end }}'
```

Templated label values are supported by Prometheus, yet **changing severity changes the alert's label set**. In practice, when separate warning/critical alerts are desired at different thresholds, it is far easier to manage **two explicit rules with clear `alertname`/thresholds/`for`**, paired with Alertmanager inhibition or dedup to avoid spam.

Never use conditional severity just to change notification color if it breaks identity across spikes.

### 7.3. Labels Are for Routing, Annotations Are for Content

| Data | Where it belongs | Why |
| --- | --- | --- |
| `severity="warning"` | Label | Routing and grouping |
| `team="checkout"` | Label | Owner / receiver routing |
| `service="checkout"` | Metric/rule label | Identity of affected component |
| Current CPU 0.93 cores | Annotation | Value changes per evaluation |
| Remediation instructions | Annotation | Human-readable guidance |
| Runbook URL | Annotation | Guide link |
| Random per-request/trace ID | Never as dynamic metric/alert label | Cardinality, churn, privacy |
| Current on-call person's name | On-call schedule / Alertmanager | Changes by rotation, not a metric sample |

### 7.4. Annotations Do Not Replace `expr`

An annotation saying "exceeds 90% threshold" while `expr` checks `>0.8` misleads on-call responders. Thresholds and scopes in text must match **actual code**, not stale docs.

Example:

```promql
100 * (1 - avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))) > 90
```

Here `$value` is already **0–100%**. Annotation:

```yaml
annotations:
  description: 'CPU busy {{ printf "%.1f" $value }}% (5m average), above 90%.'
```

Do not apply `humanizePercentage` since the value is already scaled 0–100.

## 8. Prometheus Alert Templates Differ From Alertmanager Notification Templates

A common mistake when migrating templates is using syntax from **one system inside the other**. Both use Go templates, yet their **data contexts differ**.

### 8.1. Prometheus Rules Process *One* Alert Instance

In a Prometheus rule file:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} failing, value {{ $value }}'
```

`$labels`/`$value` belong to the context of the **single alert instance being evaluated**. You do not loop over a notification list.

### 8.2. Alertmanager Templates Process Notification Groups

In an Alertmanager receiver (fragment example):

```yaml
receivers:
  - name: ops-email
    email_configs:
      - to: ops@example.org
        headers:
          subject: 'Alert: {{ .CommonLabels.alertname }}'
        text: |
          {{ range .Alerts }}
          {{ .Annotations.summary }}
          {{ .Annotations.description }}
          {{ end }}
```

This example is for **Alertmanager**: `.Alerts` is the list of grouped alerts, each carrying `.Labels`, `.Annotations`, `Status`, `StartsAt`, etc. `.CommonLabels` holds labels **shared across the entire group**. It does **not** mean "labels of one sample evaluated by a Prometheus rule."

Note that real receiver configs (email, Slack, webhook) differ in **supported fields and template types**; check the schema of your deployed Alertmanager/receiver version. The snippet illustrates context differences, not a full production email setup.

### 8.3. Context Comparison Table

| Need | Prometheus alert rule | Alertmanager notification |
| --- | --- | --- |
| Current target name | `{{ $labels.instance }}` | `{{ .Labels.instance }}` inside `range .Alerts` |
| Rendered summary text | Defined under `annotations.summary` | Read `{{ .Annotations.summary }}` |
| Group-wide common label | No notification group exists | `{{ .CommonLabels.service }}` |
| Notification firing/resolved state | Rule/alert context state | `{{ .Status }}` or `.Alerts.Firing` |
| Current PromQL value | `{{ $value }}` | Not present by default; embed value in annotation |
| Runbook link | Assign `runbook_url` | Read `.Annotations.runbook_url` per alert |
| List of alerts in a notification | Not handled in rule template | `{{ range .Alerts }}...{{ end }}` |

**Never copy** `{{ .CommonAnnotations.summary }}` into Prometheus `annotations.summary`, because that field belongs to Alertmanager post-grouping context. Conversely, never use `{{ $value }}` in an Alertmanager Slack template unless explicitly defined there.

### 8.4. Grouped Notifications Can Hide Per-Instance Labels

If Alertmanager groups 10 alerts into one notification by `service`, `.CommonLabels.instance` may be absent because each alert has a different instance. To list every target, loop over `.Alerts` and read `.Labels.instance` for **each alert**.

This parallels `sum by` in PromQL: when grouping/aggregating, track which labels remain common and which stay per-element.

### 8.5. Never Rely on Annotations for Routing

A `team` in annotations is purely for display:

```yaml
annotations:
  team: checkout
```

It **does not replace** the `team="checkout"` label matched by Alertmanager routes. To route by team, set a **stable label** under the rule's `labels` or attach it from metrics/discovery by design.

## 9. Zero, No Data, `bool`, Staleness, and Expected Values

### 9.1. `bool` Comparisons Can Turn Every Target Into an Active Alert

```promql
up == bool 0
```

Produces 1 for DOWN targets and 0 for UP targets, while **retaining all elements**. An alerting rule triggers on **vector element presence**, not whether sample values are non-zero. Thus using `expr: up == bool 0` directly creates alert instances even for UP targets (value 0).

**Right:**

```promql
up == 0
```

Omitting `bool` filters out UP targets; remaining elements carry value 0. Annotation `{{ $value }}` will display 0, which is fine because it is **an element that passed the filter**.

### 9.2. If Metrics Disappear, Annotations Have Nothing to Render

When an expression returns empty, Prometheus **creates no alert instance** from that expression. Annotations never "pull stale labels from old scrapes to render anyway." For instance:

```promql
rate(http_requests_total{job="checkout"}[5m]) > 100
```

can be empty because the Counter stopped emitting, only one sample arrived, the selector is wrong, or data went stale. "Not firing" here does not prove traffic is low.

Maintain a separate rule monitoring mandatory data presence:

```promql
absent(up{job="checkout"})
```

and compare against inventory if detecting loss of **some** targets while others remain.

### 9.3. `$value` Can Be 0, NaN, or Inf Across Expressions

Examples:

```promql
up == 0

100 * (1 - node_filesystem_avail_bytes / node_filesystem_size_bytes) > 90

sum(rate(http_requests_total[5m]))
/
sum(rate(http_requests_total[5m]))
```

In the first expression, alert sample value is **0** when a target is down. In the second, sample value is **percentage 0–100**. In the third, if the denominator is 0, output can be `NaN`; if inputs are empty, it returns no elements.

Never render "0%" for missing data or zero denominators. Define explicit data completeness policies and alert semantics.

### 9.4. Annotations Should State Facts, Not Guess Root Causes

Avoid:

```yaml
annotations:
  description: 'Database is dead causing p95 spike.'
```

when `expr` only measures HTTP p95. Prefer:

```yaml
annotations:
  description: 'p95 elevated; check downstream spans, database latency, traffic, and recent rollouts.'
```

Traces or logs can confirm root cause, yet annotations must not assert facts unproven by the PromQL expression.

### 9.5. Alert State and Displayed Value Are Not Identical

An alert with `for: 10m` stays **pending** from when the expression first held; `$value` updates on every evaluation and can fluctuate over those 10 minutes. Once firing, `$value` is **not necessarily** the initial value.

When signals fluctuate, `keep_firing_for` holds firing after the condition clears; that controls alert **state**, not sample interpolation. In descriptions, avoid claiming "measured at X for all 10 minutes" when the rule only requires `expr` to stay true across evaluations.

## 10. Auxiliary Queries in Templates: Possible, Yet Use Sparingly

Prometheus supports the `query` function inside alert field templates. It queries the Prometheus database for supplemental info, yet **cannot return range vectors directly** and adds evaluation overhead. Usually it is better to compute the needed value in `expr` and display `$value`.

### 10.1. Standard Cases Need No Auxiliary Query

For an alert:

```promql
sum by (cluster,service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 100
```

the alert value is already the request rate by service/cluster. Annotation:

```yaml
annotations:
  description: 'Currently at {{ printf "%.2f" $value }} req/s.'
```

is clear, fast, and uses the alert's own sample. No second `query` is needed to fetch the exact same number.

### 10.2. Using `query` Safely With Empty Checks

Minimal example:

```yaml
annotations:
  context: >-
    {{ with query "count(up{job='node-exporter'})" }}
    Currently {{ . | first | value | printf "%.0f" }} target series.
    {{ else }}
    Could not query target series count at evaluation time.
    {{ end }}
```

This is a template example: `query` returns a list of samples; `with` checks non-emptiness before `first`; `first` grabs one sample; `value` extracts its float value.

**Avoid using it as mandatory behavior in production alerts unnecessarily**, because:
- It fires an extra query per alert per evaluation, adding load when thousands of alerts fire.
- Queries can return empty due to bad selectors, missed scrapes, or stale metrics.
- `first` on an empty list without a guard causes render errors.
- Values fetched via auxiliary queries may mismatch the primary `expr`'s label set or question.
- Content can drift asynchronously if the secondary query and alert differ in timing/scope.

### 10.3. Dynamic Queries From Labels Carry Risks

You can combine `printf` and `query` to build expressions from `$labels.instance`, yet you must account for escaping, special characters in label values, and untrusted label inputs.

Never interpolate labels containing quotes, backslashes, or regex metacharacters directly into query strings assuming safe escaping. At high alert volumes, this also causes query fan-out. When extra diagnostic data is needed, it is usually better to:
- Preserve stable identity labels in the expression via clean metric/discovery design.
- Create a dedicated recording rule for shared metrics.
- Link to an Explore dashboard URL with encoded label filters rather than running secondary queries at evaluation time.

### 10.4. Template Functions and Stability

Prometheus documents functions including `first`, `label`, `value`, `sortByLabel`, `humanize*`, `title`, `toUpper`, `toLower`, `urlQueryEscape`, `graphLink`, and `tableLink`.

- `humanize*` aids quick reading, yet exact output strings are not guaranteed stable across Prometheus versions.
- `printf` via Go templates yields deterministic precision for testing.
- `graphLink`/`tableLink` return **paths** to the expression browser; for absolute URLs, prepend the right base URL and account for reverse-proxy path prefixes.
- Stick to functions documented for **alert field templates**; do not copy console-template-only functions.

## 11. Runbook URLs, Dashboard URLs, and Data Safety

Annotation links speed up triage, yet broken or secret-leaking URLs are worse than no links.

### 11.1. Static Runbook URLs Are Easy to Control

```yaml
annotations:
  runbook_url: 'https://runbooks.example.org/prometheus/target-down'
  dashboard_url: 'https://grafana.example.org/d/target-health'
```

These use **placeholder domains**; deploy real URLs with owners and proper access controls. Static URLs are generally safer than assembling paths dynamically from dozens of labels.

### 11.2. Links Parameterized by `instance` Must Encode Query Parameters

```yaml
annotations:
  dashboard_url: >-
    https://grafana.example.org/d/node-health?var-instance={{ $labels.instance | urlQueryEscape }}
```

`urlQueryEscape` encodes label values inside URL query parameters. Never embed `{{ $labels.instance }}` raw when values contain `:`, `/`, spaces, or special characters. Your Grafana dashboard must also define the matching `instance` variable name and scope.

If the dashboard also needs `cluster`/`job`, pass and encode each variable; never let an internal `instance` name collide across clusters and drop responders onto the wrong host.

### 11.3. Never Embed Secrets or Personal Data

Keep out of annotations:

- Tokens, API keys, passwords, bearer Authorization headers, session cookies.
- URLs containing secret query parameters or unnecessary raw user IDs.
- Request bodies, SQL payloads, user emails, or sensitive label values.
- Public links pointing directly to unauthenticated internal dashboards.

**Trace IDs** assist correlation, yet should be accessed through RBAC-protected tracing UIs rather than turning per-request IDs into dynamic metric labels.

When using `$externalURL`, verify it resolves through your reverse proxy/TLS cleanly; never assume recipients can open it from outside or that it handles auth safely.

### 11.4. Annotations Are Not the Source of Truth for Alert History

An annotation saying "DOWN for 5 minutes" based on `for: 5m` reflects the persistence check across rule evaluations. It does not record exact failed scrape timestamps or replace logs. Never write URLs or descriptions claiming "last failure at" from `$value` unless the expression actually computes a timestamp.

## 12. Validating with `promtool check rules` and `promtool test rules`

**Self-testing is essential in this lesson.** Valid YAML can still misrender `$labels`, print the wrong unit, or reference labels removed by aggregation.

### 12.1. Separating Rule Files and Test Files in the Lab

In an **isolated learning workspace** (outside this assigned Markdown module), learners can create two files: `alerts.yml` and `test.yml`. These snippets are **illustrative lab code**; they are not created externally by this documentation.

File `alerts.yml`:

```yaml
groups:
  - name: demo-annotations
    interval: 1m
    rules:
      - alert: DemoTargetDown
        expr: up{job="demo"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Target {{ $labels.instance }} DOWN'
          description: 'Job {{ $labels.job }}, up={{ printf "%.0f" $value }}; waited 2 minutes.'
          source_cluster: '{{ $externalLabels.cluster }}'
```

**Breakdown:**
- `expr` returns `up` elements with value 0, so `$value=0` when alerting.
- `for: 2m` requires persistence across at least 2 minutes of rule evaluations.
- `source_cluster` is an **annotation** reading external label `cluster` in template context, not a routing label on the alert.

File `test.yml`:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - name: demo-down-annotations
    interval: 1m
    external_labels:
      cluster: lab-a
    input_series:
      - series: 'up{job="demo",instance="demo-a:9100"}'
        values: '0 0 0 0 1'
    alert_rule_test:
      - eval_time: 1m
        alertname: DemoTargetDown
        exp_alerts: []

      - eval_time: 2m
        alertname: DemoTargetDown
        exp_alerts:
          - exp_labels:
              job: demo
              instance: 'demo-a:9100'
              severity: warning
            exp_annotations:
              summary: 'Target demo-a:9100 DOWN'
              description: 'Job demo, up=0; waited 2 minutes.'
              source_cluster: lab-a

      - eval_time: 4m
        alertname: DemoTargetDown
        exp_alerts: []
```

**Expected:** At 1 minute the alert is still pending, so `exp_alerts` is empty (tests only assert firing). At 2 minutes it fires with rendered annotations. At 4 minutes `up=1`, so it is no longer firing per the rule.

This is a **reference test suite** not executed inside this lesson. Results vary if you alter intervals, start timestamps, values, or Prometheus versions; run it locally and match your installed tools.

### 12.2. Syntax Checking and Running Unit Tests

```bash
promtool check rules alerts.yml
promtool test rules test.yml
```

`promtool check rules` validates structure/syntax and catches parse errors, yet **cannot prove annotations are operationally accurate**. `promtool test rules` simulates data and compares `exp_labels`/`exp_annotations` at specified timestamps.

When a test fails, read expected vs. actual and check:
- Has enough time elapsed for `for` at `eval_time`?
- Does `exp_labels` list the exact labels from expression and rule?
- Is `$value` 0 or 1 due to comparison without/with `bool`?
- Were `external_labels` actually set on the test case?
- Did `|`/`>-`/Go templates introduce unexpected newlines or whitespace?
- Did numeric formatting round differently from expected text?

### 12.3. Deliberately Failing a Test to See Its Value

Change `summary` in the test file to:

```yaml
summary: 'Target demo-b:9100 DOWN'
```

while the input series carries `instance="demo-a:9100"`. `promtool test rules` will report **expected vs. actual annotation mismatch**, even though `expr` and `for` passed. This proves unit tests verify exact human-readable content, not just syntax.

After observing, revert expected back to `demo-a:9100`.

### 12.4. Testing Labels After Aggregation

Add a second rule (to extend the lab) with expression:

```promql
count by (job) (up{job="demo"}) > 0
```

Output keeps only `job`, so annotation `{{ $labels.instance }}` can no longer name a target. Unit tests should assert a job-level summary without `instance`. This is left as an extension beyond the minimal two files above.

### 12.5. Testing Missing Data and `bool`

Try these changes one by one on a lab copy:

- Change series values from `0 0 0 0 1` to `1 1 1 1 1`; `up==0` must not fire.
- Change `expr` to `up{job="demo"} == bool 0`; **both 1 and 0 produce elements**, risking constant alerts; watch the test fail.
- Simulate a stale or missing series using test notation; distinguish "no data" from "sample up=0."
- Change `for: 2m` to `for: 3m`; confirm at 2m it is still pending.
- Change annotation `printf "%.0f"` to `printf "%.2f"` and update expected string to `0.00` to see tests catch formatting changes.

**Never run these experiments on unisolated production rules.** Use unit tests or staging.

## 13. Inspecting Annotations on a Running Prometheus Server

Unit tests verify logic on synthetic inputs; after deployment, verify actual rendered output on the running server.

### 13.1. Viewing the Alerts Page in Prometheus

In the Prometheus **Alerts** UI:

- Locate the rule group and alert name.
- Check **inactive**, **pending**, or **firing** state.
- For active alerts, inspect rendered labels/annotations and evaluation status.
- Compare the output value against running `expr` at the **same timestamp**; never compare a "now" query against old logs and blame labels/values.

Prometheus also exposes synthetic time series:

```promql
ALERTS{alertname="DemoTargetDown",alertstate="pending"}

ALERTS{alertname="DemoTargetDown",alertstate="firing"}
```

`ALERTS` values are typically **1 while the alert stays in that state**. That **is not `$value`** of the underlying expression; inspect alert details or run the expression to see numeric values.

### 13.2. Using the Prometheus Alerts API

Example:

```bash
curl -s 'http://127.0.0.1:9090/api/v1/alerts'
```

A successful response (condensed illustration) may look like:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "DemoTargetDown",
          "job": "demo",
          "instance": "demo-a:9100",
          "severity": "warning"
        },
        "annotations": {
          "summary": "Target demo-a:9100 DOWN",
          "description": "Job demo, up=0; waited 2 minutes.",
          "source_cluster": "lab-a"
        },
        "state": "firing",
        "value": "0e+00",
        "activeAt": "2026-12-06T00:00:00Z"
      }
    ]
  }
}
```

**Do not treat this JSON as live output from a real machine**. `/api/v1/alerts` returns active alerts; responses are empty when rules aren't firing/pending or when another server evaluates the rules. Per documentation, this endpoint carries stability caveats compared to general v1 APIs, so clients must verify schemas per Prometheus version.

### 13.3. Checking Alertmanager Separately

Once Prometheus activates an alert and forwards it to Alertmanager, check:

- Did the alert reach the intended Alertmanager instance/tenant?
- Are routing labels like `severity` and `team` intact?
- Do rendered annotations appear inside the alert payload?
- Does the email/Slack template read `.Annotations.summary` or mistakenly use `$labels`?
- Is Alertmanager **silencing**, **inhibiting**, grouping, or routing in a way that withholds notifications?

**Firing in Prometheus does not guarantee an immediate Slack message.** Alertmanager enforces `group_wait`, `group_interval`, `repeat_interval`, and independent routing/silence/inhibition rules. Never edit annotations trying to fix a silenced notification.

### 13.4. Isolating Label Issues Layer by Layer

If Prometheus Alerts UI displays the right summary yet Slack looks wrong:

1. The **rule annotation** probably rendered properly.
2. Alertmanager grouping may be referencing `.CommonAnnotations` across multiple differing alerts where no common value exists.
3. The receiver template may mistakenly reference `.CommonLabels.instance` for a group of differing instances.
4. The notification channel may trim or escape Markdown/HTML in its own way.

Inspect Alertmanager payloads and receiver templates to isolate the broken layer; avoid breaking an already-working PromQL query.

## 14. Writing Maintainable, Change-Resilient Annotations

### 14.1. Short Templates Usually Beat Clever Templates

Annotations render every evaluation cycle for every active alert instance. Heavy auxiliary queries or complex loops inside templates add Prometheus load and make tests brittle. Per Prometheus docs, **template queries** should stay lightweight; for deep context, link to consoles/dashboards.

**Priority order:**
1. Use labels already present on the alert instance.
2. Use `$value` with an explicit unit formatter.
3. Link to accessible runbooks/dashboards.
4. Only when truly necessary, use auxiliary `query` calls or complex template logic.

### 14.2. Keep Fluctuating Data Out of `summary`

Summaries should state **entity and symptom**:

```yaml
summary: 'Checkout high 5xx on {{ $labels.cluster }}'
```

Put fluctuating measurements in `description`:

```yaml
description: 'Currently {{ $value | humanizePercentage }} over a 5-minute window.'
```

This keeps grouped notifications scannable. A summary changing 10 digits every minute is hard to read during an incident.

### 14.3. Identity Labels Must Be Durable

When moving from instance-based to pod-based discovery, `instance` may change to ephemeral IP:port. If runbooks rely on `instance`, add Pod/namespace correlation guidance or dashboards filtered by stable labels. Never blindly swap `$labels.instance` for `$labels.pod` if the expression aggregated `pod` away.

### 14.4. Never Overstate Conditions in Annotations

With `expr: up==0` and `for: 5m`, saying "unable to scrape for 5 minutes" describes the pending→firing condition. Saying "service lost all traffic for 5 minutes" is **not proven** by `up`.

For a p95 latency rule, saying "database is the root cause" is unproven by a single histogram. Write "check database, RPC spans..." as investigation steps, not conclusions.

### 14.5. Never Hide Data Completeness Behind Pretty Annotations

If metrics vanish after a bad label rollout, the expression returns an empty vector and zero alerts render. No polished runbook annotation can fire an alert when input data disappears. Always separate:
- Target scrape / metric health alerts.
- Missing metric / inventory alerts.
- SLI alerts like high 5xx, p95, and capacity.

Each alert's scope should be clear in its annotation. Never equate an inactive SLI alert with "everything healthy."

## 15. Runbook for Debugging Annotation and Notification Issues

### 15.1. Quick Diagnostic Table

| Symptom | Common cause | Check and fix |
| --- | --- | --- |
| `summary` has blank target name | `$labels.instance` dropped by aggregation or differently named | Run `expr` in Table view, check labelsets, fix annotation or grouping |
| Service alert names a random Pod | Query aggregates by service yet annotation expects Pod | Keep message at service level or intentionally switch to per-pod `expr` |
| `$value` on DOWN alert shows 0 | `up==0` preserves sample value 0 | Explain 0 is scrape status, not 0 minutes DOWN |
| `$value` shows 1 for `absent` | `absent` emits presence signal on empty selector | Never call 1 "missing target count"; describe absent metric |
| CPU displays 250% | CPU cores ×100 labeled as host % | Verify unit; display 2.5 cores or normalize by quota |
| 5xx ratio displays 750% instead of 7.5% | Ratio multiplied by 100 then passed to `humanizePercentage` | Convert scale only once |
| p95 displays "750s" when really 750 ms | Expression multiplied by 1000 then called `humanizeDuration` | For ms, use `printf` with `"ms"` suffix |
| Annotation prints literal raw template syntax | Escaped or mangled by Helm/Terraform | Inspect final YAML received by Prometheus, fix template layer |
| `promtool check rules` PASS yet message wrong | Valid syntax but missing label or wrong unit | Add `promtool test rules` with `exp_annotations` |
| `promtool test rules` FAIL on description | Whitespace, precision, label value, or `for` timeline mismatch | Read actual vs. expected, check `|`/`>-` and `printf` |
| Description vanishes after rollout | Labels relabeled/dropped or metric renamed | Inspect raw metric labels and evaluation result |
| Template `first` errors when metric absent | `query` returned empty list | Guard with `with query` or remove auxiliary query |
| Prometheus UI right, Slack wrong | Alertmanager notification template uses wrong context | Check `.Alerts`, `.Annotations`, and receiver template |
| Alert firing yet no message delivered | Silence/inhibition/routing/`group_wait` or broken channel | Check Alertmanager; never tweak PromQL/annotations blindly |
| Alert keeps resetting pending | Label templated with dynamic value | Move `current_value` to annotation, keep stable identity labels |
| Rule active yet no alerts appear | Empty `expr`, missing samples, `for` unmet | Run `expr`, check rule state, scrape health, `count_over_time` |
| Grafana link opens wrong instance | Missing URL encoding or missing cluster scope | Use `urlQueryEscape` and exact Grafana identity variables |
| Annotation leaks tokens or private info | Raw labels / URLs containing secrets | Strip secrets, enforce RBAC, embed only minimal triage info |
| Wording/format shifted after upgrade | `humanize*` formatter changed across versions | Use `printf` for strict string assertions or update expectations |
| Grouped alerts lose instance names | `.CommonLabels` keeps only shared labels | Loop `range .Alerts` and read each `.Labels.instance` |

### 15.2. Step-by-Step Investigation Workflow

1. **Verify active rule:** inspect alert name, `expr`, `for`, `labels`, `annotations`, and group interval; don't read an un-deployed GitOps draft.
2. **Test PromQL independently:** run `expr` at the same evaluation timestamp, inspect sample values and **output label sets**.
3. **Check units:** confirm whether `$value` is cores, seconds, bytes, req/s, ratio, or percent.
4. **Check missing data:** zero sample or empty vector? Target down or dropped from discovery?
5. **Inspect final YAML:** if generated by Helm/Jsonnet/Terraform, verify Prometheus still receives intact `{{ ... }}` templates.
6. **Check syntax:** run `promtool check rules` on the **rendered** YAML, not only source templates.
7. **Test expected output:** run `promtool test rules` with input series and `exp_annotations` for concrete values.
8. **Observe runtime:** confirm actual labels, annotations, and `value` in Prometheus Alerts UI or `/api/v1/alerts`.
9. **Inspect Alertmanager:** if Prometheus annotations look right, verify group routing/silencing/inhibition/notification templates and receivers.
10. **Verify links:** test opening runbook/dashboard URLs from an on-call responder's environment and permissions.
11. **Inspect cardinality/identity:** confirm dynamic values aren't mutating labels or exploding alert counts after grouping changes.
12. **Document findings:** attribute the fault precisely to PromQL, rule template, YAML generator, Prometheus rules, or Alertmanager delivery—avoid vague "broken alert" notes.

### 15.3. Verification Sheet for an Alert

```text
ALERT_NAME:
PROMETHEUS_DATASOURCE:
RULE_FILE / GROUP:
EXPR:
EVAL_TIMESTAMP_UTC:
RESULT_LABELS:
RESULT_VALUE / UNIT:
FOR / EVALUATION_INTERVAL:
EXPECTED_SUMMARY:
EXPECTED_DESCRIPTION:
EXPECTED_RUNBOOK_URL:
EXTERNAL_LABELS_VERIFIED:
ALERTMANAGER_ROUTE:
PROMTOOL_CHECK_RESULT:
PROMTOOL_TEST_RESULT:
PROMETHEUS_RUNTIME_RESULT:
MISSING_DATA_POLICY:
SECURITY / DATA_CLASSIFICATION:
FINAL_DECISION: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

An alert that merely passed "YAML parses cleanly" cannot be marked PASS without evidence that annotations render accurately on expected datasets.

## 16. Scenario Exercises with Answers

### Exercise 1 — `instance` Label After `sum by`

Rule:

```yaml
- alert: HighRequests
  expr: sum by(service) (rate(http_requests_total[5m])) > 100
  annotations:
    summary: 'Instance {{ $labels.instance }} is high'
```

**Question:** What is wrong?

**Answer:** `sum by(service)` removed `instance`, so the alert does not know which instance drove the total. Change summary to "Service {{ $labels.service }} has high request rate" or make `expr` per-instance if per-instance detection is truly intended.

### Exercise 2 — `$value` From Comparison

`expr: up == 0` fires on a target. What is `$value`?

**Answer:** **0**, because `==` without `bool` filters series while preserving original values. Never treat 0 as a Boolean false to claim the alert shouldn't be active.

### Exercise 3 — Using `bool` in an Alert

Rule `expr: up == bool 0`. Why is it dangerous?

**Answer:** `bool` comparisons retain both `up=1` targets (outputting 0) and `up=0` targets (outputting 1). Prometheus alerting acts on **presence of vector elements**, so it alerts even on healthy targets. Use `expr: up == 0` to match only DOWN targets.

### Exercise 4 — Ratio vs. Percent

`expr` returns `0.075` for error ratio; annotation uses:

```yaml
description: 'Errors {{ printf "%.2f" $value }}%'
```

**Answer:** Renders as "0.07%" or "0.08%" depending on rounding, **not 7.5%**. Use `humanizePercentage` on the ratio or `printf "%.1f"` after PromQL multiplies by 100.

### Exercise 5 — CPU Cores vs. %

`expr: rate(process_cpu_seconds_total[5m]) > 2`, `$value=2.5`, annotation says "CPU 2.5%". Correct?

**Answer:** No. `rate(process_cpu_seconds_total)` ≈ **2.5 CPU cores**. Expressed as percent of one core (×100) it would be 250%; for host/quota % you must divide by an appropriate denominator.

### Exercise 6 — Duration

`expr` returns p95 as `0.72` seconds; annotation tries printing milliseconds via `printf "%.0f" $value` with `"ms"` suffix.

**Answer:** Wrong—it displays "1 ms." Convert the expression to ms (`*1000`) before formatting as ms, or keep seconds and use `humanizeDuration`.

### Exercise 7 — All Targets Missing

`expr: absent(up{job="checkout"})` is firing; annotation uses `$labels.instance`.

**Answer:** There is no specific instance to print. `absent` reports the whole selector empty; use a job-level summary linking to Service Discovery/runbook rather than inventing an instance from absence.

### Exercise 8 — Dynamic Label Value

Rule adds `labels: {cpu: '{{ printf "%.2f" $value }}'}` to display CPU level. What is the risk?

**Answer:** Label `cpu` changes with every measurement, mutating alert identity, resetting pending, and breaking deduplication. Move CPU level to `annotations` and keep identity labels stable.

### Exercise 9 — Confusing Alertmanager and Prometheus

An Alertmanager Slack template uses `{{ $labels.instance }}`, which is undefined.

**Answer:** In Alertmanager, iterate per alert via `{{ range .Alerts }}{{ .Labels.instance }}{{ end }}`, or use `.CommonLabels` when labels are truly shared. `$labels` is a Prometheus alert field template variable, not available by default in Alertmanager notification templates.

### Exercise 10 — Description Threshold Mismatches `expr`

Rule `expr: error_ratio > 0.05`, description states "exceeded 10% threshold."

**Answer:** Broken annotation contract. The real threshold is 5% for a 0–1 `error_ratio`. Fix the text or update `expr` per approved SLO, and add tests to catch drift.

### Exercise 11 — Is `promtool check rules` Enough?

A rule YAML parses cleanly yet its summary references `$labels.namespace`, which was aggregated away.

**Answer:** Not enough. `check rules` mostly validates syntax/schema; use `promtool test rules` with `exp_annotations` and post-aggregation labels to verify actual rendered text.

### Exercise 12 — Rule Firing Yet No Notification

Prometheus API shows alert state `firing` with accurate annotations, yet no Slack message arrives.

**Answer:** Investigate Alertmanager routing, receivers, silences, inhibitions, grouping, `group_wait`, connectivity, and channel credentials. Do not alter annotations or disable `for` when the issue is in delivery.

### Exercise 13 — One Alert Group, Multiple Targets

Alertmanager groups by `service`; receiver template uses `.CommonLabels.instance`, yet notifications omit instance names.

**Answer:** Instances differ across alerts so `instance` is not a common label. In the receiver template, range over `.Alerts` and display each alert's `.Labels.instance`.

### Exercise 14 — Auxiliary Template Query Returns Empty

Annotation uses `{{ query "some_metric" | first | value }}` and intermittently fails rendering.

**Answer:** `query` can return an empty list; guard with `with query ...` before calling `first`, or avoid auxiliary queries. Never blame metric `$value` for template rendering failures.

### Exercise 15 — Missing External Label Variable

A rule uses `$externalLabels.region`, yet Prometheus lacks `global.external_labels.region`.

**Answer:** No region value exists to substitute; fix the metadata configuration if needed or remove the reference. Never guess region from instance name/IP inside an annotation.

### Exercise 16 — Grafana Link With Special Characters

Instance `10.0.0.1:9100` is concatenated directly into a URL query string. What is needed?

**Answer:** Apply `urlQueryEscape` to the label value and ensure Grafana variable names and cluster scope match. Never concatenate raw user-controlled strings into URLs/PromQL.

### Exercise 17 — Backup Freshness

Rule `expr: time() - backup_last_success_timestamp_seconds > 3600`, `$value=7200`. Annotation should display elapsed time.

**Answer:** `$value` is **7200 seconds** ≈ 2 hours, so use `humanizeDuration`. Never use `humanizeTimestamp` since 7200 is not a Unix timeline point.

### Exercise 18 — Runbook Asserts Cause When Observing Only Symptom

Alert fires on high p95 yet annotation declares "database has failed."

**Answer:** Exceeds available evidence. Write "p95 elevated; check database latency, downstream spans, queueing, and deployments" rather than stating an unverified root cause.

### Exercise 19 — Formatter Output Changes After Upgrade

Unit tests compare `humanizeDuration` against an exact string; after upgrading Prometheus, formatting shifts while meaning stays identical.

**Answer:** Documentation does not guarantee exact `humanize` string stability across versions. For strict exact-string tests, use `printf` with explicit unit suffixes. If human readability is preferred, update expectations after confirming the formatter change is acceptable.

### Exercise 20 — When Can Verification Be Marked PASS?

Rule runs and sends notifications, yet nobody verified `$value` units and the runbook URL points to the wrong environment.

**Answer:** Cannot mark PASS yet. Verify expression type/unit, post-aggregation labels, thresholds, rendered annotation strings, URLs, and access permissions; mark `NEEDS_FIX` for remaining gaps.

## 17. Pre-Deployment Annotation Checklist

- [ ] `expr` is valid PromQL returning an instant vector with elements representing the right entities.
- [ ] Labels `job`, `instance`, `cluster`, `service`, `namespace`, etc. are verified in output **after** aggregation.
- [ ] Annotations reference only labels still present on the alert instance.
- [ ] `$value` is interpreted per the **computed expression**, not guessed from raw metrics.
- [ ] `$value` unit is confirmed: ratio, percent, seconds, ms, bytes, cores, or requests/s.
- [ ] `humanizePercentage` is used exclusively on 0–1 ratios.
- [ ] `humanizeDuration` is used exclusively on durations in seconds.
- [ ] `humanize1024` is used only when base-1024 scaling is wanted, not on already-converted GiB values.
- [ ] `printf` uses suitable precision with explicit unit suffixes.
- [ ] YAML preserves intact `{{ ... }}` after Helm/Terraform/Jsonnet templating layers.
- [ ] `summary` states entity/symptom concisely; `description` includes scope, unit, window, and checks.
- [ ] `runbook_url`/`dashboard_url` have clear owners, resolve properly, and grant responder access.
- [ ] Frequently changing values live in **annotations**, never in dynamic labels.
- [ ] Routing labels like `severity` and `team` stay stable and match Alertmanager routes.
- [ ] `$externalLabels` are used only after confirming configured external labels on actual Prometheus servers.
- [ ] Prometheus `$labels` syntax is not confused with Alertmanager `.Alerts`/`.CommonLabels`.
- [ ] Notification templates do not read `.CommonLabels.instance` when a group spans multiple instances.
- [ ] Never use `expr: up == bool 0` when intending to alert only on DOWN targets.
- [ ] Dedicated alerts cover missing metrics/targets if SLI conditions can turn empty.
- [ ] `for`, evaluation interval, and durations cited in descriptions match real config.
- [ ] `promtool check rules` ran on the **rendered** YAML file.
- [ ] `promtool test rules` tested `exp_annotations` and `exp_labels`.
- [ ] Tests cover normal, abnormal, pending→firing, resolved, and missing data where applicable.
- [ ] Alert UI or `/api/v1/alerts` checked post-deploy to inspect live labels/annotations/`value`.
- [ ] Alertmanager routing, silencing/inhibition, grouping, and receiver templates tested.
- [ ] Zero secrets, PII, or unsafe internal URLs embedded in annotations.
- [ ] Expensive template `query` calls avoided per alert when `$value`/labels suffice.
- [ ] Annotations never assert root causes when the expression only detects symptoms.
- [ ] Owners and processes keep annotations aligned with queries whenever labels/SDKs/recording rules change.
- [ ] Verification outcome clearly recorded: `PASS`, `NEEDS_FIX`, or `INSUFFICIENT_DATA`; never conflate syntax pass with delivery pass.

## 18. Official References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, `keep_firing_for`, `labels`, `annotations`, and core template variables.
- [Prometheus — Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): `$labels`, `$value`, `$externalLabels`, `printf`, `humanizePercentage`, `humanizeDuration`, `query`, `urlQueryEscape`.
- [Prometheus — Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/): alert field templates, queries, `with`, `range`, and cost optimization.
- [Prometheus — Defining recording and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule file structure, reloads, and `promtool check rules`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `input_series`, `alert_rule_test`, `exp_labels`, and `exp_annotations`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `/api/v1/query`, response formats, and runtime states.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `bool` comparisons, vector matching, `by`/`without`, preserving sample values.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent`, `histogram_quantile`, and handling missing data.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): prioritizing symptoms, linking consoles, and actionable alerts.
- [Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): `.Alerts`, `.Labels`, `.Annotations`, `.CommonLabels`, `.Status`, and context differences.
- [Alertmanager — Notification template examples](https://prometheus.io/docs/alerting/latest/notification_examples/): rendering summaries/descriptions in receivers and alert groups.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): labels/annotations structure of alerts sent to Alertmanager.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): stable labels, units, and cardinality.
