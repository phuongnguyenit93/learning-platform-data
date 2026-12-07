# Verifying series identity, numbers, and exemplars after integration

## Lesson objectives

The `checkout` application exports metrics using the OpenTelemetry SDK. Data passes through the OpenTelemetry Collector and is stored in Prometheus, then Grafana queries PromQL to monitor errors and latency. Even after “connecting successfully”, dashboards can still be **silently wrong without errors**:

- Two different Pods merge into a single time series because they share `service.instance.id`.
- `http.server.request.duration` translates to an unexpected Prometheus name, making `_bucket` queries return empty.
- A Counter exported with **delta temporality** is treated as a cumulative Counter, skewing `rate()` and request counts.
- Histograms show the right total sample count yet wrong bucket boundaries, units, or `le` labels, making p95 inaccurate.
- Grafana renders metric charts without **exemplars**; or exemplars carry a `trace_id` that cannot be found in the trace backend.

This lesson belongs to the **OpenTelemetry** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Along the thread of operating Prometheus—from time-series, scrape/discovery/relabeling to PromQL, rules, TSDB, and Grafana—this topic establishes a mandatory integration step: **proving data retains its exact meaning across every transformation**.

By the end of this lesson, you can:

1. Diagram three common transport paths: **OTLP/HTTP directly into Prometheus**, **Collector Prometheus exporter for Prometheus scraping**, and **Collector Prometheus remote write exporter**.
2. Distinguish OpenTelemetry identity (Resource, Scope, metric name/type/unit/temporality, data-point Attributes) from Prometheus identity (metric name + complete label set).
3. Build a **golden dataset** and before/after reconciliation table covering origin, service/instance, metric family, labels, timestamp, value, type, unit, and exemplar.
4. Verify mapping of `service.name`/`service.namespace`/`service.instance.id` to `job`/`instance`, `target_info`, and promoted labels.
5. Explain why `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` follow **different path-joining rules**.
6. Verify metric names under translation strategies with/without escaping, unit suffixes, and `_total`; spot collisions or legacy queries needing migration.
7. Verify monotonic vs non-monotonic Counters, delta vs cumulative, start timestamps, resets, duplicate writers, and out-of-order ingestion.
8. Cross-check Gauges, classic histogram buckets, sum/count, quantiles, and native/exponential histograms per protocol.
9. Separate **exemplar metric metadata** from **trace data**; verify `trace_id`, `span_id`, timestamps, and series labels via the Prometheus API.
10. Verify exemplar drill-down from Grafana to Tempo/Jaeger or another trace backend, with proof of successful trace lookup.
11. Design canary tests, troubleshooting flows, rollouts, and alerts to catch **working transport yet corrupted data**.
12. Walk through at least one integrated data path, record verification results, and complete 20 worked exercises.

> **Scope and versions:** Semantics in this lesson reflect published Prometheus, OpenTelemetry specification, and Collector component docs. Component names like `otlp_http`/`otlphttp` or `prometheus_remote_write`/`prometheusremotewrite`, translation strategies, exemplar support, and feature flags **vary by release**. Verify every config against your actual binary via `--version`, `--help`, `validate`, or equivalent tools. Metric values and URLs here are **illustrative lab data**, not measurements from a live system.

## 1. “Successful integration” requires three layers of evidence

### 1.1. Having data does not mean having accurate data

An HTTP 200 from an OTLP receiver only confirms the request succeeded at the HTTP/protocol level; it **does not prove**:

- All data points in the batch were accepted without partial success/rejections.
- Labels/resource identities survived conversion intact.
- Counters preserved accurate temporality and numbers.
- Histograms stored complete buckets/count/sum.
- Exemplars exist and their traces are queryable in the tracing backend.
- Grafana uses the right datasource, time range, and query.

Therefore verification must cover **transport success**, **metric semantics**, and **trace/exemplar usability**.

### 1.2. Three-layer acceptance matrix

| Layer | Verification question | Required evidence |
|---|---|---|
| A — Transport | Did exporter send, receiver accept, and storage persist samples? | Logs/success-vs-failed counters, receiver query, zero rejected data points |
| B — Series & numbers | Are names, labels, units, timestamps, sample values, and metric types right? | Golden expected vs PromQL/API snapshot, tolerances, and label diff |
| C — Exemplars & traces | Are exemplars attached to the right series and trace IDs retrievable? | `/api/v1/query_exemplars` or backend equivalent; Grafana exemplar→trace link opens trace |

**Do not sign off** on Layer A alone. If a product does not require exemplars, explicitly mark Layer C as **NOT_APPLICABLE with rationale**, never a fake PASS.

### 1.3. General data flow

```mermaid
flowchart LR
  A["OTel SDK: Resource + Scope + Measurements"] --> B["OTLP metrics"]
  B --> C{"Ingestion route"}
  C -->|HTTP push| D["Prometheus OTLP receiver"]
  C -->|Collector| E["OpenTelemetry Collector"]
  E -->|OTLP HTTP| D
  E -->|Prometheus exporter /metrics| F["Prometheus scrape"]
  E -->|Prometheus remote write| G["Remote-write receiver"]
  D --> H["Prometheus TSDB"]
  F --> H
  G --> I["Remote TSDB"]
  H --> J["PromQL / exemplar API"]
  I --> J
  J --> K["Grafana: panels + exemplar links"]
  B --> L["Separate trace pipeline"]
  L --> M["Tempo / Jaeger / tracing backend"]
  K --> M
```

A **Collector deployment does not automatically preserve every property**: receivers, processors, exporters, protocol translation, and receiver configs can all alter metric names/labels, temporality, and exemplar support.

### 1.4. One source of truth per measurement

To compare cleanly, create a canary workload with an **unambiguous clock and measurement identity**:

```text
service.name          = checkout
service.namespace     = web
service.instance.id   = checkout-0
deployment.environment.name = staging
k8s.cluster.name      = lab-eu
k8s.pod.name          = checkout-0

metric OTel Counter:
  demo.requests           unit=1, monotonic cumulative
  datapoint attributes    route=/checkout, status=success

metric OTel Gauge:
  demo.queue.depth        unit=1

metric OTel Histogram:
  demo.request.duration   unit=s, explicit bucket boundaries
```

Comparison goal is **semantic accuracy**:

- Single logical instance `checkout-0` emits its own Counter.
- Cumulative Counter increments monotonically, resetting cleanly on process restart.
- Queue depth is a Gauge—do not apply `rate` by default to compute “requests/s”.
- Histogram count/sum/buckets reflect exact observation counts; exemplars attach to observations with trace context when supported by SDK and exporter.

Never assume the final name `demo_requests_total` is guaranteed before confirming translation strategy and configuration.

### 1.5. “Correct at each layer” breakdown

```text
OTel SDK    : Resource + Scope + metric name + instrument + datapoint attributes
Collector   : Resource/Scope may be altered by processors; conversions may alter temporality
Prometheus  : Final __name__ + labels define series; storage timestamps/values
Grafana     : Query expression + datasource/time range + exemplar/trace link config
```

A defect in the **first layer** propagates all the way to dashboards even when the receiver is healthy. Good operational practice captures an **identity manifest and golden values** close to the source, then verifies hop by hop.

## 2. Series identity: OTel Resource/Scope vs Prometheus label set

### 2.1. Metric identity in OpenTelemetry

Per the OTel Metrics Data Model, a metric stream is bound to:

1. **Resource attributes** of the source (process/pod/service/cluster).
2. **Instrumentation Scope** (library/module name, version, optional schema).
3. **Metric name** and identifying properties such as point kind, unit, and intrinsic properties (monotonic/temporality).
4. **Data point attributes**—splitting the stream into distinct logical series.

`Description` is not an identifying attribute; even so, changing descriptions can alter HELP metadata during translation.

### 2.2. Identity in Prometheus

In Prometheus, time series are distinguished by:

```text
__name__ = "demo_requests_total"
job      = "web/checkout"
instance = "checkout-0"
route    = "/checkout"
status   = "success"
```

Every label plus metric name forms **one identity**. Changing `instance` or `route` starts a new series; collapsing two distinct sources into the same label set triggers duplicates/out-of-order errors or false Counter resets.

**Prometheus does not treat OTel Scope/Resource as separate identity objects inside traditional TSDB series.** Translation must map distinguishing attributes onto names/labels/metadata that can be queried.

### 2.3. Source → destination mapping table

| OTel field | Example | Common Prometheus mapping | Risk |
|---|---|---|---|
| Resource `service.name` | checkout | `job`, possibly with `service.namespace` | Two services sharing a name across namespaces merge |
| Resource `service.namespace` | web | `job="web/checkout"` | Dropping namespace causes collisions |
| Resource `service.instance.id` | checkout-0 | `instance="checkout-0"` | Two Pods sharing instance ID → double writer |
| Resource `k8s.cluster.name` | lab-eu | `target_info.k8s_cluster_name` or promoted label | Querying raw series expecting label that lives only on info |
| Resource `k8s.pod.name` | checkout-0 | `target_info.k8s_pod_name` or promoted label | Pod name churn; high cardinality if promoted broadly |
| Scope `name`/`version` | otel.demo/1.0 | `otel_scope_name`/metadata per exporter | Dropping Scope merges two identically named instruments |
| Metric `demo.requests` | Counter | `demo_requests_total` (default suffixed translation) | Wrong naming strategy, metric name collisions |
| DP attribute `route` | /checkout | `route="/checkout"` | Attaching raw URLs or `request_id` → cardinality spike |
| DP attribute `status` | success | `status="success"` | Dropping label merges successes and errors |

This is an **example mapping**, not an invariant formula across all Collector versions. Always inspect actual **`seriesLabels`** in Prometheus.

### 2.4. Resource attributes do not automatically become labels on every metric

In the **Prometheus OTLP receiver**, resource attrs are not all promoted onto metric labels by default; unpromoted attributes appear on `target_info`. Given complete OTel Resource info, Prometheus derives:

```text
service.name        = checkout
service.namespace   = web
service.instance.id = checkout-0

→ job="web/checkout", instance="checkout-0"
```

`k8s.cluster.name` may reside on `target_info` as `k8s_cluster_name`, yet querying `demo_requests_total{k8s_cluster_name="lab-eu"}` **returns empty** unless that resource attribute was promoted.

### 2.5. `target_info` is metadata, not a request Counter

Prometheus example:

```text
target_info{
  job="web/checkout",
  instance="checkout-0",
  k8s_cluster_name="lab-eu",
  k8s_pod_name="checkout-0",
  deployment_environment_name="staging"
} 1
```

It describes the Resource; its value `1` is not a request count. When verifying, check separately:

- Does `target_info` carry the right labels?
- Do metric datapoints (Counter/Gauge/histogram) carry `job`/`instance` for joining?
- Is there **exactly one valid `target_info` per `job`/`instance` pair** at query time?
- Are stale/overlapping entries present when resource attrs change?

### 2.6. Scope can be a piece of identity lost during conversion

Suppose:

```text
Scope A: payments.sdk@1.0 → metric cache.misses (route=/checkout)
Scope B: gateway.sdk@2.0  → metric cache.misses (route=/checkout)
```

If a Collector exporter drops Scope labels and both translate to `cache_misses_total` with identical job/instance/route, **two previously distinct streams collide**.

Collector Prometheus exporter docs describe `without_scope_info`. Only enable it once the team has **proven metric names are unique** or identity is preserved elsewhere—never turn it on casually just to trim labels.

### 2.7. Single-writer rule

The OpenTelemetry metrics specification requires each metric stream to have **one logical writer**. Two Pods sharing `service.instance.id="checkout"` and identical DP attrs map to **one** Prometheus identity, causing jumping values or out-of-order errors.

Distinguish:

- **Two application instances:** need distinct `instance`/Resource identities.
- **Two Collector replicas forwarding identical data:** must not pump duplicate writes to the receiver without an explicit HA/dedup design.
- **Two HA Prometheus instances scraping the same endpoints:** rely on backend HA/replica labels and query dedup, never just stripping `replica`.

Never treat `out_of_order_time_window` as HA dedup: it lets out-of-order samples ingest within a window, **without deciding which writer is authoritative**.

## 3. Building a “golden dataset” before integrating

### 3.1. Why do you need known ground-truth data?

Looking only at a running production dashboard gives no ground truth for whether Counter 1000 is **accurate or doubled**. With a controlled canary workload, you know the exact event counts, timestamps, label sets, and trace contexts expected.

A golden dataset is an immutable table for **one test run** and **one instrumentation/translation version**. It needs no sensitive data—use synthetic values, test trace IDs, and lab services.

### 3.2. Illustrative golden dataset

For a single instance `checkout-0`, cumulative Counter:

| UTC Timestamp | OTel metric | DP labels | Value | Notes |
|---|---|---|---:|---|
| 10:00:00 | `demo.requests` | route=/checkout, status=success | 100 | Monotonic cumulative Sum |
| 10:01:00 | `demo.requests` | route=/checkout, status=success | 160 | +60 events in 60s |
| 10:02:00 | `demo.requests` | route=/checkout, status=success | 220 | +60 more events |
| 10:00:00 | `demo.queue.depth` | queue=payments | 12 | Gauge, dimensionless |
| 10:01:00 | `demo.queue.depth` | queue=payments | 9 | Gauge drops by 3 |
| 10:02:00 | `demo.queue.depth` | queue=payments | 15 | Gauge rises by 6 |

Timestamps are **illustrative placeholders**, not current clock times. Real OTel points use nanosecond timestamps, whereas Prometheus APIs express Unix seconds (float) or milliseconds in wire/storage formats.

### 3.3. Histogram golden sample

Inside one cumulative histogram point with 100 observations and **OTel per-bucket counts**:

```text
OTel explicit bounds (seconds): [0.1, 0.3]
OTel bucket_counts:              [40, 50, 10]
                                  ≤0.1  (0.1,0.3]  >0.3
count:                           100
sum:                             17.3 seconds
```

When translated to a **classic Prometheus histogram**, expected result:

```text
demo_request_duration_seconds_bucket{le="0.1"}   40
demo_request_duration_seconds_bucket{le="0.3"}   90
demo_request_duration_seconds_bucket{le="+Inf"} 100
demo_request_duration_seconds_count             100
demo_request_duration_seconds_sum               17.3
```

**Crucial note:** OTel bucket counts are **per-bucket**, while classic Prometheus `_bucket` counts are **cumulative upper bounds**. Therefore 40, 50, 10 become 40, 90, 100; never copy 40, 50, 10 directly or sum 40+90+100 as the observation count.

These numbers apply **at the same timestamp and label set**; in Prometheus, each `le` forms its own series with corresponding timestamps.

### 3.4. Exemplar golden sample

A latency measurement `0.27s` in the histogram within a sampled span context:

```text
exemplar.value:       0.27
exemplar.time:        10:01:24 UTC (test timestamp)
exemplar.trace_id:    4d2f8a2f34b83fc4fb8b39fbb2a58242
exemplar.span_id:     7bc91ae32f0d987a
exemplar.metric:      demo.request.duration (same resource + attrs)
exemplar.bucket:      ≤0.3s in corresponding classic histogram
```

When the path supports exemplars, expect it attached to the **matching histogram series**, while the trace backend stores the **matching trace ID** with inspectable spans. **Not every measurement emits an exemplar**: SDKs use sampling filters/reservoirs, and exporters may cap exemplar counts.

### 3.5. Per-field verification contract

| Field | Expected invariant | Method |
|---|---|---|
| Source identity | `web/checkout` + `checkout-0`, not merged with another pod | Prometheus `/api/v1/series` + `target_info` |
| DP labels | `route`/`status` retain meaning and allowed values | Exact set diff across series labels |
| Metric name | Follows agreed translation policy | `/api/v1/label/__name__/values` and instant query |
| Counter | Cumulative values 100→160→220 or approved conversion | Raw samples / range query / `increase`/`rate` |
| Gauge | 12→9→15 at accurate timestamps | Raw range query, do not blindly apply `rate` |
| Histogram | `_count=100`, `_sum=17.3`, buckets 40/90/100 | Query family by `le` and metadata |
| Unit | Histogram is in seconds; not scaled twice | Unit contract + sample values |
| Exemplars | Sample value, timestamp, trace/span ID on right series | `/api/v1/query_exemplars` or backend API |
| Trace link | Looking up trace ID in tracing backend succeeds | Grafana Explore link or trace backend API |
| Data completeness | Expected points all arrive, zero duplicates | Timestamp/value multiset diff |

### 3.6. Using two tables: before and after

**Table A — OTLP before Collector transformations**:

```text
resource_id | scope | otel_name | type | temporality | unit |
datapoint_labels | start_time | point_time | value | exemplar_ids
```

**Table B — Prometheus after ingestion**:

```text
__name__ | final_labels | sample_timestamp | sample_value |
metadata_type | exemplar_seriesLabels | exemplar_labels | exemplar_timestamp
```

Compare **with semantic awareness**: OTel `demo.requests` and Prometheus `demo_requests_total` are an expected rename; numeric values and labels still must match. Never require identical strings across formats when translation intentionally renames them.

### 3.7. Latency, precision, and tolerance

Reasonable test tolerances:

- OTel timestamps have **nanosecond** resolution, whereas Prometheus samples typically use **millisecond** precision in many ingest/export paths. Compare timestamps with justified resolution/transport tolerance rather than raw string equality.
- Integer Counters/Gauges use **exact comparison** when unaggregated/unresampled. Floats and histogram sums use a small tolerance, documented for floating-point rounding.
- PromQL `rate`/`increase` apply **extrapolation** across windows and missing samples; do not expect exact raw `end - start` at window edges.
- Collector batch/export intervals and network latency delay sample arrival. Query after a measured **settle window** instead of asserting data loss milliseconds after emitting.

## 4. Three integration paths and where to gather evidence

### 4.1. Path A — SDK OTLP/HTTP directly into Prometheus

```text
OTel SDK
  │ OTLP HTTP/protobuf POST /api/v1/otlp/v1/metrics
  ▼
Prometheus OTLP receiver
  │ translates name/resource/temporality
  ▼
Prometheus TSDB → PromQL / exemplar API
```

Pros: fewer hops, fewer transformation points. Cons: SDK must reach the Prometheus receiver, push endpoint needs hardening, retry/backpressure rests on the SDK, and there is no Collector for central policies. Prometheus ingests **OTLP metrics**, not OTLP traces.

### 4.2. Path B — SDK → Collector Prometheus exporter → Prometheus scrape

```text
SDK → Collector OTLP receiver
             │ processors
             ▼
      Prometheus exporter
        GET /metrics (pull)
             │
             ▼
         Prometheus scrape
```

Pros: aligns with Prometheus's pull model and scrape target/discovery tooling. Check on the collector exporter:

- Where `endpoint` listens, e.g. `:8889`.
- `enable_open_metrics` for exporting exemplars (per current exporter docs).
- Mapping of `job`/`instance`/`target_info` and Scope labels.
- Classic vs native histogram exposition support.
- `metric_expiration`/`send_timestamps` and behavior when the source stops sending.

Note the Collector exporter can multiplex metrics **from many resources** onto one `/metrics` endpoint: Prometheus scrape target `instance=collector:8889` **cannot substitute for** Resource `service.instance.id` unless identity is mapped properly.

### 4.3. Path C — SDK → Collector → Prometheus Remote Write

```text
SDK → OTLP → Collector
                   │
                   ▼
         prometheus_remote_write exporter
                   │
                   ▼
           Remote Write receiver
                   │
                   ▼
           Backend storage/query
```

Pros: Collector handles retry/queue/batching policies and fans out cleanly to remote-write-compatible backends. Check:

- Receiver enables the **remote-write endpoint** with a compatible protocol.
- Resource promotion/translation/exemplar support in that exact exporter version.
- Counter temporality and histogram/native histogram format support.
- Partial rejections, queues/WAL, duplicate requests, and out-of-order handling.

`/api/v1/write` (remote write) **differs** from `/api/v1/otlp/v1/metrics` (OTLP HTTP) in payload/schema. Never POST OTLP JSON/protobuf to a remote-write endpoint treating the two APIs as interchangeable.

### 4.4. Comparison table by verification needs

| Requirement | OTLP into Prometheus | Collector Prom exporter | Collector Remote Write |
|---|---|---|---|
| Protocol to Prometheus | OTLP/HTTP | HTTP Prometheus/OpenMetrics scrape | Prometheus Remote Write |
| Who initiates transfer? | SDK/Collector push | Prometheus pull | Collector push |
| Where metric names translate | Prometheus OTLP receiver | Collector exporter + scrape | Collector remote write translator |
| Where Resource maps | Prometheus OTLP receiver | Collector exporter, `target_info`/labels | Collector remote-write exporter |
| Exemplars | Per OTLP receiver/TSDB support | Requires exporter/format support, typically `enable_open_metrics` | Per exporter/protocol/backend version |
| Debug transport | HTTP OTLP response + server logs | Targets `up`/lastError | Exporter queue/retry + receiver |
| Identity risk | Missing `job`/`instance`, resource collisions | One exporter serving multiple resources | Multi-writer/HA labels, dropped identity |

**Never choose an integration path merely because “metrics showed up”.** Choose based on identity, data types, exemplars, SLO latency, authentication, and backend compatibility.

## 5. Direct OTLP/HTTP: URL, receiver, and verifiable configuration

### 5.1. Enabling the OTLP metrics receiver on Prometheus

Per official Prometheus docs, the OTLP HTTP receiver is **off by default**; enable via:

```bash
# Lab only; production requires external auth/TLS/network controls.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=:9090 \
  --web.enable-otlp-receiver
```

Exposed endpoint:

```text
POST http://prometheus:9090/api/v1/otlp/v1/metrics
Content-Type: application/x-protobuf
Body: OTLP ExportMetricsServiceRequest protobuf
```

Do not test with `curl -X POST -d 'hello'` and assume the server is broken when it returns 400: that body is not valid OTLP protobuf. Use a properly configured SDK/Collector or verified test OTLP producer.

### 5.2. Easily misconfigured URL rules

Per the **OTLP Exporter specification**, the two environment variables behave differently:

```bash
# A: Generic base URL; SDK appends /v1/metrics.
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp

# Resulting metrics URL:
# http://prometheus:9090/api/v1/otlp/v1/metrics
```

Or:

```bash
# B: Per-signal metrics endpoint MUST be the FULL URL;
# SDK does NOT append /v1/metrics per OTLP spec.
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp/v1/metrics
```

**Documentation cross-check note:** Some older guides/SDK examples set `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` to the base URL relying on SDK behavior; **current standard rules** state the signal-specific variable uses the **URL as-is**, while only generic `OTEL_EXPORTER_OTLP_ENDPOINT` appends `/v1/metrics`. Verify your actual implementation/version; if requests hit `/api/v1/otlp` and return 404, check this first.

### 5.3. Do not send gRPC to the HTTP receiver

OTLP/gRPC usually listens on port 4317 on the Collector; OTLP/HTTP usually uses 4318 on the Collector, whereas **Prometheus's built-in OTLP endpoint is an HTTP path on Prometheus's web listener**. If an SDK defaults to gRPC and you point it at `http://prometheus:9090/api/v1/otlp/v1/metrics`, connections/protocols fail.

Keep aligned:

```text
Exporter protocol = http/protobuf
Receiver listener = Prometheus HTTP web port
Receiver path     = /api/v1/otlp/v1/metrics
Auth/security     = ingress/proxy/TLS per design
```

### 5.4. Server configuration for resource attributes

Excerpt of `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

otlp:
  # Keep default suffixed name translation strategy in the lab:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name
  keep_identifying_resource_attributes: true
```

Key points to remember:

- This configures **Prometheus's OTLP receiver**, not Collector `processors`.
- `promote_resource_attributes` adds chosen resource attributes onto every metric series, **increasing cardinality** and creating new identities.
- `keep_identifying_resource_attributes` retains identifying resource attrs on `target_info` alongside `job`/`instance` mapping for auditing; verify behavior per version.
- Never promote all resources in production just for convenient querying: `container.id`, `process.pid`, `pod.uid` churn rapidly.
- `translation_strategy` dictates metric/label naming; changing it is a **schema/identity change** requiring migration testing.

### 5.5. Out-of-order ingestion window

OTel Collector batching/retries or multiple replicas can deliver samples to Prometheus slightly out of order. The Prometheus guide illustrates:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

This allows ingesting **some late samples**, yet:

- Does not fix two logical writers pushing to the same series.
- Does not guarantee duplicate timestamps are accepted.
- Does not prevent delta Counters from mis-accumulating on replays/duplicates.
- Does not accept timestamps far in the future or mismatched receiver configs.
- Adds resource overhead/complexity; size production windows from measured latency.

### 5.6. Using the OTLP receiver does not make Prometheus store traces

This Prometheus receiver accepts **OTLP Metrics**, not `/v1/traces` or `/v1/logs`. For users to click an exemplar through to a trace, the SDK/Collector needs a **separate traces pipeline** to Tempo, Jaeger, or a compatible backend.

```text
Metrics: SDK → Prometheus OTLP receiver → TSDB/exemplars
Traces : SDK → Collector/trace receiver → Tempo/Jaeger
                                         ▲
                         exemplar.trace_id lookup
```

Having `trace_id` on an exemplar **without shipping traces to a tracing backend** still leaves trace lookups failing.

## 6. Intermediary Collector: preserving vs transforming data

### 6.1. The Collector is not just a passive “pipe”

The Collector runs **receivers → processors → exporters** wired in `service.pipelines`. A metrics pipeline can add resource attrs, strip labels, rename metrics, batch, filter, or convert temporality.

```mermaid
flowchart LR
  A["SDK OTLP"] --> B["Collector otlp receiver"]
  B --> C["memory_limiter / resource / transform / batch"]
  C --> D["OTLP HTTP exporter"]
  C --> E["Prometheus exporter"]
  C --> F["Prometheus remote write exporter"]
  D --> G["Prometheus OTLP receiver"]
  E --> H["Prometheus scrape"]
  F --> I["Remote write receiver"]
```

**When wiring multiple exporters onto one pipeline**, never assume all three receive/preserve identical data: each exporter applies its own rules and protocol translation.

### 6.2. OTLP → OTLP HTTP Prometheus pipeline

Modern Collector example using current component name `otlp_http`:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus-lab:9090/api/v1/otlp

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/prometheus]
```

The OTLP HTTP exporter takes the **base endpoint** and appends `/v1/metrics` per component contract, targeting `http://prometheus-lab:9090/api/v1/otlp/v1/metrics`. If using `metrics_endpoint` (**full URL**) instead of `endpoint`, verify your Collector version's semantics.

**Version note:** older Collectors use `otlphttp` instead of `otlp_http`. Per the latest README, `otlphttp` is a deprecated old alias. Ensure your distro includes the chosen component and run dry-run config validation before deploying.

### 6.3. Processors adding Resource attributes and identity impact

Example resource processor:

```yaml
processors:
  resource/lab:
    attributes:
      - key: k8s.cluster.name
        value: lab-eu
        action: upsert
```

If every metric entering the Collector comes from **one** `lab-eu` cluster, this rule makes sense. If the Collector serves multiple clusters, it stamps the wrong source onto other clusters' series, corrupting `k8s_cluster_name` and cross-cluster queries.

**Rule:** only enrich Resource attributes when the pipeline holds **trustworthy per-source context**. Never apply a global `upsert k8s.cluster.name` on a shared multi-cluster Collector without separate routed pipelines.

### 6.4. Processors can delete “join keys”

Suppose a pipeline accidentally drops `service.instance.id`:

```text
SDK Resource:
  service.name=checkout
  service.namespace=web
  service.instance.id=checkout-0

Collector Resource processor:
  DELETE service.instance.id

Prometheus:
  job="web/checkout"
  instance="" or absent/other per exporter
```

If the Collector also receives `checkout-1`, both resources become **indistinguishable** in the backend and Counter values collide. Never delete identifying Resource attributes without supplying an equally unique substitute key.

### 6.5. Never change `service.instance.id` on every batch

`service.instance.id` must identify a **logical source**. OTel guides advise generating a unique ID at instance startup; changing it randomly **every export interval** or Collector hop spawns huge numbers of new time series and breaks `rate` continuity.

Model:

```text
instance start / restart → appropriate identity for new source
1 metric export interval → instance id stays unchanged
1 batch / 1 HTTP request → instance id stays unchanged
```

Whether picking Pod name/UID or UUID, account for single-writer rules, churn, and receiver dedup. Never attach `request_id`, `trace_id`, or `span_id` as labels on **every metric sample** for uniqueness—those IDs belong in exemplar/trace context, not primary time-series identity.

### 6.6. Batching changes arrival time, never rewrite measurement timestamps arbitrarily

Collector `batch` buffers datapoints to reduce HTTP request overhead. If measurements occur at 10:00:00 while the request reaches Prometheus at 10:00:30, the receiver should store the **OTLP point's sample timestamp** per semantics/flags rather than substituting transport arrival time in every case.

When verifying:

- Compare OTLP point `TimeUnixNano` against Prometheus sample timestamp.
- Record `StartTimeUnixNano` to track Counter resets/temporality.
- Allow an **end-to-end delivery delay** before asserting samples are present.
- If values appear shifted by one interval, inspect SDK export interval, Collector batch timeout, retries, and `query_range` evaluation step.

### 6.7. Retries/queues do not fix data semantics automatically

Collector exporters have retry/queue policies. A **retried** request can trigger duplicate delivery if the destination lacks idempotent/dedup handling; two Collector replicas pushing the same stream cause out-of-order arrivals.

What to check:

1. How many data points did the exporter actually send?
2. Were there failures, partial successes, drops, retry storms, or full queues?
3. Which samples did the receiver store, and at what timestamps?
4. Are there duplicate timestamps/series identities?
5. Was data ingested older than the acceptance window?

Enable `storage.tsdb.out_of_order_time_window` only when justified; it will not fix an app using the wrong metric unit or a Collector doubling Counters.

### 6.8. Logs/debug output must also protect data

Collector `debug` exporter or detailed logs print Resource attrs, metric labels, and exemplar trace IDs. Fine in labs, but in production:

- Never log tokens/secrets/PII.
- Limit debug verbosity and log retention.
- Redact sensitive fields.
- Account for CPU/log volume costs and sample data leakage.

**Trace IDs** are not credentials, yet they can link to traces holding sensitive data; do not expose them indiscriminately.

## 7. Collector `prometheus` exporter: preserving identity and exemplars on scrape

### 7.1. Pull exporter configuration

Per the Collector Prometheus exporter README, a minimal example:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus]
```

Prometheus scrape:

```yaml
scrape_configs:
  - job_name: otel-collector-metrics
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["otel-collector:8889"]
```

`otel-collector` is a DNS placeholder. Across separate containers/clusters, Prometheus's `localhost` is not the Collector's `localhost`.

### 7.2. Why is `enable_open_metrics` needed for exemplars?

Current Collector Prometheus exporter docs state:

> Exemplars are only exported in the OpenMetrics format.

In other words, if the exporter serves Prometheus text format without exemplars, `_bucket`/`_count`/`_sum` still show **accurate numbers** while `/api/v1/query_exemplars` remains **empty**.

Verify:

1. `enable_open_metrics: true` is supported and enabled on the exporter.
2. Prometheus scrapes using **negotiated OpenMetrics format** (inspect response `Content-Type`).
3. OTel SDK/Collector actually populates exemplars on data points.
4. Exemplars belong to a metric type supported by the exporter, traverse the pipeline, and ingest cleanly.
5. Prometheus exemplar storage/querying is enabled/supported on the target version.

Current exporter docs state OpenMetrics exemplars are supported primarily for **histograms and monotonic sums (Counters)**; **native histogram exemplars are not yet supported** by that exporter as of the checked documentation. Never assume “native histogram scraped cleanly” means “native histogram exemplars arrived too”.

### 7.3. Inspecting raw `/metrics` with content negotiation

Conditional lab check:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://otel-collector:8889/metrics
```

Check:

- `Content-Type: application/openmetrics-text; version=1.0.0...` when the server negotiates OpenMetrics.
- `# TYPE`, `# UNIT` (if present), and series lines.
- Exemplar notation trailing a sample like `# {trace_id="...",span_id="..."} value timestamp` when emitted.
- `# EOF` per OpenMetrics 1.0.

**Absence of exemplar notation is not automatically an exporter bug**: the instrument/canary might not have produced a sampled trace, the exemplar reservoir might not have picked that observation, the pipeline dropped it, or the version does not support that case.

### 7.4. `target_info` and Scope info

The Collector `prometheus` exporter generates `target_info` for resource attrs and `otel_scope_info`/Scope labels depending on version. Query:

```promql
target_info

# Query only if the exporter actually emits this metric:
otel_scope_info
```

When a Collector multiplexes multiple Resources:

```text
checkout-0 → target_info{job="web/checkout",instance="checkout-0",...}
checkout-1 → target_info{job="web/checkout",instance="checkout-1",...}
```

If both resource points lack unique identity and map to identical `job`/`instance`, two sources collide even though scrape target `otel-collector:8889` is a **single** endpoint.

### 7.5. `resource_constant_labels` and the promote-all trap

Newer exporters provide `resource_constant_labels` to select resource attrs copied onto metrics; `resource_to_telemetry_conversion.enabled` is marked **deprecated** in docs.

Directional example:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: true
    resource_constant_labels:
      included:
        - k8s.cluster.name
        - deployment.environment.name
```

Use only after confirming component version/field support. Attribute keys normalize per escaping strategy to labels like `k8s_cluster_name`. Avoid blasting `service.instance.id`/`process.pid`/all tags across every series if queries do not need them.

### 7.6. `send_timestamps` and the scrape timestamp issue

The Collector exporter offers `send_timestamps`, documented as `false` by default. When false, Prometheus assigns **scrape time** to fetched exposition samples rather than original OTLP point timestamps.

Therefore, if a golden test compares **exact timestamps** from SDK to Prometheus over a pull exporter:

- Check exporter `send_timestamps` and parser/format behavior.
- Allow tolerance proportional to the scrape interval.
- Do not conclude “timestamps broke” when the architecture intentionally assigns scrape time.
- For golden timing tests needing exact event timestamps, prefer OTLP push or supported timestamp forwarding (after checking stale/out-of-order risks).

### 7.7. `metric_expiration` and missing data

Exporter `metric_expiration` sets how long metrics continue being exposed without upstream updates (documented default `5m`). If the SDK stops sending, Prometheus keeps scraping **stale last values** for a while before series vanish/expire.

Never look solely at `up{job="otel-collector-metrics"}=1` and conclude the `checkout` app is still sending metrics. `up` proves only that the **Collector exporter endpoint is healthy**, not that the `checkout` Resource is sending fresh data.

### 7.8. Native histograms and uneven exemplar support

Collector Prometheus exporter README documents converting OTel ExponentialHistogram to native histograms, though scraping may require configuring Prometheus to accept protobuf/native histogram formats for your version. It also warns **native histogram exemplars are not yet supported** via this exporter.

Acceptance must separate:

- Did the **native histogram sample** arrive?
- Are **histogram count/sum/distribution** accurate?
- Did **native histogram exemplars** transfer? (May be **NOT_SUPPORTED** depending on version.)

Never mark `EXEMPLAR_PASS` for a path officially unsupported by the exporter.

## 8. Remote write exporter and differences from OTLP receiver

### 8.1. Directional configuration

Current Collector exporters use the name `prometheus_remote_write` in newer versions:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  prometheus_remote_write:
    http:
      endpoint: https://remote.example.invalid/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [prometheus_remote_write]
```

This is an **illustrative config** requiring authentication/TLS, queue policy, distro verification, and receiver compatibility. Some Collector versions use alias `prometheusremotewrite` and top-level `endpoint`; follow the API reference for your exact version.

### 8.2. Enable the right receiver

If the receiver is a **Prometheus server**:

- `--web.enable-remote-write-receiver` opens `/api/v1/write` for Prometheus Remote Write.
- `--web.enable-otlp-receiver` opens `/api/v1/otlp/v1/metrics` for OTLP HTTP.

These two flags/paths **are not interchangeable**; Prometheus's built-in remote write receiver is useful for **labs/integration** rather than substituting for a dedicated large-scale remote storage backend.

### 8.3. `remote_write_queue` differs from `sending_queue`

The new remote write exporter README explains it uses its own **`remote_write_queue`**; never assume exporterhelper `sending_queue` from another OTLP exporter behaves identically. Enabling WAL/queues also introduces limits, retries, and drop/expiry behaviors that must be monitored.

An exporter confirming successful request delivery does not prove **accurate unique logical time series** when duplicate senders or label collisions exist.

### 8.4. Resource labels on remote write

Prometheus Remote Write carries **Prometheus label sets**; Resource/Scope are not native objects in remote-write v1 like in OTLP. The Collector translator may:

- Map `service.name`/`service.namespace`/`service.instance.id` to `job`/`instance`.
- Emit `target_info`.
- Promote select resource attributes.
- Attach metadata/scope labels depending on version/protocol.

If one path uses direct OTLP and another uses the remote write translator into **one backend**, final names/labels may differ. Never assume both sources share an identical schema just because both came from one SDK.

### 8.5. Exemplars with remote write

Prometheus Remote Write formats support exemplars **depending on protocol version/implementation**. Verify:

- Do OTel source points still carry exemplars after processors?
- Does that exporter version encode exemplars for the given metric type?
- Does the receiver ingest/store/query exemplars?
- Do truncation/retries/limits strip exemplars?

Never assume `prometheus_remote_write` delivered exemplars simply because `_bucket` arrived cleanly.

### 8.6. Multi-backend consistency

If a Collector fans out to OTLP receiver A and Remote Write receiver B, both backends might store:

```text
A: demo_requests_total{job="web/checkout",instance="checkout-0",...}
B: demo_requests_total{job="web/checkout",instance="checkout-0",...}
```

or show **differences** in unit suffixes, scope, resource promotion, timestamps, or native histograms. Catch those in golden contract tests. Every path can look “healthy” at the network layer while **diverging in queries**.

## 9. Verifying metric names, units, and translation strategies

### 9.1. Metric name changes per rules are not errors

OTel names following semantic conventions typically contain dots:

```text
http.server.request.duration
```

Under `UnderscoreEscapingWithSuffixes` for a Histogram in seconds, expect the classic family:

```text
http_server_request_duration_seconds_bucket
http_server_request_duration_seconds_sum
http_server_request_duration_seconds_count
```

**Do not assume** every Histogram export creates `_bucket`. ExponentialHistogram can convert to a Prometheus native histogram depending on protocol/version.

### 9.2. Four translation strategies in Prometheus OTLP docs

| Strategy | Escaping | Type/unit suffix | What to verify |
|---|---|---|---|
| `UnderscoreEscapingWithSuffixes` | Classic underscores | Yes | Query `_seconds`/`_total` names |
| `UnderscoreEscapingWithoutSuffixes` | Classic underscores | No | Collisions across differing types/units |
| `NoUTF8EscapingWithSuffixes` | Keeps dots/UTF-8 | Yes | Quoted metric names in PromQL |
| `NoTranslation` | Unchanged names | No | Watch metric name collisions and migrations |

Older versions may not support all options. After changing strategy, run `promtool check config`, inventory metric names, and run real queries.

### 9.3. Query syntax for metric names that are not classic identifiers

```promql
# Classic name, legacy syntax:
http_server_request_duration_seconds_count

# Dotted/UTF-8 name, use quoted selector:
{"http.server.request.duration"}

# Dotted label names must also be quoted:
{"http.server.request.duration", "http.request.method"="GET"}
```

Prometheus 3.x supports UTF-8, yet you cannot write dotted OTel names as bare classic identifiers.

### 9.4. Changing translation strategy is a schema change

If dashboards previously queried `demo_requests_total`, switching to `NoTranslation` creates `demo.requests`. Old data in the backend **is not automatically renamed**. To migrate:

1. Capture the inventory of old metric names and labels.
2. Audit affected dashboards, recording/alerting rules, and Grafana variables.
3. Identify name collisions across differing types/units.
4. Canary across two versions or two isolated sources to compare expected values.
5. Execute scheduled query migration and rollback without double-counting during dual-writes.

### 9.5. Units must be evaluated alongside values

```text
OTel latency unit = s:   observation 0.25  → 0.25 seconds.
OTel latency unit = ms:  observation 250   → 250 milliseconds.
```

250 is not equal to 0.25 if units are ignored. If a translator renames `_milliseconds` to `_seconds` without scaling numeric values properly, dashboards skew latency by 1000×.

**Contract to verify:** metric name + type + unit + data-point value scaling + temporality.

### 9.6. Collisions when dropping suffixes

```text
demo.operation.duration [s]  Histogram
demo.operation.duration [ms] Gauge
```

OTel distinguishes them by type/unit, whereas Prometheus series identity relies primarily on `__name__` + labels. Using `NoTranslation` when both share identical names and labels creates schema conflicts. Never select `NoTranslation` purely for aesthetics without auditing first.

### 9.7. Metadata does not replace real numbers

Prometheus's metadata API can return type/help/unit, yet metadata may be missing or stale across Collector/remote hops. Verify raw series values/timestamps and source instruments rather than trusting `type=counter` in the API alone.

```bash
curl -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=demo_requests_total'
```

## 10. Verifying Resource attributes, labels, and `target_info`

### 10.1. Inspecting actual series label sets

```bash
curl -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=demo_requests_total{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:10:00Z'
```

Timestamps are illustrative. The `series` API returns label sets seen within the range; it **does not** prove samples exist at every point. Use `query_range`/raw samples to check numbers and timestamps.

### 10.2. Comparing `job`/`instance` against OTel Resource

Source:

```yaml
service.name: checkout
service.namespace: web
service.instance.id: checkout-0
```

Expected mapping through standard OTLP receivers:

```text
job      = web/checkout
instance = checkout-0
```

If you see `job="checkout"`, `instance="otel-collector:8889"`, you may accidentally be querying **Collector self-metrics** or scrape relabeling overwrote identity. Trace the true source. A Collector serving multiple services must never collapse their distinguishing identities.

### 10.3. Promoted labels and `target_info`

```yaml
otlp:
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name
```

When promoted, metrics carry `k8s_cluster_name="lab-eu"`. When unpromoted, that Resource sits on `target_info` rather than **every metric time series**.

Example:

```promql
# May be empty if the resource attribute was not promoted:
demo_requests_total{k8s_cluster_name="lab-eu"}

# Inspect metadata:
target_info{job="web/checkout",instance="checkout-0"}
```

### 10.4. Joining `target_info` via identifying labels

```promql
rate(demo_requests_total[5m])
* on (job, instance) group_left(k8s_cluster_name)
target_info
```

Prerequisites:

- `job`/`instance` actually align across both metric families.
- At most one `target_info` matches each input series at query time.
- `target_info` has value 1 so multiplication leaves `rate` unchanged.
- If resource attrs churn leaving two `target_info` versions inside the lookback window, raw joins fail with multiple matches.

### 10.5. Prometheus `info()`: experimental per guide

```promql
info(
  rate(demo_requests_total[5m]),
  {k8s_cluster_name=~".+"}
)
```

Prometheus docs introduce `info` under `--enable-feature=promql-experimental-functions` in supporting versions. It selects the latest metadata to prevent join errors after Resource changes; do not use if unsupported by your running binary.

### 10.6. Missing label, empty string, and wrong value are three different bugs

```text
Missing k8s_cluster_name → check target_info and promotion config.
k8s_cluster_name=""      → check Resource/processor generating empty values.
k8s_cluster_name="lab-us" → check cluster routing/enrichment errors.
```

Never paper over corrupted source identities using PromQL `label_replace`.

### 10.7. Collisions after underscore escaping

```text
OTel attribute A: k8s.cluster.name
OTel attribute B: k8s_cluster_name
```

When both normalize to `k8s_cluster_name`, translators handle the collision per spec/implementation. Audit collisions prior to ingestion; never let two semantically distinct keys map to the same Prometheus label.

### 10.8. Promoting Resource attributes causes series churn

Promoting `service.version` or `k8s.pod.name` helps filtering, yet rollouts generate new label sets whenever versions/pods change. Costs include extra active series churn, recording/alert selector updates, `rate` gaps across restarts, and overlapping `target_info` versions.

Promote only attributes needed to split/filter queries; keep secondary descriptive metadata in `target_info` instead of repeating it on every metric.

### 10.9. Table distinguishing multiple instances

| OTel Resource | Expected job | Expected instance | Correct outcome |
|---|---|---|---|
| checkout Pod A | web/checkout | checkout-0 | Distinct Counter A |
| checkout Pod B | web/checkout | checkout-1 | Distinct Counter B |
| payment Pod A | web/payment | payment-0 | Distinct Job |
| checkout staging | web/checkout | checkout-staging-0 | Environment/cluster/tenant distinct enough to avoid collisions |

If prod and staging share `job+instance` without promoting environment/cluster or separating tenants, the backend merges them as **the same series**. `target_info` alone cannot separate two already-collided data streams.

## 11. Counter: temporality, monotonicity, resets, and duplicate writers

### 11.1. An OpenTelemetry Sum is not automatically a Prometheus Counter

OTel `Sum` has key properties:

- `IsMonotonic=true` + cumulative temporality generally maps to a Prometheus Counter.
- `IsMonotonic=false` has non-monotonic semantics, typically mapped to a Gauge; never blindly run `rate()` as if it were a Counter.
- `AggregationTemporality=DELTA` differs from `CUMULATIVE` even on the same instrument and unit.

Never assume Counter semantics just because a metric name contains `requests`. Check the source instrument and translator.

### 11.2. Golden cumulative Counter

```text
10:00:00  100
10:01:00  160
10:02:00  220
```

Across endpoints t=10:00 and 10:02:

```text
Raw increase = 220 - 100 = 120 events
Mean rate    = 120 events / 120s = 1 event/s
```

PromQL:

```promql
rate(demo_requests_total{instance="checkout-0"}[5m])
increase(demo_requests_total{instance="checkout-0"}[5m])
```

**Do not assert `increase[5m]=120`** when the golden dataset spans only 2 minutes of points: `rate`/`increase` extrapolate across the window. To audit exact raw differences, inspect raw timestamps/values and confirm zero resets or missed samples.

### 11.3. Golden delta Counter

OTel producer emits:

```text
10:00–10:01  60 events
10:01–10:02  60 events
```

If the receiver mistakes both deltas for cumulative Counter values `60,60`:

```text
raw difference = 0
rate(...) ≈ 0/s
```

Wrong numbers despite requests succeeding! Stateful **delta→cumulative conversion** is needed, yielding a cumulative sequence like `60,120` for the same logical writer from the right baseline.

### 11.4. Delta conversion depends on path and version

Prometheus guides describe experimental `otlp-deltatocumulative`:

```bash
# Use only with binaries verified to support the flag and tested end-to-end.
prometheus \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative \
  --config.file=/etc/prometheus/prometheus.yml
```

A Collector can also run a delta-to-cumulative processor; however:

- Place **only one conversion** per source stream.
- Conversion must track previous delta windows, start timestamps, and resets.
- Stateful processors lose state on restart, causing resets or gaps.
- Multi-replica Collectors require single-writer affinity for stateful conversion.
- When backends/exporters require cumulative and the SDK can emit cumulative natively, that is often simpler.

Never insert conversion arbitrarily if the source is already cumulative; never use PromQL `sum()` on deltas imagining that handles temporality.

### 11.5. Start timestamps and legitimate resets

```text
10:01:00 start=09:55:00 value=160
10:02:00 start=10:01:30 value=12   (instance restart)
```

Prometheus Counters handle resets in `rate` when values drop. Yet `160→12` can come from:

- Legitimate process restart.
- Delta converter state reset.
- Two sources colliding on `service.instance.id`.
- Out-of-order sample arrival.
- Broken instrument/SDK semantics.

To tell them apart, inspect `StartTimeUnixNano`/process startup times, logs, and Resource identity—**never** assume every reset is benign or every reset is a bug.

### 11.6. Multi-writer makes Counters look like constant resets

Two Pods A/B sharing `job+instance`, interleaved values:

```text
t0: Pod A → 120
t1: Pod B → 5
t2: Pod A → 140
t3: Pod B → 8
```

The receiver sees a single time series dropping repeatedly, severely skewing `rate`. Fix identity (`service.instance.id` and cluster/tenant labels where needed) instead of widening `out_of_order_time_window`.

### 11.7. Out-of-order samples vs duplicate samples

```text
Arrival sequence:
  t=10:02 v=220
  t=10:01 v=160   ← out-of-order
  t=10:02 v=221   ← same timestamp different value
```

An out-of-order window admits late points within bounds, yet **cannot pick a “right” value** when identical timestamps arrive with conflicting values; investigate retries, collectors, and writer identity. Inspect receiver ingest errors/rejections alongside raw history.

### 11.8. Diagnostic Counter queries

```promql
demo_requests_total{job="web/checkout",instance="checkout-0"}

timestamp(demo_requests_total{job="web/checkout",instance="checkout-0"})

resets(demo_requests_total{job="web/checkout",instance="checkout-0"}[15m])

rate(demo_requests_total{job="web/checkout",instance="checkout-0"}[5m])

sum by (job) (
  rate(demo_requests_total{job="web/checkout"}[5m])
)
```

`timestamp` returns the timestamp of the sample selected by PromQL, not Grafana's current wall-clock time. `resets` alone is insufficient to prove a fault—check single-writer identity and logs.

### 11.9. Counter acceptance criteria

- [ ] OTel source metric type accurate and `IsMonotonic` consistent.
- [ ] Source temporality verified from **actual** SDK/exporter config.
- [ ] Delta-to-cumulative runs at only one designated hop.
- [ ] Each stream has one logical writer and stable `job/instance` identity over its lifetime.
- [ ] Raw cumulative points accurate or resets legitimate.
- [ ] Zero unexplained duplicate/out-of-order failed samples.
- [ ] `rate`/`increase` evaluated on windows with enough samples, not using extrapolation for exact-count audits.

## 12. Gauge: accurate timestamps and units matter more than “going up/down”

### 12.1. Golden Gauge

```text
10:00   demo.queue.depth = 12
10:01   demo.queue.depth = 9
10:02   demo.queue.depth = 15
```

This records queued items at each instant. `15-12=3` is the change in queue backlog, **not** the number of jobs enqueued or processed in two minutes.

### 12.2. Querying Gauges

```promql
demo_queue_depth{instance="checkout-0"}

avg_over_time(demo_queue_depth{instance="checkout-0"}[5m])

max_over_time(demo_queue_depth{instance="checkout-0"}[5m])

delta(demo_queue_depth{instance="checkout-0"}[5m])
```

`delta` applies window extrapolation for Gauges, so it does not always equal raw `last - first`. `deriv` computes linear-regression slope per second; never call `rate` on a Gauge just to get “queue speed”.

### 12.3. Why do latest values differ between OTLP and scrape?

With OTLP push, the SDK exports every 60s and Collector batches may add 10s. With a Prometheus scrape exporter pulled every 15s, Prometheus **re-scrapes the same OTel Gauge value** multiple times before the next update arrives.

```text
10:00:00 SDK exports Gauge 12
10:00:15 Prometheus scrapes Collector: 12
10:00:30 Prometheus scrapes Collector: 12
10:00:45 Prometheus scrapes Collector: 12
10:01:00 SDK exports Gauge 9
10:01:15 Prometheus scrapes Collector: 9
```

That is not **SDK** measurement duplication; the scraper simply stores repeated snapshots of the latest state. When comparing push vs pull across histograms/Counters, distinguish **measurement time vs scrape time**—never count Prometheus TSDB samples as application events.

### 12.4. Never let label normalization merge two Gauges

Two queues `queue="payments"` and `queue="fulfillment"` share metric name and instance; dropping `queue` merges them into one series. To get total queue depth, use:

```promql
sum by (job) (demo_queue_depth)
```

rather than stripping `queue` via `labeldrop` pre-ingest expecting the backend to sum them.

### 12.5. Missing Gauge is not zero

`demo_queue_depth=0` means the app reported an empty queue. **No series** can mean the SDK exporter is down, resources changed, labels were dropped, or data went stale. Never default missing data to 0 in dashboards if doing so hides outages.

## 13. Histogram: checking buckets, sum/count, and native conversion

### 13.1. One OTel Histogram and three Prometheus outcomes

An OTel Histogram carries `count`, `sum` (when provided), explicit boundaries, per-bucket counts, and temporality. In Prometheus it may become:

- **Classic histogram:** multiple float series `_bucket` with `le`, plus `_sum` and `_count`.
- **Native histogram:** single series holding histogram samples without classic `_bucket` labels.
- **Dropped/differently converted:** if protocol/exporter lacks support for type, temporality, or bounds.

Know the **actual** output form instead of running `histogram_quantile` against a non-existent family.

### 13.2. Converting per-bucket to cumulative buckets

Golden OTel:

```text
Bounds:       [0.1, 0.3] seconds
BucketCounts: [40, 50, 10]
count:         100
sum:           17.3 seconds
```

Classic Prometheus:

```text
le=0.1  → 40
le=0.3  → 40+50=90
le=+Inf → 40+50+10=100
count   → 100
sum     → 17.3
```

**All must share identical Resource/datapoint labels and timestamp.** Never compare buckets from `instance=checkout-0` with sum from `checkout-1`.

### 13.3. Classic histogram invariants

For valid buckets:

```text
bucket(smaller le) ≤ bucket(larger le) ≤ bucket(+Inf)
bucket(+Inf) = _count   (absent abnormal drops)
_count       ≥ 0
_sum         = sum of observations in the same unit
```

Histogram sum is not strictly monotonic if observations can be negative; `rate(_sum)` on signed histograms needs semantic validation. Latency is non-negative, so cumulative sum stays monotonic.

### 13.4. PromQL for classic histograms

```promql
# Requests/s from histogram count Counter:
sum by (job) (
  rate(demo_request_duration_seconds_count[5m])
)

# Mean latency (seconds) in window:
sum(rate(demo_request_duration_seconds_sum[5m]))
/
sum(rate(demo_request_duration_seconds_count[5m]))

# p95 latency:
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_request_duration_seconds_bucket[5m])
  )
)
```

Bucket boundaries determine quantile resolution. Never promise millisecond-exact p95 from coarse buckets; the result is an **estimate** from the distribution.

### 13.5. Never use `sum(_bucket)` to count observations

If cumulative buckets are `40,90,100`:

```text
40 + 90 + 100 = 230  (wrong as total observations)
```

`_count=100` is the observation count. `le="+Inf"` also normally equals count in classic histograms.

### 13.6. Native histograms from OTel ExponentialHistogram

OTel `ExponentialHistogram` uses exponential scales and bucket indexes. Prometheus native histograms have corresponding schemas/buckets; the compatibility spec defines mapping, yet **not every exporter/receiver path/version supports it completely**.

Example query on a native histogram:

```promql
histogram_count(rate(demo_request_duration_seconds[5m]))

histogram_sum(rate(demo_request_duration_seconds[5m]))

histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_request_duration_seconds[5m])
  )
)
```

This is a native histogram query, **without `le`**. Empty `_bucket` queries do not mean histograms were lost if data is stored natively.

### 13.7. Native histogram compatibility does not mean exemplar support

Collector Prometheus exporter README documents native histogram support, yet in the checked version **native histogram exemplars are not yet supported**. Split acceptance into three outcomes:

```text
NATIVE_HISTOGRAM_PRESENT
NATIVE_HISTOGRAM_NUMBERS_CORRECT
NATIVE_HISTOGRAM_EXEMPLAR_PRESENT_OR_NOT_SUPPORTED
```

Never mark “histogram + exemplar pass” simply because p95 queries work.

### 13.8. Histogram unit normalization

If an OTel histogram uses `ms` while the Prometheus family ends in `_seconds`, verify whether the exporter **actually scaled numeric values**. Compare a 250ms observation against 0.25s; inconsistent units skew mean and p95 by 1000×.

Check Unit metadata, name suffixes, sample values, bucket boundaries, and Grafana formatting—not just metric names.

### 13.9. Verify full families before signing off

| Classic histogram field | Question |
|---|---|
| `_bucket{le="..."}` | Are all boundaries and `+Inf` present? Labels consistent? |
| `_sum` | Right unit, same identity, accurate sum? |
| `_count` | Matches observation count and `+Inf` bucket? |
| Reset/temporality | Values cumulative or properly converted? |
| Exemplars | Attached to supported buckets/series? |
| Native output | If using native, do classic queries need migration? |

### 13.10. Histogram test across two Pods

If `checkout-0` has 100 observations and `checkout-1` has 80, querying:

```promql
sum by (job) (
  demo_request_duration_seconds_count{job="web/checkout"}
)
```

returns 180 **when both share the cumulative start period and query time**. To measure requests **over 5 minutes**, use `sum(rate(..._count[5m]))` or `sum(increase(..._count[5m]))`; never treat raw cumulative 180 as 5-minute traffic.

## 14. Exemplar: linking a specific measurement to trace context

### 14.1. What is an exemplar?

An OpenTelemetry exemplar is **a representative measurement retained from an aggregated set**, optionally carrying:

- Observed value (`value`).
- Observation timestamp (`time_unix_nano`).
- `trace_id` (if available).
- `span_id` (if available).
- `filtered_attributes`—measurement attributes stripped from time-series attributes during aggregation.

For example, a `0.27s` latency observation inside a sampled trace: the histogram aggregates counts/sums/buckets, while the exemplar provides a **link to one concrete request**.

### 14.2. Exemplars are not new time series

Never turn `trace_id` into a label across **all** histogram samples:

```text
BAD:
demo_request_duration_seconds_bucket{
  trace_id="4d2f...",
  route="/checkout",
  le="0.3"
}
```

Unique trace IDs per request cause massive cardinality explosion. The right way:

```text
Metric time series identity:
  __name__=demo_request_duration_seconds_bucket,
  route=/checkout, status=success, le=0.3,
  job=web/checkout, instance=checkout-0

Attached exemplar:
  value=0.27, time=..., trace_id=..., span_id=...
```

Trace ID is **exemplar label metadata**, not an ordinary metric series label.

### 14.3. Exemplars are “best-effort”, not “guaranteed on every point”

Per the OTel Metrics SDK spec:

1. `ExemplarFilter` selects **eligible** measurements.
2. `ExemplarReservoir` retains a **bounded subset** of nominated measurements.
3. Exporters vary in exemplar support per metric type/protocol.
4. Receivers/storage enforce retention, limits, and query rules.

Thus 100 requests and 100 histogram observations **do not mean** 100 exemplars. A window might hold only a few exemplars—or zero—depending on sampling and traffic.

### 14.4. `TraceBased`, `AlwaysOn`, `AlwaysOff`

The OTel Metrics SDK spec defines three filter choices:

| Filter | Eligibility condition | Notes |
|---|---|---|
| `TraceBased` | Measurement occurs in a context with a **sampled** parent span | Usually default per SDK spec; verify language/version |
| `AlwaysOn` | All measurements are eligible | Reservoir still bounds count; does not guarantee `trace_id` |
| `AlwaysOff` | No measurements eligible | Exemplar pipeline intentionally disabled |

For example, the Java SDK uses `otel.metrics.exemplar.filter=TRACE_BASED`, yet **property names and support levels** vary across languages/SDKs. Check docs before assuming any runtime honors the same flag.

### 14.5. Trace sampling affects exemplars

If a request lacks an active sampled span, `TraceBased` does not nominate an exemplar for that measurement (per semantics). Dropping trace sampling from 100% to 1% sharply cuts trace-linked exemplars **even while metrics remain unchanged**.

Never work around this by putting `trace_id` into metric labels or turning on 100% production tracing without cost budgeting. Test with **canary sampled traces**, then tune policy sensibly.

### 14.6. Filtered attributes may hold sensitive data

Suppose metric DP labels after a View are:

```text
route=/checkout
status=success
```

while the raw measurement had:

```text
user.email = alice@example.invalid
request.id = req-123
```

OTel exemplars can preserve attributes **dropped from the metric stream** as filtered attributes. That can leak PII wherever exporters/backends/trace links expose exemplars. SDK docs warn to consider `AlwaysOff` or custom exemplar filters/reservoirs and redaction when filtered attributes are sensitive.

**Never assume stripping `email` from metric labels protects the entire pipeline**; audit exemplars and trace payloads too.

### 14.7. Exemplars across different data paths

| Path | Key requirement | Failure mode |
|---|---|---|
| SDK → OTLP HTTP → Prometheus | OTLP points contain exemplars; receiver/TSDB store them | SDK exporter omits exemplars, receiver drops them |
| SDK → Collector → OTLP HTTP | Processors keep exemplars; exporter preserves OTLP fields | Filters/transforms/drops/partial rejections |
| SDK → Collector Prometheus exporter | `enable_open_metrics`, scrape negotiation, supported metric type | Plain Prometheus text exposition omits exemplars |
| SDK → Collector Remote Write | Exporter/protocol/backend supports exemplars | PRW translator omits or backend rejects them |
| OTel ExponentialHistogram → native via Collector Prometheus exporter | Native histogram samples scrape fine | Exporter README warns **native histogram exemplars unsupported** |

Record **SUPPORTED / NOT_SUPPORTED / NOT_CONFIGURED / PRESENT** per path rather than calling documented limitations “mystery bugs”.

### 14.8. Exemplar has a trace ID yet the trace backend lacks the trace

An exemplar can land in Prometheus with `trace_id` while trace lookup fails because:

- SDK traces exporter is disabled/unconfigured.
- Traces were sampled/dropped in a separate Collector pipeline from metrics.
- Trace backend retention expired or ingestion lagged.
- Grafana datasource/link mapping or lookup time window is wrong.
- Trace ID was truncated/formatted improperly.
- Trace tenant permissions differ from metric tenant permissions.

**Verify two separate facts:** exemplars stored in metrics backend; trace ID successfully retrieved in tracing backend.

### 14.9. Exemplar value/timestamp must make semantic sense

Golden exemplar:

```text
source histogram observation = 0.27 seconds
event time                   = 10:01:24 UTC
trace_id                     = 4d2f8a2f34b83fc4fb8b39fbb2a58242
span_id                      = 7bc91ae32f0d987a
```

In a classic histogram with `le=0.3`, the exemplar appears on the bucket series receiving the observation. With multiple observations/reservoir evictions, this golden exemplar is **not guaranteed** to be the sole retained one; for deterministic testing, trigger a single canary measurement in a clean window with predictable trace sampling to avoid reservoir contention.

### 14.10. Exemplar labeling in OTel → Prometheus

The OTel compatibility spec states that when supported by the protocol, trace/span IDs become exemplar labels `trace_id` and `span_id`; filtered attributes may be added within limits. If filtered attributes also specify `trace_id`, the official trace ID takes precedence.

Never treat exemplar labels as **Prometheus time-series matchers**. Select series by metric name + DP labels, then query exemplars over that time range.

## 15. Reading exemplars via Prometheus API and Grafana

### 15.1. Dedicated Prometheus API

Prometheus provides an endpoint (marked **experimental** in docs):

```text
GET /api/v1/query_exemplars
POST /api/v1/query_exemplars
```

Parameters:

- `query`: PromQL expression selecting metrics with exemplars.
- `start`, `end`: RFC3339 or Unix timestamps.
- Returns `seriesLabels` and `exemplars[]` containing `labels`/`value`/`timestamp`.

Example:

```bash
curl -G 'http://localhost:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
```

Timestamps are illustrative lab values; substitute the exact window where your exemplar was emitted. For native histograms, query the metric name **without `_bucket`**, subject to backend/version support.

### 15.2. Illustrative response structure

```json
{
  "status": "success",
  "data": [
    {
      "seriesLabels": {
        "__name__": "demo_request_duration_seconds_bucket",
        "job": "web/checkout",
        "instance": "checkout-0",
        "route": "/checkout",
        "le": "0.3"
      },
      "exemplars": [
        {
          "labels": {
            "trace_id": "4d2f8a2f34b83fc4fb8b39fbb2a58242",
            "span_id": "7bc91ae32f0d987a"
          },
          "value": "0.27",
          "timestamp": 1796119284
        }
      ]
    }
  ]
}
```

This JSON is an **illustrative schema**, not output captured from a tool run; timestamp `1796119284` corresponds to **2026-12-01 10:01:24 UTC** in the example. In practice, read real timestamps from the API and compare with standard tools instead of copying literal example timestamps to claim PASS.

### 15.3. Interpreting `seriesLabels` and `labels`

- `seriesLabels`: identity of the metric series holding the exemplar; typically includes `__name__`, `job`, `instance`, and datapoint labels.
- `exemplars[].labels`: labels specific to the **measurement exemplar**, containing `trace_id`/`span_id` and filtered attrs.
- `exemplars[].value`: observed sample value, not cumulative `_bucket` value.
- `exemplars[].timestamp`: observation timestamp (returned in seconds by the API).

If `seriesLabels.instance=checkout-1` while the expected exemplar came from `checkout-0`, check resource/label mapping or duplicate writers.

### 15.4. `data=[]` is not an HTTP error

An API response:

```json
{"status":"success","data":[]}
```

means the query succeeded yet **no matching exemplars existed** in the interval. Possible causes:

- No eligible measurement/sampled span occurred.
- Exemplar filter/reservoir did not pick the measurement.
- Collector exporter does not support exemplars for that metric/protocol.
- Prometheus storage/settings/version did not retain/query exemplars.
- Translated metric name differs from query.
- Wrong timezone or outside retention window.
- Exemplars evicted under retention/size limits.

Do not declare “Prometheus is broken” before checking source and pipeline path.

### 15.5. Combining `query_range` and `query_exemplars`

First verify the **metric series exists**:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=demo_request_duration_seconds_count{job="web/checkout"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  --data-urlencode 'step=15s'
```

Then query exemplars on the **relevant bucket/native series** over the same window. The two APIs serve distinct roles:

- `query_range` evaluates the expression at **evaluation timestamps**, subject to lookback/staleness.
- `query_exemplars` returns **exemplar events** inside the requested range.

`query_range step=15s` **does not require** exemplars to appear on every step; steps are not raw exemplar timestamps.

### 15.6. Grafana: exemplar links to the trace datasource must be configured

In Grafana's Prometheus datasource, configure the exemplar field label `trace_id` linking to Tempo/Jaeger datasource or compatible trace URL. Grafana Explore and Time series panels then overlay exemplar markers and allow click-through.

**Three separate checks**:

1. Prometheus API returns `exemplars[]` with `trace_id`.
2. Grafana displays exemplars on the **right panel/query/time range**.
3. Clicking the exemplar opens the **real trace matching that trace ID** inside a permitted tracing datasource/tenant.

Passing (1) yet failing (2) indicates datasource/UI/query support or panel config issues; passing (2) yet failing (3) indicates broken trace linking or trace backend issues.

### 15.7. Trace IDs must match verbatim

OTel trace IDs are **32 hex characters** for 16-byte IDs; span IDs are 16 hex characters for 8-byte IDs. A valid exemplar trace ID **does not** prove the trace exists in the backend, yet if a link accidentally truncates bytes, adds quotes, mis-encodes, or maps `traceID` instead of `trace_id`, lookups will fail.

Never promote trace ID into a primary metric label to “fix links”. Fix **Grafana exemplar label mapping** and trace ingestion instead.

### 15.8. Sampled trace exists, yet exemplar is missing?

A sampled trace can live in Tempo while metrics lack exemplars when:

- Measurement was recorded outside an **active span context**.
- Metric instrument/SDK has exemplar sampling disabled.
- Reservoir dropped that observation in favor of others.
- Exporter/collector stripped exemplars in the chosen format.
- Trace was sampled, yet the metric aggregation window reset or exemplar retention expired.

Check **SDK metric event association**, not only whether trace export works.

### 15.9. Exemplar exists, yet trace is missing?

If `query_exemplars` returns a trace ID that Tempo/Jaeger cannot find:

1. Verify the tracing pipeline is enabled and exporting cleanly.
2. Check sampling decisions, tail-sampling, and late arrivals.
3. Check trace backend retention/quotas and query time ranges.
4. Check Grafana datasource URLs, tenant headers, and permissions.
5. Compare the exact trace ID between exemplar payload and trace backend instead of blaming the metrics pipeline.

### 15.10. Security of exemplars and trace links

Trace spans carry HTTP attributes, SQL metadata, user identifiers, or payload snippets. Allowing Grafana exemplar click-through grants metrics viewers access to **more sensitive data**. Enforce consistent **RBAC/tenancy** across metrics and trace stores; never treat an unguessable trace ID as authorization.

## 16. End-to-end test matrix: proving identity, numbers, and exemplars

### 16.1. Preparing the test contract

Each test case needs an ID and fields:

```text
test_id
source_service / source_instance / source_cluster
source_metric_name / type / unit / temporality
source_datapoint_attributes
source_start_time / source_timestamp / source_value
expected_prom_metric_name
expected_prom_series_labels
expected_prom_timestamp_and_value
expected_exemplar_value_time_trace_id
allowed_tolerance / settle_time
actual_api_result / status / failure_reason
```

Moving from SDK to Prometheus changes names/labels **according to the approved mapping**. `expected` must specify the **expected output schema**, rather than copying input strings verbatim and flagging every rename as a bug.

### 16.2. Minimum test suite

| ID | Intent | Expected | If failing, inspect |
|---|---|---|---|
| ID-01 | One Resource, one Counter | Single series with accurate `job/instance` | Resource mapping, name translation |
| ID-02 | Two Pods of same service | Two series distinct by `instance` | Duplicate/stripped `service.instance.id` |
| ID-03 | Two status labels | `success`/`error` form two streams | Attr processor/filter/collisions |
| ID-04 | Resource cluster | Promoted label or `target_info` per policy | Promote config, `target_info` join |
| ID-05 | Version change | Identity churn matches contract | Resource promotion |
| NUM-01 | Counter 100→160→220 | Accurate raw points/timestamps; sensible rate | Temporality, resets, duplicates |
| NUM-02 | Gauge 12→9→15 | Accurate raw Gauge, not summed like Counter | Scrape timestamps, caching |
| NUM-03 | Classic histogram | 40/90/100, count=100, sum=17.3 | Bucket mapping, labels, unit |
| NUM-04 | Native histogram | Histogram sample/base name and accurate count/sum | Protocol support/version |
| NUM-05 | Out-of-order/retry | No unexplained lost/rejected points | Queue/logs, TSDB window |
| EX-01 | TraceBased sampled measurement | Exemplar present when supported and selected by reservoir | SDK context/filter/reservoir |
| EX-02 | Exemplar belongs to series | `seriesLabels` match instance/route/bucket | Mapping/collisions |
| EX-03 | Exemplar value/time | Value 0.27s, timestamp matches test | Unit/time conversion |
| EX-04 | Grafana trace link | Lookup finds exact `trace_id/span_id` | Datasource/auth/trace retention |
| SEC-01 | Sensitive attribute | Excluded from labels/exemplars | Filtering/redaction policy |

### 16.3. Do not rely solely on a “target UP” test

`up=1` signals **healthy Prometheus scrape target** on a pull path. No automatic equivalent exists for **OTLP push**. For direct OTLP HTTP, inspect exporter success/rejection metrics and query data at the receiver; never expect `up{job="checkout"}` to exist like in direct app scraping.

Similarly, `up{job="otel-collector"}=1` only confirms Prometheus scraped the Collector exporter—not that the `checkout` SDK exported fresh data points.

### 16.4. Sample count differs from event count

An SDK exports cumulative Counter snapshots 100, 160, 220 three times; Prometheus scrapes the exporter 12 times over two minutes, storing 12 samples even though the app exported only 3 snapshots.

**Separate three numbers:**

```text
Number of recorded application events   = 220 - baseline
Number of OTel exported data points       = 3 snapshots in example
Number of Prometheus scraped TSDB samples = 12 snapshots (if 15s pull)
```

Never treat ingested sample count as request count without a valid mapping basis.

### 16.5. Comparing `query_range` with `count_over_time`

```promql
count_over_time(demo_requests_total{instance="checkout-0"}[5m])
```

counts **raw samples stored in the window** for that series—not requests.

```promql
increase(demo_requests_total{instance="checkout-0"}[5m])
```

estimates **event increase** over the window, including reset correction and extrapolation.

`query_range(step=15s)` returns evaluation steps, not “15 seconds = one real raw sample”. Audit raw samples and event counts separately.

### 16.6. Apply tolerances appropriate to data type

| Data | Comparison method | Suggested tolerance |
|---|---|---|
| `job`/`instance`/route/status | Exact label set/key values | Zero tolerance |
| Non-reset cumulative Counter | Exact raw integer values | Usually exact |
| Integer Gauge | Exact raw snapshot at matching time | Usually exact |
| Float Gauge/hist sum | Absolute/relative error | E.g., ≤1e-9 or per source precision |
| Histogram buckets/count | Exact integer counts/bounds | Exact absent sampling/drops |
| Timestamp | Compare epoch accounting for precision | Per millisecond/scrape-time policy |
| `rate`/quantile | Trend/estimate comparison | Per query window, buckets, scrape jitter |
| Exemplar trace ID | Exact string/bytes match | Zero loss/mutation allowed |
| Trace lookup | Returns matching trace ID within retention | Exact identity |

Tolerances are **lab suggestions**; lawful transformations (aggregation, temporal conversion, histogram downscaling) need pre-agreed criteria.

### 16.7. Do not “PASS” by dropping required labels

If expected has `instance="checkout-0"` and actual lacks `instance`, querying:

```promql
sum by (job) (demo_requests_total)
```

still yields the right **total value** momentarily. Yet source identity is already lost, breaking when `checkout-1` joins or on resets. Acceptance must validate **per-instance labels** before aggregating.

### 16.8. Check for extra unexpected labels

If actual carries:

```text
trace_id="different-per-request"
```

on the metric **series**, that is an enormous cardinality hazard even if all expected labels exist. Schema diffs must compare **extra labels** against an allowlist rather than only asserting expected labels exist.

### 16.9. Verifying data across two backends

If a canary sends to both simultaneously:

```text
OTLP direct → Prometheus A
Remote Write → Prometheus B
```

compare outputs only after:

1. Selecting matching Resource and datapoint attributes.
2. Using matching source temporality or a known converter.
3. Converting to matching units.
4. Applying each backend's name/label mapping.
5. Accounting for **intentional** differences like scrape-time timestamps.
6. Comparing values/counts/exemplars within supported windows.

Never feed both streams into **one series receiver** without deliberate deduplication, as dual-writing causes collisions.

### 16.10. Sample PASS/FAIL report

```text
Run ID: otel-prom-2026-12-06-staging-01
Path: Collector → OTLP HTTP → Prometheus
Versions: SDK=..., Collector=..., Prometheus=...
Resource ID: web/checkout:checkout-0
Translation: UnderscoreEscapingWithSuffixes
Temporality: CUMULATIVE

ID-01 series identity            PASS
ID-02 two-instance uniqueness    PASS
NUM-01 raw Counter points        PASS
NUM-03 histogram buckets         PASS
EX-01 exemplar exists            PASS
EX-02 exemplar series match      PASS
EX-04 trace lookup               FAIL (Tempo tenant authorization)
Overall: NOT_ACCEPTED / blocker EX-04
```

An `HTTP 200` or `up=1` is **auxiliary evidence**, never replacing contract acceptance.

## 17. Troubleshooting: from healthy network to wrong data

### 17.1. Quick diagnostic table

| Symptom | Possible cause | Verification step |
|---|---|---|
| OTLP HTTP 404 | Confused base/full endpoint; receiver flag off | Final URL `/api/v1/otlp/v1/metrics`, env var semantics |
| OTLP HTTP 415/400 | Sent JSON/text with wrong Content-Type/protobuf | `http/protobuf` protocol, SDK/exporter logs |
| OTLP gRPC to Prom HTTP | Transport/protocol mismatch | gRPC vs HTTP config, listener |
| OTLP 401/403 | Reverse proxy/tenant auth | Tokens, headers, TLS, scope, receiver logs |
| Collector pipeline sees no metrics | Pipeline undeclared or exporter missing in service | Config validate, pipeline topology |
| Collector receives yet exporter outputs nothing | Processor filter/drop or exporter error | Collector logs/telemetry, debug test |
| Prometheus scrapes Collector `UP` yet app metric absent | SDK silent, exporter expired, name changed | OTLP source, raw `/metrics`, `target_info` |
| Metric exists under different name | Translation policy, unit/type suffix | Inventory actual metric names |
| `job`/`instance` empty or duplicated | Missing/duplicate Resource identifying attrs | `service.name/namespace/instance.id` |
| `k8s_cluster_name` visible only on `target_info` | Resource not promoted | `otlp.promote_resource_attributes`/join |
| Counter `rate≈0` despite traffic | Delta stored as cumulative; identity collision | Source temporality, converter, raw samples |
| Counter rate spikes/resets repeatedly | Multi-writer, restarts, out-of-order, duplicates | `resets`/timestamps/instance labels |
| Gauge frozen despite app updates | Export interval, collector `metric_expiration`/caching | SDK export and scrape timestamps |
| Histogram p95 wrong | Per-bucket vs cumulative, wrong unit | `_bucket`/`_sum`/`_count`/bounds |
| Missing `_bucket` while native hist exists | Exponential→native conversion | Base histogram name/native PromQL |
| Exemplars empty while metrics exist | `TraceBased`/reservoir filter, format/protocol, retention | SDK metrics exemplars, OpenMetrics, API |
| Collector pull exposition lacks exemplars | `enable_open_metrics=false` or format negotiation | HTTP Accept, raw body |
| Native histogram lacks exemplars | Exporter lacks native exemplar support | Component README/version |
| Exemplar has trace ID yet hidden in Grafana | Datasource/panel/query/time-range | `/api/v1/query_exemplars` vs UI |
| Grafana shows exemplar yet trace click 404s | Trace pipeline, retention, tenant, link mapping | Direct query on trace backend |
| Two Pods share labels, values jump | Single-writer violation | Resource IDs/label diff |
| Wrong series after rollout | Resource/version promotion changed | Label inventory, migration logs |
| Data arrives out-of-order | Batching/retries/parallel Collector replicas | OTLP timestamps, TSDB rejections |
| Exemplar exposes PII | Filtered attributes retained | Exemplar payload audit, SDK View/filter |

### 17.2. Three-layer decision flowchart

```mermaid
flowchart TD
  A["Dashboard/metric wrong"] --> B{"Receiver has fresh samples?"}
  B -->|No| C["Transport: SDK, Collector, OTLP URL, auth, queue, API"]
  B -->|Yes| D{"Metric names + resource identities right?"}
  D -->|No| E["Translator, Resource/Scope, labels, target_info, collision"]
  D -->|Yes| F{"Type/temporality/unit/value/timestamps right?"}
  F -->|No| G["Delta conversion, hist buckets, resets, out-of-order"]
  F -->|Yes| H{"Exemplars required?"}
  H -->|No| I["Metric pipeline PASS"]
  H -->|Yes| J{"query_exemplars returns data?"}
  J -->|No| K["SDK filter/reservoir + exporter/format/storage"]
  J -->|Yes| L{"Trace lookup succeeds?"}
  L -->|No| M["Trace pipeline/datasource/tenant/retention"]
  L -->|Yes| N["End-to-end PASS"]
```

### 17.3. Case A — Wrong OTLP HTTP path

```text
Configured:
  OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp

Expected per OTLP per-signal endpoint spec:
  Full URL required: .../api/v1/otlp/v1/metrics
```

If the SDK does not auto-append, requests hit `/api/v1/otlp` and return 404. Fix to the **full signal endpoint** or switch to the base `OTEL_EXPORTER_OTLP_ENDPOINT` variable.

### 17.4. Case B — Two instances of one service collapsed together

```text
checkout-0: service.instance.id = "checkout"
checkout-1: service.instance.id = "checkout"
```

The receiver receives one label set `job=web/checkout,instance=checkout` for both. Expect out-of-order, duplicates, resets, and wrong counts. Fix source identity rather than raising scrape interval or tweaking Grafana panels.

### 17.5. Case C — OTel resource attrs appear only on `target_info`

Query:

```promql
demo_requests_total{k8s_cluster_name="lab-eu"}
```

is empty, while:

```promql
target_info{k8s_cluster_name="lab-eu"}
```

has data. This can be **expected behavior** when unpromoted. Join `target_info` or promote selectively; never assume a missing label means ingestion failed.

### 17.6. Case D — Counter rates diverge despite raw points arriving

Check:

1. Is OTel Sum monotonic?
2. Delta or cumulative temporality?
3. SDK export interval and Counter start time?
4. Does Collector run stateful conversion? Did it restart?
5. Is Resource identity unique?
6. Were samples rejected/out-of-order?
7. Does `rate[5m]` have enough raw points without misreading extrapolation?

Never sum two duplicate streams with `sum(rate(...))` and treat that as doubled real traffic.

### 17.7. Case E — Histogram count right, p95 wrong

If `_count=100` is right while p95 is abnormal, check:

- OTel bucket boundaries in milliseconds while output labels assume seconds.
- Forgot to convert OTel per-bucket counts into Prom cumulative buckets.
- `le` labels dropped or `+Inf` missing.
- `sum by(le)` query dropped labels separating distinct groups.
- Wrong native vs classic histogram query.
- Quantiles are **estimates from bucket boundaries**—coarse buckets cannot match raw observation p95 exactly.

### 17.8. Case F — Metrics exist, exemplars missing

Workflow:

1. Trigger a canary request with a **sampled span** and record the trace ID.
2. Verify the SDK instrument records measurements **inside an active span context**.
3. Check exemplar filter (`TraceBased`/`AlwaysOff`), reservoir, and SDK support.
4. If using Collector, check pipeline keeps exemplars and exporter supports them.
5. With Prometheus pull exporter, verify `enable_open_metrics`, Content-Type/Accept, and metric type support.
6. With native histograms, check exporter version's exemplar limitations.
7. Query `/api/v1/query_exemplars` with real metric name/time range.
8. If missing, classify accurately as **NOT_SUPPORTED/NOT_GENERATED/DROPPED/NOT_STORED** instead of guessing.

### 17.9. Case G — Exemplar exists, trace missing

`/api/v1/query_exemplars` returns:

```json
{"labels":{"trace_id":"4d2f8a2f34b83fc4fb8b39fbb2a58242"}}
```

Yet clicking in Grafana reports “trace not found”. Inspect Tempo/Jaeger pipeline, sampled trace export, retention, tenant headers, role permissions, and Grafana link label mapping. Do not touch histogram buckets/PromQL `rate` when exemplars stored cleanly.

### 17.10. When faults appear only after an upgrade

Diff these across versions:

- SDK exporter default temporality.
- Collector component name/setting deprecations.
- Translation strategy and name escaping.
- Resource promotion defaults and Scope info.
- Prometheus native histogram/OTLP receiver capabilities.
- Exemplar storage/retention and Grafana datasource settings.
- Processor order and concurrency/queue semantics.

Config rollback restores **new samples** to the old schema without renaming series/metadata written during the upgrade window.

## 18. Rollout, security, and data accountability during integration

### 18.1. Start with a canary

Never enable a public OTLP receiver or change translation/temporality fleet-wide all at once. Sequence:

1. Lock **expected source streams** and golden dataset.
2. Pick one canary service/instance in lab or staging.
3. Maintain one clear ingest path; never dual-write overlapping series into one backend.
4. Configure OTLP receiver/protocol/SDK/Collector matching exact versions.
5. Test label identity/values/histograms.
6. Test exemplars/tracing if required.
7. Compare dashboards/alerting rules before/after; measure cardinality and ingest errors.
8. Roll out gradually with verified evidence and documented rollback.

### 18.2. Securing the OTLP receiver

Prometheus disables the OTLP receiver by default to avoid unauthenticated push exposure. When enabling `--web.enable-otlp-receiver`:

- Restrict bind/ingress network access to authorized SDKs/Collectors.
- Enforce TLS/mTLS termination or an auth proxy/ingress.
- Establish tenant/instance/resource identity from trusted sources.
- Apply rate limits/quotas where supported by receiver/backend.
- Log/meter rejected points, overload, and out-of-order samples.

Never expose an unauthenticated metrics write endpoint on the Internet assuming a `service.name` label provides security.

### 18.3. Data labels and exemplars can contain PII

OTel Resource/DP attrs can carry tenant/project identifiers; exemplar filtered attrs can keep request-level fields stripped from primary metric labels. Audit the whole chain:

```text
Source instrumentation attributes
→ Collector processors/redaction
→ Prometheus metric labels
→ target_info labels
→ exemplar filtered attributes
→ tracing backend spans/logs
→ Grafana permissions
```

Never assume stripping `user.email` from metric labels erased it from exemplars or traces.

### 18.4. Never treat Trace ID as authorization

Trace ID is a lookup key, not an auth token. Viewers holding a trace ID still require tenant/role authorization to open traces. Configure Grafana datasources with proper tenant/auth headers without generating unrestricted public URLs.

### 18.5. Canarying resource promotion / cardinality

Before adding `k8s.pod.uid` or `service.version` onto every metric series, measure:

- Additional active series count.
- New label values and rollout series churn.
- TSDB head memory/index/remote-write cost.
- Dashboard CPU/query fan-out.
- Whether every metric truly needs filtering by that label.

When metadata is only needed to explain services at query time, `target_info` avoids label duplication at the trade-off of join complexity.

### 18.6. Release schema contract

Treat any change impacting these as an API schema migration:

| Change | Impact |
|---|---|
| `service.instance.id` | New series identity, single-writer correctness |
| Translation strategy | Metric names/label keys, dashboards |
| Source temporality | Counter values/rate, resets |
| Histogram instrument type | Classic vs native queries/APIs |
| Resource promotion | Series cardinality/identity |
| Exemplar policy | Sampled trace links, privacy/cost |
| Collector processors | Drop/rename/aggregation semantics |
| Tracing backend routing | Grafana trace lookups/tenant access |

### 18.7. Rollback does not fix history automatically

If a release wrote Delta Counters as cumulative for two hours, rollback fixes new samples only. **Wrong history inside Prometheus TSDB is not auto-corrected.** Annotate the impacted window, exclude from SLO evaluation per policy, or backfill from valid raw event logs via supported receiver APIs.

If two versions write colliding identities during rollback, expect duplicates/out-of-order errors. Release plans must state **who is the single writer** before and after cutover.

### 18.8. Incident management checklist

During an incident, log:

```text
START: release/onset timestamp
AFFECTED: services/instances/clusters/metrics/tenants
PATH: OTLP direct / Collector pull / Remote Write
TRANSPORT: requests/retries/rejections
IDENTITY: affected label sets and sources
SEMANTICS: Counter/Gauge/hist type-unit-temporality
EXEMPLAR: present/missing/not supported
TRACE: trace backend accessible/tenant/timestamp
MITIGATION: rollback/config patch/limit ingestion
DATA QUALITY: wrong/missing time range, RPO, and SLO impact
OWNER: app, Collector, Prometheus, Grafana/trace teams
```

Never close with “Grafana charts came back”; record whether the numbers are trustworthy for operational decisions.

## 19. Lab: verifying source → Collector/Prometheus → Grafana/tracing

> **Practice in an authorized lab environment**; never send test data to production receivers. This outlines an illustrative workflow and sample configs; commands/queries are not claimed to have run on a live cluster. `prometheus-lab`, `otel-collector`, `tempo-lab` are private lab network placeholders. Pick **one** path A, B, or C; do not deploy all three or dual-write overlapping data into the same backend.

### 19.1. Recommended lab diagram: direct OTLP HTTP

```text
                    Metrics
checkout canary SDK ------------> Prometheus OTLP receiver
    │                                   │
    │                                   ▼
    │                             TSDB + exemplars
    │                                   │
    │                                   ▼
    │                               Grafana
    │                                   │ link trace_id
    │  Traces                           ▼
    └-----------------------------> Tempo / Jaeger
```

To test the Collector, insert it between SDK and Prometheus for **flow B**; change only one layer at a time to isolate issues cleanly.

### 19.2. Component preparation

- A Prometheus server with OTLP receiver in a supported version on a private lab network.
- A canary app with **OpenTelemetry SDK Metrics and Traces**, emitting Counter, Gauge, Histogram, with controlled traffic generation.
- Optional OpenTelemetry Collector with `otlp` receiver and `otlp_http`/`prometheus` exporter supported by the distro.
- Grafana Prometheus datasource pointing to lab Prometheus; tracing datasource pointing to lab Tempo/Jaeger if verifying exemplar→trace drill-down.
- Read access to Prometheus HTTP API and SDK/Collector logs/counters; no production admin rights needed.

Without a tracing backend, you can verify **exemplar metadata** via Prometheus API, without marking trace lookup PASS.

### 19.3. Lab Prometheus config

Illustrative config file:

```yaml
global:
  scrape_interval: 15s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  keep_identifying_resource_attributes: true
  promote_resource_attributes:
    - k8s.cluster.name
    - deployment.environment.name

storage:
  tsdb:
    out_of_order_time_window: 30m

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Start:

```bash
prometheus \
  --config.file=/tmp/prometheus-otel-lab.yml \
  --storage.tsdb.path=/tmp/prometheus-otel-lab-data \
  --web.listen-address=:9090 \
  --web.enable-otlp-receiver
```

`out_of_order_time_window: 30m` is solely to observe out-of-order arrival tolerance in the lab. It is **not required for every architecture**; size production from real jitter/batching, resource cost, and error policy.

### 19.4. SDK metrics configuration with exact endpoints

With an OTLP-spec-compliant exporter:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=web,service.instance.id=checkout-0,k8s.cluster.name=lab-eu,deployment.environment.name=staging"
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus-lab:9090/api/v1/otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

**For direct metrics lab only**: if the SDK also exports traces, generic `OTEL_EXPORTER_OTLP_ENDPOINT` above sends traces to **Prometheus**, which lacks an OTLP traces receiver. When running metrics and traces together, use **signal-specific endpoints**:

```bash
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus-lab:9090/api/v1/otlp/v1/metrics
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf

export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

If traces are unneeded in a metrics-only test, set `OTEL_TRACES_EXPORTER=none`; however, **do not expect** real trace lookups from exemplars then. End-to-end exemplars require a working tracing pipeline.

### 19.5. Starting with a Golden source

Create a canary emitting:

```text
Resource:
  service.name         = checkout
  service.namespace    = web
  service.instance.id  = checkout-0
  k8s.cluster.name     = lab-eu

Counter:
  100 → 160 → 220 (cumulative snapshots)
  route=/checkout, status=success

Gauge:
  12 → 9 → 15
  queue=payments

Histogram:
  100 observations, bounds [0.1,0.3] seconds
  per-bucket counts [40,50,10], sum=17.3 seconds
```

Canaries can be instrumented test apps; no need to craft raw OTLP protobuf manually when an SDK works cleanly. If exact values cannot be forced, record **ground truth from app event logs** and apply documented tolerances instead of claiming unverified numbers.

### 19.6. Lock the test timeline

```text
t0:   verify config & healthy scrape/receiver
t1:   start canary load, record source Resource/labels
t2:   emit Counter/Gauge/Histogram measurements with sampled trace
t3:   wait > SDK export interval + Collector batch/retry SLA
t4:   query Prometheus metric names/label sets
t5:   query raw values/timestamps/Histogram
t6:   query exemplars and trace backend
t7:   compare golden vs actual, record PASS/FAIL
```

Never treat `query_range` evaluation steps as “ground-truth event timestamps”. Record all test harness timelines in **UTC** to avoid timezone drift.

### 19.7. Step 1 — verify receiver and SDK sends

```bash
prometheus --version
promtool check config /tmp/prometheus-otel-lab.yml

curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

Inspect Prometheus OTLP ingest logs and verify SDK/Collector exporters show no HTTP 404/401/415/partial-success rejections. Never use `curl -I` on `/api/v1/otlp/v1/metrics` to claim ingestion works, because the OTLP receiver expects **POST protobuf**.

### 19.8. Step 2 — verify metric names

On Prometheus:

```bash
curl -G 'http://prometheus-lab:9090/api/v1/label/__name__/values'
```

Find `demo_requests_total`, `demo_queue_depth`, `demo_request_duration_seconds_*` **matching your chosen mapping version**. If names differ, check translation strategy, units, monotonicity, and histogram representation before rewriting queries.

### 19.9. Step 3 — verify `job/instance` and Resource labels

```promql
demo_requests_total{job="web/checkout"}

target_info{job="web/checkout"}

count by (job, instance) (
  demo_requests_total{job="web/checkout"}
)
```

For one canary instance, expect **one** `job/instance` pair on that Counter stream; if resources are missing, labels will differ. Cross-check `target_info` and Prometheus resource promotion config.

### 19.10. Step 4 — compare Counter/Gauge numbers

```promql
demo_requests_total{job="web/checkout",instance="checkout-0"}

demo_queue_depth{job="web/checkout",instance="checkout-0"}

resets(demo_requests_total{job="web/checkout",instance="checkout-0"}[15m])
```

Capture raw samples and timestamps; expect Counter 100/160/220 or your justified cumulative transform. If canary restarted, record `StartTimeUnixNano`. If `resets>0` without restarts, check for collisions/duplicate sources.

### 19.11. Step 5 — compare histograms

```promql
demo_request_duration_seconds_bucket{job="web/checkout",instance="checkout-0"}

demo_request_duration_seconds_sum{job="web/checkout",instance="checkout-0"}

demo_request_duration_seconds_count{job="web/checkout",instance="checkout-0"}
```

Expected golden classic:

```text
le=0.1  40
le=0.3  90
le=+Inf 100
count   100
sum     17.3
```

If missing, check for native histogram `demo_request_duration_seconds` or a differently translated name. Never report “histogram lost” merely because `_bucket` is absent.

### 19.12. Step 6 — query exemplars

```bash
curl -G 'http://prometheus-lab:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="web/checkout",instance="checkout-0"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
```

Replace timestamps with your actual canary run window. Verify:

```text
seriesLabels.instance = checkout-0
exemplar.value        = expected measurement unit
exemplar.timestamp    = measurement time
exemplar.labels.trace_id = test trace ID
```

If no exemplars appear, do not disable sampling/checks in production; inspect `TraceBased`/reservoir and protocol. You may need multiple canary observations with sampled spans for the reservoir to retain one.

### 19.13. Step 7 — click trace in Grafana

In Grafana:

1. Select the **Prometheus datasource** supporting the exemplar API.
2. Open Explore/Time series panel with the matching metric and test time range.
3. Enable exemplar display if required by UI/version.
4. Map exemplar trace ID label `trace_id` to the Tempo/Jaeger datasource.
5. Click the exemplar and note the opened trace ID.
6. Verify the trace ID matches Golden/Prometheus exemplar and the trace backend displays the corresponding span.

If the trace is missing, inspect traces pipeline, retention, tenant/auth, and sampling. Never mark PASS solely because the chart displays an exemplar dot.

### 19.14. Step 8 — test two instances to catch collisions

Add `checkout-1` with:

```text
same service.name=checkout
same service.namespace=web
different service.instance.id=checkout-1
```

Query:

```promql
count by (job, instance) (
  demo_requests_total{job="web/checkout"}
)
```

Expect two distinct instances with no series missing `instance`. Send differing traffic to A and B and verify per-instance Counter rates, not just `sum by(job)`.

### 19.15. Step 9 — test a controlled schema change

In an **isolated** lab canary/receiver, deliberately switch translation strategy and note:

```text
Before: __name__=demo_requests_total
After : __name__="demo.requests" (if NoTranslation)
```

Watch the old query turn empty while the new query appears; never modify fleet-wide production dashboards. Afterward, restore the prior config version and record test data identities so they are not confused during comparisons.

### 19.16. Step 10 — test delta temporality

In an isolated lab, configure the SDK to emit Delta Sum `60` twice. Check:

1. Does the translator require cumulative?
2. Is the delta-to-cumulative converter enabled at **one** supported hop?
3. Post-conversion, does the raw Counter climb from its baseline rather than remaining `60/60`?
4. When the stateful converter restarts, is a legitimate reset recorded?
5. Do `rate`/`increase` queries match expected traffic?

If the target version lacks conversion support, mark **NOT_SUPPORTED** and configure the source to emit cumulative rather than pumping deltas into an incompatible backend.

### 19.17. Complete lab report

| Check | Expected | Actual | PASS/FAIL |
|---|---|---|---|
| OTLP receiver reachable | POST success, no reject | (Fill from logs/metrics) | |
| Metric name | Per agreed strategy | | |
| Job/instance | web/checkout, checkout-0 | | |
| Resource cluster | lab-eu via promote or target_info | | |
| Counter raw values | 100/160/220 if cumulative | | |
| Gauge snapshots | 12/9/15 in right window | | |
| Hist buckets | 40/90/100 | | |
| Hist count/sum | 100/17.3 seconds | | |
| Exemplar stored | Per eligible sampled measurement | | |
| Exemplar series identity | checkout-0/route/status match | | |
| Trace lookup | Same trace ID, backend returns span | | |
| No duplicate writers | checkout-0/checkout-1 separated | | |
| No privacy leak | No PII in labels/exemplars | | |

If the pipeline does not support the chosen exemplar type, record **NOT_SUPPORTED** with version/docs and choose another path if the feature is mandatory.

### 19.18. Lab acceptance criteria

Learners must be able to explain:

- Why HTTP 200 is insufficient and why `up` does not equate to OTLP push health.
- Which Resource populates `job`/`instance` and how Scope affects identity.
- Which strategy translated metric names, suffixes, and units.
- Why Delta Counter `60/60` cannot be used straight as cumulative.
- Why OTel histogram `[40,50,10]` becomes Prom `[40,90,100]`.
- Why `target_info` holds labels missing from base metrics.
- Why exemplars can exist without traces, or traces without exemplars.
- How to present **API evidence** for series identity, numbers, and exemplar trace IDs.

## 20. Twenty worked exercises

**Shared assumptions:** Prometheus server supports the OTLP HTTP receiver and translation strategy is confirmed unless stated otherwise. Golden set uses Resource `web/checkout`, instance `checkout-0`, Counter `demo.requests`, Gauge `demo.queue.depth`, histogram `demo.request.duration`, exemplar `0.27s`. Examples do not reflect production runs.

### 20.1. Exercise 1 — Is HTTP 200 enough for acceptance?

An SDK sends an OTLP HTTP request to Prometheus and gets HTTP 200. The team marks integration PASS without querying Prometheus.

**Question:** what checks are missing?

**Solution:** at minimum verify **no partial rejections**, accurate metric names/label sets, accurate Counter/Gauge/histogram values/timestamps, and exemplar/trace links if required. HTTP success is only a transport signal; the receiver could mis-translate, drop Resources, or hit schema mismatches.

### 20.2. Exercise 2 — base URL vs signal-specific URL

Set:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prometheus:9090/api/v1/otlp
```

Per the OTel spec, will the SDK automatically append `/v1/metrics`?

**Solution:** **no** for the **metrics-specific endpoint** variable; the exporter uses that URL **as-is**. To use a base URL and append, set `OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp`; when using `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, supply the full `.../api/v1/otlp/v1/metrics`. Verify exact SDK language/version.

### 20.3. Exercise 3 — Is Prometheus OTLP HTTP gRPC?

Prometheus runs `--web.enable-otlp-receiver` on web listener 9090. An SDK defaults to sending OTLP/gRPC to `prometheus:9090`, yet no metrics arrive. Why?

**Solution:** Prometheus's built-in OTLP receiver in the guide accepts **OTLP/HTTP** at `/api/v1/otlp/v1/metrics`. Switch to `http/protobuf` with the right URL, or route through a Collector gRPC receiver exporting OTLP/HTTP. Prometheus's web port is not a gRPC receiver.

### 20.4. Exercise 4 — `job/instance` from Resource

OTel Resource:

```text
service.namespace = web
service.name = checkout
service.instance.id = checkout-0
```

What labels does the Prometheus OTLP receiver usually create?

**Solution:** `job="web/checkout"` and `instance="checkout-0"`; combined with metric name and datapoint attributes, they form the series. If using another route, verify actual label mapping on your receiver before comparing.

### 20.5. Exercise 5 — two Pods sharing instance ID

`checkout-0` and `checkout-1` both set `service.instance.id="checkout"` with identical DP attributes. Prometheus stores a single series. Name two likely symptoms.

**Solution:** interleaved Counter values causing false resets/wrong `rate`, plus duplicate/out-of-order samples or rejected writes. Enforce **unique Resource identity** per logical writer rather than trying to fix with `sum`.

### 20.6. Exercise 6 — `k8s_cluster_name` missing on metric

`target_info{k8s_cluster_name="lab-eu"}` exists, while:

```promql
demo_requests_total{k8s_cluster_name="lab-eu"}
```

is empty. Were metrics lost?

**Solution:** not necessarily. The Resource attr defaults to `target_info` when unpromoted. Query `demo_requests_total` without the cluster matcher, or join `target_info` via `on(job, instance) group_left(k8s_cluster_name)`. If direct filtering is needed, configure `otlp.promote_resource_attributes` with cardinality controls.

### 20.7. Exercise 7 — Scope dropped

Two OTel instrumentation scopes emit `cache.misses` with identical Resource/DP labels. The exporter enables `without_scope_info`, collapsing outputs to one label set. Risk?

**Solution:** metrics from different Scopes **collide** because Scope previously differentiated them in OTel. Dropping scope info is safe only when metric names/labels are guaranteed unique elsewhere. Verify actual exporter mapping and duplicate samples.

### 20.8. Exercise 8 — Cumulative Counter

Golden Counter raw values:

```text
10:00 100
10:01 160
10:02 220
```

Compute raw increase and average rate between the endpoints assuming no resets.

**Solution:** increase `220-100=120 events` over `120s`, average rate = `1 event/s`. However, `increase(...[5m])` extrapolates across the query window, so do not expect exact 120 when only three samples span two minutes.

### 20.9. Exercise 9 — Delta Counter

SDK sends `60`, `60` as 1-minute Delta Sums. Receiver stores them as cumulative Counter `60,60`. `rate` returns near 0. Where is the bug?

**Solution:** **delta temporality was mistaken for cumulative**. Perform stateful delta-to-cumulative conversion at one hop with proper identity, or emit cumulative from the source. Never patch with `sum()` in PromQL or by changing suffixes.

### 20.10. Exercise 10 — Sample count vs event count

An SDK exports three Counter snapshots in 2 minutes; Prometheus scrapes the Collector Prometheus exporter every 15 seconds, recording ~8 samples for that Counter. Did the app process 8 requests?

**Solution:** no. **Prometheus samples** reflect how many scrapes captured snapshots; **event counts** come from Counter increments (adjusted for resets). Repeated scrapes can read the same cumulative value; never use `count_over_time` to count requests.

### 20.11. Exercise 11 — Is a falling Gauge a Counter reset?

`demo_queue_depth` moves 12→9→15. A team runs `resets(demo_queue_depth[5m])` and reports a process restart.

**Solution:** wrong semantics. Gauges naturally rise and fall and are not Counters. Use `delta`, `max_over_time`, or `avg_over_time` for Gauge questions; use dedicated restart signals rather than falling Gauges to detect restarts.

### 20.12. Exercise 12 — OTel histogram bucket counts

OTel Histogram has bounds `[0.1,0.3]` and per-bucket counts `[40,50,10]`. Write the classic Prometheus buckets and count.

**Solution:**

```text
_bucket{le="0.1"}  = 40
_bucket{le="0.3"}  = 90
_bucket{le="+Inf"} = 100
_count             = 100
```

OTel per-bucket counts are **cumulatively summed** into Prometheus classic buckets. Never compute `40+90+100` as total observations.

### 20.13. Exercise 13 — Mean latency and units

Cumulative histogram has `count=100` and `sum=17.3 seconds`. What is the mean latency across the 100 observations?

**Solution:** `17.3/100=0.173s=173ms`. Over a `rate` window, mean latency is `rate(_sum[5m])/rate(_count[5m])` given cumulative data and consistent units—never divide cumulative sum/count taken at different timestamps.

### 20.14. Exercise 14 — Classic `_bucket` empty while native histogram exists

`demo_request_duration_seconds_bucket` returns empty while `demo_request_duration_seconds` returns histogram samples. Was the distribution lost?

**Solution:** no; the output is likely a **native histogram**. Query `histogram_count(rate(...[5m]))` and `histogram_quantile(..., sum by(job)(rate(...[5m])))` using native syntax rather than forcing classic buckets.

### 20.15. Exercise 15 — Metrics exist yet exemplars are missing

Collector prometheus exporter runs:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    enable_open_metrics: false
```

Prometheus scrapes Count/Buckets cleanly, yet `query_exemplars` is empty. Why?

**Solution:** per exporter README, exemplars are only emitted in **OpenMetrics format**, so enable `enable_open_metrics: true` and verify scrape content negotiation, SDK exemplar emission, and Prometheus support. Enabling the flag is **necessary, not sufficient** without sampled measurements.

### 20.16. Exercise 16 — `TraceBased` and sampled spans

An app measures 10,000 requests while trace sampling barely samples any spans. OTel `ExemplarFilter=TraceBased`; metrics are complete yet exemplars are scarce. Is the Counter broken?

**Solution:** no. Counters/histograms aggregate all matching measurements, while `TraceBased` only nominates measurements within sampled parent span contexts, further bounded by the reservoir. Never move trace IDs to metric labels or raise production trace sampling to 100% without cost evaluation.

### 20.17. Exercise 17 — Exemplars exist yet trace backend returns empty

`/api/v1/query_exemplars` returns `trace_id=4d2f...`, Grafana plots the exemplar, yet clicking to Tempo says “not found”. What do you conclude?

**Solution:** the metrics/exemplar pipeline **succeeded** up to storage; the fault lies in the **traces pipeline, backend retention, query scope/tenant, trace sampling, or Grafana link config**. Verify the exact trace ID in the trace backend instead of touching Histograms or PromQL.

### 20.18. Exercise 18 — Exemplar contains sensitive information

A team strips `user.email` from metric labels via a View, yet exemplar responses still show `filtered_attributes.user.email`. Why?

**Solution:** the OTel SDK can preserve attributes excluded from metric aggregation inside **exemplar filtered attributes**. Apply dedicated redaction/filtering, restrict exemplar/trace read permissions, or disable exemplar sampling per policy; stripping metric labels alone does not scrub the whole pipeline.

### 20.19. Exercise 19 — Changing translation strategy

Before deployment, `demo.requests` was stored as `demo_requests_total`. After enabling `NoTranslation`, old queries turn empty while `{"demo.requests"}` has data. Was data lost?

**Solution:** likely just a **schema migration / new metric identity**, not lost points. Verify names, units, types, labels, and timestamps. History is not auto-renamed/backfilled; update dashboards, recording/alert rules, and rollback plans.

### 20.20. Exercise 20 — Receiving out-of-order data

Receiver observes arrival order: `t=10:02 v=220`, then `t=10:01 v=160`. You enable `out_of_order_time_window=30m` and declare “duplicate metrics and HA are solved”. Correct?

**Solution:** **no**. The out-of-order window lets late samples ingest, yet **does not** fix duplicate writers, differing values at identical timestamps, bad delta conversions, or label collisions. Inspect errors/rejections, source identity, and backend acceptance.

### 20.21. Capstone exercise — choosing an integration path and proving evidence

A team has:

```text
Source: 3 checkout Pods in prod-eu, OTel SDK Metrics + Traces.
Prometheus: stores Counter, Gauge, Histogram, and exemplars.
Grafana: displays p95 and clicks exemplars to open Tempo traces.
Collector: receives OTLP gRPC, transforms resource attributes.
Requirements: preserve service.instance.id, route/status, trace links; zero PII leaks.
```

Propose a pre-production verification plan.

**Sample solution:**

1. **Contract:** lock `Resource(service.name,service.namespace,service.instance.id,k8s.cluster.name)`, metric names/types/units/temporality, DP attributes, and exemplar policies.
2. **Transport:** SDK→Collector `otlp` receiver→`otlp_http` exporter→Prometheus `--web.enable-otlp-receiver`; set full/base URLs properly, never sending gRPC to Prometheus HTTP.
3. **Identity:** verify three distinct `instance` label sets, `target_info`, and promoted cluster label; disallow shared instance IDs across Pods.
4. **Numbers:** send cumulative golden Counter/Gauge and histogram bucket tests; verify `query_range` raw samples/timestamps and histogram count/sum/buckets without asserting `rate` equals raw differences over mismatched windows.
5. **Exemplars:** trigger a sampled canary trace measurement with a known `trace_id`; confirm `/api/v1/query_exemplars` returns matching `seriesLabels`, value, and timestamp.
6. **Traces:** Collector traces pipeline ships to Tempo; Grafana Prometheus exemplar link maps `trace_id` to Tempo and click-through opens the matching trace.
7. **Privacy:** audit DP/resource labels, `target_info`, exemplar filtered attrs, and traces; scrub PII via policy before production.
8. **Cardinality:** compare active series across the 3 Pods before/after promotion; ensure `request_id`/`trace_id` are absent from series labels.
9. **Fault tests:** bad OTLP endpoint, duplicate instance ID, unsampled span, Collector exporter failure; confirm alerts detect each.
10. **Rollout:** canary→staging→production, recording per-layer PASS/FAIL with versions, schema ownership/rollback, and historical anomaly handling.

**Pass condition:** metrics exist **and** identities are accurate, numbers match, histograms are valid, exemplars are stored, Grafana opens traces, and zero PII leaks or unhandled duplicate series exist.

## 21. Acceptance checklist and references

### 21.1. Transport and integration path configuration

- [ ] Selected **one primary ingest path** per logical metric stream, never dual-writing duplicate series into one backend.
- [ ] Prometheus/Collector/SDK versions and component availability documented in the report.
- [ ] If using direct OTLP, enabled `--web.enable-otlp-receiver` and secured the push endpoint against unauthorized access.
- [ ] Final OTLP HTTP endpoint hits `/api/v1/otlp/v1/metrics` on the Prometheus receiver.
- [ ] Verified `OTEL_EXPORTER_OTLP_ENDPOINT` is a **base URL** appending `/v1/metrics` while `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` is a **full signal URL** per OTel spec.
- [ ] Not sending gRPC when the server only serves OTLP HTTP on its web listener.
- [ ] Tracking exporter success/failure/retry/partial rejections; never stopping verification at HTTP 200.
- [ ] Collector `service.pipelines.metrics` actually wires required receivers/processors/exporters.
- [ ] Documented transformations that alter Resource/DP attributes, metric names, units, or temporality.
- [ ] If using Collector `prometheus` exporter, Prometheus scrapes the right `/metrics` endpoint.
- [ ] If requiring exemplars over Prometheus pull exporter, verified `enable_open_metrics` and exposition/content negotiation.
- [ ] If using remote write, enabled the right receiver/protocol without confusing Remote Write path and OTLP HTTP path.
- [ ] TLS/auth/tenant/NetworkPolicy and quotas enforced; zero unauthenticated public ingest.

### 21.2. Resource, Scope, and identity

- [ ] Verified `service.name`, `service.namespace`, and `service.instance.id` are populated in SDK Resource.
- [ ] Distinct instances hold **distinct logical identities**; zero duplicate writers sharing one Prometheus label set.
- [ ] `job`/`instance` outputs match the chosen ingest path's mapping.
- [ ] Verified datapoint attributes `route`/`status` against final Prometheus labels.
- [ ] No dropped/accidental labels or attribute collisions during dot→underscore normalization.
- [ ] `Instrumentation Scope` preserved if needed to separate identically named instruments.
- [ ] `target_info` appears with accurate Resource metadata when generation conditions hold.
- [ ] Directly filtered Resource attrs are **selectively promoted** or validly joined.
- [ ] Never confused Resource metadata on `target_info` with labels on every DP metric.
- [ ] Never promoted `trace_id`, `request_id`, or user IDs onto metric series labels.
- [ ] Checked scope/resource changes and rollout churn against contract.
- [ ] Never used a global processor to stamp incorrect cluster/tenant onto a multi-source shared Collector.
- [ ] Per-instance and per-environment/cluster/tenant inventory checked for collisions.

### 21.3. Metric names and numbers

- [ ] Translation strategy explicitly recorded: `UnderscoreEscapingWithSuffixes` or another justified option.
- [ ] Metric name inventory and query compatibility verified after naming/UTF-8 changes.
- [ ] Actual metric type/monotonicity/unit match the source instrument.
- [ ] Counter temporality **cumulative/delta** confirmed and converted at exactly one hop if needed.
- [ ] Verified Counter raw points/timestamps and legitimate resets without confusing multi-writer collisions for restarts.
- [ ] Never used `sum()` to “turn delta into cumulative” or perform HA dedup.
- [ ] Never treated `increase(...[5m])` as an exact raw event count when query window/extrapolation differs from the golden interval.
- [ ] Gauge values compared against source snapshots/timestamps without treating falling Gauges as Counter resets.
- [ ] Distinguished Prometheus scrape sample counts from application event counts.
- [ ] Classic histogram OTel per-bucket counts properly summed into cumulative `_bucket{le}`.
- [ ] Histogram `_count`, `_sum`, `+Inf`, units, and labels consistent for the same observation set.
- [ ] Native histograms use proper native queries without expecting classic `_bucket`.
- [ ] PromQL `histogram_quantile` treated as a bucket-resolution estimate.
- [ ] Zero unexplained duplicate/out-of-order/too-old rejections or samples dropped by retry limits.
- [ ] Timestamps compared with justified tolerances (nanoseconds vs milliseconds, push time vs scrape time).
- [ ] Floats compared within reasonable relative/absolute tolerances; integers exact when untransformed.

### 21.4. Exemplars and traces

- [ ] SDK implementation enables exemplar support for the metric type.
- [ ] Understood `TraceBased`/`AlwaysOn`/`AlwaysOff` filters and reservoir sampling limits.
- [ ] At least one canary measurement recorded inside a **sampled trace** context if trace-linked exemplars are tested.
- [ ] Not expecting every single histogram observation to retain an exemplar.
- [ ] Exemplar does not expose `trace_id` as a primary metric series label.
- [ ] Pipeline/exporter supports forwarding exemplars over the active **protocol/metric type**.
- [ ] With Collector Prometheus exporter, OpenMetrics exposition/negotiation verified; native-hist exemplar limits noted per version.
- [ ] Prometheus/backends store and query exemplars; checked `/api/v1/query_exemplars`.
- [ ] `seriesLabels` match source metric name/instance/route/status/bucket identity.
- [ ] `exemplars[].labels.trace_id`/`span_id` match canary context, with right unit/time for value/timestamp.
- [ ] Grafana Prometheus datasource enables exemplar visualization with accurate `trace_id` mapping.
- [ ] Clicking the exemplar opens the **real trace** in Tempo/Jaeger/tracing backend under matching tenant/role.
- [ ] If trace is missing, investigated traces pipeline/retention/sampling/auth independently rather than blaming metrics.
- [ ] Exemplar `filtered_attributes` leak zero PII/secrets even when stripped from DP metric labels.
- [ ] When a path lacks native-hist exemplar support, recorded **NOT_SUPPORTED** explicitly and switched paths if mandatory.

### 21.5. Rollout and operations

- [ ] Golden input dataset prepared pre-integration alongside expected output label schemas.
- [ ] PASS/FAIL matrix completed for transport, identity, Counter/Gauge/histogram, exemplars/tracing, and privacy.
- [ ] Settle window sized to export/batch/scrape intervals and retries.
- [ ] Tested multi-instance behavior and resource changes across rollouts.
- [ ] Checked Prometheus/Collector rejection metrics, not just dashboards.
- [ ] Executed canary testing before broad rollout.
- [ ] Recording/alerting rules and Grafana query migration plans ready when metric names change.
- [ ] Rollback plan covers config + source schema + trace datasource/tenant routing.
- [ ] Understood rollback does not rename or rewrite previously corrupted historical data.
- [ ] Data quality report documents affected timestamp ranges whenever historical data is impacted.
- [ ] Clear ownership assigned across instrumentation, Collector, Prometheus, Grafana, and trace backend.

### 21.6. One-minute cheat sheet

| What you see | What to check |
|---|---|
| OTLP POST succeeds | Query receiver and inspect partial success/rejections |
| Metric exists yet `instance` missing | OTel Resource, Collector transforms, `job/instance` mapping |
| `k8s_cluster_name` missing on metric | `target_info` vs promoted resource |
| Counter values grow wrongly | Delta/cumulative, start time, multi-writer, out-of-order |
| Gauge “frozen” | Export interval, Collector exporter caching, scrape timestamps |
| `_bucket` empty | Metric name translation, native histogram representation |
| Histogram p95 wrong | Boundaries, units, cumulative buckets, query grouping |
| Missing exemplars | SDK filter/reservoir, exporter support, OpenMetrics/OTLP, API |
| Exemplar present, trace missing | Tracing pipeline, Grafana link, tenant, retention |
| Metrics accurate yet cardinality spikes | Resource promotion, Scope labels, version/pod/trace IDs |

### 21.7. Five core rules

**1. Source identity must be proven inside Prometheus.** OTel Resource + Scope + datapoint attributes are not preserved automatically if translators/processors drop keys. Verify Prometheus `__name__` and complete label sets, especially `job/instance`.

**2. Accurate values require understanding temporality and units.** Cumulative Sum, Delta Sum, Gauge, Histogram/ExponentialHistogram cannot be validated by eyeballing a chart line. Inspect raw points, Counter resets, histogram count/sum/buckets, and timestamps explicitly.

**3. Exemplars stay outside primary series labels.** `trace_id`/`span_id` belong in exemplar metadata; exemplar sampling does not equal full trace sampling and will not attach to every observation.

**4. An exemplar can be right while trace lookup fails.** Prometheus exemplar storage and Tempo/Jaeger tracing pipelines are two separate systems. Ensure proper Grafana linking, trace persistence, and valid query scope/auth/retention.

**5. Accept across three layers with evidence.** Transport **PASS**, Metric schema/numbers **PASS**, Exemplar+Trace **PASS** where required; if unsupported on a path, explicitly mark `NOT_SUPPORTED` instead of faking green.

### 21.8. Official documentation: Prometheus

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP HTTP receiver, `--web.enable-otlp-receiver`, Resource mapping, `target_info`, translation strategies, out-of-order, and delta temporality.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `series`, `metadata`, and `/api/v1/query_exemplars` (experimental).
- [Prometheus — UTF-8](https://prometheus.io/docs/guides/utf8/): name translation, quoted metric/label names, and OTel metric compatibility.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name + labels forming time-series identity.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, timestamps/lookback/staleness.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, `on`/`group_left`, histogram aggregation.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `histogram_quantile`, `histogram_count`/`histogram_sum`, `info`.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): histogram samples, schema, and conversion/queries.
- [Prometheus — Remote Write 1.0](https://prometheus.io/docs/specs/prw/remote_write_spec/) and [Remote Write 2.0](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): wire formats distinct from OTLP and compatibility.

### 21.9. Official documentation: OpenTelemetry

- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Resource/Scope, metric identity, temporality, single-writer, Gauge/Sum/Histogram/ExponentialHistogram, and exemplar semantics.
- [OpenTelemetry — Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/): ExemplarFilter (TraceBased/AlwaysOn/AlwaysOff), reservoir, and risk of filtered attributes exposing dropped fields.
- [OpenTelemetry — Prometheus/OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): conversion of Counter/Histogram/native hist/exemplar, `trace_id`/`span_id`, Resource/Scope mapping.
- [OpenTelemetry — OTLP Exporter Protocol](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): base endpoint vs per-signal URL, HTTP/gRPC, and retry semantics.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receiver/processor/exporter pipelines and config validation.
- [OpenTelemetry — Transforming telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/): processors modifying Resource/attributes, filtering, renaming, and identity impact.
- [OpenTelemetry — Prometheus client libraries compatibility](https://opentelemetry.io/docs/compatibility/prometheus/client-libraries/): resource/`target_info`, Scope info, cumulative temporality.
- [OpenTelemetry — OTLP Metrics export to Prometheus](https://opentelemetry.io/docs/compatibility/prometheus/otlp-metrics-export/): configuring SDK/Prometheus OTLP ingestion, cross-checking per-signal URL against OTLP spec.

### 21.10. Collector component docs and Grafana

- [OpenTelemetry Collector — Prometheus exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `enable_open_metrics`, Scope/Resource mapping, `target_info`, `metric_expiration`, `send_timestamps`, and native histogram exemplar limitation.
- [OpenTelemetry Collector — Prometheus remote write exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): exporter queue/WAL, config/version aliases, resource labeling.
- [OpenTelemetry Collector — OTLP HTTP exporter README](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md): signal endpoints, component naming, and HTTP OTLP export.
- [Grafana — Configure Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): exemplars, trace ID label mapping, and linking to tracing datasources.
- [OpenTelemetry — Exemplars in Grafana (.NET example)](https://opentelemetry.io/docs/languages/dotnet/metrics/exemplars/): generating exemplars inside sampled span contexts and visualization.

**Conclusion:** OpenTelemetry–Prometheus integration succeeds only when, starting from **a specific measurement**, you can trace **Resource/Scope identity → Prometheus series labels → accurate values and timestamps → exemplar on the right series → retrievable matching trace**. Record evidence for every step; a chart showing lines never substitutes for proving data correctness.
