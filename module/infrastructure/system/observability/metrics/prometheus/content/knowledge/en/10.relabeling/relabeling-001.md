# What Is Relabeling and at Which Stage Is It Applied?

## 1. Objective: Understanding relabeling as a data-processing step with a clear position

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus needs to know *where to scrape*, *which measurements to store*, *which series to send to external systems*, and *what labels to attach to alerts*. **Relabeling** is the mechanism for transforming or filtering a **label set** according to a sequence of configuration rules. It is commonly used to standardize metadata, attach labels for querying purposes, change scrape endpoints, drop targets that do not need monitoring, or select data to be sent out.

Relabeling **is not** a PromQL query, does not sum metric values, does not change how a Counter is incremented in the application, and does not generate new history for a metric on its own. The outcome depends on **its position in the pipeline**: the same operation in `relabel_configs` and `metric_relabel_configs` can produce completely different behavior.

Upon completing this lesson, learners will be able to:

- Distinguish between **target relabeling, metric relabeling, write relabeling, and alert relabeling**.
- Know **whether it runs before or after scrape**, **before or after TSDB storage**, and **before or after external labels are applied**.
- Understand internal label groups `__address__`, `__meta_*`, `__name__`, `__param_*`, and `__tmp*`.
- Read and predict the results of actions such as `replace`, `keep`, `drop`, `labelmap`, `labeldrop`, `labelkeep`, and several other operations.
- Recognize the risks of **cardinality, incorrect series identity, duplicate samples**, and masked monitoring signals.
- Self-verify configurations using `promtool`, the Service Discovery/Targets UI, and PromQL.

## 2. The big picture: four points where relabeling is applied

Prometheus has four common relabeling configuration groups, each acting on a different object and at a different point in time:

| Configuration group | Applied to | Stage | What can it do? |
| --- | --- | --- | --- |
| **`relabel_configs`** | **Target labels** from discovery/static config | **Before scrape** | Keep/drop targets, change address, scheme, path, URL parameters, or attach target labels |
| **`metric_relabel_configs`** | **Samples/series** just fetched from the endpoint | **After scrape, before TSDB ingestion** | Drop metrics, rename/create/delete sample labels, filter the amount of data written |
| **`write_relabel_configs`** | Series prepared to be sent via a `remote_write` | **Before sending to remote endpoint**, after external labels | Select metrics/labels sent from Prometheus to an external backend |
| **`alert_relabel_configs`** | Label set of alerts prepared to be sent to Alertmanager | **Before sending alerts**, after external labels | Standardize/modify alert labels for routing or deduplication |

```mermaid
flowchart TD
    D["Service discovery / static targets"] --> R1["1. relabel_configs<br/>TARGET labels"]
    R1 -->|Target kept| S["HTTP scrape /metrics"]
    R1 -->|Target dropped| DROP["Do not scrape target"]
    S --> M["2. metric_relabel_configs<br/>SCRAPED samples"]
    M -->|Samples kept| TSDB[("Local TSDB")]
    M -->|Samples dropped| DISCARD["Do not ingest those samples"]
    TSDB --> Q["PromQL / recording rules"]
    Q --> RULE["Recording-rule results<br/>stored as series"]
    RULE --> TSDB
    TSDB --> EXT["Add external_labels when sending externally"]
    EXT --> R3["3. write_relabel_configs<br/>REMOTE_WRITE series"]
    R3 --> REMOTE["Remote storage"]
    Q --> ALERT["Evaluate alerting rules"]
    ALERT --> AEXT["External labels for alerts"]
    AEXT --> R4["4. alert_relabel_configs<br/>ALERT labels"]
    R4 --> AM["Alertmanager"]
```

This diagram is conceptual: Prometheus does not require configuring all four groups. Recording rules create series stored in the TSDB; this new data can also participate in remote write, even though it **does not pass through a scrape endpoint's metric relabeling**. Remote write has its own queue and sending mechanism, so "before sending" does not mean every scraped sample is immediately pushed to the backend.

**Core question:** Are you trying to modify **targets**, **local metric samples**, **remotely sent data**, or **alert labels**? Answering correctly determines the right configuration field.

## 3. Target relabeling: processing labels before Prometheus scrapes

`relabel_configs` resides **inside a `scrape_configs` job**. It runs on each target discovered by the system: from `static_configs`, DNS SD, Kubernetes SD, Consul SD, file SD, and other discovery mechanisms.

Prometheus may know temporary information such as:

```text
__address__="10.10.4.21:8080"
__scheme__="http"
__metrics_path__="/metrics"
job="orders-api"
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_name="orders-api-7b4f..."
__meta_kubernetes_pod_label_app="orders"
```

Labels of the form `__meta_*` are **metadata provided by service discovery**; the exact names depend on the discovery mechanism. Pure `static_configs` will not automatically produce Kubernetes metadata.

A target relabeling rule can:

1. **Keep or drop targets** based on namespace, role, or discovery labels.
2. **Replace `__address__`** to scrape another endpoint, such as a proxy or Blackbox Exporter.
3. **Modify `__scheme__`**, `__metrics_path__`, or `__param_<name>` when special handling is needed.
4. **Copy internal metadata into regular labels** such as `namespace`, `app`, or `team` for use in PromQL.
5. **Maintain a distinct identity key** for each metrics source.

### Example: selecting production targets and attaching a service name

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    static_configs:
      - targets: ["orders-1:8080", "orders-2:8080"]
        labels:
          environment: production
          team: payments
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

      - target_label: service
        replacement: orders
        action: replace
```

In this example, all targets with `environment="production"` are kept, and other targets will be dropped before scraping. Every sample from the remaining targets will carry the target labels `job="orders-api"`, `environment="production"`, `team="payments"`, `service="orders"`, and typically a distinct `instance` such as `orders-1:8080` or `orders-2:8080`.

If you change `regex` to `staging` while the targets only have `production`, **all targets can be dropped**, not just the `environment` label. In that case, there is no `up` series corresponding to the dropped targets: `up=0` is only for targets that **still exist in the scrape set but fail to scrape**.

## 4. Internal labels and their lifecycle

Labels starting with `__` have a special role in Prometheus; many only exist **while preparing targets** and are discarded after target relabeling.

| Label | Common role |
| --- | --- |
| `__address__` | The `host:port` address used for scraping; initially comes from discovery |
| `__scheme__` | Scheme `http` or `https` |
| `__metrics_path__` | Metrics endpoint path, typically `/metrics` by default |
| `__param_<name>` | Value of a URL query parameter used for scraping |
| `__scrape_interval__` | Configured scrape interval for the target |
| `__scrape_timeout__` | Scrape timeout for the target |
| `__meta_*` | Metadata provided by the discovery mechanism; e.g., Kubernetes pod labels, DNS SRV records |
| `__tmp*` | Prefix reserved for temporary labels usable across multiple relabeling steps |
| `__name__` | Metric name when operating on a sample/series |

The `__name__` label does not have the same meaning as `__address__`: `__name__` identifies the **metric** in a series and is meaningful when filtering samples in `metric_relabel_configs` or `write_relabel_configs`. Meanwhile, `__address__` controls the **scrape address** at the target stage.

### Why copy `__meta_*`?

Suppose target discovery has:

```text
__meta_kubernetes_namespace="production"
__meta_kubernetes_pod_label_app="orders"
```

These labels will not automatically appear in regular series. To preserve context for queries:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_label_app]
    target_label: app
```

After relabeling, samples can carry `namespace="production"` and `app="orders"`. These two new labels **become part of the series identity**, which can impact cardinality and history. Do not copy dynamic metadata en masse (pod UID, container ID, frequently changing annotations) if you do not need to analyze by them.

### Default rule for `instance`

If there is no `instance` label after target relabeling, Prometheus typically sets `instance` to the final `__address__` value. Therefore, changing `__address__` can cause `instance` to change as well. If you explicitly assign `instance`, you must ensure it **distinguishes the sources**. Two targets returning different Counters with the same final label set risk writing data into the same series.

## 5. Metric relabeling: after HTTP scrape, before writing to TSDB

`metric_relabel_configs` also sits inside `scrape_configs`, but it runs **after Prometheus has fetched and parsed samples from the endpoint**. It does not decide whether to send an HTTP request to the target.

For example, an application exposes these metrics:

```text
api_http_requests_total{method="GET",code="200"} 1000
api_http_requests_total{method="POST",code="500"} 8
api_request_duration_seconds_sum{route="/orders"} 12.5
api_request_duration_seconds_count{route="/orders"} 100
debug_request_payload_bytes{request_id="req-123"} 200
```

Suppose the metric `debug_request_payload_bytes` must not enter the TSDB because `request_id` is too volatile. You can filter it out after scraping:

```yaml
scrape_configs:
  - job_name: orders-api
    static_configs:
      - targets: ["orders-1:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: debug_request_payload_bytes
        action: drop
```

Result: Prometheus still scrapes the `orders-1:8080/metrics` endpoint, but does not store samples of `debug_request_payload_bytes`. Other metrics can still be written.

**Key point:** metric relabeling takes place **after the exporter has generated the response and Prometheus has received the data**. It can reduce the number of series stored in the TSDB and the number of samples forwarded down certain processing paths, but it **does not reduce metric generation cost in the application, HTTP bytes transferred, or initial parsing work**. When a dangerous label is generated per request, fix the instrumentation at the source instead of relying solely on filters.

### Metric relabeling and scrape-generated series

Prometheus automatically generates series such as `up` to report scrape status. `metric_relabel_configs` **does not apply to automatically generated series such as `up`**. Therefore, a metric relabeling `drop` rule by name is not a reliable way to hide `up`. Similarly, distinguish scrape-process metrics (`scrape_duration_seconds`, `scrape_samples_scraped`, etc.) from samples exposed by the exporter.

### Risk of modifying labels and creating collisions

Suppose the exporter exposes:

```text
api_http_requests_total{code="200"} 100
api_http_requests_total{code="500"} 5
```

If you use:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: code
```

both series end up with the same name and label set `api_http_requests_total`. **Prometheus does not automatically add 100 + 5**; there may be duplicate sample/timestamp errors or rejected/failed writes. To aggregate across `code`, keep the distinguishing label at the source and use:

```promql
sum without (code) (
  rate(api_http_requests_total[5m])
)
```

Note that `rate()` calculates the rate of each Counter before `sum`, ensuring resets are handled accurately per series.

## 6. Write relabeling: before sending samples to remote write

`write_relabel_configs` is placed **inside each `remote_write` entry**, not under `scrape_configs`. It applies to data about to be sent from Prometheus to a remote storage system, such as a long-retention metrics backend or a centralized collection system.

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: prometheus-a

remote_write:
  - url: https://metrics-receiver.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "(api_http_requests_total|api_request_duration_seconds_.*)"
        action: keep
```

In this example, only series whose metric name matches the expression are sent through **that remote write endpoint**. Other metrics can still exist and be queried in the **local TSDB**.

**Important order:** write relabeling is applied **after external labels are added** to outbound data. Thus, a rule in `write_relabel_configs` can evaluate `cluster` or `replica` labels from `global.external_labels`. External labels are primarily used for data/alerts sent to external systems; they do not automatically appear as new labels in every local instant query.

If you have **two** `remote_write` destinations, each destination can have a different set of `write_relabel_configs`. Dropping a metric at endpoint A does not guarantee that metric is also dropped at endpoint B.

### Differences from metric relabeling

| Question | `metric_relabel_configs` | `write_relabel_configs` |
| --- | --- | --- |
| Applied before local TSDB? | **Yes** | **No** |
| Reduces locally stored samples? | Can | No |
| Reduces data sent to a remote endpoint? | Can, because data was dropped before storage | **Yes**, per that endpoint's configuration |
| Can filter recording-rule series? | No; recording-rule outputs do not pass through scrape metric relabeling | Can, because recording-rule outputs can be sent via remote write |
| Configuration path | `scrape_configs[].metric_relabel_configs` | `remote_write[].write_relabel_configs` |

**Do not use write relabeling to solve local TSDB RAM/disk shortages**: the data has already entered the local pipeline before being filtered for the remote endpoint. To reduce local load, reduce labels/metrics at the source, filter targets or metrics before ingestion, and monitor the impact of the configuration.

## 7. Alert relabeling: before sending alerts to Alertmanager

`alert_relabel_configs` is a **top-level** Prometheus configuration (under `alerting`), not placed inside each `scrape_configs`. It applies to **alert labels** after `external_labels` have been added, before sending alerts to Alertmanager.

For example, an HA Prometheus pair may evaluate the same alert, but use different `replica` external labels:

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: prometheus-a

alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

Meaning: drops the `replica` label from outgoing alerts, allowing two HA Prometheus instances to produce **the same alert label set** so Alertmanager can deduplicate them when the remaining labels and alert identity match. This is a common pattern for HA, and **should not be applied blindly** if the replica label carries routing value or is needed to distinguish the alert source.

Alert relabeling **does not modify recording/alerting rule definitions in files**, does not alter sample values in the TSDB, and does not change metric query results. It affects the **outgoing alert payload**. If you want to change labels stored/evaluated by a rule, check the rule's expression and labels directly.

## 8. What fields make up a relabeling rule?

A rule has the form:

```yaml
- source_labels: [label_a, label_b]
  separator: ";"
  regex: "(.*)"
  action: replace
  target_label: some_label
  replacement: "$1"
```

**Processing order:**

1. Fetch the values of the labels in `source_labels`, in the exact order declared.
2. Join those values using `separator` (default `;`). Missing labels typically contribute an empty string.
3. Match the resulting string against `regex` using **RE2**. Regex in relabeling is treated as **anchored to the entire string**; to match a substring, express it explicitly, e.g., `.*api.*`.
4. Perform `action`; depending on the action, use `target_label` and `replacement`.
5. Apply **the next rule to the label set already transformed by the previous rule**.

Common default values: `separator: ";"`, `regex: "(.*)"`, `replacement: "$1"`, and `action: replace`. The `target_label` field is required for label-writing actions such as `replace`. Other actions have their own valid field sets; do not copy every field for every action if they are not supported.

### Example: joining two source labels

```yaml
relabel_configs:
  - source_labels: [environment, service]
    separator: "/"
    regex: "([^/]+)/([^/]+)"
    target_label: workload
    replacement: "$1:$2"
    action: replace
```

If a target has `environment="prod"` and `service="orders"`, the new label is `workload="prod:orders"`. If one value is missing and the regex does not match, the `replace` rule **does not write a new label** in this example. Regexes must be designed for the source format; do not assume all labels are always present.

### RE2 and error-prone details

- RE2 does not support some regex features such as **lookarounds**; do not copy a complex PCRE regex into Prometheus without testing.
- Regex matches the **entire string** after Prometheus anchors it; `regex: api` does not match `api-prod`, whereas `regex: "api.*"` can match.
- When `source_labels` contains multiple labels, the default concatenation uses `;`, e.g., `"prod;orders"`.
- Steps run sequentially: a `labeldrop` rule can delete a label that a subsequent rule intends to use.
- A rule whose regex does not match behaves according to its `action`: with `replace` it usually makes no change; with `keep` the target/sample will be dropped.

## 9. Important actions and how to use them properly

| Action | Effect | Common use case |
| --- | --- | --- |
| `replace` | Replace or create target label from regex/replacement | Set `team`, `service`, rewrite `__address__` |
| `keep` | Keep object **only when** regex matches source value | Scrape only production namespace |
| `drop` | Drop object **when** regex matches | Drop test targets or debug metrics |
| `labelmap` | Rename/copy **label names** matching regex to new names | Select Kubernetes metadata to keep |
| `labeldrop` | Remove **labels whose names** match regex | Remove unneeded labels from outbound data |
| `labelkeep` | Keep only **label names** matching regex, drop the rest | Restrict label set for a specific pipeline |
| `hashmod` | Hash source string, take remainder modulo `modulus`, write to target label | Shard target list |
| `lowercase` / `uppercase` | Normalize case of source value and write to target label | Normalize `environment` or `region` |
| `keepequal` / `dropequal` | Compare source value with `target_label` value | Keep/drop when two values are equal/different |

**Note:** `labelmap`, `labeldrop`, and `labelkeep` match on **label names**, not label values. For example, `labeldrop regex: "pod_uid"` removes the label named `pod_uid`; it does not remove every label whose value is a pod UID.

### Example: drop dev targets before scrape

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: dev
    action: drop
```

### Example: drop a debug metric after scrape

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "debug_.*"
    action: drop
```

### Example: keep specific Kubernetes pod labels

```yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"
```

The two metadata labels `__meta_kubernetes_pod_label_app` and `__meta_kubernetes_pod_label_team` can be converted into `app` and `team` labels. Do not use `labelmap regex: "__meta_kubernetes_pod_label_(.*)"` indiscriminately for all pod labels; volatile metadata can inflate cardinality.

### Example: hashmod for target sharding

```yaml
relabel_configs:
  - source_labels: [__address__]
    modulus: 2
    target_label: __tmp_shard
    action: hashmod

  - source_labels: [__tmp_shard]
    regex: "0"
    action: keep
```

This is **the configuration for shard 0 of two shards**. Another Prometheus using `regex: "1"` with the same hashing can take the remaining targets. Sharding requires synchronizing configuration across shards, handling HA, and observing missing targets; if you use only the configuration above on a single Prometheus, targets belonging to shard 1 will **not be scraped**.

## 10. Blackbox Exporter scenario illustrating target relabeling

For example, Prometheus needs to check HTTP `https://shop.example.com/health` using Blackbox Exporter running at `blackbox:9115`. The initial target is the **URL to probe**, but the endpoint scraped by Prometheus must be the exporter.

```yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: ["http_2xx"]
    static_configs:
      - targets:
          - "https://shop.example.com/health"
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: "blackbox:9115"
```

### Step-by-step tracking of changes

| Stage | `__address__` | `__param_target` | `instance` |
| --- | --- | --- | --- |
| Newly created target | `https://shop.example.com/health` | Not present yet | Not present yet if unassigned |
| After rule 1 | Unchanged | `https://shop.example.com/health` | Not present yet |
| After rule 2 | Unchanged | Unchanged | `https://shop.example.com/health` |
| After rule 3 | `blackbox:9115` | Unchanged | Retains URL to probe |

The scrape request sent to Blackbox Exporter is roughly:

```text
GET http://blackbox:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.com%2Fhealth
```

The exporter then performs the HTTP probe to `shop.example.com`. `up{job="blackbox-http"}=1` only indicates **scraping metrics from the exporter succeeded**; `probe_success{job="blackbox-http"}=1` is the signal that the probe passed according to the module. This example shows **target relabeling can redirect the scrape address**, something `metric_relabel_configs` cannot do because by then the HTTP request has already completed.

## 11. Rule placement in the `prometheus.yml` structure

A common configuration mistake is writing the right rule at **the wrong YAML nesting level**. Summary example of placements:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-hcm

scrape_configs:
  - job_name: orders-api
    static_configs:
      - targets: ["orders-1:8080", "orders-2:8080"]
        labels:
          environment: production

    # 1. Before scrape: target labels.
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    # 2. After scrape: sample labels, before local TSDB.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

# 3. Before sending samples to remote write endpoint.
remote_write:
  - url: https://metrics-receiver.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "(api_.*|prometheus_.*)"
        action: keep

# 4. Before sending alerts to Alertmanager.
alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

This configuration **illustrates placement**, not a complete production setup: `remote_write.url` is only a placeholder address and requires proper TLS, authentication, network permissions, and receiving capacity. Do not use an overly narrow `keep` regex if it unintentionally drops metrics essential for the backend.

## 12. How does relabeling change series identity?

Prometheus stores a time series by **metric name + entire final label set**. Therefore, operations like `replace`, `labelmap`, or `labeldrop` can change the identity of incoming data.

Suppose before the change:

```text
http_requests_total{job="orders",instance="orders-1:8080",environment="prod"} 100
```

After relabeling changes `environment="prod"` to `environment="production"`:

```text
http_requests_total{job="orders",instance="orders-1:8080",environment="production"} 110
```

Even though it is still one Counter from the same process, the two different label sets create **two distinct series**. The old series does not have its history rewritten retroactively; it stops receiving new samples and eventually becomes stale for instant queries. Grafana or alerting rules still filtering on `environment="prod"` may see no new data after the configuration is applied.

### Do not treat relabeling as addition

If you want to see the total rate across multiple instances:

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

That is aggregation via PromQL, not dropping the `instance` label with relabeling. Dropping distinguishing labels too early can cause **series identity collisions** or lose the ability to detect individual instances.

### How does cardinality change?

With 8 instances, 10 routes, and 3 valid statuses per route, one Counter can produce at most:

```text
8 instances × 10 routes × 3 statuses = 240 series
```

If you also copy a `request_id` label that takes a new value per request, cardinality can surge sharply. Dropping that label with `metric_relabel_configs` can cause **collisions** if samples contain multiple request ID values in a single scrape. The proper design is not putting `request_id` into metric labels in the application in the first place.

If classic histograms are used, each label combination is also multiplied by the number of buckets, `_sum`, and `_count`; attaching metadata via target relabeling can affect **all** series of that target.

## 13. What can relabeling NOT do?

This is an important boundary when choosing a solution:

| Goal | Is relabeling suitable? | Better approach if not |
| --- | --- | --- |
| Scrape only `production` targets | **Yes, target relabeling** | — |
| Redirect endpoint from probe URL to Blackbox Exporter | **Yes, target relabeling** | — |
| Exclude a group of debug metrics from local TSDB | **Yes, metric relabeling** | Better if debug instrumentation can be removed at source |
| Send only business metrics to remote write A | **Yes, write relabeling** | — |
| Drop `replica` external label before sending HA alerts | **Yes, alert relabeling** | — |
| Add two different Counters into one meaningful number | **No** | PromQL `sum(rate(...))` or recording rule |
| Change a numeric sample value from 100 to 200 | **No** | Fix measurement source or use PromQL for post-ingest math |
| Reduce data exporter must build/send over HTTP via metric relabeling | **No** | Reduce metrics/labels at source or select fewer targets |
| Immediately delete historical series after label change | **No** | Retention, controlled TSDB admin APIs, or backend retention mechanism |
| Make a dashboard show 0 for a metric never emitted | **No by default** | Pre-initialize meaningful Counter/Gauge at source, check absent/no data |
| Adjust alert group label shown in Grafana without altering TSDB | **Possible with alert relabeling to Alertmanager**, does not change local metrics | Pick the right place to change: rule labels, Alertmanager, or Grafana |

Relabeling is **label transformation**, not a substitute for data model design, metric types, and PromQL queries.

## 14. Verifying relabeling before and after applying

### Step 1 — Validate the configuration file

```bash
promtool check config /etc/prometheus/prometheus.yml
```

In Docker Compose if the file is bind-mounted into the container:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

This check catches many syntax/schema errors, but **does not prove new targets are reachable** or that regexes yield the expected label sets. Runtime verification is required.

### Step 2 — Reload configuration using the proper mechanism

When only `prometheus.yml`/rules change, you can send `SIGHUP` to the Prometheus process. In Docker Compose:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Or if the server was started with `--web.enable-lifecycle` and the admin endpoint is protected:

```bash
curl -X POST http://127.0.0.1:9090/-/reload
```

HTTP reload is **not enabled by default**. Do not enable `--web.enable-lifecycle` just for a lab on a public server, because the flag also exposes server lifecycle management endpoints. If startup flags change, you must restart/recreate the process rather than just reloading config.

### Step 3 — Inspect target relabeling

Open **Status → Service Discovery** and **Status → Targets** in the UI. Check:

- **Discovered labels** before target relabeling; `__meta_*` appears here.
- **Target labels** after relabeling, including `job`, `instance`, `environment`, and other retained labels.
- Dropped targets and reasons coming from `keep/drop` rules.
- **Scrape URL**, `UP/DOWN` status, and `Last Error` of targets still being scraped.

The `/api/v1/targets` API also returns target lists with fields such as `discoveredLabels`, `labels`, `scrapeUrl`, and `health` for cross-checking. Do not check only the application's `/metrics`: relabeling happens in Prometheus, so the raw response does not necessarily contain target labels added after discovery.

### Step 4 — Verify metric relabeling and sample volume

```promql
# Number of samples scraped from the exporter, before metric relabeling.
scrape_samples_scraped{job="orders-api"}

# Number of samples remaining after metric relabeling.
scrape_samples_post_metric_relabeling{job="orders-api"}

# Scrape status after target relabeling.
up{job="orders-api"}

# Number of series of the currently selected business metric.
count(api_http_requests_total{job="orders-api"})

# Are dropped debug metrics still present in local TSDB?
{job="orders-api",__name__=~"debug_.*"}
```

If `scrape_samples_post_metric_relabeling` drops after adding a filter, it proves some samples are being discarded before ingestion. Do not infer that HTTP scrape cost decreased; inspect `scrape_samples_scraped` and `scrape_duration_seconds`.

### Step 5 — Verify remote write and alerts separately

`write_relabel_configs` can modify data sent to a remote endpoint without **changing local query results**. Check the receiving backend and remote write/queue self-metrics to confirm results; do not treat the presence of a metric in local queries as proof that remote received it.

`alert_relabel_configs` affects alert labels sent to Alertmanager, so verify **alert labels in Alertmanager** or alerting pipeline logs/telemetry, rather than looking only at sample labels in the TSDB.

## 15. Practice tracing the pipeline step by step

Suppose discovery returns two targets:

```text
Target A:
  __address__ = api-1:8000
  environment = production
  team = core

Target B:
  __address__ = api-2:8000
  environment = staging
  team = core
```

In `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8000"]
        labels:
          environment: production
          team: core
      - targets: ["api-2:8000"]
        labels:
          environment: staging
          team: core

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
      - target_label: service
        replacement: checkout

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "internal_debug_.*"
        action: drop
```

### Correctly predicting the path

1. **Target relabeling** reads `environment` of A and B: A is kept, B is dropped. No HTTP scrape is sent to B from this job.
2. The next rule attaches `service="checkout"` to A.
3. Prometheus scrapes `http://api-1:8000/metrics`; the application's samples inherit the attached target labels.
4. **Metric relabeling** drops series named `internal_debug_.*` from A's response, but does not make scraping A finish earlier.
5. Remaining samples enter the local TSDB. Recording rules/PromQL can read that data.
6. If remote write is configured, **write relabeling** further decides what data leaves Prometheus; it does not undo B having been dropped in step 1.

**Lesson on placement:** you cannot move a rule from `relabel_configs` to `metric_relabel_configs` and still expect "do not send HTTP requests to staging targets". Once a rule runs after scrape, HTTP and parsing costs have already been incurred.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `relabel_configs` instead of `metric_relabel_configs` to filter `__name__` | Target relabeling has no metric sample data to filter by name | Use metric relabeling for metric names |
| Using `metric_relabel_configs` to drop an entire target | Target is still scraped, no reduction in network/parse load | `relabel_configs` with `keep/drop` |
| Using `labeldrop regex: "prod"` to filter `environment` label values | `labeldrop` matches **label names**, not values | Use `source_labels: [environment]` + `keep/drop` |
| Forgetting that regex is anchored | `regex: api` does not match `api-prod` | Use `api.*` if you truly want prefix matching |
| Copying all `__meta_*` into public labels | Cardinality/churn grows with pod metadata | Keep only labels needed for queries, limit dynamic metadata |
| Dropping `instance` across multiple targets | Series collide or lose source distinction | Keep unique target key; aggregate with PromQL |
| Dropping `code` on a multi-code Counter | May merge distinct counters into the same identity | Keep `code`; `sum without(code)(rate(...))` |
| Filtering metrics at remote write expecting local TSDB savings | Local data is still stored | Filter earlier or fix instrumentation |
| Using alert relabeling to fix metric labels in TSDB | No effect on local queries | Fix labels at the right stage |
| Adding an overly narrow `keep` without a target count alert | Drops all targets, losing their `up` series too | Check Service Discovery/Targets and alert on target counts |
| Assuming `up=0` includes dropped targets | `up` may **not exist** for dropped targets | Monitor target counts and discovery completeness |
| Checking only config validity without checking data | Valid regex still produces wrong targets/metrics | Inspect labels, scrape URLs, sample counts, Grafana/rules |

## 17. Exercises and answers

### Exercise 1 — Choose the right stage

**Requirement:** Scrape only pods labeled `monitoring="enabled"`; simultaneously exclude `go_gc_.*` metrics from the local TSDB.

**Answer:** Use **`relabel_configs`** with `keep` on the pod discovery label to select targets, and **`metric_relabel_configs`** with `drop` on `__name__` to filter samples after scraping. Do not swap the two groups.

### Exercise 2 — Same regex, different impact

Suppose `environment="staging"` on the target. Rule:

```yaml
- source_labels: [environment]
  regex: production
  action: keep
```

**Question:** How does placing this under `relabel_configs` differ from placing it under `metric_relabel_configs`?

**Answer:** In `relabel_configs`, the staging target is dropped **before scraping**. In `metric_relabel_configs`, Prometheus still scrapes the target and then drops **samples** that do not match (assuming `environment` was attached to the sample), while the auto-generated `up` series can still be present. Thus, the impact on network load and local TSDB contents differs.

### Exercise 3 — Why is a metric missing from the remote backend?

The server has `api_http_requests_total` locally, but remote storage does not see it. In the configuration:

```yaml
remote_write:
  - url: https://remote.example.com/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "process_.*"
        action: keep
```

**Answer:** `api_http_requests_total` does not match `process_.*`, so it is dropped **on the remote write path**, even though it still exists locally. If you want to send both groups, update the regex after evaluating metric scope, bandwidth, and backend cardinality.

### Exercise 4 — Dropping a label is not aggregation

Given:

```text
http_requests_total{method="GET",code="200"} 120
http_requests_total{method="GET",code="500"} 3
```

**Question:** Does using `labeldrop regex: code` produce a single Counter series totaling 123?

**Answer:** No. Both series end up with the same name and label set, causing collisions/duplicate samples. To calculate requests/sec regardless of code: `sum without(code)(rate(http_requests_total[5m]))`.

### Exercise 5 — HA alerts need to remove replica differences

Two Prometheus instances monitor the same cluster and produce identical alerts, differing only by `external_labels.replica`. The team wants Alertmanager to receive the same alert identity for deduplication.

**Answer:** You can use `alert_relabel_configs` with `action: labeldrop`, `regex: replica` **after evaluating the impact on routing/source identification**. This rule affects outgoing alerts and does not automatically remove the `replica` label from all local metrics.

### Exercise 6 — Reasoning from an empty chart

After adding target relabeling, `up{job="orders-api"}` disappears completely. Can you conclude all targets have `up=0`?

**Answer:** No. A `keep/drop` rule can eliminate all targets before scraping, leaving no `up` series to compare. Check **Service Discovery**, target relabel rules, the targets API, and expected target count. You can only see `up=0` when a target is still being scraped and the scrape fails.

## 18. Checklist when reviewing relabeling before production

1. **What is the goal?** Selecting targets, filtering local samples, filtering remote write, or modifying alert labels?
2. Is the configuration placed at **the right YAML level** for that stage?
3. Are `source_labels` present **at that stage** (e.g., `__meta_*` only in target discovery)?
4. Is the regex designed for **full-string matching** in RE2?
5. Could rule ordering cause a source label to be dropped before a later rule uses it?
6. When modifying `__address__`, `__scheme__`, `__metrics_path__`, or `__param_*`, is the final scrape URL correct?
7. After copying/dropping labels, do **job/instance and source labels still distinguish** instances?
8. Is there any risk of two different series being transformed into **the same metric name + same label set**?
9. Are there `user_id`, `request_id`, `pod_uid` labels or dynamic annotations causing cardinality/churn?
10. Are required metrics for SLOs, recording/alerting rules, and Grafana dashboards preserved?
11. For remote write, is it clear that external labels are added **before write relabeling** and each endpoint has its own filter?
12. For alert relabeling, have Alertmanager routes/deduplication been verified without exposing unnecessary admin privileges?
13. Have you run `promtool check config`, performed a controlled reload, and verified at runtime?
14. Have you compared `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `up`, and the actual target list?
15. Is a rollback ready if label changes break PromQL/Grafana or lose new series?

**Conclusion:** Relabeling is not just a few regex operations. It is **the decision to pass or block a target/sample/alert at a specific boundary in the pipeline**. Always answer three questions before writing a rule: **what is the object, when does this step run, and what will the final identity of the series/alert be?** Once you clearly understand the four stages, label design, cardinality reduction, TSDB observation, and Prometheus operations become clearer and safer.

### Official Prometheus references

- [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – Configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config)
- [Prometheus – Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)
- [Prometheus – Configuration: alert_relabel_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
