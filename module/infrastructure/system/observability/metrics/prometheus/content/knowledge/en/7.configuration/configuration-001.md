# Layout of `prometheus.yml` and the Meaning of Its Main Configuration Blocks

## Goals and Context

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, operating Prometheus starts with understanding **how the server is configured to collect, store, and use metrics**. The `prometheus.yml` file is the connecting point among components: scraping, service discovery, target/metric relabeling, PromQL, recording/alerting rules, Alertmanager, and remote storage systems. A well-structured configuration helps monitor metrics reliably, control cardinality, and limit incidents as infrastructure scales.

This lesson belongs to the **Configuration** chapter and focuses on the question: **How is a `prometheus.yml` file organized, and what does each block do?** After studying it, you will be able to:

1. Read and explain the common top-level blocks in `prometheus.yml`.
2. Write a minimal static scrape configuration and understand how global settings are overridden per job.
3. Distinguish between target discovery, `relabel_configs`, and `metric_relabel_configs`.
4. Connect rules, Alertmanager, and remote storage to the Prometheus data flow.
5. Safely validate, reload, verify effectiveness, and diagnose configuration errors.

> **Scope:** `prometheus.yml` is the **Prometheus server configuration**. It is not the **Alertmanager** configuration file (`alertmanager.yml`), nor the file containing **recording/alerting rules**, nor the place to put every server startup parameter. These files and parameters relate to one another, but each has a different responsibility.

## 1. The Big Picture of `prometheus.yml`

Prometheus is a monitoring system based on time-series data. On each scrape, it retrieves metric samples from an application or exporter endpoint, attaches labels, writes them to the TSDB, and uses PromQL to query and evaluate rules. The server configuration file specifies **collection targets, intervals, and how those parts connect**.

```mermaid
flowchart LR
    C["prometheus.yml"] --> G["global"]
    C --> S["scrape_configs"]
    C --> R["rule_files"]
    C --> A["alerting"]
    C --> W["remote_write / remote_read (optional)"]
    S --> SD["static / service discovery"]
    SD --> TL["target relabeling"]
    TL --> SCR["Scrape /metrics"]
    SCR --> ML["metric relabeling"]
    ML --> TSDB[("Local TSDB")]
    TSDB --> Q["PromQL / Grafana"]
    TSDB --> RULE["Rule evaluation"]
    R --> RULE
    RULE --> A
    A --> AM["Alertmanager"]
    TSDB --> W
```

Important blocks covered in this document:

| Block/Configuration | Main Purpose | Question Answered |
|---|---|---|
| `global` | Shared default settings for scraping, rule evaluation, and external labels | *By default, how often should Prometheus scrape and evaluate?* |
| `scrape_configs` | Declares **jobs**, targets, metrics paths, discovery, and relabeling | *Where and how does Prometheus collect metrics?* |
| `rule_files` | Points to files defining recording/alerting rules | *Which rules should Prometheus load and evaluate?* |
| `alerting` | Configures connections from Prometheus to one or more Alertmanagers | *Where are firing alerts sent?* |
| `remote_write` | Sends data samples to a compatible backend via remote write | *Are metrics forwarded to an external storage backend?* |
| `remote_read` | Reads data from a backend supporting remote read during queries | *Where else can Prometheus fetch data when querying?* |

These are the common blocks, **not the entire schema** of every Prometheus version. Configuration supports other blocks depending on the version and enabled features; when deploying, check the documentation matching the **running Prometheus version**.

## 2. A Complete Configuration to Read and Practice

The example below illustrates a Prometheus server monitoring itself and two instances of the `checkout` service, while loading rules and sending alerts to Alertmanager.

```yaml
# /etc/prometheus/prometheus.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-vn

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - localhost:9090

  - job_name: checkout
    scheme: http
    metrics_path: /metrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: lab
```

**Requirements for the example to work:** Prometheus must be able to resolve and reach `checkout-1:8080`, `checkout-2:8080`, and `alertmanager:9093` from its own runtime environment. Each application's `/metrics` endpoint must serve a format Prometheus understands. If you are not running Alertmanager or do not have rule files yet, you can **temporarily omit** the `alerting` and `rule_files` blocks while practicing basic scraping. The hostnames above are illustrative names, not pre-existing addresses.

Key things to notice when reading YAML:

- **Indentation defines structure**: `static_configs` belongs to an item in `scrape_configs`, and `targets` belongs to an item in `static_configs`.
- A hyphen `-` creates an **array element**: you can have multiple jobs in `scrape_configs`, multiple targets in `targets`, and multiple files in `rule_files`.
- `job_name` is the identifier of a collection configuration; normally it becomes the `job` label on series from that job.
- Each target address is typically represented by the `instance` label, for example `instance="checkout-1:8080"`.
- `external_labels` serves to identify Prometheus when communicating externally; it is **not** a rule that automatically attaches `cluster` to every series read from the local TSDB.

## 3. The `global` Block: Shared Defaults

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a
```

| Field | Meaning | Operational Impact |
|---|---|---|
| `scrape_interval` | Default interval between scrapes of a target | Faster scraping increases time resolution, while increasing sample count and ingestion cost. |
| `scrape_timeout` | Maximum time to wait for a response on a single scrape | Too short a timeout easily causes `up=0` for slow endpoints; must not exceed the effective scrape interval. |
| `evaluation_interval` | Default cycle for Prometheus to evaluate recording/alerting rules | Affects condition detection latency and rule engine workload. |
| `external_labels` | Labels identifying the server/cluster when sending data or alerts externally | Helps distinguish clusters/replicas in remote storage, federation, or alert paths. |

The two mechanisms have separate schedules: **scrape** fetches new samples, while **evaluation** runs PromQL expressions over existing samples. Setting both to 15 seconds does not mean every rule evaluation always coincides exactly with a scrape.

### 3.1. Inheritance and Override Rules

A `scrape_config` can override eligible `global` defaults, especially `scrape_interval` and `scrape_timeout`:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets: ["api:8080"]

  - job_name: slow-exporter
    static_configs:
      - targets: ["exporter:9100"]
```

In this example, `fast-api` uses **5s/3s**; `slow-exporter` uses the global default **30s/10s**. Each job still has its own target set and options. Ensure a job's timeout does not exceed its effective interval. Excessively low values typically increase load on endpoints, Prometheus, network, and disk, and cause overlapping scrape work when endpoints respond slowly.

### 3.2. Is `external_labels` Applied to All Metrics?

No. `external_labels` is used when Prometheus communicates with external systems in appropriate flows, such as remote write and alerts. For two HA replicas, you typically set the same cluster identifier label, but different replica labels:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: production-vn
    replica: prometheus-a
```

On Prometheus B, use `replica: prometheus-b`. The two instances still have **independent local TSDBs**; the replica label helps external backends identify the source and configure deduplication properly. Simply adding `external_labels` does not automatically create HA, synchronize data, or provide query failover.

## 4. The `scrape_configs` Block: Defining Collection Jobs

Each entry in `scrape_configs` is a **scrape job**. It describes how to find targets, connect to endpoints, manipulate labels, and apply ingestion limits. A job can contain many targets, and Prometheus scrapes each target on the job's schedule.

```yaml
scrape_configs:
  - job_name: payments
    scheme: https
    metrics_path: /internal/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - payments-1.internal:8443
          - payments-2.internal:8443
        labels:
          team: payments
          environment: staging
```

| Property | Purpose |
|---|---|
| `job_name` | Names the job; each job name in the configuration must uniquely identify its job. |
| `scheme` | Selects `http` or `https` when accessing endpoints. |
| `metrics_path` | Selects the endpoint path, usually `/metrics`. |
| `params` | Provides query parameters if the exporter requires HTTP parameters. |
| `static_configs` | Lists static targets and labels attached to that target group. |
| `file_sd_configs`, `kubernetes_sd_configs`, ... | Declares **service discovery** mechanisms beyond static lists. |
| `relabel_configs` | Processes **target labels before scraping**: keep/drop targets, modify `__address__`, or attach labels. |
| `metric_relabel_configs` | Processes metric samples **after scraping, before ingestion**: rename/drop labels or drop samples. |
| `sample_limit`, `label_limit`, ... | Limits data or label counts per target when resource protection is needed. |

If `params` is set, the endpoint receives them as URL query parameters. If `https` is used, verify certificates and authentication using fields supported by your Prometheus version, such as `tls_config`, `authorization`, or `basic_auth`.

### 4.1. Why Does One Job Have Multiple Targets?

Suppose there are three `checkout` instances. Configuration:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
          - checkout-3:8080
```

Prometheus creates three targets to scrape. On a successful scrape, the application may expose `http_requests_total` samples with `method`, `route`, and `status` labels; Prometheus adds the `job` and `instance` labels matching the target. Different label sets create **different time series**:

```promql
http_requests_total{job="checkout",instance="checkout-1:8080"}

sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

The first expression selects data for a single instance; the second compares requests per second across instances. The metric `http_requests_total` is only an example—the application must instrument and export this metric before querying.

### 4.2. Discovery: Target Lists That Change With Infrastructure

In Kubernetes or autoscaling environments, manually writing all addresses into `static_configs` easily misses new targets and retains gone addresses. **Service discovery** retrieves target lists from an updatable source.

Example using **file-based service discovery** (suitable when another system updates target files):

```yaml
# A section inside prometheus.yml
scrape_configs:
  - job_name: checkout-dynamic
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/checkout-*.yml
        refresh_interval: 1m
```

A file referenced by the path pattern above might contain:

```yaml
# /etc/prometheus/targets/checkout-prod.yml
- targets:
    - checkout-1:8080
    - checkout-2:8080
  labels:
    service: checkout
    environment: production
```

This file is a **discovery input**, not a standalone `prometheus.yml`. When targets in the file change, Prometheus can update the list without manually rewriting `scrape_configs`. Ensure the target file is properly formatted, readable at its location, and contains valid address information.

Kubernetes discovery typically starts in this form:

```yaml
# Standalone example illustrating a Kubernetes source; requires cluster/RBAC-appropriate configuration.
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
```

Declaring only `role: pod` is **not enough** for a production-ready target set: you need to determine endpoints/ports, filter namespaces, select pod labels, configure API permissions, verify network routing, and add `relabel_configs`. Without filtering, the number of discovered targets can be huge or addresses may be unusable.

### 4.3. `relabel_configs`: Modifying the **Target** List and Labels

After discovery and **before scraping**, each target passes through `relabel_configs` rules in order. Internal labels formatted as `__...` and discovery metadata such as `__meta_kubernetes_namespace` help decide which targets are kept and which labels are created. Internal labels are normally stripped before data becomes time-series labels, except for those transformed into regular labels.

```yaml
# Illustrative snippet inside a scrape job with Kubernetes pod discovery
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production

  - source_labels: [__meta_kubernetes_pod_label_app]
    action: replace
    target_label: app
```

The first rule keeps only pods with a matching namespace; the second converts the pod label `app` from metadata into a regular `app` label. Available metadata depends on the discovery role and actual cluster data. This is a **configuration snippet** that must be combined with a discovery job and appropriate port/address selection.

Common actions:

| `action` | Typical Effect | Use Case |
|---|---|---|
| `keep` | Keeps only targets/series whose value matches `regex` | Select the right namespace or service group |
| `drop` | Drops targets/series whose value matches `regex` | Exclude objects you do not want to monitor |
| `replace` | Creates or modifies the target label value | Attach `app`, `team`, or rewrite `__address__` |
| `labeldrop` | Removes labels whose label name matches the regex | Strip excess labels after discovery or scraping |
| `labelkeep` | Keeps only label names matching the regex | Control the retained label set; use very carefully |

**Rule order matters**: earlier actions can alter the input data for subsequent actions. An overly broad `drop` rule can make all targets disappear from the Targets view. `labeldrop`/`labelkeep` operations must retain enough labels so distinct series do not collide into duplicates.

### 4.4. `metric_relabel_configs`: Filtering Samples After Scraping

`metric_relabel_configs` runs **after the endpoint returns metrics and before samples are written to the TSDB**. It can be used to drop unnecessary metrics or strip high-cost labels. Example:

```yaml
scrape_configs:
  - job_name: app
    static_configs:
      - targets: ["app:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: debug_.*
        action: drop
```

The rule above drops **scraped samples** whose metric name starts with `debug_` before ingestion. It **does not save scrape HTTP traffic** because Prometheus has already received the payload. Series generated automatically during scraping, such as `up`, are not affected in the same way as endpoint samples by `metric_relabel_configs`.

Comparing the three filtering layers:

| Stage | Data Considered | What Can Be Saved? |
|---|---|---|
| **Service discovery** | Targets returned by the discovery source | Helps specify the right candidate set; avoids bulky static configs |
| **`relabel_configs`** | Targets and metadata **before scraping** | Can drop unneeded targets altogether, reducing requests and ingestion |
| **`metric_relabel_configs`** | Metric samples **after scraping** | Can reduce series/samples stored in TSDB, while still paying payload scrape cost |

For **cardinality** issues, the best approach is usually **fixing instrumentation at the source** so it does not emit `request_id`, `session_id`, `user_id`, or ID-bearing URLs as labels. Use relabeling to filter when genuinely needed, while measuring its impact on scrape and TSDB metrics.

## 5. The `rule_files` Block: Loading Recording Rules and Alerting Rules

`rule_files` is a **list of paths to rule files**, not where you directly declare PromQL expressions for each alert:

```yaml
rule_files:
  - /etc/prometheus/rules/recording.yml
  - /etc/prometheus/rules/alerts/*.yml
```

Referenced files contain `groups` and `rules`. Example **contents of a separate rule file**:

```yaml
groups:
  - name: checkout.rules
    interval: 30s
    rules:
      - record: job:checkout_requests:rate5m
        expr: sum(rate(http_requests_total{job="checkout"}[5m]))

      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{job="checkout"}[5m]))
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout has high HTTP 5xx rate"
```

The two rule types produce different outcomes:

- **Recording rules** with the `record` field evaluate a PromQL expression and store the result under a new metric name, useful for queries frequently reused in dashboards or alerts.
- **Alerting rules** with the `alert` field create alert states when a PromQL condition is met. `for: 10m` requires the condition to persist continuously long enough before the alert transitions to *firing* (according to the rule evaluation schedule).

A group's `interval` field can override `global.evaluation_interval` for that group. Prometheus must have **file paths that actually exist and are readable**. The 5xx error example above requires checking minimum traffic, zero denominators, and missing data before using it for production alerting. Avoid creating too many recording rules with unbounded dynamic labels, since precomputed data also creates time series in the TSDB.

## 6. The `alerting` Block: How Prometheus Contacts Alertmanager

```yaml
alerting:
  alertmanagers:
    - scheme: http
      static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
```

**Prometheus** evaluates alerting rules and sends generated alerts to configured Alertmanagers. **Alertmanager** handles *grouping*, *inhibition*, *silencing*, and routing to notification channels. Notification recipients, receivers, routing trees, and notification policies generally belong in **Alertmanager's own configuration**, not under `alerting` in `prometheus.yml`.

This is a typical processing chain:

```text
Prometheus scrapes metrics
    -> PromQL in alerting rule
    -> pending/firing state
    -> sends alert to Alertmanager
    -> grouping, routing, inhibition, silencing
    -> notification receiver system
```

Service discovery can be used to discover Alertmanagers instead of static lists; when authentication or TLS is required, configure the corresponding connection properties. If Prometheus shows a *firing* alert but no notification is received, check **both the rule state and Alertmanager delivery/routing**, rather than only tuning PromQL thresholds.

## 7. `remote_write` and `remote_read`: Remote Storage Integration

By default, Prometheus writes metrics to each server's **local TSDB**. In multi-cluster architectures or when long-term retention is needed, you can integrate backends supporting Prometheus protocols.

### 7.1. `remote_write`

Example — **enable only when a real receiver exists**:

```yaml
remote_write:
  - url: https://metrics-backend.example.invalid/api/v1/write
    remote_timeout: 30s
```

Explanation:

- This is an **illustrative endpoint**, not a usable address; replace it with a compatible remote-write receiver and configure authentication/TLS for your environment.
- Prometheus continues scraping and writing to its local TSDB; the remote write component forwards samples to the external backend, with corresponding queues, retry mechanisms, and limits.
- If the remote endpoint is slow or unavailable, monitor the remote-write queue status, pending sample count, failures, and data loss risk during prolonged outages.
- Two HA Prometheus instances both using remote write may send two sets of samples for the same target; the backend must be configured to identify/deduplicate replicas if a single unified series is desired.

### 7.2. `remote_read`

```yaml
remote_read:
  - url: https://metrics-backend.example.invalid/api/v1/read
```

`remote_read` allows Prometheus to consult data from a compatible remote-read service during queries. This is a different flow from `remote_write`: one **sends samples out**, while the other **receives data to answer queries**. Not every backend supporting remote write also supports remote read. Enabling both does not mean HA data automatically synchronizes without verifying compatibility or query performance.

### 7.3. Distinguishing Remote Storage Configuration From Local TSDB

Several critical decisions regarding **local TSDB path, retention time, and storage size** are **Prometheus startup parameters**, not `global.scrape_*` fields:

```text
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=15d
```

The flags above illustrate choosing the configuration file, local TSDB path, and 15-day retention. Exact startup syntax depends on container, systemd, or Kubernetes setup. Each Prometheus replica needs **its own storage**; adding remote write does not turn the local TSDB into a shared multi-writer store. Some advanced TSDB options may exist in YAML configuration in supported versions, but the `--storage.tsdb.path` and `--storage.tsdb.retention.time` flags in this example are **command-line flags**.

## 8. Configuring Secure Endpoint Access

For an internal endpoint over HTTPS with a bearer token, you can declare:

```yaml
scrape_configs:
  - job_name: private-api
    scheme: https
    metrics_path: /metrics
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/api-metrics-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets:
          - private-api.internal:8443
```

For this configuration to work, the Prometheus container/process must be able to **read** the secret and CA file; the target server must have valid TLS and accept the token. Avoid embedding tokens directly in repositories or logs. Do not enable `insecure_skip_verify` merely to bypass certificate errors in real operations; configure a trusted CA and correct hostname instead.

Metrics ports and endpoints should only grant access to required sources. Distinguish the **scrape connection path** (Prometheus → application) from Prometheus's own **control/UI connection path**. Reload or administrative endpoints, if enabled, require appropriate access restrictions.

## 9. Configuration Change Lifecycle: Validate, Apply, Verify

Successfully editing YAML does not prove the server is using the new configuration. Operational workflow should include **syntax checking, applying, and observing behavior**.

### Step 1 — Validate YAML and Prometheus Schema

```bash
promtool check config /etc/prometheus/prometheus.yml
```

`promtool` validates configuration according to the corresponding tool version and can catch structural errors, invalid fields, or errors in referenced rule files. Rules can be checked separately:

```bash
promtool check rules /etc/prometheus/rules/recording.yml
```

Validation commands **do not prove** that DNS, TLS, credentials, target addresses, Alertmanager, or remote storage will be reachable when the server runs. Avoid running a `promtool` version too different from the deployed Prometheus version.

### Step 2 — Apply Changes

Prometheus supports reloading configuration via the `SIGHUP` signal in supported environments. If the server is started with `--web.enable-lifecycle`, you can trigger a reload over HTTP:

```bash
curl -X POST http://127.0.0.1:9090/-/reload
```

This command only illustrates the local endpoint when the lifecycle API is enabled. Do not expose control APIs to untrusted networks. In Kubernetes/Helm or operator-managed environments, updates may go through configuration resources, platform reload mechanisms, or rollouts depending on deployment design.

### Step 3 — Verify Configuration Is Actually Active

After reloading or restarting, check:

1. **Prometheus logs**: no parse/reload errors or access errors for config/rule files.
2. **Status → Configuration**: the configuration currently used by Prometheus matches expectations.
3. **Status → Targets**: targets appear properly, with `UP` status or a clear scrape error reason.
4. **Status → Service Discovery** (if applicable): targets are discovered and transformed via relabeling as designed.
5. **Rules/Alerts**: rule groups are loaded, expressions return data, and alerts transition states properly in test scenarios.
6. **Alertmanager/remote endpoints**: verify connectivity and queue/communication error metrics if integrations are configured.

Useful self-check queries:

```promql
# Scrape succeeded (1) or failed (0) for still-configured targets
up{job="checkout"}

# Current number of series in the TSDB head
prometheus_tsdb_head_series

# Status of the most recent config reload (if metric exists in running version)
prometheus_config_last_reload_successful

# Compare scraped sample count with remaining samples after metric relabeling
scrape_samples_scraped{job="checkout"}
scrape_samples_post_metric_relabeling{job="checkout"}
```

`up=1` only proves **the most recent scrape succeeded**; it does not confirm the service's business logic is healthy. If a target is dropped by `relabel_configs`, that target may **no longer have an `up` series** to evaluate. Therefore, check both the **expected target count** and discovery output.

## 10. Common Configuration Errors and Diagnosis

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Prometheus fails to start/reload | Bad YAML indentation, unsupported field, timeout exceeding interval, broken rule file | `promtool check config`, error messages, and version |
| Job missing from Targets | Job not loaded, reload failed, empty discovery, or dropped by relabeling | Status → Configuration, Service Discovery, and relabel rules |
| Target appears but `up=0` | Wrong DNS/port/path, timeout, TLS, credentials, or endpoint error | Inspect last scrape error, test connectivity **from Prometheus's environment** |
| `up=1` but expected metric missing | App not instrumented, different metric name, or dropped by metric relabel | Check `/metrics`, Query, `metric_relabel_configs`, and sample counts |
| New config is in file but has no effect | Not reloaded, reload rejected, wrong mount, or wrong instance edited | Check runtime config and logs of each replica |
| Alert firing but notifications not sent | Wrong Alertmanager address, broken connection, or misconfigured route/receiver | Check alerting targets, logs, and Alertmanager config |
| Remote write backlog growing | Slow/failing remote endpoint, bad auth, bandwidth limit | Remote write metrics, TLS/auth, queue, and sample limits |
| RAM/disk growing fast after adding job | Cardinality from dynamic labels, too many targets/buckets, or overly frequent scraping | `prometheus_tsdb_head_series`, analyze labels/metrics, optimize instrumentation |
| Two HA replicas have similar but non-identical data | Independent scrape schedules and TSDBs, different timestamps | Check external labels and external dedup/query layer |

### 10.1. Common Pitfall: Using `metric_relabel_configs` to Reduce Scrape Load

If an application returns **20 MB of data per scrape** and we use metric relabeling to drop 90% of series, Prometheus still has to download and parse the request payload before applying drop rules. To significantly reduce cost at the source, fix the exporter/instrumentation, reduce exported metrics/labels, select targets carefully, or adjust the interval. Metric relabeling remains useful for limiting samples **written** to the TSDB.

### 10.2. Common Pitfall: Putting High-Cardinality Labels in `static_configs`

```yaml
# Do not design labels that grow per user or per request.
static_configs:
  - targets: ["checkout:8080"]
    labels:
      service: checkout
      environment: production
```

The example above uses labels with relatively stable value sets. Do not attach `user_id`, `request_id`, or ID-containing URLs to per-metric labels. With `100` routes × `5` status codes × `10` instances, there can already be **5,000 combinations** for a single metric; classic histograms multiply further by bucket count plus `_sum` and `_count` series as combinations occur. Evaluate cardinality from label design **before** scaling up scraping.

## 11. Hands-On Exercise: Write a Configuration for Three Monitoring Sources

**Context:** You need to monitor Prometheus, a `checkout` API with two instances, and a target set from file service discovery. The API already exports metrics at `/metrics`; all addresses in this exercise are assumed reachable from Prometheus.

### 11.1. Requirements

1. Scrape Prometheus at `localhost:9090` and the API at `checkout-1:8080`, `checkout-2:8080`.
2. All targets use a 30-second interval, except `checkout` which uses 15 seconds and a 10-second timeout.
3. For `checkout`, add labels `service="checkout"`, `environment="lab"`.
4. Add a job reading its target list from `/etc/prometheus/targets/nodes-*.yml`.
5. Load rule files in `/etc/prometheus/rules/*.yml`.
6. Configure Alertmanager only if you are actually running that service in your lab environment.

### 11.2. Reference Solution

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prometheus-lab

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: lab

  - job_name: node-exporters
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/nodes-*.yml
        refresh_interval: 1m
```

A discovery file for `node-exporters` might look like:

```yaml
# /etc/prometheus/targets/nodes-lab.yml
- targets:
    - node-1:9100
    - node-2:9100
  labels:
    environment: lab
    role: worker
```

**Execution and Observation:**

1. Prepare actual endpoints and discovery files, ensuring hostnames resolve. If you do not have rule files yet, omit the `rule_files` line or create valid rule files at the exact path.
2. Run `promtool check config` with the configuration file path. Fix all reported errors before reloading.
3. Reload configuration or start Prometheus according to your environment; open **Status → Targets** to confirm the two checkout instances and node exporters.
4. Query `up{job="checkout"}`; when both targets scrape successfully, you expect two series with different `instance` labels, each equal to `1`.
5. Try stopping one exporter in the lab; observe `up=0` while the target remains in configuration/discovery. Then remove the target from the discovery file and check the change in Targets; distinguish **scrape failure** from **target no longer discovered**.
6. Use `prometheus_tsdb_head_series` to observe the series count trend, then reason about the impact of adding thousands of dynamic label values.

### 11.3. Self-Check Questions

**Question 1.** Global scrape is 30s, and a job scrape is 15s. Which interval do targets in that job use?

**Answer:** 15s, because the scrape job setting overrides the corresponding default in `global`.

**Question 2.** To drop all targets in the `dev` namespace before sending HTTP scrapes, which relabeling type should be used?

**Answer:** `relabel_configs` after service discovery, with `action: drop` and a matching namespace matcher; do not use `metric_relabel_configs` because it only processes already-scraped samples.

**Question 3.** Can `--storage.tsdb.path` be written directly inside `global`?

**Answer:** No. That is a server startup flag; `global` is for Prometheus configuration schema fields such as scrape/evaluation intervals and external labels.

**Question 4.** An alert is firing, but on-call engineers receive no notification. Where should you check?

**Answer:** Check Prometheus's connection to Alertmanager under `alerting`, then check route/receiver configuration, silences/inhibition, and delivery status in Alertmanager.

**Question 5.** Does `external_labels: {replica: prom-a}` turn the TSDBs of Prometheus A and B into a shared store?

**Answer:** No. The replica label helps distinguish sources in external communication flows; each Prometheus still scrapes and stores its TSDB independently.

## Takeaways

- `prometheus.yml` instructs the **Prometheus server**: defaults in `global`, collection targets in `scrape_configs`, rule files in `rule_files`, and alert destinations in `alerting`.
- **`relabel_configs` applies before scraping**, whereas **`metric_relabel_configs` applies after scraping but before ingestion**; choose the right place to process targets and labels.
- `remote_write`/`remote_read` are **optional integrations** and do not replace designing local TSDB, HA, retention, and deduplication.
- In the examples, **storage path and retention** options are set via server startup flags; Alertmanager has its own configuration file.
- Always run **`promtool check config`**, reload the right instance, and verify via **Configuration, Targets, Rules, logs, and PromQL**. Valid YAML does not guarantee targets are reachable.
- Start from the metrics you need to observe and manage **label cardinality, target count, scrape intervals, rules, and resource limits** to prevent Prometheus from becoming a bottleneck.

## References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): file structure, fields, and configuration merging rules.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): minimal scrape config example and steps to run Prometheus.
- [Prometheus — Configuration file service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config): file discovery syntax and target updates.
- [Prometheus — Configuration relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): relabel actions, internal labels, and processing order.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): defining and validating recording rules.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): conditions, `for` duration, and alert labels/annotations.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload and server management endpoints.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, retention, and remote storage.
