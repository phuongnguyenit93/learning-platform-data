# How `job` and `instance` Labels Are Formed During Collection

## 1. Why Does Prometheus Need `job` and `instance` Labels?

Prometheus stores data as time series. A series is identified by its metric name together with its complete label set. Example:

```promql
http_requests_total{
  job="checkout-api",
  instance="10.20.1.15:8080",
  method="POST",
  status="200"
}
```

The metric name tells us what quantity is being measured; labels describe which collection group the series belongs to, which endpoint, and what characteristics the request had. In the example above:

- `job="checkout-api"` indicates the sample came from the scrape group named `checkout-api`.
- `instance="10.20.1.15:8080"` identifies the specific endpoint Prometheus scraped.
- `method` and `status` are labels emitted by the application or exporter to categorize requests.

The `job` and `instance` labels are typically attached automatically by Prometheus. They answer two key operational questions: **What kind of target is Prometheus collecting data from?** and **Which specific endpoint did the data come from?**

A single job typically has multiple instances. For example, the `checkout-api` job might scrape three replicas. This lets us inspect individual replica health or aggregate across the whole service using PromQL.

This lesson explains how these two labels are formed from scrape configuration, service discovery, and relabeling; how they merge with exporter-provided labels; and common design pitfalls when modifying them.

### Learning Objectives

After this lesson, you will be able to:

- Identify the sources that create `job` and `instance` labels.
- Predict the default values of both labels after target relabeling.
- Use metadata labels from service discovery to construct useful target labels.
- Explain label collisions between Prometheus and exporters via `honor_labels`.
- Distinguish target relabeling, metric relabeling, and external labels.
- Design labels to query the right entities and control cardinality.

## 2. How Labels Are Formed During a Scrape

Prometheus does not take one static label set from a single source. A sample's labels are built across multiple steps:

```mermaid
flowchart TD
    A["scrape_configs: job_name and scrape policy"] --> B["Service discovery or static_configs"]
    B --> C["Target labels and internal __* labels"]
    C --> D["relabel_configs: select targets, rewrite address, build labels"]
    D --> E["Assign default instance if unset"]
    E --> F["Active target: job, instance, and target labels"]
    F --> G["HTTP scrape"]
    G --> H["Metric samples and exporter-emitted labels"]
    H --> I["Merge target labels with exporter labels"]
    I --> J["Resolve collisions via honor_labels"]
    J --> K["metric_relabel_configs"]
    K --> L["TSDB stores time series"]
```

You can follow the pipeline in order:

1. **Job configuration:** Prometheus reads an entry in `scrape_configs`. The `job_name` value is the default source of the `job` label.
2. **Candidate target generation:** `static_configs` or service discovery provides addresses and initial labels. With dynamic discovery, metadata typically carries a `__meta_` prefix.
3. **Target relabeling:** `relabel_configs` runs before scraping. This step can drop targets, rewrite the connection address, change `job`, set `instance`, or copy metadata into regular labels.
4. **Finalize target labels:** if `instance` was not set by relabeling, Prometheus uses the final `__address__` value as `instance`. The processed target holds the label set identifying the scrape.
5. **Endpoint scrape:** Prometheus fetches metric samples. Each sample may already carry labels emitted by the application or exporter.
6. **Merge labels:** target labels are added to samples. If an exporter label shares a name with a target label, `honor_labels` determines how the conflict is resolved.
7. **Metric relabeling:** `metric_relabel_configs` processes samples after scraping and before ingestion.
8. **Storage:** TSDB stores each sample with its metric name and final label set.

Distinguish **target labels** from **metric labels**. Target labels describe where Prometheus collects data from; metric labels describe the subject or breakdown dimensions provided by the application/exporter. Both appear together on the stored time series after merging, yet originate at different stages.

## 3. The `job` Label Originates from `job_name`

In each `scrape_configs` entry, `job_name` sets the job name:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-01.internal:8080
          - checkout-02.internal:8080
```

Prometheus automatically attaches:

```text
job="checkout-api"
```

Thus, both targets above share the same `job` label. If nothing overrides `instance`, they get separate `instance` labels based on their addresses:

| Target | `job` Label | Default `instance` Label |
| --- | --- | --- |
| `checkout-01.internal:8080` | `checkout-api` | `checkout-01.internal:8080` |
| `checkout-02.internal:8080` | `checkout-api` | `checkout-02.internal:8080` |

`job` describes a **scrape policy group** configured in Prometheus. In practice, operators usually name jobs after the exporter type or workload, for example:

- `node-exporter`: collects OS metrics from nodes.
- `checkout-api`: collects metrics from the checkout application.
- `prometheus`: collects self-monitoring metrics from Prometheus itself.
- `kubernetes-pods`: a job scraping Pods selected via Kubernetes discovery.

Job names should be stable, concise, and operationally meaningful. Do not create a new job per replica when replicas share the same scrape policy; let `instance` distinguish each endpoint.

### 3.1. The `job` Label Is Not Synonymous with Business Service Name

A single business service can be scraped via multiple jobs. For example, the same checkout system might have:

- Job `checkout-api` collecting application metrics.
- Job `checkout-blackbox` probing external reachability.
- Job `checkout-proxy` collecting reverse proxy metrics.

All three jobs serve one logical service, yet measure different components. To aggregate at the service level, add a stable label like `service="checkout"` or `app="checkout"` instead of assuming every job shares the same name.

### 3.2. Target Relabeling Can Modify `job`

`job` starts from `job_name`, but target relabeling can rewrite its value. Example:

```yaml
scrape_configs:
  - job_name: discovered-endpoints
    static_configs:
      - targets:
          - api-a.internal:8080
        labels:
          service: checkout

    relabel_configs:
      - source_labels: [service]
        target_label: job
```

In this example, the target's final `job` label becomes `checkout`. This is useful in certain dynamic configurations, though it should be used deliberately. Changing `job` can cause queries, dashboards, and alert rules filtering by the old job name to stop matching.

Generally, keep `job` reflecting the scrape group and use `service`, `app`, or `team` labels to describe business classification. That keeps collection policy separate from service identity.

## 4. The `instance` Label Originates from the Target Address

`instance` identifies a specific target. If target relabeling does not set `instance`, Prometheus defaults to the `__address__` value **after target relabeling completes**.

Example:

```yaml
scrape_configs:
  - job_name: node-exporter
    static_configs:
      - targets:
          - node-a.internal:9100
          - node-b.internal:9100
```

Default labels:

```text
job="node-exporter", instance="node-a.internal:9100"
job="node-exporter", instance="node-b.internal:9100"
```

`__address__` is an internal label holding the target connection address. It typically takes the form `host:port` or an IP address with port. Prometheus uses this address alongside other internal metadata to construct the scrape URL.

### 4.1. Default `instance` Reflects Address Relabeling

Suppose a target initially has `10.42.1.20:9100`. A target relabeling rule rewrites the address to `node-a.internal:9100`:

```yaml
relabel_configs:
  - source_labels: [__address__]
    regex: "10\\.42\\.1\\.20:9100"
    replacement: "node-a.internal:9100"
    target_label: __address__
```

After relabeling, if no rule explicitly sets `instance`, the default becomes:

```text
instance="node-a.internal:9100"
```

Key takeaway: default `instance` uses the **final address after relabeling**, not necessarily the initial address returned by service discovery.

### 4.2. Setting `instance` to a Desired Identity

You can explicitly set `instance` from another metadata field. For instance, in Kubernetes, you can use namespace and Pod name to identify replicas:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels:
          - __meta_kubernetes_namespace
          - __meta_kubernetes_pod_name
        separator: /
        regex: "(.+)"
        target_label: instance
```

In this example, Prometheus sets `instance` from namespace and Pod name, such as:

```text
job="kubernetes-pods"
namespace="commerce"
pod="checkout-7d8f9b6c5d-abc12"
instance="commerce/checkout-7d8f9b6c5d-abc12"
```

Pod names change upon redeployment. Thus, this `instance` represents a specific replica within a Pod's lifecycle; it is not a persistent identifier for the checkout service.

When constructing distinct target identities, ensure your `instance` rule does not assign identical values to different targets in the same job. For example, using only Pod name without namespace can collide if multiple namespaces have Pods with identical names. Combining namespace and Pod mitigates that risk.

### 4.3. Do Not Confuse `instance` with Service or Host

An endpoint is the unit of scraping, so `instance` typically holds an endpoint address. It does not have to be:

- A business service name.
- A VM or physical host name.
- A Pod name.
- A bare IP address without port.

If one host runs multiple exporters or applications on different ports, address-plus-port distinguishes them. If Prometheus scrapes via a proxy, the target address may be the proxy's address; in that case, add labels describing the backend or workload for accurate troubleshooting.

## 5. Sources of Target Labels Before Scraping

Targets can come from static configuration or service discovery, producing different initial labels.

### 5.1. Labels from `static_configs`

You can declare shared labels for a group of targets:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-01.internal:8080
          - checkout-02.internal:8080
        labels:
          env: production
          service: checkout
          team: commerce
```

This produces a target label set like:

| Label | Value | Source |
| --- | --- | --- |
| `job` | `checkout-api` | `job_name` |
| `instance` | `checkout-01.internal:8080` | Default from `__address__` |
| `env` | `production` | `static_configs.labels` |
| `service` | `checkout` | `static_configs.labels` |
| `team` | `commerce` | `static_configs.labels` |

Shared labels apply to every target in that config block. If individual targets need different values, split them into separate `static_configs` entries or use discovery/relabeling.

### 5.2. Metadata Labels from Service Discovery

With dynamic discovery, Prometheus receives source-specific metadata. For example, Kubernetes Pod discovery provides internal labels such as:

- `__meta_kubernetes_namespace`: the Pod's namespace.
- `__meta_kubernetes_pod_name`: the Pod name.
- `__meta_kubernetes_pod_ip`: the Pod IP address.
- `__meta_kubernetes_pod_label_app`: value of the Kubernetes label `app`.
- `__meta_kubernetes_pod_container_port_name`: container port name.

`__meta_*` labels are available during target relabeling. To persist them onto time series, copy them into regular labels:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod

  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

After this step, data can be queried using `namespace`, `pod`, and `app`. Internal labels are not regular metric labels and are dropped from the target label set once target relabeling finishes.

Do not copy all Kubernetes metadata into labels. Select only fields needed for querying and troubleshooting, since every label can multiply time-series combinations.

## 6. Target Labels Combine with Exporter-Provided Labels

Suppose a target in job `checkout-api` has target labels:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
env="production"
service="checkout"
```

The application emits the sample:

```text
http_requests_total{method="POST",status="200"} 15234
```

After merging, the resulting time series can carry:

```promql
http_requests_total{
  job="checkout-api",
  instance="checkout-01.internal:8080",
  env="production",
  service="checkout",
  method="POST",
  status="200"
}
```

In this example:

- `job`, `instance`, `env`, and `service` are target labels.
- `method` and `status` are application-emitted labels.
- The combination of metric name and all labels defines a single time series.

Target labels are applied to samples fetched from that target. Operators do not need every exporter to emit its own job name or endpoint address—Prometheus already knows the collection source from its configuration.

### 6.1. Label Collisions and `honor_labels`

A collision occurs when an exporter emits a label with the same name as a target label. For example, the target has:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
```

Yet the exporter also emits:

```text
http_requests_total{
  job="application",
  instance="checkout-worker"
} 100
```

Prometheus controls conflict resolution with the `honor_labels` option in scrape configuration.

**Default `honor_labels: false`**

Prometheus-assigned target labels take precedence. If an exporter sample contains a colliding label, Prometheus renames the conflicting exporter label to `exported_<label_name>` and keeps the original target label.

For instance, the processed sample becomes:

```promql
http_requests_total{
  job="checkout-api",
  instance="checkout-01.internal:8080",
  exported_job="application",
  exported_instance="checkout-worker"
}
```

Thus, you still know which target produced the sample while retaining the exporter-supplied values under `exported_job` and `exported_instance`.

**When `honor_labels: true`**

Labels from scraped data win on collision. Matching target labels will not overwrite exporter labels on scraped samples. This setting is needed in special cases such as federation, but understand the trade-off: the `job` or `instance` on exporter metrics may differ from the labels identifying the scrape target itself.

Configuration example:

```yaml
scrape_configs:
  - job_name: federated-prometheus
    honor_labels: true
    metrics_path: /federate
    params:
      match[]:
        - '{job=~".+"}'
    static_configs:
      - targets:
          - prometheus-source.internal:9090
```

For standard exporters, keep the default `honor_labels: false` so Prometheus target labels remain consistent. Only enable `true` when the data source and queries are explicitly designed around source-emitted labels.

Note: `honor_labels` governs collisions on scraped samples. Self-generated scrape metrics from Prometheus such as `up` still reflect the target labels Prometheus uses to track the scrape.

## 7. Distinguishing Target Relabeling from Metric Relabeling

Both steps share the name relabeling and similar rule syntax, yet operate on different subjects.

| Criterion | Target Relabeling | Metric Relabeling |
| --- | --- | --- |
| Configuration | `relabel_configs` | `metric_relabel_configs` |
| Timing | Before scraping | After scraping, before ingestion |
| Subject | Targets and discovery labels | Individual scraped metric samples |
| Can drop a target? | Yes | No |
| Can modify `__address__`? | Yes | No |
| Can change target `job`/`instance`? | Yes | Does not change the target being scraped |
| Can drop a specific metric from storage? | Not directly | Yes |

Target relabeling example keeping only targets in namespace `production`:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production
```

Metric relabeling example dropping metrics starting with `debug_`:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "debug_.*"
```

Metric relabeling processes samples after the target has been scraped. It can modify `job` or `instance` on exporter samples if configured to do so, yet does not alter the target identity used to perform the HTTP scrape. Self-generated series like `up` and scrape metrics are not subject to metric relabeling in the same way exporter samples are.

If the goal is changing the scrape address or endpoint-identifying labels, use target relabeling. If the goal is reducing stored samples or normalizing labels on stored metrics, consider metric relabeling.

## 8. External Labels: Labels When Prometheus Communicates with External Systems

`external_labels` is a separate mechanism. They are added to time series or alerts when Prometheus communicates with external systems such as remote storage, federation, or Alertmanager. They distinguish which cluster or Prometheus instance data came from.

Example:

```yaml
global:
  external_labels:
    cluster: prod-asia-1
    replica: prometheus-a
```

`cluster` can distinguish clusters and `replica` can identify a Prometheus instance in an HA setup. However, remember:

- `external_labels` does not replace `relabel_configs`.
- They do not automatically become labels on series stored in the local TSDB.
- They take effect when data or alerts are sent externally; receiving systems use them to distinguish origins.
- If you need to query `cluster` in local PromQL, set it as a target label or include it in metrics by design.

Do not confuse `external_labels` with a `cluster` label copied from Kubernetes metadata onto targets. They share a label name, yet differ in timing and scope.

## 9. Inspecting How Labels Were Formed

You can inspect labels from the Prometheus UI and PromQL.

### 9.1. Status → Targets Page

Open **Status → Targets** and select the job to inspect. There you can view:

- The endpoint being scraped.
- Scrape status and latest error.
- Target label set after relabeling.
- Dropped targets, depending on discovery source and UI version.

If `instance` differs from expectations, inspect the initial `__address__`, target relabeling rules, and final address. If `namespace` or `pod` is missing, check discovery source labels and metadata copy rules.

### 9.2. Using PromQL to Inspect Labels

Check target status by job:

```promql
up{job="checkout-api"}
```

List target counts per job:

```promql
count by (job) (up)
```

Count targets by job and namespace:

```promql
count by (job, namespace) (up)
```

View total request rate by job:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

View request rate per instance:

```promql
sum by (job, instance) (
  rate(http_requests_total[5m])
)
```

If `exported_job` exists, check for exporter collisions:

```promql
count by (job, exported_job) (http_requests_total)
```

These queries assume `http_requests_total` exists with the corresponding labels. Label names in PromQL must match the actual label set after scraping and relabeling.

### 9.3. Using the API to Inspect Targets

Prometheus exposes `/api/v1/targets` to retrieve target details. You can view active and dropped targets using the `state` parameter:

```bash
curl -G http://localhost:9090/api/v1/targets \
  --data-urlencode 'state=active'
```

When integrating automated checks, parse fields for scrape URL, discovered labels, post-relabeling labels, health, and last error. The API provides useful diagnostics to identify which rule gave a target unexpected labels.

## 10. Designing `job` and `instance` to Prevent Query Errors

A solid label set helps operators filter, group, and identify data sources consistently.

### 10.1. Keep `job` Stable

Use `job` to represent a scrape group sharing a common policy. For instance, one job for node exporter, one for the application, and one for blackbox exporter. Avoid embedding replica names or deployment IDs into job names, as that fragments groups and makes dashboards/alerts harder to reuse.

### 10.2. Ensure `instance` Distinguishes Targets

Within the same job, targets need sufficiently distinct identities to tell scrape sources apart. If two endpoints both receive `instance="checkout"`, per-instance queries cannot tell which replica produced the data; samples sharing metric names and labels also risk colliding.

If replacing the default address with a logical name, ensure that name is unique within the job scope and add distinguishing labels like `namespace` or `cluster` in multi-cluster setups.

### 10.3. Separate Target Labels from Business Labels

Maintain label dimensions with clear purposes:

| Label | Role | Example |
| --- | --- | --- |
| `job` | Scrape policy group | `checkout-api` |
| `instance` | Specific endpoint | `checkout-01.internal:8080` |
| `cluster` | Deployment cluster | `prod-asia-1` |
| `namespace` | Kubernetes scope | `commerce` |
| `service` or `app` | Logical service | `checkout` |
| `method` | HTTP method | `POST` |
| `status` | HTTP status code | `200` |

`job` and `instance` locate the collection source; `service`, `app`, `cluster`, and `namespace` support infrastructure/business-level aggregation; labels like `method` and `status` classify metric behavior.

Avoid labels with virtually unbounded values, such as request IDs, user IDs, session IDs, emails, URLs with identifiers, or timestamps. Every new label value can spawn additional time series.

### 10.4. Understand the Impact of Changing `instance`

Suppose a target initially had:

```text
job="checkout-api"
instance="10.20.1.15:8080"
```

After changing configuration to:

```text
job="checkout-api"
instance="checkout-01.internal:8080"
```

To Prometheus, these two label sets are two different series identities. Historical data does not automatically rewrite its labels to the new config; a new series starts recording under the new identity. This affects:

- Dashboards querying the exact old `instance`.
- Alert rules with fixed matchers for the old `instance`.
- Historical comparisons before and after the change.
- Series counts during the transition period and staleness.

When changing label conventions in production, audit related queries, dashboards, recording rules, and alert rules.

## 11. Complete Example: From Target to PromQL

Suppose the checkout application runs two replicas in namespace `commerce`. Each Pod has Kubernetes label `app=checkout` and container port named `metrics`. We only scrape Pods labeled `observability_scrape=true`.

Illustrative configuration:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        regex: "true"

      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app

      - source_labels:
          - __meta_kubernetes_namespace
          - __meta_kubernetes_pod_name
        separator: /
        regex: "(.+)"
        target_label: instance
```

Suppose discovery finds two Pods:

| Pod | IP and Metrics Port | Namespace | App |
| --- | --- | --- | --- |
| `checkout-6c7d8f-a1b2c` | `10.42.1.10:9090` | `commerce` | `checkout` |
| `checkout-6c7d8f-d3e4f` | `10.42.1.11:9090` | `commerce` | `checkout` |

After relabeling, Prometheus has two targets:

```text
job="checkout-api"
instance="commerce/checkout-6c7d8f-a1b2c"
namespace="commerce"
pod="checkout-6c7d8f-a1b2c"
app="checkout"

job="checkout-api"
instance="commerce/checkout-6c7d8f-d3e4f"
namespace="commerce"
pod="checkout-6c7d8f-d3e4f"
app="checkout"
```

Suppose the application exposes:

```text
http_requests_total{method="GET",status="200"} 1200
http_requests_total{method="POST",status="500"} 8
```

After attaching target labels, each sample gains `job`, `instance`, `namespace`, `pod`, and `app`. We can run various queries.

**Total request rate of the checkout service:**

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

**Request rate per replica:**

```promql
sum by (namespace, app, instance) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

**HTTP 5xx error ratio by application:**

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api", status=~"5.."}[5m])
)
/
sum by (namespace, app) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

The error ratio query assumes total request rate is non-zero and the metric carries a `status` label. In production, handle missing samples or zero denominators according to dashboard/alert requirements.

This example shows how `job` and `instance` are created at the collection layer, while `method` and `status` come from the application. Grouping by `namespace` and `app` aggregates replicas into a single service; including `instance` lets us drill down per replica.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| No data when filtering `job="checkout-api"` | Different `job_name`, target relabeling changed `job`, or target inactive | Check Targets and post-relabeling labels; match PromQL selector against actual values |
| `instance` is an IP instead of expected hostname | No custom `instance` set; final `__address__` is an IP | Check target relabeling; copy appropriate metadata to `instance` if needed |
| Multiple targets share the same `instance` | Relabeling rule creates duplicate identity, e.g., Pod name alone across namespaces | Combine namespace/cluster or another unique field; verify final target labels |
| `exported_job` or `exported_instance` label present | Exporter emits labels colliding with target labels while `honor_labels=false` | Inspect exporter and keep clean label names; only enable `honor_labels` if intentionally preferring source labels |
| Missing `namespace` or `pod` label | Metadata `__meta_*` not copied to regular labels or source label absent | Check discovered labels, SD role, regex, and target relabeling |
| Old dashboard shows no data after `instance` change | New label creates a different series identity from historical labels | Update matchers; plan migration and historical comparison |
| Cardinality increases after adding a label | Label has many values or changes frequently | Drop unnecessary dimensions; prefer stable workload labels with bounded values |

### Diagnostic Workflow

1. Open **Status → Targets** and confirm the target is active with the right scrape address.
2. Check final target labels, especially `job`, `instance`, and labels copied from metadata.
3. Check `honor_labels` if `exported_job` or `exported_instance` appears.
4. Query `up` by job and instance to verify whether scraping succeeds.
5. Query the exporter metric without overly strict matchers, then inspect actual labels.
6. If data vanished after a config change, inspect metric relabeling and label-set changes.

## 13. Practice Exercise

Prometheus scrapes three replicas of an `inventory` application in Kubernetes. All replicas live in namespace `warehouse` with label `app=inventory`. The job is named `inventory-api`. Two replicas run on distinct Pod IPs; after a rollout, the third Pod is replaced by a new Pod.

1. If no target relabeling sets `instance`, where does its default value come from?
2. If you copy only `__meta_kubernetes_pod_name` into `instance`, what risk arises when multiple namespaces have Pods with the same name?
3. Propose a target label set that allows aggregating by application while still debugging individual replicas.
4. The exporter emits `job="inventory-worker"` while the target has `job="inventory-api"`. With `honor_labels=false`, how are the two labels handled?
5. If you change the `instance` generation rule from IP:port to namespace/Pod, why might a dashboard filtering by old instances stop showing new data?

**Suggested Answers:**

1. Prometheus takes `__address__` after target relabeling finishes.
2. Two targets in different namespaces can receive the same `instance`, making them hard to distinguish or causing series collisions.
3. Use `job=inventory-api`, `instance=namespace/pod`, plus `namespace` and `app`; keep `pod` if needed for drill-down.
4. The target label `job` is preserved, and the exporter's label is renamed to `exported_job`.
5. The new label set creates a new series identity; historical data still holds the old `instance` label, and old matchers do not match the new series.

## 14. Key Takeaways

- `job` defaults to `job_name` in `scrape_configs`; target relabeling can modify this value.
- `instance` defaults to `__address__` after target relabeling if not explicitly set.
- Target labels merge with exporter-emitted labels to form each sample's label set.
- `honor_labels` defaults to `false`, preferring target labels and renaming conflicting exporter labels to `exported_<label>`.
- Target relabeling alters targets and labels before scraping; metric relabeling processes samples after scraping; external labels apply when communicating with external systems.
- Every label change can create a new series identity. Keep `job` stable, `instance` distinguishing per target, and business labels bounded in cardinality.

### References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) (sections `scrape_config`, `relabel_config`, `honor_labels`, `external_labels`).
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
