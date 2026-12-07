# Data Flow from Applications to the Scraper, TSDB, and Query Engine

## 1. Architecture Overview

Prometheus is a **time series**-based monitoring system. On each collection, Prometheus retrieves measurement samples consisting of **a metric name, a set of labels, a value, and a timestamp**. Samples are stored in a time series database (TSDB), after which they can be queried using PromQL, displayed on Grafana, or used to evaluate alerts.

In the common architecture, applications expose metrics over an HTTP `/metrics` endpoint. **Prometheus actively calls the endpoint periodically** (the *pull* model); the application does not need to open a connection to push individual measurements to Prometheus. If a service does not support the Prometheus format, an **exporter** can translate metrics from that system into a compatible endpoint.

```mermaid
flowchart LR
    A["Application<br/>Instrumentation"] --> B["/metrics endpoint<br/>or exporter"]
    D["Service discovery<br/>and target config"] --> E["Target relabeling"]
    E --> F["Periodic scrape"]
    B --> F
    F --> G["Metric relabeling"]
    G --> H["Prometheus TSDB<br/>Head, WAL, blocks"]
    H --> I["PromQL / HTTP API"]
    I --> J["Grafana / Dashboard"]
    H --> K["Recording & alerting rules"]
    K -->|Recording: write new series| H
    K -->|Alert: send notification| L["Alertmanager"]
    H -.->|Remote write: optional| M["Remote storage"]
```

The diagram has **two input branches** for a scrape: the left branch generates metrics in the application; the discovery branch determines **which address** Prometheus needs to call and attaches **identifying labels** to the target. Only when the two branches meet does a concrete scrape occur.

| Component | Receives Input | Role and Output |
| --- | --- | --- |
| Instrumentation / exporter | Events and state from the application or system | Updates counters, gauges, histograms; exposes samples via `/metrics` |
| Service discovery | Static targets, Kubernetes, cloud, file discovery… | Produces a list of scrapeable endpoints with metadata |
| Target relabeling | Target address and metadata | Keeps/drops targets, transforms labels before connecting |
| Scrape manager | Targets after relabeling | Sends periodic HTTP requests, parses results, generates scrape health metrics |
| Metric relabeling | Newly scraped series | Filters/relabels samples **before writing to TSDB** |
| TSDB | Processed samples | Writes, indexes, stores over time, serves queries |
| Query engine and rule evaluator | Series in TSDB | Executes PromQL for API, dashboards, recording rules, and alerting rules |

## 2. From Application Behavior to the `/metrics` Endpoint

Consider an API receiving HTTP requests. Instrumentation code increments `http_requests_total` after each request; the response time tracker can be a histogram `http_request_duration_seconds`. When Prometheus calls `/metrics`, the application outputs the **current values** of the collectors, not a list of individual requests.

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/:id",status="200"} 1248
http_requests_total{method="POST",route="/orders",status="500"} 7

# HELP active_requests Number of requests currently being processed.
# TYPE active_requests gauge
active_requests{route="/orders/:id"} 3
```

Three points to distinguish:

- **Metric name** represents the quantity being measured (for example `http_requests_total`); **labels** partition that quantity into independent time series. In the example, each combination of `method`, `route`, `status` creates a distinct series.
- **Counters** generally increase monotonically over a process's lifetime and can reset to 0 when the process restarts; rate queries must handle resets using `rate()` or `increase()`. **Gauges** can go up or down depending on state. Histograms have `_bucket`, `_sum`, `_count` series to support distribution analysis.
- The endpoint returns the exposition format. Normally Prometheus assigns the scrape timestamp to samples; you should not attach explicit timestamps to individual samples unless there is a special requirement. The endpoint is only a place to read metric state, not a place to store TSDB history.

For software that cannot be instrumented directly (Linux hosts, databases, network devices), you can use `node_exporter`, a database exporter, or the corresponding exporter. The exporter reads from the underlying data source and exposes `/metrics` for Prometheus to scrape.

## 3. Target Discovery and Relabeling Decide *Where to Scrape*

Prometheus organizes endpoints into **scrape targets**. A target has a connection address (usually `host:port`), path, scheme, and labels. The target list can be declared statically or updated dynamically from Kubernetes, cloud APIs, Consul, file discovery…

During the **service discovery** phase, Prometheus gathers a list of addresses and metadata. **`relabel_configs`** runs *before sending the HTTP request*, allowing you to select targets, rewrite addresses, change paths/ports, or standardize identifying labels. Internal labels prefixed with `__` mainly serve configuration in this phase; most are not stored as metric labels.

Prometheus commonly attaches two basic labels:

- `job`: a group of targets sharing a scrape configuration, such as `api`.
- `instance`: the identifier of a target, by default derived from the address after relabeling if not explicitly set.

Minimal configuration example with two API instances:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
        labels:
          environment: production
```

With this configuration, Prometheus attempts to scrape each instance approximately every 15 seconds. Series exposed by the application are further distinguished by `job="api"`, `instance="api-1:8080"` or `instance="api-2:8080"`, and `environment="production"`. Target labels help queries aggregate or filter by metric source.

**The two types of relabeling do not sit at the same position in the pipeline:**

| Configuration | Execution Time | Typical Effect |
| --- | --- | --- |
| `relabel_configs` | After discovery, **before scrape** | Drop entire targets, rewrite endpoints, map metadata to labels |
| `metric_relabel_configs` | **After scrape**, before TSDB | Drop a metric/series, modify or remove labels on scraped samples |

For example, `metric_relabel_configs` can drop debug metrics exposed by the API:

```yaml
# Placed inside scrape_configs of the corresponding job
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

This configuration **does not reduce the number of bytes the API returns in the HTTP response**; Prometheus still downloads and parses the response before dropping samples prior to storage. To reduce scrape traffic and application-side load, you need to control metrics at the source or change the target list itself. Prometheus self-generated metrics such as `up` are not subject to `metric_relabel_configs` filtering.

## 4. How Does a Scrape Cycle Happen?

Each target is scheduled by Prometheus according to `scrape_interval`; a collection cycle proceeds in sequence:

1. Resolve the URL, labels, timeout, and parameters of the target after target relabeling.
2. Send an HTTP request to the endpoint; receive the exposition payload from the application/exporter.
3. Parse metric names, labels, values, and related information. If a request error, timeout, or invalid data causes the scrape to fail, Prometheus records the failure status.
4. Combine target labels with metric labels, and apply `metric_relabel_configs` to the collected samples.
5. Ingest valid samples into the TSDB with timestamps so queries and rules can see them.

Prometheus generates `up{job="api",instance="..."}` with a value of **1 when the scrape succeeds and 0 when it fails**. This is a metric about **collectability**, not proof that the API processes business logic successfully. `scrape_duration_seconds` reflects the scrape duration and `scrape_samples_scraped` indicates the number of samples seen from the endpoint before metric relabeling.

For example, if the API is still serving requests but the network from Prometheus to `/metrics` is blocked: `up=0` even though the application may be running. Conversely, `up=1` while the HTTP 500 rate spikes: the metrics endpoint is working, but business logic is failing.

### Labels and Time Make a Series

Prometheus distinguishes series based on **metric name + full label set**. Two samples with the same label combination but different timestamps are two points on the *same series*. When an instance restarts, a counter can drop abruptly; `rate()` is designed to handle drops caused by resets within the evaluation window.

If a target stops being scraped, no new business data points are written for that target; instant queries after a period of time may no longer return the old series due to staleness/lookback mechanisms. Therefore, **missing data** is different from **a value of 0**. Dashboards and alerts must account for this.

## 5. How Data Enters TSDB and Gets Queried

Prometheus TSDB runs inside the Prometheus server. Upon receiving samples, new data is maintained in the **head block** and written to the **write-ahead log (WAL)** to support crash recovery. Data is organized into chunks and compacted into persistent blocks on disk; an initial block typically spans about **2 hours**, after which it can be compacted into larger blocks. The index helps locate series by metric name and labels, while chunks allow reading values over time ranges.

```mermaid
flowchart LR
    A["Scraped samples"] --> B["TSDB head<br/>series + chunks"]
    A --> C["WAL<br/>crash recovery"]
    B --> D["Persisted blocks<br/>chunks + index"]
    D --> E["Compaction<br/>and retention"]
    B --> F["PromQL engine"]
    D --> F
```

**Retention** determines how long or how much local data is kept. TSDB is optimized for time series data, yet every new series consumes RAM, index, and disk; the number of active series depends heavily on label **cardinality**. `remote_write` can forward samples to external storage systems for long-term or centralized storage; this is an additional branch and does not eliminate the role of the local TSDB in the normal scrape flow.

**PromQL** directly queries the series readable by Prometheus. An *instant query* evaluates an expression at a single point in time; a *range query* evaluates repeatedly across multiple timestamps to draw graphs. Expressions commonly apply label filters, calculate rates, compute ratios, and aggregate across multiple instances.

```promql
# One up series per instance
up{job="api"}

# Request rate/second across the entire API job, aggregated over all instances
sum(rate(http_requests_total{job="api"}[5m]))

# 5xx error ratio over 5 minutes, by route
sum by (route) (rate(http_requests_total{job="api",status=~"5.."}[5m]))
/
sum by (route) (rate(http_requests_total{job="api"}[5m]))
```

In the expression above, `rate(...[5m])` uses **samples within the 5-minute window**, not a simple difference of two displayed values; `sum` aggregates across instances. The window must be long enough relative to `scrape_interval` to contain enough points and avoid jittery graphs. Division without a valid denominator can produce missing data or non-finite values; real-world dashboards/rules need to check traffic volume as well.

Grafana uses **Prometheus as a data source** and calls the HTTP API to run PromQL, then turns results into charts/tables. Grafana does not need direct access to TSDB files. A dashboard can refresh continuously, yet freshness is still bounded by scrape timestamps, refresh interval, and query evaluation latency.

## 6. Where Do Recording Rules and Alerting Rules Sit?

Prometheus evaluates rules according to `evaluation_interval` or each rule group's interval. Both rule types **read data from TSDB using PromQL**, but their outputs differ:

- **Recording rules** store expression results as **new series** in TSDB (for example `job:http_requests:rate5m`). This lets dashboards or other rules reuse precomputed results instead of rerunning heavy aggregations.
- **Alerting rules** evaluate conditions (such as a target being unreachable continuously for 5 minutes), track sustained duration via `for`, and generate alert states. When Alertmanager is configured, Prometheus sends alerts there for grouping, deduplication, routing, and notification.

```yaml
groups:
  - name: api-observability
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))

      - alert: ApiMetricsTargetDown
        expr: up{job="api"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Unable to scrape metrics from {{ $labels.instance }}"
```

The snippet above is the **content of a rules file**; to take effect, Prometheus must reference the file via `rule_files`, and to send notifications, an Alertmanager connection must be configured. Recording/alerting rules do not run inside the application and are not part of the `/metrics` endpoint.

## 7. Tracing a Request Through the Pipeline

Suppose there are two API instances, `api-1:8080` and `api-2:8080`, each maintaining its own counters. A successful `GET /orders/42` request on instance 1 produces the following flow:

1. The application increments the counter for `method="GET"`, `route="/orders/:id"`, `status="200"` on instance 1.
2. On the next scrape, Prometheus calls `http://api-1:8080/metrics`; the API outputs the new counter value.
3. The target of job `api` has already been labeled `instance="api-1:8080"`, `environment="production"`. After metric relabeling, Prometheus writes the new counter sample into TSDB head/WAL.
4. When Grafana runs `sum(rate(http_requests_total{job="api"}[5m]))`, the query engine fetches samples within the corresponding window from head or blocks, computes the rate per series individually, and then sums results across both instances.
5. A recording rule using a similar expression can write an aggregated series back to TSDB; an alerting rule can use the same data source to detect anomalies.

**Key takeaway:** each API instance holds **local counters**, Prometheus takes periodic snapshots, TSDB preserves history, and **PromQL creates the aggregated view**. If an instance's counter increases from 100 to 160 between scrapes, Prometheus only sees the snapshots at scrape times; the system does not hold a separate record for each individual request.

## 8. Observing and Troubleshooting Stage by Stage

| Symptom | Which Stage to Check | Remediation Direction |
| --- | --- | --- |
| Target does not appear on Targets page | Service discovery / `relabel_configs` | Check service list, selectors, relabels accidentally dropping targets |
| Target is present but `up=0` | Connection and scrape | Check `/metrics` URL, DNS, network, HTTP status, TLS, timeout, endpoint |
| `up=1` but metrics are missing | Instrumentation and `metric_relabel_configs` | Check metrics at endpoint, series creation conditions, drop rules |
| Series have too many labels or too many series | Metric source / labels after relabeling | Avoid `user_id`, `request_id`, dynamic URLs; use templated routes, cap cardinality |
| Dashboard is blank or data is gappy | TSDB / PromQL / timing | Check `job`, `instance` filters, query range, scrape interval, staleness, retention |
| Slow scrapes or overload | Scrape manager / target / TSDB | Measure `scrape_duration_seconds`, samples/target, endpoint response time, resource load |
| Alerts fail to send notifications | Rule evaluation / Alertmanager | Check firing rules, Alertmanager connection, routes, silences |

You can start investigating via Prometheus **Status → Targets** and **Status → Service Discovery** pages, then test `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, and business metric queries in the Prometheus UI. If a label holds high-variance values, each label combination can spawn a new series per request; adding more instances or shortening `scrape_interval` further increases the volume of samples written. Choosing a stable label set is an architectural decision that must be made from instrumentation onward.

## 9. Principles to Remember

1. **Applications/exporters expose current values**; Prometheus decides targets and sampling times via discovery, relabeling, and scrape schedules.
2. **Target relabeling runs before scrape; metric relabeling runs after scrape, before storage.** Where it applies determines whether you save network costs or TSDB costs.
3. **TSDB stores samples by metric + labels + time**; WAL, head, blocks, index, and retention address storage, retrieval, recovery, and data cleanup needs.
4. **PromQL is the shared query layer** for API, dashboards, recording rules, and alerting rules. Grafana queries Prometheus via API; Alertmanager handles notifications from Prometheus alerts.
5. **`up=1` confirms scrape success**, while business health must be evaluated with dedicated metrics. A missing sample does not mean a value of 0; label design and query windows directly affect accuracy and operational cost.
