# The Role of Scrape Targets, Jobs, Instances, and Service Discovery in Prometheus

## 1. The Problem: How Does Prometheus Know Where to Scrape Metrics?

In the **pull** model, Prometheus actively sends HTTP requests to metric-exposing endpoints on a periodic schedule (scrape). When a system has only a single server, you can put `host:port` directly in the configuration. However, a real-world production system can contain dozens of nodes, multiple replicas of the same application, and Kubernetes Pods that are continuously created or replaced. Prometheus needs a way to:

- Identify the **specific endpoint** to scrape (**target**).
- Group endpoints sharing the same collection policy into a **job**.
- Identify **each endpoint** when storing and querying data via the **`instance`** label.
- Track endpoints that change over time using **service discovery (SD)**.
- Transform infrastructure metadata from SD into useful labels while dropping unnecessary endpoints via **target relabeling**.

This is the foundation for subsequent Prometheus topics: label design, PromQL queries, recording/alerting rules, TSDB storage, Grafana dashboards, performance, and cardinality. If you confuse target, job, and instance, dashboards can easily aggregate the wrong data, alerts can fire on the wrong object, or components that vanished from discovery can go unnoticed.

### Learning Objectives

After this lesson, you will be able to explain the lifecycle from discovery to time series, interpret the `job` and `instance` labels, write a basic scrape configuration with SD/relabeling, and distinguish between **a target failing to scrape** and **a target that has disappeared from discovery**.

## 2. Four Concepts and Their Relationships

| Concept | Core Meaning | Example | Question It Answers |
| --- | --- | --- | --- |
| **Target** | An endpoint Prometheus intends to call over HTTP to fetch metrics, along with its processed labels and scrape config | `http://10.20.0.15:9100/metrics` | "Where to scrape?" |
| **Job** | A scrape configuration entry in `scrape_configs`; typically represents a workload type or shared collection policy | `job_name: node-exporter` | "Which group/collection policy does the endpoint belong to?" |
| **Instance** | The `instance` target label used to identify a target in time series; defaults to the scrape address after target relabeling | `instance="10.20.0.15:9100"` | "Which endpoint did these metrics come from?" |
| **Service discovery** | Mechanism to retrieve and update candidate target lists from static or dynamic sources | `static_configs`, `file_sd_configs`, `kubernetes_sd_configs` | "When infrastructure changes, how do we find the endpoints?" |

**Common one-to-many relationship:** one job has multiple targets; each target has a set of target labels, most commonly `job` and `instance`. A single target can expose hundreds or thousands of time series because each metric name and label combination forms a separate series.

Example: the `node-exporter` job consists of two targets:

```text
job="node-exporter"
├── instance="node-a.internal:9100" → http://node-a.internal:9100/metrics
└── instance="node-b.internal:9100" → http://node-b.internal:9100/metrics
```

Both targets share the same `job` but have different `instance` values. When Prometheus receives a sample named `node_memory_MemAvailable_bytes`, target labels are attached alongside labels provided by the exporter. Illustrative example:

```promql
node_memory_MemAvailable_bytes{job="node-exporter",instance="node-a.internal:9100"}
```

Note: **a job is not an application process**, **an instance is not necessarily a physical host**, and **a target is not synonymous with every Pod or Service in a cluster**. Targets are determined by how discovery, endpoint selection, and relabeling are configured. A multi-port Pod can yield multiple candidate targets; an endpoint can be dropped before scraping.

## 3. Target: The Actual Unit Being Scraped

A target typically consists of:

- A connection address, such as `10.20.0.15:9100`, represented internally by Prometheus with the `__address__` label.
- Scheme `http` or `https` and path, defaulting to `/metrics`; internally corresponding to `__scheme__` and `__metrics_path__`.
- Scrape interval (`scrape_interval`), timeout limit (`scrape_timeout`), authentication, and TLS options inherited from the job/target config.
- A set of **target labels** used to classify data, such as `job`, `instance`, `cluster`, `namespace`, `service`.

On each scrape, Prometheus requests the endpoint, decodes the metrics format, attaches target labels, and stores valid samples. A successful scrape means it connected, read, and parsed the response according to Prometheus's requirements; **it does not guarantee the application's business logic is healthy**.

Prometheus automatically generates metrics such as:

| Metric | What Is It Used to Understand? |
| --- | --- |
| `up{job="...",instance="..."}` | `1` when the most recent scrape succeeded, `0` when it failed. |
| `scrape_duration_seconds` | Duration of the most recent scrape. |
| `scrape_samples_scraped` | Number of samples obtained before metric relabeling in the most recent scrape. |
| `scrape_samples_post_metric_relabeling` | Number of samples remaining after metric relabeling. |

**Distinguish two important situations:**

1. **Target is still discovered and being scraped, but the endpoint errors:** typically shows `up=0`, along with error details on the Targets page.
2. **Target is no longer in the active targets set because SD or relabeling removed it:** Prometheus stops scraping that endpoint; the corresponding `up` series can become *stale* and no longer appear in instant queries. Do not assume a disappeared target will have `up=0`.

For example, when a Pod is deleted from Kubernetes: the target can disappear from the active targets list once discovery updates. An alert written solely as `up == 0` will not fully cover the case where expected targets vanish altogether.

## 4. Job: Grouping Collection Policies and Classification Labels

`job_name` is the unique identifier for an entry in `scrape_configs` within a Prometheus configuration. Each job usually defines a shared set of rules: scrape interval, metrics path, authentication, SD source, and relabeling. In standard configurations, Prometheus attaches the `job` label based on `job_name` to targets and collected series, unless label/relabeling rules alter that behavior.

Examples of when to use separate jobs:

- A node exporter listens on port `9100`, while an application exposes `/actuator/prometheus` on a different port.
- One group of targets requires HTTPS connections and distinct credentials.
- Another group needs a shorter `scrape_interval` for monitoring goals.
- A separate discovery mechanism or relabeling rule set can identify targets more accurately.

There is no need to create a separate job for **every** Pod, node, or instance. That makes configuration hard to manage and defeats the benefits of discovery. Conversely, you should not lump targets with different security or scrape policies into one job simply because they belong to the same system.

`job` is a useful data label for filtering and aggregation:

```promql
up{job="node-exporter"}

count by (job) (up)

sum by (job) (up == bool 0)
```

The third expression counts the number of targets whose latest scrape failed in each job **that still has `up` series**. It does not detect a job that has lost all of its targets completely. The `sum` result is `0` when all observed targets are healthy.

## 5. Instance: The Identity of a Target in Time Series

In the common case, if the `instance` label is not set during relabeling, Prometheus automatically sets `instance` to the value of `__address__` **after target relabeling**, such as `"node-a.internal:9100"`.

This is the **identity of the scraped endpoint**, not by default a durable identity of the application. In Kubernetes, Pod IPs and Pod names can change when a Pod is replaced; a logical application like `checkout` therefore has many instances over time.

Two identity layers should be distinguished:

| Layer | Suggested Labels | When to Use |
| --- | --- | --- |
| Specific target identity | `job`, `instance`, optionally `pod`/`node` | Find a failing instance, check scrape path, investigate a single replica |
| Stable workload identity | `cluster`, `namespace`, `service`, `app` | Compute application error rate/throughput, aggregate dashboards, and service-level alerts |

You should not arbitrarily assign the same `instance` value to all replicas if doing so causes series from different targets to carry identical label sets. Label collisions can cause duplicate sample errors or make attribution difficult. If the address used for scraping needs to differ from the identity you want to query (for instance through a proxy), you must design relabeling and identifying labels so that each sample stream remains distinguishable.

The `job` and `instance` labels are **Prometheus convention target labels**, not immutable constants: `relabel_configs` can change them; `honor_labels` affects how conflicts between target labels and exporter-provided labels are resolved. When an exporter emits its own `job` or `instance`, review label collision rules carefully to avoid misleading dashboard queries.

## 6. From Discovery to Data in TSDB

```mermaid
flowchart TD
    A["Target sources: static, file, Kubernetes, cloud..."] --> B["Service discovery: candidate targets and __meta_* labels"]
    B --> C["relabel_configs: keep/drop, rewrite address, add labels"]
    C --> D{"Is target kept?"}
    D -->|No| E["Dropped target: not scraped"]
    D -->|Yes| F["Active target: resolve final URL and labels"]
    F --> G["Periodic HTTP scrape"]
    G --> H["Decode metrics, attach target labels"]
    H --> I["metric_relabel_configs"]
    I --> J["TSDB: store time series"]
    G --> K["up and scrape metrics"]
    J --> L["PromQL, rules, Grafana"]
    K --> L
```

Key steps:

1. **Discovery** finds candidate targets. Depending on the source, each candidate is attached with temporary labels like `__meta_kubernetes_namespace` or label information from files.
2. **Target relabeling** (`relabel_configs`) runs **before scraping**. It can keep/drop targets, modify `__address__`, `__metrics_path__`, or map metadata into regular labels like `namespace`, `app`.
3. **Prometheus finalizes active targets** and scrape schedules. Internal labels prefixed with `__` are not kept as regular metric labels after target relabeling, except special labels handled for their internal roles.
4. **Scrape** accesses the endpoint, generates `up` and scrape-related metrics, and processes samples supplied by the exporter.
5. **Metric relabeling** (`metric_relabel_configs`) runs **after scrape, before ingest** on samples retrieved from the endpoint. It can drop metrics or normalize metric labels, but does not decide whether a target is scraped. Prometheus self-generated series like `up` are not affected by metric relabeling in the way exporter samples are.
6. **TSDB** stores the time series; PromQL, alerting/recording rules, and Grafana consume the stored series.

An often-overlooked point: discovery metadata such as `__meta_kubernetes_pod_name` only serves target selection and transformation. To make the Pod name appear on stored series for use in PromQL, you must **copy it to a regular label**, such as `pod`, via `relabel_configs`.

## 7. Example 1: Static Configuration for Two Node Exporters

Suppose two machines run node exporter on port `9100`. Prometheus configuration:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: node-exporter
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - node-a.internal:9100
          - node-b.internal:9100
        labels:
          env: production
          team: platform
```

After loading the configuration, Prometheus has two active targets:

| Target URL | Typical Labels |
| --- | --- |
| `http://node-a.internal:9100/metrics` | `job="node-exporter", instance="node-a.internal:9100", env="production", team="platform"` |
| `http://node-b.internal:9100/metrics` | `job="node-exporter", instance="node-b.internal:9100", env="production", team="platform"` |

You can verify with:

```promql
up{job="node-exporter", env="production"}

scrape_duration_seconds{job="node-exporter"}

sum by (env, job) (up == bool 0)
```

If one machine goes offline while still present in the config, Prometheus still attempts to scrape that target, and its `up` typically equals `0`. If you explicitly remove the machine from `targets`, its `up` series gradually disappears via staleness; it is no longer a target to scrape.

**Limitation of `static_configs`:** when adding or removing hundreds of machines, lists in the config easily become stale. When endpoint lists change continuously, an automatically updating SD mechanism is needed.

## 8. Example 2: File Service Discovery When Target Lists Are Managed Externally

`file_sd_configs` lets Prometheus read target lists from JSON or YAML files. Deployment tools or inventory systems can update those files as hosts change, decoupling target lifecycle from the main Prometheus config file.

Excerpt from `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/checkout/*.json
        refresh_interval: 1m
```

Illustrative content of `/etc/prometheus/targets/checkout/prod.json`:

```json
[
  {
    "targets": [
      "checkout-a.internal:8080",
      "checkout-b.internal:8080"
    ],
    "labels": {
      "service": "checkout",
      "env": "production",
      "team": "commerce"
    }
  }
]
```

Each address in `targets` becomes a candidate target. The labels `service`, `env`, `team` are attached to targets in that group; `job` defaults to `checkout` and `instance` defaults to the target address.

When the file changes validly, Prometheus updates the target list without needing to edit `static_configs`. `refresh_interval` is an additional polling interval; file SD also supports watching file changes. Having valid file content **does not guarantee the endpoint is working**: SD and scrape reachability are two separate layers to observe.

## 9. Example 3: Kubernetes Discovery and Target Relabeling

In Kubernetes, Prometheus can use `kubernetes_sd_configs` to pull candidate lists from the Kubernetes API. The example below uses `role: pod` and a convention: only Pods with the label `observability_scrape: "true"`, and with a container port **named** `metrics`, will be scraped.

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Keep only Pods selected by label.
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        regex: "true"

      # Keep only targets corresponding to the container port named metrics.
      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: "metrics"

      # Promote temporary metadata into labels usable in PromQL.
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: "(.+)"
        target_label: app
```

Suppose a Pod is in namespace `commerce`, has labels `app=checkout` and `observability_scrape=true`, declares port `metrics` as `9090`, and has Pod IP `10.42.4.20`. The target after relabeling can be:

```text
URL:       http://10.42.4.20:9090/metrics
job:       kubernetes-pods
instance:  10.42.4.20:9090
namespace: commerce
pod:       checkout-7d8f9b6c5d-abc12
app:       checkout
```

If the Pod is replaced, discovery updates a new target with the same `app=checkout` but usually different `pod` and `instance`. Therefore, application-level queries should group by stable labels:

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="kubernetes-pods", app="checkout"}[5m])
)
```

This is an illustrative query assuming the application exposes the `http_requests_total` counter.

**Prerequisites to understand before deploying:**

- `role: pod` discovers targets based on Pods and declared container ports. If a Pod has multiple ports, you must filter for the right port; otherwise Prometheus may scrape endpoints that do not expose metrics. The example above intentionally keeps only the port named `metrics`.
- Prometheus needs permission to list and watch Kubernetes resources appropriate for the SD role; grant permissions via RBAC following least-privilege principles.
- The default path is `/metrics` and the default scheme is `http`. If an application exposes metrics on another path or protocol, configure/relabel appropriately and handle authentication/TLS.
- `__meta_kubernetes_*` are internal metadata; you should not turn **all** metadata into labels. Only promote fields needed for filtering, querying, and diagnostics into stored data.
- If using Prometheus Operator, `ServiceMonitor` and `PodMonitor` resources provide a higher-level way to declare targets. They belong to the Operator ecosystem and ultimately translate to Prometheus scrape/SD configurations; they are not direct fields of core Prometheus configuration.

## 10. How Does Target Relabeling Differ from Metric Relabeling?

| Criterion | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Timing | Before connecting to the target | After receiving metrics from exporter, before storage |
| Processed Subject | Targets and discovery labels | Scraped metric samples |
| Common Effects | Select endpoints, rewrite address/path, add `namespace`/`app` labels | Drop low-value metrics, normalize metric labels, reduce ingested series count |
| Can drop an entire target? | Yes, with `action: drop` or `keep` | No |
| Prevents HTTP scrape? | Yes, if target is dropped | No |
| Suitable for removing `__meta_*` labels from metrics? | Unnecessary: internal labels are processed when building targets | No, because temporary discovery labels do not accompany samples by default |

For example, a relabel configuration:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "production|commerce"
```

This keeps **targets** belonging to namespaces matching the regular expression. Meanwhile:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_gc_.*"
```

This example instructs Prometheus not to ingest exporter samples whose metric name starts with `go_gc_`, even though Prometheus still scrapes the endpoint. Dropping metrics requires careful evaluation because it can eliminate incident diagnostic signals. In addition, the two rule groups may look syntactically similar yet execute at two distinct stages.

**Quick rule of thumb:** to change *which endpoints are connected to*, use target relabeling; to change *which samples are stored*, look at metric relabeling.

## 11. Verifying Operation and Troubleshooting

Start from Prometheus's **Status → Targets** page. Depending on the UI version, you can inspect active targets, dropped targets, post-relabeling labels, scrape status, last scrape time, and errors. The `/api/v1/targets` API also supports automated inspection.

| Symptom | Check First | Remediation Direction |
| --- | --- | --- |
| Expected target missing | Did the SD source return candidates? Did `keep`/`drop` filters drop it by mistake? | Check discovered labels, RBAC/permissions, label/annotation names, regexes, and declared ports |
| Target present but `up=0` | Is the latest scrape error timeout, DNS, connection refused, 401/403, or TLS? | Check URL, network policy/firewall, `/metrics` endpoint, auth, certificates, and timeout |
| `up=1` but metrics missing | Does the exporter actually emit that metric? Did metric relabeling drop it? | Check endpoint output, PromQL label filters, exporter config, and `metric_relabel_configs` |
| Duplicate series with identical meaning | Is the same endpoint scraped via two jobs or two SD paths? | Audit duplicate targets, distinguishing labels, port filters, and relabeling rules |
| Series exploding, slow queries | Are labels holding continuously changing values or many new Pods/targets? | Reduce unnecessary labels, restrict scraped targets, aggregate by stable workload labels, monitor cardinality |

Diagnostic queries:

```promql
# Targets whose most recent scrape failed
up == 0

# Number of failing targets per job; jobs with zero remaining targets may not appear
sum by (job) (up == bool 0)

# Maximum scrape duration per job
max by (job) (scrape_duration_seconds)

# Alert on total absence of up series for job node-exporter
absent(up{job="node-exporter"})
```

`absent(up{job="node-exporter"})` only tells you **there are no remaining `up` series matching that job**. It does not detect individual missing nodes when the job still has other nodes. To alert on a mandatory target's existence, compare against an expected inventory list or create an independent presence signal; relying solely on `up==0` is insufficient.

### A Short Verification Workflow

1. Run `promtool check config /etc/prometheus/prometheus.yml` to catch syntax and configuration errors before applying.
2. Apply the config via the allowed reload mechanism in your environment (`SIGHUP` or `/-/reload` endpoint when `--web.enable-lifecycle` is enabled).
3. Inspect the Targets page to confirm active/dropped counts, URLs, `job`/`instance` labels, and scrape errors.
4. Query `up`, `scrape_duration_seconds`, and an actual exporter metric; verify labels match expectations.
5. Create and delete a test instance in a staging environment to verify discovery, update latency, `up` transitions, and alert behavior.

## 12. Label Choices and Their Impact on TSDB, PromQL, Alerting, and Grafana

Each combination of **metric name + label set** defines a time series. When a target acquires extra labels, all series from that target carry those labels too. For workloads with many replicas and labels that churn rapidly over time, series count and series churn rate increase, putting pressure on memory, TSDB, and queries.

Practices to apply:

- Use `job` for the type of scrape job; use `instance` to investigate an endpoint; add `cluster`, `namespace`, `service`/`app` to aggregate by workload.
- Keep labels to a finite set of operationally meaningful values; do not put request IDs, user IDs, session IDs, or timestamps into metric labels. For `pod` and Pod IP labels, watch value churn during deployments/restarts.
- For overview displays in Grafana, query `sum by (cluster, namespace, service) (...)` when business logic calls for it; for diagnosing failing replicas, retain the ability to drill down by `instance`/`pod`.
- For alerting, clearly decide whether to alert on **a single target scrape failing**, **a service losing all targets**, or **business SLO degradation**. These three goals require different signals and logic.
- Protect metrics endpoints and SD permissions with network rules, TLS/authentication where needed. Avoid putting tokens, passwords, personal information, or sensitive values in labels.

Example alerting rule to notify when a discovered target fails to scrape continuously:

```yaml
groups:
  - name: prometheus-targets
    rules:
      - alert: ScrapeTargetDown
        expr: up == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus cannot scrape {{ $labels.job }} / {{ $labels.instance }}'
```

The rule above **does not detect targets that vanished from SD**, and the `for: 5m` duration is evaluated on Prometheus's evaluation schedule, rather than relying on an HTTP request taking exactly 5 minutes.

## 13. Applied Exercise

A system runs the `payment` application deployed with three replicas on Kubernetes. Each replica exposes a port named `metrics`, uses path `/metrics`, and carries the Kubernetes label `observability_scrape=true`. After a rollout, one old replica is deleted, two old replicas remain active, and one new replica is created.

1. Predict what happens to the target/`instance` of the deleted replica and the new replica when SD updates.
2. Why might `up == 0` fail to alert that the old replica disappeared?
3. Propose which labels should be used to plot request rate for the entire service, and which to inspect a single replica.
4. If `up=0` for the new replica, identify the first three checks at Targets and the endpoint.
5. If the system accidentally scrapes the same metrics port twice via two jobs, state the risk when summing metrics and how to check for the duplicate source.

**Suggested Answers:** (1) the old target leaves active targets, and the new instance appears under the new endpoint address; (2) a target removed from the scrape schedule does not imply an `up=0` sample is emitted; (3) aggregate by `namespace`/`app` or `service`, investigate by `instance`/`pod`; (4) check URL, HTTP/network/TLS error, and port/path; (5) the same workload can be double-counted when queries sum across both jobs—check target URLs, jobs, and SD/relabeling filters.

## 14. Key Takeaways

- **Target** is the endpoint Prometheus periodically scrapes; **job** is the shared configuration/policy for a group of targets; **instance** is the label identifying the scraped data's endpoint.
- **Service discovery** continuously supplies candidate targets, while **target relabeling** decides which candidates are kept and which labels enter the time series.
- **Metric relabeling** occurs after scraping, before ingestion; it does not replace target selection.
- **`up=0` describes a scrape failure of a target still being observed**; disappeared targets require appropriate presence-checking logic.
- Good design of `job`, `instance`, and workload labels improves PromQL, Grafana, alerting, TSDB, and cardinality management.

### References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) (`scrape_config`, `relabel_config`, `file_sd_config`, and `kubernetes_sd_config` sections).
- [Prometheus — Understanding metric types and data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
