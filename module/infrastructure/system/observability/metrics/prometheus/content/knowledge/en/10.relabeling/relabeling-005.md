# Replacing Labels with replace and Converting Metadata into Stored Labels

## 1. From temporary metadata to queryable labels

Suppose Prometheus discovers a Kubernetes Pod and receives metadata:

~~~text
__address__="10.42.1.17:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_name="checkout-7cf8b9d85f-x2m4q"
~~~

The operations team wants to calculate requests/second per `service` and `namespace`, or build a Grafana dashboard broken down by `team`. However, `__meta_kubernetes_*` labels exist only during the **target discovery and relabeling stage**; Prometheus does not automatically retain them in the TSDB. How do you turn discovery data into stable query dimensions?

The core solution is using the **`replace` action in `relabel_configs`** to copy or transform metadata values into regular labels such as `service`, `namespace`, and `team` **before scraping**.

This lesson belongs to the **Relabeling** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. This technique connects service discovery with scraping, PromQL, recording/alerting rules, Grafana, TSDB, and label/cardinality design policies. The lesson focuses on **`replace` and persisting metadata-derived labels**, rather than all other relabel operations.

Learning objectives:

- Explain the inputs, regex, replacement, and output of the `replace` action.
- Convert one or more `__meta_*` labels into queryable labels in the TSDB.
- Understand the impact of `source_labels`, `separator`, `regex`, `target_label`, `replacement`, and rule ordering.
- Distinguish target relabeling from metric relabeling and external labels.
- Verify via the Service Discovery page, Targets page, API, and PromQL.
- Know when **not** to persist metadata due to security, churn, or cardinality.

## 2. Where does replace sit in a measurement's path?

~~~mermaid
flowchart TD
    D["Service discovery: target and metadata"] --> R["relabel_configs: replace, keep, drop"]
    R --> K{"Keep target?"}
    K -->|No| X["Drop target; do not send HTTP scrape"]
    K -->|Yes| I["Strip unconverted internal __* metadata"]
    I --> S["HTTP scrape /metrics"]
    S --> L["Merge target labels with metric labels"]
    L --> M["metric_relabel_configs: process samples"]
    M --> T[("TSDB: time series + samples")]
    T --> Q["PromQL / Grafana / recording and alerting rules"]
~~~

The pipeline has three stages to distinguish:

1. **Discovery:** mechanisms such as Kubernetes SD, file SD, DNS SD, or `static_configs` produce targets and initial labels. Kubernetes SD can generate many temporary `__meta_kubernetes_*` labels.
2. **Target relabeling:** `relabel_configs` runs **before HTTP scrape**. When a `replace` rule creates `namespace="payments"`, that label is retained and later attached to the target's series.
3. **Metric relabeling:** `metric_relabel_configs` runs **after scrape, before TSDB ingestion**. This stage no longer directly sees most internal discovery metadata.

Therefore:

~~~promql
# Usually wrong: internal metadata was stripped before storage.
http_requests_total{__meta_kubernetes_namespace="payments"}

# Correct when a replace rule has created the namespace label.
http_requests_total{namespace="payments"}
~~~

A source label and a target label **are not two historical copies**. If you only have `__meta_*` without converting it, stored time series will not contain that metadata.

## 3. Standard structure of the replace action

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_pod_label_app]
    separator: ";"
    regex: "(.+)"
    target_label: service
    replacement: "$1"
~~~

| Field | How it works | Default |
| --- | --- | --- |
| `action` | Operation type; here replaces target label value when regex matches | `replace` |
| `source_labels` | Source labels to read in order | Empty list |
| `separator` | String joining source values when multiple labels exist | `;` |
| `regex` | Regular expression matching the joined input | `(.*)` |
| `target_label` | Label name written after replacement | Required for `replace` |
| `replacement` | Replacement template, allowing capture groups | `$1` |

Walkthrough of the example:

~~~text
Source label: __meta_kubernetes_pod_label_app = "checkout"
source_labels builds regex input: "checkout"
regex "(.+)" matches and capture group 1 = "checkout"
replacement "$1" → "checkout"
Result on target: service = "checkout"
~~~

If the regex **does not match**, the `replace` rule does not update the target label. If a target label already existed from an earlier rule, a non-matching regex does not automatically delete that label; ordering and default values must be designed explicitly.

### 3.1. `(.+)` vs `(.*)`

`(.+)` matches only **non-empty** strings, which is useful when a source label may be absent. `(.*)` matches empty strings as well. To copy metadata only when it has a value, declare:

~~~yaml
source_labels: [__meta_kubernetes_pod_label_team]
regex: "(.+)"
target_label: team
replacement: "$1"
~~~

When a Pod lacks the `team` label, the input value is empty and the rule **does not create a new `team` label**. If `(.*)` were used, the rule could write an empty value; in Prometheus label semantics, empty values are typically treated as absent labels. Do not use an empty label to represent an important business state without a clear convention.

### 3.2. Relabel regexes match the entire string

Prometheus uses RE2-based regexes, and relabel expressions are **anchored to the entire input string** by default:

~~~text
regex: "checkout"
input: "checkout"       → matches
input: "checkout-v2"    → does not match
~~~

To match a family of values, write an appropriate regex such as `(checkout.*)`. Do not use overly broad regexes just to "get data": unexpected metadata appearing later could get copied into unreviewed labels.

### 3.3. Rules are processed sequentially

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [discovery_app]
    regex: "(.+)"
    target_label: service
    replacement: "$1"

  - action: replace
    source_labels: [service]
    regex: "(checkout|payments-api)"
    target_label: critical_service
    replacement: "true"
~~~

The second rule reads `service` **just created** by the first rule. With `service="checkout"`, the label `critical_service="true"` appears. If the two rules are swapped, the result differs because when the second rule runs, `service` does not exist yet. In this example, `discovery_app` is a simulated label provided by the configuration, not Kubernetes metadata.

Another rule writing the same `target_label` can overwrite the previous rule's result. Therefore, the order of `relabel_configs` is a critical part of the design and should be reviewed like application logic.

## 4. Converting Kubernetes metadata into persistent labels

Suppose Pod metadata is:

~~~text
__meta_kubernetes_namespace = "payments"
__meta_kubernetes_pod_label_app = "checkout"
__meta_kubernetes_pod_label_team = "platform"
__meta_kubernetes_pod_name = "checkout-7cf8b9d85f-x2m4q"
~~~

To retain three dimensions needed:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_namespace]
    regex: "(.+)"
    target_label: namespace
    replacement: "$1"

  - action: replace
    source_labels: [__meta_kubernetes_pod_label_app]
    regex: "(.+)"
    target_label: service
    replacement: "$1"

  - action: replace
    source_labels: [__meta_kubernetes_pod_label_team]
    regex: "(.+)"
    target_label: team
    replacement: "$1"
~~~

Labels on the target after `replace`:

~~~text
namespace="payments"
service="checkout"
team="platform"
~~~

When `__meta_*` labels are not converted, they are stripped after the target relabeling stage. The newly created regular labels are not automatically stripped and can enter the TSDB along with samples. This is the essence of **converting metadata into stored labels**.

### 4.1. Select labels deliberately, do not copy all metadata

A `labelmap` action can rename matching labels in bulk. However, you should not automatically ingest every `__meta_kubernetes_pod_label_*` or annotation into the TSDB:

- They may contain usernames, customer IDs, internal URLs, or sensitive data.
- Labels changing per deployment, Pod UID, or dynamic metadata cause series churn.
- Numerous labels increase label-set complexity and can cause collisions.
- Unneeded labels spread into Grafana, recording/alerting rules, remote write, and other storage systems.

Explicitly listing each source/target pair with `replace` makes reviews easier. Keep only analysis/routing dimensions that are necessary, have reasonable cardinality, and are approved by system owners.

### 4.2. Metadata exists only when discovery actually provides it

If you use:

~~~yaml
static_configs:
  - targets: ["localhost:9090"]
~~~

then `__meta_kubernetes_namespace` **is not automatically generated**, because this is a static job rather than Kubernetes discovery. A rule referencing that label is syntactically valid but **creates no target label** since the source is empty.

Kubernetes metadata labels depend on `role` and actual objects in the cluster. A Pod label named `app` yields metadata like `__meta_kubernetes_pod_label_app` if discovery provides it; Kubernetes label names containing punctuation/separators may be normalized in metadata label names. Do not guess `__meta_*` names from application manifests without verifying them in Service Discovery.

## 5. Using multiple source labels, separator, and capture groups

### 5.1. Joining namespace and application

Create `workload="payments/checkout"` from two sources:

~~~yaml
relabel_configs:
  - action: replace
    source_labels:
      - __meta_kubernetes_namespace
      - __meta_kubernetes_pod_label_app
    separator: ";"
    regex: "([^;]+);([^;]+)"
    target_label: workload
    replacement: "$1/$2"
~~~

With namespace `payments` and app `checkout`:

~~~text
input: "payments;checkout"
capture 1: "payments"
capture 2: "checkout"
replacement "$1/$2": "payments/checkout"
target label: workload="payments/checkout"
~~~

`separator: ";"` is the default. The pattern above requires both values to be non-empty and not contain `;`. If metadata is missing or contains that separator character, the pattern will not match; choose rules suited to real data rather than producing wrong values.

### 5.2. Standardizing environment names

When sources may provide either `prod` or `production`:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [discovery_environment]
    regex: "(prod|production)"
    target_label: environment
    replacement: "production"

  - action: replace
    source_labels: [discovery_environment]
    regex: "(dev|development)"
    target_label: environment
    replacement: "development"
~~~

For `discovery_environment="prod"`, the result is `environment="production"`. For `qa`, neither rule matches. You must have a policy for unlisted metadata: drop the target, assign a controlled `unknown` bucket, or alert on schema violations. Never default unknown metadata to `production`.

### 5.3. Incorrectly overwriting instance can break identity

Prometheus usually sets `instance` from the target `__address__` after relabeling if not already set. A way to change it to Pod name:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_pod_name]
    regex: "(.+)"
    target_label: instance
    replacement: "$1"
~~~

This may make dashboards easier to read, but Pod names change on rollouts and can collide across namespaces. If replicas share the same `job`/`instance` and other labels, samples risk colliding in identity or yielding unreliable results. Generally keep `instance` sufficiently unique across targets and add `pod` separately when truly needed, then aggregate by `service`/`namespace`.

## 6. Kubernetes SD example: replacing real metadata

The following example assumes Prometheus is granted appropriate Kubernetes API/RBAC permissions and Pods have reachable metrics ports. The configuration focuses on **filtering Pods and copying metadata**, and is not yet a complete deployment config for every cluster.

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"

      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        regex: "(.+)"
        target_label: namespace
        replacement: "$1"

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: "(.+)"
        target_label: service
        replacement: "$1"

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_team]
        regex: "(.+)"
        target_label: team
        replacement: "$1"
~~~

Relevant Pod metadata:

~~~yaml
metadata:
  labels:
    app: checkout
    team: platform
  annotations:
    prometheus.io/scrape: "true"
~~~

**Conditions of applicability:** Kubernetes `role: pod` can generate multiple targets per port/container. Filtering by annotation alone as above **does not guarantee** all targets point to the right metrics port. Production needs additional port/container conditions, `metrics_path`, `scheme`, TLS/auth, and appropriate network policies. The YAML snippet solely illustrates exact `replace` operations on real metadata.

### 6.1. Labels across each stage

| Stage | Example labels |
| --- | --- |
| Discovery | `__meta_kubernetes_namespace="payments"`, `__meta_kubernetes_pod_label_app="checkout"`, `__meta_kubernetes_pod_label_team="platform"` |
| After replace | `namespace="payments"`, `service="checkout"`, `team="platform"`, plus temporary internal metadata |
| After stripping internal labels | `namespace`/`service`/`team` remain; `__meta_*` are gone |
| After ingestion | Samples carry the above labels plus `job`, `instance`, and application metric labels |
| When querying | PromQL can filter `{namespace="payments",service="checkout"}` |

Suppose the application exposes:

~~~text
http_requests_total{route="/checkout",code="200"} 1274
~~~

The series after scraping may look equivalent to:

~~~text
http_requests_total{
  job="kubernetes-pods",
  instance="10.42.1.17:8080",
  namespace="payments",
  service="checkout",
  team="platform",
  route="/checkout",
  code="200"
} 1274
~~~

This is formatted across multiple lines for readability. `route` and `code` come from the application; `service`, `namespace`, and `team` come from discovery metadata via `replace`.

## 7. Lab without Kubernetes: replacing labels from static_configs

The lab uses Docker Compose, a Python app, and Prometheus. We create **simulated source labels `discovery_*`** in `static_configs`, use `replace` to convert them into `service`, `environment`, and `team`, then drop the simulated source labels. Unlike `__meta_*`, `discovery_*` are regular labels and must be dropped explicitly if you do not want them stored in the TSDB.

Requires Docker/Compose and connectivity to pull images/packages. The files below are only examples for learners to create in **a separate lab directory**. Do not write extra files into the lesson module.

### 7.1. File app.py

~~~python
import random
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "demo_http_requests",
    "Total finished demo requests.",
    ["route", "code"],
)

REQUESTS.labels(route="/checkout", code="200")
REQUESTS.labels(route="/checkout", code="500")
start_http_server(8000, addr="0.0.0.0")

while True:
    code = "500" if random.random() < 0.08 else "200"
    REQUESTS.labels(route="/checkout", code=code).inc()
    time.sleep(0.5)
~~~

The Python Counter is exposed as `demo_http_requests_total`. Application code **does not declare** `service`, `environment`, or `team`.

### 7.2. File prometheus.yml

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: relabel-demo
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          discovery_service: prometheus
          discovery_environment: lab
          discovery_team: platform

      - targets: ["sample-app:8000"]
        labels:
          discovery_service: checkout
          discovery_environment: staging
          discovery_team: payments

    relabel_configs:
      - action: replace
        source_labels: [discovery_service]
        regex: "(.+)"
        target_label: service
        replacement: "$1"

      - action: replace
        source_labels: [discovery_environment]
        regex: "(.+)"
        target_label: environment
        replacement: "$1"

      - action: replace
        source_labels: [discovery_team]
        regex: "(.+)"
        target_label: team
        replacement: "$1"

      # Drop simulated source labels after copying to new labels.
      - action: labeldrop
        regex: "discovery_.*"
~~~

Here there are **two static target groups**. The `replace` rules run first; `labeldrop` runs afterward. Both targets remain distinguished by `instance` and `job`, so dropping `discovery_*` labels does not make them collide. In other environments, do not carelessly `labeldrop` labels needed to distinguish series.

**Why does the lab need `labeldrop`?** Because `discovery_*` are regular labels and would be retained unless deleted. In Kubernetes, `__meta_*` are internal labels and are automatically stripped after target relabeling; you do not need to repeat the same `labeldrop` step.

### 7.3. File compose.yaml

~~~yaml
services:
  sample-app:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

`localhost:9090` in the Prometheus job is the **Prometheus** container's loopback; `sample-app:8000` is the service hostname on the Compose network. Host port bindings on `127.0.0.1` are for local lab use; do not expose the Prometheus API or exporters publicly to the Internet. For production, pin image versions, bake dependencies deterministically, and configure auth/TLS/networking/TSDB retention as required.

### 7.4. Launching and observing labels

~~~bash
docker compose up -d
docker compose ps
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check config` checks structure/syntax only and does not guarantee target HTTP availability. The Python app may take time to install dependencies, so the app target may temporarily be DOWN during startup.

Open from the host machine:

~~~text
http://127.0.0.1:9090/service-discovery
http://127.0.0.1:9090/targets
~~~

On the Service Discovery page (menu names may vary by version), compare **discovered labels** with **target labels after relabeling**:

| Target | Source labels | Labels after replace |
| --- | --- | --- |
| `localhost:9090` | `discovery_service="prometheus"`, `discovery_environment="lab"`, `discovery_team="platform"` | `service="prometheus"`, `environment="lab"`, `team="platform"` |
| `sample-app:8000` | `discovery_service="checkout"`, `discovery_environment="staging"`, `discovery_team="payments"` | `service="checkout"`, `environment="staging"`, `team="payments"` |

After `labeldrop`, `discovery_*` are no longer in the final target label set. `job="relabel-demo"` and `instance` remain.

Try these queries:

~~~promql
# Targets with created labels.
up{job="relabel-demo"}

# Only checkout target after replace.
up{job="relabel-demo",service="checkout",environment="staging"}

# Counter emitted by the app, tagged with target labels.
demo_http_requests_total{service="checkout",team="payments"}

# Request rate/second by labels created from metadata.
sum by (service, environment) (
  rate(demo_http_requests_total[1m])
)

# This query no longer matches because simulated labels were labeldropped.
up{discovery_service="checkout"}
~~~

If the app target is UP yet `rate()` returns empty, at least two matching samples are needed inside the range window. With a 10-second lab scrape interval, wait a few cycles and re-run. An empty result on the last query is the **expected outcome** after dropping source labels, not proof of a missing target.

### 7.5. Checking via the HTTP API

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="relabel-demo"}'
~~~

The Targets API usually provides `discoveredLabels`, `labels`, `scrapeUrl`, `health`, and `lastError`. The Query API shows labels of stored instant-vector samples. From there you can pinpoint whether **a label was lost at discovery, target relabeling, or ingest/query**.

### 7.6. Changing metadata, observing new series

Try replacing `discovery_team: payments` with `discovery_team: checkout-platform` in the **lab** configuration:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
~~~

After scraping, new series carry `team="checkout-platform"`; old series `team="payments"` can still be viewed via historical queries during retention. Prometheus **does not modify labels of previously stored samples**. This is why you should not change unnecessary labels on every rollout.

Clean up the lab:

~~~bash
docker compose down
~~~

The command above does not remove named volumes by default. When you want to keep TSDB data to observe label changes over time, do not pass the volume-removal flag.

## 8. Replace in metric relabeling and external labels

### 8.1. Metric relabeling is a different stage

`metric_relabel_configs` can use `replace` to rename **labels on metric series from an exporter** after scraping:

~~~yaml
scrape_configs:
  - job_name: legacy-app
    static_configs:
      - targets: ["legacy-exporter.internal.example:9100"]
    metric_relabel_configs:
      - action: replace
        source_labels: [http_method]
        regex: "(.+)"
        target_label: method
        replacement: "$1"

      - action: labeldrop
        regex: "http_method"
~~~

This example renames the `http_method` label to `method`, without **altering the source endpoint's payload**. If multiple series differ only by the dropped label, `labeldrop` can cause series identity collisions and ingest errors. For legacy schemas, fixing the original instrumentation is usually more sustainable.

**You cannot read `__meta_kubernetes_*` directly in `metric_relabel_configs`**, because internal metadata has already been stripped at the end of target relabeling. To bring discovery metadata onto series, use `relabel_configs` to copy it to regular labels first.

### 8.2. External labels do not replace target replace

`external_labels` are used by Prometheus when communicating with external systems in flows such as remote write, federation, or alerts, depending on specific behavior. They **do not automatically convert per-target metadata into queryable labels in the local TSDB**.

If you want to run:

~~~promql
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
~~~

then `namespace` and `service` must exist on the input series. With Kubernetes discovery, map them using target `replace` rather than expecting `external_labels` to attach per-Pod dimensions automatically.

## 9. Cardinality, information security, and rules

### 9.1. Metadata should be selective

| Metadata | Usable target label | Risks/considerations |
| --- | --- | --- |
| Namespace | `namespace` | Useful for operational partitioning |
| Standardized app label | `service` | Useful for SLI calculation and dashboards |
| Standardized environment | `environment` | Small, stable value set |
| Managed owner/team label | `team` | Useful for alert routing |
| Pod name | `pod` (when needed) | Pods change after rollouts, creating series churn |
| Pod UID/container ID/deployment hash | Restrict | Can create many new series over the lifecycle |
| Email, user ID, request ID | **Do not copy** | Sensitive data and high cardinality |
| Token, password, API key | **Never** | Secrets can leak into TSDB/APIs/alerts |
| All dynamic annotations | Avoid bulk copying | Easy to expose metadata and create uncontrolled labels |

A metric with 40 instances × 30 routes × 5 status classes can produce **6,000 series** if every combination exists. With a 15-second scrape interval, that is up to roughly **24,000 samples/minute** for that metric while continuously active. Adding `request_id` creates values varying per request, causing series counts to grow uncontrollably.

A `team` label with 5 values does not automatically multiply current series count if each target takes only one value. However, **changing its value** creates a new series identity, causing churn and increasing historical data. Measure active series, churn, and query load rather than merely counting label keys.

### 9.2. Replace results used in rules

Once `service`/`namespace` exist on samples, you can use:

~~~yaml
groups:
  - name: request-traffic
    rules:
      - record: namespace_service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )
~~~

Recording rules generate resulting series with the selected labels. For alerting:

~~~yaml
groups:
  - name: scrape-alerts
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="kubernetes-pods"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape {{ $labels.service }} in {{ $labels.namespace }}"
          description: "Check Service Discovery, Targets, and scrape errors."
~~~

Because `up` carries target labels after relabeling, `service`/`namespace` information can be used in alerts. Do not copy sensitive labels into annotations or notifications. An `up=0` alert does not guarantee catching cases where a target disappears completely from discovery or Prometheus stops running; add expected-target checks/external monitoring where needed.

## 10. Common replace errors

| Symptom | Possible reason | How to check |
| --- | --- | --- |
| Config rejected | Invalid YAML, wrong field name, invalid `target_label` | `promtool check config` and logs |
| Missing `service` | Source metadata absent/misnamed or regex did not match | Service Discovery page, `discoveredLabels` |
| Static job lacks `__meta_kubernetes_*` | Such metadata comes only from Kubernetes SD | Check which discovery type is used |
| Empty target label | Source empty or regex allows empty strings | Use `(.+)` and handle missing values explicitly |
| Later rule yields no result | Wrong order, earlier rule did not create source label | Trace each rule in order |
| Target dropped | Pre-scrape `keep`/`drop` rule dropped the target | Inspect discovery and source labels |
| Target DOWN | Wrong `__address__`, scheme/path, or HTTP/TLS/auth error | `scrapeUrl` and `lastError` in Targets |
| Duplicate `instance` | Replaced with a non-unique name across replicas | Keep unique target identity |
| App metric lost `environment` | Collision with exporter/`honor_labels` or overwritten in metric relabel | Compare target labels and metric labels |
| Query filtering `__meta_*` is empty | Temporary metadata was stripped | Filter by persistent labels created via replace |
| `discovery_*` labels still present in lab | Missing `labeldrop` rule or config not reloaded | Check active YAML and post-relabel labels |
| TSDB grows rapidly | Copied volatile metadata, Pod UID, or sensitive labels | Measure `prometheus_tsdb_head_series`, labels, and churn |

### 10.1. Step-by-step troubleshooting workflow

1. Confirm Prometheus loaded the right configuration. `promtool check config` checks structure only and does not guarantee runtime metadata matches.
2. Check Service Discovery or `/api/v1/targets` to see **discovered labels** and actual source labels.
3. Walk each `replace` rule in order, determining input from `source_labels` + `separator`, regex match, and `replacement` output.
4. Inspect the **post-relabeling target labels**; verify whether subsequent `keep/drop` or `labeldrop` rules deleted data.
5. Confirm `/targets` reports UP and read `lastError` if DOWN.
6. Query `up` and raw metrics to verify target labels were actually ingested.
7. Only then investigate PromQL aggregations, recording rules, or Grafana time ranges/legends.

## 11. Self-check questions and exercises

1. Why cannot `__meta_kubernetes_namespace` be queried directly from samples in the TSDB? Which rule is needed to obtain the `namespace` label?
2. How does `regex: "(.+)"` handle missing source labels differently from `regex: "(.*)"`?
3. How do you use `source_labels`, `separator`, and `replacement` to combine `namespace="payments"` and `app="checkout"` into `workload="payments/checkout"`?
4. Why can swapping the order of two `replace` rules change the result? Give an example.
5. What happens when a static job uses `source_labels: [__meta_kubernetes_pod_label_app]` without Kubernetes SD?
6. Is bulk `labelmap` convenient? Why is selective copying with `replace` usually safer?
7. Why not place a rule mapping `__meta_kubernetes_namespace` directly in `metric_relabel_configs`?
8. In the lab, why is `labeldrop` needed for `discovery_*` labels, whereas internal `__meta_*` metadata does not need the exact same drop?
9. Why can copying Pod name to `instance` split history across series after rollouts?
10. When `up{service="checkout"}` exists yet `http_requests_total{service="checkout"}` is empty, what should you check?
11. A metric has 40 instances, 30 route templates, and 5 status classes. Calculate the maximum series count and samples/minute at a 15-second scrape interval; how does adding `request_id` affect it?
12. Even when the `up == 0` alert is not firing, when might a target have disappeared completely?
13. Distinguish the effect of `external_labels` from target relabeling `replace`.
14. State the order of comparing `discoveredLabels`, `labels`, `up`, and raw metrics to isolate a fault.

**Answer hints:** (1) `__meta_*` are stripped after target relabeling; copy via `replace` to `namespace`. (2) `(.+)` does not match empty strings. (3) Join with `;`, regex `([^;]+);([^;]+)`, replacement `$1/$2`. (4) Later rules can read outputs of earlier rules. (5) No source metadata exists, so no target label is created. (6) Easy to pull excess/sensitive labels into TSDB and increase churn. (7) Metadata has already been stripped before metric relabeling. (8) `discovery_*` are regular labels, while `__meta_*` are handled internally. (9) Changing the label set changes identity, and old data is not rewritten. (10) Check exposition, metric relabel, metric name, labels, and sufficient samples. (11) `40 × 30 × 5 = 6,000` series and roughly `24,000` samples/minute; request ID causes high cardinality. (12) Discovery/drop rules removed the target or Prometheus stopped. (13) External labels relate to external communication and do not automatically store per-target metadata in local TSDB. (14) Source metadata → target labels after replace → scrape health → ingested samples.

## 12. Conclusion and references

The **`replace`** action lets you turn discovery metadata into operationally meaningful labels. The key conditions are running **target relabeling before scrape**, choosing the right `source_labels`, regex, `target_label`, and `replacement`, and remembering that rule order matters. After `__meta_*` are stripped, only labels retained under regular names travel with samples into the TSDB.

Good design is not about storing as much metadata as possible. Keep labels with bounded values, no PII/secrets, and stability to serve PromQL, Grafana, and alerting. When troubleshooting, trace the path **discovered labels → relabeling → target labels → scrape → series in TSDB** instead of looking only at dashboard panels.

Official documentation for verifying syntax against your running Prometheus version:

- [Prometheus configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config).
- [Prometheus configuration: Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config).
- [Prometheus configuration: scrape_config, static_config, file_sd_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Metric and label naming practices](https://prometheus.io/docs/practices/naming/).
