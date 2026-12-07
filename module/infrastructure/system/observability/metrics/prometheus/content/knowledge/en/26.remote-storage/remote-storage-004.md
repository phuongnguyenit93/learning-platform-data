# Filtering Outbound Data with `write_relabel_configs`

## Lesson Objectives

A single Prometheus instance can scrape hundreds of thousands of time series per minute while needing to ship only **a subset** to a remote metrics store. For example, an operations team wants to keep **all metrics in local TSDB** for short-term debugging, yet forward only essential SLO and infrastructure metrics to a long-term backend to control cost, network bandwidth, and active time series ingested at the destination.

Misusing `metric_relabel_configs` drops metrics **right before ingestion**, meaning local PromQL, Grafana, and alerting rules lose that data as well. When you only need to restrict data **leaving toward a remote endpoint**, Prometheus provides `write_relabel_configs` under each `remote_write` entry.

**Core thesis:** `write_relabel_configs` is a transformation/filtering stage **on the remote-write outbound branch**, applied after Prometheus creates local time series and **after external labels are applied**, but before samples ship to the corresponding endpoint. It is **not** a tool for lowering local TSDB cardinality and **not** a substitute for controlling data at the source.

This lesson belongs to the **Remote Storage** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. The full module spans Prometheus from time series, scraping, discovery, relabeling, PromQL, and recording/alerting rules through TSDB, Grafana, performance management, and cardinality. Here, learners practice designing **the outbound data contract for remote backends**, label completeness and correctness, keep/drop conditions, safe rollouts, and pipeline verification.

After this lesson, you will be able to:

1. Pinpoint exactly where `write_relabel_configs` operates and how it differs from `relabel_configs`, `metric_relabel_configs`, and `alert_relabel_configs`.
2. Write `keep`, `drop`, `replace`, `labeldrop`, and `labelkeep` actions combining `source_labels`, `separator`, and RE2 `regex`.
3. Forward only specific `job`/`environment`/`cluster`/`namespace` or `__name__` values; ensure entire metric families are retained for histograms, Counters, and recording rules.
4. Understand why chaining multiple `keep` rules acts as **AND**, while `|` in a regex expresses **OR** within one rule.
5. Preserve the **identity labels** of each time series, avoiding collisions/duplicate samples caused by wrongly stripping `instance`, `pod`, or `replica`.
6. Create **different configurations for two remote-write endpoints** without affecting local data.
7. Identify impacts on HA replicas, remote queries, billing/cardinality, and tenant policies.
8. Validate syntax with `promtool check config`, verify behavior against a test receiver, compare local/remote, and monitor queue health.
9. Roll out data filters with a rollback-ready plan, and distinguish “intentional policy drops” from “data loss from send failures”.

> **Version note:** Configurations in this lesson follow current Prometheus syntax. `protobuf_message` offers Remote Write 1.0/2.0 choices in newer releases, though this lesson **does not require changing protocols** to use `write_relabel_configs`. Any URL ending in `example.invalid` is **illustrative and cannot accept real data**. Verify your binary with `prometheus --version` and matching docs before production deployment.

## 1. Where `write_relabel_configs` Sits in the Processing Pipeline

### 1.1. The Full Path of a Sample

```mermaid
flowchart TD
  A["Service discovery: target list"] --> B["relabel_configs: keep/drop/edit TARGET before scrape"]
  B --> C["HTTP scrape /metrics"]
  C --> D["metric_relabel_configs: process SAMPLE before ingest"]
  D --> E["Local TSDB: Head + WAL + blocks"]
  E --> F["Local PromQL / alerts / Grafana"]
  E --> G["remote_write: read outbound samples from WAL"]
  G --> H["Attach external_labels if label absent"]
  H --> I["write_relabel_configs PER remote endpoint"]
  I --> J["Remote write queue / HTTP send"]
  J --> K["Remote receiver / remote TSDB"]
```

This diagram is a conceptual model of processing stages. WAL reading, label handling, and shard queue organization have version-specific implementation details; the crucial point to remember is that **write relabeling sits on the remote branch, after external labels**, not prior to local storage.

### 1.2. Four Commonly Confused Relabeling Stages

| Config Location | Input Processed | Timing | Primary Impact of `drop` |
|---|---|---|---|
| `scrape_configs[].relabel_configs` | **Target labels** | Before scrape | Target may stop being scraped; affects all metrics from that target. |
| `scrape_configs[].metric_relabel_configs` | **Samples** from scrape | Before local ingestion | Metric excluded from local TSDB and generally absent from remote write too. |
| `remote_write[].write_relabel_configs` | **Samples** per remote endpoint | After local ingestion, after external labels | Matching sample is not sent to that endpoint; local TSDB still retains it. |
| `alerting.alert_relabel_configs` | **Alerts** to Alertmanager | Before alert dispatch, after external labels | Alters/filters alert labels sent to Alertmanager; does not filter remote-write samples. |

For instance, if `metric_relabel_configs` drops `go_gc_duration_seconds` before ingest, local PromQL will **not** have that metric unless it comes from another source. With the same rule under `write_relabel_configs`, local keeps the series while only that remote receiver stops getting it.

### 1.3. Minimal Complete Example Configuration

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
  external_labels:
    cluster: prod-a
    replica: prom-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-1.internal:9100

remote_write:
  - name: long_term
    url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [job]
        regex: node
        action: keep
```

Meaning: on the `long_term` branch, **only samples with `job="node"`** continue to the remote endpoint, while local TSDB still collects samples from other jobs. `cluster="prod-a"` and `replica="prom-a"` can be added on the remote path if not already present; `write_relabel_configs` can inspect them.

**Do not run this example verbatim:** `example.invalid` is not a real remote receiver, and `node-1.internal` is illustrative. Production requires proper receiver setup, secure transport, authentication, and a rollback plan.

### 1.4. Remote Filtering Does Not Reduce Local Ingestion

Suppose Prometheus ingests **100,000 samples/s**, and you configure `write_relabel_configs` to send only 15,000 samples/s to the destination:

- **Local Head, WAL, and TSDB blocks:** still ingest ~100,000 samples/s if earlier stages are unchanged.
- **Local queries and recording rules:** still see the full matching local data.
- **Remote receiver:** receives only the retained subset, assuming shipping succeeds.
- **Remote-write throughput/network/remote cardinality:** can drop substantially.
- **Sender CPU/RAM/WAL-reading and series-cache cost:** may shrink in some components but **never vanishes completely**; do not estimate savings linearly from the dropped sample percentage.

If your goal is **reducing local TSDB disk, Head memory, and ingested series**, inspect instrumentation, exporter metrics/labels, `relabel_configs`, or `metric_relabel_configs` pre-ingestion, and review sampling/cardinality budgets.

### 1.5. Decision Guide: Where to Keep or Drop What?

```text
Want to skip scraping a target?
  → relabel_configs before scrape.

Want a sample not stored locally?
  → metric_relabel_configs before ingestion.

Want a sample stored locally but not sent to remote X?
  → X's remote_write: write_relabel_configs.

Want two remote endpoints to receive different sample sets?
  → each remote_write entry gets its own write_relabel_configs.

Want to alter labels on alerts sent to Alertmanager?
  → alert_relabel_configs, not write_relabel_configs.
```

## 2. `remote_write` Syntax and `write_relabel_configs` Structure

### 2.1. Proper YAML Placement

```yaml
remote_write:
  - name: critical_metrics
    url: https://critical.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [job]
        regex: 'api|node'

      - action: drop
        source_labels: [__name__]
        regex: 'process_.*'
```

`write_relabel_configs` is **a rule list beneath ONE `remote_write` entry**, not a top-level sibling of `remote_write`. With two endpoints, each endpoint has its own list (or omits filtering to accept all eligible samples).

### 2.2. Common Fields

| Field | Meaning | Default / Note |
|---|---|---|
| `action` | Relabel operation | `replace` when omitted. |
| `source_labels` | List of label names to read | Commonly `[job]`, `[environment]`, `[__name__]`. |
| `separator` | Joins source label values | Defaults to semicolon `;`. |
| `regex` | RE2 pattern matched against joined string | Defaults to `(.*)`, **full-string match** (anchored). |
| `target_label` | Output label for `replace`/certain actions | Required with `replace`. |
| `replacement` | Replacement value for `replace` | Defaults to `$1`, supports capture groups. |
| `modulus` | Modulus for `hashmod` | Used for hash-based series partitioning; requires careful design. |

**Key rule:** if a label in `source_labels` is absent, its value is treated as the **empty string**. This is especially prone to mistakes with overly broad `keep` regexes.

### 2.3. How to Read a Rule

```yaml
- action: keep
  source_labels: [environment]
  regex: production
```

Read as: **keep the sample if the value of label `environment` matches `production` in full; drop all other samples from this remote branch**.

A sample with `environment="production"` passes; `environment="staging"` or a missing `environment` label is dropped.

### 2.4. Rule Order Matters

```yaml
write_relabel_configs:
  - action: replace
    source_labels: [environment]
    regex: prod
    target_label: environment
    replacement: production

  - action: keep
    source_labels: [environment]
    regex: production
```

The first rule normalizes `prod` to `production`, and the second filters. Reversing the two causes samples with `environment="prod"` to be dropped **before normalization**.

Once a sample is removed by `drop` or rejected by `keep`, subsequent rules **cannot resurrect** it. Design the pipeline step-by-step and test each input case.

## 3. Two Primary Filtering Actions: `keep` and `drop`

### 3.1. `keep` — Allowlist: Unmatched Samples Are Dropped

```yaml
remote_write:
  - name: slo_only
    url: https://slo.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
        action: keep
```

With this, only metric names matching the pattern are **retained on the remote branch**. Metrics such as `go_gc_duration_seconds` or `process_resident_memory_bytes` are not sent to that endpoint.

Observations:

- `__name__` is the **special label holding the metric name** in Prometheus's data model, usable in relabeling.
- `regex` uses RE2 and is **anchored at both ends**. The pattern above matches **exact names** `http_requests_total` or `http_request_duration_seconds_bucket`, `_sum`, `_count`.
- If a metric does not exist in TSDB, `keep` does not create it.
- This is an **allowlist** policy: new metrics added to an exporter **will not appear** remotely unless the pattern includes them.

### 3.2. `drop` — Denylist: Matched Samples Are Dropped

```yaml
remote_write:
  - name: all_except_noise
    url: https://archive.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: '(go|process|promhttp)_.*'
        action: drop
```

Series whose metric name starts with `go_`, `process_`, or `promhttp_` are dropped from **this remote endpoint**. All other metric names continue.

Considerations:

- A denylist **fails open** for new metrics not matching the regex: new metrics can ship remotely without review.
- Dropping `go_*`/`process_*` self-monitoring metrics can leave remote lacking debug signals during Prometheus/exporter incidents.
- A metric that looks like “noise” may still matter for alerting and root-cause analysis; classify by retention/SLO goals.

### 3.3. Practical Truth Table

Two independent rules:

```yaml
# A. Send only api or node jobs:
- action: keep
  source_labels: [job]
  regex: 'api|node'

# B. Do not send process metrics:
- action: drop
  source_labels: [__name__]
  regex: 'process_.*'
```

| Sample Labels | A: `keep` | B: `drop` | A then B |
|---|---|---|---|
| `job="api", __name__="http_requests_total"` | Keep | Keep | **Keep** |
| `job="api", __name__="process_resident_memory_bytes"` | Keep | Drop | **Drop** |
| `job="node", __name__="node_cpu_seconds_total"` | Keep | Keep | **Keep** |
| `job="billing", __name__="http_requests_total"` | Drop | Keep | **Drop** |
| Missing `job`, `__name__="up"` | Drop | Keep | **Drop** |

In the final column, a sample must **pass every filter** to reach remote. Writing two `keep` rules likewise acts as logical **AND** across conditions.

### 3.4. Combining Allowlists and Denylists

```yaml
remote_write:
  - name: production_critical
    url: https://critical.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production

      - action: keep
        source_labels: [job]
        regex: 'api|node|prometheus'

      - action: drop
        source_labels: [__name__]
        regex: 'go_.*|promhttp_.*'
```

Interpretation: ship only **production** samples from jobs **api/node/prometheus**, **excluding** `go_*`/`promhttp_*` metrics. Any `keep` that rejects a sample prevents later `drop` rules from seeing it.

**Recommendation:** choose allowlists for expensive or sensitive remote backends; choose denylists when you need nearly all metrics, paired with guardrails against new high-cardinality metrics.

## 4. RE2, `source_labels`, and Missing Labels

### 4.1. Regex Matches the Full String

In relabeling, regexes are anchored at both ends. Examples:

| Regex | `api` | `api-server` | `payments-api` | `node` |
|---|---|---|---|---|
| `api` | Match | No | No | No |
| `api.*` | Match | Match | No | No |
| `.*api.*` | Match | Match | Match | No |
| `api|node` | Match | No | No | Match |
| `api-.*|payments-api` | No | Match | Match | No |

Thus:

```yaml
- source_labels: [job]
  action: keep
  regex: api
```

does **not** keep `job="api-server"`. To keep jobs with prefix `api`, use `regex: 'api.*'`. To keep an exact set, list `'api|node'` so jobs like `api-debug` do not slip through accidentally.

### 4.2. `source_labels` Joined by `separator`

```yaml
- action: keep
  source_labels: [environment, job]
  separator: ';'
  regex: 'production;(api|node)'
```

Combinations:

| `environment` | `job` | Joined String Matched | Result |
|---|---|---|---|
| production | api | `production;api` | Keep |
| production | node | `production;node` | Keep |
| production | payments | `production;payments` | Drop |
| staging | api | `staging;api` | Drop |
| missing | api | `;api` | Drop |

Specify a different separator if label values could contain `;` and you want to avoid ambiguity; alternatively, use two separate `keep` rules for readability and easier review.

### 4.3. Two `keep` Rules Mean AND, Not OR

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: api

  - action: keep
    source_labels: [job]
    regex: node
```

This configuration is **wrong in intent** if you want both `api` and `node`: no sample can simultaneously have `job="api"` and `job="node"`. With two conditions on the same label, **0 samples are kept**.

Correct:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: 'api|node'
```

If you need “`job="api"` **or** `environment="production"`” across **two different labels**, there is no syntax chaining multiple `keep` rules as OR; craft a single combined condition via `source_labels`/`separator` and a tested regex, or define an intermediate classification label first and filter on it. Never assume a YAML list means OR.

### 4.4. Missing Labels Are Treated as Empty Strings

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.*'
```

**Anti-example:** `.*` matches **the empty string too**, so samples **lacking `namespace` are still kept**. If you genuinely want only samples with a **non-empty** `namespace`:

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.+'
```

Still, `.+` does not restrict `namespace` to an approved list. If remote is only for `team-a` and `team-b`, write:

```yaml
- action: keep
  source_labels: [namespace]
  regex: 'team-a|team-b'
```

### 4.5. Common Mistake: Overly Broad “Default” Regex

Suppose:

```yaml
- action: keep
  source_labels: [environment]
  # No regex → defaults to (.*)
```

The default `regex` `(.*)` matches everything including **the empty string**. This rule barely **filters** by environment at all! Never treat a bare `keep` as “keep only series that have this label”.

### 4.6. No Negative Lookahead in RE2

RE2 lacks **lookahead/lookbehind** and backreferences common in other regex engines. For example, to “keep all metric names except prefix `debug_`”, do not use lookahead syntax like `^(?!debug_).*`.

Use `drop` directly:

```yaml
- action: drop
  source_labels: [__name__]
  regex: 'debug_.*'
```

Rule of thumb: choose the **right relabel action** instead of forcing exclusion logic into unsupported RE2 syntax.

### 4.7. Temporary Discovery Labels Are Gone

Internal labels like `__meta_kubernetes_namespace` are generated during service discovery/target relabeling and are normally **removed before becoming sample labels**. Therefore:

```yaml
# WRONG intent in write_relabel_configs: __meta_* are usually gone.
- action: keep
  source_labels: [__meta_kubernetes_namespace]
  regex: production
```

To filter remotely by namespace, ensure scrape target relabeling **saved it as a normal label** such as `namespace` before ingestion. For instance, in `relabel_configs`: copy `__meta_kubernetes_namespace` to `namespace`; in `write_relabel_configs`: filter `source_labels: [namespace]`.

### 4.8. Be Careful with `__...` Labels

`__name__` is the special label representing the **metric name** on a series. It differs from temporary discovery labels like `__meta_*` or `__address__`, which usually matter only before scraping. Never strip `__name__` accidentally via `labeldrop` or `labelkeep`, as the remote receiver needs a valid series identity.

## 5. Filtering by Environment, Cluster, Tenant, and Namespace

### 5.1. Sending Only Production

```yaml
remote_write:
  - name: prod_only
    url: https://prod-remote.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production
```

This condition **drops** samples with `environment="prod"`, `environment="staging"`, or missing `environment`. That makes sense for a **strict allowlist**, though it may drop foundational metrics like Prometheus's `up` if targets lack `environment`.

**Before rollout:** query local series counts having `environment` and verify every critical job. A “production-only” policy requires a clear definition of which targets must carry `environment`.

### 5.2. Attaching `external_labels` Then Filtering by Cluster

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-a

remote_write:
  - name: archive_prod_a
    url: https://archive.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-a
```

Per Prometheus docs, `write_relabel_configs` runs **after external labels**, so it sees `cluster` provided by `global.external_labels`.

**Important exception:** external labels are attached **only if the time series does not already carry a label with that name**. If a local sample already carries `cluster="prod-b"`, never assume `prod-a` overwrites it. Define a clear label contract to avoid conflicting cluster labels.

### 5.3. One Source with Many Namespaces, Forwarding Allowed Namespaces Only

```yaml
remote_write:
  - name: platform_namespaces
    url: https://platform.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout|observability'
```

Do not treat `namespace`-based filtering as a **multi-tenant security boundary**. If metrics from tenant A are mislabeled with `namespace="payments"`, they will ship wrongly. Tenant security requires authentication, network policies, authorization/RBAC, secret protection, and isolated receiver ingestion paths.

### 5.4. Copying Namespace from Kubernetes Discovery

An illustrative scrape job with Kubernetes Pod SD:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Keep only Pods genuinely exposing an appropriate /metrics endpoint.
      - action: keep
        source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: 'true'

      # Save namespace as a normal label before scraping.
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

remote_write:
  - name: scoped_remote
    url: https://scoped.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout'
```

This is a **partial illustrative snippet**, not a complete production Pod scrape config: you must also handle ports, scrape scheme/path, service discovery permissions, endpoint relabeling, TLS, target cardinality, security, and actual annotations.

Label flow:

```text
Kubernetes SD:
  __meta_kubernetes_namespace="payments"
       │
       ▼  relabel_configs
  namespace="payments"
       │
       ▼  scrape + local ingest
  http_requests_total{namespace="payments",...}
       │
       ▼  write_relabel_configs
  retained for remote write
```

Without copying to `namespace` before ingestion, `__meta_kubernetes_namespace` is normally **absent at the write relabel stage**, causing all samples to be dropped by `keep regex='payments|checkout'`.

### 5.5. Tenant ID: Separate Data Labels from Access Control

Suppose metrics carry `tenant="acme"` and `tenant="globex"`, and you configure two remote endpoints:

```yaml
remote_write:
  - name: acme_backend
    url: https://acme.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [tenant]
        regex: acme

  - name: globex_backend
    url: https://globex.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [tenant]
        regex: globex
```

This limits outbound samples by **label value**; it **does not guarantee tenant isolation** if metrics are mislabeled, labels are overridden, or remote credentials have cross-tenant permissions. Where contractual/regulatory isolation is required, enforce strict boundaries across sender, credentials, receiver, and policy review.

### 5.6. When Not All Metrics Have `namespace`

`up` from static jobs, Node Exporter metrics, and Prometheus self-monitoring often **lack `namespace`**. Filtering all remote writes by `namespace=~"payments|checkout"` drops them, depriving the remote of **scrape health** signals.

Three design options:

1. **Do not send** those global metrics to the namespace-scoped backend, observing them locally or in a separate ops backend.
2. Assign an appropriate classification label at the **scrape stage** for targets meant for remote, then filter on that label.
3. Use a **second `remote_write`** for health/platform metrics with its own metric-name/job allowlist.

Never use `regex: '.*'` just to “let absent namespaces through” if your goal is a strict allowlist; that defeats the policy.

## 6. Filtering by Metric Name and Preserving Complete Metric Families

### 6.1. `__name__` for Counters and Gauges

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [__name__]
    regex: 'up|http_requests_total|node_memory_MemAvailable_bytes'
```

This is an exact allowlist of three metric names (for all series matching those names unless filtered elsewhere). Do **not** assume keeping one metric name means you kept every measurement needed to compute SLOs.

### 6.2. Classic Histograms Span **Multiple Metric Names**

A classic duration histogram typically emits:

```text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.2",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

If you keep only `http_request_duration_seconds_bucket`:

- You can still compute classic `histogram_quantile()` if **all buckets**, the `le` label, and needed raw samples stay intact.
- You lose `_sum`/`_count` needed for mean latency (`rate(_sum)/rate(_count)`) or verifying request counts.
- Teammates might wrongly assume the full histogram family moved remotely.

To keep the whole family:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

To also keep the request Counter:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
```

**Note:** a classic histogram normally has no bare metric named `http_request_duration_seconds`; that may be a **native histogram** or a different metric depending on instrumentation/SDK. Do not apply classic family regexes to native histograms expecting `_bucket`/`le`.

### 6.3. Native Histograms and Remote Write 1.0/2.0

A native histogram can be represented as **one histogram sample** under the base metric name rather than many float `_bucket` series. Whether native histograms cross remote write depends on:

- **Data type** and how Prometheus ingests it.
- Sender version and `send_native_histograms` setting under legacy protocol.
- `protobuf_message` (Remote Write 1.0 vs 2.0) and receiver support/negotiation.
- Whether the backend accepts native histograms, temporality, and exemplars.

For instance, if local has native histogram `http_request_duration_seconds`, the classic family allowlist above **will not match the base metric name**. Add the base name explicitly when needed:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|http_request_duration_seconds(_(bucket|sum|count))?'
```

This only filters the name—**it does not mean the receiver supports both histogram formats**. Verify data on the remote via queries, not just YAML validation.

### 6.4. Keeping Recording Rules Needed for Dashboards/SLOs

A local recording rule:

```yaml
groups:
  - name: api-rollups
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

The record name contains colons `:`, and can still be matched via `__name__`:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'job:http_requests:rate5m|up'
```

If remote receives only the recorded rate without raw `http_requests_total`, remote Grafana can graph rate by job, **but cannot drill down** by raw status/route/instance. That is a data tradeoff, not a Grafana bug.

### 6.5. Never Drop the `le` Label If Classic Quantiles Are Needed

A classic histogram bucket is identified by both `le` and other dimension labels. Configuring:

```yaml
# ANTI-EXAMPLE: risks breaking classic histograms.
- action: labeldrop
  regex: le
```

strips the **bucket boundary label** from every bucket in the histogram, collapsing them into identical labelsets. This breaks `histogram_quantile` and causes collisions/duplicate samples at the receiver.

Never use `labeldrop: le` for a “quick cardinality cut”; if histogram buckets are unwanted, drop the whole metric family by `__name__`, or create properly aggregated recording metrics and ship those instead.

### 6.6. Histogram Families and Exemplars: Estimate Cost from Real Data

A histogram with many buckets across `route`, `status`, and `instance` produces many series. Filtering can cut remote egress sharply, but consider:

- At what level do remote SLOs truly need p95/p99?
- Are `_bucket`, `le`, and `_sum`/`_count` all kept where drilldown is needed?
- Are exemplars (if used) configured on both sender and receiver?
- Can remote keep only aggregates while raw stays local for short-term debugging?

**Do not assume** all histograms are classic or all remote backends handle them identically; measure on your actual protocol.

## 7. Transforming Labels with `replace`, `labeldrop`, and `labelkeep`

### 7.1. `replace` to Standardize Labels **on the Remote Branch**

```yaml
remote_write:
  - name: standardized_remote
    url: https://standard.example.invalid/api/v1/write
    write_relabel_configs:
      - action: replace
        source_labels: [environment]
        regex: prod
        target_label: environment
        replacement: production

      - action: keep
        source_labels: [environment]
        regex: production
```

Local sample:

```text
http_requests_total{job="api",environment="prod"} 1200
```

on the remote branch becomes:

```text
http_requests_total{job="api",environment="production"} 1200
```

**The local sample is not changed** to `production` by write relabeling. This can cause label differences between local and remote queries, so document it in the contract and apply consistently across replicas.

### 7.2. Capture Groups and `replacement`

Suppose `namespace` looks like `prod-payments` and you want a new `team` label `payments`:

```yaml
- action: replace
  source_labels: [namespace]
  regex: 'prod-(.+)'
  target_label: team
  replacement: '$1'
```

For `namespace="prod-payments"`, `(.+)` captures `payments`. `namespace="staging-payments"` does not match, so the rule neither creates nor alters `team`.

**This is not a reliable team authorization scheme** since namespace names can change and are not authentication credentials. Use it only as a display label when ownership mapping is verified.

### 7.3. `labeldrop` Matches **Label Names**, Not Label Values

```yaml
- action: labeldrop
  regex: 'pod_uid|container_id'
```

This removes **two label keys**, `pod_uid` and `container_id`, from the remote labelset whenever present. It does **not** mean “drop samples where `pod_uid` has a certain value”.

Conversely, to drop samples from an `experiments` namespace:

```yaml
- action: drop
  source_labels: [namespace]
  regex: experiments
```

These two actions solve **very different problems**.

### 7.4. Dropping Labels Can Cause **Identity Collisions**

Suppose local has:

```text
http_requests_total{job="api",instance="api-1:8080",pod_uid="uid-1"} 100
http_requests_total{job="api",instance="api-1:8080",pod_uid="uid-2"} 200
```

If both series share timestamps and differ only by `pod_uid`, then `labeldrop: pod_uid` turns both into:

```text
http_requests_total{job="api",instance="api-1:8080"} ...
```

The remote receiver can no longer distinguish the two sources. Duplicate/out-of-order sample errors or corrupted data can follow. **`labeldrop` does not sum values**; it only deletes labels. This is especially dangerous when shipping Counters from multiple Pods while trying to “aggregate by service”.

If your goal is total requests/second by service, write a proper recording rule:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Then forward the **aggregated recorded series**. Never delete `instance`/`pod` labels expecting the backend to automatically `sum`.

### 7.5. `labelkeep` Retains Only Specified Label Names

```yaml
# DANGEROUS ANTI-EXAMPLE if metrics rely on other labels:
- action: labelkeep
  regex: '__name__|job|cluster|replica'
```

This rule **removes every label key not matching the list**. In a job with multiple instances, it strips `instance`, collapsing distinct time series into the same identity.

For histograms, it also removes `le`, breaking classic buckets. In multi-tenant setups, it can remove `tenant` and mix data across tenants. Thus `labelkeep` **requires far stricter label inventory and collision testing** than filtering samples with `keep`/`drop`.

### 7.6. Action Comparison Table

| Action | Matches On | Modifies or Drops What? | Risk |
|---|---|---|---|
| `keep` | Joined values of `source_labels` | Drops sample **if no match** | Can drop all remote data from missing labels or overly tight regex. |
| `drop` | Joined values of `source_labels` | Drops sample **if match** | Can accidentally drop critical metrics. |
| `replace` | Joined values of `source_labels` | Creates/updates a `target_label` | Can alter identity, cause collisions, or misroute tenant. |
| `labeldrop` | **All label names** | Deletes keys matching regex | Breaks uniqueness, strips `le`/tenant/replica. |
| `labelkeep` | **All label names** | Keeps only keys matching regex | Very easy to delete critical identity labels. |
| `hashmod` | Joined values of `source_labels` | Writes hash modulus to target label | Changes partition/ownership if keys change. |

All rules apply only to the **corresponding remote branch**. Local TSDB retains original labels prior to write relabeling.

### 7.7. `hashmod` for Sharding Remote Traffic — Distinct from Simple Allowlists

An illustrative sharding pattern:

```yaml
write_relabel_configs:
  - action: hashmod
    source_labels: [cluster, namespace, job, instance]
    separator: ';'
    modulus: 2
    target_label: __tmp_shard

  - action: keep
    source_labels: [__tmp_shard]
    regex: '0'
```

Idea: the same identity key hashes into one of two buckets; this branch receives bucket 0. For shard 1, use `regex: '1'` in another `remote_write` entry.

**Design warnings:**

- Never use this if a receiver is expected to hold **all metrics** and no other shard captures the other half.
- Missing/inconsistent keys skew distribution; changing hash keys or modulus moves series across shards, splitting query history.
- `__tmp_shard` is a temporary label you created; clean it up afterward if disallowed at the backend, **and test compatibility with your relabel implementation version**.
- Many remote storage systems already shard/replicate internally; do not manually partition samples at the sender without a clear requirement.

This is an advanced application of relabeling, **not a default choice** for cost reduction.

## 8. Two Remote Endpoints with Different Policies

### 8.1. Sending SLO Metrics to Long-Term Storage, Debug Metrics Elsewhere

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    replica: prom-a

remote_write:
  - name: slo_long_term
    url: https://slo-store.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m|job:http_5xx:ratio_rate5m|up'

  - name: infra_diagnostics
    url: https://infra-store.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [job]
        regex: 'node|prometheus'

      - action: drop
        source_labels: [__name__]
        regex: 'debug_.*'
```

Result:

- `slo_long_term` receives **a selected set of metric names** regardless of job, as long as names and any other conditions match.
- `infra_diagnostics` receives series with `job` `node` or `prometheus`, excluding `debug_*` metrics.
- A series may go to **both**, **one**, or **neither** endpoint.
- Local TSDB is unaffected by per-endpoint write relabel policies.

In the example, `job:http_5xx:ratio_rate5m` is an **illustrative recorded metric**, existing only if rules actually generate it.

### 8.2. Routing Verification Table

| Example Series | SLO Store | Infra Store | Reason |
|---|---|---|---|
| `job:http_requests:rate5m{job="api"}` | Yes | No | Name in SLO allowlist; job `api` not in infra. |
| `up{job="node"}` | Yes | Yes | Matches SLO name allowlist and infra job allowlist. |
| `node_cpu_seconds_total{job="node"}` | No | Yes | Matches infra job only. |
| `process_resident_memory_bytes{job="prometheus"}` | No | Yes | Not denied by `debug_*`, matching job. |
| `debug_cache_entries{job="node"}` | No | No | Infra denylist drops it; SLO metric name does not match. |
| `http_requests_total{job="api"}` | No | No | Exists only locally since neither endpoint forwards raw Counter. |

**Total outbound volume** does not equal unique local series, since a series may be duplicated to multiple endpoints. Each endpoint has its own queue, retries, and network usage.

### 8.3. Endpoint Without `write_relabel_configs`

```yaml
remote_write:
  - name: full_backup_remote
    url: https://full.example.invalid/api/v1/write

  - name: cost_reduced_remote
    url: https://compact.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'up|job:http_requests:rate5m'
```

The first endpoint **has no write relabel filter**, receiving all eligible samples per remote-write config/capabilities. The second receives only the allowlist.

Do not treat the first `remote_write` as a **guaranteed-RPO/RTO backup** merely because it receives all samples. Backup/DR requires verifying durability, retry windows, retention, receiver health, and restore procedures.

### 8.4. No “Reverse Copying” Samples Back to Local via Remote Write

`remote_write` is an **outbound path**, not a read path. Dropping a sample from the SLO endpoint leaves it locally and possibly at the infra endpoint, **without allowing the SLO backend to reach back into local TSDB** to fetch skipped samples.

`remote_read` (if configured) is a separate mechanism, and global query backends (Thanos-like/etc.) have their own semantics. Never assume adding `remote_read` fills gaps caused by write relabel drops inside the receiving backend.

## 9. Does Remote Filtering Solve Cardinality and Cost?

### 9.1. Three Separate Budgets to Measure

| Budget | Where It Occurs | How Much Does `write_relabel_configs` Help? |
|---|---|---|
| **Local Head/WAL/blocks** | Prometheus during scraping, rules, and ingest | **Does not reduce local ingestion** of existing samples. |
| **Remote-write CPU/RAM/queue/network** | Sender reading WAL, relabeling, shard queueing, HTTP sending | Dropping samples can cut network/queue work, though reading WAL/series metadata still has overhead. |
| **Remote ingest/storage/billing** | Receiver indexing, building blocks, storing samples | **Can drop substantially**, depending on billing model and actual ingested samples/metadata. |

A high-cardinality metric already written to local TSDB does not disappear locally when dropped before remote. Applying a filter **from now on** also **does not delete older remote data**; historical expiration at the receiver is governed by its own retention/deletion policy.

### 9.2. Estimating Sample Volume Before and After Filtering

Suppose:

```text
Local ingestion: 80,000 samples/s
  - API SLO metrics:         12,000/s
  - Node infra metrics:      18,000/s
  - High-cardinality debug:  35,000/s
  - Other metrics:           15,000/s
```

If remote forwards only SLO + infra, expected outbound volume is ~**30,000/s** vs 80,000/s local. Over one day:

```text
80,000 × 86,400 = 6,912,000,000 local samples/day
30,000 × 86,400 = 2,592,000,000 remote samples/day
Expected reduction: ~62.5% sample volume on one remote destination
```

These are **hypothetical calculations**, not measurements on a live system. Real numbers also reflect:

- Histogram samples and format-dependent overhead.
- Metadata/exemplars/created timestamps sent per protocol rules.
- Retries/duplicate requests and receiver deduplication.
- Extra samples produced by recording rules.
- Different local/remote retention durations.
- Label cardinality shifts throughout the day.

Do not assume **remote costs fall by exactly 62.5%**; many providers bill by active series, ingest volume, retention, queries, and storage tiers.

### 9.3. Reducing Samples/s Differs from Reducing Active Series

A rule might reduce samples/s without reducing **unique labelsets** at the remote—for instance, keeping one sample/series at a lower cadence. Conversely, dropping an entire metric family with millions of label combinations sharply cuts active series.

When designing policy, measure all five:

1. **Samples/sec:** outbound sample rate.
2. **Active series:** active labelsets at the remote.
3. **Series churn:** new labelsets per hour/day.
4. **Wire bytes:** compressed bytes sent over the network.
5. **Query count and samples scanned** at the remote.

### 9.4. Do Not Turn Cost Optimization into Broken SLOs

For example, dropping `http_request_duration_seconds_bucket` to save money when remote p95 latency SLOs rely on histograms breaks remote p95 dashboards and alerts. Determine:

- Which PromQL expressions run **on the remote**?
- Do they require raw Counters, classic buckets, native histograms, or only recorded aggregates?
- Are `cluster,service,le` or tenant labels preserved for accurate analysis?
- Must Grafana/Alertmanager still query remote if local Prometheus dies?

Preserve the **minimum data contract required for SLOs and incident investigation**, rather than dropping as much as possible.

## 10. HA Prometheus and the `replica` Label: Easy Double-Counting Pitfalls

### 10.1. Two Replicas Scraping the Same Targets

```text
Prometheus A: cluster=prod-a, replica=prom-a
Prometheus B: cluster=prod-a, replica=prom-b
                         │
                         ▼
                   Remote receiver
                         │
                         ▼
                Global query / Grafana
```

Both Prometheus instances maintain separate local TSDBs and scrape the same targets to reduce risk when one replica fails. Data sent remotely carries a **`replica` label** (if external labels are properly attached on the remote path).

If a remote query runs:

```promql
sum(rate(http_requests_total[5m]))
```

over both replicas without deduplication, total traffic is **double-counted**. Hiding `replica` in a Grafana legend **does not** deduplicate the data.

### 10.2. Never Use `labeldrop: replica` as a “Quick Dedup”

```yaml
# ANTI-EXAMPLE: not an HA dedup mechanism.
- action: labeldrop
  regex: replica
```

Two input streams:

```text
http_requests_total{cluster="prod-a",job="api",replica="prom-a"} ...
http_requests_total{cluster="prod-a",job="api",replica="prom-b"} ...
```

collide in identity once the label is stripped, causing the receiver to receive samples from two writers with differing or identical timestamps and risking out-of-order/duplicate errors. **Dropping a label performs no aggregation or best-sample selection.**

If the backend supports HA dedup or a replica-aware query layer, configure the **backend's proper mechanism**. For instance, query-layer dedup relies on `cluster`/`replica` labels and timestamp assumptions; do not strip them at the sender.

### 10.3. `replica` May Be Required on Both Sides

One remote backend stores each replica separately and deduplicates at query time via `replica`; another performs HA ingestion dedup before storing. Implementation varies by provider. Therefore:

- Check whether the backend **supports HA dedup**.
- Check where `cluster` and `replica` are attached.
- Check whether one or two writers send the same series identity.
- If using `write_relabel_configs` to filter by replica, explain how dropping one replica from remote still satisfies HA.
- Test a single-replica outage in the lab and confirm no SLA-violating gap appears remotely.

### 10.4. Filtering by Replica Can Defeat HA Benefits

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [replica]
    regex: prom-a
```

If A and B share this config with distinct external labels, only **A's samples** pass. When A fails, B still scrapes locally **but ships nothing remotely**, leaving remote without failover data. Never write such a rule if remote ingestion HA is required.

### 10.5. Multi-Tenant and HA Label Collisions

Never drop `tenant`, `cluster`, or `namespace` when needed to guarantee uniqueness/ownership. Two environments can reuse `job="api"` and `instance="10.0.0.4:8080"`; stripping `cluster` merges them into one identity.

Labels dismissed as “extra metadata” on one dashboard can be **essential partition keys** at the remote backend.

## 11. Remote-Write Queues, WAL, and Outbound Health Monitoring

### 11.1. Queue Flow

```mermaid
flowchart LR
  A["Local TSDB WAL"] --> B["Remote-write WAL reader"]
  B --> C["Per-remote sample selection / relabel"]
  C --> D["Queue shards"]
  D --> E["Batch + HTTP + retry"]
  E --> F["Remote endpoint"]
```

Each remote destination manages its own queue and outbound path. Per Prometheus's Remote write tuning docs:

- The WAL reader reads new samples to prepare for sending.
- Samples distribute across multiple shards for parallel delivery.
- If one shard backs up and fills its queue, reading WAL into shards can block, creating backlog.
- When a remote outage outlasts available WAL retention, **unsent samples can be lost**, with no infinite guarantee of eventual replay.

Always distinguish **intentional relabel drops** from **unintended data loss from queue/receiver errors**.

### 11.2. Core Observation Metrics

Verify exact metric names and labels on `/metrics` of **your running Prometheus version**:

```promql
# Samples waiting in remote-write shards:
prometheus_remote_storage_samples_pending

# Samples sent successfully (counter):
rate(prometheus_remote_storage_succeeded_samples_total[5m])

# Failed / retried send attempts (counters, version-dependent):
rate(prometheus_remote_storage_failed_samples_total[5m])
rate(prometheus_remote_storage_retried_samples_total[5m])

# Samples dropped prior to send, possibly with reason label:
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Compressed bytes sent per second:
rate(prometheus_remote_storage_bytes_total[5m])

# Active shards:
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
```

**Important:** remote storage metric names change across releases; some exporters/older builds use `samples_total`, `samples_failed_total`, `samples_dropped_total` with `remote_name`/`url`/`reason` labels. The expressions above are **investigation hints**, not guarantees every version exposes those exact names.

### 11.3. “Dropped Data” Has Multiple Causes

In some Prometheus versions, `prometheus_remote_storage_samples_dropped_total` carries a `reason` label, distinguishing relabel drops from samples that are too old. Do not sum all dropped samples and assume “failure”: after deploying an allowlist, **a jump in relabel drops is expected**.

Classification:

| Signal | Potentially Normal? | What to Check |
|---|---|---|
| Dropped by `write_relabel_configs` | **Yes** under matching allowlist/denylist | Are contract-required samples still kept? |
| Dropped due to WAL reference/too old | Usually **unexpected** | Queue lag, outages, restarts, retention/retry window. |
| Failed sends rising | No if sustained | Receiver 4xx/5xx, auth, network, quotas. |
| Retries rising | Possible briefly | Frequency, queue backlog, retry limits. |
| Pending samples rising steadily | No if sustained | Sender CPU/RAM, shards, remote ingestion throughput. |
| Remote query missing series | Could be filter **or** error | Compare local labels, effective config, receiver query. |

### 11.4. Remote Queue Lag via Timestamps

When Prometheus exports the corresponding metrics:

```promql
# Latest Unix seconds timestamp successfully sent from queue.
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

A common expression for **age of the last sent sample**:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Caution:** a very tight filter branch might have **zero valid samples to send** for a long stretch. In that case, a large timestamp age does not indicate queue failure. Compare against the **expected post-filter** stream, not total local ingestion.

If queue highest timestamp and highest received timestamp metrics exist, you can compare **input → output** delay at that endpoint, though exact metric names/labels depend on version.

### 11.5. WAL Is Not an Infinite Buffer

Per the remote-write tuning docs, a long outage can cost the sender unsent samples once the WAL checkpoints/compacts and old data is no longer readable by the queue. Never promise “`remote_write` guarantees exactly-once delivery” merely because of the WAL and retries.

To quantify outage tolerance, know:

- Local ingest rate and post-filter retained rate.
- WAL/Head retention and queue recovery capacity.
- Shards, capacity, and retry behavior.
- Receiver rate limits/quotas, network, and backpressure.
- If the receiver requires ordered samples, out-of-order risk after label/dedup changes.

**Filtering to reduce traffic will not fix broken receiver auth/TLS.** Never hide a broken receiver by dropping 99% of metrics just to keep queues from growing.

### 11.6. Minimum Monitoring Table per Endpoint

| Panel/Alert | Unit | What to Understand |
|---|---|---|
| In samples/s vs successfully sent samples/s | Samples/s | Expect difference per filter; sent need not equal total local ingest. |
| Dropped by reason | Samples/s | Intentional relabel or data loss? |
| Samples pending | Samples | Is the queue backing up? |
| Latest sent sample age | Seconds | Is destination receiving recent samples, assuming samples pass filter? |
| Failed/retried samples rate | Samples/s | Endpoint/protocol/network errors? |
| Compressed bytes/s | Bytes/s | Forecast network cost. |
| Shards desired/current | Shards | Is throughput capped? |
| Remote query presence | Boolean or series count | Do contract metrics actually reach the destination? |

Never set an alert “sent samples < local ingested samples” when **intentionally filtering** 70% of data: it will fire constantly even when the pipeline works properly.

## 12. Verifying Filters Before Shipping Production Data

### 12.1. `promtool check config` — Checks Syntax, Not Intent

Suppose you save an illustrative config as `prometheus.yml`:

```bash
promtool check config prometheus.yml
```

The command validates schema and syntax of the Prometheus config (and related resources per mode). It **cannot know**:

- Whether runtime `job` is `api` or `api-server`.
- Whether destination queries need `le`.
- Whether a regex drops all samples because an external label is missing.
- Whether the receiver supports Remote Write 1.0 or 2.0.
- Whether credentials/TLS/namespace/tenant policies at the receiver are valid.
- Whether two input series collapse to the same identity after `labeldrop`.

A **syntactically valid** YAML file can still send **0 samples** or collide labels on the remote.

### 12.2. Do Not Use `promtool test rules` to Test `write_relabel_configs`

`promtool test rules` is a unit tester for **recording/alerting rules**. It is **not** a simulator for `remote_write[].write_relabel_configs` and does not prove which samples ship to a receiver.

Likewise, `promtool check service-discovery` helps inspect **target discovery and target relabeling** of a scrape job, not post-ingestion remote write outcomes.

To test write relabeling **for real**, use a test environment with:

1. A test Prometheus configured with the filter.
2. A test remote-write receiver able to ingest and query samples.
3. Deliberately crafted input series covering **match**, **no-match**, **missing-label**, and **collision** cases.
4. Comparison of local queries, receiver queries, and remote-write queue metrics.

### 12.3. Input / Expected Output Test Matrix

Example filter:

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: production

  - action: keep
    source_labels: [job]
    regex: 'api|node'

  - action: drop
    source_labels: [__name__]
    regex: 'go_.*'
```

Test cases:

| `__name__` | `environment` | `job` | Expected on Remote? |
|---|---|---|---|
| `http_requests_total` | production | api | **Yes** |
| `node_memory_MemAvailable_bytes` | production | node | **Yes** |
| `go_gc_duration_seconds` | production | api | **No**, dropped at last rule |
| `http_requests_total` | staging | api | **No**, environment |
| `http_requests_total` | production | billing | **No**, job |
| `up` | absent | node | **No**, missing environment |
| `http_requests_total` | `production` | absent | **No**, empty job |

When both local and receiver queries return a metric, compare **labels**, **timestamps**, and **values**, not just presence. With external labels, remote may carry extra `cluster/replica` relative to local.

### 12.4. Avoid Changing Many Variables at Once

During a rollout, if you simultaneously change:

- Allowlist regexes.
- `protobuf_message` Remote Write 1.0 → 2.0.
- `queue_config.max_shards`.
- Receiver endpoint/tenant ID.
- External labels.
- Histogram format.

then isolating the cause of missing data becomes nearly impossible. Change **one measurable decision group at a time**, keeping before/after baselines and a rollback plan.

### 12.5. Setting Up a Canary Receiver

Test architecture:

```mermaid
flowchart TD
  A["Local Prometheus scraping"] --> B["Primary remote_write: old policy"]
  A --> C["Canary remote_write: new policy"]
  B --> D["Production backend"]
  C --> E["Scoped test backend"]
  E --> F["Query to compare labelsets and samples"]
```

Where two destinations are feasible, deploy the new rules to a **canary remote** with a selected metric set and a low-privilege test receiver. Only adjust the production route after confirming data completeness, cost, and labels.

**Load note:** adding a canary `remote_write` adds queue/network/CPU load; monitor Prometheus resources. If the environment forbids multiple remote entries, run a **separate test Prometheus** scraping mock targets into a lab receiver.

### 12.6. Inspect Effective Config via the Prometheus API

```bash
# Config loaded and accepted on a lab Prometheus.
curl -fsS http://localhost:9090/api/v1/status/config

# Flags, version, and targets to verify environment.
curl -fsS http://localhost:9090/api/v1/status/flags
curl -fsS http://localhost:9090/api/v1/targets
```

Verify rules appear under the **right remote entry** in the **right order**; do not rely solely on the file you edited if the server has not reloaded, Helm/Operator has not reconciled, or the server uses a different config path.

Reloading via `/-/reload` requires `--web.enable-lifecycle` and securing the admin endpoint; never expose it publicly:

```bash
# Example only for an authorized lab Prometheus.
curl -X POST http://localhost:9090/-/reload
```

Immediately after reload, check logs, effective config, and sender metrics. If config is invalid, Prometheus normally rejects the reload, so do not blindly assume the UI reflects your newly saved file.

### 12.7. Comparing Local and Remote Queries

**Local Prometheus**:

```promql
count by (job, environment) (http_requests_total)

count by (job) (
  node_memory_MemAvailable_bytes
)
```

**Remote backend**:

```promql
count by (job, environment) (http_requests_total)

count by (job) (
  node_memory_MemAvailable_bytes
)
```

Compare results at the **same query timestamp** in the right tenant/backend; account for remote-write ingestion lag, added external labels, and possible HA duplicate series. If a metric is intentionally filtered out, **present locally / absent remotely** is expected.

### 12.8. Before/After Snapshot

Record a small table in the change ticket:

| Metric | Before | Expected After | Measured After |
|---|---:|---:|---:|
| Local ingest samples/s | 80,000 | 80,000 | (measured) |
| Remote sent samples/s | 80,000 | 30,000 | (measured) |
| Dropped-by-relabel samples/s | 0 | ~50,000 | (measured) |
| Remote pending | steady | steady | (measured) |
| SLO required metrics on remote | complete | complete | (queried) |
| Unique remote series/tenant | baseline | lower | (measured) |
| Local disk/Head cardinality | baseline | similar | (measured) |

These are **illustrative hypothetical numbers**; never treat this table as a universal benchmark because metric names, sample accounting, and billing vary by provider.

## 13. Safe Rollout and Rollback Process

### 13.1. Review the Data Contract Before Acting

At minimum, agree on:

- Which destination receives the data and under what permissions?
- Which metric names/labels are **mandatory for SLOs, alerts, and dashboards**?
- Raw vs recorded metrics — is drilldown needed?
- If a target vanishes, will the receiver still have `up`/inventory metrics to detect it?
- Are classic histogram `le`, `_sum`/`_count` required?
- Is retention longer than local; can dropped-data mistakes be recovered before local expires?
- Which source is authoritative for `environment`, `cluster`, and `tenant`?
- Who approves no longer sending specific data to remote?

### 13.2. Recommended Rollout Sequence

1. **Inventory:** list queries/alerts/consumers relying on the remote backend.
2. **Baseline:** measure local ingestion, remote sent/pending/dropped/retries, remote query presence.
3. **Define policy:** choose allowlist or denylist, documenting reasons per group.
4. **Review labels:** check `__name__`, external labels, identity keys, and missing-label regexes.
5. **Validate syntax:** run `promtool check config` on the candidate config.
6. **Run controlled test:** ship to a lab/canary receiver, verify the input/output matrix.
7. **Staged rollout:** deploy to a subset of senders or endpoints when architecture permits.
8. **Observe:** monitor the first 5–30 minutes and subsequent hours for scheduled workload shifts.
9. **Compare:** check local and remote queries at the same timestamp, measure volume reduction.
10. **Document:** update dashboards, recording rules, and runbooks to reflect the data contract.
11. **Rollback if needed:** revert to prior config via controlled change management; verify sender metrics/receiver.
12. **Review gaps:** samples filtered out under a misconfigured policy **are not automatically “re-sent”** merely by rolling back.

### 13.3. Rollback Does Not Restore Previously Filtered History

Suppose between 12:00 and 13:00 a bad `keep` stops the SLO backend from receiving `job:http_requests:rate5m`. At 13:05 you fix the config:

- From when the new policy takes effect, matching samples **resume shipping**.
- Samples dropped by `write_relabel_configs` during 12:00–13:00 generally **do not replay** because the WAL reader already processed and discarded them.
- Local TSDB still holds them until local retention expires; backfilling (if feasible) requires a separate receiver/provider-supported workflow handling format, identity, and timestamps.

**Never claim “rollback is enough to recover the data.”** When changing remote filters, pair your rollback plan with an assessment of **historical remote data loss risk**.

### 13.4. How to Respond When the Canary Shows Missing Data

1. Check whether the remote backend received **any metrics** during the test window.
2. Check `remote_write.name`, URL, auth, and TLS.
3. Compare local labels against labels **post-external-labels** (if observable at receiver).
4. Trace each `keep` in order; never assume rules are OR.
5. Ensure `__name__` allowlist includes exact metric names, including histogram families.
6. Ensure `cluster,tenant,replica,le,instance` were not dropped causing collisions.
7. Inspect pending/retries/failed and `reason` on dropped metrics to separate intentional filtering from transport errors.
8. If root cause is unclear within the time box, roll back and log the remote gap.

### 13.5. Change Plans Must Have an Owner

Assign explicit owners for:

- **Sender policy** and config version.
- **Remote receiver** (tenant/namespace/retention).
- **Dashboard/SLO consumers**.
- **Rollback and incident observation**.
- **Credential security** (never commit tokens to Markdown/public repos).

One team should not optimize remote costs without notifying other teams whose production alerts depend on remote data.

## 14. Security and Limitations of Relabel Filtering

### 14.1. Label Filtering Is Not Tenant Authentication

`write_relabel_configs` **selects/prunes data by label values**; it does not verify user identity or logical sample provenance. An exporter or pipeline can emit a wrong `tenant` label, and a `replace` rule can accidentally route data into the wrong tenant.

For access control:

- Use separate URLs/credentials per tenant where required.
- Require the receiver to verify authorization and enforce tenant boundaries.
- Restrict sender permissions; avoid one token writing to all tenants unnecessarily.
- Ensure TLS and manage certificate/secret rotation.
- Enforce policy checks on mappings between scrape targets, namespaces/clusters, and tenants.

### 14.2. Do Not Treat `labeldrop` as Absolute Sensitive-Data Redaction

Suppose samples carry `user_email` or `customer_id` labels. Dropping them in write relabeling prevents sending those keys to that endpoint, yet:

- They are **already stored in local TSDB and WAL**.
- They may already have shipped to another endpoint, backup, or logs.
- Exporters might introduce new labels later.
- Sensitive data should never be placed into metric labels in the first place.

The right fix is **designing instrumentation without sensitive/high-cardinality labels**, combined with RBAC, auditing, and retention. Remote relabeling is only a secondary safeguard.

### 14.3. Do Not Accidentally Drop Critical Health Metrics

If remote also powers SRE alerting, do not strip `up`, self-monitoring metrics, blackbox probe metrics, or “missing-data” sentinels without a replacement plan. If you remote-write only SLO metrics, what alerts when **zero SLO data arrives**? Place watchdogs/expected-inventory/telemetry-health checks on a reliable pipeline.

### 14.4. Do Not Abuse `replace` to Rewrite Tenant/Cluster Labels

```yaml
# ANTI-EXAMPLE: risks collapsing all series into one tenant.
- action: replace
  target_label: tenant
  replacement: shared
```

Without tight `source_labels`/`regex` conditions, such a `replace` alters identities broadly. Collapsing labels cannot replace **multi-tenant isolation** and can cause collisions. If normalization is necessary, govern mappings with reviews and tests.

### 14.5. Protocol Config Does Not Fix Data Leaks

Remote Write 2.0 offers metadata/native histogram and efficiency advantages over 1.0 in many cases, but **choosing a protocol does not guarantee correct filtering**, tenant security, or lower cardinality. Before changing `protobuf_message`, confirm receiver support, check counters/metadata/exemplars/histograms, and roll out separately from filter policy changes.

## 15. Diagnosing When Local Has Data But Remote Does Not

### 15.1. Common Error Table

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| After rollout, zero metrics arrive at remote | Conflicting `keep` rules; regex missing-label issue; endpoint/auth error | Trace each rule, inspect local labels, queue metrics, receiver query. |
| `keep regex: 'api'` skips `api-server` | Regex is full-string anchored | Use `api.*` to keep prefixes, or list exact names. |
| `keep` set yet staging still ships | `regex: '.*'`; wrong label; external label overridden | Check effective config and post-external labels. |
| Filtering `__meta_kubernetes_namespace` has no effect | Discovery metadata already stripped before write relabel | Copy to `namespace` in `relabel_configs` before scraping. |
| Two `keep` rules for api/node yield empty remote | Two AND rules on same label cannot both match | Combine into regex `api|node`. |
| Remote samples show `cluster` absent locally | `external_labels` added on remote path | Compare labels at same time, recall external label semantics. |
| Classic p95 stops computing | Dropped `_bucket` or `le` label | Keep bucket family and `le`; test `histogram_quantile`. |
| Remote mean latency stops computing | Kept only `_bucket`, dropped `_sum`/`_count` | Keep full family if mean is needed. |
| Native histogram missing remotely | Allowlist covers classic names only, or receiver lacks NH support | Check base metric name, protocol, NH capability. |
| Local alerts work, remote dashboards blank | `write_relabel_configs` drops on remote only | Check data contract; roll back/backfill if feasible. |
| Remote slow/losing data despite valid filter | Queue backlog, 4xx/5xx, auth/TLS, throttling | Pending, failed, retries, latest sent timestamp, logs. |
| `samples_dropped_total` rising | Intentional relabel or too-old/reference error | Break down by `reason` per version; check expected rate. |
| Two replicas double remote traffic | HA streams undeduplicated | Check cluster/replica and backend ingest/query dedup. |
| After `labeldrop`, receiver reports duplicate/out-of-order | Identity label `instance`/`pod`/`replica` stripped | Restore unique labels; aggregate via recording rules. |
| Only one remote endpoint missing data | Endpoint-specific rules or receiver-specific errors | Compare per `remote_write[].name` and metric label `remote_name`. |
| Local TSDB still huge after cutting remote traffic | Write relabel runs post-local ingest | Cut cardinality pre-ingest or adjust local retention. |
| Remote still shows dropped metric | Historical data remains in remote retention | Query range post-change and separate old/new samples. |
| Disabling filter does not fill old remote gap | Previously dropped samples do not replay | Plan separate backfill if backend supports it. |
| Filtering by namespace drops `up` | Static/node metrics lack namespace | Add separate health remote or label appropriately. |
| Dropping debug label still raises remote bill | Active series/churn/remote metadata billed differently | Measure actual series/bytes/queries, not samples/sec alone. |

### 15.2. Diagnostic Triage Flow

```mermaid
flowchart TD
  A["Remote missing metric X"] --> B{"Local PromQL has X?"}
  B -->|No| C["Investigate scrape / metric_relabel / rules / TSDB"]
  B -->|Yes| D{"Does X match all write_relabel rules?"}
  D -->|No| E["Dropped by policy; review data contract"]
  D -->|Yes| F{"Remote-write queue/HTTP errors?"}
  F -->|Yes| G["Auth/TLS/network/receiver/quota/retries"]
  F -->|No| H["Check tenant, labels, time range, HA dedup, receiver"]
```

Always ask first: **absent because intentionally filtered, or absent because shipping failed?** Checking only `up==0` cannot answer that.

### 15.3. Step 1 — Verify Locally

```promql
# Is raw Counter present for job api?
http_requests_total{job="api"}

# Is recorded rate present to ship?
job:http_requests:rate5m

# Are sender self-monitoring metrics present?
prometheus_remote_storage_samples_pending
```

If missing locally, `write_relabel_configs` is **not the primary cause**. Inspect scraping/discovery, `metric_relabel_configs`, local retention, rules, or metric names.

### 15.4. Step 2 — Trace Exact Labels Entering Remote Filtering

Check:

- Metric name `__name__`.
- `job`, `instance`, and actual source labels.
- Whether `external_labels` are added remotely or shadowed by existing local labels.
- Whether `__meta_*` still exist (normally no).
- Joined string of `source_labels` with `separator` and anchored regex.

Trace each sample line through **input → rule 1 → rule 2 → output**; that is far more reliable than eyeballing regexes.

### 15.5. Step 3 — Verify Queue/Receiver

If the sample passes filtering:

1. Confirm `remote_write.name` and URL point to the intended destination.
2. Check pending/failed/retried/dropped-by-reason metrics.
3. Inspect sender/receiver logs for that time window.
4. Check receiver authentication, tenant headers, quotas, and backend write health.
5. Query remote using the **same time range, label scope, and query type**, accounting for lag and external labels.

Never test by putting real tokens in a curl command saved to shell history. Use your secret management system.

### 15.6. Step 4 — Check for Colliding Series

If using `labeldrop` or `replace`:

- List **all series-distinguishing labels** before and after.
- Check whether any two distinct raw series collapse to the same identity.
- Check whether metric families still retain `le`/`quantile`/`replica`/`tenant`.
- Check receiver logs for out-of-order, duplicate timestamp, or too-old sample errors.
- If data collided, restore the distinguishing labels and fix aggregation logic rather than picking an arbitrary sample.

### 15.7. Step 5 — Verify Rollout Effect and History

A filter change may be merged in Git while Prometheus **has not reloaded**. Conversely, Prometheus may have reloaded while the receiver still retains historical metrics predating the change.

To avoid confusion:

- Log the exact UTC timestamp the new config took effect.
- Compare remote queries **before and after that timestamp**.
- Track counts/latest samples of the filtered metrics.
- Confirm the dashboard queries the right remote datasource, cluster, and tenant.

**Intentional data drops before remote** must be recorded as a **retention/data-contract change**, never quietly blamed on a UI bug.

## 16. Four Reference Configs by Operational Scenario

### 16.1. Pattern A — Allowlist Critical Metric Names

```yaml
remote_write:
  - name: core_slo
    url: https://core-slo.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'up|http_requests_total|http_request_duration_seconds_(bucket|sum|count)'
```

Characteristics: new metrics are **excluded by default**, easy to review. Drawback: must update when instrumentation adds metrics or migrates classic → native histograms. Use when the backend requires a tight dataset.

### 16.2. Pattern B — Keep Production and Drop Expensive Metrics

```yaml
remote_write:
  - name: production_baseline
    url: https://production.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: production

      - action: drop
        source_labels: [__name__]
        regex: 'debug_.*|experimental_.*'
```

Characteristics: forwards all production metric names except denied prefixes. Drawback: new metrics automatically flow to remote, and jobs missing `environment` are dropped. Monitor remote cardinality and enforce new-label reviews.

### 16.3. Pattern C — Forward Only Specific Namespaces in a Cluster

```yaml
global:
  external_labels:
    cluster: prod-a

remote_write:
  - name: application_metrics
    url: https://applications.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [cluster]
        regex: prod-a

      - action: keep
        source_labels: [namespace]
        regex: 'payments|checkout'
```

Characteristics: sends only metrics carrying those `namespace` values. Drawback: Node Exporter/self-monitoring metrics lacking `namespace` are dropped; use a separate health backend or label per data contract.

### 16.4. Pattern D — Ship Recording Rules, Omit High-Cardinality Raw Debug

```yaml
remote_write:
  - name: summary_remote
    url: https://rollups.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m|job:http_errors:rate5m|job:http_error:ratio_rate5m'
```

Characteristics: remote holds rollups precomputed by local recording rules. Drawbacks:

- No raw request/status/route/instance labels for remote drilldown.
- If a recording rule stops evaluating, remote loses the entire SLO series even though local raw data exists.
- Labels in recorded metrics must preserve `cluster`, `job`, `service`, `tenant` per contract.
- Remote cannot accurately reconstruct a histogram distribution from a single precomputed p95.

In many cases, also keep `up`, data-freshness metrics, or a watchdog alongside recorded metrics.

## 17. Maintaining Consistency Between Remote Filters and Recording/Alerting Rules

### 17.1. Recording Rules Still Run on Local Raw Data

If:

```yaml
remote_write:
  - name: rollups
    url: https://rollups.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__name__]
        regex: 'job:http_requests:rate5m'
```

then the local recording rule:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

continues running normally as long as raw `http_requests_total` is in the **local TSDB**. `write_relabel_configs` does not remove the raw Counter from the local query engine.

### 17.2. However, Global Queries on Remote See a Narrower Dataset

If remote Grafana tries:

```promql
rate(http_requests_total[5m])
```

it may return **No data**. Operators must recognize the metric was **intentionally dropped**, rather than blaming the exporter.

Document the data contract:

```text
Local:
  - Full http_requests_total, histograms, instance/route/status labels.

Remote rollups:
  - job:http_requests:rate5m by cluster/job.
  - No raw Counter, no instance-level drilldown.
```

### 17.3. Remote Alerting Needs Independent Telemetry Checks

If remote alerting rules depend on `job:http_requests:rate5m`, at least three causes can silence output:

1. The local recording rule stopped producing samples.
2. `write_relabel_configs` stopped keeping the recorded metric.
3. The queue/receiver failed to deliver/accept samples.

A threshold alert on rate can go silent when the metric vanishes. Add a **telemetry presence alert** (or monitor queues/expected data) where visibility exists; do not assume a single cluster-wide `absent()` pinpoints every missing job.

### 17.4. Never Drop Labels to “Force” a Metric into an Aggregate

`labeldrop: instance` is not equivalent to:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

These are completely different operations: stripping an identity label vs **summing according to Counter rate semantics**. To ship service-level totals, build a proper local recording rule and allowlist the recorded name outbound.

## 18. Practice Exercises with Solutions

**Assumptions for exercises:** local Prometheus successfully ingests the stated samples, `write_relabel_configs` affects only its own remote destination, regexes are full-string anchored RE2, and missing labels evaluate as empty strings. Remote URLs are hypothetical and do not require a live receiver to solve logically.

### 18.1. Exercise 1 — `keep` by Job Name

Filter:

```yaml
- source_labels: [job]
  regex: api
  action: keep
```

Three samples:

```text
http_requests_total{job="api",instance="a"} 100
http_requests_total{job="api-server",instance="b"} 200
up{job="node",instance="c"} 1
```

**Question:** which sample goes to remote?

**Solution:** only `job="api"`. `regex: api` is full-string anchored and does not match `api-server`. `job="node"` does not match either. All three samples remain in local TSDB because filtering occurs post-ingestion.

### 18.2. Exercise 2 — Two `keep` Rules Do Not Form OR

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [job]
    regex: api
  - action: keep
    source_labels: [job]
    regex: node
```

**Question:** do samples with job `api` or `node` pass through?

**Solution:** no. A sample must satisfy both rules sequentially, and a single `job` value cannot be both `api` and `node`. Fix:

```yaml
- action: keep
  source_labels: [job]
  regex: 'api|node'
```

### 18.3. Exercise 3 — Combining `keep` and `drop`

```yaml
write_relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: production
  - action: drop
    source_labels: [__name__]
    regex: 'debug_.*'
```

**Question:** do `http_requests_total{environment="production"}` and `debug_queue_depth{environment="production"}` ship remotely?

**Solution:** `http_requests_total` is kept (`production` matches, name lacks `debug_` prefix). `debug_queue_depth` is dropped by the second rule. Staging metrics or metrics lacking `environment` are dropped by the first rule.

### 18.4. Exercise 4 — Missing Label Case

```yaml
- action: keep
  source_labels: [namespace]
  regex: '.*'
```

**Question:** will a series lacking the `namespace` label be dropped?

**Solution:** not necessarily. A missing label is treated as the empty string, and `.*` matches the empty string. To require a non-empty namespace, use `regex: '.+'`. To restrict to approved namespaces, use specific names like `payments|checkout`.

### 18.5. Exercise 5 — Multiple Labels Joined by Semicolon

```yaml
- action: keep
  source_labels: [environment, job]
  regex: 'production;(api|node)'
```

**Question:** which of the four pairs `production/api`, `production/billing`, `staging/node`, `production/node` pass?

**Solution:** `production/api` and `production/node`. Source values are joined with `;` in the declared order; regex matches the whole string. The other two fail to match.

### 18.6. Exercise 6 — Filtering by `__name__`

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_requests_total|up'
```

**Question:** is this filtering by the `job` label?

**Solution:** no. `__name__` is the special label holding the metric name. This filter keeps all series named `http_requests_total` or `up` regardless of job (unless other rules exist). To add a job condition, add another `keep` on `job`.

### 18.7. Exercise 7 — Why Is Classic Histogram p95 Missing?

A remote filter keeps only:

```yaml
- action: keep
  source_labels: [__name__]
  regex: http_request_duration_seconds_sum
```

**Question:** can classic histogram p95 be computed remotely from `_sum` alone?

**Solution:** no. `histogram_quantile` on classic histograms requires **`_bucket` series and the `le` label**, not just the duration sum. To compute both mean and quantiles, keep `http_request_duration_seconds_(bucket|sum|count)` and `le`. Or ship a meaningful pre-recorded quantile, understanding it cannot reconstruct raw histograms.

### 18.8. Exercise 8 — Native Histogram Blocked by Classic Allowlist

Local has native histogram `http_request_duration_seconds`. Filter:

```yaml
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

**Question:** is the base native histogram metric retained?

**Solution:** no, because `__name__="http_request_duration_seconds"` does not match a regex requiring suffixes. Add the base name to the allowlist **and verify receiver/protocol native histogram support**; keeping the name alone fails if the backend cannot handle the format.

### 18.9. Exercise 9 — At What Stage Was Namespace Metadata Lost?

Config:

```yaml
remote_write:
  - url: https://scoped.example.invalid/api/v1/write
    write_relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_namespace]
        regex: payments
```

**Question:** why are all Pods in `payments` dropped?

**Solution:** `__meta_kubernetes_namespace` is an internal **service discovery/target relabeling** label no longer present on samples entering remote write. Copy it into a regular `namespace` label inside `scrape_configs[].relabel_configs`, then filter `source_labels: [namespace]` remotely.

### 18.10. Exercise 10 — Does `labeldrop` Filter Samples or Delete Labels?

```yaml
- action: labeldrop
  regex: 'container_id|pod_uid'
```

**Question:** does this rule drop all samples where `pod_uid` exists?

**Solution:** no. It deletes **two label names** from each labelset on the remote branch; it does not drop samples by label value. If those two labels distinguish series, collisions can occur. To drop samples based on label values, use `action: drop` with `source_labels`.

### 18.11. Exercise 11 — Identity Collision After Dropping `instance`

Two series:

```text
http_requests_total{job="api",instance="api-1"} 100
http_requests_total{job="api",instance="api-2"} 200
```

**Question:** does `labeldrop: instance` automatically sum them into one `job="api"` Counter with value 300?

**Solution:** **no**. It causes the two series to share the same identity, leading to duplicate/out-of-order errors or corrupted data rather than aggregation. To compute requests/s per job, use `sum by(job)(rate(http_requests_total[5m]))` in a recording rule and ship the recorded metric.

### 18.12. Exercise 12 — External Labels and Cluster Filtering

Local metric lacks `cluster`. `global.external_labels.cluster=prod-a` and `write_relabel_configs` has:

```yaml
- action: keep
  source_labels: [cluster]
  regex: prod-a
```

**Question:** does the remote filter see `cluster`?

**Solution:** **yes**, because write relabeling applies **after external labels**. However, if the local sample already had `cluster="prod-b"`, do not assume the external label overwrites it. Inspect the actual final labelset and contract.

### 18.13. Exercise 13 — Two Remote Endpoints with Different Datasets

Remote A has `keep __name__='up|job:http_requests:rate5m'`; remote B has `keep job='node|prometheus'`. Evaluate three series:

```text
up{job="node"}                         1
job:http_requests:rate5m{job="api"}   120
node_cpu_seconds_total{job="node"}    700
```

**Solution:** `up{job="node"}` goes to **both A and B**; recorded rate `job=api` goes only to **A**; node CPU Counter goes only to **B**. Local retains all three. Each endpoint has an independent policy; A's filter never alters B.

### 18.14. Exercise 14 — Does Cutting Remote Traffic Shrink Local TSDB?

A Prometheus ingests 100,000 samples/s and uses write relabeling to ship only 10,000/s. Can you expect `prometheus_tsdb_head_series` to drop by 90%?

**Solution:** no. Local Head/WAL still ingests all samples surviving `metric_relabel_configs`. Write relabeling modifies only the remote branch; local Head cardinality does not shrink. To shrink local, adjust instrumentation and pre-ingestion stages.

### 18.15. Exercise 15 — Is Rising `samples_dropped_total` Always an Error?

After applying denylist `debug_.*`, remote dropped samples/s rises from 0 to 40,000, while pending stays stable and SLO metrics keep arriving.

**Solution:** not necessarily an incident. Drops caused by `write_relabel_configs` may be **intended by policy**. Verify the dropped `reason` per version, match against expected rates, check the remote query contract, and monitor failed/retried samples. If drops stem from `too_old` or reference errors, investigate.

### 18.16. Exercise 16 — `replica` and HA

Prometheus A and B have `replica="prom-a"` and `replica="prom-b"`. Wanting to prevent double-counting, the team adds:

```yaml
- action: labeldrop
  regex: replica
```

**Solution:** **invalid as a dedup mechanism**. Dropping the label causes A/B series to share identical labelsets, producing duplicate/out-of-order errors or corrupted semantics. Use backend/query-layer HA dedup, keeping `replica` when required by contract.

### 18.17. Exercise 17 — Filtering by Replica Breaks Remote HA

Both Prometheus A and B configure:

```yaml
- action: keep
  source_labels: [replica]
  regex: prom-a
```

**Question:** will remote still receive data if A dies while B scrapes normally?

**Solution:** typically **not from B**, because B's samples have `replica="prom-b"` and are dropped. This config inadvertently removes failover redundancy from remote. For remote HA, let both replicas ship and deduplicate properly at the backend.

### 18.18. Exercise 18 — Does Rollback Backfill a Remote Gap?

A bad `keep` stops remote from receiving `up` for 30 minutes while local still has it. You fix the filter at 12:30. Does remote automatically get 12:00–12:30 `up`?

**Solution:** **not automatically**. Samples already dropped while reading the WAL **do not replay just because config changed**. Filling history requires a separate receiver-supported backfill workflow accounting for local retention, labels/timestamps, and duplicate protection. Rollback only restores outbound shipping for new samples.

### 18.19. Exercise 19 — Is `promtool check config` Enough?

`promtool check config prometheus.yml` exits 0, yet remote queries return no metrics. Can you conclude the remote receiver is broken?

**Solution:** not yet. Valid syntax does not prove filter semantics work as intended. Check each `keep`, missing labels, regexes, external labels, queue metrics, auth, receiver, and query scope. `promtool test rules` also does not substitute for write-relabel testing. Use a canary receiver and an expected-sample matrix.

### 18.20. Exercise 20 — Does Filtering by Tenant Label Guarantee Security?

`remote_write A` keeps `tenant="acme"`, `remote_write B` keeps `tenant="globex"`. An exporter emits Globex metrics mislabeled with `tenant="acme"`. Does the filter stop data from reaching A?

**Solution:** no. The filter trusts whatever label value was emitted and sends it to the wrong tenant. Enforce source authentication, trusted namespace/cluster/tenant mappings, credentials, and receiver-side authorization. Write relabeling is **data selection**, not a complete security boundary.

### 18.21. Comprehensive Lab: Two Remote Policies, One Local Source

**Setup in an authorized lab environment**:

- One Prometheus scraping a test endpoint exposing at least two metric families: Counter `demo_http_requests_total` and Gauge `demo_queue_depth`.
- Test samples carrying `environment`, `job`, `instance`, and if available, `namespace`.
- A test remote-write receiver able to verify exact **series/labels/timestamps** received.
- Two configured `remote_write` entries, without touching any production receiver.

**Procedure:**

1. Check `prometheus --version` and run `promtool check config` on the sample config file.
2. Record raw series/labelsets via local instant query and, if needed, range query with timestamps.
3. Add `global.external_labels.cluster=lab-a` and `replica=prom-lab-a`; confirm remote receives those labels.
4. For remote A, use `keep environment=production` followed by `keep job=api`.
5. For remote B, use `keep __name__='demo_queue_depth|up'` with no `environment` filter.
6. Prepare sample matrix cases: `production/api`, `production/node`, `staging/api`, and missing `environment`.
7. Compare local / remote A / remote B sample by sample; note which rule dropped each excluded series.
8. Change the two `keep` rules on the same label to `keep job=api` then `keep job=node`; confirm remote A gets zero samples and explain AND.
9. Fix to `keep job='api|node'`; verify **new samples** resume shipping, without expecting automatic backfill of the old gap.
10. Test `labeldrop` on a distinguishing test label; observe two series collapsing into one labelset, **never** doing this against production.
11. Test a metric-name allowlist for a classic histogram, verifying `_bucket`/`le` and `_sum`/`_count` where needed.
12. Monitor `prometheus_remote_storage_samples_pending`, sent/failed/retried/dropped metrics by destination label; never infer remote B's queue from remote A's lag.
13. Simulate the lab receiver temporarily rejecting writes; distinguish failed/retried samples from intentional relabel drops.
14. Practice rolling back a filter via configuration management, noting the unrecovered historical gap on remote.
15. Summarize the minimum remote policy for SLOs, health metrics, and team data access.

**Completion criteria:** learners can predict *precisely* which samples/labels reach **each destination**, prove it via receiver queries, distinguish semantic filter bugs from transport errors, and explain impacts on local cardinality, remote cost, HA, and rollback.

## 19. Review Checklist Before Approving `write_relabel_configs`

### 19.1. Right Placement and Scope

- [ ] `write_relabel_configs` placed **under the exact `remote_write` entry** for the endpoint being filtered.
- [ ] Distinguished target `relabel_configs`, sample `metric_relabel_configs`, write `write_relabel_configs`, and alert `alert_relabel_configs`.
- [ ] Clear that **local TSDB still ingests** samples prior to write relabeling; no false promise of local Head/WAL disk savings.
- [ ] Per-endpoint policy defined: a series can flow to multiple destinations or none.
- [ ] `remote_read` not treated as auto-recovery for samples dropped during remote write.
- [ ] Verified effective config/flags after reload, not just the YAML file in Git.

### 19.2. Filter, Label, and Regex Accuracy

- [ ] Every `keep`/`drop` has appropriate `source_labels` and `regex`, tested against real input labels.
- [ ] Regexes use **anchored RE2**, avoiding unsupported lookaheads/backreferences.
- [ ] Tested **missing/empty** label values, especially with `.*` or default `(.*)`.
- [ ] Multiple `keep` rules understood as **AND**, not confused with OR.
- [ ] When using `separator` and multiple `source_labels`, tested concatenation order, separator, and missing-label cases.
- [ ] `__name__` denotes metric name; `__meta_*` are temporary discovery labels normally gone at write stage.
- [ ] `external_labels` visible during write relabeling, without wrongly assuming they overwrite existing labels.
- [ ] If filtering by Kubernetes namespace, confirmed `namespace` is actually preserved from target relabeling.
- [ ] Every `replace` reviewed for semantics, identity collisions, and namespace/tenant alterations.
- [ ] Before `labeldrop`/`labelkeep`, compared distinguishing labelsets and verified zero collisions.

### 19.3. Completeness for Consumers

- [ ] Allowlist uses actual metric names, not merely assumed examples.
- [ ] Classic histograms keep `_bucket` and `le` for quantiles, plus `_sum`/`_count` when means/counts are needed.
- [ ] For native histograms, verified **base metric name, protocol, and receiver capabilities**.
- [ ] Remotely shipped recording rules preserve labels needed for SLOs/dashboards/alerting.
- [ ] `up`, sender health metrics, blackbox probes, or watchdogs retained wherever pipeline monitoring requires them.
- [ ] Raw Counters across instances not combined merely by stripping `instance`.
- [ ] `replica` not dropped to fake HA dedup; dedup configured properly at backend/query layer.
- [ ] Single HA replica not filtered out if remote ingestion HA is required.
- [ ] Remote consumers notified that excluded raw metrics cannot be queried/drilled down remotely.

### 19.4. Performance and Cost

- [ ] Measured baseline local samples/s, local Head series, and remote sent/dropped/pending.
- [ ] Cost forecast covers **samples, active series, churn, bytes, retention, and queries** per provider billing.
- [ ] Verified filtering **does not reduce** local TSDB cardinality and still incurs remote reader/series-cache CPU/RAM.
- [ ] Each destination has dashboards for queue health, retries/failed sends, drops by reason, and receiver query presence.
- [ ] Alerts exist for sustained queue backlog even when remote filters work properly.
- [ ] Accounted for extra network cost when shipping the same series to **multiple endpoints**.
- [ ] Separate compatibility test plan exists if changing histogram formats or Remote Write protocol.

### 19.5. Security, Rollout, and Operations

- [ ] Sender/receiver enforce TLS, authentication, and authorization; no secrets committed in YAML.
- [ ] Filtering on a `tenant` label is not treated as the sole **security boundary**.
- [ ] Sensitive/high-cardinality labels prevented at exporters rather than relying on remote `labeldrop` to hide them.
- [ ] Ran `promtool check config` and **tested output** with a lab/canary receiver, not syntax check alone.
- [ ] Test matrix covers match, no-match, missing-label, multi-keep AND, histograms, and label collisions.
- [ ] Recorded rollout timestamp, config version, and change owner.
- [ ] Compared local/remote queries across identical time ranges and effective labels.
- [ ] Rollback plan in place, recognizing past dropped samples **do not auto-backfill**.
- [ ] Runbook distinguishes intentional filtering, queue failures, receiver rejections, and query mismatches.
- [ ] Notified owners of remote dashboards/alerts about the updated data contract.

## 20. Core Takeaways

**`write_relabel_configs` decides *which samples ship to each remote-write endpoint*, not *which samples ingest into local TSDB*.**

Always ask five questions:

1. **Where is filtering happening?** Before scrape, before local ingest, before remote send, or before alert dispatch? Only the third is `write_relabel_configs`.
2. **What is filtered on?** Metric name `__name__`, `job`, `environment`, `namespace`, `cluster`, or `tenant`? Do those labels **actually exist** at the write relabel stage?
3. **Are keep/drop rules right?** `keep` retains matches, `drop` removes matches; consecutive `keep` rules act as AND; regexes are full-string anchored and missing labels evaluate as empty strings.
4. **Does it preserve identity and math?** `labeldrop` never aggregates series; classic histograms need `le`; HA usually needs `replica`/dedup; check external labels and label rewrites.
5. **Has the output been proven?** Config checks are not enough; verify on a test receiver, compare local/remote queries, check queue metrics, and plan rollback without expecting backfill.

### 20.1. Four Config Snippets to Remember

```yaml
# A. Keep only two jobs:
- action: keep
  source_labels: [job]
  regex: 'api|node'

# B. Drop debug metrics:
- action: drop
  source_labels: [__name__]
  regex: 'debug_.*'

# C. Keep production API:
- action: keep
  source_labels: [environment, job]
  regex: 'production;api'

# D. Keep full classic histogram family:
- action: keep
  source_labels: [__name__]
  regex: 'http_request_duration_seconds_(bucket|sum|count)'
```

**These four snippets are individual example rules**, not a list to paste sequentially into one endpoint at once. Pasting all four together filters sequentially and would drop any series failing **all** conditions simultaneously.

### 20.2. Concluding Diagram

```text
                  Ingested samples
                       │
                       ▼
                 Local TSDB/WAL
                       │
               ┌───────┴────────┐
               ▼                ▼
        Local PromQL/Alerts   remote_write destination X
                                │
                         external_labels
                                │
                        write_relabel_configs
                          /          \\
                      KEEP           DROP
                       │               │
                       ▼               └─ Not sent to X
                   Queue/send
                       │
                       ▼
                 X's receiver
```

A **local series dropped from remote X** still exists in the local TSDB and can still ship to remote Y if Y has a different filter. Never mistake “missing on remote X” for “gone from Prometheus”.

## 21. Official References

### Prometheus — Configuration and Relabeling

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): syntax for `remote_write[].write_relabel_configs`, evaluation timing after `external_labels`, `source_labels`, `separator`, `regex`, `keep`, `drop`, `replace`, `labelkeep`, `labeldrop`, and remote-write protocol options.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): action definitions, default regex `(.*)`, anchored RE2, missing labels, and uniqueness risks after deleting labels.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, queue capacity, retries, prolonged outage/backlog risks, and CPU/RAM/network resources.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config`, rule unit-test scope limits, and service-discovery inspection commands.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, metric name `__name__`, labels, and querying raw/recorded metrics.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by` aggregation vs label stripping, vector matching, and identifying labelsets.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): creating aggregated metrics before shipping instead of stripping raw labels to fake aggregation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, firing behavior when data is missing, and telemetry monitoring.

### Remote-Write Protocol and Implementation

- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): standard for shipping samples over HTTP/protobuf to a receiver.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): v2 format, metadata, native histograms, capabilities, and response handling; verify receiver compatibility before rollout.
- [Prometheus — Remote write receiver](https://prometheus.io/docs/prometheus/latest/feature_flags/): receiver flags/configs by version; production requires a remote backend built for corresponding ingest and retention.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): stable label design, cardinality, and avoiding high-cardinality/sensitive label values.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, instant/range queries, responses, and source/remote comparison.
