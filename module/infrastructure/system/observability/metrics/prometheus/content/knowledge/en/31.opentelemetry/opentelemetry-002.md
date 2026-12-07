# Using the Collector to expose Prometheus-format data or forward by architecture

## 1. The problem: connecting the OpenTelemetry world with Prometheus

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus from the time-series model, scrape, service discovery, relabeling, labels, and PromQL to recording/alerting rules, TSDB, and Grafana. However, many modern applications do not only expose `/metrics` in Prometheus format: they send **OpenTelemetry Protocol (OTLP)** with metrics, traces, and logs to a shared collection point.

A practical question arises: **how do we pass metrics through the OpenTelemetry Collector while still observing and querying them with Prometheus?** There are at least three options:

1. The Collector **receives OTLP metrics**, converts them, and then **exposes `/metrics`** for Prometheus to actively scrape.
2. The Collector **receives OTLP or scrapes metrics itself** and then **pushes via Prometheus Remote Write** to a compatible backend.
3. The Collector **forwards OTLP/HTTP or OTLP/gRPC** to a backend that accepts OTLP directly; with Prometheus server, you can use the OTLP/HTTP receiver if that feature is enabled.

These options differ in **pull/push**, where data is stored, retry/buffering, network access permissions, how OTel resource attributes are converted, temporality, histogram types, and suitability for HA. **The Collector does not automatically become a full PromQL TSDB** just because it has a Prometheus exporter.

### Learning outcomes

You will be able to:

- Draw a `receiver → processors → exporters` pipeline and distinguish receivers/exporters by **data direction**, without confusing component names.
- Configure `otlp` receiver + `prometheus` exporter to expose metrics for Prometheus scraping.
- Configure `prometheus` receiver + `prometheus_remote_write` exporter to scrape a source and forward to a receiver.
- Explain the differences among OTLP/HTTP, OTLP/gRPC, Prometheus text exposition, and remote-write protobuf.
- Design resource/metric attributes into Prometheus labels, avoiding high cardinality and identity collisions.
- Handle cumulative/delta temporality, Counter resets, Gauge, classic/native histograms, exemplars, and missing-data semantics within scope.
- Distinguish the **Collector exporter endpoint** from the **Collector self-telemetry endpoint**.
- Build a Docker Compose lab with an emitter/Prometheus exporter, Collector, Prometheus pull server, and Prometheus remote-write receiver.
- Monitor queue, retries, dropped data, freshness, timeouts, and choose a topology when WAN/backend is unavailable.
- Have a production checklist and diagnostic runbook from source to PromQL.

## 2. Three basic connection paths

```mermaid
flowchart TB
  A["Application with OpenTelemetry SDK"] -->|"OTLP/HTTP or gRPC (push)"| C1["Collector: otlp receiver"]
  C1 --> P1["Processors: filter / attributes / batch"]
  P1 --> PE["Collector: prometheus exporter"]
  PE -->|"/metrics: pull"| PM["Prometheus server scrape + TSDB"]
  B["Application /metrics"] -->|"Prometheus scrape (pull)"| C2["Collector: prometheus receiver"]
  C2 --> P2["Processors: resource / batch"]
  P2 --> PRW["Collector: prometheus_remote_write exporter"]
  PRW -->|"Remote Write HTTP POST (push)"| R["Prometheus-compatible receiver/TSDB"]
  C1 --> PO["Collector: otlphttp exporter"]
  PO -->|"OTLP/HTTP (push)"| O["OTLP-compatible metrics backend"]
```

**Seen from the application:** the OTel SDK pushes OTLP into the Collector; the Collector's Prometheus exporter **does not send** metrics out, it **waits for Prometheus to fetch them**. Conversely, the Prometheus receiver inside the Collector **actively scrapes** an exporter; the Remote Write exporter **actively sends** to the backend.

### Three questions that decide the path

**Who opens the connection?** With Prometheus exposition, the central server opens HTTP GET requests to the Collector. With remote write/OTLP, the Collector opens outbound connections to the receiver.

**Who keeps long-term data?** Prometheus server or a backend like Thanos Receive/Mimir/VictoriaMetrics; the Collector is primarily a pipeline/processor, not a historical database for PromQL queries.

**When the destination is down?** With a scrape exporter, Prometheus can record `up=0` and miss unscraped samples; the Collector does not have a default queue “waiting for Prometheus to scrape”. With a push exporter, retry/queue/WAL can be used if supported and configured, though limits still apply.

## 3. What makes up a Collector pipeline?

General path of a metrics signal:

```text
Source / SDK / Exporter
    ↓
Receiver (otlp, prometheus, hostmetrics, ...)
    ↓
Processors (memory_limiter, filter, resource, transform, batch, ...)
    ↓
Exporter (prometheus, prometheus_remote_write, otlp, otlphttp, ...)
    ↓
Prometheus scrape or backend ingestion
```

In Collector YAML, **declaring a component does not make it active**. It must be referenced in the corresponding `service.pipelines.metrics.receivers/processors/exporters`. A single Collector can have multiple pipelines: for example, `metrics/expose`, `metrics/forward`, `traces`, and `logs`. Each pipeline has explicit inputs and outputs.

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

This example means: the Collector **receives OTLP/HTTP metrics** on port 4318 and **exposes Prometheus exposition** on 8889. It **does not** send OTLP back to port 8889; Prometheus server needs to scrape `collector:8889/metrics`.

### Distinguishing distributions

OpenTelemetry Collector has multiple distributions (**core**, **contrib**, vendor distributions, custom builds). Do not assume every component exists in the running image. The names used in this lesson correspond to components supported in **Collector Contrib**, though specifics like `prometheus_remote_write`/`prometheusremotewrite`, `http.endpoint` config, `remote_write_queue`, and feature gates change by version. Check the component list and run config validation on the **exact image tag**.

## 4. Easily confused names: receiver and exporter both containing “Prometheus”

| Collector Component | Data direction | Protocol/destination | Key point to remember |
| --- | --- | --- | --- |
| `receivers.otlp` | **Into** Collector | OTLP/gRPC 4317 or OTLP/HTTP 4318 | App/SDK actively pushes |
| `receivers.prometheus` | **Into** Collector | Scrapes Prometheus text/OpenMetrics from targets | Collector is the scraper |
| `exporters.prometheus` | **Out**, exposed to be pulled | `/metrics` HTTP, e.g. port 8889 | **Does not actively push** |
| `exporters.prometheus_remote_write` | **Out**, push | Remote Write HTTP POST to backend | Needs a Remote Write receiver backend |
| `exporters.otlp` | **Out**, push | OTLP/gRPC | Not Prometheus text |
| `exporters.otlphttp` | **Out**, push | OTLP/HTTP | Can target Prometheus OTLP receiver |
| `receivers.prometheusremotewrite` (if build supports) | **Into**, push | Remote Write receiver protocol | Do not confuse with the exporter of the same name |
| `extensions.health_check` | Diagnostics | Collector health endpoint | **Does not contain application metrics TSDB** |

In modern Collector versions, the Remote Write exporter name is typically represented as **`prometheus_remote_write`** (older docs use `prometheusremotewrite`). Current component docs prefer configuring the URL under `http.endpoint` and using **`remote_write_queue`**, rather than exporterhelper `sending_queue` like many other OTLP exporters. Do not carry YAML verbatim across releases without checking. Source: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter

### Another naming overlap: two `/metrics` ports

- `collector:8889/metrics` in the lab will hold **application metrics translated from OTLP by the Prometheus exporter**.
- The Collector has its own **self-telemetry metrics**, on a different endpoint/config depending on version (commonly `:8888` in older versions); do not query the self-telemetry endpoint looking for business `orders_total`.
- `prometheus:9090/metrics` is **Prometheus's own self-metrics**.

If a dashboard shows `otelcol_exporter_send_failed_metric_points`, that is **pipeline health**, not the application's orders Counter.

## 5. Choosing expose/pull, remote-write/push, or OTLP/push?

| Criterion | Collector Prometheus exporter | Collector Remote Write exporter | Collector OTLP exporter |
| --- | --- | --- | --- |
| Does Collector open connections to backend? | No; Prometheus comes to scrape | **Yes** | **Yes** |
| Backend must support | Prometheus-compatible scrape | Remote-write receiver | OTLP/gRPC or OTLP/HTTP receiver |
| Where is scrape target `up` created? | Prometheus scraper | Not auto-generated by exporter | Not auto-generated by exporter |
| When backend disconnects | May lose samples between scrapes | Queue/retry if configured | Queue/retry if configured |
| Does data require pull reachability? | **Yes** | Not required | Not required |
| HA characteristics | Must avoid duplicate scrapes/label collisions | Pushes duplicated series if multiple collectors | Backend-dependent |
| Best suited for | Traditional Prometheus in the same network | Central Mimir/Thanos Receive/Prom remote receiver | End-to-end OTLP and OTLP-native backends |
| Does a Collector act as a historical TSDB? | **No** | **No** | **No** |

### Choosing by network and data ownership

- A cluster with an existing Prometheus server that can reach the Collector: **Prometheus exporter** is easy to integrate with minimal changes.
- Edge/cluster that only allows outbound connections to central: **Remote Write** or **OTLP** is more convenient, but receiver HA/backpressure must be handled.
- Backend supports OTLP metric semantics directly: **OTLP** can reduce intermediate translation steps, depending on the backend's contract.
- An environment with both Java/.NET OpenTelemetry SDKs and legacy node_exporter: the Collector can **receive OTLP and scrape legacy metrics**, then route to two different outputs as needed.

### Do not pick two paths and accidentally ingest twice

If the same metric stream is both scraped by Prometheus from `collector:8889` and remote-written directly by the Collector to the **same TSDB**, you can get duplicate series, timestamp conflicts, or double counting depending on labels. You must define one **authoritative ingest path** per source metric and establish replica/dedup rules for HA.

## 6. OpenTelemetry → Prometheus: renaming metrics and labels

OpenTelemetry metric names commonly use dots such as `checkout.orders`, along with a unit and metric type; Prometheus conventions typically use **snake_case**, a `_total` suffix for Counters, and unit suffixes where appropriate. An exporter might convert:

```text
OTLP Sum:
  name="checkout.orders"
  isMonotonic=true
  aggregationTemporality=CUMULATIVE
  unit="1"

Prometheus exposition (example with suffix translation):
  checkout_orders_total{route="/checkout"} 42
```

Exact names depend on **`translation_strategy`**, type/unit suffixes, and Collector version. Do not hardcode `_total` on a metric name without inspecting actual `/metrics`.

### Two groups of OTel labels

**Data-point attributes** describe each observation/time series:

```text
method="GET"
route="/checkout"
status_class="2xx"
```

**Resource attributes** describe the source/service/process, for example:

```text
service.name="checkout"
service.instance.id="pod-04"
deployment.environment.name="production"
k8s.cluster.name="vn-north"
```

Not every resource attribute automatically becomes a label on all metric series. The exporter may create **`target_info`** holding resource metadata, or you may deliberately select which resource attributes are copied onto data-point labels via transform/connector depending on your architecture. That is a decision that can **sharply increase cardinality**, not an always-beneficial switch.

## 7. Metric temporality: cumulative and delta are not interchangeable

A Prometheus Counter is a **cumulative value**. OpenTelemetry Sum/Histogram carries an additional **aggregation temporality** property:

- **CUMULATIVE**: value from a `startTimeUnixNano` up to the sample time; the Counter may reset when the process restarts or start time changes.
- **DELTA**: value measured only during the latest interval; not a continuously increasing Counter.
- **UNSPECIFIED**: insufficient information to infer correct semantics; must verify source and exporter.

Example of an OTLP monotonic Sum:

| Timestamp | Cumulative Sum | Delta Sum every 10s |
| --- | ---: | ---: |
| 10:00:10 | 50 | 50 |
| 10:00:20 | 80 | 30 |
| 10:00:30 | 110 | 30 |

If you emit the **delta values** 50,30,30 as a `requests_total` Counter and run:

```promql
rate(requests_total[1m])
```

Prometheus will see decreasing values and treat them as Counter resets, yielding **wrong** throughput. The Collector/exporter must perform supported temporality conversion, such as a stateful **`deltatocumulative` processor** where appropriate, before exporting under Prometheus Counter conventions.

### Converting Delta → Cumulative is not free

To accumulate delta events by time-series identity, the processor needs **state**:

- Maintain a key of metric + resource + attributes to accumulate.
- Handle stream restarts, missing intervals, reordering, and clock skew.
- Ensure the same logical time series is consistently handled by a single worker/stateful processor if running multiple Collector replicas.
- Plan for restarts/rebalances to avoid corrupt totals when state is lost.

Do not place a stateful processor behind randomly load-balanced Collectors and assume cumulative totals remain continuous. Notably, the OpenTelemetry Collector **Prometheus Remote Write exporter** has a documented limitation: certain non-cumulative monotonic Sum/Histogram/Summary types are **dropped** rather than automatically converted to equivalent Prometheus series. You must verify input temporality and metric coverage. Source: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter

### Counter resets must be handled in queries

```promql
sum by (service, route) (
  rate(checkout_orders_total[5m])
)
```

Apply `rate` before `sum` so each Counter reset is detected on its source series; do not `sum` raw Counters from multiple instances first and then run `rate` on the aggregated result. When migrating a source from OTLP to Prometheus, verify **reset/start time** and label identity, not just whether the metric name has a `_total` suffix.

## 8. Resource attributes, `target_info`, and PromQL joins

An OTel Resource may have `service.name="checkout"`, `k8s.cluster.name="vn-north"`, `service.instance.id="pod-a"`. An exporter can emit a subset of resource attributes as labels on **`target_info`** for identity-based metadata lookup, rather than **copying all** attributes onto every metric series.

Example of a source exported as metrics:

```text
checkout_orders_total{job="checkout",instance="pod-a",route="/checkout"} 120
target_info{job="checkout",instance="pod-a",k8s_cluster_name="vn-north"} 1
```

In Prometheus, you can join them when `job/instance` labels match and `target_info` has the right cardinality:

```promql
rate(checkout_orders_total[5m])
* on (job, instance) group_left(k8s_cluster_name)
target_info
```

**This is an illustration** and does not guarantee the exact labels present in the lab later. If `job`/`instance` are missing or `target_info` has duplicates for an identity, PromQL may fail to match or report many-to-many errors. Do not use `group_left` to bypass validation when source identities are duplicated.

### Why not turn on copying *all* resource attrs to labels?

A resource has `service.instance.id` changing on every Pod restart, `container.id` churning rapidly, and `deployment.version` increasing with rollouts. If every attribute is copied onto every Counter/Histogram:

\[
\text{cardinality} \approx \text{service}\times\text{pod}\times\text{route}\times\text{status}\times\text{histogram buckets}.
\]

With 200 pods × 30 routes × 5 codes × 12 buckets, you can already reach hundreds of thousands of series for **a single metric family**, not counting multiple clusters and scrape jobs. Choose **resource attrs as dimensions actually needed for querying**, standardize names, limit cardinality, and monitor series churn.

### Selective transform example

In a Collector supporting the OTTL transform processor:

```yaml
processors:
  transform/copy_cluster:
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["cluster"], resource.attributes["k8s.cluster.name"]) where resource.attributes["k8s.cluster.name"] != nil
```

This fragment **does not generate data on its own** and only works when the config wires the processor into the metrics pipeline, the resource actually contains `k8s.cluster.name`, and the OTTL syntax is supported by the version. Check whether the metric already has a `cluster` label: `set` may overwrite a different value. Never automatically promote dynamic user IDs or PII.

## 9. Counter, Gauge, Histogram, Summary, and Exemplars passing through the Collector

| OTLP data type | Prometheus-side semantics | Conversion risk |
| --- | --- | --- |
| Monotonic Sum cumulative | Counter | Start time/reset, `_total`/naming |
| Non-monotonic Sum | Gauge-like | Do not apply `rate` like a Counter |
| Gauge | Gauge | Missing samples/expiration, not a Counter |
| Explicit bucket Histogram cumulative | Classic histogram `_bucket/_sum/_count` or translator-supported form | `le` bucket boundaries/temporality |
| Exponential Histogram | Native histogram or other conversion if pipeline supports | Compatibility, schemas, receiver feature flags |
| Summary | Summary as `_sum/_count` and quantile samples if supported | Client-side quantiles **cannot be aggregated** directly |
| Exemplar | Sample linked to trace/span | Whether backend/exposition version and storage support it |

### Histogram p95 after conversion

With a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Keep `le` when aggregating; do not average per-instance p95s. If the original OTel unit is milliseconds, a translator might convert suffixes/units, but **do not assume** every exporter always scales values using the same ruleset; verify exposition and queries on real data.

### Native histogram

Modern Prometheus versions support native histograms on ingest paths where appropriately enabled/configured. However, **not every Collector exporter, Prometheus receiver, remote-write version, and backend** is fully compatible. When mixed float/histogram samples, negative buckets, schemas, or differing temporalities exist, testing is mandatory. Do not switch classic histograms to native solely to reduce series count without verifying SLO query parity.

### Exemplars and tracing

The Collector can receive both spans and metrics; an exemplar can carry trace/span IDs to link **Grafana metric → trace**, but the Prometheus `/metrics` exporter itself **does not store traces**. To view traces you need a tracing backend and an independent traces pipeline; metric labels should not include raw trace IDs for **every sample** because cardinality will explode.

## 10. The `prometheus` exporter: exposing series in a pull model

A typical configuration:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    translation_strategy: UnderscoreEscapingWithSuffixes
```

Once the metrics pipeline sends data to this exporter, the Collector serves `http://collector:8889/metrics` for **Prometheus server to GET**.

### Notable options

- `endpoint`: HTTP listen port/interface for application metrics; no single safe default fits every deployment.
- `namespace`: if set, changes series names, requiring dashboard/rule updates.
- `translation_strategy`: selects how dots/units/suffixes are converted; e.g., `UnderscoreEscapingWithSuffixes`.
- `send_timestamps`: if true, can export explicit sample timestamps; typically false by default, meaning Prometheus assigns scrape time.
- `metric_expiration`: series may continue to be exposed by the exporter for a duration after the last update, then expire per lifecycle; do not treat stale Gauge values as indefinitely real-time data.
- `const_labels`: common labels added to every exported metric if used; avoid collisions with original labels.

When using the Prometheus exporter, **the Collector does not automatically attach `up=0` for an app that stops sending OTLP**. Prometheus scraping the Collector at `up=1` only shows the Collector is responding; business series may be stale or gone. Design **source heartbeat / last sample freshness** and per-pipeline health checks where needed.

### A successful scrape request does not prove the pipeline has data

```promql
up{job="otel-exposition"}
```

equaling 1 proves the Collector endpoint is reachable; it **does not** guarantee the OTLP source is sending, translation succeeded, or all metric names were preserved. Check `scrape_samples_scraped`, metric presence, exporter errors, and latest timestamps.

## 11. The `prometheus_remote_write` exporter: pushing samples to a backend

Component name commonly used in modern Collector Contrib configs:

```yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: https://metrics.example.invalid/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
```

This is a **production-shaped fragment**, but the URL does not exist (`example.invalid`), auth/TLS secrets are omitted, and parameters must be checked against your version. In the lab, the endpoint will be `http://remote-receiver:9090/api/v1/write` via Compose DNS.

### Do not misuse `sending_queue`

For standard exporterhelper exporters like `otlphttp`, syntax can look like:

```yaml
exporters:
  otlphttp/backend:
    endpoint: https://otlp.example.invalid
    sending_queue:
      enabled: true
    retry_on_failure:
      enabled: true
```

Specifically for the **Prometheus Remote Write exporter**, current version docs state it supports **`remote_write_queue`** and the exporter's own **`wal`** option, not exporterhelper `sending_queue` like many OTLP exporters. Before configuring a disk queue, check the exact component guide; do not copy an OTLP exporter's `file_storage` queue config expecting the PRW exporter to use it automatically.

### Remote write is not Prometheus exposition

Remote Write uses HTTP POST of Snappy-compressed protobuf payloads per specification (with differing protocol versions), **not** HTTP POST of `/metrics` text. A Prometheus server acting as a Remote Write receiver in the lab must enable `--web.enable-remote-write-receiver` and listen on `/api/v1/write`. For Mimir/Thanos Receive/VictoriaMetrics backends, endpoints and tenant headers differ.

### Limitations to watch out for

- OTel Delta temporality may not be accepted by the PRW exporter for certain metric types.
- Each OTLP resource/attribute may become labels, `target_info`, or be omitted depending on config; do not assume all metadata comes along automatically.
- Remote-write v1/v2, native histograms, exemplars, metadata, and created/start timestamps have varying support across Collector/backend versions.
- An HA Collector fan-out can produce out-of-order samples if multiple workers push the same series to the backend without preserving order.
- HTTP 2xx is an ACK at the ingestion interface, not a default guarantee of multi-year backup/retention.

## 12. The `otlphttp` exporter: forwarding without Remote Write

Modern Prometheus versions can receive OTLP/HTTP metrics directly when enabled with:

```text
--web.enable-otlp-receiver
```

With Prometheus, the OTLP metrics endpoint is:

```text
POST /api/v1/otlp/v1/metrics
```

The Collector can forward via:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
```

This is an **OTLP/HTTP exporter**, not `prometheus_remote_write`. In some Collector versions, setting `endpoint: http://prometheus:9090/api/v1/otlp` automatically appends `/v1/metrics`; to avoid path mistakes, an explicit `metrics_endpoint` is clearer when supported by the version.

### Prometheus OTLP receiver is off by default for security reasons

Do not enable `--web.enable-otlp-receiver` or `--web.enable-remote-write-receiver` on an unauthenticated public Prometheus. Prometheus documentation warns that the server may lack authentication in default configurations; use network isolation, reverse proxy/TLS, and appropriate policies. The native OTLP receiver is **another option**, not a substitute for evaluating durability, TSDB disk, and ingestion capacity.

### Prometheus-side resource promotion

Prometheus configures `otlp.promote_resource_attributes` to elevate **selected resource attrs** to metric labels, such as `service.name`, `k8s.cluster.name`. Enabling `promote_all_resource_attributes: true` can cause massive cardinality as resources change; do not enable it unconditionally. See https://prometheus.io/docs/guides/opentelemetry/ .

## 13. Collector `prometheus` receiver: scrape then re-export via OTLP/PRW

The Collector can also **take on the role of Prometheus scraper** for legacy exporters:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-node
          scrape_interval: 15s
          static_configs:
            - targets: ["node-exporter:9100"]
```

Data then flows as:

```text
node-exporter /metrics
    ↓ Prometheus scrape (Collector receiver)
Collector metrics pipeline
    ↓ PRW or OTLP exporter
Remote metrics backend
```

### Does this receiver have PromQL or recording rules?

**No**. The Collector prometheus receiver has appropriate scrape/discovery/relabeling features, but it is not a full Prometheus TSDB/PromQL/rule engine. Do not assume adding:

```yaml
rule_files:
  - rules.yml
```

into the Collector scrape config will create recording/alerting rules like full Prometheus. If local offline PromQL/alerts are needed, keep an appropriate Prometheus server/ruler. Only transfer scrape responsibility when network topology and team operations allow.

### Do not scrape the same target twice unintentionally

If both a Prometheus server and the Collector `prometheus` receiver scrape an exporter, the exporter bears extra load. If both forward metrics with identical labels to one backend, **duplicated/OOO samples** can occur, or double counting if labels differ. A sharding/HA dedup contract and clear target ownership are required.

## 14. Queue, retry, backpressure, and durability: two different exporter types

**Pull-based Prometheus exporters** and **push-based PRW/OTLP exporters** have very different failure semantics:

| Condition | Prometheus exposition | Remote Write / OTLP push |
| --- | --- | --- |
| Prometheus/backend down | Collector can still expose latest OTLP metrics | Collector can buffer/retry per exporter |
| New data between two scrapes | May only capture the latest snapshot | Can forward received points in batches |
| Network cannot reach destination | Prometheus auto-records `up=0` | Exporter logs/queue/retry |
| Collector process restart | Exposition state typically lost, waits for source resend | In-memory queue lost; persistent queue if supported/configured |
| Outage longer than buffer/expiration | Sample intervals may be lost | Queue/retries exhausted or WAL pending lost |
| Historical backfill capability | Not a function of `/metrics` | Not built-in unless using a separate pipeline/storage mechanism |

### OTLP exporters typically use exporterhelper queue

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlphttp/central:
    endpoint: https://otlp.example.invalid
    sending_queue:
      enabled: true
      queue_size: 5000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
```

This is a **fragment for the OTLP HTTP exporter**, not the Prometheus Remote Write exporter. It requires the `file_storage` extension in the distribution and an actual **persistent writable volume**. Even with a disk-backed queue, prolonged receiver downtime, full disk, retry expiration, or corruption can still cause data loss. `queue_size` is typically measured in **batches/requests**, not number of Prometheus samples.

### Remote Write exporter has its own queue/WAL

```yaml
exporters:
  prometheus_remote_write:
    http:
      endpoint: http://remote-receiver:9090/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
```

Some versions additionally support `wal.directory` and truncation options for the PRW exporter. **Enabling an in-memory queue does not mean the buffer survives a Collector restart**; if stronger durability is needed, check WAL support for your **exact exporter version** and provision persistent volumes. Do not assume the exporter accepts `sending_queue.storage: file_storage` like an OTLP exporter.

### Handling send errors

- **HTTP 401/403**: wrong auth/tenant; infinite retries will not fix an invalid token.
- **HTTP 400/422**: invalid labels/timestamps/temporality/schema, may be dropped depending on exporter.
- **HTTP 429/5xx/timeout**: retryable per config/feature gate, but always bounded by capacity/latency.
- **HTTP 413**: proxy/body limit; check batch size or gateway.
- **Out-of-order samples**: multiple workers/collector replicas sending the same series out of order; check timestamps/identity rather than just raising timeouts.

**A single failed send does not mean data is lost**, and **a 2xx send does not mean all data is durable for years**. Check receiver ingestion, queue, and real queried data.

## 15. Batch size, memory limiter, and Collector limits

The `batch` processor groups telemetry to reduce overhead when sending to remote exporters:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1000
```

**Having `batch` does not mean the Prometheus exporter automatically stores all points in a local TSDB.** Batch only changes how the processor hands data to the exporter, while the exporter maintains its own exposure state/expiration.

### Processor ordering

A common rule is placing **`memory_limiter` early**, followed by filter/resource/transform, and `batch` near the end. This helps prevent the Collector from OOMing before applying backpressure; however, the memory limiter may **refuse data for upstream retry**, not perform magic compression. If the input sender does not retry, metrics are dropped.

### Rough sample rate formula

Suppose a Collector scrapes **5,000 series** every 15 seconds and additionally receives OTLP **2,000 points/s**:

\[
\text{Scrape rate} \approx 5000/15 \approx 333.3\ \text{points/s}.
\]

\[
\text{Total} \approx 333.3+2000 = 2333.3\ \text{points/s}.
\]

During a 10-minute outage, if all points must be buffered:

\[
2333.3\times600 \approx 1.4\ \text{million points}.
\]

This is only the **logical point count**, not WAL bytes or queue entries. Histogram/native histogram datapoints, metadata, resource attributes, and batch serialization have very different footprints. Measure bytes/point, queue size, disk headroom, drain throughput, and receiver quotas on real workloads.

### When the receiver recovers

If the Collector continues receiving **2,333 points/s** and the backend can only accept **2,500 points/s**, the maximum backlog drain rate in this simple model is **167 points/s**. 1.4 million points will take over **2 hours** to drain in the ideal case, even though the outage lasted only 10 minutes. You must capacity-plan **post-recovery throughput**, not just outage duration.

## 16. Collector topologies: agent, gateway, and multi-region

```mermaid
flowchart TB
  A["OTLP Apps / Exporters"] --> LA["Local Collector (agent/DaemonSet)"]
  LA -->|"OTLP outbound"| GW["Gateway Collector pool"]
  GW -->|"prometheus exporter /metrics"| PS["Prometheus scrape"]
  GW -->|"Remote Write / OTLP"| BE["Remote metrics backend"]
```

A **local agent Collector** near applications handles local network traffic, reduces the need for apps to connect cross-region directly, and enriches host/k8s metadata. A **Gateway Collector** can handle transforms, filtering, multi-tenant routing, and centralized export.

### What easily goes wrong when scaling

- **The Prometheus exporter is a stateful exposure per series**. If OTLP requests from the same logical source hit **multiple gateway Collector replicas** randomly behind a load balancer, each replica only sees a fraction of samples; Prometheus scraping one replica does not represent the complete stream.
- If Prometheus scrapes **all gateway replicas**, split series or differing labels can cause duplicates or gaps; `rate` and staleness become confusing.
- **Stateful temporality conversion** requires state affinity; a Collector pool shuffling workers arbitrarily can introduce resets/gaps.
- For Remote Write/OTLP push, backends can support sharding/HA dedup, but require matching labels, receiver ordering, and tenant/routing setup.

If multiple replicas are needed for `/metrics` pull, design **consistent routing/sharding by source identity** or place the exporter close to the application so each Prometheus target has clear ownership. Do not put a round-robin TCP load balancer in front of Prometheus exporters and treat it as a unified stateful endpoint.

### Choosing an option by scope

| Environment | Topology to consider | Conditions |
| --- | --- | --- |
| Single service in one cluster | One Collector receives OTLP → exposes → Prometheus scrapes | Prometheus can reach Collector |
| Many legacy exporters | Collector Prometheus receiver → remote write | Clear scrape discovery/labels |
| Outbound-only edge | Collector gateway → remote write/OTLP | Queue/durable buffer, link recovery |
| Multi-tenant | Collector gateway pool and multi-tenant backend | Auth mapping/quotas, anti-dup |
| Local alerts when WAN is down | Full local Prometheus/ruler + central backend | Collector alone has no local rule engine |

## 17. Designing labels and limiting cardinality

Both OTel resource attributes and Prometheus labels participate in defining **time series identity**. A common mistake is turning per-request varying attributes into labels:

```text
http_server_requests_total{
  user_id="928319",
  trace_id="abc-def-unique",
  path="/orders/928319"
}
```

Replace with bounded dimensions:

```text
http_server_requests_total{
  service="checkout",
  method="GET",
  route="/orders/{order_id}",
  status_class="2xx"
}
```

### Label review table

| Attribute | Should it be on metric labels? | Reason |
| --- | --- | --- |
| `service.name` | Usually yes | Identifies the service |
| `deployment.environment.name` | Yes when needed | Separates production/staging |
| `k8s.cluster.name` | Yes per data contract | Separates clusters and HA |
| `http.route` (templated) | Possible | Finite number of routes |
| `http.response.status_code` | Possible | Finite values; consider status class |
| `service.instance.id` | Possible on raw metrics | Instance churn increases cardinality |
| `k8s.pod.uid` | Consider carefully | High and churns after rollouts |
| `http.target` with IDs/query | **No** | Cardinality/PII |
| `user.id`/`session.id` | **No** | Security and high cardinality |
| `trace_id`/`span_id` | Not as time-series labels | Use exemplars/traces instead |

### Do not change label names without versioning

If before migrating OTel→Prometheus, a dashboard used `service="checkout"` while the new translator only emits `service_name="checkout"` or metadata in `target_info`, old PromQL selectors will fail to match. Verify **metric names, label names, types, and units** via `/metrics`/Query API before cutover and prepare clear migration rules.

## 18. Security: the Collector is not a public data ingestion port by default

A Collector may expose OTLP receivers on `0.0.0.0:4317/4318` or Prometheus exporter on `0.0.0.0:8889`. This is an **in-container bind address**, not safe if host ports are published to the Internet.

**Minimum safeguards:**

1. OTLP ingress uses TLS/mTLS or an authenticated ingress/gateway according to trust level; do not allow anonymous ingestion from public networks.
2. Prometheus scrape endpoints have network policies restricting access to trusted scraping servers only.
3. Outbound Remote Write/OTLP uses TLS, token/mTLS, and certificate validation; never hardcode real secrets in YAML/Git.
4. Restrict resource attrs/labels containing PII, URL query strings, auth headers, or trace IDs.
5. Provision file-storage/WAL volumes with proper ownership and encryption/permissions if holding sensitive data.
6. Multi-tenant backends must authenticate tenants via gateway/identity, never trusting self-asserted client headers.
7. Set scrape `sample_limit`/OTLP rate limits and memory limiter to prevent DoS from a misbehaving source.
8. Keep health/pprof/zpages/debug endpoints private; enable only as needed with access control.
9. Verify pipelines do not accidentally forward **traces/logs** to a metrics-only endpoint.
10. Audit exporter/relabel/filter configs against data governance before sending telemetry cross-region.

### Illustrative auth fragment

```yaml
exporters:
  otlphttp/secured:
    endpoint: https://otel-gateway.example.invalid
    headers:
      Authorization: "Bearer REPLACE_WITH_SECRET_INJECTION"
```

This is syntax-only to show where auth lives; **do not commit real tokens** or leave placeholder strings in production. With current Collector distributions, use environment variables or verified auth extensions/workload identity.

### Keep configurations safe even in labs

The lab uses HTTP **only within the Compose network** and host ports are bound to **127.0.0.1**; this demo lacks HA, TLS, authentication, or dedicated retention. Never reuse the raw Compose file for Internet-facing ingestion.

## 19. Lab: two isolated pipelines in one Collector

The lab consists of **one Python demo application**, **one OpenTelemetry Collector Contrib**, and **two independent Prometheus servers**:

```mermaid
flowchart TB
  APP["demo-app: Python stdlib"]
  APP -->|"OTLP/HTTP POST :4318"| O["Collector otlp receiver"]
  O --> B1["batch processor"]
  B1 --> PX["Collector prometheus exporter :8889"]
  PX -->|"Prometheus pull /metrics"| PP["prometheus-pull :9090\nTSDB A"]
  APP -->|"Prometheus exposition GET :8000"| R["Collector prometheus receiver"]
  R --> B2["batch processor"]
  B2 --> RW["Collector prometheus_remote_write"]
  RW -->|"POST /api/v1/write"| PR["remote-receiver :9090\nTSDB B"]
```

### Two completely separate metric families

| Source | Collector Input | Collector Output | Expected TSDB |
| --- | --- | --- | --- |
| `lab.otel.orders` and `lab.otel.temperature_celsius` | OTLP/HTTP | `/metrics` at `collector:8889` | **prometheus-pull** |
| `lab_source_requests_total` and `lab_source_queue_depth` | Prometheus scrape | Remote Write push | **remote-receiver** |

Separating metric names makes **presence/absence of series** in each TSDB a very clear test: `lab_otel_orders_total` does not spontaneously appear in the remote receiver, and `lab_source_requests_total` does not spontaneously appear in Prometheus pull unless another pipeline is intentionally added.

### PASS criteria

1. Collector receives OTLP/HTTP from the app, and exporter `:8889/metrics` returns translated metric names.
2. Prometheus pull has `up{job="otel-exposition"}=1` and can query OTLP-origin metrics.
3. Collector Prometheus receiver scrapes `demo-app:8000`, then PRW exporter sends samples.
4. Prometheus remote receiver **does not scrape demo-app directly** yet can query `lab_source_requests_total`.
5. Source process and target health **are not confused** with Collector self-metrics.
6. Stopping the receiver in the lab triggers retries/backlog in the PRW exporter without breaking the OTLP exposition data path.
7. Restarting/resuming the receiver lets new samples be queried; do not treat a short outage test as proof of exactly-once durability.

### What the lab does not include

There is no production TLS/auth, HA, Kubernetes RBAC, long-term object-store storage, tenant isolation, persistent PRW WAL, rolling upgrades, or multi-cluster dedup. The files in the following sections are **created by the learner**; the Worker only edits the assigned Markdown lesson.

## 20. Preparing Docker Compose, ports, and directories

Requires **Docker Compose V2**, a Bash/zsh terminal (or equivalent), and three available host ports: **8889, 9090, 9091**. OTLP port 4318 and app port 8000 are only needed inside the Compose network.

```bash
mkdir -p otel-collector-prometheus-lab/config
mkdir -p otel-collector-prometheus-lab/app
cd otel-collector-prometheus-lab
```

```text
otel-collector-prometheus-lab/
├── compose.yaml
├── app/
│   └── app.py
└── config/
    ├── collector.yaml
    ├── prometheus-pull.yml
    └── prometheus-remote.yml
```

### Illustrative image versions

| Image | Role |
| --- | --- |
| `otel/opentelemetry-collector-contrib:0.166.0` | Collector Contrib with OTLP, Prometheus receiver/exporter, and Remote Write exporter |
| `prom/prometheus:v3.5.0` | Two independent Prometheus servers |
| `python:3.12-alpine` | Demo app, using Python standard library only |

Tags are chosen for illustration and relative reproducibility, not as a recommendation to run forever in production. Collector 0.166.0 was released in late November 2026; if your image differs, check component names/flags via config validation. Each version may differ in metric translation and queue configuration.

### Host ports

| URL on learner machine | Role | Notes |
| --- | --- | --- |
| `http://127.0.0.1:8889/metrics` | Collector Prometheus exporter | **Application metrics from OTLP**, not Prometheus Query API |
| `http://127.0.0.1:9090` | Prometheus pull server/query | Scrapes Collector 8889 |
| `http://127.0.0.1:9091` | Prometheus remote receiver/query | Receives Remote Write from Collector |
| `http://collector:4318/v1/metrics` | OTLP/HTTP receiver in Compose | App POSTs here, no host publish needed |
| `http://demo-app:8000/metrics` | Python Prometheus exposition in Compose | Scraped by Collector |

Containers communicate via **service DNS** (e.g. `collector:8889`) on the Compose network, **not `127.0.0.1`** to reach another container. Inside each container, loopback `127.0.0.1` refers to that container itself.

## 21. Python app: emitting OTLP cumulative Sum and exposing Prometheus metrics

Create `app/app.py`:

```python
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED_MONOTONIC = time.monotonic()
STARTED_UNIX_NANO = time.time_ns()
OTLP_URL = os.environ.get(
    "OTLP_URL", "http://collector:4318/v1/metrics"
)


def prom_text():
    seconds = max(0, int(time.monotonic() - STARTED_MONOTONIC))
    lines = [
        "# HELP lab_source_requests_total Requests from legacy exposition.",
        "# TYPE lab_source_requests_total counter",
        (
            'lab_source_requests_total{service="checkout",code="200"} '
            + str(seconds * 3)
        ),
        "# HELP lab_source_queue_depth Pending jobs.",
        "# TYPE lab_source_queue_depth gauge",
        'lab_source_queue_depth{service="checkout"} 4',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        payload = prom_text()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def attr(key, value):
    return {"key": key, "value": {"stringValue": value}}


def emit_otlp():
    count = 0
    while True:
        count += 5
        now = str(time.time_ns())

        body = {
            "resourceMetrics": [
                {
                    "resource": {
                        "attributes": [
                            attr("service.name", "demo-checkout"),
                            attr("deployment.environment.name", "lab"),
                        ]
                    },
                    "scopeMetrics": [
                        {
                            "scope": {"name": "lab.manual.otlp"},
                            "metrics": [
                                {
                                    "name": "lab.otel.orders",
                                    "unit": "1",
                                    "sum": {
                                        "aggregationTemporality": 2,
                                        "isMonotonic": True,
                                        "dataPoints": [
                                            {
                                                "attributes": [
                                                    attr("route", "/checkout")
                                                ],
                                                "startTimeUnixNano": str(
                                                    STARTED_UNIX_NANO
                                                ),
                                                "timeUnixNano": now,
                                                "asInt": str(count),
                                            }
                                        ],
                                    },
                                },
                                {
                                    "name": "lab.otel.temperature_celsius",
                                    "gauge": {
                                        "dataPoints": [
                                            {
                                                "attributes": [
                                                    attr("sensor", "room-a")
                                                ],
                                                "timeUnixNano": now,
                                                "asDouble": 24.0 + count % 3,
                                            }
                                        ]
                                    },
                                },
                            ],
                        }
                    ],
                }
            ]
        }

        req = urllib.request.Request(
            OTLP_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                print(
                    "OTLP HTTP:",
                    response.status,
                    "orders:",
                    count,
                    flush=True,
                )
        except (urllib.error.URLError, TimeoutError) as exc:
            print("OTLP send failed:", exc, flush=True)
        time.sleep(5)


threading.Thread(target=emit_otlp, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Why use Python standard library instead of an SDK?

The lab wants learners to **see the OTLP/HTTP JSON payload directly** along with two independent data streams. The code builds OTLP protobuf-JSON mapping with `resourceMetrics/scopeMetrics/metrics` and sets **`aggregationTemporality=2` (CUMULATIVE)** and `isMonotonic=true` for Sum. In real applications, use the OpenTelemetry SDK/auto-instrumentation for standard lifecycle, export retries, aggregation, and context propagation—do not copy this manual emitter as a production SDK.

### Expected values to observe

- OTLP `lab.otel.orders` increases by **5 events every ~5 seconds**; `rate` on Prometheus pull should be near **1 order/s** once enough samples exist.
- OTLP Gauge `lab.otel.temperature_celsius` oscillates in the lab, not a Counter.
- Legacy exposition Counter `lab_source_requests_total` increases by **3 requests/s** from uptime.
- Legacy Gauge `lab_source_queue_depth` equals **4**.
- If the app restarts, cumulative Sum/Counter restarts from a new state and **new start timestamp**; Prometheus rate queries may show a gap/reset depending on scrape/lifecycle.

### An intentional limitation of the lab

The Python thread sending OTLP **has no persistent retry queue**. If the Collector is down during a POST, the app logs an error and continues sending the new cumulative value on the next iteration; this allows Counter queries to resume increasing once the Collector receives samples again, but **does not recover all sample timestamps during the outage**. Do not infer from the lab that the SDK/Collector guarantees exactly-once delivery.

## 22. Collector YAML: two independent pipelines

Create `config/collector.yaml`:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-app
          scrape_interval: 5s
          scrape_timeout: 3s
          metrics_path: /metrics
          static_configs:
            - targets: ["demo-app:8000"]

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64

  batch/otlp:
    timeout: 5s
    send_batch_size: 100

  batch/remote:
    timeout: 5s
    send_batch_size: 100

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    translation_strategy: UnderscoreEscapingWithSuffixes

  prometheus_remote_write:
    http:
      endpoint: http://remote-receiver:9090/api/v1/write
    remote_write_queue:
      enabled: true
      queue_size: 10000
      num_consumers: 1
    max_batch_request_parallelism: 1

service:
  pipelines:
    metrics/otlp_to_pull:
      receivers: [otlp]
      processors: [memory_limiter, batch/otlp]
      exporters: [prometheus]

    metrics/legacy_to_remote:
      receivers: [prometheus]
      processors: [memory_limiter, batch/remote]
      exporters: [prometheus_remote_write]
```

### Reading line by line as data flows

**Pipeline A — OTLP → pull:** `otlp` receives `lab.otel.*` from the demo app, and the `prometheus` exporter exposes `/metrics` on 8889. Only Prometheus pull server scrapes that endpoint.

**Pipeline B — legacy scrape → push:** `prometheus` receiver scrapes demo-app on 8000 itself, and `prometheus_remote_write` pushes samples to `remote-receiver:9090/api/v1/write`.

The two exporters do not emit from the same pipeline. This **intentionally avoids duplicate ingestion** and helps distinguish endpoint/label semantics. The Collector uses two independent `batch` instances to avoid mixing pipeline definitions; a single `memory_limiter` is shared per framework capabilities. Because the lab receiver does not enable out-of-order ingestion, `num_consumers: 1` and `max_batch_request_parallelism: 1` in the PRW exporter limit concurrent sends to reduce the chance of reordered samples; still check timestamps and duplicate sources.

### Checking component names by version

The YAML above uses `prometheus_remote_write`, `http.endpoint`, and `remote_write_queue` per modern component docs. Older Collectors may use `prometheusremotewrite` or top-level `endpoint`. If the Collector reports `unknown type`, `invalid keys`, or `error decoding configuration`, check the component docs for the exact image instead of guessing names. In production, pin the **image digest and consistent version** for Collector deployments so a Pod does not silently upgrade versions.

### Why is persistent WAL not enabled?

The lab focuses on **pull vs push models**, not promising recovery across Container restarts. `remote_write_queue` here is a bounded queue; if durability across process restarts is required, **verify exporter WAL support** for your version and mount a persistent volume. Do not describe this lab config as a long-term storage layer.

### If you only want to export a subset of metrics

For example, use a `filter` processor on the second pipeline or `metric_relabel_configs` in the Prometheus receiver. However, metrics filtered **before remote-write** will not appear in the remote backend. When investigating “Collector scrapes fine but receiver is missing metrics”, check filters, transforms, and exporters, not just the network.

## 23. Two Prometheus configs: one scraper and one receiver

Create `config/prometheus-pull.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prometheus-pull:9090"]

  - job_name: otel-exposition
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["collector:8889"]
```

Create `config/prometheus-remote.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["remote-receiver:9090"]
```

**Important:**

- `prometheus-pull` **does not scrape demo-app**; it only scrapes Collector `:8889` (and itself).
- `remote-receiver` **does not scrape demo-app**; it only scrapes itself. `lab_source_*` metrics arrive via Collector Remote Write.
- `remote-receiver` must run with `--web.enable-remote-write-receiver` for `POST /api/v1/write` to work.
- The two TSDBs reside on **two separate Docker named volumes**; there is no local connection between them.

### `up` on the two paths is different

On Prometheus pull:

```promql
up{job="otel-exposition"}
```

is created when **Prometheus pull scrapes the Collector**.

On remote receiver:

```promql
up{job="receiver-self"}
```

is created when **remote receiver scrapes itself**. The Collector Prometheus receiver may generate scrape-health series for job `legacy-app`, but their presence/labels on the remote side depend on the PRW translator, filters, and pipeline. Do not use `up{job="receiver-self"}` to conclude the app is being scraped UP by the Collector.

## 24. Docker Compose: four services and two volumes

Create `compose.yaml`:

```yaml
services:
  remote-receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/prometheus-remote.yml:/etc/prometheus/prometheus.yml:ro
      - remote-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  collector:
    image: otel/opentelemetry-collector-contrib:0.166.0
    restart: unless-stopped
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    ports:
      - "127.0.0.1:8889:8889"
    volumes:
      - ./config/collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    depends_on:
      - remote-receiver

  demo-app:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app/app.py:/app/app.py:ro
    environment:
      OTLP_URL: http://collector:4318/v1/metrics
    depends_on:
      - collector

  prometheus-pull:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-pull.yml:/etc/prometheus/prometheus.yml:ro
      - pull-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - collector

volumes:
  pull-data:
  remote-data:
```

### Do not confuse `prometheus-pull:9090` with host port 9090

Inside Compose, containers call each other via DNS `prometheus-pull:9090` and `remote-receiver:9090`; host ports **9090** and **9091** are simply two different port mappings on the learner's machine. The Collector sends PRW to `remote-receiver:9090/api/v1/write`, **not `127.0.0.1:9091` from inside the Collector**.

### Startup order is not readiness

`depends_on` only guarantees container creation order; it **does not** wait for the OTLP receiver/proxy/Prometheus TSDB to be ready to accept traffic. The Python demo app retries every send cycle; the Collector PRW exporter retries per configuration/implementation. Initial connection errors during startup do not prove the config is broken.

### `restart: unless-stopped` does not mean durable data

The restart policy only restarts the process. If the Collector uses an in-memory queue and the container is recreated, unsent batches may be lost. Prometheus containers use separate named volumes so local TSDBs can retain data across container restarts within the volume, but **that is not replication, DR, or backup**.

## 25. Validate configs and start the lab

From the `otel-collector-prometheus-lab` directory:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus-pull \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool remote-receiver \
  check config /etc/prometheus/prometheus.yml
```

Collector config validation can use the command of the binary in the same image:

```bash
docker compose run --rm --no-deps collector \
  validate --config=/etc/otelcol-contrib/config.yaml
```

**Note:** Collector CLI `validate`/`components` subcommands/flags and binary layout may differ across versions. If the command above is not supported by the image, inspect `docker compose logs collector` after startup and consult `--help` on the pinned binary for the exact validation command. `docker compose config` validates Compose YAML, **not** the internal Collector or Prometheus configs.

Start up:

```bash
docker compose up -d
docker compose ps
```

Check logs:

```bash
docker compose logs --tail=80 collector
docker compose logs --tail=80 demo-app
docker compose logs --tail=80 prometheus-pull
docker compose logs --tail=80 remote-receiver
```

In `demo-app` logs, expect `OTLP HTTP: 200` or another success response depending on collector protocol; there may be a few initial connection errors due to startup ordering. If 400/404/415 errors repeat, inspect OTLP JSON mapping, `/v1/metrics` URL, content-type, and receiver config.

### Checking readiness of both Prometheus instances

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

Readiness only reflects service health, not whether the app has emitted metrics, the Collector translated them, or the receiver ingested a single point. The next sections test each hop.

## 26. Experiment A: OTLP/HTTP → Collector `/metrics` → Prometheus pull

### Step 1 — Inspect Prometheus exposition produced by the Collector

```bash
curl -fsS 'http://127.0.0.1:8889/metrics'
```

After the demo app successfully sends OTLP, you should see series names similar to:

```text
# TYPE lab_otel_orders_total counter
lab_otel_orders_total{route="/checkout",...} 10

# TYPE lab_otel_temperature_celsius gauge
lab_otel_temperature_celsius{sensor="room-a",...} 25
```

`...` stands for **labels generated according to version/translator**, not literal exposition syntax to copy into an exporter. Metric names and suffixes are governed by `translation_strategy: UnderscoreEscapingWithSuffixes`; if you do not see exact `lab_otel_orders_total`, **read the real `/metrics`**, check `otlp` receiver, translation errors, and naming changes before editing PromQL.

### Step 2 — Query from Prometheus pull server

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_orders_total' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect a result vector containing the orders Counter series with label `route="/checkout"` (other resource attributes may appear via `target_info` instead of here).

Query the Gauge:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_temperature_celsius' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect the Gauge to fluctuate within the demo app's range (24–26 per the formula), rather than growing monotonically like a Counter.

### Step 3 — Calculate rate

```promql
sum by (route) (
  rate(lab_otel_orders_total[1m])
)
```

Once the Collector exposes it and Prometheus scrapes at least **two samples** in the range, the result should be roughly **1 order/s**. If the query is empty in the first few seconds, inspect the raw Counter and scrape status first. **Do not run `rate` directly on OTel Delta points that have not been converted to Cumulative.**

### Step 4 — Check Collector target `up`

```promql
up{job="otel-exposition"}
```

If 1, Prometheus pull is scraping Collector `:8889`. It **does not** confirm `demo-app` is still sending OTLP and **does not** indicate the PRW path is working.

### Step 5 — Check metric names from the translator

If the OTel source declares `lab.otel.orders`, the exporter may translate it to `lab_otel_orders_total` with a suffix. Use:

```promql
{__name__=~"lab_otel_.*"}
```

to list series with this prefix in Prometheus pull. Avoid setting a broad matcher `{__name__=~".*"}` without understanding valid selector rules and query cost; use a clearly scoped regex.

### If only `target_info` appears

The Collector received resource metadata, yet business metrics are missing—possible causes include an invalid OTLP payload, invalid `isMonotonic/temporality`, exporter translation failure, or a processor dropping metrics. Do not treat `target_info` presence as proof that Counters arrived.

## 27. Experiment B: Collector scrapes app itself then pushes Remote Write

### Step 1 — Prove demo-app has its own `/metrics`

Because demo-app does not publish a host port, query from inside the container:

```bash
docker compose exec demo-app python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Expected:

```text
lab_source_requests_total{service="checkout",code="200"} ...
lab_source_queue_depth{service="checkout"} 4
```

This is the **application's Prometheus exposition**, not passing through OTLP. The Collector `prometheus` receiver acts as the client scraping this endpoint every 5 seconds.

### Step 2 — Prove the receiver TSDB has the metric without directly scraping the app

On the Prometheus Remote Write receiver:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

Expect the raw Counter arriving via the PRW path, carrying job/instance identifying labels from the Collector receiver plus service/code. Exact labels depend on OTel translation/version, so inspect the JSON result instead of assuming they match target labels of a directly scraping Prometheus server.

Query the Queue Gauge:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_queue_depth' \
  'http://127.0.0.1:9091/api/v1/query'
```

Expected **4**, once the receiver has ingested the point.

### Step 3 — Calculate request rate

```promql
sum by (service) (
  rate(lab_source_requests_total[1m])
)
```

With the Python exporter using `int(monotonic_seconds) * 3`, expect around **3 requests/s** once enough samples exist without gaps. If data is missing, query the raw metric and check Collector PRW exporter logs/errors.

### Step 4 — Compare both TSDBs to prove nothing was cross-copied by mistake

| Query | Prometheus pull `:9090` | Remote receiver `:9091` |
| --- | --- | --- |
| `lab_otel_orders_total` | **Present** | Not expected |
| `lab_otel_temperature_celsius` | **Present** | Not expected |
| `lab_source_requests_total` | Not expected | **Present** |
| `lab_source_queue_depth` | Not expected | **Present** |
| `up{job="otel-exposition"}` | **Present** | Not expected |
| `up{job="receiver-self"}` | Not expected | **Present** |

An HTTP 200 `status="success"` with `result=[]` on the **TSDB not responsible for that metric** is the intended outcome. If the same series unexpectedly appears in both, check whether scrape jobs/exporters were duplicated or the running config is no longer isolated.

### Distinguishing `target_info`

The OTLP-exporter path and the Prometheus-receiver-to-PRW path may generate `target_info`/metadata with different semantics. Do not use `target_info` as a test that two business Counters belong to the same stream. Before joining resource attributes onto metrics, verify actual `job/instance` labels and mapping.

## 28. Experiment C: where is data lost if the source stops sending?

### Scenario 1 — Only the OTLP sender stops while Collector keeps running

Suppose you modify the app solely to pause the `emit_otlp` thread in the **lab**, keeping the HTTP `/metrics` server running. The Collector Prometheus exporter may keep exposing the **last value** for a `metric_expiration` window, then stop exposing the series when updates cease. On Prometheus pull, `up{job="otel-exposition"}` may remain 1 because the Collector endpoint is healthy.

**Do not conclude orders rate = 0** solely from `up=1`. A cumulative Counter that stops incrementing while still exposed may return `rate=0` for a period; after the series stops being exposed or goes stale, queries may return an **empty vector**. Evaluate metadata/source heartbeats to distinguish “actually zero orders” from “source stopped sending telemetry”.

### Scenario 2 — Collector stops

In the lab:

```bash
docker compose stop collector
```

Expected results:

- Prometheus pull cannot reach `collector:8889`; target `up{job="otel-exposition"}` may become 0 after a failed scrape.
- Demo app continues exposing legacy `/metrics` on 8000, but **no Collector is scraping it anymore**.
- Demo app logs OTLP send failures because it cannot connect to port 4318.
- Remote receiver receives no new samples from the PRW path; instant queries may still see data during a short lookback, then go stale/absent.

Restart:

```bash
docker compose start collector
```

**Restarting the Collector does not guarantee backfilling skipped points.** The Python OTLP emitter sends its cumulative value after restart, allowing stateful counts to recover if identity is preserved; earlier timestamps may still be missing. The legacy Prometheus exporter retains cumulative values, so new scrapes continue the Counter without backfilling missed scrapes.

### Do not interpret an empty vector as zero

```promql
absent(lab_otel_orders_total)
```

helps detect when a metric is missing at evaluation time on Prometheus pull, though only when **expected metric identity/tenant** is clear. `absent` does not explain why it is missing: app down, Collector down, exporter expiration, Prometheus scrape failure, metric renaming, or filtering can all make a series disappear.

## 29. Experiment D: Remote Write receiver stops and recovers

Run only in the **lab**; never stop a production receiver.

### Step 1 — Confirm baseline

Before stopping, query on `:9091`:

```promql
lab_source_queue_depth
```

```promql
rate(lab_source_requests_total[1m])
```

### Step 2 — Stop Remote Write receiver

```bash
docker compose stop remote-receiver
```

The Collector continues to:

- Receive OTLP/HTTP from demo-app and expose `:8889`.
- Scrape legacy `demo-app:8000/metrics`.
- Attempt to send PRW, encountering unreachable receiver and triggering queue/retry/backpressure depending on the exporter.

Check logs:

```bash
docker compose logs --tail=100 collector
```

While the receiver is down, **you cannot query the receiver** to see pending metrics. Read Collector self-telemetry via an independent monitoring path (if configured) or logs, then inspect data upon recovery. Prometheus pull `:9090` can still query OTLP-origin metrics if Collector and app are healthy.

### Step 3 — Recover

```bash
docker compose start remote-receiver
docker compose ps
```

Check Collector logs, receiver readiness, and samples in the Query API:

```bash
curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

If the queue holds unexpired data and exporter retries succeed, some buffered samples may be delivered once the receiver returns. **Do not claim all samples are guaranteed to replay**: queue capacity, retries, WAL/persistence, and server out-of-order policies all bound the outcome.

### Step 4 — Check data freshness

```promql
time() - timestamp(lab_source_requests_total)
```

This is the **age of the instant-selected sample** in the receiver. If the series goes stale/absent, the result may become empty rather than growing forever; combine with missing-data checks and an expected source inventory.

## 30. Optional branch: sending OTLP directly to Prometheus server

For comparison with PRW, Prometheus can enable:

```text
--web.enable-otlp-receiver
```

and accept OTLP/HTTP POSTs at:

```text
http://prometheus:9090/api/v1/otlp/v1/metrics
```

An **alternative fragment** for the Collector exporter config:

```yaml
exporters:
  otlphttp/prometheus:
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
```

Then attach this exporter to the **designated metrics pipeline**, enable the Prometheus flag, and apply `otlp.promote_resource_attributes` if labels are needed. This is **not the configuration currently running in the Compose lab**: to test it, intentionally update the config file, target backend, and startup flags, avoiding having both OTLP and PRW write the same metric stream.

### Three paths that look similar but are fundamentally different

| Path | Receiver endpoint | Payload |
| --- | --- | --- |
| Prometheus pull Collector | `GET /metrics` on Collector | Prometheus text/OpenMetrics |
| Collector PRW → Prometheus | `POST /api/v1/write` on Prometheus | Remote Write protobuf/Snappy |
| Collector OTLP HTTP → Prometheus | `POST /api/v1/otlp/v1/metrics` on Prometheus | OTLP/HTTP protobuf or JSON per receiver |

Do not run `curl -X POST -d 'foo 1'` as a test for Remote Write/OTLP receivers: invalid payloads will be rejected, which **does not prove** the server is broken.

### Do not enable public receivers without auth

Both `--web.enable-remote-write-receiver` and `--web.enable-otlp-receiver` are off by default for safety in their respective Prometheus versions. Exposing an HTTP listener that lets multiple sources push metrics creates a **new attack/overload surface**; use a gateway with auth, TLS, quotas, network policies, and proper tenant mapping.

## 31. Fan-out and multiple pipelines: intentional copying, not free HA

A Collector can send the **same metrics** to multiple exporters:

```yaml
service:
  pipelines:
    metrics/example:
      receivers: [otlp]
      processors: [batch]
      exporters:
        - prometheus
        - prometheus_remote_write
```

This fragment only illustrates **fan-out**, assuming `batch`/exporters are already defined; it is **not** the main running lab. It can be useful when:

- Migrating dashboards to a new backend and needing **shadow comparison** for a limited time.
- Sending metrics to **two different systems** with separate ownership/retention.
- Exposing local `/metrics` for debugging and remote-writing centrally for retention per policy.

However, there are risks:

1. **Both exporters have independent failure behaviors**; one succeeding and one failing is not an atomic transaction.
2. If one Prometheus server both scrapes the Collector exporter and receives PRW for the same stream, duplicate/OOO samples can occur.
3. If fan-out succeeds to two backends and a global Grafana query reads both for the same logical source, `sum` may double count.
4. Batches, queues, memory/disk, and bandwidth scale with the number of destinations.
5. One failing exporter can cause backpressure/retries depending on pipeline implementation; run load/failure tests before production.

### Safety rules during migration

Use **isolated backends/tenants** to compare parity, clearly designating which one is authoritative. Do not drop the `replica` label or randomly add a `unique_copy` label to “prevent collisions” without fixing dashboards: splitting series copies can turn a collision error into **double counting**.

### Fan-out is not HA replication

Two remote-write destinations receiving the same samples do not automatically form a quorum, atomic write, or consistent replay. When one backend goes down, the Collector can keep sending to the other, but sample loss scope and data freshness differ at each destination. If production HA is required, use backend replication/queue architecture and an appropriate recovery contract.

## 32. Self-monitoring the Collector: watch every hop, not just process UP

The Collector provides **internal telemetry** metrics, logs, and optionally traces. Metric names and self-telemetry endpoints have changed across versions; for example:

```text
otelcol_receiver_accepted_metric_points
otelcol_receiver_refused_metric_points
otelcol_exporter_sent_metric_points
otelcol_exporter_send_failed_metric_points
otelcol_exporter_queue_size
otelcol_exporter_queue_capacity
otelcol_process_memory_rss
```

**These names are merely common example metric groups**, with no guarantee every name appears in Prometheus exposition with a `_total` suffix or across every Collector version. Some internal metric points use OTLP names or are translated when exported via Prometheus; always inspect real `/metrics`/OTLP internal telemetry before writing alerts.

### Three essential monitoring groups

**Input/receiver:**

- Accepted/refused metric points per receiver ID.
- OTLP HTTP 4xx/5xx, decoding errors, resource attribute validation.
- Prometheus receiver target health, scrape duration, and samples.
- Incoming data rate by metric family/tenant and series churn.

**Processors:**

- Memory limiter refusing points or process memory near limit.
- Filter/transform drops and conversion failures.
- Batch size/timeout, buffer pressure.
- Stateful temporality processor resets/restarts or unmatched resource series.

**Output/exporter:**

- Send success/failed, retry attempts, queue size/capacity.
- PRW exporter WAL lag, rejected batches, and translated series when those metrics exist in the version.
- Network timeouts, HTTP codes, tenant quotas, and remote ACK semantics.
- Latest sample timestamp/receiver data freshness, not just success counters.

### Viewing internal telemetry in real deployments

The Collector configures `service.telemetry.metrics` to expose or export self-metrics depending on version. In recent versions, `readers` and OpenTelemetry/Prometheus exporter settings for internal telemetry may differ from the legacy `service.telemetry.metrics.address` example. **Do not assume the Collector always opens port 8888**; check CLI/config docs for image 0.166.0 or your actual version, and do not confuse `:8889` (application Prometheus exporter) with self-telemetry.

### Monitoring when the backend fails

If Collector internal telemetry is only sent through the **exact Remote Write backend that is down**, dashboards may fail to show errors right when needed most. Consider out-of-band logs/health probes, platform monitoring, or an independent metrics path (with secure access) to detect telemetry pipeline incidents.

## 33. PromQL, recording rules, and alerts downstream of the Collector

The Collector **does not** have a PromQL rule evaluation engine equivalent to full Prometheus. Even when the Collector receives and transforms data, **recording/alerting rules** run in Prometheus server or a suitable backend ruler.

### Recording rule in Prometheus pull

```yaml
groups:
  - name: checkout-otel
    interval: 30s
    rules:
      - record: service:lab_otel_orders:rate1m
        expr: |
          sum by (route) (
            rate(lab_otel_orders_total[1m])
          )
```

This fragment is an **optional rule file**; to execute it, create the file on Prometheus pull server, mount/declare `rule_files`, and validate with `promtool check rules`. The default lab **does not load** this rule yet.

### Alert for missing OTLP metric

```yaml
groups:
  - name: checkout-otel-health
    rules:
      - alert: CheckoutOTLPMetricsMissingLab
        expr: |
          absent(lab_otel_orders_total{route="/checkout"})
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "OTLP orders metric not seen in Prometheus pull"
```

This illustrates a **source always expected to exist**. If a metric only emits during traffic, `absent` may trigger false alarms; use a data contract/source heartbeat. Alert rules in Prometheus server differ from Alertmanager: **Prometheus/ruler evaluates conditions**, while Alertmanager only routes/groups/silences generated alerts.

### Alerting when the pull path breaks

```promql
up{job="otel-exposition"} == 0
```

If the collector target remains in Prometheus discovery while GET fails, `up=0` is the signal. If the target vanishes completely from discovery, `up` may have no series; an expected target inventory is needed to detect it.

### Alerting when the Remote Write path breaks

At the receiver:

```promql
absent(lab_source_requests_total)
```

can detect missing metrics, but does not identify the cause by itself. Combine with exporter send failures/queue, receiver ingestion rejects, and explicit source heartbeats to reduce false positives. Do not use `rate(metric[5m])==0` as a generic no-data detector, because a stale/absent series makes the entire expression empty.

### Do not call Collector processors “recording rules”

A `transform` processor can modify metric values/attributes or execute OTTL statements, but it is **not equivalent** to a Prometheus TSDB-backed recording rules engine with lookback ranges, `rate`, vector matching, `for`, and scheduling. Do not replace SLO alerts with a processor that merely rewrites labels.

## 34. Runbook: finding the right hop when Prometheus does not see an OTel metric

### Symptom table

| Symptom | Suspected layer | First check |
| --- | --- | --- |
| App OTLP POST reports 404 | Wrong `/v1/metrics` path/receiver | OTLP URL, Collector receiver config |
| App OTLP POST reports 415 | Incorrect Content-Type | OTLP JSON vs protobuf headers |
| App OTLP POST reports 400 | Invalid OTLP payload/protobuf mapping | Required fields, temporality, timestamps |
| Collector fails to start | Missing component or invalid YAML | `collector validate`, logs, image tag |
| Collector running, `:8889` unreachable | Port/endpoint/container startup | Compose ps/logs, binding |
| `:8889` returns HTTP 200 but Counter missing | OTLP source/translator/expiration | App logs, exporter output, errors |
| Counter name differs from expected | `translation_strategy`/unit suffix | Raw exposition |
| `target_info` present while Counter missing | Metric conversion/drop | OTLP data types/temporality |
| `up{job="otel-exposition"}=0` | Prometheus→Collector network | Targets/errors, Compose DNS |
| `up=1` but business metric absent | App source stopped, expiration/filter | Metric presence, source heartbeat |
| Collector fails to scrape legacy app | Prometheus receiver DNS/target | App `/metrics`, receiver logs |
| Remote receiver missing `lab_source_requests_total` | PRW queue/endpoint/schema | Collector logs, receiver flag |
| Remote write HTTP 404 | Wrong `/api/v1/write`/flag | `--web.enable-remote-write-receiver` |
| Remote write HTTP 401/403 | Auth/tenant/gateway | Headers, token, TLS policy |
| Remote write HTTP 429 | Quota/throttle | Tenant limit, retry capability |
| Remote write HTTP 400/422 | Invalid labels/timestamps | PRW translation, OOO, type |
| Queue grows when receiver is down | Backpressure | Retry/WAL/disk/throughput |
| Data lost after Collector restart | In-memory queue or source gap | Persistent storage policy |
| Prometheus `rate` query empty | Fewer than two samples/window | Raw series, range, scrape interval |
| Duplicated/double-counted data | Two ingest paths/HA replicas | Pipelines, external labels/dedup |
| Gauge metric “stuck” while `up=1` | Cached exposition not yet expired | Last OTLP update, metric expiration |
| `target_info` join many-to-many | Duplicate resource/instance identity | Group keys, info series cardinality |
| Grafana reports no data | Wrong datasource/labels/time | Query API on the right TSDB |
| OTel Histogram p95 differs | Buckets/units/temporality | Exported bucket series, `le` |
| Collector OOM | Cardinality, queues, transformations | Memory limiter/dimensions |
| Traces appear but metrics missing | Different pipelines/signal config | `service.pipelines.metrics` |

### Step 1 — Identify the right pipeline

In the lab:

```text
lab_otel_*   : Python OTLP POST -> Collector otlp receiver
             -> Collector prometheus exporter -> Prometheus pull

lab_source_* : Python /metrics <- Collector prometheus receiver
             -> Collector prometheus_remote_write -> Remote receiver
```

Do not debug the PRW endpoint if the issue only happens on the OTLP exposition path; likewise, do not debug Prometheus scraping `collector:8889` if only the remote receiver is missing `lab_source_*`.

### Step 2 — Verify the app emits data

```bash
docker compose logs --tail=100 demo-app
```

Check POST status and Counter increments, then use `docker compose exec demo-app` to read `/metrics` and prove the legacy source is still emitting. Errors in the Python sender are **upstream of the Collector**; do not fix them by raising the Prometheus scrape timeout.

### Step 3 — Inspect Collector config and component distribution

```bash
docker compose logs --tail=120 collector
```

Look for `unknown type`, `invalid configuration`, OTLP receive errors, Prometheus receiver scrape errors, queue errors, and exporter send failures. Note that Collector 0.166.0 may require `prometheus_remote_write` and `http.endpoint`; do not use YAML samples from older versions without validating.

### Step 4 — For the pull path, read exposition before Query API

```bash
curl -fsS 'http://127.0.0.1:8889/metrics'
```

If the output contains the metric while Prometheus pull cannot see it, check `up{job="otel-exposition"}`, scrape interval/target labels, and label matchers. If the output lacks the metric despite app POST success, investigate processors, metric type/temporality, and exporter translation/expiration.

### Step 5 — For the push path, verify the receiver is actually ready to accept

```bash
docker compose logs --tail=100 remote-receiver
docker compose logs --tail=100 collector
```

Ensure the remote receiver has `--web.enable-remote-write-receiver`, the URL is `remote-receiver:9090/api/v1/write` in Compose, the payload is PRW-compatible, and there are no 4xx/quota/time-ordering rejects.

### Step 6 — Query the right TSDB, not the Collector

```bash
curl -fsSG \
  --data-urlencode 'query=lab_otel_orders_total' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=lab_source_requests_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

If the API returns HTTP 200 `status=success` with `result=[]`, the expression is valid but **no matching series exist** at query time. Do not treat a success response as proof the metric arrived.

### Step 7 — Check the data model

Compare:

- Metric name before/after translation.
- `service.name` vs `service_name` vs `service` label, and `target_info` if present.
- Counter cumulative/reset/start timestamps.
- Histogram bucket units, boundaries/`le`.
- Source/receiver time-skew, last sample timestamps, and freshness.
- Tenant/cluster/replica identity, duplicate stream possibilities.

### Step 8 — Conclude and add regression tests

Record the root cause under **input, processor, exporter, network, or TSDB/query**; quantify dropped samples or missing intervals rather than just writing “container restarted”. Add tests for config upgrades, metric renames, Delta→Cumulative, HA routing, and backend failover to prevent recurrence.

## 35. Capacity planning: Collector and Prometheus bear different loads

When moving from direct Prometheus scraping to the Collector, cost **does not vanish**. It is redistributed:

| Task | On Collector | On Prometheus/backend |
| --- | --- | --- |
| OTLP JSON/protobuf parsing | Yes | Not on pull path |
| Prometheus exposition translation | Yes at exporter | Scrape parser and TSDB ingest |
| Prometheus scrape targets | Yes if using `prometheus` receiver | Yes if scraping Collector `/metrics` |
| Resource attributes/transform | Yes | Queries already-created labels |
| PRW serialize/compress/retry | Yes | Remote Write decode/ingest |
| TSDB head/WAL/blocks/PromQL query | **Not like a full server** | **Yes** |
| Recording/alert rules | Does not replace full server | Prometheus/ruler |

### Estimating samples reaching the backend

Assume:

- 3,000 series from the Prometheus receiver with a 15-second scrape interval.
- 2,000 cumulative OTLP series updating every 10 seconds.
- 5 HTTP status codes across 20 routes and 10 service instances in one Counter.

Input point rate from the first two sources:

\[
\frac{3000}{15}+\frac{2000}{10}=200+200=400\ \mathrm{points/s}.
\]

Adding the Counter dimensions:

\[
5\times20\times10=1000\ \text{series}.
\]

If that Counter updates every 10 seconds, it adds roughly **100 points/s**. Total logical data is around **500 points/s**, before counting histograms/exemplars, resource labels, `target_info` metadata, and fan-out replication. With a classic histogram having 12 buckets, one dimension combination can generate **many series per histogram**.

### Sizing queues during an outage

At 500 points/s and a 20-minute outage:

\[
500\times(20\times60)=600{,}000\ \text{points}.
\]

If the PRW exporter has `remote_write_queue.queue_size=10000`, current component docs describe that as capacity in **OTLP metrics**, not a promise to hold exactly 10,000 batches or 600,000 Prometheus samples. Conversely, `sending_queue.queue_size` of OTLP exporterhelper typically counts **requests/batches**. Compare units and batch composition per version. If remote throughput after recovery equals the incoming rate, the backlog never shrinks. For example, if the receiver accepts 800 points/s, ideal net drain capacity is 800−500=300 points/s, requiring:

\[
600{,}000/300 = 2000\ \mathrm{s}\approx33.3\ \mathrm{minutes}.
\]

This model omits retries, recurring outages, dropped data, serialization overhead, flow control, and time-ordering; measure in staging.

### Selecting performance monitoring metrics

- Collector process RSS/memory limiter refusals and CPU.
- OTLP receiver accepted/refused metric points.
- Prometheus receiver scraped samples/target errors.
- Batch processor sizes and pipeline queue pressure.
- Remote Write exporter accepted/sent/retried/failed, WAL lag if enabled.
- Prometheus/backend TSDB head series, ingestion samples/s, query latency, WAL/compaction.
- Sample freshness, metric coverage, and expected source count.

**Do not optimize by indiscriminately dropping all labels**: it can cut cardinality while losing `cluster/service/route` needed for SLO and HA analysis. Design the metric contract before trimming data.

## 36. Migration: from direct scrape or standalone SDK to Collector

### Phase 1 — Inventory current inputs/outputs

1. List Prometheus scrape jobs, exporters, labels, service discovery, and relabeling.
2. List applications using the OTel SDK, metric types, units, resource attrs, temporality, and export intervals.
3. List recording/alert rules and Grafana dashboards depending on metric names.
4. Check backend support for OTLP HTTP/gRPC, Remote Write v1/v2, native histograms, and authentication.
5. Set targets for data freshness, ingest availability, query parity, and retention.

### Phase 2 — Choose target topology

**Option A:** Collector exposes `/metrics` near applications; Prometheus server scrapes the Collector. Prometheus TSDB ownership stays unchanged; ensure scrape reaches the Collector and source stream affinity holds.

**Option B:** Collector `prometheus` receiver scrapes exporters, then Remote Writes to a central backend. The backend must support the protocol, tenant mapping, and labels; the Collector does not run recording rules.

**Option C:** SDK → Collector → OTLP backend. Can avoid Prometheus text translation, but requires verifying backend OTel/Prometheus query semantics and resource label policies.

### Phase 3 — Canary with parity tests

During testing, send the two outputs to **two separate backends/tenants**. Compare:

- Metric names `_total`/units per translator.
- Labels and series counts by service/instance/route.
- Counter rate after restart.
- Gauge/Histogram/Exemplar coverage and duration units.
- Timestamp/temporality/OTLP resource metadata and `target_info` joins.
- Missing-data behavior when the OTLP sender stops.
- Query/alert outputs and end-to-end sample freshness.

Do not enable dual ingest into the same TSDB with identical logical labels without a dedup design, as it can cause duplicate samples or double counting.

### Phase 4 — Rollout and rollback

Pin Collector distribution/image tag, validate configs, deploy per region/service, and watch accepted/refused/sent/failed alongside TSDB ingestion. Update Grafana datasources/PromQL/recording rules if metric names or labels change. **Keep a rollback plan** to direct scraping/old OTLP endpoints during evaluation; do not immediately delete old retention/history.

### Phase 5 — Failure/recovery testing

In staging:

- Block the OTLP sender or restart the Collector.
- Briefly stop the Remote Write receiver and observe retries/queue and data gaps.
- Change source resource attributes to check series churn.
- Roll out two Collector replicas to detect duplicate/OOO samples.
- Test receiver 429/5xx and queue/timeout limits.
- Check data freshness via Query API while the pipeline is under fault.

Only declare migration successful when **queries and alerts have accurate semantics**, not merely when containers are `RUNNING`.

## 37. Collector on Kubernetes: Agent, Gateway, and Prometheus Operator

### A common topology

```mermaid
flowchart TB
  P["Pod with OpenTelemetry SDK"] -->|"OTLP"| A["OpenTelemetry Collector DaemonSet / sidecar"]
  A -->|"OTLP internal"| G["Collector Gateway Deployment"]
  G -->|"prometheus exporter /metrics"| SM["Service / ServiceMonitor"]
  SM --> PR["Prometheus Operator-managed server"]
  G -->|"Remote Write or OTLP"| RB["Central metrics backend"]
```

### Key deployment points

**1. Distribution/operator:** OpenTelemetry Operator CRD fields and Collector images/components vary by version. Do not assume `collector.yaml` automatically constitutes a complete `OpenTelemetryCollector` Kubernetes manifest.

**2. OTLP endpoints:** 4317 gRPC and 4318 HTTP by convention, but the receiver must be enabled for the right protocol/bind address, the Service must expose the right ports, and NetworkPolicies must allow traffic.

**3. Exposition endpoint:** The Prometheus exporter on port 8889 can be scraped via a Kubernetes Service. With Prometheus Operator, use **ServiceMonitor/PodMonitor** once CRDs are installed; raw Prometheus can use `kubernetes_sd_configs`.

**4. Multi-replica mapping:** When the Gateway Deployment has multiple Pods, does Prometheus scrape **each Pod's address** or a load-balanced Service? If scraping only a Service VIP while OTLP traffic is spread across Pods, `/metrics` from one replica may miss data sent to another replica. Design consistent routing or per-Pod scraping with proper identity/dedup, rather than random LB.

**5. Sharding Prometheus receiver:** If multiple Collector replicas are configured to scrape all targets, duplicate scrapes result. Partition target sets/shards or use backend-supported HA dedup; do not assume the Collector Operator automatically understands ownership of every custom job.

**6. Resource metadata:** The Kubernetes attributes processor needs API access/RBAC and association rules; do not blindly turn Pod UID or node labels into labels on every data-point. Choose analytically useful labels with bounded dimensionality.

**7. Queue/WAL:** If using remote forwarding with a persistent queue, file storage must mount a lifecycle-appropriate PVC/volume writable by the process. `emptyDir` loses data on Pod rescheduling; a PVC provides durability within storage class limits, not backup/replication.

**8. Security:** mTLS/OTLP auth, namespace isolation, receiver egress, secret mounts, pprof/debug endpoints, per-tenant limits, and target scrape credentials.

**9. Alerts:** Platform monitoring can scrape Collector self-metrics; Prometheus/ruler remains responsible for evaluating critical local alerts when WAN fails. If the remote backend goes down, do not monitor it solely over the broken remote-write path.

### Conceptual ServiceMonitor example

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: otel-metrics-exposition
spec:
  selector:
    matchLabels:
      app: otel-gateway
  endpoints:
    - port: prom-metrics
      path: /metrics
      interval: 15s
```

This is an **illustrative manifest requiring an actual Service labeled `app=otel-gateway` and a named port `prom-metrics`**; it is not automatically applied in the Docker lab. If Service selectors, ServiceMonitor namespace selectors, or RBAC are wrong, Prometheus will not discover the endpoint. Check chart/operator versions and inspect the Targets page before production use.

## 38. Practice exercises with answers

### Exercise 1 — Does the Collector Prometheus exporter push metrics automatically?

Someone configures `exporters.prometheus.endpoint=0.0.0.0:8889` and waits for metrics to be sent to Prometheus server. What is the right understanding?

**Answer:** **it does not push automatically**. The exporter exposes `/metrics` on the Collector; a Prometheus scrape job must GET the endpoint to fetch samples.

### Exercise 2 — What does the Collector Prometheus receiver do?

Is `receivers.prometheus` in the Collector an HTTP server accepting Remote Write, or is it a scraper?

**Answer:** it is a **scraper of Prometheus/OpenMetrics targets** per `scrape_configs`. Remote Write receiver is a different component/protocol.

### Exercise 3 — How does an OpenTelemetry SDK app send data?

When the Collector enables `receivers.otlp.protocols.http.endpoint=:4318`, does the app use GET `/metrics` or POST `/v1/metrics`?

**Answer:** **OTLP/HTTP POST `/v1/metrics`**, with a protobuf or JSON body conforming to OTLP HTTP mapping and the appropriate Content-Type.

### Exercise 4 — What are the three layers?

Name the three component groups that form a Collector metrics pipeline.

**Answer:** **receiver → processors → exporter**; all must be referenced under `service.pipelines.metrics...` to run.

### Exercise 5 — Does the Collector have PromQL?

The Collector has a `prometheus` exporter and `prometheus` receiver. Can it query `rate(http_requests_total[5m])` like a full server?

**Answer:** **no**. Collector pipelines process/forward/expose metrics; the PromQL Query API and recording/alerting rule engine belong to Prometheus server/ruler/backend.

### Exercise 6 — Distinguishing two ports

In the lab, do `collector:8889/metrics` and `prometheus-pull:9090/metrics` expose the same kind of telemetry?

**Answer:** **no**. `8889` exposes **application metrics converted from OTLP**, while `9090/metrics` exposes **Prometheus self-metrics**. The Prometheus Query API is at `/api/v1/query`.

### Exercise 7 — OTel Counter and suffix

An OTLP monotonic cumulative Sum is named `checkout.orders`. Under `UnderscoreEscapingWithSuffixes`, what might the Prometheus output name be?

**Answer:** `checkout_orders_total`, assuming unit translation adds no other suffix. Verify the actual exposition/version; do not hardcode names before reading output.

### Exercise 8 — What is temporality?

An app sends three DELTA points 50,30,30 and the exporter exposes them as a Prometheus Counter. What is wrong?

**Answer:** Prometheus treats decreasing values as Counter resets or miscalculates throughput; it needs **CUMULATIVE** input or a supported stateful Delta→Cumulative conversion.

### Exercise 9 — Is HA easy for stateful conversion?

Two gateway Collector replicas randomly load-balance DELTA points of the same series. Is accurate cumulative conversion guaranteed?

**Answer:** **no**. Stateful conversion needs source affinity/state management, restart handling, missing interval handling, and ordering; random distribution can create gaps/resets.

### Exercise 10 — Resource attributes

Do `service.name` and `k8s.cluster.name` automatically appear on every Prometheus series after the Collector receives OTLP?

**Answer:** **not all by default**. The translator/exporter may put them in `target_info` or require selective transforms; labels depend on config/version.

### Exercise 11 — Why does `target_info` need join keys?

You want the `k8s_cluster_name` label from `target_info` using `group_left`, but the time series lacks matching `job/instance`. What happens?

**Answer:** the join fails to match or reports many-to-many when identity is not unique. Establish proper resource-to-series identity rather than arbitrarily adding `group_left`.

### Exercise 12 — Label cardinality

A metric has 100 pods × 20 routes × 5 status codes. What is the minimum series count for a single Counter with these dimensions?

**Answer:** `100 × 20 × 5 = 10,000 series`, before adding cluster/environment/bucket dimensions. Adding a 12-bucket histogram makes the footprint much larger.

### Exercise 13 — Sensitive resource attributes

Should `user.id`, `trace_id`, or URL paths containing `order_id` be placed into metric labels to query per request?

**Answer:** **no**. It causes high cardinality, privacy risks, and TSDB/query pressure; use tracing/logs/exemplars and keep `http.route` templated.

### Exercise 14 — PRW endpoint on Prometheus

The Collector Remote Write exporter wants to send to a Prometheus server in the lab. Which endpoint and startup flag?

**Answer:** `http://remote-receiver:9090/api/v1/write` in Compose, with the server enabling `--web.enable-remote-write-receiver`.

### Exercise 15 — Native OTLP endpoint on Prometheus

Without Remote Write, at what path can Prometheus receive OTLP/HTTP metrics once the right flag is enabled?

**Answer:** `/api/v1/otlp/v1/metrics` with `--web.enable-otlp-receiver`. That is a **different protocol** from `/api/v1/write`.

### Exercise 16 — Wrong queue config

An old example sets `sending_queue.storage=file_storage` in the `prometheus_remote_write` exporter and errors with unknown config key. What should you do?

**Answer:** check **`remote_write_queue`** and `wal` per the exact component/version; exporterhelper `sending_queue` as used in OTLP exporters **does not apply directly** to the current PRW exporter.

### Exercise 17 — Queues are not infinite storage

Collector enables `remote_write_queue.enabled=true`. Does that guarantee zero sample loss if the container is deleted and the receiver is down for days?

**Answer:** **no**. In-memory queues are lost on restart; WAL/file storage where supported is still bounded by disk/retention/retry limits. Design and test RPO/recovery.

### Exercise 18 — Two independent TSDBs

In the lab, where does series `lab_otel_orders_total` live? Where does `lab_source_requests_total` live?

**Answer:** `lab_otel_orders_total` is in **Prometheus pull :9090** via Collector exposition; `lab_source_requests_total` is in **remote receiver :9091** via the PRW path.

### Exercise 19 — When is `up=1` not enough?

`up{job="otel-exposition"}==1` but the orders Counter stops updating. Can you be sure the application is healthy?

**Answer:** **no**. It only confirms the Collector HTTP exporter endpoint is reachable; the OTLP sender/translator may be failing or the metric may remain cached until `metric_expiration`. Check metric presence/freshness/source heartbeat.

### Exercise 20 — Rate in the lab

An OTLP Sum increments by 5 events every 5s and Prometheus scrapes steadily. Once enough samples arrive, roughly what is `rate(lab_otel_orders_total[1m])`?

**Answer:** roughly **1 order/s**, subject to batching, scrape timing, extrapolation, and missing points.

### Exercise 21 — Gauge from legacy exporter

The demo app's `lab_source_queue_depth` equals 4. Should you use `rate(lab_source_queue_depth[5m])` to find the number of queued jobs?

**Answer:** **no**. This is a Gauge showing queued jobs at sample time; query raw or aggregate with `sum`/`max` per semantics. `rate` is for Counters, not instantaneous Gauges.

### Exercise 22 — Collector stops while app stays alive

In the lab, `docker compose stop collector`. What will Prometheus pull `up{job="otel-exposition"}` reflect after a failed scrape?

**Answer:** typically becomes **0** while the target stays in config and the HTTP scrape fails. The Remote Write receiver receives no new metrics from the Collector. The app's legacy exporter may still run, though the Collector is no longer scraping it.

### Exercise 23 — Remote Write receiver down

When `remote-receiver` is stopped, can Prometheus pull still query `lab_otel_orders_total`?

**Answer:** **yes, likely**, because it is an **independent pipeline** OTLP→exposition→Prometheus pull, provided the app/Collector/pull stay healthy. Do not assume one backend outage takes down every metrics path.

### Exercise 24 — Retries and HTTP status

Collector PRW hits HTTP 401 continuously. Will increasing `queue_size` fix it?

**Answer:** **no**. Fix authorization/secrets/tenant gateway rather than enlarging the buffer. A larger queue can delay detection of data loss or consume extra resources.

### Exercise 25 — Out-of-order

Two Collector replicas simultaneously push samples for the same metric/labels to a Prometheus receiver with unstable timestamp ordering. What is the risk?

**Answer:** the receiver may reject **out-of-order** or duplicate-timestamp samples; establish series ownership/sharding/HA design and check backend OOO window and protocol support.

### Exercise 26 — Histogram p95

After translation you have `http_server_duration_seconds_bucket`. Write a service-wide p95 query.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Keep `le` and ensure bucket boundaries/units match, rather than averaging per-instance percentiles.

### Exercise 27 — Capacity

A Collector receives 3,000 scraped series every 15s and 2,000 OTel series updating every 10s. Rough total points/s?

**Answer:** `3000/15+2000/10=200+200=400 points/s` before histograms, auxiliary metrics, fan-out, and churn.

### Exercise 28 — Backlog drain

Collector ingests 500 points/s, backend is down 20 minutes then accepts 800 points/s. Ideal backlog and drain time?

**Answer:** backlog ≈`500×1200=600,000 points`; net drain capacity `800−500=300 points/s`; ideal drain time `600,000/300=2,000s≈33.3 minutes`, excluding retries/queue/drops.

### Exercise 29 — K8s gateway replicas

Three Collector gateway Pods receive randomly load-balanced OTLP and each exposes `/metrics`. Prometheus scrapes only the Service VIP hitting one Pod. Are all metrics guaranteed?

**Answer:** **no**. Each Pod may only hold a subset of current series; you need per-source affinity, sharding, per-Pod scraping with proper identity/dedup, or a push backend architecture.

### Exercise 30 — Deciding from operational requirements

A branch site only has outbound WAN access, needs 90-day central retention, and needs local critical alerts when WAN drops. Can a single Collector `prometheus` exporter satisfy this?

**Answer:** **no**. The Prometheus exporter is a pull endpoint requiring central reachability and does not run local PromQL/rules. You need a local Prometheus/ruler for critical alerts and an outbound remote-write/OTLP path with specifically engineered retention/buffering/backend HA, or an equivalent tested architecture.

## 39. Checklist for deploying Collector with Prometheus

### A. Right architectural decisions

- [ ] Identified whether sources are OpenTelemetry SDK/OTLP or Prometheus `/metrics` exporters.
- [ ] Distinguished `otlp receiver`, `prometheus receiver`, `prometheus exporter`, `prometheus_remote_write exporter`, and `otlphttp exporter`.
- [ ] Selected **pull `/metrics`**, **Remote Write push**, or **OTLP push** based on reachability, backend/protocol support, and failure requirements.
- [ ] Did not treat the Collector as a full Prometheus TSDB or assume it runs PromQL/recording/alerting rules.
- [ ] Established one authoritative ingest path per logical metric stream, avoiding writing duplicate samples to one TSDB without a dedup contract.
- [ ] If fanning out to two backends, documented failure/consistency behavior and cost per destination.
- [ ] Defined scrape ownership, source routing, and HA when multiple Collector replicas exist.
- [ ] Addressed local critical alerts / offline WAN needs with an appropriate Prometheus/ruler, not confused with the Collector.

### B. Config and protocol

- [ ] Collector distribution/image version pinned, containing all required components.
- [ ] Every receiver/processor/exporter is referenced in the right `service.pipelines.metrics`.
- [ ] OTLP/HTTP uses `/v1/metrics` with proper Content-Type; OTLP/gRPC uses its separate transport/channel.
- [ ] Collector `prometheus` exporter exposes `/metrics` on an open port; Prometheus has a matching scrape job.
- [ ] Collector `prometheus` receiver scrapes the right exporters, target labels, and relabeling contract.
- [ ] PRW exporter uses component name/`http.endpoint`/`remote_write_queue` matching the version.
- [ ] Did not place exporterhelper `sending_queue` into the PRW exporter if unsupported by version.
- [ ] PRW backend receiver enables the actual endpoint/protocol; Prometheus server has `--web.enable-remote-write-receiver` if used.
- [ ] If using native OTLP ingestion into Prometheus, enabled `--web.enable-otlp-receiver` and used `/api/v1/otlp/v1/metrics`.
- [ ] Did not mix `/metrics` text, OTLP JSON/protobuf, and Remote Write protobuf/Snappy into the same POST format.
- [ ] `collector validate`, Prometheus `promtool check config`, and runtime logs show no errors.

### C. Metric data model and labels

- [ ] Measured metric names before/after `translation_strategy`; `_total` suffixes and units do not break dashboards/rules.
- [ ] Monotonic Sum Counters have **CUMULATIVE** temporality or valid conversion; raw DELTA is not used as a Counter.
- [ ] Stateful Delta→Cumulative processing has ownership/state affinity and a restart/rebalance plan.
- [ ] Counters are not aggregated before `rate` when instances reset independently.
- [ ] Gauges are not interpreted as Counters; Histogram buckets/units match `histogram_quantile`.
- [ ] Native histogram/exemplar support tested for the exact Collector/Prometheus/backend versions.
- [ ] Resource attrs promoted to metric labels **selectively**, with `target_info` and join keys understood.
- [ ] `user.id`, `trace_id`, dynamic URLs, or churning Pod UIDs are not put as labels on every sample.
- [ ] `service,environment,cluster,instance,replica` identity is consistent across exporter, Collector, and backend.
- [ ] Checked no-data/staleness/metric_expiration behavior; missing series are not treated as zero.

### D. Reliability and performance

- [ ] Collector memory limiter, batch config, and queue capacity are sized from real workloads.
- [ ] Checked PRW `num_consumers`/`max_batch_request_parallelism` and backend out-of-order tolerance.
- [ ] Retry/backoff tuned for 429/5xx/timeouts; root causes of non-retryable 4xx are addressed.
- [ ] If persistence across restarts is needed, persistent queue/WAL **actually supported by the exporter** and proper volumes are used.
- [ ] In-memory queues and metric exposition caches are not treated as long-term retention.
- [ ] Calculated incoming points/s, outage window, and drain capacity after receiver recovery.
- [ ] Alerts configured for Queue full, send failures, translation errors, missing sources, and end-to-end freshness.
- [ ] Per-source cardinality limits, OTLP ingest quotas, scrape sample limits, and memory pressure protections in place.
- [ ] Collector internal telemetry exposed/exported via an appropriate path that does not depend entirely on the failing backend.
- [ ] `metric_expiration`/sample timestamps configured so they do not mask stale data.

### E. Security and network segmentation

- [ ] OTLP ingress, Prometheus exposition, and outbound Remote Write/OTLP have appropriate network policies.
- [ ] Public ingress is protected by TLS/mTLS/auth gateway, not leaving ports 4318/8889 open by default.
- [ ] Secrets fetched from workload identity/secret manager/restricted files, never committed as plaintext tokens.
- [ ] Tenant routing is authenticated; unauthenticated client-supplied tenant headers are not trusted.
- [ ] Sensitive metadata/PII is excluded from labels and debug logs.
- [ ] Collector self-telemetry/pprof/zpages endpoints are kept private.
- [ ] If using queue/WAL storage, data-at-rest policies, disk permissions, and cleanup lifecycles are clear.
- [ ] When using Kubernetes Operator, RBAC/ServiceMonitor/PodMonitor/service selectors align and CRD version is verified.

### F. Lab and final evidence

- [ ] `docker compose config` PASS, Collector starts with a valid config.
- [ ] Prometheus pull at `127.0.0.1:9090` shows `up{job="otel-exposition"}=1`.
- [ ] `curl http://127.0.0.1:8889/metrics` contains translated OTLP-origin metrics.
- [ ] Querying `lab_otel_orders_total` on pull server returns data; `rate` nears 1/s once enough samples exist.
- [ ] Querying `lab_otel_temperature_celsius` returns the fluctuating Gauge.
- [ ] Demo app `/metrics` exposes `lab_source_requests_total` and `lab_source_queue_depth`.
- [ ] Remote receiver at `127.0.0.1:9091` receives PRW-origin metrics **without directly scraping demo-app**.
- [ ] Querying `lab_source_requests_total` returns data with `rate` near 3/s; Queue Gauge equals 4.
- [ ] OTLP-origin metrics do not appear in remote receiver, and PRW-origin metrics do not appear in pull TSDB, per the isolated design.
- [ ] Stopping Collector causes the pull target to fail, matching pull reachability semantics.
- [ ] Stopping remote receiver in the lab does not immediately break the OTLP exposition pipeline; backlog/retries are observed.
- [ ] Upon recovery, verified **actual data in TSDB** and timestamps, not just `/-/ready` or container status.
- [ ] Do not claim the lab tested exactly-once, HA, long-term retention, or persistent queues unless separately designed and tested.
- [ ] Documented impacts of version upgrades or metric name/label changes, along with a rollback plan.

## 40. References, stopping the lab, and conclusion

### Official Collector documentation

- **OpenTelemetry Collector: receivers/processors/exporters/pipelines structure:** https://opentelemetry.io/docs/collector/
- **Collector configuration, pipelines, and exporters:** https://opentelemetry.io/docs/collector/configuration/
- **Resiliency: sending queues, retry, file storage:** https://opentelemetry.io/docs/collector/resiliency/
- **Collector internal telemetry:** https://opentelemetry.io/docs/collector/internal-telemetry/
- **Collector Contrib Prometheus exporter: endpoint, translation strategy, target_info, expiration, native histogram:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusexporter
- **Collector Contrib Prometheus receiver: scrape configuration, relabeling, receiver semantics:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/prometheusreceiver
- **Collector Contrib Remote Write exporter: http.endpoint, remote_write_queue, WAL, protobuf messages, temporality limits:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusremotewriteexporter
- **Collector OTLP receiver:** https://github.com/open-telemetry/opentelemetry-collector/tree/main/receiver/otlpreceiver
- **Collector OTLP HTTP exporter:** https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/otlphttpexporter
- **Collector Delta→Cumulative processor:** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/deltatocumulativeprocessor
- **Collector transform processor (OTTL):** https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor

### OpenTelemetry metrics and OTLP protocol documentation

- **OpenTelemetry Metrics data model/temporality:** https://opentelemetry.io/docs/specs/otel/metrics/data-model/
- **OTLP exporter and protocol transport:** https://opentelemetry.io/docs/specs/otlp/
- **OTLP HTTP protocol/mapping:** https://opentelemetry.io/docs/specs/otlp/#otlphttp
- **OpenTelemetry ↔ Prometheus compatibility:** https://opentelemetry.io/docs/compatibility/prometheus/
- **OpenTelemetry instrumentation semantic conventions:** https://opentelemetry.io/docs/specs/semconv/

### Prometheus and receiver documentation

- **Using Prometheus as your OpenTelemetry backend — OTLP receiver and resource promotion:** https://prometheus.io/docs/guides/opentelemetry/
- **Prometheus Configuration — scrape, labels, remote write, OTLP, and storage:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Query API:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL functions (`rate`, `timestamp`, `histogram_quantile`):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus data model:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus Remote Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus remote write tuning:** https://prometheus.io/docs/practices/remote_write/

### References requiring per-release verification

**Component names, YAML settings, exporter queue semantics, and metric naming change across versions.** For example:

- Collector Contrib currently describes `prometheus_remote_write` with `http.endpoint`, `remote_write_queue`, and `wal`; older examples may use `prometheusremotewrite` + top-level `endpoint`.
- The `prometheus` exporter has `translation_strategy`, `metric_expiration`, and `target_info`/resource label policies varying by release.
- Collector self-telemetry has changed metric names, suffixes, and endpoint configuration.
- Prometheus native OTLP receiver, native histograms, and Remote Write 2.0 all have different version/feature compatibility.

For a lab not yet run directly on the learner's machine, **do not mark runtime PASS solely from reading code**. In real environments, pin the exact image digest, run `collector validate`/`promtool`, and execute all GET/POST/PromQL tests, recording exact results/versions/errors.

### Stopping the lab and retaining data

From the `otel-collector-prometheus-lab` directory:

```bash
docker compose down
```

This command stops/removes containers and networks belonging to the Compose project while **preserving the two TSDB Docker named volumes by default**. To re-learn from a clean state, use a new Compose project or clean up **only the demo volumes whose ownership you have verified**. Never run `docker compose down --volumes` or delete TSDB/WAL/buckets in production or an unfamiliar workspace.

### Final cheat sheet

| Question | Answer |
| --- | --- |
| What does the Collector `prometheus` exporter do? | **Exposes `/metrics` for Prometheus to pull** |
| What does the Collector `prometheus` receiver do? | **Scrapes exporters** into the Collector pipeline |
| What does the Collector `prometheus_remote_write` exporter do? | **Pushes Remote Write** to a receiving backend |
| What does the Collector `otlphttp` exporter do? | **Pushes OTLP/HTTP**, not Remote Write |
| OTLP/HTTP convention port? | 4318, path `/v1/metrics` |
| Lab Prometheus exposition port? | `collector:8889/metrics` |
| Prometheus remote-write receiver path? | `/api/v1/write`, requires corresponding server flag |
| Prometheus OTLP HTTP receiver path? | `/api/v1/otlp/v1/metrics`, requires corresponding server flag |
| Does the Collector provide PromQL/TSDB historical querying? | **No**, not like a full Prometheus server |
| Do Resource attributes automatically become all metric labels? | **No**, check `target_info`/translation/promotion |
| Can a Delta monotonic Sum be emitted directly as a Counter? | **No**, requires proper temporality handling |
| Current PRW exporter queue config? | **`remote_write_queue`**, do not confuse with `sending_queue` |
| Do multiple Collector replicas exposing the same metrics auto-aggregate? | **No**, requires source affinity/sharding/dedup |
| Does `up=1` of the Collector endpoint prove the app is healthy? | **No**, check metric freshness |
| Does a down backend get buffered infinitely? | **No**, queue/WAL/retries have limits |
| Where do rules and the Grafana Query API live? | Prometheus server/backend query/ruler |

**Conclusion:** The **OpenTelemetry Collector** is a **telemetry ingestion, conversion, filtering, and forwarding layer**, not a comprehensive replacement for Prometheus TSDB. When the goal is **Prometheus pull**, configure **`otlp` receiver → `prometheus` exporter** to expose `/metrics` for Prometheus to scrape. When the Collector must send **outbound to a backend**, configure **`prometheus` receiver or `otlp` receiver → `prometheus_remote_write` exporter** to push Remote Write; or use **`otlphttp` exporter** when the backend natively accepts OTLP. Choosing the right path is not enough if metrics have wrong **temporality, naming, resource labels, histogram semantics, source identity**, or are lost to queue/retry limits. A well-operated architecture must monitor **source → Collector receiver → processors → exporter → receiver/Prometheus TSDB → PromQL/rules**, prove both data freshness and missing data, control cardinality/HA dedup, secure endpoints, and maintain clear recovery procedures when any link disconnects.
