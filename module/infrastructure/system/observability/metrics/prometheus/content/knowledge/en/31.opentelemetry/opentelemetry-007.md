# Avoiding duplicate collection when the same measurement travels multiple paths

## 1. Context: one request, counted twice

The `checkout` service already has a counter for HTTP requests. The operations team wants to adopt OpenTelemetry (OTel) to unify traces, metrics, and logs, while the existing platform still runs Prometheus. During the transition, they enable both simultaneously:

- Prometheus directly scrapes `http://checkout:8080/metrics`.
- The OTel Collector also collects the app's metrics and forwards them to **that exact same Prometheus backend** via OTLP or Prometheus Remote Write.

The application actually serves around **100 requests/second**, yet the aggregated dashboard shows nearly **200 requests/second**.

The issue is not necessarily the SDK counting requests twice. Very likely, **the exact same measurement entered the same query domain via two different collection paths**.

```mermaid
flowchart LR
    APP["checkout app<br/>1 logical measurement"]
    P["Prometheus<br/>TSDB"]
    COL["OTel Collector"]
    APP -->|"/metrics direct scrape"| P
    APP -->|"OTLP push or scrape /metrics"| COL
    COL -->|"OTLP HTTP / Remote Write<br/>or /metrics exporter"| P
    P --> G["Grafana<br/>sum(rate(...))"]
```

**Lesson focus:** Distinguish *data passing through multiple components* from *data ingested twice into the same series set*, then design **one authorized ingest path** per measurement and source scope.

This lesson belongs to the **OpenTelemetry** chapter, titled **“Avoiding duplicate collection when the same measurement travels multiple paths”**, of the `OBSERVABILITY_METRICS_PROMETHEUS` module covering Prometheus operations from scrape/discovery/relabeling, metric design, PromQL, and recording/alerting rules to TSDB storage, Grafana, and cardinality optimization. No additional notes apply beyond prime-assigned metadata.

### Learning objectives

After this lesson, learners can:

1. Distinguish *logical event*, *OTel measurement*, *metric data stream*, *Prometheus time series*, and *ingestion path*.
2. Identify four duplication types: **duplicated transport path**, **duplicated instrumentation**, **writer identity collision**, and **two metric representations of the same meaning**.
3. Diagram flows across SDK, `/metrics`, OTel Collector receivers/processors/exporters, Prometheus scrape, OTLP receiver, and Remote Write.
4. Explain why the OTel Metrics Data Model requires a **single logical writer** per metric data stream.
5. Understand when two series with different labels cause **silent double counting**, and when identical labelsets/timestamps trigger **duplicate/out-of-order** errors.
6. Choose the intended data path among three models: **direct Prometheus scrape**, **Collector receives OTLP then exposes `/metrics`**, or **Collector pushes once to backend**.
7. Write minimal OTel Collector/Prometheus configs that avoid simultaneously feeding two paths into the same TSDB.
8. Compare cumulative/delta counters, histograms, resource attributes, and name conversion so differing names are not mistaken for differing data.
9. Use PromQL and internal metrics to verify series count, ingestion lag, duplicates, resets, and performance.
10. Execute a controlled lab that intentionally creates duplication and then **removes one path** for acceptance.
11. Design cutover and rollback without double counting or creating large gaps.
12. Define pipeline ownership boundaries and capture them in an operational checklist and runbook.

## 2. Foundational concepts: what is “the same measurement”?

An HTTP request hitting checkout increments the logical counter `checkout_requests_total` by exactly **one unit**. Yet an application can export that measurement over multiple protocols:

```text
Actual event: one successful HTTP request
     |
     v
Instrument/metric aggregation in-process
     |
     +--> Prometheus text /metrics
     |
     +--> OTLP Sum metric
              |
              v
            Collector
```

### 2.1. Measurement and series are not the same thing

- **Measurement:** an observed event/value, e.g., a request handled in 120ms.
- **Instrument/aggregation:** counter, gauge, histogram summarizing multiple measurements.
- **OTel metric stream:** metric name + Resource identity + Instrumentation Scope + attributes, aggregation temporality, and metric type per OTel model.
- **Prometheus time series:** `__name__` plus all labels after normalization/translation.
- **Ingestion path:** the route from process/exporter to the storage backend.

A single logical measurement can materialize into multiple series: histograms generate buckets, count, and sum; one request affects one or more cumulative `le` buckets depending on histogram type.

**Never conclude data is duplicated just because multiple series exist.** A classic histogram having many `le` buckets is completely normal.

### 2.2. Business duplication vs series duplication

Two series:

```text
checkout_requests_total{service="checkout",job="direct",instance="checkout:8080"}
checkout_requests_total{service="checkout",job="collector",instance="otelcol:8889"}
```

have different labelsets, so Prometheus stores **two independent series**. However, if both represent **the same underlying counter**, `sum(rate(...))` sums the data twice.

Conversely, if two paths write:

```text
checkout_requests_total{service="checkout",instance="checkout:8080"}
checkout_requests_total{service="checkout",instance="checkout:8080"}
```

they share the exact same metric identity; overlapping timestamps or skewed arrivals trigger duplicate/out-of-order sample warnings. That does not mean the backend merges or averages them nicely.

### 2.3. Same name does not mean same measurement

`http_requests_total{job="frontend"}` and `http_requests_total{job="backend"}` can be two counters for two distinct services; neither should be dropped just because their metric names match.

Likewise, never treat `service=checkout,instance=pod-a` and `service=checkout,instance=pod-b` as duplicates: those are **two distinct workloads serving separate requests** that should be summed per scope.

Distinguish **HA replicas scraping one target** from **distinct instances** and **one metric traveling two paths**.

## 3. Data path map when integrating OTel and Prometheus

### 3.1. Path A — Prometheus directly scrapes the application

```mermaid
flowchart LR
    A["App SDK / exporter"] -->|"/metrics"| P["Prometheus scrape engine"]
    P --> T["TSDB"]
```

Prometheus owns pull/scraping, timestamps, `job`/`instance`, target relabeling, and sample ingestion.

### 3.2. Path B — SDK pushes OTLP to Collector, Collector exposes `/metrics`

```mermaid
flowchart LR
    S["OTel SDK"] -->|"OTLP gRPC/HTTP"| C["Collector OTLP receiver<br/>metrics pipeline"]
    C --> E["Collector prometheus exporter<br/>/metrics"]
    E -->|"scrape"| P["Prometheus TSDB"]
```

The Collector `prometheus` exporter serves an HTTP exposition server; **Prometheus still pulls**. Do not simultaneously scrape the app's `/metrics` if it is simply another *representation of the same metrics exported via Collector* heading to the same TSDB.

### 3.3. Path C — Collector pushes into Prometheus OTLP HTTP receiver

```mermaid
flowchart LR
    S["OTel SDK"] -->|"OTLP"| C["Collector OTLP receiver"]
    C -->|"OTLP HTTP"| P["Prometheus<br/>/api/v1/otlp/v1/metrics"]
    P --> T["TSDB"]
```

Prometheus ingests OTLP HTTP when `--web.enable-otlp-receiver` is enabled. This is a **push ingest path**—Prometheus does not need to scrape Collector `/metrics` for the same data.

### 3.4. Path D — Collector `prometheus` receiver scrapes exporter metrics then pushes Remote Write

```mermaid
flowchart LR
    A["Existing /metrics endpoint"] -->|"scrape"| PR["Collector prometheus receiver"]
    PR --> RW["Collector prometheus_remote_write exporter"]
    RW -->|"Remote Write"| B["Prometheus-compatible backend"]
```

This bridges Prometheus exposition to a remote-write backend. If **another Prometheus also directly scrapes that endpoint and remote-writes to B**, duplicates occur in B even though the Collector never received OTLP from the app.

### 3.5. Path E — One source fanning out to two independent backends

```mermaid
flowchart LR
    S["OTel SDK"] --> C["OTel Collector"]
    C --> A["Backend A"]
    C --> B["Backend B"]
```

This **is not automatically an error**. Copying metrics to two separate storage systems for migration/comparison is *intentional fan-out*, provided no downstream loop feeds both copies back into **the same backend or shared query view**.

### 3.6. Summary

| Path | Who collects? | Who stores finally? | When does duplication occur? |
| --- | --- | --- | --- |
| App `/metrics` → Prometheus | Prometheus | Prometheus | Another path sends the same logical data into the same TSDB/query view |
| SDK → Collector → Prom exporter → scrape | SDK/Collector then Prometheus pull | Prometheus | Still scraping the app directly for the same data |
| SDK → Collector → OTLP HTTP receiver | SDK/Collector push | Prometheus | Still scraping the app or collector exposition for it |
| Prom receiver → Collector → Remote Write | Collector pull, exporter push | Remote backend | Backend also receives the same samples from another Prometheus |
| Collector fan-out A/B | One Collector exports | Two independent backends | When A/B are cross-queried together without dedup |
| HA Prometheus A/B → remote backend | Two scrapers | Remote backend | Backend lacks HA dedup or replica labels are wrong |

## 4. Single-writer principle in the OTel Metrics Data Model

The OpenTelemetry Metrics Data Model specifies **one logical writer per metric data stream**. The intent is that at any given time, only one source is responsible for emitting a stream under a given identity.

### 4.1. Single-writer does not mean only one Collector system-wide

An OTel Collector gateway can run multiple replicas to receive OTLP. What matters is that **points of one stream are not processed/written twice by two independent pipelines into the same backend** in ways that corrupt semantics.

When stateful Delta-to-Cumulative conversion is required, multiple Collector replicas inconsistently receiving points of the same stream corrupt accumulators or create gaps/resets. Use routing/sticky assignment/stateful processors intentionally rather than adding replicas hoping for automatic dedup.

### 4.2. Single-writer does not forbid intentional replication

You can forward a metric stream to two independent backends for redundancy or migration. That is valid as long as each backend holds a clean logical copy without uncontrolled overwriting/merging.

**What is wrong** is two writers sharing an identity emitting time-overlapping points into the same logical stream where the receiver lacks an intentional merge mechanism.

### 4.3. “The receiver will auto-dedup” is not a safe design

Specifications offer guidance for receivers handling overlaps, yet **there is no guarantee every Collector, Prometheus, or vendor backend accurately deduplicates business metrics automatically**.

Never rely on HTTP 200/202 or silent exporter logs to conclude deduplication worked.

## 5. Four common categories of duplication

### 5.1. Duplicated ingestion path

```text
App /metrics ---> Prometheus
       |
       +----> Collector prometheus receiver --> OTLP --> Prometheus
```

One underlying counter is ingested twice via two pipelines, becoming either two differently labeled series or one labelset with conflicting samples.

### 5.2. Duplicated instrumentation

```text
One HTTP request
   |
   +--> Micrometer HTTP server timer
   +--> OTel HTTP semantic-convention instrumentation
```

Both libraries measure the exact same request under different metric names/attributes. Prometheus cannot infer they are *semantically equivalent*. A dashboard summing both counter families double-counts even though each family has only one ingestion path.

### 5.3. Duplicated export/pipeline fan-out looping back to the same backend

```text
Collector OTLP receiver
      |
      +--> metrics/main --> exporter prometheus_remote_write/main --> Backend A
      |
      +--> metrics/legacy --> exporter otlphttp/legacy --> Backend A
```

Two exporters use **different protocols** yet target the same logical TSDB. If converted into two series, the backend sees logical duplicates across identities; if identical identities, collisions or out-of-order errors occur. This is broken architecture unless strict filtering ensures **the two pipelines emit disjoint metric sets**.

### 5.4. Duplicated scrape configuration

Two Prometheus jobs in one server, or two HA Prometheus replicas, scrape the same target:

```yaml
scrape_configs:
  - job_name: direct-app
    static_configs:
      - targets: ["checkout:8080"]
  - job_name: duplicate-app
    static_configs:
      - targets: ["checkout:8080"]
```

Two jobs assign two different `job` labels, storing two series from one exporter. Fix this in scrape config/source ownership—not by dividing by 2 in PromQL.

## 6. Why can duplicates be “silent” or trigger TSDB errors?

### 6.1. Two series with different labels: silent double counting

Example:

```text
checkout_requests_total{service="checkout",pipeline="direct"} 1000
checkout_requests_total{service="checkout",pipeline="otel"} 1001
```

Query:

```promql
sum by(service) (
  rate(checkout_requests_total[5m])
)
```

adds both together. When the app serves 10 RPS, the query reports nearly 20 RPS.

### 6.2. Same labelset, different timestamps: invalid interleaving

Two writers emit:

```text
writer A: (10:00:00, 100); (10:00:15, 115)
writer B: (10:00:03, 103); (10:00:18, 117)
```

Into the same TSDB series, the backend ingests in network arrival order rather than strict timestamp order. A late point triggers `out of order`, or interleaves timestamps breaking single-writer continuity.

Even if accepted, the counter sequence can show bogus sawtooth rises/drops from two sources sampling at staggered moments.

### 6.3. Same timestamp, same value creates no useful extra data

If Prometheus receives the exact same sample timestamp and value twice, some implementations ignore the duplicate harmlessly, **not automatically summing them**. Two writers do not double a counter value simply by pushing identical timestamps/values.

If timestamps match while values differ, the receiver raises `duplicate sample for timestamp`/collision errors. Thus seeing PromQL not double **does not prove the ingest path has no duplicates**.

### 6.4. Multiple namespaces, dropped identifying labels cause collisions

If pipelines drop labels differently, for instance:

```text
Source A: requests_total{service="api",pod="api-1",region="east"}
Source B: requests_total{service="api",pod="api-2",region="east"}
```

and Collector/Prometheus relabeling runs `labeldrop: pod`, two independent workloads collapse into one identity `requests_total{service="api",region="east"}`, causing collisions—**not deduplication**.

## 7. Signs in PromQL: doubled numbers

### 7.1. Inspect raw labels first

```promql
checkout_requests_total
```

In Prometheus UI or Grafana Explore, inspect `__name__`, `job`, `instance`, `service_name`, `service_instance_id`, `pipeline`, `cluster`, `pod`, and timestamps.

### 7.2. Count series by source, not just total

```promql
count by(job, instance) (
  checkout_requests_total
)
```

If one logical instance shows up under two distinct jobs, that is a **red flag to investigate**—not conclusive proof yet, since two jobs can measure two different layers.

### 7.3. Compare RPS per source

```promql
sum by(job) (
  rate(checkout_requests_total[5m])
)
```

If two jobs report nearly equal RPS for the same target while request/gateway logs show a single stream, suspect duplicate ingestion.

### 7.4. Total queries masking source labels

```promql
sum without(job, instance, pipeline) (
  rate(checkout_requests_total[5m])
)
```

This **still sums all series**. Dropping labels with `without` does not deduplicate sources.

### 7.5. When metric names differ

```promql
{__name__=~"http_server_.*|http_requests_total|checkout_requests_total"}
```

This is an investigative selector, not a production dashboard query. After OTLP → Prometheus translation, metric names convert dots to underscores and add `_total`/unit suffixes. Never conclude “no duplication” just because two names look different.

## 8. Metric identity across OTel Resource and Prometheus labels

OpenTelemetry carries `Resource` attributes such as:

```text
service.name = checkout
service.namespace = payments
service.instance.id = checkout-7f8c9bd-x2
k8s.namespace.name = payments
k8s.pod.name = checkout-7f8c9bd-x2
k8s.cluster.name = prod-east
```

Prometheus only sees labels after translation, promotion, and target relabeling. With Prometheus's native OTLP receiver, `service.name` and `service.instance.id` populate `job` and `instance`; other resource attributes sit in `target_info` or become promoted labels depending on `otlp` config.

### 8.1. Differences can hide double counting

Direct scrape:

```text
checkout_requests_total{
  job="checkout",
  instance="10.1.0.4:8080",
  namespace="payments"
}
```

OTLP ingestion:

```text
checkout_requests_total{
  job="payments/checkout",
  instance="checkout-7f8c9bd-x2",
  service_name="checkout"
}
```

These are **illustrative translation examples**, not mandatory output across all SDKs/configs. Both describe the same process, yet `job`/`instance` differ. A dashboard summing across both jobs double-counts; a query filtering `job="checkout"` silently misses the OTLP branch.

### 8.2. Resource attributes and `target_info`

Prometheus OTLP receiver creates `target_info` to hold resource metadata referenced by `job`/`instance`. By default, not all resource attributes are copied onto every metric unless `promote_resource_attributes` is configured.

Never rely on `service.instance.id` always appearing as a label of the same name. Check your version, translation strategy, and stored raw series.

### 8.3. Risk of full `resource_to_telemetry_conversion`

Some Collector exporters support converting resource attributes into labels. Copying **every** `resource` attribute onto metrics can:

- Give identical data different labelsets across two exporters.
- Explode cardinality via Pod UIDs, process IDs, or build IDs.
- Break existing queries and drive series churn across rollouts.
- Blur duplicate paths vs genuinely distinct instances.

Only promote attributes required for querying/aggregation under a consistent cross-pipeline label standard.

## 9. Counters, histograms, and temporality make duplicates harder to spot

### 9.1. Cumulative counter

Prometheus counters grow cumulatively and reset on process restart:

```text
T0: 100
T1: 140
T2: 180
```

If **two paths** send the same cumulative counter to a backend under two distinct labelsets, each series yields nearly identical `rate`s. `sum(rate(...))` nearly doubles.

If both paths write to the same labelset at offset timestamps, they cause apparent resets or out-of-order rejections.

### 9.2. Delta counter

OTLP Sum has `AggregationTemporality: DELTA` (increment in one interval) vs `CUMULATIVE` (total since start). Prometheus-compatible exporters/receivers require delta → cumulative conversion for counter semantics; that conversion requires state and accurate start/end timestamps.

**Never** feed a 15-second delta value straight in as a cumulative counter and run `rate()`. Likewise, never ingest the same events through both a delta path and a cumulative path and sum them: both represent one logical measurement.

### 9.3. Delta-to-cumulative needs a single logical writer

If Collectors A and B simultaneously receive delta points for the same stream and accumulate in two separate caches, their cumulative outputs diverge in offsets/resets. Sending both outputs into one backend causes conflicts or double addition. Stateful conversion must enforce stream ownership, sticky routing, or proper backend deduplication.

### 9.4. Classic histogram

A latency histogram emits multiple metric names:

```text
http_request_duration_seconds_bucket{le="0.1",service="checkout"}
http_request_duration_seconds_bucket{le="0.5",service="checkout"}
http_request_duration_seconds_bucket{le="+Inf",service="checkout"}
http_request_duration_seconds_sum{service="checkout"}
http_request_duration_seconds_count{service="checkout"}
```

Those are **valid components** of a single histogram, not duplicate scraping. However, if the same bucket family is scraped directly and pushed via Collector as **two copies**, summing `rate(_bucket)` counts everything twice.

Computing p95 when all buckets scale proportionally often leaves p95 nearly unchanged; **never treat an unchanged p95 as proof there are no duplicates**. Check `_count`/request rate and source identities.

### 9.5. Native histogram and classic histogram coexisting

During migration, an exporter may emit both classic components and a native histogram representation for the same measurement. Those are **two representations** intentionally kept for comparison, not two workloads.

Never sum counts from classic and native representations as if they were two independent event sets. Pick one path/histogram type for SLO queries and verify backend compatibility.

## 10. When is fan-out valid?

The OTel Collector can fan out metrics to multiple exporters. Example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"

exporters:
  otlphttp/primary:
    metrics_endpoint: "https://metrics-primary.example.net/v1/metrics"
  otlphttp/validation:
    metrics_endpoint: "https://metrics-staging.example.net/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/primary, otlphttp/validation]
```

**This is a routing config example**; URLs are illustrative and require proper TLS/auth. When both backends store data **independently**, fan-out for comparison/cutover is valid.

Danger arises when:

- The validation backend remote-writes back to primary.
- Primary scrapes federation from validation.
- Grafana/global query layer reads both primary and validation simultaneously and runs `sum` unaware they are copies.
- Both URLs actually front two ingress gateways to the **same tenant/TSDB**, sending the same data twice.

**What you must control is the final storage/query destination, not merely exporter count in Collector YAML.**

## 11. Safe architectural pattern A: Prometheus direct scrape

If the application already exposes `/metrics` and does not need Collector processing for those app metrics, the simplest setup is **only Prometheus scraping the app**.

```yaml
# prometheus.yml — single job collecting checkout metrics
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-direct
    static_configs:
      - targets: ["checkout.internal:8080"]
        labels:
          service: checkout
```

**Do not simultaneously** configure an OTel Collector `prometheus` receiver to scrape that same endpoint and push it back to the same Prometheus TSDB.

The OTel Collector can still collect traces/logs from the app. “Not using Collector for checkout metrics” **does not** mean abandoning OpenTelemetry altogether.

### 11.1. Who owns what?

- App SDK/exporter: produces one set of metric series.
- Prometheus: scrapes, relabels, attaches target labels, ingests.
- Collector: if not handling those metrics, never sends a copy of checkout metrics to the same backend.
- Grafana: queries one agreed-upon source metric.

### 11.2. Pros and limits

Pros: simple operations, no need to enable OTLP receiver, retains `up` target health and scrape errors. Limits: Collector cannot transform/filter/enrich metrics that bypass it; requires Kubernetes discovery and network reachability from Prometheus to apps.

### 11.3. Do not confuse with Collector self-metrics

The Collector exposes **metrics of the Collector process itself**, such as memory usage, receiver accepted points, and exporter failures. Scraping self-metrics separately does not duplicate checkout application metrics.

Verify *metric identity* and *source* before deleting a useful self-monitoring scrape job.

## 12. Safe architectural pattern B: SDK OTLP → Collector Prometheus exporter → Prometheus scrape

When you want the SDK emitting OTLP and the Collector handling conversion to Prometheus format, use this **single path**:

```mermaid
flowchart LR
    A["Checkout OTel SDK"] -->|"OTLP HTTP/gRPC"| C["OTel Collector"]
    C -->|"/metrics exposition"| P["Prometheus scrapes collector"]
    P --> T["TSDB"]
```

### 12.1. Collector configuration

Example using **`otelcol-contrib`** with the `prometheus` exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: "127.0.0.1:18889"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Loopback binding illustrates single-host deployment; across Pods/containers, use proper DNS/network namespaces and ingress/egress controls rather than exposing `0.0.0.0` unprotected in production.

### 12.2. Prometheus scrapes only the Collector exporter

```yaml
scrape_configs:
  - job_name: checkout-from-otel
    static_configs:
      - targets: ["127.0.0.1:18889"]
```

Do not keep the `checkout:8080` direct-scrape job for **the same measurements** in the same backend once all those metrics flow through the Collector.

### 12.3. Pull exporters hold buffered state

The Collector `prometheus` exporter **exposes a metric snapshot for pulling**, rather than pushing every OTLP datapoint to Prometheus. It offers `metric_expiration`, `send_timestamps`, and `translation_strategy`. By default, `send_timestamps` is typically false: Prometheus attaches scrape timestamps.

Thus OTLP export cadence and scrape interval can differ; do not assume identical sample retention or temporal resolution as native OTLP push.

### 12.4. Labels and resource attributes note

Collector's Prometheus exporter emits `target_info` for resource metadata and constructs `job`/`instance` from `service.name`/`service.instance.id`. Recent versions recommend `resource_constant_labels` instead of the deprecated `resource_to_telemetry_conversion`.

Do not enable copying all resource attributes to “fix missing service label” without a cardinality budget. Select stable, actively queried attributes only.

### 12.5. When multiple Collectors expose the same data

Two Collector replicas receiving the same OTLP metrics and exposing separate endpoints cause double counting if Prometheus scrapes both. Ensure each logical metrics stream has **one Collector exporter owner** or properly supported/configured query/backend deduplication.

## 13. Safe architectural pattern C: SDK → Collector → Prometheus OTLP HTTP receiver

When Prometheus acts as a native OTLP backend, there is no need for a second scrape job covering the same app.

### 13.1. Enable the receiver on Prometheus

Lab command example:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-data \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-otlp-receiver
```

Prometheus serves OTLP HTTP metrics at:

```text
POST /api/v1/otlp/v1/metrics
```

**The receiver is off by default** because it opens a write path. Never expose this endpoint to the public Internet or untrusted senders.

### 13.2. Collector pushes via OTLP HTTP

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "127.0.0.1:4317"
      http:
        endpoint: "127.0.0.1:4318"

processors:
  batch: {}

exporters:
  otlphttp/prometheus:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/prometheus]
```

Key point: `metrics_endpoint` is the **full URL of the metrics endpoint**. When setting the generic `endpoint` field instead of `metrics_endpoint`, many OTLP HTTP exporters **auto-append `/v1/metrics`**; avoid accidentally producing `/api/v1/otlp/v1/metrics/v1/metrics`.

### 13.3. Do not scrape a Collector exporter if unused

When the Collector only uses `otlphttp/prometheus`, do not enable a `prometheus` exporter on the same pipeline and scrape it with Prometheus.

A Collector can run a `prometheus` exporter for **self-telemetry or a disjoint metric set**, provided source/destination scopes stay strictly separated.

### 13.4. Prometheus ingesting OTLP must account for out-of-order

Prometheus docs note OTLP + Collector batching/multi-replica setups can deliver datapoints out of timestamp order. Consider:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

**This is not a dedup setting.** It merely lets TSDB accept late samples within the window per version capabilities; multiple writers sharing a metric identity remains a logic bug that corrupts counters. Never enable a wide window just to hide duplicate pipelines.

### 13.5. Resource promotion config

Example per Prometheus docs:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - service.instance.id
    - k8s.namespace.name
    - k8s.pod.name
    - k8s.cluster.name
```

These attributes shape labels/time-series identities post-translation. Pick only the minimal set needed and reconcile against direct scrape labels if migrating. `service.instance.id` changing per process/pod generates churn; appropriate for per-instance metrics, unnecessary for service-only aggregates.

### 13.6. Never confuse OTLP receiver with Remote Write receiver

Prometheus has two distinct flags/routes:

```text
--web.enable-otlp-receiver           -> /api/v1/otlp/v1/metrics
--web.enable-remote-write-receiver   -> /api/v1/write
```

OTLP HTTP and Prometheus Remote Write **do not interoperate by simply swapping URLs**. Collector `otlphttp` exporter must target an OTLP receiver; `prometheus_remote_write` exporter must target a compatible remote-write receiver/backend.

## 14. Safe architectural pattern D: Collector scrapes exporter then pushes Remote Write

Some organizations retain Prometheus exposition endpoints while using the Collector as a scraping agent feeding Mimir/Cortex/Thanos Receive.

```mermaid
flowchart LR
    APP["Exporter /metrics"] -->|scrape| C["Collector prometheus receiver"]
    C -->|"Prometheus Remote Write"| B["Mimir / Cortex / Receive"]
```

### 14.1. Collector example

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: checkout-via-collector
          scrape_interval: 15s
          static_configs:
            - targets: ["checkout.internal:8080"]

processors:
  batch: {}

exporters:
  prometheus_remote_write:
    http:
      endpoint: "https://metrics-write.example.net/api/v1/push"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [prometheus_remote_write]
```

Exporter name `prometheus_remote_write` and `http.endpoint` follow modern Collector docs; legacy `prometheusremotewrite`/top-level `endpoint` may be deprecated. Verify your binary distribution and version: this component typically ships in **`otelcol-contrib`**, not every Collector build.

### 14.2. Make sure no second sender remains

If another Prometheus server still scrapes `checkout.internal:8080` directly and `remote_write`s to the same backend, this new Collector path creates a **duplicate copy**.

Before enabling production Collector ingestion:

1. Inventory current target owners.
2. Identify receiver tenant and backend cluster.
3. For shadow tests, send to a **separate validation tenant/backend**.
4. Cut over ownership: disable/remove the old job or route so only one writer remains.
5. Verify metric names/labels and sample timestamps post-cutover.

### 14.3. Temporality in the Remote Write exporter

Per Collector Prometheus Remote Write exporter docs, **non-cumulative monotonic, histogram, and summary OTLP metrics may be dropped** without appropriate conversion. “Missing metrics” does not mean “automatically deduped”.

Check metric type and original `AggregationTemporality` before choosing the exporter. You cannot turn a Delta Sum into Cumulative via PromQL `sum` after the backend already dropped points.

### 14.4. WAL and retries do not fix multi-source duplicates

The Remote Write exporter includes queues/retries and version-dependent WAL. Retries improve single-pipeline reliability; they do not stop another Prometheus from sending the same logical measurements simultaneously.

Enabling multiple exporter workers can increase out-of-order errors if the backend lacks support; respect ordered send/batch limits for your exporter version.

## 15. Common WRONG config: one Collector wiring two exporters to the same Prometheus

```yaml
# WARNING: config strictly for ILLUSTRATING the bug; never deploy to production.
receivers:
  otlp:
    protocols:
      http:
        endpoint: "127.0.0.1:4318"

exporters:
  otlphttp/route_a:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"
  otlphttp/route_b:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/route_a, otlphttp/route_b]
```

Both exporters send the **exact same set of datapoints** to the exact same endpoint. Prometheus does not recognize route A/B as “redundant copies”; it triggers duplicate-timestamp/ingest errors or network-ordered interleaving.

### 15.1. Fixing WRONG to RIGHT

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/prometheus]
```

This is a **change snippet**, assuming `receivers.otlp` is already declared. One metrics pipeline targeting the same backend needs only one selected exporter route.

### 15.2. Two pipelines sharing one receiver can also duplicate

```yaml
# WRONG PATTERN: same receiver wired into 2 pipelines, 2 exporters
# ultimately sending identical metrics to one logical backend.
service:
  pipelines:
    metrics/path_a:
      receivers: [otlp]
      exporters: [otlphttp/route_a]
    metrics/path_b:
      receivers: [otlp]
      exporters: [otlphttp/route_b]
```

The Collector allows multiple pipelines to reference the same receiver. Even with two distinct `service.pipelines` names, if both export identical data to the same backend, **fan-out turns into duplicated ingestion**.

### 15.3. Turning off one pipeline is insufficient if app `/metrics` remains

If you remove route B yet Prometheus still scrapes `checkout:8080/metrics` while Collector route A pushes the exact same app metrics, duplication persists. Audit the **entire end-to-end graph**, not just Collector YAML.

## 16. Second WRONG config: Prometheus scrapes directly AND scrapes Collector Prometheus exporter

```yaml
# WRONG if both targets expose the same logical checkout measurements.
scrape_configs:
  - job_name: checkout-direct
    static_configs:
      - targets: ["checkout.internal:8080"]

  - job_name: checkout-from-otel
    static_configs:
      - targets: ["otel-collector:8889"]
```

Prometheus has no idea `checkout-from-otel` duplicates `checkout-direct`. Each `job`/`instance` creates a different labelset; `sum(rate(...))` sums both sources.

**Fix:** pick one job to ingest checkout metrics. You may still scrape Collector **self-metrics** on a separate endpoint if they measure Collector health rather than duplicating checkout workload metrics.

### 16.1. One valid exception: disjoint metric families

If the Collector exporter exposes only `service:checkout_sli:rate5m` (a distinct aggregate) while direct scrape carries raw `checkout_requests_total` and queries never mix the aggregate into raw sums, both can coexist under **clear metric contracts**.

Ensure users never mistakenly add raw and pre-aggregated series like two independent workloads. Do not call two separate metric families “deduped”; they are **two outputs with defined semantics**.

## 17. Prometheus records internal metrics too: not everything is a duplicate

Every scrape target generates `up`, `scrape_duration_seconds`, and `scrape_samples_scraped` inside Prometheus. These are **scrape-health metrics**, not app exports. The Collector likewise emits internal telemetry on pipelines, retries, and processors.

Querying:

```promql
count(up)
```

counts scrape targets, not logical application services. Switching from direct app scraping to Collector scraping changes `up` from “app metrics endpoint scraped” to “Collector prometheus exporter endpoint scraped”—two different meanings.

In pure OTLP push setups, app metric series **do not automatically get target-level `up`** like a normal Prometheus scrape job. Monitor pipeline health separately via Collector receiver/exporter metrics, target app health, and backend ingestion freshness.

### 17.1. Do not arbitrarily replace `up` with a business metric

`up=1` only confirms HTTP scraping succeeded; application metrics can still be missing. Conversely, OTLP push metrics into Prometheus have no `up` series; stop evaluating data paths via `up{job="checkout"}` once that scrape job is retired during migration.

### 17.2. Watching `target_info`

`target_info` represents Resource metadata from OTLP ingestion, not the `checkout_requests_total` counter. However, if two resource identities spawn two `target_info` entries for the same process, investigate resource mapping and duplicate paths.

## 18. Metric names, labels, and units change through OTel

An OTel metric may be named `http.server.request.duration`, unit `s`, type Histogram, with attributes `http.request.method` and `http.response.status_code`.

After mapping to Prometheus, the metric name may become:

```text
http_server_request_duration_seconds
```

or variants depending on translation strategy, encoding, and compatibility version. Therefore never compare series counts solely by raw metric name.

### 18.1. Translation can yield two names for one logical signal

For instance, direct instrumentation uses `http_request_duration_seconds` while OTel semantic conventions use `http_server_request_duration_seconds`. Two histogram families measure the same server latency under different names.

A “total latency” dashboard cannot simply add both `_count`s and call that real request volume.

### 18.2. Units must stay consistent

If one path emits latency in milliseconds and another in seconds, adding values directly is wrong **even without double counting**. Inspect HELP/UNIT metadata, OTel instrument units, and translation strategy; standardize at instrumentation or Collector conversion.

### 18.3. Histogram buckets can differ

The same latency events pass through two histograms with differing bucket boundaries; `sum by(le)` across classic buckets mixes incompatible boundaries, making p95 unreliable.

Before aggregating histogram rates, select one instrumentation/source and verify bucket schemas, `le`, aggregation scope, and sample type (classic/native).

## 19. OTel Collector processing pipeline: where can duplicates be cut?

A Collector metrics pipeline:

```text
Receiver(s)
    -> Processor(s)
       -> Exporter(s)
           -> Backend
```

You can eliminate duplicated paths at multiple layers:

1. **SDK/exporter:** disable one MetricReader/exporter measuring the same metric.
2. **Collector receiver:** let only one receiver collect the logical source.
3. **Collector pipelines:** avoid routing the same receiver's metrics out via two paths to the same destination.
4. **Collector processor:** selectively filter a metric family during cutover under an explicit contract.
5. **Backend ingest:** use *proven* idempotency/HA dedup policies, never assuming them blindly.
6. **Query:** selectors picking one family/route—strictly a temporary workaround, not fixing wasted ingestion.

### 19.1. Filters must sit at the duplicate source

If an app uses two libraries instrumenting the same endpoint, a Collector filter matching **metric name/instrumentation scope** can select one family as source of truth. If duplication comes from **direct Prometheus scrape outside Collector** plus **Collector push**, a Collector processor only cuts the **Collector branch** without stopping the direct Prometheus scrape.

### 19.2. The `filter` processor is a “drop”, not an HA merge

With an OTel Collector `filter` processor supporting OTTL (build/version dependent):

```yaml
processors:
  filter/drop_legacy_checkout:
    error_mode: ignore
    metrics:
      metric:
        - 'name == "legacy_checkout_requests"'
```

This example **drops an entire metric by OTel name before translation**; never use it if any critical consumer still reads that family. Verify syntax and scope against your binary/Collector version. `filter` cannot tell whether two differently named metric families track the same events, nor does it replace an HA-aware deduplicator.

### 19.3. Do not drop an entire service to fix one metric

Filtering on `service.name=checkout` wipes all metrics for the service, blinding CPU/memory/latency alerts. Fix duplication in the pipeline graph, or filter specific metric names with crisp temporary boundaries.

### 19.4. Debug exporter to inspect data **before** pushing

```yaml
exporters:
  debug:
    verbosity: detailed
```

Add the `debug` exporter to the metrics pipeline **in lab/staging** to view types, resource attrs, and metric names before conversion. Never run `verbosity: detailed` broadly in production due to log volume and sensitive label exposure.

## 20. Lab: reproducing the same counter entering one Prometheus via two paths

This lab uses a standalone Python exporter whose counter increments by **10 requests/s** on a timer, independent of scrape count. We intentionally configure:

1. **Direct path:** Prometheus scrapes `http://127.0.0.1:19080/metrics`.
2. **Indirect path:** OTel Collector `prometheus` receiver scrapes that exact exporter, then `otlphttp` exporter pushes metrics to the **same Prometheus's native OTLP receiver**.

If the paths produce two series with differing labels under the same metric name, `sum(rate(...))` nears **20 requests/s** even though the exporter only increments 10/s. If the translator emits a different name or identical labels, it manifests as separate metric families or duplicate/out-of-order errors. **Do not assume every version yields exactly 20/s.**

All commands are **instructions for a Linux/WSL/macOS lab machine**, not actions executed by the worker. Never use production data directories, credentials, or public bind addresses.

### 20.1. Lab diagram

```mermaid
flowchart TD
    APP["Python exporter<br/>127.0.0.1:19080<br/>10 count/s"] -->|"direct scrape"| P["Prometheus<br/>127.0.0.1:19090"]
    APP -->|"Collector prometheus receiver"| C["OTel Collector contrib"]
    C -->|"OTLP HTTP POST"| P
    P -->|"PromQL"| Q["Query API"]
```

### 20.2. Prepare an isolated folder

```bash
LAB="/tmp/otel-prom-duplicate-lab"
test ! -e "$LAB" || {
  echo "Folder exists; choose a new lab path" >&2
  exit 1
}
mkdir -p "$LAB/prom-data"
```

Never run `rm -rf` to wipe an existing directory automatically. Ports 19080, 19090, and the Collector service must share a network namespace; in Docker/Kubernetes, substitute appropriate DNS addresses.

### 20.3. Python exporter

Save `$LAB/demo_exporter.py`:

```python
#!/usr/bin/env python3
"""Lab exporter: 10 logical requests per second, independent of scrape."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from time import sleep

lock = Lock()
counter = 0


def generate():
    global counter
    while True:
        sleep(1)
        with lock:
            counter += 10


class Metrics(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        with lock:
            value = counter
        body = "\n".join([
            "# HELP demo_checkout_requests_total Synthetic completed requests.",
            "# TYPE demo_checkout_requests_total counter",
            f'demo_checkout_requests_total{{service="checkout"}} {value}',
            ""
        ]).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    Thread(target=generate, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 19080), Metrics).serve_forever()
```

`"\n".join(...)` emits valid Prometheus exposition line breaks. The counter increments via the `generate` thread rather than per `curl`/scrape, giving an independent baseline.

Terminal A:

```bash
python3 "$LAB/demo_exporter.py"
```

Verification terminal:

```bash
curl -fsS 'http://127.0.0.1:19080/metrics'
```

After 10 seconds, the counter rises by about 100. Never run this code in production.

### 20.4. Prometheus direct scrape config

Save `$LAB/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: demo-direct
    static_configs:
      - targets: ["127.0.0.1:19080"]
        labels:
          ingest_path: direct
```

The `ingest_path` label intentionally distinguishes paths in the lab; it should **never** become a per-request dynamic label or be used to legitimize duplicate ingestion in production.

### 20.5. Start Prometheus with OTLP HTTP receiver

```bash
promtool check config "$LAB/prometheus.yml"

prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/prom-data" \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-otlp-receiver
```

Terminal B. The `--web.enable-otlp-receiver` flag is for loopback lab only—never open an unauthenticated public write endpoint.

### 20.6. Verify single-path baseline

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-direct"}'
```

After a couple of scrapes, `up` should equal 1.

```promql
rate(demo_checkout_requests_total{ingest_path="direct"}[2m])
```

Once enough samples exist, expect **roughly 10 requests/s**. Total query at the same time:

```promql
sum(rate(demo_checkout_requests_total[2m]))
```

is also roughly 10/s before starting the Collector.

### 20.7. Collector configuration creating the second path

Save `$LAB/otelcol.yml`:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: demo-via-collector
          scrape_interval: 15s
          static_configs:
            - targets: ["127.0.0.1:19080"]
              labels:
                ingest_path: via_collector

processors:
  batch: {}

exporters:
  otlphttp/to_prom:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlphttp/to_prom]
```

Use **`otelcol-contrib`** distribution containing the Prometheus receiver. This config **intentionally duplicates logical data** for learning; never deploy to production.

### 20.8. Validate and run Collector

```bash
otelcol-contrib validate --config="$LAB/otelcol.yml"
otelcol-contrib --config="$LAB/otelcol.yml"
```

Terminal C. If your binary lacks `validate`, check help/version; ensure config parses cleanly and components exist in your build. On HTTP 404/415/400, inspect OTLP path/flag/content-type and error logs.

### 20.9. Inspect raw series across both paths

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query={__name__=~"demo_checkout_requests.*"}'
```

Look for:

- How was the metric name normalized/translated?
- Are both `ingest_path=direct` and `ingest_path=via_collector` present?
- Did `job`/`instance`/Resource attrs change?
- Are there duplicate/out-of-order warnings?

If both share the same metric name with distinct `ingest_path` values:

```promql
sum by(ingest_path) (
  rate(demo_checkout_requests_total[2m])
)
```

returns near 10/s for each path.

```promql
sum(rate(demo_checkout_requests_total[2m]))
```

returns near **20/s**, double the true logical counter. If the two paths translated to different names, check both equivalent metric families instead of running one selector and declaring “no duplicates”.

### 20.10. Stop the second path

Stop the **lab Collector** in Terminal C with Ctrl+C while keeping the Python exporter and Prometheus running. Check:

```promql
sum(rate(demo_checkout_requests_total{ingest_path="direct"}[2m]))
```

stays around 10/s, and once Collector-path samples age out of the lookback window, the total query returns to ~10/s.

**Historical series are not deleted immediately.** A range query spanning the period when the Collector sent data will still reflect doubled values in the past. That is why migrations annotate cutovers and scope dashboards/recording rules with appropriate timestamps/ranges.

### 20.11. Query at a specific timestamp

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=demo_checkout_requests_total' \
  --data-urlencode 'time=2026-12-06T03:20:00Z'
```

The timestamp is **illustrative**; substitute an actual timestamp from your lab run. Do not use `now` to evaluate much older historical samples.

### 20.12. Observe extra resource costs

Compare one path vs two paths across:

- `prometheus_tsdb_head_series`.
- Sample append rate.
- Collector receiver accepted / exporter sent metric points.
- OTLP HTTP receiver request count/errors.
- Collector and Prometheus CPU/RAM/network.
- `count by(job,instance)` and service-level RPS.

Even if the backend rejects same-label duplicates so series count does not double, duplication still wastes request/processing capacity and generates TSDB append errors.

### 20.13. Lab limitations

This lab does not test Mimir HA dedup, Remote Write backends, native histograms/exemplars, production TLS/auth/tenants, Kubernetes SD, or real application server code. It demonstrates **two ingestion routes → same destination** and how to remove the duplicate.

## 21. Side lab: two OTLP exporters targeting the same endpoint

On a staging Collector, use an OTel SDK test source and configure two exporter instances:

```yaml
exporters:
  otlphttp/a:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"
  otlphttp/b:
    metrics_endpoint: "http://127.0.0.1:19090/api/v1/otlp/v1/metrics"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [otlphttp/a, otlphttp/b]
```

This is an **intentionally wrong snippet**, assuming `receivers.otlp` is configured. Observe logs/metrics:

- One batch enters the OTLP receiver.
- Both exporters send the exact same batch to the exact same endpoint.
- The backend may reject duplicate timestamps or ingest interleaved data rather than necessarily doubling RPS.
- Source `rate()` may look normal if the receiver drops duplicates—that does not prove the pipeline graph is sound.

Fix by retaining one exporter route, or pointing the second route to an **isolated validation backend** with clear ownership.

## 22. Monitoring both ends to detect duplication

### 22.1. Collector self-telemetry

Useful metric families (exact names/labels/suffixes vary by binary):

- `otelcol_receiver_accepted_metric_points`: datapoints accepted into the pipeline.
- `otelcol_receiver_refused_metric_points`: datapoints refused by the receiver.
- `otelcol_exporter_sent_metric_points`: datapoints sent by the exporter.
- `otelcol_exporter_send_failed_metric_points`: datapoints failing to send.
- `otelcol_exporter_queue_size` and `otelcol_exporter_queue_capacity`: queue pressure if enabled.
- Collector HTTP/gRPC request counts, retry/drop logs, CPU/memory.

From one receiver to two exporters, total exporter sent points **validly doubles during fan-out to two independent backends**, yet is suspicious if both exporters pour into **one backend**. Always understand destination topology.

### 22.2. Suffix/version differences in internal metrics

OTel Collector internal OTLP metric names differ from Prometheus exposition names (`otelcol_` prefix, `_total`, or UTF-8/dotted names by version). Never hardcode dashboards from lessons without inspecting real `/metrics` and HELP text.

### 22.3. Prometheus TSDB

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

These detect cardinality/ingest jumps after rollouts, though compare against request logs/gateway baselines since legitimate traffic growth raises them too.

### 22.4. Prometheus scrape timestamp errors

```promql
rate(prometheus_target_scrapes_sample_duplicate_timestamp_total[5m])
```

```promql
rate(prometheus_target_scrapes_sample_out_of_order_total[5m])
```

These counters reflect errors on the **scrape path** depending on Prometheus version. Do not assume all native OTLP receiver errors show up there. For the OTLP path, inspect HTTP handler/error logs and related TSDB append metrics.

### 22.5. Ruler/Grafana must have an independent baseline

Compare:

```promql
sum by(job)(
  rate(demo_checkout_requests_total[5m])
)
```

against event generators, gateway logs, or real ingress request rates. When multiple jobs mirror the same measurement, fix ownership.

If metric names differ due to translation, compare **both semantically equivalent families**. One family staying flat does not mean the backend is not ingesting a duplicate under another name.

## 23. Symptom and diagnostic matrix

| Symptom | Priority suspicion | How to check |
| --- | --- | --- |
| RPS doubled after enabling Collector | Direct scrape + Collector push/expose for same data | Raw series by job/path |
| Two metric names counting one HTTP request | Dual Micrometer/OTel instrumentation | Instrumentation scope/semconv |
| Two series differing only by `job` | Two scrape jobs or translation labeling | Prometheus targets + OTel resources |
| Collector accepted normal, exporter sent doubled | Fan-out to same destination | Service pipelines/exporters |
| Duplicate timestamps | Same identity from multiple writers | Source timestamps/TSDB logs |
| Out-of-order samples | Reordered writers/batching/retries | Timelines and receiver queues |
| OTLP receiver HTTP 404 | Wrong flag/URL | `--web.enable-otlp-receiver` and endpoint |
| Collector Prometheus receiver scrapes fine, backend lacks metric | OTLP exporter error/dropped type/tenant | Exporter errors/temporality |
| Classic histogram count doubled | Bucket family duplicated | `_count` + `le`/path grouping |
| p95 unchanged while samples doubled | Buckets scaled proportionally | Request rate and `_count` |
| Target `up=1` yet metric duplicated | `up` measures scrape health, not uniqueness | Metric family/labels |
| Data vanishes after cutting one route | Cut route was the sole source for that family | Ownership map, rollback |
| Historical graph still shows 2 series after cut | TSDB retention/PromQL lookback | Query timestamp/range |
| Head series grows from pod ID label | Resource promotion/cardinality | Inspect labels, churn |
| Counter jumps/resets erratically | Delta/Cumulative handling or interleaved writers | Start time/temporality |
| OTLP accepted 2xx yet query empty | Translator naming, tenant, start times, retention | Raw names & labels, logs |
| Backend 400 out-of-order | Data ordering, not necessarily duplicate events | Time series identity/queues |
| One Pod has two `ServiceMonitor`/`PodMonitor` jobs | Duplicate scrape from Operator configs | Generated Prometheus config |
| Duplicates in global view while each backend looks clean | Query federation/cross-backend merge | Query frontend sources & HA policy |

## 24. Runbook 1: RPS nearly doubles after enabling OTel Collector

Scenario: checkout measures ~800 requests/s at the gateway; after rolling out OTel Collector, Grafana shows ~1,600 requests/s.

### Step 1 — Establish comparison scope

Verify gateway and app measure the same scope: incoming vs completed requests, health checks, retries, 4xx/5xx, ingress paths, region, and the 5-minute evaluation window. **Never compare an “all requests” counter against a “successful requests only” metric and declare duplication.**

Fix a query timestamp and identical time range for before/after comparison.

### Step 2 — Inspect raw series

```promql
{__name__=~".*checkout.*requests.*"}
```

Identify names translated from OTel. On the suspected metric family:

```promql
count by(job, instance, service, ingest_path)(
  checkout_requests_total
)
```

Note that if `service` or `ingest_path` do not exist on all series, they will not appear automatically. Read actual query results instead of trusting example labels.

### Step 3 — Split RPS by source/path

```promql
sum by(job, instance)(
  rate(checkout_requests_total[5m])
)
```

If two jobs show matching rates, check if they hit the same physical target/app process. Conversely, if they measure two distinct workloads, do not delete either.

### Step 4 — Diagram the pipeline outside Prometheus

Inspect all of:

- App metric exporters: `/metrics`, OTel SDK MetricReader(s).
- Prometheus `scrape_configs`, `ServiceMonitor`/`PodMonitor`/`ScrapeConfig`.
- Collector `receivers` and `service.pipelines.metrics*`.
- Whether Collector `exporters` converge on the same logical backend.
- Backend OTLP receiver and Remote Write receiver endpoints.
- HA Prometheus replicas/receiver query layers and whether dedup exists.
- Whether recording rules emit derived metrics that dashboards sum alongside raw metrics.

### Step 5 — Establish source of truth

Pick one of the three:

1. Direct Prometheus scrape.
2. SDK OTLP → Collector → Prometheus OTLP receiver.
3. SDK OTLP → Collector Prometheus exporter → Prometheus scrape.

If Collector scrapes Prometheus exposition and pushes Remote Write, treat that as another distinct option—still **one authoritative route per raw metric into a given backend**.

### Step 6 — Canary cutover

In staging:

- Enable the new route targeting an **isolated** validation backend/tenant.
- Verify a counter and a histogram with accurate units/labels.
- Compare against traffic baselines at identical timestamps.
- Cut the old path or verify metric sets are strictly disjoint.
- Confirm data freshness, `rate`, error rate, and alerts.
- Disable the shadow route after acceptance or keep it strictly isolated.

### Step 7 — Handling historical duplication

After shutting off the duplicate route, old data remains in TSDB. A `last 24h` dashboard will still display doubled values prior to cutover. Annotate the cutover timestamp and decide whether time/label filters are needed; **never manually delete TSDB blocks** to “erase bad numbers” without a backup plan and blast-radius review.

## 25. Runbook 2: TSDB hits duplicate timestamp/out-of-order errors without RPS rising

Not every duplicate ingestion creates two series. Two sources mapped to **the exact same labelset** trigger TSDB rejections or erratic interleaving.

### 25.1. Triage table

| Symptom | What to distinguish |
| --- | --- |
| `duplicate sample for timestamp` | Two writers at identical timestamp with differing values |
| `out-of-order sample` | Arriving point has older timestamp than already-written series |
| `sample out of bounds` | Timestamps outside TSDB acceptance window |
| OTel SDK semantic error | Duplicate instrument identity/type/unit |
| Collector exporter retry | May resend same batch, usually single logical writer |
| OTLP sender replicas | Two pipelines/same stream identity |
| Scrape job collision | Relabel rules strip `job/instance/source` distinction |

### 25.2. Targeted diagnosis

- Read the final labels of the offending sample (if logged) and trace which scrapers/exporters generate that exact labelset.
- Audit collector receivers/exporters and resource-to-label translation.
- Check `honor_timestamps` on scrape paths; when an exporter exposes explicit timestamps, two scrape jobs deliver identical timestamps.
- Check clock sync and OTLP `start`/`end` timestamps.
- Check whether queues/retries/parallel workers scramble ordering.

### 25.3. Do not use out-of-order window as dedup

Adding:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

handles late points where OTLP batching requires it, yet **never** safely merges two writers emitting identical data. Widening the window without fixing ownership makes ingesting conflicting data even easier.

### 25.4. When label collisions come from relabel/drop

If two real instances had `instance`/`pod` stripped and collapsed into one labelset, **do not simply drop one instance** to silence log errors. Restore the identity separating **the two real workloads**, or aggregate at an appropriate layer with clear semantics.

## 26. Zero-duplication migration process to OTel

### 26.1. Three recommended phases

**Phase 1 — Reconcile sources and metric contracts.**

- Inventory all direct scrapes, Collector receivers, exporters, and remote-write senders.
- Document which component creates each logical signal, metric name/unit/type, labels, temporality, and owner.
- Select the new route and key canary SLIs (RPS, error rate, latency buckets, saturation).
- Identify metrics instrumented by two different SDKs.

**Phase 2 — Isolated shadow mode.**

- Route the new path to a separate **validation backend/tenant**, never looping back to primary.
- Run in parallel to measure deltas and reconcile metrics against actual events.
- Ensure Grafana global views do not sum primary + validation as independent sources.
- Review OTLP translation, resource identity, histogram types, and backend support.

**Phase 3 — Single-writer cutover.**

- At a controlled cutover moment, remove the old route from primary and enable the new route on primary.
- Ensure no long overlap occurs; verify old-route retries/queues finished draining into primary.
- Watch first samples, rates after two samples, staleness, alert thresholds, and TSDB errors.
- Maintain a controlled rollback; never leave both running simultaneously after rolling back.

### 26.2. “Break before make” or “make before break” cutover?

To minimize data gaps, keep a **brief, controlled overlap** on the **validation backend** while primary retains a single writer. If overlap on primary is forced to avoid sample gaps, you must have proven ingest-level deduplication, matching logical identity, and verification—otherwise primary double-counts or rejects samples.

There is no universal “enable new route 5 minutes early then turn off old route” rule safe for every TSDB. That creates **5 minutes of corrupted numbers**.

### 26.3. Moving from direct scrape to OTLP push changes target-health semantics

Before cutover:

```promql
up{job="checkout-direct"}
```

After cutover to OTLP push only: direct scrape `up` ceases for the app. `up == 0` stops working or `absent(up{job="checkout-direct"})` fires.

Replace with:

- App health/liveness/readiness probes.
- Collector receiver/exporter health.
- Ingestion freshness canaries.
- Missing-series alerts aligned with the new inventory and semantics.

### 26.4. Rollback rules

If the new route loses data, roll back by **restoring the single old route** and disabling the new route—never running both indefinitely. Annotate cutover timestamps so historical queries are not misinterpreted.

## 27. What is NOT a sustainable fix for duplicates

### 27.1. `sum without(source)`

```promql
sum without(ingest_path) (
  rate(checkout_requests_total[5m])
)
```

Still sums both routes. It only removes the label from the grouping key.

### 27.2. `/ 2`

```promql
sum(rate(checkout_requests_total[5m])) / 2
```

Works only by coincidence when exactly two complete streams mirror identical traffic. As soon as one path drops, it under-reports by half. Never use in production.

### 27.3. `max by(service)`

```promql
max by(service) (
  rate(checkout_requests_total[5m])
)
```

Picks the highest-rate series—valid when a dashboard genuinely wants **max semantics**, not sample-level deduplication: time skew, resets, and gaps introduce bias, and it breaks completely across histograms or multiple real instances.

### 27.4. `labeldrop` all distinguishing labels

```yaml
# WRONG EXAMPLE: stripping identifying labels to make series 'look the same'
metric_relabel_configs:
  - action: labeldrop
    regex: "instance|pod|job"
```

Collapsing multiple real workloads into one identity causes collisions and data loss. Aggregate with PromQL/recording rules after properly identifying distinct sources, rather than blindly wiping identity pre-ingest.

### 27.5. Enlarging `out_of_order_time_window`

Only changes ingest timing tolerance; it never establishes source-of-truth. Widening the window without controlling writers prolongs semantic corruption.

### 27.6. Enabling HA tracker for arbitrary duplicate routes

Mimir/Thanos HA dedup targets **true HA replicas scraping the same logical target set** carrying replica/HA group labels per backend contract. Two different SDK instrumentations or differently named/typed metric families do not form an HA pair.

### 27.7. Merely renaming metrics

Renaming `checkout_requests_total` to `otel_checkout_requests_total` avoids label collisions while **hiding double instrumentation** when dashboards sum both metric families. Fix the source/owner and query contract instead of just renaming.

## 28. SLOs, alerting, and histograms when a measurement is duplicated

### 28.1. Error rate

If both success and failure counters duplicate **by the exact same factor**, the error ratio:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

may **appear unchanged by coincidence**, because numerator and denominator both doubled. That does not mean ingestion is healthy; absolute error budget burn, request volumes, and query costs are still wrong. If either path experiences gaps or label differences, the ratio skews too.

### 28.2. Histogram p95

When all classic histogram bucket rates scale up uniformly, `histogram_quantile` gives roughly the same p95 because relative proportions stay intact—yet `_count`, `_sum`, and throughput are doubled.

If only a subset duplicates (one service/route/status), p95 warps noticeably. Check bucket schemas and per-route scope.

### 28.3. Recording rules

A rule:

```yaml
groups:
  - name: checkout-sli
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by(service) (
            rate(checkout_requests_total[5m])
          )
```

will **persist doubled values** if inputs are duplicated. Adding an aggregate rule does not clean the data path. After fixing the route, historical recorded samples still retain bad values; annotate the change and adjust analysis accordingly.

### 28.4. Alerts can misfire

An alert triggering above 1,200 requests/s fires when real traffic is only 700/s doubled to 1,400/s. Conversely, p95 latency or error ratio can look fine and hide the problem; deploy data-quality alerts covering ingestion source ownership, sample anomalies, and count discrepancies.

### 28.5. Do not mistake double counting for real traffic growth

Before making autoscaling, capacity, or rate-limit decisions off post-Collector rollout metrics, cross-check ingress logs and direct exporter counts. A graph doubling right when telemetry topology changed demands verification.

## 29. Security and data governance across ingest paths

### 29.1. OTLP receiver is a write endpoint

Prometheus disables `--web.enable-otlp-receiver` by default because without authentication, anyone reaching the endpoint can inject arbitrary time series, inflating cardinality/disk/CPU or forging metrics.

- Never expose `/api/v1/otlp/v1/metrics` publicly.
- Use TLS/auth gateways and organizational network policies/ingress allowlists.
- Separate tenant credentials.
- Enforce rate/size/series caps and allowed label policies.
- Monitor request errors and cardinality/TSDB growth.
- Never put secrets/tokens into metric labels or `debug` exporter logs.

### 29.2. Collector OTLP receiver is also an ingress point

Collector `receivers.otlp.protocols.grpc/http` binds to a specific address; `0.0.0.0` easily over-exposes on the network. When accepting traffic from other Pods, enforce Service/NetworkPolicy/mTLS/auth rather than assuming “inside the cluster is safe”.

### 29.3. Do not use tenant headers for deduplication

`X-Scope-OrgID` or authorization tokens govern tenant/routing when supported by backends—they are not proof two writers are HA replicas. Duplicates inside the same tenant still collide; two backends merged in a global view still double count.

### 29.4. Log with least privilege

Attributes can hold hostnames, pod IDs, URLs, and business counters. When debugging duplicates, log only necessary metric names, service/instance identities, paths, and timestamps; redact customer/PII and tokens.

## 30. Decision matrix for choosing a single ingest source

| Scenario | Recommended path | Path to avoid |
| --- | --- | --- |
| App exposes `/metrics`, Prometheus scrape works cleanly | App → Prometheus scrape | Collector also scrapes app and pushes to same TSDB |
| App only has OTel SDK Metrics | SDK OTLP → Collector → single backend | SDK pushes straight to backend AND through Collector |
| SDK uses OTLP, Prometheus must pull | SDK → Collector prometheus exporter → Prometheus | Prometheus still scraping app directly for same family |
| Mimir/Thanos Receive accepts remote write | Collector prometheus receiver → PRW backend | Another Prometheus remote_writing identical raw samples |
| Testing migration | New route targets isolated validation backend/tenant | Both paths into primary then dividing total by 2 |
| Two HA Prometheus replicas | Backend HA-aware dedup with label contract | Treating HA replicas as two workloads and summing |
| Two collectors scrape distinct shards | Keep both shards with distinct labels | Dropping one shard because metric names match |
| Collector handles traces/logs only | Keep direct metrics scrape; Collector handles traces/logs | Adding an unneeded duplicate metrics route |

### 30.1. Quick ownership statement

Write one sentence per metric family:

> “`<metric family>` for `<service/workload scope>` is produced by `<owner>` and travels through **one** authoritative pipeline to `<backend/tenant>`.”

If you cannot fill in this sentence, data ownership is not clear enough to guarantee zero double counting.

### 30.2. Documenting valid exceptions

- **Validation/dual write**: fan-out to two **separate** backends is fine, provided production queries read only the authoritative one.
- **HA sources**: two scrapers hitting identical targets in one backend are valid only with verified backend dedup semantics.
- **Raw and derived metrics**: may coexist, never summed together like two event pools.
- **Classic and native histograms**: may dual-export during migration, with SLO queries selecting the right representation.

## 31. Pre-rollout checklist for OpenTelemetry Metrics

### 31.1. Full-path inventory

- [ ] Listed applications/SDKs emitting Prometheus exposition and OTLP Metrics.
- [ ] Listed `scrape_configs`, `ServiceMonitor`, `PodMonitor`, and any overlapping target jobs.
- [ ] Listed Collector `receivers`, `processors`, `exporters`, and active `service.pipelines`.
- [ ] Listed OTLP HTTP/gRPC, PRW ingress, backend URLs, and tenants.
- [ ] Confirmed which Collector performs resource/metric translation and its exact version.
- [ ] Confirmed whether Grafana/query frontends federate across two independent backends.
- [ ] Diagrammed every destination reached by each logical metric.

### 31.2. Standardize metric identity

- [ ] Reconciled metric name/type/unit/temporality on every route.
- [ ] Clarified meanings of `service.name`/`service.instance.id`, `job`/`instance`, `cluster`/`pod`.
- [ ] No raw label collisions caused by `labeldrop`.
- [ ] Avoided copying dynamic-ID resource attrs into labels unnecessarily.
- [ ] Never mixed Delta Sum with Cumulative Counter without proper transformation.
- [ ] Distinguished classic/native/exponential histogram representations.
- [ ] Where two SDK instrumentations measure the same business event, selected one authoritative family.

### 31.3. Backend and pipeline configuration

- [ ] Only one route ingests raw families into primary TSDB.
- [ ] Collector `prometheus` receiver does not scrape targets already scraped by primary unless stored in separate backends.
- [ ] Collector `prometheus` exporter is not scraped by primary if primary already ingests the same metrics via OTLP push.
- [ ] No two exporter instances push identical metrics to the same endpoint.
- [ ] No shared receiver fans out across two pipelines converging on the same backend.
- [ ] OTLP endpoint uses `/api/v1/otlp/v1/metrics` with the proper flag, or PRW endpoint matches protocol.
- [ ] Delta metrics/Native histogram support verified across exporter/backend.
- [ ] No unintended loops via federation or query fan-in.
- [ ] HA dedup applies strictly to matching HA replica groups/labels.

### 31.4. Acceptance

- [ ] Raw series names/labels recorded before and after rollout.
- [ ] RPS/error counts cross-checked against independent event baselines over matching time/scope.
- [ ] Histogram counts/quantiles and bucket schemas look sound.
- [ ] Zero duplicate-timestamp or out-of-order regressions.
- [ ] Collector receiver/exporter sent/failures/queue metrics healthy.
- [ ] TSDB head series/samples growth matches expectations.
- [ ] Alerts/recording rules updated where direct `up` retired.
- [ ] Cutover timestamp annotated to contextualize historical double counts.
- [ ] Rollback restores **one** authoritative route only.
- [ ] OTLP ingress/credentials/TLS/tenant permissions secured.

## 32. Reasoning exercises with answers

**Exercise 1.** App serves 500 real RPS. Direct scrape and Collector OTLP push write the same counter as two differently labeled series in one Prometheus. What might `sum(rate(...))` return?

*Answer:* Close to 1,000 RPS if both series share metric name/scope—counting the same traffic twice.

**Exercise 2.** Two writers send identical labelsets and timestamps. Will the backend definitely add both values?

*Answer:* No. It may reject duplicates; identical identity does not guarantee valid additive ingestion.

**Exercise 3.** Are two different Pods sharing a metric name duplicates?

*Answer:* No if serving independent workloads; preserve Pod/instance labels and aggregate as needed.

**Exercise 4.** Does `sum without(ingest_path)(rate(...))` remove one route?

*Answer:* No; it merely removes the label from grouping.

**Exercise 5.** Why not just divide the result by 2?

*Answer:* Route counts can change, one route can drop/gap, or scopes may differ; division yields wrong numbers.

**Exercise 6.** What is concerning about two Collector exporters sending to the same OTLP receiver?

*Answer:* Duplicate write requests/data from the same pipeline, timestamp conflicts, or interleaving.

**Exercise 7.** Is a Collector fanning out the same metrics to two independent backends always wrong?

*Answer:* No; appropriate for migration/validation as long as both copies are not merged as separate workloads.

**Exercise 8.** Can Micrometer and the OTel Java agent both instrumenting HTTP servers cause double counting despite different metric names?

*Answer:* Yes—that is duplicated instrumentation/semantic family; select one authoritative source.

**Exercise 9.** Can an OTLP Delta Sum use `rate()` like a cumulative Counter?

*Answer:* Not directly; understand temporality or use proper conversion/queries.

**Exercise 10.** Why does delta-to-cumulative require one logical writer and stateful ordering?

*Answer:* Each delta must be accumulated exactly once per time interval; multiple writers cause resets/overlaps.

**Exercise 11.** How do you enable Prometheus to receive OTLP HTTP?

*Answer:* `--web.enable-otlp-receiver` and endpoint `/api/v1/otlp/v1/metrics`.

**Exercise 12.** Do Prometheus's OTLP receiver and Remote Write receiver share the same protocol?

*Answer:* No; endpoint, payload format, and flags all differ.

**Exercise 13.** Is the Collector `prometheus` exporter pull or push?

*Answer:* It exposes `/metrics` for Prometheus to **pull**; the Collector `prometheus` receiver **scrapes** source endpoints.

**Exercise 14.** After migrating from scrape to OTLP push, `up{job="checkout"}` disappears. Is the app definitely down?

*Answer:* No; push-only sources do not auto-generate target-level `up`. Use new health/freshness checks.

**Exercise 15.** Should `job`/`instance`/`pod` be dropped so routes “look identical”?

*Answer:* No; that merges real workloads and causes collisions.

**Exercise 16.** Why doesn't an unchanged p95 prove there is no double counting?

*Answer:* Bucket counts may all multiply proportionally, leaving percentiles nearly identical even when request counts are wrong.

**Exercise 17.** Does an extra `target_info` series prove business metrics are duplicated?

*Answer:* No; it represents OTLP Resource metadata—inspect actual app series/identities.

**Exercise 18.** Collector receiver accepted is normal while exporter sent doubled—what does that mean?

*Answer:* Could be valid fan-out to two backends or accidental duplicate export to one backend; inspect destinations.

**Exercise 19.** After stopping one route, historical graphs still show duplication—why?

*Answer:* Old data remains stored in TSDB until retention expires when the query range overlaps that period.

**Exercise 20.** Does enabling an out-of-order window fix a single-writer violation?

*Answer:* No. It only changes TSDB tolerance for late samples.

**Exercise 21.** Two HA Prometheus replicas remote-write to one backend—does that use the same fix as duplicated SDK instrumentation?

*Answer:* Not necessarily. HA replicas can use dedicated backend dedup with proper labels/HA contracts; dual SDK instrumentation requires picking one semantic family.

**Exercise 22.** Collector A scrapes `payments`, Collector B scrapes `inventory`. Should you drop one side to avoid identical metric names?

*Answer:* No; those shards cover separate workloads—preserve both with proper labels.

**Exercise 23.** Does dropping a metric via `write_relabel_configs` work on the native OTLP receiver?

*Answer:* Not like on a Prometheus `remote_write` sender. Place filters in the right pipeline; `write_relabel_configs` runs on the `remote_write` sender, not as a universal OTLP ingest filter.

**Exercise 24.** RPS after migration exactly doubled while gateway baseline stayed flat. What do you inspect first?

*Answer:* Raw metric families/labels and direct-scrape vs Collector push paths over matching scope/time.

**Exercise 25.** Why must cutovers update recording rules?

*Answer:* Rules may aggregate duplicated data or reference old metric names/labels/`up`; verify after switching sources.

## 33. Operational interview questions

**1.** How does duplicated instrumentation differ from a duplicated ingest path?

*Hint:* Two instruments recording one event vs one aggregation routed along two paths.

**2.** Does the single-writer principle mean you cannot run two Collector instances?

*Hint:* No—the point is one metric stream having one logical origin without overlapping writes.

**3.** Why can two series with different labels double-count silently without TSDB errors?

*Hint:* Prometheus treats them as two independent time-series identities.

**4.** Why shouldn't you trust `sum(rate)` alone during migration?

*Hint:* Queries may sum across both routes or metric families.

**5.** Distinguish the Collector `prometheus` receiver and exporter.

*Hint:* Receiver scrapes sources; exporter serves `/metrics` for Prometheus to scrape.

**6.** How does Prometheus's native OTLP receiver differ from Remote Write?

*Hint:* Protocol, endpoint, CLI flag, and exporter.

**7.** How can Delta/Cumulative make double counting harder to diagnose?

*Hint:* Conversion state, start/end timestamps, resets.

**8.** Why can p95 stay unchanged despite duplicated histograms?

*Hint:* Quantiles are scale-invariant when all buckets double uniformly, while counts/sums are wrong.

**9.** How do you tell two real service instances apart from two copies of one instance?

*Hint:* Physical target/resource identity, tenant, labels, instrumentation ownership.

**10.** Can you rely on backend duplicate-timestamp errors as proof duplicates are handled?

*Hint:* No. Rejections cause data gaps and processing overhead.

**11.** Where should a shadow route go?

*Hint:* Isolated validation backend/tenant, never merging into production sums.

**12.** What is the single most important cutover acceptance signal?

*Hint:* One authoritative writer, accurate metrics/labels/temporality, matching baseline events, zero major errors/gaps, safe rollback.

## 34. Three architectural scenarios

### 34.1. Spring Boot running both Micrometer and OTel Java agent

Actuator Prometheus registry exposes classic histogram `http_server_requests_seconds_*`. The OTel Java agent also exports an HTTP server duration histogram via OTLP. Both measure the same requests with differing names/units/buckets.

**Solution:** designate one authoritative metric family for latency/error rate; send the validation family to a separate backend. Never sum `_count` across both representations as real requests.

### 34.2. Two OTel Collectors scraping every Pod

Two Collector replicas both run Prometheus receivers with identical Kubernetes SD targets without target allocation/sharding. Both push to the same Remote Write backend.

**Solution:** partition target ownership/sharding, or configure proper backend HA dedup contracts if they are true HA replicas. Simply adding `collector_id` labels and summing only makes the duplication worse.

### 34.3. Two-backend shadow test merged by a global query frontend

Primary receives direct Prometheus scrape; validation receives Collector OTLP. Each backend independently has zero duplicates. Yet the global query layer reads primary + validation together and sums them like two workloads.

**Solution:** production datasources must query only authoritative primary; validation is queried separately for parity checks. If querying both, enforce explicit source-selection/dedup rules and test beforehand.

## 35. Summary

1. One measurement crossing two paths **is not** two workloads; diagram the path from source → Collectors → backend/query.
2. OTel Metrics Data Model mandates a **single logical writer** per stream. Fanning out to separate independent backends differs from two writers overlapping in one logical TSDB.
3. Two paths with **different labelsets** cause silent double counting; identical labelsets/timestamps trigger duplicate/out-of-order rejections rather than adding cleanly.
4. Distinguish duplicated instrumentation, duplicated ingest, legitimate instances, and HA replicas.
5. Three baseline patterns—**direct Prometheus scrape**, **scraped Collector Prometheus exporter**, or **Collector push via native OTLP/Remote Write**—choose one authoritative route per raw metric.
6. Prometheus native OTLP receiver uses `--web.enable-otlp-receiver` and `/api/v1/otlp/v1/metrics`, distinct from the Remote Write receiver.
7. Cumulative/Delta, metric types/units, resource attributes, and name translation must align before comparing rates.
8. `sum without`, `max`, `/2`, `labeldrop`, and out-of-order windows are not general-purpose deduplication.
9. The 10/s lab counter illustrates duplicated paths and single-writer enforcement; historical duplicates do not disappear retroactively.
10. Migrations should use isolated validation backends, canaries, controlled cutover, rollback plans, and annotations.
11. Monitor Collector receiver/exporter metrics, Prometheus TSDB/ingest errors, raw labels, and baseline request/gateway logs.
12. Secure OTLP/PRW write endpoints, credentials, and tenant isolation—never open ingress casually to debug.

### Official and in-depth references

- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): single-writer principle, stream identity, temporality, overlaps.
- [OpenTelemetry — Collector architecture](https://opentelemetry.io/docs/collector/architecture/): receivers/processors/exporters and fan-out.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): service pipelines and exporters.
- [OpenTelemetry — Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): receiver/exporter metrics and naming.
- [OpenTelemetry — Prometheus/OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): metric names/types/exposition.
- [Collector Contrib — Prometheus receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/prometheusreceiver/README.md): Collector scrape behavior.
- [Collector Contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): pull exporter, labels, and translation.
- [Collector Contrib — Prometheus Remote Write exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): remote-write protocol, queue, temporality.
- [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): native OTLP receiver, labels, `target_info`, out-of-order.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): Delta metrics and PromQL warnings by version.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/relabel/OTLP settings.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate` and histogram functions.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): retries, WAL/backpressure.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric types and naming.
- [PromLabs — Duplicate samples and out-of-order errors](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): troubleshooting sample collisions.
