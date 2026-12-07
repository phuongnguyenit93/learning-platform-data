# Mapping metric names, units, and resource attributes to labels

## 1. Why is mapping OpenTelemetry to Prometheus a data contract?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we use Prometheus to collect time series, design labels, write PromQL and recording/alerting rules, build Grafana dashboards, control cardinality, and operate TSDB. When applications are instrumented with **OpenTelemetry (OTel)**, a translation occurs between the **OTLP metrics model** and the **Prometheus metric name + labels model**.

For example, a Checkout service emits an OTel Histogram:

```text
Metric name: http.server.request.duration
Metric unit: s
Metric type: Histogram
Resource:    service.name="checkout-api", service.namespace="shop",
             k8s.namespace.name="checkout", deployment.environment.name="prod"
Datapoint:   http.request.method="GET", http.response.status_code=200
```

Along a translation path using default name normalization and suffixes, it can become classic histogram series in Prometheus:

```promql
http_server_request_duration_seconds_bucket{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200",le="0.5"}
http_server_request_duration_seconds_sum{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200"}
http_server_request_duration_seconds_count{job="shop/checkout-api",instance="...",http_request_method="GET",http_response_status_code="200"}
```

This is an **illustrative result**, with no guarantee every pipeline, version, or histogram type generates these exact three series. If native histograms are used, names/sample structures differ; if an unescaped UTF-8 strategy is chosen, metric/label names retain dots; Resource attributes may reside in `target_info` instead of appearing on every series.

A minor oversight during mapping can cause:

- Dashboards querying `http_server_request_duration_seconds_count` while new data emits `http.server.request.duration_seconds_count` → **empty queries**.
- Unit declared as `ms` while viewers assume seconds → **latency SLOs off by 1,000×**.
- `service.name` sits in Resource while dashboards filter on an unpromoted `service_name` label → **lost service breakdown**.
- Every Pod UID, request ID, or trace ID copied onto every metric → **exploding cardinality**.
- Two distinct OTel names normalized into the same Prometheus name → **series collision** or ingest failures.
- Two distinct resources sharing the same `job/instance` → ambiguous `target_info` joins, hard-to-recover metric provenance.

**Key mindset:** metric mapping is not merely replacing dots with underscores. It is a decision covering **names, units, measurement types, identity, query labels, and operational cost** across the entire pipeline.

### 1.1. Learning outcomes

After this lesson in the **OpenTelemetry** chapter, learners can:

1. Separately identify **Resource attributes, instrumentation scope, metric metadata, and datapoint attributes** in an OTLP payload.
2. Explain name translation rules with/without UTF-8 escaping and with/without unit/type suffixes; predict resulting query names.
3. Interpret UCUM units, `_seconds`, `_bytes`, `_ratio`, `_total` suffixes, and histogram families; avoid confusing renaming with numeric scaling.
4. Distinguish metric datapoint attributes becoming direct labels from Resource attributes defaulting to `job/instance/target_info`.
5. Configure the **Prometheus native OTLP receiver** and **OTel Collector prometheus exporter** for distinct label policies.
6. Use `target_info`/PromQL joins or selective resource attribute promotion; explain cardinality impacts.
7. Handle Kubernetes/cloud labels, unify naming across services, and avoid collisions/metadata churn.
8. Design tests from source → Collector/Prometheus → HTTP query API, distinguishing missing samples, missing labels, and renamed metrics.
9. Build a migration checklist, query/runbook, and verify data accuracy before changing production.

**Scope:** example app names/labels, URLs, clusters, and metrics are illustrative for study; never assume any exporter/receiver is enabled by default. OTel Collector and Prometheus options vary by version; verify against official documentation and the actual running configuration.

## 2. The OTLP model: not every attribute is a metric label

OTLP Metrics are organized hierarchically:

```mermaid
flowchart TD
    A["ResourceMetrics"] --> R["Resource attributes<br/>service.name, k8s.pod.name, cloud.region"]
    A --> B["ScopeMetrics"]
    B --> S["Instrumentation Scope<br/>name, version, schema URL"]
    B --> M["Metric<br/>name, unit, description, type"]
    M --> D["DataPoints"]
    D --> P["Datapoint attributes<br/>http.request.method, status_code"]
    D --> V["Value, timestamps,<br/>exemplars, buckets"]
```

### 2.1. Resource attributes describe the observed entity

Example:

```yaml
resource:
  attributes:
    service.name: checkout-api
    service.namespace: shop
    service.instance.id: checkout-7f8c-1
    service.version: 2.7.0
    deployment.environment.name: production
    k8s.cluster.name: test-east
    k8s.namespace.name: checkout
    k8s.pod.name: checkout-7f8c-abc12
    cloud.region: ap-southeast-1
```

This is a **human-readable illustration**, not raw OTLP protobuf JSON structure. Resource attributes belong to the **producer context**, applying across many metrics within the same ResourceMetrics; they are **not per-Datapoint labels** in the OTLP model.

### 2.2. Datapoint attributes split a metric into series

Example attributes on an **HTTP request measurement**:

```yaml
datapoint_attributes:
  http.request.method: GET
  http.response.status_code: 503
  url.scheme: https
```

In Prometheus, these attributes typically become **series labels** when the exporter/receiver translates to Prometheus. Under underscore escaping:

```text
http.request.method        → http_request_method
http.response.status_code  → http_response_status_code
url.scheme                 → url_scheme
```

Do not assume `method` or `code` will be the label names after conversion: those appear in traditional Prometheus instrumentation, whereas **OTel semconv uses different keys**. Dashboards/rules must rely on the actual names in TSDB.

### 2.3. Metric metadata and datapoints are two separate layers

| OTLP Layer | Example | What it typically becomes in Prometheus |
| --- | --- | --- |
| Metric name | `http.server.request.duration` | Metric name after translation |
| Metric unit | `s` | Unit metadata/suffix like `_seconds` per strategy |
| Metric type | Histogram/Sum/Gauge | Histogram/counter/gauge family, with suffixes where needed |
| Description | HTTP server latency | HELP metadata when supported by exporter |
| Datapoint attributes | `http.request.method=GET` | Series labels such as `http_request_method` |
| Resource attributes | `service.name=checkout-api` | `job/instance/target_info` and/or promoted labels |
| Instrumentation scope | Library name/version | Scope metadata/labels per exporter/option |
| Exemplars | Trace-linked measurement | Exemplar data when supported by path, **not auto-converted to `trace_id` labels** |

### 2.4. Example: same Resource, multiple datapoints

```text
Resource:
  service.name=checkout-api
  service.instance.id=checkout-7f8c-1

Metric:
  http.server.request.duration, unit=s, Histogram

Datapoints:
  {http.request.method=GET,  http.response.status_code=200}
  {http.request.method=POST, http.response.status_code=200}
  {http.request.method=POST, http.response.status_code=503}
```

Three datapoints have **distinct attribute combinations** and produce multiple series when translated (for classic histograms, multiple bucket series per combination). Identical Resource attributes do not merge the three datapoints into one; they merely supply shared context.

### 2.5. Do not turn every piece of OTel metadata into Prometheus labels

OTel can attach highly dynamic values: Pod UID, container ID, raw URLs, user identities, request IDs, or trace/span links. Copying everything into labels causes:

- New series created whenever any value changes.
- Growing head memory/index/WAL and remote write volume.
- Slower `sum by(service)` queries and dashboards.
- Risk of exposing identifiers/sensitive values.
- Unstable `target_info` joins as resource metadata churns.

**Principle:** only select attributes useful for **filtering, grouping, and ownership**, and verify the cardinality budget of each metric family.

## 3. Three OTel → Prometheus integration paths to distinguish

The exact same OTLP data can take different paths with **translation configured in different places**.

### 3.1. Path A — OTel Collector exposes Prometheus exposition for scraping

```mermaid
flowchart LR
    APP["App SDK / OTLP"] --> COL["OpenTelemetry Collector<br/>receivers + processors"]
    COL --> EXP["prometheus exporter<br/>HTTP /metrics"]
    PROM["Prometheus scrape job"] -->|GET /metrics| EXP
    PROM --> TSDB["Local Prometheus TSDB<br/>PromQL / Grafana"]
```

The Collector uses `exporters.prometheus` (in distros containing this component) to **listen** on an address and expose Prometheus exposition. Prometheus **pulls** data via scrape. Name and label rules come from the Collector exporter, Prometheus scrape target relabeling, and protocol negotiation.

### 3.2. Path B — Collector pushes OTLP/HTTP directly into Prometheus

```mermaid
flowchart LR
    APP["App SDK / OTLP"] --> COL["OpenTelemetry Collector"]
    COL -->|POST OTLP/HTTP Protobuf| RECEIVER["Prometheus OTLP receiver<br/>/api/v1/otlp/v1/metrics"]
    RECEIVER --> TSDB["Prometheus TSDB<br/>PromQL / Grafana"]
```

Prometheus supports a **native OTLP receiver** (enabled via `--web.enable-otlp-receiver`); OTLP/HTTP is sent via POST to `/api/v1/otlp/v1/metrics`. This is **not** the Remote Write endpoint and not Prometheus's `/metrics` scrape endpoint.

On this path, **Prometheus's own `otlp:` config** controls `translation_strategy`, `promote_resource_attributes`, and `keep_identifying_resource_attributes`.

### 3.3. Path C — Collector uses Prometheus Remote Write exporter

```text
App → OTLP → Collector
       → prometheusremotewrite exporter
       → Backend Remote Write endpoint
       → Query frontend / PromQL-compatible API
```

Remote Write sends samples using the Prometheus Remote Write protocol, distinct from OTLP/HTTP. A Remote Write receiver backend may provide its own naming/label mapping and query API. Do not apply Prometheus server's `otlp.promote_resource_attributes` config to a Remote Write backend expecting it to take effect.

### 3.4. Comparison to avoid misplacing options

| Question | Collector `prometheus` exporter | Prometheus OTLP receiver | Collector remote write exporter |
| --- | --- | --- | --- |
| Who initiates the final data connection? | Prometheus **GETs** exporter `/metrics` | Collector/SDK **POSTs** OTLP | Collector **POSTs** Remote Write |
| Wire format | Prometheus/OpenMetrics exposition | OTLP/HTTP protobuf | Prometheus Remote Write |
| Where primary translation strategy sits | `exporters.prometheus.translation_strategy` | Prometheus's `otlp.translation_strategy` | Per exporter/backend/version |
| Resource → labels | `resource_constant_labels` or Collector mapping | `otlp.promote_resource_attributes` | Per exporter config/translator |
| `target_info` | Can be emitted by exporter | Can be generated on OTLP ingest | Per exporter/backend |
| Does Prometheus need a scrape job? | **Yes** | **No** for OTLP flow | **No** for Remote Write flow |
| Typical risk | Multiple Collector exporters scraped / target label conflicts | Unprotected OTLP ingress, resource identity, and OOO | Queues/retries, backend labels, and ingestion limits |

**Do not “enable all three paths just to be safe” if the same metric flows to the same TSDB.** It can create two copies with differing labels making `sum(rate(...))` double count, or identical labelsets/timestamps causing sample conflicts.

## 4. Metric renaming rules: dots, suffixes, and UTF-8

OpenTelemetry semantic conventions typically use hierarchical dot-separated names, such as `http.server.request.duration` or `system.filesystem.usage`. Traditional Prometheus prefers alphanumeric characters, underscores, and colons. Prometheus 3.x supports UTF-8 in metric and label names, yet **legacy-convention translation remains the default** in many OTLP paths.

### 4.1. Default strategy: `UnderscoreEscapingWithSuffixes`

According to Prometheus OTLP receiver and Collector exporter docs:

- Characters incompatible with classic naming conventions (such as `.`) are converted/escaped to `_`.
- Metric names may receive a meaningful UCUM **unit suffix**.
- Monotonic sums/counters may receive a `_total` suffix per translator rules.
- Classic histogram exposition also creates `_bucket`, `_sum`, `_count` series suffixes.
- Attributes becoming labels are also translated, with specific rules for leading characters/underscores.

Examples **under this strategy**—do not treat as immutable names across all pipelines:

| OTel metric name | Unit | Assumed type | Common Prometheus name/family |
| --- | --- | --- | --- |
| `http.server.request.duration` | `s` | Explicit Histogram | `http_server_request_duration_seconds_bucket/_sum/_count` |
| `http.server.request.count` | `{request}` | Monotonic Sum | `http_server_request_count_total` |
| `system.filesystem.usage` | `By` | Gauge | `system_filesystem_usage_bytes` |
| `system.memory.utilization` | `1` | Gauge | `system_memory_utilization_ratio` (per current translator rules) |
| `system.network.dropped` | `{packet}` | Monotonic Sum | `system_network_dropped_total` |
| `app.queue.depth` | `{item}` | Gauge | `app_queue_depth` |
| `checkout.payment.latency` | `ms` | Histogram | `checkout_payment_latency_milliseconds_bucket/_sum/_count` |

**Note:** historical naming/SDKs and conversion modules vary across versions. Do not predict a metric name simply by replacing dots; check **type, unit, translation strategy, name collision handling, and actual output**.

### 4.2. Do not append suffixes twice

An OTel metric whose name already contains a unit/type suffix may pass through a translator that also appends a suffix. Translators have rules to avoid some duplicate suffixes, yet **not every custom name gets smartly fixed**.

Recommendation from OTel semantic conventions: **name the metric after the measured quantity and declare the unit in metadata**, rather than baking unit suffixes into the name when following OTel standards. For example, prefer `checkout.payment.latency` with unit `s` over `checkout_payment_latency_seconds` paired with a conflicting unit `ms`.

### 4.3. Four translation strategies

| Strategy | Names with dots | Unit/type suffix | When to consider |
| --- | --- | --- | --- |
| `UnderscoreEscapingWithSuffixes` | Replaced with `_` | Yes | Default, easiest integration with classic Prometheus dashboards |
| `UnderscoreEscapingWithoutSuffixes` | Replaced with `_` | No | When avoiding suffixes while accepting collision risk |
| `NoUTF8EscapingWithSuffixes` | Preserves chars like `.` | Yes | Prometheus 3.x and UTF-8-aware readers |
| `NoTranslation` | Preserves name verbatim | No | Only with strict testing due to collision/PromQL UX; status may be experimental depending on component |

For a **counter** named `checkout.requests` with unit `{request}`, typical outputs are:

```text
UnderscoreEscapingWithSuffixes     → checkout_requests_total
UnderscoreEscapingWithoutSuffixes  → checkout_requests
NoUTF8EscapingWithSuffixes         → checkout.requests_total
NoTranslation                      → checkout.requests
```

### 4.4. UTF-8 support is distinct from name translation

Prometheus can **accept** dotted/UTF-8 names, yet if the OTLP receiver still has `translation_strategy: UnderscoreEscapingWithSuffixes`, it stores underscore names. To keep OTel names when Prometheus supports them, **explicitly choose the strategy** and verify:

- PromQL syntax, dashboards, and alert/recording rules.
- Exporter content negotiation and `Accept` header/escaping scheme over scrape paths.
- Whether Prometheus UI, Grafana, and downstream tools handle the new names.
- That removing suffixes introduces no name collisions.

To query a dotted name on Prometheus supporting extended name syntax, an explicit form is:

```promql
{__name__="checkout.requests_total",job="shop/checkout-api"}
```

Whereas with normalized names:

```promql
checkout_requests_total{job="shop/checkout-api"}
```

**Do not rewrite all dashboards to the new syntax merely because the server is Prometheus 3.x**; verify ingested sample names and full-chain compatibility first.

## 5. Units of measurement: suffixes do not imply numeric scaling

OpenTelemetry recommends units following **UCUM (Unified Code for Units of Measure)**. Metric units are typically instrument/metric metadata; Prometheus conventions express units in the **metric name**.

### 5.1. Common UCUM reference table

| OTel unit | Quantity | Typical Prometheus suffix | Notes |
| --- | --- | --- | --- |
| `s` | Time | `_seconds` | Standard Prometheus unit for duration |
| `ms` | Milliseconds | `_milliseconds` | **Do not assume values are scaled to seconds** |
| `us` | Microseconds | `_microseconds` | Verify decimal scaling if standardized by org |
| `ns` | Nanoseconds | `_nanoseconds` | Remains nanoseconds unless explicitly converted |
| `By` | Bytes | `_bytes` | OTel distinguishes `By` from `B`/other symbols |
| `KiBy` | KiB | `_kibibytes` | Base 1024 |
| `MiBy` | MiB | `_mebibytes` | Not equivalent to `_bytes` |
| `1` | Dimensionless | May become `_ratio` in some Gauge translators | Often 0–1 for utilization, per semconv |
| `%` | Percent | `_percent` | 75 usually means 75%, unlike 0.75 ratio |
| `{request}` | Request event count | No unit added from braces | Counter type may add `_total` |
| `{packet}` | Packet count | No unit suffix added | Does not require `packets` in the name |
| `By/s` | Byte transfer rate | `_bytes_per_second` | Name only if conversion does not scale values |

Suffixes reflect the **translator rules** in use. Inspect OTel source metadata and actual Prometheus output rather than guessing rigidly from convention.

### 5.2. Crucial example: milliseconds are not seconds

Suppose an OTel Histogram:

```text
name: checkout.payment.latency
unit: ms
sum of observed durations: 1500
count: 3
```

With a typical translator, the family might be:

```text
checkout_payment_latency_milliseconds_sum   1500
checkout_payment_latency_milliseconds_count 3
```

Mean = `1500/3=500 milliseconds`, equal to **0.5 seconds**. If a team renames it to `checkout_payment_latency_seconds` without **dividing observed durations/bucket boundaries by 1000**, dashboards may display **500 seconds**.

**Do not use label/metric renaming as a substitute for numeric unit conversion.** Translators may add unit suffixes without scaling all values to base units; OpenTelemetry's translator README explicitly states it does not attempt to convert non-base units to base units.

### 5.3. Converting histogram units is harder than converting a gauge

Properly converting a `ms → s` histogram requires:

- Dividing **Sum** of durations by 1000.
- Scaling **Explicit bucket boundaries** from 50, 100, 500 milliseconds to 0.05, 0.1, 0.5 seconds.
- Leaving **Bucket counts** and total count unscaled (not divided/multiplied by 1000).
- Correctly interpreting **Exemplars**/sample values in the same unit.
- Accounting for **Native histograms** having their own bucket schema; you cannot manipulate `le` via classic rules if samples are native.

Changing `_milliseconds` to `_seconds` in the metric name without scaling boundaries/sum causes **systematically wrong p95s**. Perform tested conversions in instrumentation/processors, then update dashboards/rules.

### 5.4. Units `1` and `%` are not interchangeable

```text
CPU utilization 0.82 with unit "1" → 82% when displayed as percent (0–1)
CPU utilization 82   with unit "%" → 82% when displayed as percent (0–100)
```

If data is already 0.82 on a ratio scale while the Grafana panel is set to percent (0–100), viewers see **0.82% instead of 82%**. Conversely, multiplying a percentage metric by 100 yields 8,200%.

When seeing `system_memory_utilization_ratio`, never assume the unit or ratio suffix automatically multiplied values by 100. Compare **sample value, OTel instrument unit, and panel unit**.

### 5.5. Naming conventions do not replace metric semantics

A metric named `checkout_payment_errors_total` does not prove data is a monotonic cumulative counter if the upstream instrument actually records reset/interval values. A `*_bytes` metric is not guaranteed to be RSS vs working set. **A name is a contract promise**; inspect OTel instrument type, temporality, description, and collection method.

## 6. How metric type shapes the Prometheus family and queries

In OTLP, measurement types include **Gauge, Sum, Histogram, ExponentialHistogram, Summary** per data model/producer support. In Prometheus, float/counter, classic/native histograms, and metadata have distinct query patterns.

### 6.1. Monotonic Sum → Counter (given matching temporality)

A **monotonic and cumulative** OTel Sum represents a non-decreasing quantity between resets, matching a Prometheus Counter.

```text
OTel:
  name = checkout.payment.attempts
  unit = {attempt}
  type = Sum
  is_monotonic = true
  aggregation_temporality = CUMULATIVE

Prometheus under WithSuffixes:
  checkout_payment_attempts_total
```

Query:

```promql
sum by (job, result) (
  rate(checkout_payment_attempts_total[5m])
)
```

Here `result` must be a real datapoint attribute; never assume every instrument emits it. `rate()` applies to **cumulative counters**, not raw Delta sums sent unconverted.

### 6.2. Delta temporality: do not treat every Sum as a cumulative counter

OTel supports **Delta** and **Cumulative** temporality. With Delta, each datapoint reports the increment over one interval rather than the total since process start.

Example:

```text
Interval 1: 10 requests
Interval 2: 15 requests
Interval 3: 8 requests
```

If `10, 15, 8` are stored as a cumulative counter and queried with `rate()`, the drop 15 → 8 may be misinterpreted as a **counter reset**, even though 8 was simply the count in interval three.

To achieve proper Prometheus Counter semantics, use a **Delta → Cumulative conversion** supported by the pipeline/backend. Prometheus's OTLP receiver documents an **experimental** feature flag for delta-to-cumulative conversion; do not assume it is enabled everywhere. Choose temporality at the SDK/Collector and test resets/restarts before acceptance.

### 6.3. Non-monotonic Sum and Gauge

A non-monotonic OTel Sum or a Gauge reflects values that can rise and fall, such as queue depth/current connections. Do not slap on `_total` and call `rate()` assuming counter behavior:

```promql
app_queue_depth{job="shop/checkout-api"}
```

or:

```promql
max_over_time(app_queue_depth{job="shop/checkout-api"}[10m])
```

Which metric type a non-monotonic OTel Sum maps to depends on translator/spec; verify `TYPE`/OTLP source instead of trusting suffixes.

### 6.4. Explicit Histogram → classic histogram (when the path selects this form)

An OTel Histogram has bucket counts, boundaries, and sum/count. When exported as a classic histogram, Prometheus typically holds:

```promql
http_server_request_duration_seconds_bucket{le="0.5",job="shop/checkout-api"}
http_server_request_duration_seconds_sum{job="shop/checkout-api"}
http_server_request_duration_seconds_count{job="shop/checkout-api"}
```

If bucket boundaries are in seconds, `le="0.5"` means **≤0.5 seconds**. p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Use this expression only when buckets are classic float counter series and `job` is the desired grouping dimension. If splitting by service namespace/Kubernetes namespace is needed and labels are absent, handle Resource attributes first.

### 6.5. ExponentialHistogram → native histogram when supported

In current OTel Collector Prometheus exporters, **ExponentialHistogram** can be emitted as a **Prometheus native histogram** if the Prometheus scraper/protocol negotiates native samples. That does not mean every Prometheus version/endpoint enables it or that downstream backends store native samples losslessly.

With native histograms, PromQL typically queries the **metric without `_bucket`**:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_server_request_duration_seconds[5m])
  )
)
```

Do not query classic `_bucket` if the pipeline only stores native histograms. Check **actual sample type and data path**. When classic and native coexist, queries may hit mixed types with warnings/dropped series depending on operator and version.

### 6.6. Exemplars must not be converted to labels on every sample

Exemplars can carry trace/span correlation, e.g. a latency measurement linked to a trace ID. **Do not turn `trace_id`/`span_id` into labels on every histogram bucket or HTTP request**: cardinality explodes and security policies are violated.

If the endpoint/backend supports exemplar storage/querying, keep correlation in the **exemplar layer**. Do not infer that because OTel supports exemplars, every Prometheus exporter/backend passes them end-to-end; each path and version has specific limitations.

### 6.7. Checking TYPE/UNIT metadata after conversion

Via Collector's Prometheus exposition:

```text
# HELP checkout_payment_attempts_total Number of payment attempts
# TYPE checkout_payment_attempts_total counter
checkout_payment_attempts_total{job="shop/checkout-api",result="ok"} 150
```

A native OTLP endpoint does not serve Prometheus exposition on GET; to verify after OTLP ingest, use the **Prometheus query API and metadata API** for your version/backend. Never confuse the POST ingest route with the GET scrape route.

## 7. Datapoint attributes: turning into labels while keeping semantics intact

Attributes belonging to **a datapoint** typically distinguish different time series after translation. With default underscore escaping:

| OTel datapoint attribute key | Common Prometheus label name | Example value |
| --- | --- | --- |
| `http.request.method` | `http_request_method` | `GET` |
| `http.response.status_code` | `http_response_status_code` | `503` |
| `server.address` | `server_address` | `api.internal.example.org` |
| `network.protocol.name` | `network_protocol_name` | `http` |
| `url.scheme` | `url_scheme` | `https` |
| `db.system.name` | `db_system_name` | `postgresql` |
| `messaging.operation.type` | `messaging_operation_type` | `process` |
| `error.type` | `error_type` | `TimeoutError` |

Do not assume every attribute in this table is instrumented on **every metric**; semconv, SDKs, and instrumentation libraries vary, and convention stability evolves.

### 7.1. Value types: string, bool, int, and non-string

Prometheus label values are **strings**. If an OTel attribute is integer HTTP status `503`, the Prometheus label value appears as `"503"`. For boolean `true`, it becomes string `"true"` if retained by the exporter. Complex types like arrays/bytes require translator-specific mapping/serialization—do not assume every value type maps losslessly into a label.

Therefore:

```promql
http_server_request_duration_seconds_count{http_response_status_code="503"}
```

uses string label matching; never write `http_response_status_code=503` like a numeric comparison inside a label matcher.

### 7.2. Label names can collide after normalization

Two attributes:

```text
host.name = "node-a"
host_name = "node-b"
```

both translate to **`host_name`** under underscore escaping. A Prometheus series cannot have two labels with the same name and distinct values. Depending on the converter, data may be dropped/rejected, overwritten, missing a label, or merged improperly.

**Solution:** standardize semantic conventions at the source; pick one canonical attribute key and drop/migrate the other in the pipeline before translation. Never “fix” it by renaming after Prometheus ingest if series identity is already corrupted.

### 7.3. Reserved labels and histogram-generated labels

Prometheus reserves special label meanings:

- `__name__` identifies the metric name in internal selectors.
- Labels starting with `__` are reserved for internal/special mechanisms.
- `le` represents the bucket boundary in classic histograms.
- `quantile` is used in summary exposition.
- `job/instance` in OTLP mapping carry resource/target identity.

If an OTel datapoint already contains an attribute using one of these keys, test conflict resolution. Never allow user-controlled payloads to populate `__name__` or `le` unchecked.

### 7.4. Each label value combination can create another series

Suppose:

```text
5 HTTP methods × 6 status codes × 12 routes × 40 Pods
= 14,400 label combinations
```

That is up to **14,400 label combinations for one metric** if every combination occurs. With a 12-bucket classic histogram, each combination generates 12 `_bucket` series + `_sum` + `_count`:

```text
14,400 × (12 + 2) = 201,600 series
```

This is an **illustrative estimate**, not measured data. Adding `customer_id` with 10,000 values causes explosive growth. `http.route` should be a **route template** like `/orders/{orderId}`, not a raw URL path containing IDs.

### 7.5. Do not copy trace context into labels

OTel tracing and metrics serve different goals. Jumping from a latency spike to a specific request belongs in **exemplars/traces**, not `trace_id`/`span_id` labels spawning millions of values.

### 7.6. Why can `sum by(job)` lose HTTP context?

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

This query intentionally aggregates away `http_request_method` and `http_response_status_code`. If a dashboard wants the 5xx rate, filter status before aggregating rather than expecting dropped labels to reappear:

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
```

This computes the 5xx request rate from histogram `_count` where present; it does not become a **percentage** until divided by the total request rate.

## 8. Resource attributes: `job`, `instance`, and `target_info`

Resource attributes carry context about the emitting entity (service, instance, Pod, region...). In Prometheus's OTLP receiver, **not all Resource attributes are copied onto every series by default**.

### 8.1. Two special attributes for service identity

Per the Prometheus OTLP guide:

```text
service.name          → job
service.namespace     → prefix of job, if present
service.instance.id   → instance
```

Example:

```text
service.name        = checkout-api
service.namespace   = shop
service.instance.id = checkout-7f8c-1

Prometheus:
  job      = "shop/checkout-api"
  instance = "checkout-7f8c-1"
```

Without `service.namespace`, `job` is typically just `service.name`. A restarted process needs a strategy generating **unique and lifecycle-stable instance IDs** to prevent distinct resources from sharing an identity. Missing resource identifiers in OTel leads to hard-to-query/hard-to-join data.

### 8.2. `target_info` holds unpromoted Resource context

A resource:

```yaml
service.name: checkout-api
service.namespace: shop
service.instance.id: checkout-7f8c-1
k8s.cluster.name: test-east
k8s.namespace.name: checkout
k8s.pod.name: checkout-7f8c-abc12
cloud.region: ap-southeast-1
```

can produce an illustrative info series:

```promql
target_info{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  k8s_cluster_name="test-east",
  k8s_namespace_name="checkout",
  k8s_pod_name="checkout-7f8c-abc12",
  cloud_region="ap-southeast-1"
} 1
```

The `1` value of an info metric **is not CPU, QPS, or Pod count**; it exists solely to carry Resource metadata and anchor joins with metrics sharing that identity.

### 8.3. Three identifying attributes may not appear under their raw names

By default in the Prometheus OTLP receiver, `service.name`, `service.namespace`, and `service.instance.id` **are converted into `job/instance`**, so they do not necessarily appear on `target_info` as `service_name/service_namespace/service_instance_id`.

To **retain** these three identifying attributes on `target_info`:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

This is a **Prometheus OTLP receiver option**, not a default across all Collector exporters/backends. It does not copy **all** Resource attributes onto **all** metric series. Never confuse keeping attributes on `target_info` with promoting them onto data series.

### 8.4. Conditions for generating `target_info`

Per the Prometheus OTLP guide, the info metric is typically created when the Resource carries `service.name` and/or `service.instance.id` as identity. If both are missing, `target_info` generation is not guaranteed; additionally, SDKs may synthesize a default `service.name` like `unknown_service...`.

If a join query finds no `target_info`, inspect **source resource metadata and the receiver path**, rather than assuming the Collector dropped labels.

### 8.5. Datapoint attributes differ from identically named Resource attributes

For instance, `k8s.namespace.name` sits in Resource while `namespace` sits on the datapoint. After translation, the two labels become:

```text
k8s_namespace_name  (if promoted/joined from Resource)
namespace           (if belonging to Datapoint)
```

Do not blindly merge or rename them. `namespace` may refer to **Kubernetes namespace**, **service namespace**, or a business concept depending on instrumentation. Your label contract must declare each key's origin and meaning explicitly.

## 9. Prometheus OTLP receiver: selecting which Resource attributes become labels

On the **OTLP/HTTP → Prometheus server** path, Prometheus's `otlp:` config governs how Resource attributes and metric names are processed. Never place these options under `scrape_configs` expecting them to apply to the OTLP receiver.

### 9.1. Enabling OTLP ingestion safely

Prometheus server exposes the endpoint:

```http
POST /api/v1/otlp/v1/metrics
Content-Type: application/x-protobuf
```

Enabled via CLI flag:

```bash
prometheus --web.enable-otlp-receiver --config.file=prometheus.yml
```

This command only illustrates **the flag**, not a complete production deployment (which needs storage path, listen address, and actual flags). **The OTLP receiver is off by default** because Prometheus can run without authentication; exposing a write endpoint without network/auth controls invites ingest abuse and telemetry leaks.

In labs, expose the receiver only on loopback/private networks; production needs a proxy/gateway, TLS, authentication, quotas, and appropriate network policies.

### 9.2. Selective promotion configuration

An illustrative `prometheus.yml`:

```yaml
global:
  scrape_interval: 30s

otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  keep_identifying_resource_attributes: true
  promote_resource_attributes:
    - service.name
    - service.namespace
    - deployment.environment.name
    - k8s.cluster.name
    - k8s.namespace.name

storage:
  tsdb:
    out_of_order_time_window: 30m
```

**Note:** `out_of_order_time_window` is a conditional option letting Prometheus ingest OTLP samples arriving out of order within the configured window. It is **not required for label mapping**, impacts memory/TSDB semantics, and should only be enabled when pipeline batching/replicas truly require it and it has been benchmarked. Config values here are **lab examples** to be checked against your Prometheus version.

Given Resource:

```text
service.name = checkout-api
service.namespace = shop
deployment.environment.name = production
k8s.cluster.name = test-east
k8s.namespace.name = checkout
```

series can look like:

```promql
http_server_request_duration_seconds_count{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  service_name="checkout-api",
  service_namespace="shop",
  deployment_environment_name="production",
  k8s_cluster_name="test-east",
  k8s_namespace_name="checkout"
}
```

Without promotion, **those resource labels do not automatically appear on every metric series**, even though `target_info` may hold them. `service_name` and `service_namespace` here were **actively promoted**, so they repeat information already encoded in `job`.

### 9.3. You should not necessarily promote everything

Prometheus docs also offer:

```yaml
otlp:
  promote_all_resource_attributes: true
  ignore_resource_attributes:
    - k8s.pod.uid
    - container.id
```

Under current Prometheus config rules, `promote_all_resource_attributes` cannot be combined with a `promote_resource_attributes` list. Promote-all can create **huge churn/cardinality**, especially when resource metadata shifts across deploys/restarts; if using an ignore-list, you must audit every newly introduced attribute key.

**Default recommendation in this lesson:** use an **explicit allowlist** of attributes needed for queries/aggregations. Only use promote-all with strong justification and cardinality alerts/guardrails.

### 9.4. `keep_identifying_resource_attributes` is not promote-all

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

retains identifying fields `service.name`, `service.namespace`, and `service.instance.id` on **`target_info`** alongside `job/instance`; it **does not automatically place `service_name` on all business metrics**.

By contrast:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
```

copies `service_name` (under underscore escaping) onto every matching series. Both features can be used together, though that creates **multiple copies of the same metadata**; know why dashboards require each label.

### 9.5. `translation_strategy` must stay consistent

```yaml
otlp:
  translation_strategy: NoUTF8EscapingWithSuffixes
```

keeps dots in metric/label names if the server/PromQL clients support UTF-8 names, while still adding unit/type suffixes. Changing from the default to a new strategy **alters** metric names/label keys, causing TSDB to store **new series**. Historical dashboards, recording rules, and alerts must be migrated—never flip it in an unprepared rollout.

### 9.6. OTLP endpoint differs from remote write endpoint

| Criterion | OTLP receiver | Remote Write receiver |
| --- | --- | --- |
| Enable flag | `--web.enable-otlp-receiver` | `--web.enable-remote-write-receiver` |
| Default Prometheus URL | `/api/v1/otlp/v1/metrics` | `/api/v1/write` |
| Protocol | OTLP/HTTP protobuf | Prometheus Remote Write |
| `otlp.promote_resource_attributes` | **Applies** | Does not apply as an OTLP translator |
| Input labels | Resource + datapoint attributes | Prometheus series labels already finalized by sender/exporter |

A sender receiving HTTP 200 when POSTing to the Remote Write endpoint **does not prove** Prometheus processed OTLP-style Resource attributes; those had to be translated upstream by the exporter, if at all.

### 9.7. Setting the right endpoint in the Collector

When using the OTel Collector `otlphttp` exporter with the exact URL:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

The `endpoint` (base URL) and `metrics_endpoint` (full signal URL) fields on the exporter have **different semantics**. With base `endpoint`, the exporter typically appends `/v1/metrics`; with full `metrics_endpoint`, it does not append the signal path. Misconfiguring this can send POSTs to `.../v1/metrics/v1/metrics` and trigger 404s.

**Note:** the example uses `127.0.0.1` only when Collector and Prometheus server share a network namespace or host. Across two separate Kubernetes Pods, loopback refers to **each Pod individually**; use Service DNS/TLS per your topology.

## 10. OTel Collector `prometheus` exporter: mapping right at the Collector

When apps send OTLP to the Collector and **Prometheus scrapes `/metrics` from the Collector**, fields controlling Resource labels live on the **Collector's exporter**, not under `otlp:` in Prometheus.

### 10.1. Minimal lab pipeline

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889
    translation_strategy: UnderscoreEscapingWithSuffixes
    resource_constant_labels:
      included:
        - service.name
        - service.namespace
        - deployment.environment.name
        - k8s.cluster.name
        - k8s.namespace.name

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

Prerequisites: the Collector build **includes the `prometheus` exporter**, and processes run in a lab where `127.0.0.1:4317/4318/8889` are usable. This is an **illustrative config**, not a complete secure Kubernetes manifest; configure auth/TLS and proper network exposure when deploying.

Prometheus scrapes the Collector exporter on the **same host**:

```yaml
scrape_configs:
  - job_name: otel-collector-checkout
    scrape_interval: 30s
    static_configs:
      - targets:
          - 127.0.0.1:8889
```

In Kubernetes, use private Collector Service DNS/name/port with proper RBAC/NetworkPolicy—**never** point to Prometheus Pod loopback if the Collector runs in a separate Pod.

### 10.2. `resource_constant_labels` is an allowlist, not all of Resource

Current `prometheusexporter` docs support:

```yaml
resource_constant_labels:
  included:
    - service.name
    - k8s.namespace.name
  excluded:
    - k8s.pod.uid
```

- `included` selects keys/patterns copied onto every metric.
- `excluded` removes restricted keys per policy, taking precedence over include.
- If `included` is left empty while `excluded` has entries, the config may be interpreted as **include every attribute except excluded** per exporter docs—not “promote nothing”.
- Output labels still pass through `translation_strategy`.
- Selected Resource attributes may still appear on `target_info` per exporter/spec contract.

**Never blindly configure `included: ["*"]`**, as it can expand to Pod UIDs, container IDs, deployment hashes, and sensitive fields.

### 10.3. Avoid relying on deprecated config options

Some older articles instruct:

```yaml
resource_to_telemetry_conversion:
  enabled: true
```

Current Collector contrib docs mark it **deprecated**, replaced by `resource_constant_labels`; feature gates/defaults change across releases. If running an older Collector version, check its actual schema/feature gates, while new setups should prefer a controlled resource-label allowlist.

### 10.4. The Collector exporter still emits `target_info`

In the `prometheus` exporter, Resource metadata is represented by default on an info metric such as `target_info` (subject to exporter path and data conditions). When resource attrs are not copied onto metric labels, they remain queryable via the info metric/identity join.

Some exporter builds have a feature gate to retain the three identifying resource attributes on `target_info`; **do not assume `keep_identifying_resource_attributes` from Prometheus's OTLP receiver is valid directly under `exporters.prometheus`**. Config names/feature gates belong to each specific component; check its README and version.

### 10.5. Target labels added by Prometheus scrape can conflict

The Collector exporter may emit:

```text
checkout_requests_total{job="shop/checkout-api",instance="checkout-7f8c-1"} 150
```

While the Prometheus scrape job also attaches `job="otel-collector-checkout"` and `instance="collector:8889"` by default. On label collisions, `honor_labels` in the scrape config decides precedence and can generate `exported_job/exported_instance`.

**Key difference:** on the **native OTLP receiver** path, there is no Prometheus scrape step adding Collector target labels; on the **Collector `/metrics` exporter** path, a scrape step adds target labels. The exact same OTLP data can produce different output labels unless designed carefully.

### 10.6. Scope metadata and exporter namespacing

Instrumentation scope can be represented via `otel_scope_info` or labels like `otel_scope_name`, `otel_scope_version` depending on exporter/receiver and version. The Collector exporter also supports a `namespace` prefix, such as:

```yaml
exporters:
  prometheus:
    endpoint: 127.0.0.1:8889
    namespace: platform
```

which prepends `platform_...` to metric names. This is a **metric name namespace prefix**, not a Kubernetes namespace/resource attribute. Once dashboards adopt the new name, removing the prefix becomes another migration.

## 11. Enriching resource attributes in Kubernetes and cloud

SDKs do not always know the Kubernetes cluster/namespace/pod/deployment, especially inside containers, behind gateway Collectors, or when libraries lack Resource detectors.

### 11.1. Sources of Resource attributes

| Source | Typical attributes | Risk |
| --- | --- | --- |
| SDK resource configuration | `service.name`, `service.version`, `service.instance.id` | Unset name/instance ID, shared placeholder across all processes |
| Environment variables | `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` | Wrong hardcoding in deployment templates |
| Kubernetes attributes processor | `k8s.namespace.name`, `k8s.pod.name`, `k8s.node.name` | Fails to match Pod or lacks RBAC |
| Cloud resource detectors | `cloud.provider`, `cloud.region`, `cloud.availability_zone` | Metadata unavailable/inconsistent across zones |
| Custom processors | `deployment.environment.name`, workload labels | Ingesting user-controlled data, injecting sensitive info |

### 11.2. Setting service identity in the SDK

For apps/SDKs supporting OTel environment variables:

```bash
export OTEL_SERVICE_NAME="checkout-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=shop,deployment.environment.name=staging"
```

**Never hardcode the same `service.instance.id` across all Pod replicas.** Each instance needs a distinct, consistent identity so Prometheus recognizes parallel writers. When an orchestrator recreates Pods/processes, instance ID generation must avoid colliding reuse across differing Resource attributes.

### 11.3. Illustrative Kubernetes attributes processor

When the Collector distribution includes `k8sattributes` with sufficient API permissions:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.node.name
        - k8s.deployment.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection
```

**This is only a processor snippet**, not a full Collector pipeline. Wire it into `service.pipelines.metrics.processors` at the proper order and verify API version/distro.

Explanation:

- The processor correlates telemetry ↔ Pod via Resource attribute `k8s.pod.uid` if present.
- Connection-based fallback works for **an agent/DaemonSet receiving directly from Pods**, but is **unreliable when a Collector gateway receives through proxies/NAT/other SDK collectors**.
- RBAC needs list/watch permissions for Pods/namespaces/node metadata; missing RBAC silently breaks enrichment.
- Kubernetes metadata might lack reliable `service.name` labels; standardize from the SDK or owned source metadata.

### 11.4. Kubernetes Resource metadata does not automatically become metric labels

When `k8sattributes` adds `k8s.namespace.name="checkout"` to Resource, the Collector performed **enrichment**, yet unless `resource_constant_labels`/`promote_resource_attributes` selects that key, querying:

```promql
http_server_request_duration_seconds_count{k8s_namespace_name="checkout"}
```

may return **empty**. Check `target_info`, pick promotion, or join. **Enrichment and promotion are two independent steps.**

### 11.5. Cross-service label contract

A contract might specify:

| Information | Standard Resource attr | Prometheus label when underscore-escaped/promoted |
| --- | --- | --- |
| Logical service | `service.name` | `service_name`; also `job` carries service identity |
| Service group | `service.namespace` | `service_namespace`; also prefixes `job` |
| Instance | `service.instance.id` | `service_instance_id`; also `instance` |
| Kubernetes cluster | `k8s.cluster.name` | `k8s_cluster_name` |
| K8s namespace | `k8s.namespace.name` | `k8s_namespace_name` |
| K8s Pod | `k8s.pod.name` | `k8s_pod_name` |
| Deployment | `k8s.deployment.name` | `k8s_deployment_name` |
| Environment | `deployment.environment.name` | `deployment_environment_name` |
| Cloud region | `cloud.region` | `cloud_region` |

**Do not confuse** `service.namespace` with `k8s.namespace.name`: an organization may group multiple services into logical namespace `payments` while running them in Kubernetes namespace `production-apps`.

### 11.6. Stability and churn of resource labels

- `service.name` is usually stable.
- `deployment.environment.name` rarely changes per environment.
- `k8s.cluster.name` partitions clusters sharing service names.
- `k8s.namespace.name` is generally helpful for Kubernetes queries.
- `service.version` changes every release—useful for canary comparisons, but creates new series identities per deploy.
- `k8s.pod.name` changes on rollouts—helpful for Pod debugging, but increases churn.
- `k8s.pod.uid` and `container.id` change on every recreate—generally should not be promoted broadly.

Cardinality budgets must account for **versions/pods/restarts, metric families, and retention duration**, not just active series at one instant.

## 12. Query-time join with `target_info` when avoiding promoting every Resource

When a resource attribute lives only on `target_info`, Prometheus can join it onto business metrics via **shared identifying labels** like `job` and `instance`.

### 12.1. Sample data before joining

```promql
checkout_payment_attempts_total{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  result="ok"
} 150
```

```promql
target_info{
  job="shop/checkout-api",
  instance="checkout-7f8c-1",
  k8s_namespace_name="checkout",
  k8s_cluster_name="test-east"
} 1
```

These are **simulated series**: real samples must be ingested to query them, and Resource identity must match between business metrics and `target_info`.

### 12.2. PromQL join using `group_left`

```promql
sum by (job, k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Interpretation:

1. `rate()` computes Counter rate per original series.
2. `on(job,instance)` selects the shared identity keys on both sides.
3. `group_left(k8s_namespace_name)` pulls the desired Resource label from the info series.
4. Multiplying by the info gauge of 1 **preserves the rate value** while enriching the label.
5. `sum by(job,k8s_namespace_name)` aggregates across results/statuses or instances per scope.

Prerequisite: the right-hand side must have **one matching `target_info` per job/instance pair** at evaluation time. If two distinct `target_info` versions coexist within the lookback window, Prometheus raises a matching error.

**Do not treat `group_left` as a way to bypass many-to-many errors.** If the “one” side has multiple series sharing the join key, fix identity/churn or use an appropriate join mechanism.

### 12.3. The `info()` function can simplify joins

Prometheus guides describe `info()` under **experimental PromQL functions** (version/flag dependent):

```promql
info(
  rate(checkout_payment_attempts_total[5m]),
  {k8s_namespace_name=~".+"}
)
```

Where supported, it enriches labels from `target_info` and selects the newer info series when resource metadata churns. It is **not built into every Prometheus server/backend by default**; some versions require:

```text
--enable-feature=promql-experimental-functions
```

Because this is an experimental feature, test supported versions and query behavior in a lab. Do not rely on it alone for P0 alerts without prior approval.

### 12.4. Joins can return empty even when business metrics have data

If no `target_info` matches:

```promql
rate(checkout_payment_attempts_total[5m])
* on (job, instance) group_left (k8s_namespace_name)
  target_info{k8s_namespace_name!=""}
```

returns an **empty vector** for unmatched series. That does not prove Checkout stopped processing payments; resource metadata may simply be missing or identity changed.

Therefore:

- Alerts like “Checkout requests dropped to zero” should not depend solely on unverified metadata joins.
- For frequently queried dimensions (cluster/namespace/service), **selective promotion** can be simpler.
- For rarely used metadata, query-time joins via `target_info` avoid copying labels onto every series at the cost of query complexity and overhead.

### 12.5. Churn in `target_info` breaks identity

A resource sharing `job/instance` changes `service.version=2.7.0 → 2.8.0`. If old and new info series both sit in the lookback window with differing labels, raw joins hit RHS duplicates. That is a **data identity problem**, not just an `on()` syntax error.

Check:

```promql
count by (job, instance) (target_info)
```

Results greater than 1 require investigation. When an instance ID is reused across two genuinely different Pods, promoting extra labels haphazardly will not fix identity; fix `service.instance.id` generation or ingestion rules at the source.

## 13. Subtle translation bugs that corrupt data

### 13.1. Metric name collisions from dots and underscores

Two OTel metrics emitted together:

```text
checkout.payment.attempts
checkout_payment_attempts
```

Under underscore escaping, **both collapse to the same prefix** `checkout_payment_attempts`. If type/unit/labels also match, they can collide or merge as one logical metric despite different meanings.

**Solution:** inventory OTLP names **before translation**, verify unique post-translation keys, and rename/migrate the instrument at the source rather than patching with `labeldrop`.

### 13.2. Collisions from dropping unit/type suffixes

```text
Metric A: temperature, unit=Cel, Gauge
Metric B: temperature, unit=1, Gauge
```

Under `NoTranslation` or `UnderscoreEscapingWithoutSuffixes`, both share the name `temperature`, even though one is degrees Celsius and the other is a unitless ratio. That is an **arithmetic collision**, worse than missing a series.

Suffixes reduce this risk, though they do not eliminate all collisions when metric names are inconsistent.

### 13.3. Collisions from attribute key normalization

```text
deployment.environment.name  → deployment_environment_name
deployment_environment_name  → deployment_environment_name
```

If both keys exist with differing values, the translator hits two source attributes targeting one output key. Never rely on map iteration order or ad-hoc overwrite behavior. **Standardize input keys** in OTel semantic conventions and the Collector transform processor.

### 13.4. Confusing service namespace with Kubernetes namespace

```text
service.namespace      = "payments"
k8s.namespace.name     = "production"
```

Never map both into a generic `namespace` label without a contract, as one meaning will be lost or overwritten. Keep `service_namespace` and `k8s_namespace_name` (or org-canonical keys) until explicit rules exist.

### 13.5. Changing strategy creates new series, looking like lost metrics

Before migration:

```promql
http_server_request_duration_seconds_count
```

After switching to `NoUTF8EscapingWithSuffixes`:

```promql
{__name__="http.server.request.duration_seconds_count"}
```

Prometheus treats these as **two distinct metric identities**. Old Grafana panels/queries appear empty in the present even while new data ingests; historical data remains under the old name until retention expires.

To migrate safely, query both names over the transition and update recording rules/dashboards/alerts on schedule—never auto-`sum` both forms if they represent the same workload, or you will double count during overlap.

### 13.6. Changing Resource attributes causes series churn

A service used `service.instance.id=checkout-a` across 10 Pods so all instances shared one label; then a deployment switched to unique Pod UIDs. Outcome:

- Before migration, collisions/interleaved instance data likely occurred.
- After migration, many new `instance` values appear.
- Raw `target_info` joins/per-`instance` alerts lose continuity.
- TSDB Head/index and query cardinality fluctuate.

Do not conclude many new series mean “app traffic surged”; it may just be an **identity contract change**.

### 13.7. Metadata errors that queries cannot fix

- Source values in milliseconds while metric is labeled seconds: numeric data **is already wrong**; changing selectors cannot fix it.
- Data from two sources sharing job/instance and labels: **collision/mixed origin**, usually requiring pipeline/identity fixes.
- Metrics lacking Resource attributes because the SDK omitted them: `promote_resource_attributes` cannot invent missing data.
- Rapidly changing Resource metadata: `target_info` churns and breaks joins.
- Histogram losing bucket data during translation: accurate p99 cannot be reconstructed from count/sum.

**Principle:** lossy transformations must be prevented **before ingestion**, not patched inside Grafana afterward.

## 14. PromQL and Grafana after mapping: querying the right identity and unit

### 14.1. Request throughput by service

If the HTTP Histogram is a classic histogram family, use `_count` as the total observations counter:

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Assuming duration records **one observation per HTTP request**, this approximates requests/second. If the metric only measures a subset of requests, do not label it total QPS.

### 14.2. HTTP 5xx ratio

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Result is a **0–1** ratio. For **0–100** percent, multiply by 100 or set the matching Grafana unit. If traffic is absent or 5xx series are uninitialized, PromQL may return empty/NaN—do not assume every empty result means 0% errors.

### 14.3. p95 by namespace after promotion

```promql
histogram_quantile(
  0.95,
  sum by (k8s_namespace_name, le) (
    rate(http_server_request_duration_seconds_bucket{
      k8s_cluster_name="test-east"
    }[5m])
  )
)
```

Valid only when:

- Input is a **classic histogram** exposed as `_bucket`.
- Bucket unit is **seconds**.
- `k8s_namespace_name` and `k8s_cluster_name` **were promoted**, otherwise grouping/selectors fail.
- Histogram buckets across instances share compatible boundaries for aggregation.
- HA copies are not double-counted.

For native histograms, use direct histogram PromQL and verify server support. Do not blindly swap `_bucket` for the base metric name without checking native schema/temporality.

### 14.4. When only `target_info` exists, query namespace via join

```promql
sum by (k8s_namespace_name) (
  rate(http_server_request_duration_seconds_count[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

This works when namespace is not promoted onto every business series. It requires one-to-one identity; if `target_info` is missing/churning, the query fails or returns empty. For heavily used dashboards, selective promotion lowers query complexity at the expense of TSDB dimensions.

### 14.5. Grouping by `job` may not replace grouping by `service_name`

With `service.namespace=shop`, `service.name=checkout-api`, `job` becomes `shop/checkout-api`. That is convenient, yet dashboards needing separate namespace and service filters for `service_name` or `service_namespace` only work **after promotion**.

Before promotion:

```promql
http_server_request_duration_seconds_count{service_name="checkout-api"}
```

may be empty. After promotion:

```promql
http_server_request_duration_seconds_count{
  service_name="checkout-api",
  service_namespace="shop"
}
```

matches. Never “blame the dashboard” before checking Resource attributes and label policy.

### 14.6. Inspect raw metrics before drawing conclusions on rates

In Grafana Explore/Prometheus expression browser:

```promql
count by (__name__) ({job="shop/checkout-api"})
```

This returns series counts by metric name, though overly broad metric selectors are expensive and ill-suited for production clusters with millions of series. Use scoped selectors and `/series`/`/labels` HTTP APIs over sensible time ranges to inspect naming.

When Prometheus 3 supports UTF-8 names, dotted metric names are not an error. Just avoid mixing strategies inside the same latency report if suffixes/unit semantics differ.

## 15. Cardinality and sensitive data: the downside of promotion

### 15.1. Why can promoting many Resource attributes be costly?

When a Resource attribute is promoted onto every metric, series count does not automatically multiply **if that attribute is strictly a function of an existing identity** (e.g., each `instance` belongs to only one `k8s.namespace.name`). Nevertheless, it still:

- Lengthens label sets and index bytes.
- Creates **new series whenever the attribute value changes** over a logical instance's lifetime.
- Expands combinations if distinct sources were previously colliding due to missing identity (fixing a bug, though raising series count).
- Increases query/index/remote write cost and risk of leaking metadata.
- Splits metrics across multiple identities if different replicas/Collector pipelines enrich metadata inconsistently.

Never claim “promoting 5 more labels always multiplies series ×5”. Cardinality depends on **actual value combinations and dependencies among dimensions**.

### 15.2. Estimation exercise

Assume an HTTP duration classic histogram with:

```text
40 Pods
4 Methods
6 Status Codes
12 Route Templates
12 finite Buckets (+ sum, count)
```

If all combinations appear:

```text
40 × 4 × 6 × 12 = 11,520 groups
11,520 × (12 + 2) = 161,280 series
```

This is an **illustrative upper bound**, not a measured active series count. Adding `http.target`/raw URLs containing order IDs explodes combinations uncontrollably. Prefer `http.route="/orders/{id}"`.

### 15.3. Attributes evaluated by risk level

| Attribute | Benefit | Risk | Default decision |
| --- | --- | --- | --- |
| `service.name` | Service grouping | Low if names are stable | Use `job`, promote extra if queries require |
| `service.namespace` | Separate service groups | Low–medium | Can promote |
| `deployment.environment.name` | Production/staging | Low | Can promote |
| `k8s.cluster.name` | Separate clusters | Low if stable | Usually promote if multi-cluster |
| `k8s.namespace.name` | Kubernetes ownership | Low–medium | Usually helpful |
| `cloud.region` | Region segmentation | Low | Per use case |
| `service.version` | Compare rollouts | Churn across releases | Only when version dashboards need it |
| `k8s.pod.name` | Per-Pod debugging | Churn from rollouts | Selectively on needed metrics |
| `k8s.pod.uid` | Exact Pod identifier | High churn | Usually do not promote broadly |
| `container.id` | Container debugging | High churn | Usually do not promote broadly |
| `user.id`/`customer.id` | Per-user queries | Very high, sensitive | Never put in metric labels |
| `trace.id`/`span.id` | Link individual requests | Nearly unique per request | Use exemplars/traces, not labels |

This is **technical guidance**, not a substitute for organizational data classification/retention policies.

### 15.4. Prometheus has total resource limits

A design can inflate memory/head series, query fan-out, WAL/blocks, and remote write queues. Monitor:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

along with Collector/exporter metrics for your exact version (accepted, refused, dropped, queue, CPU/RAM). Never treat 0 drops in the Collector as proof that label mappings or backend query semantics are right.

### 15.5. Relationship with privacy and tenant isolation

Metric labels are routinely copied across TSDB, federation, remote write, Grafana, query logs, exports, and alerts. A label containing an email/token/PII propagates through **many systems**, extending retention and exposure scope.

Safeguards:

1. Never instrument raw user identifiers into metrics.
2. Scrub/strip attributes at the SDK/Collector before the exporter.
3. Use `resource_constant_labels`/`promote_resource_attributes` allowlists.
4. Enforce auth/TLS/tenant isolation and quotas on OTLP receivers/backends.
5. Audit label names/values after ingestion using **narrowly scoped** queries.
6. Handle already-ingested data per real retention/deletion procedures; never assume changing config erases historical data.

### 15.6. Do not treat `target_info` as a “safe” place for secrets

Because `target_info` is itself a Prometheus metric series, its labels are visible to queries/remote write/Grafana. **Never send secrets in Resource attributes even if you do not promote them onto business metrics.** Skipping promotion only reduces duplication; it does not make data confidential.

## 16. Migration process and validating the mapping contract

### 16.1. Build a mapping table before enabling production

A migration from native Prometheus instrumentation to OTel should maintain a table:

| Old Prometheus | New OTel name/unit/type | Strategy | Expected new Prometheus | Notes |
| --- | --- | --- | --- | --- |
| `http_request_duration_seconds_bucket` | `http.server.request.duration`, `s`, Histogram | WithSuffixes | `http_server_request_duration_seconds_bucket` | Name changes; compare histogram buckets |
| `http_requests_total` | `checkout.requests`, `{request}`, monotonic Sum | WithSuffixes | `checkout_requests_total` | Align semantics and labels |
| `process_resident_memory_bytes` | `process.memory.usage`, `By`, Gauge | WithSuffixes | `process_memory_usage_bytes` | Do not assume identical RSS definition |
| `custom_latency_milliseconds` | `checkout.payment.latency`, `ms`, Histogram | WithSuffixes | `checkout_payment_latency_milliseconds_*` | Do not treat ms values as seconds |

**Do not treat this table as an automatic alias.** An old metric and a new metric may differ in meaning: even with similar names, instrumentation source/filtering/sampling/histogram buckets may vary.

### 16.2. Three-layer inventory

1. **Source OTLP:** metric name, unit, type/temporality, description, Resource attributes, and Datapoint attributes.
2. **Exporter/receiver:** translation strategy, resource promotion, namespace prefix, target/scope labels, routing.
3. **Prometheus TSDB/query:** final metric names, labels, sample types, HTTP API responses, timestamps, cardinality.

Never inspect only step 3 and try to guess everything upstream; lossy transformations cannot be reconstructed from TSDB alone.

### 16.3. Comparing under identical workload and time

When comparing old/new instrumentation:

- Pick the same service/route/traffic and the same evaluation timestamp.
- Compare **Counter rates**, not just raw values of two counters started at different times.
- Compare histogram buckets/units/sum/count before comparing p95.
- Compare `job/instance/service_name/k8s_namespace_name` labels and series count.
- Verify exemplars/native histograms if needed by the workload.
- Watch for missed samples, OOO, duplicated series, and cadence mismatch.
- Avoid `sum(old_metric) + sum(new_metric)` when both represent the same traffic.

### 16.4. Controlled updates to recording rules, dashboards, and alerts

A staged plan:

```text
Prepare: instrument source with correct OTel schema
        ↓
Shadow/test: send to isolated test endpoint, inspect metrics
        ↓
Map: write naming/labels/units equivalence table
        ↓
Verify: rates/histograms/identity under controlled traffic
        ↓
Migrate: update recording/alert rules and dashboards in stages
        ↓
Monitor: cardinality, query health, missed samples, duplicate counts
        ↓
Retire: remove old path after validated cutover/retention policy
```

Never perform uncontrolled “dual ingest into the same production TSDB”; when testing in parallel, use **isolated label scopes/test tenants/destinations** to prevent collisions and double counting.

### 16.5. Do not guess config support from a blog post

Options such as `resource_to_telemetry_conversion`, `resource_constant_labels`, `keep_identifying_resource_attributes`, `NoTranslation`, `promote_scope_metadata`, or delta-to-cumulative feature gates **have distinct lifecycles**. Before migrating:

1. Record Prometheus version and Collector distribution/version.
2. Inspect actual schema/help of each binary.
3. Confirm `prometheus` exporter/`k8sattributes` processor components exist in the distro.
4. Test config validation and metrics output in a sandbox.
5. Prepare rollback for dashboards/rules and ingestion recovery.

## 17. Runbook: metric exists in OTLP yet PromQL shows wrong name/labels

Diagnostic order must proceed from **data source → Collector/processors → exporter/receiver translation → TSDB → query**. Never rewrite metric names/selectors in Grafana before pinpointing which layer changed or dropped them.

```mermaid
flowchart TD
    A["Grafana/PromQL missing series<br/>or wrong unit/labels"] --> B{"Does OTLP source emit right metric?"}
    B -->|No| C["Check SDK/instrument,<br/>temporality, Resource attrs"]
    B -->|Yes| D{"Does Collector receive/forward data?"}
    D -->|No| E["Check OTLP URL/protocol,<br/>auth, pipeline, processors, errors"]
    D -->|Yes| F{"Using exporter scrape or<br/>Prometheus OTLP receiver?"}
    F -->|Scrape| G["Check /metrics,<br/>translation_strategy,<br/>resource_constant_labels"]
    F -->|OTLP push| H["Check OTLP receiver flag,<br/>otlp: translation/promote"]
    G --> I{"Final metric name and<br/>label set correct?"}
    H --> I
    I -->|No| J["Check suffix/unit/type,<br/>collisions, target_info, job/instance"]
    I -->|Yes| K{"Samples queryable/accurate?"}
    K -->|No| L["Check OOO, stale,<br/>delta/cumulative, histogram, TSDB"]
    K -->|Yes| M["Check query selector, aggregation,<br/>Grafana unit, panel time range"]
```

### 17.1. Symptom A — OTel name has dots, querying dotted name returns empty

OTel source:

```text
http.server.request.duration, unit=s
```

Prometheus metric:

```promql
http_server_request_duration_seconds_count
```

Likely cause: `UnderscoreEscapingWithSuffixes`. Query using the post-translation name and metric family. Do not switch to `NoTranslation` just so old dashboards look closer to OTel names; consider collisions and all downstream tooling first.

### 17.2. Symptom B — `service_name` missing, `job` present

Observed:

```text
job="shop/checkout-api"
instance="checkout-7f8c-1"
```

with no `service_name`.

Likely cause: OTel Resource `service.name` mapped to `job` without **being promoted as a separate label**. Check `otlp.promote_resource_attributes` or `resource_constant_labels` depending on ingest path. If filtering by service namespace/name via `job` suffices and is stable, extra promotion may be unnecessary.

### 17.3. Symptom C — `k8s_namespace_name` appears on `target_info` but not business metrics

This can be **expected default behavior** when the Resource attribute is not promoted. Options:

1. Query-time join after verifying `job/instance`.
2. Selectively promote `k8s.namespace.name`.
3. If the initial Resource lacked the attribute, configure OTel SDK/Collector `k8sattributes` processor before promoting.

Never write a PromQL selector filtering on an absent label and conclude Prometheus “dropped metrics”.

### 17.4. Symptom D — `target_info` completely absent

Investigate:

- Does the Resource contain `service.name` or `service.instance.id`?
- Did the SDK emit `unknown_service` or empty instance identity?
- Did the exporter disable target info for that version/config?
- Did a filter/processor strip Resource attributes?
- Is `target_info` scraped from a Collector exporter, or is Prometheus's native OTLP receiver ingesting directly?
- Is there no data in the query window or did Prometheus reject ingestion?

Never fake `target_info=1` via a recording rule without verifying identity; vector matching could merge unrelated services.

### 17.5. Symptom E — Metric name has `_milliseconds`, panel set to seconds

Check **OTel unit metadata** and concrete sample values. To display seconds, apply grounded numeric conversion and matching histogram boundaries/sums. Never merely rename the metric while keeping old bucket boundaries.

### 17.6. Symptom F — `rate` query shows jagged/negative values or “resets”

The OTel Sum may use Delta temporality. When a backend reads Delta points as cumulative, `rate()` misinterprets drops. Check:

- OTel aggregation temporality at source/exporter.
- Collector temporality conversion/delta-to-cumulative processor if used.
- Sample timestamps and out-of-order write errors.
- SDK/instance restarts and counter reset behavior.
- Whether histogram counts/buckets accumulate monotonically.

**Do not “fix” this by clamping negative rates to 0** while ignoring temporality mismatch, as that conceals corrupted numbers.

### 17.7. Symptom G — Duplicate sample or out-of-order errors after changing labels

Possibilities:

- Two processes sharing `service.instance.id` and datapoint attributes.
- Two Collector exporters/ingest paths pushing the same metric to one TSDB.
- Two OTel names normalizing to the same metric name.
- Resource labels stripped, collapsing distinct sources into identical final label sets.
- Collector batch/OTLP receiver delivering data out of timestamp order.

Check ingestion logs/counters, scopes/tenants, final labels, and timestamps. Enable an out-of-order window only for a **valid timing reason**; it will not fix two distinct sources colliding on series identity.

### 17.8. Symptom H — Series count spikes after label rollout

Check recent changes:

- Was `promote_all_resource_attributes` newly enabled?
- Did legacy Prometheus exporter `resource_to_telemetry_conversion.enabled: true` previously cover only a few keys or all Resource attributes?
- Is `resource_constant_labels.included: ["*"]` copying Pod UID/container ID?
- Does a new datapoint attribute carry raw routes/customer identifiers?
- Is `service.instance.id` changing per request instead of per process?
- Did metric name unit/type/UTF-8 strategy change, creating parallel identities?

Do not simply add RAM without checking whether the new series are meaningful. Fix source mapping and allowlists with before/after counts first.

### 17.9. Symptom I — `group_left` query fails with many-to-many

```promql
count by (job, instance) (target_info)
```

if an identity has multiple info series at evaluation time, track down metadata churn/identity reuse/duplicate ingestion. When data comes from multiple Pods sharing `job/instance`, fix **resource identity** instead of randomly inserting `group_left`/`group_right`.

### 17.10. Symptom J — Native histograms or exemplars missing

Check the ingest path:

- OTel Histogram or ExponentialHistogram?
- Do the Collector exporter/Prometheus versions support native samples?
- Does Prometheus scrape content negotiation accept protobuf/native histograms?
- Did the OTLP receiver/backend enable the required features?
- Was histogram data translated to **classic `_bucket`** or native samples?
- Were exemplars dropped due to exporter/backend limitations?

Do not assume missing `_bucket` means lost histograms if native histograms are active, nor assume `_count` presence proves exemplars reached the backend.

### 17.11. Quick troubleshooting table

| Symptom | Priority check | Avoid |
| --- | --- | --- |
| Dotted name query empty | Translation strategy + ingested metric names | Immediately changing all PromQL globally |
| `service_name` missing | `job` and promotion config | Synthesizing labels absent from source |
| `target_info` missing | Resource service identity, exporter options | Faking info metrics without identity |
| `k8s_namespace_name` only on `target_info` | Resource promotion/Collector pipeline | Claiming data was never received |
| `_milliseconds` on a seconds panel | Unit metadata, actual numeric conversion | Renaming suffix only |
| Abnormal Counter rate | Delta/Cumulative, resets, OOO | Hiding errors with clamps |
| Many-to-many join | `count by(job,instance)(target_info)` | Adding `group_left` arbitrarily |
| Rising series cardinality | New attributes, promotion, Pod IDs | Only raising memory quotas |
| Histogram `_bucket` empty | Classic vs native sample type | Guessing exporter dropped histograms |
| HTTP OTLP 404 | Full endpoint path, base-vs-metrics URL | Retrying the same POST blindly |
| Scrape exporter `UP` but business metric missing | Collector OTLP input, metric expiration, raw exposition | Treating `up=1` as complete data |
| UTF-8 name fails to query | Prometheus version, strategy, PromQL syntax | Switching entire backend to NoTranslation |
| Resource metadata contains PII | SDK/Collector filtering, `target_info` retention | Assuming unpromoted means confidential |

## 18. Acceptance lab: from ResourceMetrics to Prometheus series

**Goal:** use an **authorized** test service/OTLP pipeline to verify name mapping, units, datapoint labels, Resource promotion, and `target_info`. The main steps are **observation/read-only**; any exporter/receiver config edits occur strictly in a **sandbox**, never exposing public ingestion endpoints or deleting production data.

### 18.1. Input conditions

Assumptions:

```text
Test service:              checkout-api
service.namespace:         shop
service.instance.id:       checkout-lab-1
deployment.environment.name: lab
k8s.cluster.name:          test-east
k8s.namespace.name:        checkout
Metric name:               checkout.payment.attempts
Metric unit:               {attempt}
Metric type:               Monotonic cumulative Sum
Datapoint attribute:       result=ok/failure
Histogram name:            http.server.request.duration
Histogram unit:            s
Prometheus read API:       http://127.0.0.1:9090
```

These addresses and metrics are **hypothetical fixtures**. Report “PASS” only when a real exporter/Collector/Prometheus runs with the fixture data or a valid dataset. If no lab infrastructure is available, complete the analysis exercises and mark runtime steps **NOT TESTED**.

### 18.2. Step 1 — Identify the active data path

Specify one of the three:

```text
A. SDK → Collector prometheus exporter → Prometheus scrape
B. SDK → Collector otlphttp exporter → Prometheus native OTLP receiver
C. SDK → Collector prometheusremotewrite exporter → remote backend
```

Do not run both A and B into one TSDB and sum series across both unless you have a deduplication plan. This lab module focuses on A and B, while C requires checking exporter/backend-specific documentation.

### 18.3. Step 2 — Inspect source before translation

From a test environment authorized to view telemetry, confirm:

```text
name = checkout.payment.attempts
unit = {attempt}
type = Sum; monotonic = true; temporality = cumulative
resource.service.name = checkout-api
resource.service.namespace = shop
resource.service.instance.id = checkout-lab-1
resource.k8s.namespace.name = checkout
datapoint.attributes.result = ok / failure
```

If using a Collector and needing to inspect pre-translator data, a **lab debug exporter** can print human-readable details; never turn on detailed telemetry logging in production where Resource/Datapoint attributes could leak.

```yaml
exporters:
  debug:
    verbosity: detailed
```

This is an **optional snippet**; wire it into the right metrics pipeline for your distro version under privacy review.

### 18.4. Step 3A — Read the Collector Prometheus exporter on Path A

On a host/network namespace permitted to reach the exporter:

```bash
curl -fsS 'http://127.0.0.1:8889/metrics' \
  | grep -E 'checkout_payment_attempts|target_info|http_server_request_duration'
```

Verify:

- Counter name has `_total` suffix under the default strategy.
- Histogram unit creates `_seconds` suffix when using `s`.
- Datapoint attr `result` appears in the label set.
- Do `job/instance` reflect resource service identity?
- Is `k8s_namespace_name` copied onto business metrics when `resource_constant_labels` includes it?
- Does `target_info` carry the Resource attrs needed for queries?

This is **read-only** against the lab exporter; never POST raw payloads to production.

### 18.5. Step 3B — Verify native OTLP receiver on Path B

On an authorized Prometheus server:

- Is `--web.enable-otlp-receiver` actually enabled?
- Is the OTLP metrics endpoint `/api/v1/otlp/v1/metrics`?
- Does Collector use `otlphttp` and the **full metrics endpoint**, rather than confusing it with the base URL?
- Does `prometheus.yml` contain the designed `otlp.translation_strategy`/promotion?
- Are TLS/auth/gateway/rate limiting protecting the write endpoint?

Config validation command where the file exists:

```bash
promtool check config prometheus.yml
```

Read API check:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep -A 12 '^otlp:'
```

When the query API returns JSON, `jq` syntax depends on the response and config-read permissions; Prometheus behind a proxy may hide config endpoints. **Never post configs containing credentials to tickets/logs.**

### 18.6. Step 4 — Verify metric name after translation

Under `UnderscoreEscapingWithSuffixes`:

```promql
checkout_payment_attempts_total{job="shop/checkout-api"}
```

If empty, before assuming ingestion failed, check:

1. Is the OTel metric name accurate?
2. Is Sum monotonic/cumulative, and are real samples emitted?
3. Did strategy keep UTF-8 or drop suffixes?
4. Is there a `namespace` prefix on the Collector exporter?
5. Is `job` equal to `shop/checkout-api` or overwritten by scrape job `otel-collector-checkout`?

### 18.7. Step 5 — Verify datapoint labels

```promql
sum by (job, result) (
  rate(checkout_payment_attempts_total[5m])
)
```

Expect results split by `result="ok"`/`"failure"` once the fixture emits both values. If the source never emits a given result category, PromQL cannot synthesize the missing series.

### 18.8. Step 6 — Verify Resource identity and info metric

```promql
target_info{job="shop/checkout-api"}
```

Compare:

```promql
count by (job, instance) (target_info)
```

Expect one valid info series per instance identity unless the backend/metadata model dictates otherwise. If `target_info` is absent, inspect Resource service identity and exporter/receiver config; if multiple copies appear, check reused instance IDs/HA/metadata churn.

### 18.9. Step 7 — Verify Resource promotion

Before promotion (depending on ingest path), querying:

```promql
checkout_payment_attempts_total{k8s_namespace_name="checkout"}
```

may return empty. Once a **sandbox administrator** enables selective promotion and subsequent samples ingest:

```yaml
otlp:
  promote_resource_attributes:
    - k8s.namespace.name
```

or in Collector exporter:

```yaml
resource_constant_labels:
  included:
    - k8s.namespace.name
```

the query above returns data. These are **two snippets from two different systems**; never paste both under one `otlp` section.

**Note:** changing labels creates new series; historical samples of old series are not retroactively rewritten. Compare old/new selectors over matching time windows rather than assuming migration preserved seamless history.

### 18.10. Step 8 — Verify query-time join

If not promoted:

```promql
sum by (k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Check uniqueness of `target_info` and presence of `k8s_namespace_name` on the info series. If the join fails to match, never record the result as rate=0.

### 18.11. Step 9 — Verify unit and histogram family

With `http.server.request.duration`, unit `s`:

```promql
http_server_request_duration_seconds_count
```

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Use the second query only if the exporter emitted **classic histogram buckets**. If samples are native histograms, check the metric name without `_bucket` and run the matching native query. Verify actual units against the Grafana panel before signing off SLOs.

### 18.12. Step 10 — Verify cardinality before/after

In runtime Prometheus:

```promql
prometheus_tsdb_head_series
```

With fixture's narrow scope:

```promql
count by (job) (
  checkout_payment_attempts_total
)
```

Record before/after:

- Total Head series and fixture series count.
- Newly promoted labels and actual distinct values.
- Collector and Prometheus Memory/CPU.
- Sample ingestion rate, dropped/failed/OOO errors.
- Any secrets/PII exposed in `target_info` or label values?

Never run `{__name__=~".*"}` across an entire production tenant just to list all series; scope narrowly and use appropriate metadata APIs.

### 18.13. Step 11 — Test collisions via analysis or sandbox

Never push forged data into a production TSDB. On paper, inspect two inputs:

```text
otel metric checkout.payment.attempts
otel metric checkout_payment_attempts
unit={attempt}, type=monotonic cumulative Sum
```

With `UnderscoreEscapingWithSuffixes`, both names collapse to:

```text
checkout_payment_attempts_total
```

Conclusion: this is a **naming collision warning**—rename one metric at the source or select a reviewed disambiguation mechanism instead of adding a label after both streams have already collided into one series.

### 18.14. Step 12 — Verify service identity consistency

Tabulate across Pods:

| Pod | `service.name` | `service.namespace` | `service.instance.id` |
| --- | --- | --- | --- |
| checkout-a | checkout-api | shop | checkout-a-id |
| checkout-b | checkout-api | shop | checkout-b-id |
| checkout-c | checkout-api | shop | checkout-c-id |

Three Pods share the **same job-level service identity**, yet have **distinct instance identities**. If all three used `checkout-default` as instance ID with identical remaining label sets, collisions would happen. During scaling/rollouts, instance IDs require a policy keeping them unique per instance and stable over process lifetime.

### 18.15. Step 13 — Verify security

Verify:

- The OTLP write endpoint is **not** public without auth.
- Collector exporter `/metrics` is reachable only by authorized networks/clients.
- Resource attributes contain no secrets/emails/raw user IDs.
- Detailed production OTLP payloads are not logged to broadly accessible stores.
- Prometheus query API permissions and `target_info` retention are appropriate.
- Ingest sample rate/series cardinality limits match deployment/backend limits.

### 18.16. Step 14 — Complete the acceptance report

```text
Test ID: OTEL-MAPPING-004
Path: A / B / C
Collector distro/version: ...
Prometheus/backend version: ...
Translation strategy: ...
Resource promotion policy: ...

Metric name/source unit/type: ...
Expected Prometheus name/family: ...
Observed Prometheus name/family: ...
Observed labels and values: ...
job/instance identity: ...
target_info completeness: ...
Histogram unit/buckets/native type: ...
Counter temporality: ...
Cardinality before/after: ...
Security/PII check: ...
Query output/timestamps: ...

NAME_MAPPING: PASS / FAIL / NOT TESTED
UNIT_SEMANTICS: PASS / FAIL / NOT TESTED
RESOURCE_LABELS: PASS / FAIL / NOT TESTED
IDENTITY_UNIQUENESS: PASS / FAIL / NOT TESTED
QUERY_CORRECTNESS: PASS / FAIL / NOT TESTED
CARDINALITY_SECURITY: PASS / FAIL / NOT TESTED

Owner, reviewer, evidence links, rollback: ...
```

Never mark PASS using hypothetical metrics from this lesson. Without a running cluster/Collector, complete only the analytical steps and mark runtime tests **NOT TESTED**.

## 19. Practice exercises with answers

### Exercise 1 — Classify the four OTLP data layers

A payload contains `service.name`, `otel.scope.name`, `http.server.request.duration`, and `http.response.status_code`. Which fields are Resource, scope, metric, and datapoint attribute?

**Answer:** `service.name` belongs to Resource; instrumentation library naming belongs to Scope; `http.server.request.duration` is the Metric name; `http.response.status_code` is a Datapoint attribute when attached to a measurement. They **do not belong to the same layer** and do not all automatically become labels on Prometheus samples.

### Exercise 2 — Do two ingest paths share the same mapping config?

A team puts `otlp.promote_resource_attributes` in `prometheus.yml`, yet Prometheus actually scrapes `/metrics` from the Collector.

**Answer:** Wrong place. The Collector `prometheus` exporter handles translation on the scrape path; use `resource_constant_labels` in the Collector (or processors) and check `honor_labels` on the scrape job. `otlp.promote_resource_attributes` applies to the **Prometheus native OTLP receiver**, not Collector exporter output.

### Exercise 3 — Converting dot-style names to underscore

OTel metric `http.server.request.duration` has unit `s` and type Histogram, default strategy.

**Answer:** For classic histograms, typically `http_server_request_duration_seconds_bucket`, `_sum`, `_count`. If native histogram, samples may use the metric family without `_bucket`; verify the actual type. Never guess sample structure from the OTel name alone.

### Exercise 4 — Counter suffix with braced unit

OTel `checkout.payment.attempts`, unit `{attempt}`, monotonic cumulative Sum.

**Answer:** Under `UnderscoreEscapingWithSuffixes`, the name is typically `checkout_payment_attempts_total`. Unit `{attempt}` is an event-count annotation and does not generate `_attempt`; the `_total` suffix comes from counter semantics.

### Exercise 5 — Does `ms` unit metadata automatically convert values to seconds?

A latency histogram records sum 1500 with count 3, unit `ms`. The Prometheus exporter appends `_milliseconds`. What is the mean in seconds?

**Answer:** `1500/3=500ms=0.5s`. There is no reason to treat 500 as 500 seconds. To convert to seconds, scale **numeric values and bucket boundaries** properly, not just the suffix.

### Exercise 6 — Are `1` and `%` the same?

A CPU utilization gauge measures `0.82` with unit `1`. The dashboard displays 0.82%.

**Answer:** The dashboard uses the wrong unit scale if `0.82` is a ratio; it corresponds to **82%**. OTel unit `1` describes a dimensionless ratio; unit `%` typically holds percentage values 0–100. Inspect datasource values before configuring Grafana units.

### Exercise 7 — What label does `service.name` create?

Resource has `service.name="checkout-api"`, `service.namespace="shop"`. `{service_name="checkout-api"}` returns empty while `{job="shop/checkout-api"}` has data.

**Answer:** This reflects default Resource identity → `job` mapping; `service_name` has not been promoted onto every series. If `service_name` is needed directly, configure allowlist promotion on the proper exporter/receiver rather than assuming Resource attributes automatically keep identical label names in TSDB.

### Exercise 8 — What is `service.instance.id` for?

Three Checkout Pods all set `service.instance.id="checkout"`.

**Answer:** The Pods share the same `job/instance` identity, causing collisions and ambiguous `target_info`, especially if datapoint attrs match. Instance ID must distinguish real instances and remain consistent over process lifetime. A service-level placeholder **is not enough** per replica.

### Exercise 9 — Does `target_info` measure CPU or just metadata?

Query:

```promql
target_info{job="shop/checkout-api"}
```

returns value 1.

**Answer:** It is an **info metric** holding Resource metadata, not CPU core count, QPS, or replica count. Use it to join/enrich labels by identity; never sum its values like a business metric.

### Exercise 10 — What does `keep_identifying_resource_attributes` do?

Someone enables:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

and expects every business metric to carry `service_name`.

**Answer:** This option retains the three identifying attrs on `target_info` in the Prometheus OTLP receiver; it does not automatically promote them onto every metric. To get `service_name` on data series, use `promote_resource_attributes: [service.name]` when appropriate.

### Exercise 11 — `resource_constant_labels` and `resource_to_telemetry_conversion`

A newer Collector version rejects or misapplies `resource_to_telemetry_conversion.enabled: true` copied from an old blog post.

**Answer:** Current Collector contrib docs mark the old mechanism deprecated and recommend `resource_constant_labels`. Check version/distribution/feature gates, then use an allowlist of needed keys instead of assuming old config syntax still applies.

### Exercise 12 — UTF-8 metric names

After switching to `NoUTF8EscapingWithSuffixes`, querying `checkout_requests_total` finds no data, while ingestion metrics still increase.

**Answer:** New metrics are stored as `checkout.requests_total`. Query via `{__name__="checkout.requests_total"}` on supporting versions and inspect actual labels. Switching strategy is a **name migration** requiring controlled updates to recording rules/alerts/dashboards.

### Exercise 13 — Two metric names collide

`checkout.payment.attempts` and `checkout_payment_attempts` are two metrics with different meanings yet share unit/type/labels.

**Answer:** Both normalize to `checkout_payment_attempts_total`, risking collisions/ingestion errors or merged data. Align OTel names **before** translation instead of trying to “fix” the final metric with `sum`.

### Exercise 14 — Two attribute keys collide

Resource contains both `host.name=node-a` and `host_name=node-b`.

**Answer:** Under underscore escaping, both collapse to `host_name`. A Prometheus series cannot carry two identically named labels with different values. Drop/rename one key to a canonical semantic convention at source/Collector and test output rather than relying on undefined overwrite behavior.

### Exercise 15 — Can `rate()` be called directly on a Delta Sum?

An OTel Delta Sum emits 10, 15, 8 requests across three intervals. Prometheus stores those numbers as a Cumulative Counter.

**Answer:** This is a **temporality mismatch**. `rate()` treats 15→8 as a counter reset and returns wrong values. Use cumulative temporality at the source or a backend/Collector-supported Delta→Cumulative conversion, then verify correctness across restarts/batches/OOO.

### Exercise 16 — Is instrumentation scope a Resource?

A library reports `scope.name="io.opentelemetry.instrumentation.http"` and Resource `service.name="checkout-api"`.

**Answer:** Scope identifies the instrumenting library; Resource identifies the service/process. Depending on exporter/config, scope metadata may appear as `otel_scope_name` labels or an info metric, but **never replaces** `service.name` and `service.instance.id`.

### Exercise 17 — Does Kubernetes enrichment automatically add Prometheus labels?

Collector `k8sattributes` adds `k8s.namespace.name="checkout"` to Resource. A dashboard filtering `k8s_namespace_name="checkout"` remains empty.

**Answer:** Enrichment and promotion are **two separate steps**. Verify the Resource attr was actually enriched, then check `resource_constant_labels` (Collector exporter) or `otlp.promote_resource_attributes` (Prometheus receiver)—or join via `target_info` if unpromoted.

### Exercise 18 — K8s gateway association based on connection IP

A Collector gateway receives OTLP through a proxy, Pod association only uses `from: connection`, and attributes are mapped to the wrong Pod.

**Answer:** Connection IP belongs to the proxy/gateway rather than the origin Pod. Prefer reliable identifiers such as `k8s.pod.uid` in Resource and configure `k8sattributes.pod_association` accordingly; also check RBAC and topology.

### Exercise 19 — Can business metrics still exist if `target_info` is missing?

An OTLP payload lacks both `service.name` and `service.instance.id`. Prometheus still contains some metric samples.

**Answer:** Per the Prometheus OTLP guide, `target_info` is not guaranteed when both identifying attrs are missing. Business metrics may still ingest without proper identity. Add service resource identity first; do not conclude missing `target_info` means all OTLP ingest failed.

### Exercise 20 — Computing classic histogram cardinality

There are 40 Pods, 4 methods, 6 statuses, 12 routes, 12 finite buckets, plus two `_sum/_count` series per combination.

**Answer:**

```text
40 × 4 × 6 × 12 = 11,520 combinations
11,520 × (12 + 2) = 161,280 series
```

This is a **hypothetical upper bound when all combinations occur**, not actual measured usage. Adding raw user IDs/routes grows it dramatically further; promotion only increases series count when it creates new actual label combinations/series identities.

### Exercise 21 — Why shouldn't `k8s.pod.uid` be promoted onto every metric?

Every rollout changes UIDs across thousands of metric families simultaneously.

**Answer:** Continually changing UIDs drive series churn/index/WAL overhead multiplied by all metric families. Use only when uniqueness/debugging strictly requires it; default to stable service/namespace/cluster labels, keeping UID in controlled Resource metadata.

### Exercise 22 — Using `target_info` to group by namespace

A business Counter has `job,instance`, while Resource `k8s.namespace.name` lives only on `target_info`. Write PromQL rate by namespace.

**Answer:**

```promql
sum by (k8s_namespace_name) (
  rate(checkout_payment_attempts_total[5m])
  * on (job, instance) group_left (k8s_namespace_name)
    target_info{k8s_namespace_name!=""}
)
```

Requires **one RHS info series** per job/instance at evaluation time; metadata churn or reused instance IDs break/mismatch the join.

### Exercise 23 — Raw `target_info` join fails with many-to-many

`count by(job,instance)(target_info)` returns 2 for one instance after a deploy.

**Answer:** Check for two versions of Resource metadata coexisting in the lookback window, duplicate ingest, or reused instance identity. Fix source identity and evaluate `info()` if supported/enabled; never blindly use `group_left` to pick an arbitrary Resource.

### Exercise 24 — Should Trace ID be a Prometheus label?

Checkout wants to find slow requests by adding `trace_id` to every histogram observation.

**Answer:** No. Trace IDs have huge cardinality, strain TSDB, and carry data-exposure risks. Use **exemplars + distributed tracing**, not trace ID labels on every sample.

### Exercise 25 — Full OTLP endpoint vs base endpoint

Collector `otlphttp` is configured with base URL `http://prometheus:9090/api/v1/otlp/v1/metrics`, and the exporter appends `/v1/metrics`.

**Answer:** **Base endpoint** was confused with **full metrics endpoint**. Use `metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics` when supported, or `endpoint: http://prometheus:9090/api/v1/otlp` letting the exporter append the signal path. Verify the final request URL and OTLP/HTTP protobuf.

### Exercise 26 — Does `up=1` on a Collector exporter mean OTel data arrives completely?

Prometheus scrapes Collector `/metrics`, yet `checkout_payment_attempts_total` does not exist.

**Answer:** `up=1` only confirms the scrape succeeded. The Collector might not be receiving OTLP traffic, pipeline filters may drop the metric, metric expiration may have evicted series, the translator renamed it, or Resource identity differs from selectors. Inspect OTLP input, Collector metrics/logs, raw exporter exposition, and then runtime PromQL.

### Exercise 27 — Enabling both scrape exporter and native OTLP into the same backend

A team enables both Path A and Path B for the same telemetry “to be extra sure”.

**Answer:** This can ingest the same measurements twice into TSDB, creating two series with different labels causing `sum(rate())` to double count, or collisions/OOO if identities match. Establish one canonical ingest path or isolate sandbox/test tenants during shadow migration.

### Exercise 28 — Broken query after switching UTF-8 strategy

Old recording rule:

```promql
sum(rate(checkout_requests_total[5m]))
```

After switching to `NoUTF8EscapingWithSuffixes`, the new metric is named `checkout.requests_total`.

**Answer:** The old rule targets a name no longer receiving samples. On supporting backends, update selectors like `{__name__="checkout.requests_total"}` and compare before/after values; never sum old+new when they cover identical traffic. Roll out migrations with testing and rollback.

### Exercise 29 — Computing HTTP 5xx ratio from Histogram count

An OTel HTTP request duration Histogram translates to classic `http_server_request_duration_seconds_count` with label `http_response_status_code`. Write the 5xx error ratio expression.

**Answer:**

```promql
sum by (job) (
  rate(http_server_request_duration_seconds_count{
    http_response_status_code=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Result is a 0–1 ratio, not automatically 0–100 percent. Valid only if the metric records **all HTTP requests**, has enough samples, and has no HA double counting.

### Exercise 30 — Why is 200 OK insufficient for mapping acceptance?

The Collector sends OTLP/HTTP to Prometheus successfully, yet the 5xx dashboard is empty and latency units look wrong.

**Answer:** HTTP success is just one step in ingestion. You must prove **metric name + unit/type + datapoint labels + Resource identity/promotion + query correctness + cardinality + security** on real data. Inspect query/metadata responses, compare against OTLP source, verify strategy and histogram units, and only then mark PASS.

## 20. Production checklist and summary

### 20.1. Checklist before accepting OTel data in Prometheus

| Item | Acceptance criteria |
| --- | --- |
| **Instrumentation owner defined?** | Service/team owns metric schema, unit, labels, and version |
| Source metric table exists? | OTel name, unit, type/temporality, and expected Prometheus name |
| Ingest path documented? | Collector exporter scrape, native OTLP receiver, or remote write |
| No duplicate ingest across two paths? | Clear canonical path; shadow path isolated in sandbox/tenant |
| Versions verified? | SDK/semconv, Collector distro, Prometheus/backend, and feature gates |
| `translation_strategy` intentionally chosen? | Dots→underscores vs UTF-8, with/without suffixes clearly understood |
| Name normalization tested? | Metric names and attribute keys do not collide post-translation |
| UCUM units properly declared? | `s`/`ms`/`By`/`1`/`%` and matching unit suffixes |
| Renaming not confused with numeric conversion? | Histogram buckets/sums/values match units |
| Counter semantics accurate? | Monotonic Sum with temporality suitable for `rate()` |
| Delta data handled? | Supported conversion configured if needed, tested across restarts/batches |
| Classic histogram family accurate? | `_bucket/_sum/_count` and `le`/units accurate |
| Native histogram verified? | Exporter/receiver/scrape/backend support type, queries correct |
| Exemplars required? | Tested on actual pipeline, not assumed from OTel source |
| Datapoint attrs preserved? | Method/status/route/result labels have right names and string values |
| Attribute key collisions resolved? | No `host.name`/`host_name` collapsing into one conflicting key |
| Reserved labels protected? | `__name__`, `le`, `quantile`, and `job/instance` not improperly overridden |
| Complete Resource identity? | `service.name`, `service.namespace`, unique `service.instance.id` |
| `job/instance` accurate? | Query output aligns with source Resource semantics |
| `target_info` accurate? | Contains needed labels, no out-of-policy duplicates per job/instance |
| `keep_identifying_resource_attributes` understood? | Only keeps attrs on `target_info`, not confused with promotion |
| Resource attrs enriched before promotion? | OTel SDK/k8sattributes/cloud metadata actually populated |
| Promotion allowlist reviewed? | Essential keys only, no unbudgeted promote-all |
| Right config used for Path A? | Collector `resource_constant_labels` and exporter strategy |
| Right config used for Path B? | Prometheus `otlp.promote_resource_attributes`/`translation_strategy` |
| Path C configured per backend? | Not applying Prometheus OTLP config to a remote write backend |
| Legacy `resource_to_telemetry_conversion` reviewed? | Version/feature gate/deprecation evaluated |
| `k8sattributes` association reliable? | RBAC and Pod UID/connection topology verified |
| `service.namespace` vs `k8s.namespace.name` separated? | Two meanings not forced into one shared label |
| `target_info` join safe? | RHS uniqueness verified, missing metadata not masked as zero |
| `info()` used only if supported? | Version/experimental flag and behavior tested |
| Cardinality baselined? | Head series, ingestion rate, label churn before/after |
| No raw user/trace ID labels? | No PII/tokens/unique IDs emitted on series/`target_info` |
| OTLP endpoint secured? | TLS/auth/private network/tenant boundaries, ingest limits |
| Collector scrape endpoint secured? | Authorized networks only, no open public `/metrics` |
| Query correctness verified on real data? | Count/rate/histogram/units/timestamps compared against OTLP source |
| Grafana units and labels updated? | Panels use exact metric names, units, and actual selectors |
| Alert/recording rules migrated? | Not silently empty after changing strategy/labels |
| No double counting old/new series? | Cutover policy and isolated overlap window defined |
| Rollback ready? | Versioned config, dashboard/rule rollback, ingestion ownership |
| Evidence and sign-off? | NAME/UNIT/RESOURCE/IDENTITY/QUERY/CARDINALITY all marked PASS/FAIL |

### 20.2. End-of-lesson mental map

```text
OTel SDK / instrument
      │
      ├── Metric name ─────────────> translation_strategy ────┐
      ├── Unit + type ─────────────> suffixes/family ──────────┤
      ├── Datapoint attributes ────> Prometheus sample labels ─┤
      ├── Resource attributes ─────> job / instance ───────────┤
      │                             target_info ───────────────┤
      │                             (optional promotion) ─────┤
      └── Instrumentation scope ───> scope metadata/labels ────┤
                                                               ▼
                                                 Prometheus metric series
                                                 name + labels + samples
                                                               │
                                      ┌────────────────────────┼─────────────┐
                                      ▼                        ▼             ▼
                                    PromQL                   Grafana       Rules
                                      │                        │             │
                                      └────── query semantics + unit ────────┘
```

### 20.3. Six principles to remember

1. **OTel names do not automatically equal Prometheus names.** The default strategy normalizes dots to underscores and appends unit/type suffixes. Prometheus 3.x UTF-8 support does not mean pipelines automatically keep raw names.
2. **Units are not merely suffix strings.** `ms` and `s` differ by 1000×; histogram conversion must adjust sums and bucket boundaries properly. `1` and `%` also have different scales.
3. **Datapoint attributes differ from Resource attributes.** Datapoint attrs typically become series labels; Resource attrs default primarily to `job/instance/target_info` and only become labels on all metrics when **promoted**.
4. **Match options to the exact exporter/receiver.** Collector `prometheus` exporter uses `resource_constant_labels`; Prometheus native OTLP receiver uses `otlp.promote_resource_attributes`. Remote Write backends use their own mechanisms.
5. **Keep identity and cardinality stable.** Avoid key collisions, Pod UID/request IDs across all series, reused `service.instance.id`, metadata churn, and duplicate ingest. More labels are not always better.
6. **Verify end-to-end with real data.** Cross-check source OTLP name/unit/type/Resource against exporter/receiver output, Prometheus TSDB, PromQL/Grafana, and rule accuracy; an HTTP 2xx or `up=1` does not prove the mapping is right.

### 20.4. When to promote, when to join?

**Selectively promote** when attributes (e.g., `k8s.cluster.name`, `k8s.namespace.name`, `deployment.environment.name`) appear in most queries/alerts, have relatively stable values, and fit the series budget. **Keep in `target_info` and join** when metadata is rarely needed, you want to avoid attaching extra labels to every business metric, and the query path tolerates join complexity/churn.

Both approaches depend on complete Resource identity. If the source lacks a proper `service.instance.id` or keys normalize to collisions, no PromQL query can fully reconstruct lost information.

### Official references

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver, `job/instance`, `target_info`, Resource promotion, UTF-8, query-time joins, and Delta temporality.
- [Prometheus — Configuration reference: otlp](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `translation_strategy`, `promote_resource_attributes`, `promote_all_resource_attributes`, `ignore_resource_attributes`, `keep_identifying_resource_attributes`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric naming, units, labels, and cardinality guidelines.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector selectors, UTF-8 metric names, sample time/lookback.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): `on/ignoring/group_left`, aggregation, and many-to-one constraints.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `info`, and experimental features.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query, series/labels, metadata, status, and verifying ingested data.
- [OpenTelemetry — Prometheus and OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): converting metric types, labels, scope metadata, and name/unit suffixes.
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): ResourceMetrics, ScopeMetrics, datapoints, Gauge/Sum/Histogram, temporality.
- [OpenTelemetry — Semantic conventions for metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/): naming, UCUM units, conventions, and instrument semantics.
- [OpenTelemetry — Metrics SDK Prometheus exporter](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/prometheus/): exporter contract, translation strategy, scope/target info, and content negotiation.
- [OTel Collector contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `resource_constant_labels`, strategies, deprecations, metric expiration, native histograms.
- [OTel Collector contrib — Prometheus translation](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/translator/prometheus/README.md): name/attribute sanitization rules, unit/type suffixes, and examples.
- [OTel Collector contrib — Prometheus Remote Write exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): sending Remote Write and its specific options.
- [OTel Collector contrib — Kubernetes Attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/k8sattributesprocessor): Kubernetes metadata association/extraction and RBAC.
- [OpenTelemetry — Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters/pipelines and config structure.
