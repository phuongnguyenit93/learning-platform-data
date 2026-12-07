# Cross-Service Federation for Adding Monitoring Context

## 1. The Problem: Application Metrics Alone Do Not Tell the Full Operational Story

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we learned how to collect time-series metrics via scraping, service discovery, and relabeling; write PromQL and recording/alerting rules; and operate TSDB, Grafana, and cardinality controls. A common operational question is: **is the checkout service returning more HTTP 5xx errors because of the application itself, or because the Kubernetes infrastructure is running out of CPU or memory?**

Suppose two separate monitoring systems exist:

- The Checkout team's **application Prometheus** scrapes the service's `/metrics` endpoint: request count, 5xx ratio, latency, database connections, queues, and business errors.
- The platform team's **infrastructure Prometheus** scrapes kube-state-metrics, kubelet/cAdvisor, and node exporters: CPU, memory, restarts, pod phases, requests/limits, node pressure, and resource scheduling changes.

Each Prometheus holds accurate data within its **ownership boundary**, yet lacks cross-domain context in isolation. For a Checkout dashboard or alert to analyze **both QPS/5xx and Checkout's own CPU/pod resources**, you can configure **cross-service federation**: the application Prometheus *pulls a selected set of series* from the infrastructure Prometheus.

Both metric groups then live inside the **same PromQL engine and TSDB of the destination Prometheus**, enabling side-by-side timeline correlation or joint expressions once **identifying labels are standardized**.

> **Guiding principle:** federation provides *cross-service metric context*. It does not fix labels automatically, does not understand service ↔ pod ↔ node relationships on its own, does not replace tracing, and does not prove causality just because two chart lines rise together.

### 1.1. Learning Objectives

After this lesson in the **Federation** chapter, you will be able to:

1. Distinguish **cross-service federation** from hierarchical federation, remote write, remote read, and multi-datasource querying.
2. Explain the roles of `/federate`, `match[]`, `honor_labels`, and why source labels must be preserved accurately.
3. Configure a federation job to bring a **small subset of aggregated infrastructure metrics** into an application Prometheus without cloning the entire TSDB.
4. Write and validate recording rules that map pod resources onto `cluster/namespace/service` labels, then combine them with application metrics.
5. Use PromQL to correlate CPU, memory, restarts, and error rates without double-counting or mismatching services.
6. Recognize **timing, staleness, resolution, and history-retention** limits of federation.
7. Control security, cardinality, scrape payload size, HA labels, and load on the source Prometheus.
8. Practice before/after verification on a scoped dataset, classify failures, and build an operational runbook.

This lesson is self-contained; metric names, clusters, and hostnames in examples are **hypothetical for a lab environment**. Never enable federation or expose Prometheus APIs in production outside approved workflows.

## 2. How Does Cross-Service Federation Work?

Official Prometheus documentation distinguishes two federation use cases:

- **Hierarchical federation:** an upper-tier Prometheus collects **aggregated metrics** from multiple lower-tier Prometheus servers, such as per-datacenter rollups for a system-wide view.
- **Cross-service federation:** a service's Prometheus collects **selected relevant metrics** from another service's or infrastructure Prometheus so everything needed for analysis and alerting sits on the same server.

Lab diagram:

```mermaid
flowchart LR
    APP["Checkout apps /metrics"] -->|scrape| AP["App Prometheus<br/>Checkout service"]
    K["Kubelet / cAdvisor<br/>kube-state-metrics"] -->|scrape| IP["Infra Prometheus<br/>Platform"]
    IP --> RULE["Recording rules<br/>service-level CPU/memory"]
    RULE --> IP
    AP -->|GET /federate<br/>match selected series| IP
    AP --> PROMQL["PromQL on App Prometheus"]
    PROMQL --> G["Grafana / Service alerts"]
```

The arrow **App Prometheus → Infra Prometheus** represents the **destination** scraping the **source**. Data flows in the opposite direction in the HTTP response: from Infra Prometheus's `/federate` back to App Prometheus for ingestion. This is **pull**, not Infra Prometheus pushing via remote write to App Prometheus.

### 2.1. Components and Responsibilities

| Component | Role | Common misconception to avoid |
| --- | --- | --- |
| **Source Prometheus** | Holds infrastructure data and exposes `/federate` | Does not push data automatically to destination |
| **Destination Prometheus** | Defines `scrape_config` targeting source; ingests selected series | Does not automatically retrieve full history from source TSDB |
| **`match[]`** | Selects eligible time series at the source | Not PromQL aggregation or SQL JOIN |
| **Source recording rules** | Prepares aggregated metrics with stable labels | Does not resolve missing service/pod metadata automatically |
| **`honor_labels: true`** | Preserves labels present in source exposition on collision with target labels | Does not eliminate duplicate series identity risks |
| **PromQL at destination** | Queries and combines ingested app + infra data | Does not join series automatically just because metric names look “related” |
| **Grafana / alerting rules** | Visualizes and alerts with added context | Visual correlation on a chart does not prove root cause |

### 2.2. Which Data Should Flow Through Federation?

Prefer:

- Aggregated service-level metrics: CPU cores used, working set memory, ready/desired pod counts per service.
- Health signals **necessary to diagnose the service**, such as restarts or pod phases in the relevant namespace.
- Recording rules with standardized `cluster/namespace/service` labels and clear update cadences.
- Metrics with budgeted cardinality and exposition payload size.

Avoid:

- All raw cAdvisor/container metrics across every namespace and node when monitoring only Checkout.
- Series carrying `user_id`, `request_id`, `trace_id`, `session_id`, or unbounded raw URLs.
- All histogram buckets across all services unless strictly needed and cardinality-controlled.
- Metrics unrelated to the application's operational questions.

**Well-designed federation brings “just enough context” to where analysis happens, rather than copying source data indefinitely.**

## 3. Semantics of `/federate`: Current Series Selection, Not History Transfer

On a source Prometheus, the endpoint:

```http
GET /federate?match[]=<instant-vector-selector>
```

exposes the **current values of selected time series** per federation semantics. It does not run `query_range`, does not return 30 days of samples, and cannot backfill full history into the destination Prometheus.

### 3.1. At Least One `match[]` Is Mandatory

Valid selectors:

```text
match[]=up{job="kube-state-metrics"}
match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east"}
match[]={__name__=~"service:.*",namespace="checkout"}
```

Each `match[]` must be an **instant vector selector**, such as a metric name or label-based selector. It is **not** an arbitrary computation expression.

**Invalid as `match[]`:**

```promql
sum by (service) (rate(container_cpu_usage_seconds_total[5m]))
```

That is a PromQL expression, not a selector. To pull aggregated values, create a **recording rule on the source Prometheus** and federate the rule's output series name.

### 3.2. Multiple `match[]` Parameters Form a Union, Not an Intersection

If a request includes:

```text
match[]={__name__="service:cpu_usage_cores:rate5m",namespace="checkout"}
match[]={__name__="service:memory_working_set_bytes",namespace="checkout"}
```

the source returns the **union** of both matching series sets, rather than requiring a single sample to have two metric names simultaneously. If selectors overlap, verify series identities in actual responses; never repeat `match[]` expecting to multiply data.

### 3.3. Federation Endpoints Do Not Fetch Historical Data

Suppose Infra Prometheus retains 90 days of CPU history, and Checkout adds a federation job today. The destination Prometheus:

- Starts scraping **current values** exposed by the source on its new scrape schedule.
- Does not inherit the 90 days of samples preceding federation setup.
- Retains newly ingested history according to the **destination Prometheus's retention**, independent of source retention.
- If the source goes down, federation scrapes fail and context on the destination goes stale, even if the destination keeps scraping the app.

If querying existing history across multiple sources is needed, evaluate a query layer (Thanos/Mimir or federated query backend) or **supported** backfill/migration workflows rather than assuming `/federate` does it.

### 3.4. Two-Cycle Latency

For example:

```text
Exporter → Infra Prometheus: every 15s
Infra recording rule:        every 30s
App Prometheus → /federate:  every 30s
Grafana refresh:             every 30s
```

Values displayed at the destination **lag behind raw source measurements** because they pass through scraping, rule evaluation, federation scraping, and dashboard refresh across independent phases. Never simply add intervals and promise a hard SLA: scheduling phases, jitter, scrape failures, staleness, and caches determine actual latency.

If you need incident detection within 15 seconds, a 60-second recording rule plus a 60-second federation scrape will fall short. **Design cadences around detection requirements, not a gut feeling that “1 minute is fine for everything.”**

## 4. Label Contract: The Prerequisite for Merging Context Properly

In Prometheus, series are identified by metric name and **label set**. With federation, you cannot simply “put metrics side by side” and assume they describe the same service. A minimal label contract should include:

| Label | Example | Meaning |
| --- | --- | --- |
| `cluster` | `prod-east` | Distinguishes clusters |
| `namespace` | `checkout` | Distinguishes Kubernetes namespaces |
| `service` | `checkout-api` | Standardized logical service name |
| `environment` | `production` | Environment scope if used |
| `instance` | `checkout-a:8080` | Scrape target identity; **do not assume pod or node** |
| `pod` | `checkout-abc-123` | Pod identity on the infrastructure side |
| `job` | `checkout-api` | Scrape job/metric ownership, not automatically equal to `service` |

In many organizations, `service` is mapped from Kubernetes app labels, workload metadata, or instrumentation standards. **Do not assume kube-state-metrics or cAdvisor always include a `service` label.** Add verifiable mappings at the source or build recording rules attaching that label.

### 4.1. Why Is `honor_labels: true` Needed?

A federation scrape job is named `federate-infra`, while the source returns:

```text
service:cpu_usage_cores:rate5m{
  job="kubernetes-cadvisor",
  cluster="prod-east",
  namespace="checkout",
  service="checkout-api"
}
```

By default, Prometheus scraping attaches target `job`/`instance` labels. On **collision**, if `honor_labels: false`, source labels get renamed to `exported_job`/`exported_instance` while `job`/`instance` take the federation target's values. That breaks dashboards or rules filtering on `job="kubernetes-cadvisor"`.

With:

```yaml
honor_labels: true
```

the destination Prometheus **keeps labels from the source exposition when they collide** with scrape-job labels. This is the officially recommended setting for federation.

**Limits:** `honor_labels` does not guarantee label uniqueness, does not pick an HA leader, and does not resolve semantic mismatches between exporters. `external_labels` follow separate rules when communicating with external systems; **do not assume from local PromQL that every external label is always present in all federated data**—inspect raw exposition and series at the destination.

### 4.2. Source `instance` vs. Federation Target `instance`

The federation target may be:

```text
infra-prometheus.monitoring.svc:9090
```

while individual series represent:

```text
node-01:9100
pod checkout-abc-123
service checkout-api
```

If source labels are overwritten leaving only `instance="infra-prometheus.monitoring.svc:9090"`, you lose which instance produced a sample—especially on raw per-instance metrics. Always **preserve meaningful source labels and record federation route metadata in a separate label only when truly needed**.

### 4.3. Same Label Name, Different Meaning

Example:

```text
Application metric:
  http_requests_total{service="checkout-api",instance="app-a:8080"}

Infrastructure metric:
  container_cpu_usage_seconds_total{pod="checkout-abc-123",instance="node-a:10250"}
```

You cannot join these metrics with `on(instance)`: both share the label name, yet on the left it is an app endpoint and on the right it is a kubelet target. Map **pod ↔ service** (plus cluster/namespace) first, or use another correlation mechanism.

### 4.4. Preserve Cluster Boundaries—Do Not “Merge for Simplicity”

If both cluster A and cluster B have `namespace="checkout"` and `service="checkout-api"`, the expression:

```promql
sum by (service) (service:cpu_usage_cores:rate5m)
```

adds both clusters together—valid for a company-wide total, yet **wrong if the panel is titled “Checkout CPU production east.”** When investigating a specific cluster, use:

```promql
sum by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

**Low cardinality never outweighs preserving accurate identity.** Dropping a label that separates two real populations creates untrustworthy numbers.

## 5. Selective Federation Configuration for the Checkout Service

Assumed environment:

```text
App Prometheus:   app-prometheus.checkout.svc:9090
Infra Prometheus: infra-prometheus.monitoring.svc:9090
Cluster:          test-east
Namespace:        checkout
Service:          checkout-api
Environment:      staging
```

On Infra Prometheus, two recording rules have been verified to exist:

```text
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}

service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

These are **illustrative recording rule names defined for this lesson**, not metrics emitted natively by kubelet, cAdvisor, or Prometheus. Section 6 explains how to create them.

### 5.1. Configuration on the Destination Prometheus

In `scrape_configs` of **App Prometheus**:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s

    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}'
        - '{__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'

    static_configs:
      - targets:
          - infra-prometheus.monitoring.svc:9090

    sample_limit: 10000
```

**Explanation of options:**

| Option | Effect | Risk if misconfigured |
| --- | --- | --- |
| `job_name` | Names the scrape job for managing Targets and scrape metrics | Confused with source `job` if `honor_labels` is off |
| `metrics_path: /federate` | Reads the federation endpoint instead of the source's own `/metrics` | Using `/metrics` scrapes only the server's internal metrics |
| `honor_labels: true` | Keeps source series labels on collision | Loses/renames source labels if disabled |
| `scrape_interval: 30s` | Cycle for pulling context data | Too slow delays detection; too fast adds load |
| `scrape_timeout: 10s` | Scrape deadline | Too short marks federation target DOWN when source is busy |
| `params.match[]` | Pulls only 2 metric families scoped to cluster/namespace/service | Broad selectors pull huge series counts |
| `static_configs.targets` | Points to the source endpoint | Wrong service/tenant/cluster brings in wrong data |
| `sample_limit` | Protects against excessive samples per scrape | Exceeding limit fails the **entire scrape**, rather than dropping excess samples silently |

**Do not treat `sample_limit` as a “top 10,000 priority series” selector.** It is a circuit breaker; exceeding it causes the scrape to fail per Prometheus semantics. Primary filtering must come from `match[]`, source recording rules, and sensible instrumentation.

### 5.2. Inspecting the Source Endpoint Directly Before Configuring

On a **host authorized to read Infra Prometheus**, test:

```bash
curl -fsS -G \
  'http://infra-prometheus.monitoring.svc:9090/federate' \
  --data-urlencode 'match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}' \
  --data-urlencode 'match[]={__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
```

This is a **read-only** action. In real environments, Prometheus may enforce HTTPS, mTLS, reverse proxies, and authorization; **never bypass network or authentication policies** just to run a lab. If metrics do not exist, the response lacks expected series; verify rules and labels at the source before changing the destination scrape job.

### 5.3. `match[]` Must Be a Selector, Not a Function

Wrong:

```yaml
params:
  'match[]':
    - 'sum by (service) (rate(container_cpu_usage_seconds_total[5m]))'
```

Right:

```yaml
params:
  'match[]':
    - '{__name__="service:cpu_usage_cores:rate5m",service="checkout-api"}'
```

To compute `sum(rate(...))`, evaluate it **first** via a recording rule on the source Prometheus, then federate the resulting metric name.

### 5.4. Adding a Federation Route Identifier When Needed

To trace which source a sample arrived from, attach a dedicated target label via `static_configs.labels`:

```yaml
static_configs:
  - targets: ['infra-prometheus.monitoring.svc:9090']
    labels:
      federation_source: infra-prom-test-east
```

With `honor_labels: true`, if the source already emits `federation_source`, the source label takes precedence on conflict; verify against real output. This label helps trace scrape provenance, **never replacing `cluster/namespace/service` as business identity**.

To prevent new cardinality, `federation_source` must use a stable value (like the upstream name), never timestamps or request IDs.

### 5.5. Validating Configuration with Official Tools

In an environment with the config file and matching `promtool` version:

```bash
promtool check config prometheus.yml
```

This is an **example command for platform owners to run on staging configs**, not an operation executed inside this lesson. Passing syntax validation does not prove network reachability or that `match[]` returns expected samples; always verify Targets and read back data.

## 6. Creating Source Recording Rules to Turn Infra Metrics into Service Context

Federation works best when sources emit **compact, service-meaningful metrics**, rather than forcing App Prometheus to redo pod–container–service joins. Recording rules stabilize metric names and shrink transferred data volume.

### 6.1. Approach A: Source Data Already Carries a `service` Label

If cAdvisor/kubelet metrics are already reliably enriched with `cluster,namespace,service`, define:

```yaml
groups:
  - name: service-resource-context
    interval: 30s
    rules:
      - record: service:cpu_usage_cores:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(
              container_cpu_usage_seconds_total{
                container!="",
                container!="POD",
                image!=""
              }[5m]
            )
          )

      - record: service:memory_working_set_bytes
        expr: |
          sum by (cluster, namespace, service) (
            container_memory_working_set_bytes{
              container!="",
              container!="POD",
              image!=""
            }
          )
```

**Prerequisites:** both metrics **actually** carry `cluster,namespace,service`, and container/image filters fit your exporter to exclude pause/infra pseudo-containers. If metrics lack `service`, `sum by(service)` **cannot infer service names**; it will emit series missing `service` or merge unrelated pods.

**Units:**

- `rate(container_cpu_usage_seconds_total[5m])` is **CPU-seconds/second**, typically interpreted as average **CPU cores** used over 5 minutes.
- `container_memory_working_set_bytes` is **bytes**, not memory percentage. Do not divide by CPU requests or memory limits without matching labels and units carefully.

Name recording rules per organizational conventions and document aggregation behavior: if pods run multiple app containers, sidecars, or init containers, define clearly what counts toward service resource usage.

### 6.2. Approach B: Mapping Pods to Services Using Pod Metadata

In Kubernetes, cAdvisor usually has `namespace,pod,container` but **no built-in `service` label**. If kube-state-metrics is configured to export `label_app` from pod labels, you can enrich via vector matching and then aggregate.

Suppose labels are:

```text
container_cpu_usage_seconds_total{
  cluster="test-east", namespace="checkout",
  pod="checkout-abc-123", container="app"
}

kube_pod_labels{
  cluster="test-east", namespace="checkout",
  pod="checkout-abc-123", label_app="checkout-api"
} 1
```

Provided **each pod has exactly one valid metadata series** for the mapping, an illustrative recording rule is:

```yaml
groups:
  - name: service-pod-resource-context
    interval: 30s
    rules:
      - record: service:cpu_usage_cores:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            label_replace(
              (
                sum by (cluster, namespace, pod) (
                  rate(
                    container_cpu_usage_seconds_total{
                      container!="",container!="POD",image!=""
                    }[5m]
                  )
                )
                * on (cluster, namespace, pod) group_left (label_app)
                  max by (cluster, namespace, pod, label_app) (
                    kube_pod_labels{label_app!=""} == 1
                  )
              ),
              "service", "$1", "label_app", "(.+)"
            )
          )
```

**Explanation:**

1. `rate()` computes CPU counter rate before summing.
2. `sum by(cluster,namespace,pod)` yields one CPU series per pod.
3. `kube_pod_labels` is a metadata gauge with value 1, where `label_app` is enabled via kube-state-metrics configuration.
4. `* on(cluster,namespace,pod) group_left(label_app)` attaches metadata to pod CPU when the RHS is **unique on the join keys**.
5. `label_replace(...,"service","$1","label_app","(.+)")` copies `label_app` into `service`.
6. `sum by(cluster,namespace,service)` sums CPU across pods into one context series per service.

**Important warning:** this is a **lab pattern**, not an expression guaranteed to work verbatim in every cluster. Some clusters use `label_app_kubernetes_io_name`, `workload`, or `deployment`; kube-state-metrics normally does not expose all Kubernetes labels unless an allowlist is configured. If cAdvisor metrics lack `cluster`, the join **matches nothing** until `cluster` is added. If HA scraping or multiple sources produce multiple metadata series per pod, **many-to-many** errors can occur. Always verify on the actual source Prometheus before creating the rule.

### 6.3. Verifying Uniqueness of Pod → Service Mappings

Before using `group_left`, verify **mapping count per pod**:

```promql
count by (cluster, namespace, pod) (
  kube_pod_labels{label_app!=""}
)
```

Expect every joinable pod to have exactly **one valid mapping**. If count exceeds 1, find duplicate scrapes, overlapping metadata, or missing distinguishing labels. If count is 0 or the series is absent, the pod lacks a mapping and the join drops that pod's CPU series from the result.

**Never sprinkle `group_left` expecting it to magically “handle” duplicate RHS entries.** It requires the “one” side to be unique on join keys; otherwise Prometheus raises a many-to-many error. Fix ownership/labels and pre-aggregation to establish unique metadata identities.

### 6.4. Why Perform Mapping at the Source?

- The infra team owns pod/container/namespace structure and can verify real metadata.
- Source recording rules distill many raw series into a few service-level series.
- The destination federation job only needs `match[]` by service rather than pulling raw cAdvisor + kube-state-metrics.
- Bad joins are caught at the source before breaking cross-service dashboards/alerts.
- Stable record names and labels serve as an **internal metrics API contract** for multiple service consumers.

**Trade-off:** recording rules consume CPU, sample budget, and TSDB series. Overusing per-service/per-label rules still inflates cardinality. Base the decision on consumer count and real operational need.

### 6.5. Do Not Misapply Float Recording Rules to Native Histograms

The CPU/memory examples above operate on float samples. When federating **native histograms**, scrape/protocol settings and PromQL must support native histogram sample types; do not assume simple arithmetic mixing floats and histograms works identically. Current Prometheus requires `scrape_native_histograms: true` and Protobuf to federate native histograms. Enable only when source, destination, and test cases actually require it.

## 7. Placing Cross-Service Metrics Side-by-Side in Grafana and PromQL

Once federation succeeds, App Prometheus holds both groups:

**Group A — metrics scraped directly from the application:**

```text
http_requests_total{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api",
  instance="checkout-a:8080",
  code="200"
}
```

**Group B — context metrics federated from Infra Prometheus:**

```text
service:cpu_usage_cores:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}

service:memory_working_set_bytes{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

All metric names and labels in these examples are **hypothetical lab contracts**; they do not exist unless instrumentation and recording rules are configured accordingly.

### 7.1. Panel 1 — Application QPS

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",
    namespace="checkout",
    service="checkout-api"
  }[5m])
)
```

Unit: **requests/second**. For counters, compute `rate()` per series before summing so reset handling remains intact.

### 7.2. Panel 2 — HTTP 5xx Error Ratio

```promql
100 *
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api",
    code=~"5.."
  }[5m])
)
/
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

Unit is **percentage on a 0–100 scale** because the query multiplies by 100; do not select Grafana's `percent (0–1)` unit. If your metric uses `status` instead of `code`, adjust the selector to match your actual schema. When there is **no traffic**, the denominator may be 0, yielding NaN/Inf or empty; never default “no traffic” to “0% errors.”

### 7.3. Panel 3 — Infrastructure CPU Serving Checkout

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

Unit: **average cores used over 5 minutes** per the recording rule definition. Never call `rate()` again on this metric: it **is already the rate** of a CPU counter, recorded on each rule evaluation cycle.

### 7.4. Panel 4 — Working Set Memory

```promql
service:memory_working_set_bytes{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

Unit: **bytes**. To display GiB, configure the unit in Grafana or divide by `1024^3` with clear labeling. Never assume from metric naming alone whether memory is RSS, working set, requested, or limited—each metric has distinct semantics.

### 7.5. Reading Charts to Spot Correlations

Simulated incident example:

| Time | Checkout QPS | HTTP 5xx | CPU cores | Memory working set | Hypothesis |
| --- | ---: | ---: | ---: | ---: | --- |
| 10:00 | 450/s | 0.2% | 1.3 | 1.1 GiB | Normal |
| 10:05 | 950/s | 0.5% | 2.5 | 1.4 GiB | Load rising |
| 10:10 | 970/s | 8% | 3.9 | 1.7 GiB | Possible CPU pressure or upstream error |
| 10:15 | 400/s | 12% | 1.0 | 1.5 GiB | Traffic dropped or errors failing fast |

These are **simulated numbers**, not real production telemetry. Correlation at 10:10 **does not prove** CPU caused the 5xx errors: a slow upstream dependency could cause timeouts and retries, or a traffic surge could simultaneously spike CPU and 5xxs. Correlate CPU saturation/throttling, logs, traces, deployment events, and dependency metrics before concluding root cause.

### 7.6. CPU per Request Ratio — Understand the Units

To estimate “CPU used per request,” you can write:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
/
on (cluster, namespace, service)
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

The numerator is CPU-seconds/second, and the denominator is requests/second. The result approximates **CPU-seconds/request** over the same observation window.

**Critical caveats:**

- If QPS is 0, division has no business meaning; handle no-traffic states explicitly.
- The CPU metric was **recorded with a 5m window** while HTTP rate uses 5m too—verify update timestamps and federation lag before comparing.
- CPU includes idle background work, sidecars, or batch jobs, so it does not map 1:1 to individual HTTP requests.
- If both sides share `service` across different clusters/namespaces and you match only `on(service)`, unrelated series may collide. Include the full `cluster,namespace,service` key.
- If either side has **multiple series per key**, division throws many-to-many errors or unexpected matches. Aggregate cleanly first.

Use this ratio strictly as a **performance trend indicator**, never as an authoritative billing or SLO metric without an approved measurement methodology.

## 8. Contextual Alerts: Enriching Signals Without Suppressing Pages

Cross-service federation also helps in recording/alerting rules: for example, alerting with extra context when HTTP error ratio spikes while CPU sits near saturation.

### 8.1. An Expression with a CPU Condition

Under the lab assumptions:

```promql
(
  sum by (cluster, namespace, service) (
    rate(http_requests_total{
      cluster="test-east",namespace="checkout",service="checkout-api",
      code=~"5.."
    }[5m])
  )
  /
  sum by (cluster, namespace, service) (
    rate(http_requests_total{
      cluster="test-east",namespace="checkout",service="checkout-api"
    }[5m])
  )
) > 0.05
and on (cluster, namespace, service)
(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  } > 2
)
```

It returns series meeting **both conditions**: 5xx error ratio above 5% and CPU above 2 cores. The CPU condition is a **contextual signal**, not proof that CPU caused the errors.

### 8.2. Trap: Alerts That Depend on Federation

If the federation target goes DOWN or CPU series go missing, `and` returns an **empty vector**, silencing the combined alert even when HTTP 5xx is genuinely surging. Using infrastructure context as a mandatory gate on a P0 alert is a severe operational bug.

**Better design:**

1. Keep **independent alerts for service error rate and availability**, with zero dependency on another Prometheus.
2. Create **separate alerts for failed federation scrapes or stale context**.
3. Use CPU-combined alerts only as **supplemental diagnostic signals** or lower-priority notifications.
4. Include dashboard/runbook links in notifications so on-call engineers view QPS/CPU/Memory together instead of cramming every cause into one PromQL condition.

Example of an independent source-of-truth alert:

```yaml
groups:
  - name: checkout-service
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (cluster, namespace, service) (
              rate(http_requests_total{
                service="checkout-api", code=~"5.."
              }[5m])
            )
            /
            sum by (cluster, namespace, service) (
              rate(http_requests_total{service="checkout-api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Checkout error ratio is high"
```

The 5% threshold, `for: 10m`, and `severity: page` are **illustrative only**; production alerts must match real SLOs, minimum traffic floors, error budgets, and paging policies. If a 5xx counter series isn't exported until the first 5xx occurs, the numerator may be absent and the alert won't fire; instrumentation should pre-initialize series or rules/queries should handle absence intentionally.

### 8.3. Alerting on Failed Federation Scrapes

App Prometheus automatically generates `up` for the federation target:

```promql
up{job="federation-infra-checkout"} == 0
```

Notes:

- `up=0` indicates the **federation endpoint scrape failed**, not that all targets in the source Prometheus died.
- `up=1` indicates the HTTP scrape succeeded; it **does not prove** `match[]` matched all expected metrics.
- If the scrape job/target is removed from config, `up` **disappears** rather than equaling 0. To detect lost config targets, track expected targets or use scoped `absent(...)` alerts.
- Contextual alerts can still lose input if source metrics go missing while the federation target remains UP; check specific recording rule series too.

### 8.4. Distinguishing App Failures from Missing-Context Failures

| Situation | App QPS/5xx | Infra context on App Prom | Conclusion |
| --- | --- | --- | --- |
| App healthy, federation healthy | Present | Present | Correlations can be investigated |
| App failing, federation healthy | High 5xx | Present | App alert must fire independently |
| App failing, federation failing | High 5xx | Absent | **App alert must still fire**, while warning about missing context |
| App healthy, federation failing | Present | Absent | Never conclude “CPU = 0” |
| App lost scrapes | May be absent | Present or absent | Needs app scrape/target/desired-replica alerts |
| Source recording rule stopped emitting | Present | One metric missing | Federation `up` can stay 1; monitor specific series |

## 9. Federation Does Not Make Context “Strictly Synchronous”

### 9.1. Two Important Timestamps

Suppose the app records an HTTP sample:

```text
10:02:15 — http_requests_total from app scrape
```

Meanwhile infra records:

```text
10:02:00 — service:cpu_usage_cores:rate5m on infra
```

App Prometheus runs its federation scrape at:

```text
10:02:30 — pulls CPU value already stored on infra
```

When a dashboard evaluates at 10:02:30, the two signals represent **different evaluation windows and collection timestamps**. This is completely normal across independent scrape loops.

### 9.2. `honor_timestamps` and Source Timestamps

Per Prometheus configuration, `honor_timestamps` defaults to `true`: when scraped data includes explicit timestamps, Prometheus preserves them. Federation exposes values with source timestamps; keeping them affects how samples align on graphs and how PromQL lookback selects points.

Do not default to `honor_timestamps: false` to “force every series to the current timestamp”—that masks upstream lag and must be validated semantically before use.

**Practice:** compare actual timestamps on source and destination using PromQL or the HTTP API; never infer data freshness solely from when the HTTP scrape completed.

### 9.3. Measuring Lag with `timestamp()`

On App Prometheus:

```promql
time()
-
timestamp(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }
)
```

The result is the **seconds elapsed between evaluation time and the selected sample's timestamp**. It is not pure network latency or total pipeline lag, because the sample may come from a 5-minute recording rule and PromQL instant selectors use lookback.

If the vector is empty, the subtraction is empty too; **never treat a missing series as zero lag**.

### 9.4. Federating a Rate vs. Federating a Raw Counter

Two options:

1. Federate raw counters and compute `rate(...[5m])` on App Prometheus.
2. Create a recording rule `service:cpu_usage_cores:rate5m` on Infra Prometheus and federate the precomputed result.

**Advantages of option 2:** far fewer series, lower transfer volume, and a clean service-level contract. **Limitation:** samples reflect the **fixed 5-minute window chosen by the source rule**; you cannot recompute `rate[30s]` from a recorded rate. If per-pod detail or a different window is required, query the source infra Prometheus directly with appropriate access.

### 9.5. Staleness and Disappearing Series

When the source Prometheus stops having a matching series (pod terminated, rule modified, source scrape failed), `/federate` stops emitting it on subsequent scrapes. On App Prometheus, the series becomes **stale** under scrape/PromQL semantics rather than turning into numeric 0.

Distinguish:

- **Value 0:** metric has a real sample whose measured value is 0.
- **No series:** source never emitted it, scrapes failed, selector mismatched, labels changed, or series went stale.
- **Old sample in lookback:** instant query may return a recent-enough timestamp even without fresh samples.

Never scatter `or vector(0)` blindly to turn every federation outage into “CPU equals 0”; that misleads dashboards and silences/breaks operational alerts.

## 10. Choosing the Right Architecture: Federation or Another Option?

Cross-service federation is only **one option**. Before configuring it, clarify the real need:

| Need | Suitable approach | Trade-offs to evaluate |
| --- | --- | --- |
| App Prometheus needs a few infra metrics for local queries and alerts | **Cross-service federation** from Infra Prometheus | Easy to configure, copies selected current series, creates scrape dependency |
| Company-wide rollups across many clusters | **Hierarchical federation** of aggregated recording rules | Requires consistent `cluster` labels and series budgets; no automatic raw history |
| Retain metrics for 180 days in a central backend | **Remote write** to long-term storage | Introduces write queue/lag, separate retention and query tier |
| Combine PromQL across multiple Prometheus servers without re-scraping | **Multi-source query layer** such as Thanos Querier or compatible backend | Requires StoreAPIs, HA dedup, tenancy, latency, and partial-result handling |
| Just view two charts side by side | **Two Grafana data sources** | Avoids copying series, but lacks one shared PromQL engine for direct joins |
| Directly scrape Kubernetes targets from App Prometheus | **Add scrape job / service discovery** | Doubles exporter scrapes and duplicates data across Prometheus servers |
| Query historical data from a remote-read backend | **Remote read**, when architecture/version supports it | Different protocol from federation; not all remote-write receivers support remote read |

### 10.1. Federation Is Not Remote Write

```text
Federation:
    Destination Prometheus ──GET /federate──> Source Prometheus
    (pulls selected current time series)

Remote write:
    Sender Prometheus ──POST write protocol──> Remote receiver
    (pushes samples from WAL/queue; independent backend retention)
```

Goals, ownership, lag semantics, historical completeness, and costs differ between the two. If the requirement is “Checkout Prometheus needs current CPU context for checkout,” federation is straightforward. If the requirement is “retain every metric from 100 clusters for 365 days,” federation **should not be treated as a default archive**.

### 10.2. Federation Is Not Distributed PromQL Querying

When App Prometheus scrapes Infra Prometheus, data is **re-ingested** into App Prometheus's TSDB. PromQL on App Prometheus sees only series stored locally there.

By contrast, Thanos Querier or a multi-source backend evaluates queries by reading multiple StoreAPIs/instances **without re-scraping copies into a destination local TSDB**. Evaluate HA deduplication, query completeness, and auth for such a query layer.

### 10.3. Grafana Can Merge Panels, Not Cross-Source Vector Matching

Grafana can build Panel A from the Infra data source and Panel B from the App data source. Transformations can join tables/time series at the **visualization layer**, yet that does not execute PromQL like:

```promql
app_metric / on(cluster,namespace,service) infra_metric
```

directly across two independent Prometheus servers. To run binary PromQL expressions in **one engine**, both sides must sit in the same queryable source via federation, common-source recording rules, or a query layer.

### 10.4. Federation Must Be a Tree/DAG, Not an All-to-All Mesh

If every service federates metrics from every other service, the topology turns into a tangled **mesh**:

```text
checkout ↔ payments ↔ inventory ↔ gateway ↔ checkout
```

Risks:

- Ingestion loops or the same series copied multiple times under different labels.
- `job`/`instance` labels drifting across hops.
- Unpredictable lag, staleness, and freshness semantics.
- Multiplied cardinality and network usage.
- One source outage breaking multiple cross-service dashboards/alerts.

**Better approach:** define clear **canonical metric ownership**, decide **which consumers actually need which context**, keep the dependency graph acyclic, and federate only approved subsets. If every team needs to query every metric, evaluate a governed centralized query layer.

## 11. Series Duplication and HA When Federating Multiple Prometheus Servers

Federation does not automatically deduplicate series from two HA sources. All series-identity constraints still apply.

### 11.1. Two Infra Prometheus Servers Scraping the Same Kubernetes Cluster

Suppose infra runs HA replicas A and B scraping kubelet and producing identical:

```text
service:cpu_usage_cores:rate5m{
  cluster="prod-east",namespace="checkout",service="checkout-api"
}
```

If App Prometheus federates from **both** with identical label sets, destination series can hit **collisions, duplicate samples, or out-of-order errors** depending on timestamps and ingestion state. If differing target labels are attached, App Prometheus sees **two separate series** and `sum(...)` will **double-count**.

**Never assume federating two HA endpoints deduplicates cleanly.** Choose an explicit policy:

- Pull from a single active source with tested failover and monitoring.
- Query via an **HA-dedup read layer** exposing deduplicated series when supported.
- If both copies are truly needed for debugging, keep explicit `replica` identities and never sum them as independent workloads.
- Do not strip `replica`/`cluster` blindly to “get one line” without understanding source identity.

### 11.2. Double-Counting Example

Actual Checkout CPU usage is 2.5 cores. Two Infra Prometheus servers run the same recording rule:

```text
service:cpu_usage_cores:rate5m{replica="a"} 2.5
service:cpu_usage_cores:rate5m{replica="b"} 2.5
```

Query:

```promql
sum by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

returns **5 cores** when both copies are present. That is a logic error from **summing two measurements of the same workload**, not doubled resource usage.

### 11.3. Why Not Divide by 2?

A tempting wrong fix:

```promql
sum(service:cpu_usage_cores:rate5m) / 2
```

When one replica goes down, only one 2.5-core copy remains and dividing by 2 reports 1.25 cores. It also skews whenever replicas lag differently. Deduplication must rely on **source identity** and failover strategy, never a hardcoded divisor.

### 11.4. Counting Copies per Key

If a recording rule contract specifies **one** series per service/cluster/namespace:

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="prod-east",namespace="checkout"
  }
)
```

Any count above 1 must be investigated before running `sum`. Common causes are multiple sources, `replica` labels, or duplicate rules producing identical names. If a service intentionally splits into multiple **workloads** via a `workload` label, adjust the expected count to match the label contract.

### 11.5. Special Note on External Labels

Prometheus `external_labels` typically distinguish servers/replicas in external communication. In federation, **do not assume** every label seen in local source queries or listed in config appears identically at the destination without checking. Always compare:

1. Source `/api/v1/query`.
2. Source `/federate` exposition.
3. Destination `/api/v1/query`.

If external labels and target labels differ across tiers, document precedence explicitly and verify no collisions, duplicate series, or ghost aggregations arise.

## 12. Federation Security and Access Boundaries

`/federate` is a Prometheus **metrics data endpoint**. It can reveal system names, target addresses, software versions, resource consumption, and even sensitive label values if instrumentation is flawed.

### 12.1. `match[]` in a Scrape Job Is Not Access Control

In App Prometheus config:

```yaml
params:
  'match[]':
    - '{service="checkout-api"}'
```

merely means **the App Prometheus client asks for a subset**. If the source lets another client call `/federate` with a wider selector, that client can read **any series the endpoint permits**. Never treat a well-behaved client's `match[]` as a server-side security boundary.

To enforce real access boundaries:

- Apply network policies/firewalls between namespaces or VPCs.
- Enable TLS/mTLS, basic auth, or proper authorization in a reverse proxy or per product capabilities.
- In multi-tenant backends, enforce tenant identity in the read/write layer, not solely in metric labels.
- Audit who may read sensitive source metrics; if the source Prometheus lacks per-series authorization, isolate TSDBs or place an enforcing query gateway in front.
- Audit and monitor clients scraping the federation endpoint.

### 12.2. TLS/Auth Configuration Example

A scrape job over HTTPS with credentials **managed outside this lesson**:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",service="checkout-api"}'
    static_configs:
      - targets: ['infra-metrics.internal.example.org:443']
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-token
```

This is an **illustrative config**, not proof of a live endpoint. In production:

- Provision and rotate CA certs and tokens via secret management; never commit secrets to repos.
- Grant the token **read-only metrics permissions**, never admin or lifecycle API access.
- Verify certificate hostnames/SNI and trust chains.
- Never use `insecure_skip_verify: true` to bypass TLS errors unless governed by an explicit security exception.

### 12.3. Sensitive Labels and Cardinality

Dynamic labels such as `user_id`, raw URLs, emails, tokens, or request IDs do not belong in Prometheus labels. Federation **copies them into yet another TSDB**, multiplying cost and data-exposure surface.

Remediate at **source instrumentation** and ingestion policies rather than relying on “few people know the `/federate` URL.” If sensitive data already landed at the source, manage retention and cleanup across both source and destination.

### 12.4. Avoid Cross-Tenant Federation Across Isolation Boundaries

In a multi-tenant organization, service A should not arbitrarily federate service B's metrics simply because they share a cluster. Prefer one of:

- Platform provides **approved aggregated recording rules** scoped per service.
- An audited query gateway enforces tenancy and authorization.
- Separate infrastructure Prometheus instances per group/namespace if compliance requires.

These options are generally safer than granting every team access to **all** of a shared infrastructure Prometheus.

## 13. Performance, Cardinality, and Federation Scrape Budgets

Federation adds load on **both sides**: the source must search and serialize selected series, while the destination fetches responses, ingests samples into TSDB, and serves extra PromQL/Grafana queries.

### 13.1. Volume Estimation Exercise

Suppose the source has 100,000 series, Checkout needs 200 service-level series from two recording rules, and federation scrapes every 30 seconds.

```text
Selected series: 200
Federation interval: 30s
Approx. incoming samples: 200 / 30 ≈ 6.7 samples/s
```

If someone misconfigures `match[]={job=~".*"}` (note: a selector with only empty-matching matchers is invalid without a metric name or non-empty matcher) and widens across many metric names, selected series explode. At 100,000 series every 30s:

```text
100,000 / 30 ≈ 3,333 samples/s
```

That is **~500× more samples/s** than 200 series—before counting response bytes, index lookups, labels, histogram payloads, and newly churned series at the source.

These are **theoretical estimates** assuming one current sample per series, not benchmarks; stale series or complex histograms alter actual resource usage.

### 13.2. Sample Limits, Timeouts, and Body Size

Guardrails:

```yaml
scrape_interval: 30s
scrape_timeout: 10s
sample_limit: 10000
body_size_limit: 32MB
```

- **`scrape_interval`:** request frequency against the source; avoid making it much faster than source/rule cadences.
- **`scrape_timeout`:** maximum scrape duration; cannot exceed `scrape_interval` per config validation.
- **`sample_limit`:** if post-relabeling samples exceed this cap, **the entire scrape fails**; `/federate` does not silently return just the first 10,000 samples.
- **`body_size_limit`:** limits uncompressed response size; verify support and units for your running version.

Never pick limits blindly from example numbers. Test against your selected series and keep adequate headroom.

### 13.3. Narrow Filters Instead of Raising Limits

Instead of pulling all of:

```text
container_cpu_usage_seconds_total{cluster="prod-east"}
```

pull the recording rule:

```text
service:cpu_usage_cores:rate5m{
  cluster="prod-east",namespace="checkout",service="checkout-api"
}
```

Do not strip per-pod metrics from the source itself, though: they remain useful for debugging on Infra Prometheus. Federation simply selects a **subset** for the destination.

### 13.4. Do Not Forget Destination Index and TSDB Costs

Every federated series consumes storage on App Prometheus according to its local retention. Even if source retains 30 days and App retains 7 days, both spend disk on the overlapping subset. Pulling too many series drives up App Prometheus cardinality, slowing queries and compaction and inflating Head memory.

Remediate by:

1. Narrowing the `match[]` subset.
2. Pre-aggregating at the source with recording rules.
3. Slowing scrape/refresh cadences while still meeting SLOs.
4. Tuning destination retention carefully, remembering retention applies to all data on that server.
5. Choosing a shared query architecture if cross-service history is needed without storing duplicate copies.

### 13.5. Native Histograms Need Matching Configuration and Protocol

Current Prometheus docs specify: to scrape native histograms via federation, configure:

```yaml
scrape_native_histograms: true
```

in the destination scrape config along with Protobuf content negotiation. When the same metric name carries mixed sample types, Protobuf federation exposition exhibits specific nuances; test against real versions and datasets rather than assuming text exposition preserves native histograms.

If you do not use native histograms, **do not enable it just to “check a box”**, as it affects scrape format and resource usage. When using classic histograms, handle all `_bucket{le}`, `_sum`, and `_count` series and aggregate properly so p95 stays accurate.

### 13.6. Multi-Hop Loops Multiply Load and Skew Data

Suppose App A federates Infra, and Global Prometheus federates both App A and Infra. With broad selectors on Global, the same context metric arrives twice under different labels or gets double-counted on dashboards.

Principles:

- Establish **one clearly owned distribution path** per metric group.
- Document lineage: exporter → source Prometheus → recording rule → federation job → destination.
- When another tier needs metrics, pull from the **canonical source** rather than re-scraping downstream copies.
- Add tests detecting duplicate series, label collisions, and sample timestamp drift.

## 14. Observing Federation Health via Metrics and HTTP APIs

A federation dashboard must answer **two separate questions**: can App Prometheus scrape the source endpoint, and **are the exact required context metrics** present, fresh, and properly labeled?

### 14.1. Checking the Federation Target

On App Prometheus:

```promql
up{job="federation-infra-checkout"}
```

`1` means the latest scrape succeeded; `0` means it failed. An **empty vector** means the job/target left discovery or was dropped, not that it is UP.

Automatically generated scrape metrics:

```promql
scrape_duration_seconds{job="federation-infra-checkout"}
```

```promql
scrape_samples_scraped{job="federation-infra-checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="federation-infra-checkout"}
```

| Metric | Question it helps answer |
| --- | --- |
| `up` | Did scraping the endpoint succeed? |
| `scrape_duration_seconds` | Is the scrape approaching timeout? |
| `scrape_samples_scraped` | How many samples did the response contain? |
| `scrape_samples_post_metric_relabeling` | How many samples survived metric relabeling? |

If `up=1` and `scrape_samples_scraped=0`, the HTTP endpoint returned a valid response containing **zero matching series**. Never infer from `up=1` alone that CPU context exists.

### 14.2. Verifying the Target Metric

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

If empty, inspect each tier in order: source recording rule, source `/federate`, target scrape, destination metric relabeling, post-ingestion labels, and only then Grafana.

### 14.3. Checking Copy Counts per Identity

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout"
  }
)
```

If the recording rule contract specifies one series per service and count exceeds 1, check for duplicate replicas or multiple sources. If the contract legitimately separates workloads via a `workload` label, adjust your expectation rather than forcing every workload count to 1.

### 14.4. Measuring Sample Freshness

```promql
time() - timestamp(
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }
)
```

This returns the **age of the sample chosen by the instant query** in seconds, not pure network latency. Size alert thresholds around scrape, rule, and federation intervals plus SLOs. If the series is absent, the expression returns empty; never treat empty as freshness = 0.

### 14.5. Inspecting the Targets API

```http
GET /api/v1/targets?state=active
```

Locate the federation target on App Prometheus; inspect `scrapeUrl`, `lastScrape`, `lastScrapeDuration`, `health`, `lastError`, and target labels. Simultaneously check recording rules and evaluation health on **Infra Prometheus**, not just destination dashboards.

### 14.6. Evaluating Resource Cost

Monitor CPU/RAM/TSDB Head on both source and destination, federation HTTP endpoint latency/size where exposed, sample failures, rule failures, series count, and samples/s. A federation target reporting UP while overloading the source Prometheus **is not a healthy rollout**.

## 15. Runbook: Federation Runs, Yet Context Is Missing or Wrong

Diagnose sequentially: **source recording rule → source `/federate` → destination scrape → destination TSDB → PromQL/Grafana**. Never change multiple settings at once before identifying which tier failed.

```mermaid
flowchart TD
    A["Dashboard missing or wrong context"] --> B{"Does source have target series?"}
    B -->|No| C["Check kubelet/KSM, labels,<br/>recording rules, rule evaluation"]
    B -->|Yes| D{"Does source /federate return series?"}
    D -->|No| E["Check match[], namespace,<br/>metric name, timestamps"]
    D -->|Yes| F{"Is Federation target UP?"}
    F -->|No| G["Check URL, TLS, auth,<br/>timeout, size/sample limits"]
    F -->|Yes| H{"Does App Prometheus have series?"}
    H -->|No| I["Check metric relabel,<br/>honor_labels, ingest errors"]
    H -->|Yes| J{"Are labels, freshness, and values right?"}
    J -->|No| K["Compare timestamps, join keys,<br/>cluster identity, HA duplicates"]
    J -->|Yes| L["Check PromQL, dashboard,<br/>window, and alert semantics"]
```

### 15.1. Source Lacks the Recording Rule Metric

For example, `service:cpu_usage_cores:rate5m` is empty on Infra Prometheus itself:

- Recording rule not loaded or failing evaluation.
- Exporter lacks recent samples or `rate(...[5m])` lacks two samples.
- Labels `service/label_app/cluster/namespace/pod` not instrumented/enriched.
- `on(cluster,namespace,pod)` join has no matching keys.
- `kube_pod_labels` metadata was dropped or label allowlist is missing.
- RHS has more than one series per join key, triggering a many-to-many error.

**Fix:** break down the expression step-by-step from raw metrics → pod CPU → metadata → join → service sum. Fix at the source; federation cannot conjure missing data.

### 15.2. Source Query Has Data, Yet `/federate` Returns Nothing

Check:

1. `match[]` is an **instant vector selector**, not `sum(rate(...))`.
2. Metric name and `namespace`/`service`/`cluster` match source label values exactly.
3. The request preserves all `match[]` parameters across URL encoding and reverse proxies.
4. Query current time: is the series still active or already stale?
5. Are you hitting the right Infra Prometheus instance or a different replica?

If `/api/v1/query` on the source shows the metric while `/federate` returns empty, check selectors, timestamps, and requests/proxies before increasing scrape timeouts.

### 15.3. Federation Target DOWN

Likely causes:

- DNS, network policy, or firewall blocking App Prometheus from reaching Infra Prometheus.
- Expired or unauthorized TLS/mTLS/Bearer credentials.
- Misconfigured `metrics_path: /metrics` instead of `/federate`.
- Overloaded source causing scrape timeouts.
- Response exceeding `sample_limit`/`body_size_limit` or invalid scrape format.
- Source HTTP errors or reverse-proxy rate limiting.

Inspect `lastError` on the Targets page or API instead of blindly raising all limits. If responses are too large, **tightening selectors and pre-aggregating** come first.

### 15.4. Target UP, Yet Target Metric Missing

This differs from a scrape failure:

- Source `/federate` returned HTTP 200, yet the selector matched 0 samples.
- A recording rule was renamed or stopped emitting metrics.
- Destination `metric_relabel_configs` dropped the metric.
- Label contract changed after a deployment.
- Federation scrape succeeded before the source rule produced its first sample on the cadence.

Compare `scrape_samples_scraped` with `scrape_samples_post_metric_relabeling`, and inspect the exact metric needed. `up=1` never guarantees context is complete.

### 15.5. Source Labels Rewritten to `exported_job`

Inspect `honor_labels` on the destination federation job. With `false`, colliding target `job`/`instance` labels take over and original labels move to `exported_job`/`exported_instance`. With `true`, source labels win on collision.

After fixing, re-verify **label sets and series uniqueness**; changing label identity splits dashboards and recording rules onto new series.

### 15.6. CPU Values Doubled

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

If two copies arrive from two HA source replicas, fix topology/replica selection rather than using `sum(...)/2`, which undercounts whenever one replica goes down.

### 15.7. App QPS Cannot Join with CPU

Check `cluster,namespace,service` on both sides; never join `on(instance)` when app `instance` is an HTTP port and infra `instance` is a node/kubelet. If service names differ, normalize via source metadata. If one side has multiple series per key, pre-aggregate cleanly with appropriate semantics.

### 15.8. 5xx Alert Vanishes When Infra Prometheus Goes Down

If an alert writes:

```promql
(app_error_ratio > 0.05)
and on (cluster, namespace, service)
(service:cpu_usage_cores:rate5m > 2)
```

then when the CPU metric vanishes, `and` returns an empty vector, **hiding the application outage**. Keep the 5xx alert **independent**, treating CPU context as supplemental. Create a separate alert for missing federation context; never make an auxiliary monitoring system a single point of failure for P0 incident detection.

### 15.9. Missing 30 Days of History Already Held by the Source

If federation started yesterday, the destination lacks prior history. `/federate` supplies current series only and does not backfill 30 days; future history at the destination follows its own retention. Use a shared query layer or remote storage if historical retrieval is mandatory.

### 15.10. Quick Symptom Table

| Symptom | Check first | Avoid |
| --- | --- | --- |
| `/federate` empty | Source series, `match[]`, and timestamp | Opening regex across entire TSDB |
| Target DOWN | `lastError`, TLS/auth, timeout, sample/size limits | Raising limits infinitely |
| Target UP, CPU empty | Source rule and scraped sample count | Treating empty as CPU=0 |
| Unexpected `exported_job` | `honor_labels` and target labels | Blind `labeldrop` |
| Multiple copies | HA replicas, lineage, `replica` label | `sum(...)/2` |
| Many-to-many join error | RHS uniqueness and join keys | Inserting `group_left` blindly |
| Stale CPU | Timestamp, rule interval, federation scrape | Only lowering Grafana refresh |
| App alert silent when infra down | `and` clause and missing series | Conditioning P0 alerts on context |
| Destination TSDB growing fast | Match scope and cardinality budget | Slashing retention to hide leaks |
| Incomplete historical data | When did federation start? | Treating `/federate` as backup |
| Native histograms missing at destination | Scrape protocol, version, and config | Assuming text exposition suffices |

## 16. Verification Lab: Correlating Checkout QPS with Infra CPU

**Goal:** in an **isolated lab** with one App Prometheus and one Infra Prometheus, configure federation for two service-level series, verify labels, combine them in PromQL with application metrics, and observe a missing-context scenario. The lab does not require stopping or altering production Prometheus.

### 16.1. Lab Setup

Assumptions:

```text
Infra source:
  infra-prometheus.monitoring.svc:9090
  cluster=test-east
  namespace=checkout
  service=checkout-api

App destination:
  app-prometheus.checkout.svc:9090
  app metric=http_requests_total{cluster,namespace,service,code}

Infra source recorded metrics:
  service:cpu_usage_cores:rate5m{cluster,namespace,service}
  service:memory_working_set_bytes{cluster,namespace,service}
```

These are **simulated assumptions**, not guaranteed out-of-the-box metrics. You need read access to both endpoints, a lab Prometheus where editing `scrape_configs` is permitted, and a source with real recording rules. If unavailable, work through the **read-only and analytical walkthrough** without touching production.

### 16.2. Step 1 — Inspect Existing Application Data

On App Prometheus before adding federation:

```promql
http_requests_total{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

And:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

Verify:

- Do series exist?
- Are `service`/`cluster`/`namespace` identity labels really present?
- Is the request metric a counter with at least two samples in 5 minutes for `rate()`?
- Is `code` present to distinguish 5xxs?
- Could app and infra use the same `service` name with different meanings?

If identity labels are missing, fix mappings or adjust the lab plan before joining.

### 16.3. Step 2 — Inspect Recording Rules at the Source

On Infra Prometheus:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

```promql
service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Record values, timestamps, and label sets. If the metrics do not exist yet, create the recording rules in an **authorized lab** per section 6 and run `promtool` validation; never treat a hypothetical expression lacking actual series as proof of success.

### 16.4. Step 3 — Check Cardinality and Source Uniqueness

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m{
    cluster="test-east",namespace="checkout"
  }
)
```

Under a **one series per service** contract, expect count = 1. If >1, inspect `replica`, `workload`, and `source` labels; never federate both and sum them. If empty, the source is not ready.

### 16.5. Step 4 — Test `/federate` Read-Only

From a host with network access to the source:

```bash
curl -fsS -G \
  'http://infra-prometheus.monitoring.svc:9090/federate' \
  --data-urlencode 'match[]={__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}' \
  --data-urlencode 'match[]={__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
```

Verify:

- HTTP 2xx response containing both metric names.
- Accurate source labels.
- Reasonable values and timestamps.
- No metrics outside the selected `cluster/namespace/service`.
- Response size and series count within budget.

If network access is unavailable, never open Prometheus ports to the Internet just to finish the lab.

### 16.6. Step 5 — Add the Federation Scrape Job in the Lab

Add to the **modifiable** App Prometheus config:

```yaml
scrape_configs:
  - job_name: federation-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",cluster="test-east",namespace="checkout",service="checkout-api"}'
        - '{__name__="service:memory_working_set_bytes",cluster="test-east",namespace="checkout",service="checkout-api"}'
    static_configs:
      - targets: ['infra-prometheus.monitoring.svc:9090']
    sample_limit: 10000
```

If the lab requires TLS/auth, add valid settings per lab network policy. Do not overwrite existing `scrape_configs` with this snippet and drop other active jobs.

### 16.7. Step 6 — Validate and Load Config in the Lab

Where the staging/lab config file resides:

```bash
promtool check config prometheus.yml
```

Then have the owner trigger the environment's **proper reload/restart workflow**. Changing CLI flags, opening lifecycle APIs, or running multiple Prometheus processes against one data path are out of scope. Save the prior config version for rollback.

### 16.8. Step 7 — Read Back Target and Scrape Metrics on App Prometheus

```promql
up{job="federation-infra-checkout"}
```

```promql
scrape_samples_scraped{job="federation-infra-checkout"}
```

```promql
scrape_duration_seconds{job="federation-infra-checkout"}
```

**Expected:** `up=1`, non-zero expected sample count, and scrape duration well below timeout with comfortable headroom. If `scrape_samples_scraped=0`, do not mark PASS just because target is UP.

### 16.9. Step 8 — Compare Labels and Timestamps Between Source and Destination

Run the identical selector on both Prometheus servers:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Verify:

- `cluster/namespace/service` are intact.
- `job/instance` adhere to source contract and `honor_labels`.
- Exactly one copy exists (not multiple).
- Destination sample timestamps differ within expected federation cadence budgets.
- No duplicate/out-of-order errors appear in target logs.

**Do not expect source and destination timestamps to match to the millisecond without accounting for `honor_timestamps` and rule cadence.**

### 16.10. Step 9 — Place Three Panels on a Dashboard

Create three panels against the **same App Prometheus data source**:

**Checkout QPS:**

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

**Checkout CPU:**

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

**Checkout Memory:**

```promql
service:memory_working_set_bytes{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

View them over the same time window with explicit units. If CPU rises alongside QPS, record it as an **observed correlation**, never jumping straight to “CPU caused 5xx.”

### 16.11. Step 10 — Verify Safe Join Keys

To test CPU per request when traffic is positive, run the expression from section 7.6. First verify:

```promql
count by (cluster, namespace, service) (
  service:cpu_usage_cores:rate5m
)
```

and:

```promql
count by (cluster, namespace, service) (
  http_requests_total{service="checkout-api"}
)
```

Raw counters can have many series per service, so **compute `rate()` and aggregate** before dividing. Aim for a 1:1 operation at the service level, not joining containers directly to HTTP routes.

### 16.12. Step 11 — Test Missing-Context Scenario (Lab Only)

If the lab allows controlled source edits, pause emitting **only the test recording rule** or block the federation scrape in isolation, and record:

- How does `up` change?
- After how long does the CPU series turn stale?
- Does the dashboard show missing/no-data rather than fake 0?
- Does the application 5xx alert still fire independently?
- Does the federation failure/missing alert detect the outage?

If you lack permission to disrupt the lab, walk through a **recorded lab incident** or theoretical trace and mark the scenario **NOT TESTED**—never touch production.

### 16.13. Step 12 — Budget Audit and Summary

Record before/after metrics:

| Indicator | Before federation | After federation | Conclusion |
| --- | --- | --- | --- |
| Source recording metric | Yes/No | Yes/No | Source ready? |
| Federation target `up` | N/A | 0/1 | Scrape healthy? |
| Scraped samples | N/A | Measured | Within budget? |
| CPU context series on App | No | Yes/No | Enriched properly? |
| Label identity | App only | Compare source/dest | Any collisions? |
| Freshness age | N/A | Measured seconds | Meets SLO? |
| Destination TSDB head series | Baseline | Measured | Cardinality delta? |
| QPS/CPU panels | QPS only | Both | Correct scope? |
| Independent app error alert | Verified | Verified | Free of infra dependency? |
| Source CPU/RAM load | Baseline | Measured | Acceptable overhead? |

**Lab completion criteria:** accurate federation selector; destination ingests at least one real source context metric; accurate labels and copy counts; PromQL queries QPS + CPU together; losing the source is never mistaken for CPU=0 or suppresses app alerts; budgets and freshness are measured. Never fill fabricated numbers into “Measured” columns and claim success.

## 17. Extended Case Study: Checkout Needs Context from Payments

Cross-service federation is not limited to app ↔ cluster monitoring. It can also bring in **context from a dependent service**, such as Checkout calling Payments for payment authorization. This requires strict discipline around **metric ownership, caller partitioning, and cross-team data-exposure policies**.

### 17.1. Independent Systems

```text
Checkout Prometheus:
  - http_requests_total{service="checkout-api",code=...}
  - checkout_payment_calls_total{dependency="payments",result=...}

Payments Prometheus:
  - payment_authorizations_total{consumer_service="checkout-api",result=...}
  - payment authorization latency histogram

Infra Prometheus:
  - service:cpu_usage_cores:rate5m{service="checkout-api"}
```

**Data prerequisite:** Payments reliably instruments `consumer_service` at its gateway/application and exposes only needed aggregates. Never infer a caller label from logs or IPs and treat it as verified identity. If Payments lacks per-consumer metrics, federation **cannot manufacture caller attribution**.

### 17.2. Cross-Team Metric Ownership Rules

The Payments team owns a recording rule:

```yaml
groups:
  - name: payments-consumer-context
    interval: 30s
    rules:
      - record: payments:auth_failures:rate5m
        expr: |
          sum by (cluster, environment, consumer_service) (
            rate(payment_authorizations_total{
              result="error"
            }[5m])
          )
```

Appropriate only if:

- `payment_authorizations_total` is a **counter** with verified `result` and `consumer_service` labels.
- `cluster/environment` exist at the source.
- `consumer_service` accurately identifies Checkout without mixing other tenants.
- The Payments team approves exposing this aggregated metric per policy.

Checkout only needs to federate:

```yaml
- job_name: federation-payments-context
  metrics_path: /federate
  honor_labels: true
  scrape_interval: 30s
  params:
    'match[]':
      - '{__name__="payments:auth_failures:rate5m",cluster="test-east",environment="staging",consumer_service="checkout-api"}'
  static_configs:
    - targets: ['payments-prometheus.payments.svc:9090']
```

**Do not federate all Payments metrics or customer IDs** just to track checkout payment failures. A consumer-aggregated series supplies sufficient context while minimizing sensitive exposure.

### 17.3. Dashboard Combining Three Context Sources

On Checkout Prometheus once data arrives:

**Checkout Application Signal:**

```promql
sum(
  rate(http_requests_total{
    service="checkout-api",code=~"5.."
  }[5m])
)
```

**Payments Error Signal for Checkout:**

```promql
payments:auth_failures:rate5m{
  cluster="test-east",environment="staging",
  consumer_service="checkout-api"
}
```

**Checkout CPU from Infra:**

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Three panels let engineers compare **related signals** without forcing a vector join. Because Payments uses `consumer_service` rather than `service`, do not join directly `on(service)` unless labels are explicitly standardized with shared semantics. Placing panels side by side with drill-down links is often **safer** than forcing a brittle join.

### 17.4. Simulated Incident Timeline

| Time | Checkout 5xx/s | Payments auth failures/s for Checkout | Checkout CPU | Notes |
| --- | ---: | ---: | ---: | --- |
| 11:00 | 0.5 | 0.2 | 1.1 cores | Normal |
| 11:05 | 0.8 | 0.3 | 1.2 cores | Normal |
| 11:10 | 32 | 30 | 1.3 cores | Possible Payments dependency error |
| 11:15 | 25 | 24 | 1.2 cores | Errors persist; CPU barely changed |
| 11:20 | 1.0 | 0.8 | 1.1 cores | Both signals recover together |

These are **simulated numbers**. A plausible hypothesis is that Payments errors triggered Checkout 5xxs, yet you still need logs, traces, and request IDs **stored in their proper systems** to prove causality and inspect timeouts/retries. Prometheus does not replace distributed tracing.

### 17.5. Why Not Let Payments Federate Checkout Back?

If every team federates metrics from every dependency and feeds them back around, you risk data loops: Checkout → Payments → Checkout. Maintain **clear directional data ownership**:

- Payments **owns** payment authorization metrics and aggregated recording rules.
- Checkout **consumes** only the Checkout-scoped subset.
- Infra **owns** CPU/pod resource metrics.
- No team blindly federates raw metrics from all other teams.
- For organization-wide aggregation, design a governed central metrics system or query layer rather than a cyclic mesh.

### 17.6. Questions to Verify Before Adopting

1. Do Payments errors truly indicate **failures inside Payments** or bad requests sent by Checkout?
2. Can `consumer_service` be spoofed? Is any authorization tied to it?
3. Does the recording rule cleanly separate `cluster`/`environment`?
4. How far apart are scrape and rule cadences across the two Prometheus servers?
5. Could another client change `match[]` to read other consumers' metrics?
6. If Payments Prometheus disconnects, does Checkout's 5xx alert keep firing?
7. Do federated metrics copied to Checkout follow separate retention and deletion policies?

This case study shows: **federation enriches context when ownership and metric contracts are clear**, not by cramming everything into one expression.

## 18. Applied Exercises with Answers

### Exercise 1 — Scrape Direction in Cross-Service Federation

App Prometheus needs aggregated CPU metrics from Infra Prometheus. Which server configures `scrape_configs` targeting `/federate`?

**Answer:** **App Prometheus (destination)** configures a scrape job targeting Infra Prometheus—e.g., `metrics_path: /federate`, `targets: [infra-prometheus:9090]`. App Prometheus **sends GET** and ingests the HTTP response. Infra Prometheus does not push data under federation.

### Exercise 2 — How Does It Differ from Hierarchical Federation?

The platform team rolls up service-level QPS from 50 clusters to a global Prometheus. The Checkout team pulls Checkout's CPU/memory from infrastructure Prometheus.

**Answer:** The first is **hierarchical federation** (many lower-tier sources rolling up to an aggregation tier). The second is **cross-service federation** (bringing relevant metrics from another service/domain into Checkout's Prometheus).

### Exercise 3 — Can `match[]` Use `sum(rate(...))`?

Someone writes:

```yaml
params:
  'match[]':
    - 'sum by (service) (rate(http_requests_total[5m]))'
```

**Answer:** **No.** `match[]` requires an instant vector selector, not an aggregated PromQL expression. Define a **recording rule** on the source and federate by selecting the recorded metric name.

### Exercise 4 — What Operator Combines Multiple `match[]` Parameters?

Two `match[]` parameters select CPU and memory metrics respectively.

**Answer:** The endpoint selects the **union** of both matching series sets. It does not require a single series to be named both CPU and memory.

### Exercise 5 — Does Federation Copy 90 Days of History?

Infra Prometheus holds 90 days of CPU history. App enables federation today.

**Answer:** **It does not backfill 90 days.** `/federate` serves selected current series. App Prometheus starts ingesting samples from new scrapes onward; historical data remains at the source per source retention.

### Exercise 6 — Why Is `honor_labels: true` Needed?

Source has `job="kubelet"`, while the federation job uses `job_name="federation-infra"`.

**Answer:** On collision, `honor_labels: true` preserves the source label. When false, the source label gets moved to `exported_job`, and `job` takes the scrape target's job name, breaking filters in dashboards and rules.

### Exercise 7 — App and Infra Both Have `instance`; Can You Join on It?

App `instance="checkout-a:8080"`; infra `instance="node-a:10250"`.

**Answer:** **Do not use `on(instance)`** when they denote two distinct target types. Map pod → service and standardize `cluster/namespace/service`, or simply place charts side by side.

### Exercise 8 — Where Does `service` Come From?

`container_cpu_usage_seconds_total` has only `namespace,pod,container`, while kube-state-metrics exports `kube_pod_labels{label_app="checkout-api"}`.

**Answer:** Enrich per-pod CPU with metadata via vector matching on `cluster,namespace,pod`, use `label_replace()` to turn `label_app` into `service`, then `sum by(cluster,namespace,service)`. Configure label allowlists and verify metadata uniqueness; federation does not perform this mapping.

### Exercise 9 — Why Does a Join Throw Many-to-Many?

After HA scraping of kube-state-metrics, a pod has two metadata series sharing the same join key.

**Answer:** `group_left` requires the “one” side to have **at most one** series per join key. Fix duplicate sources, `replica` labels, or pre-aggregate sensibly to guarantee uniqueness; never add `group_left` arbitrarily to suppress errors.

### Exercise 10 — What Unit Does CPU Cores Come From?

A recording rule runs:

```promql
rate(container_cpu_usage_seconds_total[5m])
```

**Answer:** It yields **CPU-seconds/second**, roughly equivalent to average CPU cores over 5 minutes. Never call `rate()` again on a recording rule already storing a rate.

### Exercise 11 — What Unit Is CPU/QPS?

The recorded CPU metric reports 3 cores while the app serves 600 req/s.

**Answer:** `3 CPU-seconds/second ÷ 600 requests/second ≈ 0.005 CPU-seconds/request`, or roughly **5 ms of CPU time per request** on average. It is not request latency or isolated per-request CPU if sidecars or background jobs also consume CPU.

### Exercise 12 — Why Did CPU Double?

Two Infra HA replicas both emit `2.5 cores`, and App federates both. Aggregating sums to `5 cores`.

**Answer:** Likely **HA duplicate measurements**. Use one canonical source or a supported query/dedup strategy, and inspect labels. Never hardcode `/2`, since one replica going down will undercount.

### Exercise 13 — Does `sample_limit` Keep the First 10,000 Series?

A federation response has 20,000 samples while the scrape job sets `sample_limit: 10000`.

**Answer:** **No.** In Prometheus, exceeding `sample_limit` after metric relabeling fails **the entire scrape**. Narrow `match[]`, pre-aggregate, or raise the budget intentionally—never treat it as pagination or truncation.

### Exercise 14 — `up=1` Yet Context Metric Is Empty

Federation target reports `up=1` and `scrape_samples_scraped=0`.

**Answer:** The HTTP scrape succeeded, yet zero samples matched. Check source recording rules, `match[]`, labels, staleness, and the raw `/federate` response. `up=1` **does not prove required metrics exist**.

### Exercise 15 — What Does `time()-timestamp()` Measure?

A service context metric reports a sample age of 110 seconds.

**Answer:** It measures the **age of the sample selected by PromQL's instant selector**, not pure federation network latency. Compare scrape intervals, rule cadences, source metrics, caching, and timestamp semantics to interpret it.

### Exercise 16 — Difference Between Missing CPU and CPU=0?

When the source disconnects, a dashboard substitutes 0 cores for Checkout.

**Answer:** **Wrong interpretation.** “No series” can mean target DOWN, bad selector, or stale data; CPU=0 is an actual measured zero. Display no-data/unknown and alert on federation failures separately.

### Exercise 17 — Should a 5xx Alert Require `CPU > 2 cores`?

An application alert writes `error_ratio > 5% and on(...) cpu > 2`.

**Answer:** Never make it a **mandatory gate for a P0 alert**, because losing the federated CPU series leaves the entire expression empty and silences 5xx paging. Keep the application alert independent; treat CPU context as diagnostic info or a secondary alert.

### Exercise 18 — Do Two Grafana Data Sources Replace Federation Completely?

Grafana graphs App QPS and Infra CPU in two panels from two separate Prometheus servers.

**Answer:** For **visual side-by-side comparison**, it can be enough without copying series. However, a **single PromQL vector-matching expression** running on App Prometheus cannot directly read metrics from a second Prometheus without federation or an integrated query layer; Grafana transformations are not a distributed PromQL engine.

### Exercise 19 — Cross-Service Federation or Remote Write for Long-Term Retention?

An organization needs to retain all metrics from 100 clusters for 365 days.

**Answer:** Federation is not a backup or long-term archive by default. Evaluate **remote write to a long-term backend** or a dedicated storage/query architecture. If only a few current service-level aggregates are needed, federation works without re-ingesting every metric.

### Exercise 20 — Does `match[]` Restrict Data Access?

App's config matches only Checkout, yet another client can call `/federate` on the same source endpoint with a broad selector.

**Answer:** `match[]` in client config is a **client-side filter**, not an authorization policy. Enforce network policies, TLS/auth, tenant isolation, or a restrictive query gateway. Never leave a federation endpoint public assuming clients will stick to “polite” selectors.

### Exercise 21 — Checkout Needs Context from Payments

Payments has `payment_authorizations_total{consumer_service="checkout-api",result="error"}`. How can context be shared without pulling the whole Payments TSDB?

**Answer:** The Payments team publishes a recording rule for error rate by `consumer_service`, and Checkout federates **only** the recorded series scoped to Checkout. Enforce read permissions and reliable caller identity without exposing user labels or other tenants.

### Exercise 22 — Can Checkout and Payments Join Immediately `on(service)`?

Checkout metrics use `service="checkout-api"`, while Payments uses `consumer_service="checkout-api"`.

**Answer:** **Not directly**, because the label names differ and namespaces may differ. Place panels side by side; if joining is required, normalize labels with shared semantics while keeping cluster/tenant/consumer identities intact. Never drop all join keys just to force a match.

### Exercise 23 — Do Native Histograms Pass Through Text Federation?

Source Prometheus has native histograms, while destination scrapes text exposition only.

**Answer:** Not guaranteed. Current Prometheus docs require `scrape_native_histograms: true` and compatible Protobuf content negotiation to federate native histograms. Verify versions, sample types, and destination queries rather than assuming classic `_bucket` behavior applies.

### Exercise 24 — Federating 500 Series Every 30 Seconds

Suppose each federation scrape returns 500 series with one current sample every 30s.

**Answer:**

```text
500 / 30 ≈ 16.7 samples/second
```

This estimates ingestion rate **at the destination** for that subset, not wire bytes; the source also pays query/serialization cost, and histograms/labels carry extra overhead.

### Exercise 25 — Impact of Renaming `cluster`

A team renames `cluster="prod-east"` to `cluster="production-east"` inside source recording rules.

**Answer:** The destination sees **new series identities**; dashboards and rules filtering on the old name stop matching, splitting history at the cutover point. Plan a label migration, test source/destination, and update consumers deliberately. Never merge two clusters carelessly to mask errors.

### Exercise 26 — Federation Loop Between Checkout and Payments

Checkout federates Payments, Payments federates all Checkout metrics, and Global federates both. Greatest risk?

**Answer:** Unclear canonical ownership, duplicate copies, exploding cardinality, drifted timestamps/labels, cyclic dependencies, and confusing alerts. Enforce a strict DAG with clear lineage, scoped consumer subsets, and a central query layer if needs outgrow cross-service federation.

### Exercise 27 — Computing HTTP Error Ratio with Zero Traffic

A panel computes `rate(5xx)/rate(all)`, and during idle periods the denominator is 0.

**Answer:** Never treat 0/0 as 0% errors. Handle no-traffic states explicitly with sample floors and SLO policies. Adding CPU context does not change HTTP ratio math.

### Exercise 28 — Does CPU Rising with 5xx Prove Root Cause?

In the case study, CPU and HTTP 5xx both jumped at 10:10.

**Answer:** **Not sufficient to prove causality.** Inspect CPU saturation/throttling, dependencies, logs, traces, deployment events, and retry behavior. Federation brings signals into one observation window; it does not replace distributed tracing.

## 19. Production Checklist for Cross-Service Federation

| Check | Acceptance criterion |
| --- | --- |
| Clear context goal? | Defined whether CPU, memory, restarts, dependency errors, or other signals are needed |
| Right architecture chosen? | Federation fits better than remote write / query layer / multiple Grafana data sources |
| Clear source ownership? | Platform/Payments team owns recording rules and metric contract |
| Clear pull direction? | Destination scrapes source `/federate`; not confused with remote write |
| Only needed subset selected? | `match[]` specifies metric name + `cluster`/`namespace`/`service`/`consumer` |
| Valid `match[]`? | Every entry is an instant vector selector, no `sum(rate(...))` |
| Multiple selectors understood? | Multiple `match[]` parameters form a union of series |
| Source recording rules exist? | Real samples present, rule evaluations succeeding |
| Stable recording rule names? | Consumers notified before metric/label changes |
| `service` label not assumed? | App/infra metrics have verified service mapping |
| Accurate pod mapping? | `cluster`/`namespace`/`pod` uniqueness, metadata allowlist, and ownership verified |
| Cluster boundaries preserved? | Clusters sharing service names are never merged unintentionally |
| `honor_labels: true`? | Source labels preserved on collision with scrape target labels |
| `job`/`instance` identity compared? | Source exposition and destination series verified |
| External labels cross-checked? | No guessing; actual labels inspected in both places |
| No HA duplicates? | One canonical copy per service per contract; failover tested |
| No blind label drops to hide duplicates? | No `sum(...)/2` or unverified `labeldrop` |
| Reasonable `scrape_interval`? | Aligned with source rule cadence and freshness SLO |
| Valid `scrape_timeout`? | Less than scrape interval with headroom |
| Sensible `sample_limit`? | Within budget; understood that exceeding fails the entire scrape |
| `body_size_limit` if set? | Sized to response and supported by running version |
| Native histograms needed? | `scrape_native_histograms`/Protobuf configured and readback tested if needed |
| Endpoint secured? | Network policy, TLS/auth, and read-only permissions enforced |
| `match[]` not mistaken for ACL? | True source authorization blocks out-of-scope callers |
| Sensitive labels controlled? | No user IDs, emails, tokens, or request IDs in metrics |
| Cardinality bounded? | Compared pre/post scraped samples and TSDB Head series |
| Source cost monitored? | CPU/RAM/source query latency and consumer count tracked |
| App target UP? | `up{job="federation-infra-checkout"}=1` plus actual metric verified |
| Target metric actually present? | Non-empty destination query with expected labels |
| Freshness measured? | Sample timestamps checked against SLO, not just HTTP status |
| No-data distinguished from zero? | Dashboards show missing/unknown on federation errors |
| Counter aggregation valid? | `rate` before `sum`, never `rate` of summed counters |
| Complete join keys? | `cluster,namespace,service` and uniqueness verified |
| P0 alerts independent of context? | App 5xx alerts still fire if infra drops |
| Dedicated missing-federation alert? | Detects scrape failures and stale/absent context |
| No unintended merging of real sources? | Service ownership and metadata reviewed |
| No federation loops? | Acyclic lineage with clear canonical sources |
| Historical behavior understood? | `/federate` never treated as source TSDB backfill/backup |
| Destination retention sized? | Destination TSDB handles storage cost of copied subset |
| Lab tested? | Source/dest samples, labels/timestamps, failover/no-data, and cardinality verified |
| Config validated? | `promtool check config` and Targets readback pass |
| Rollback ready? | Versioned config/rules, owners, and deployment runbook |
| Runbook/tracing linked? | Logs/traces used alongside CPU + 5xx correlations for root cause |

## 20. Summary and Decision Framework

Cross-service federation pulls a **selected set of current series** from a source Prometheus into a destination Prometheus so the destination can query them alongside application metrics in **a single PromQL engine**.

```text
Infra / Payments metrics
        │
        │ scrape → source recording rules
        ▼
Source Prometheus
        │ GET /federate?match[]=... (pulled by destination)
        ▼
Checkout Prometheus
        │
        ├── App QPS / HTTP 5xx
        ├── Federated service CPU / memory
        └── Federated dependency error context
        │
        ▼
PromQL / Grafana / Alerts / Runbooks
```

### 20.1. Five Unbreakable Principles

1. **Federation does not copy the whole TSDB.** `/federate` exposes current values of matched series without historical backfill. `match[]` requires instant vector selectors, and multiple matchers combine via union.
2. **Preserve source identity.** `honor_labels: true` keeps source scrape labels on collision. Correlating apps with infra requires a `cluster/namespace/service` contract and reliable pod metadata mapping—never join `on(instance)` when meanings differ.
3. **Aggregate at the source and pull only needed context.** Recording rules reduce cardinality and transfer volume, though evaluation and ingestion still cost resources. Broad selectors multiply load on both source and destination.
4. **Never equate correlation with causation.** CPU and 5xx rising together points to an investigation thread, not proof of causality. Keep application alerts independent of federation health; an absent series is not 0.
5. **Validate the entire data path.** Verify source rule → raw `/federate` → target scrape → destination TSDB → PromQL/Grafana, alongside freshness, duplicates, security, sample limits, retention, and rollback.

### 20.2. When Should You Use Cross-Service Federation?

Consider it when a service's Prometheus lacks **a few pre-aggregated context metrics** from another system, **ownership and permissions are clear**, near-current cadence suffices, and the series budget is small. When you need **all metrics and long history across clusters**, long-term storage, complex HA query deduplication, or fine-grained multi-tenant access, evaluate a query layer or remote storage instead of building overlapping federation meshes.

Good design does not ask “how many metrics can we federate?” It asks **“which metrics must we add to answer an important operational question while preserving identity, accuracy, and alert reliability?”**

### Official References

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): hierarchical and cross-service federation, `/federate`, `match[]`, `honor_labels`, and native histograms.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `params`, `honor_labels`, `honor_timestamps`, `external_labels`, `sample_limit`, `body_size_limit`, and metric relabeling.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, matchers, lookback/staleness, timestamps.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on(...)`, `ignoring(...)`, `group_left`, aggregation, and many-to-one matching.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `label_replace`, `timestamp`, `time`, and counter/reset handling.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): organizing recording rule groups and effective pre-aggregation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for` and alert expression semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/query_range`, `/targets`, and verifying live data.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config` and validating configs/rules.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): scrape protocols and histogram types in federation.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): securing Prometheus endpoints and metric data.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): contrasting federation (pull selected current series) with remote write (push samples from WAL).
- [Kubernetes — kube-state-metrics project](https://github.com/kubernetes/kube-state-metrics): pod/namespace metadata labels and allowlist options by version.
