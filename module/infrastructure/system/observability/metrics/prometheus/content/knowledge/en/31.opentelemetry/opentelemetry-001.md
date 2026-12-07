# Boundaries between Prometheus collection and the OpenTelemetry metrics flow

A Java application originally exposed `/actuator/prometheus` for Prometheus to scrape. After the development team enabled the OpenTelemetry SDK and sent OTLP metrics through the Collector, the Grafana dashboard showed **double** the HTTP traffic, some metrics changed names, and the `up == 0` alert did not fire when the OTLP path was disconnected. The operations team asked: “Has OpenTelemetry replaced Prometheus?”, “Can we configure Prometheus to scrape the Collector as before?”, “Why do Counter and Histogram have different values?”

The answer is **you must separate three scopes**: **instrumentation/metric semantics**, **transport/collection**, and **storage–querying–alerting**. Prometheus typically **pulls** metrics from the `/metrics` exposition endpoint on a `scrape_configs` schedule; the OpenTelemetry SDK typically **exports/pushes** metric points via OTLP to the OpenTelemetry Collector, which then processes/forwards them. However, these are not two mutually exclusive systems: the Collector has a **Prometheus receiver** to scrape, a **Prometheus exporter** to expose `/metrics`, and a **Prometheus Remote Write exporter** to push to a compatible backend, while modern Prometheus versions support an **OTLP HTTP receiver** to ingest metric points. Which path to choose depends on the source, data semantics, and operational goals, not just the URL suffix.

This lesson belongs to the **OpenTelemetry** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from the time-series collection model, scrape/discovery/relabeling to PromQL, rules, TSDB, Grafana, performance optimization, and cardinality. The lesson focuses on the **boundary between the Prometheus pull model and the OpenTelemetry metric pipeline**, while clearly showing how they connect, how to preserve semantics, and how to verify that data has taken the right path.

**Overarching principle:** **OTLP is not Prometheus text exposition**, `/api/v1/otlp/v1/metrics` is not `/metrics`, and **Prometheus Remote Write** is a different protocol from OTLP. A properly functioning pipeline requires verifying the **source, protocol, metric type, temporality, identity/labels, transport status, and query endpoint**.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **Prometheus scrape**, **OpenTelemetry SDK → Collector OTLP**, **Remote Write**, and **federation** at the role and protocol level.
2. Read a data flow diagram to identify who **pulls**, who **pushes**, where data travels, and **where PromQL runs**.
3. Choose the right Collector component: `prometheus` receiver, `otlp` receiver, `prometheus` exporter, `otlphttp`/`otlp` exporter, and `prometheus_remote_write` exporter according to your installed distribution.
4. Understand the boundary between **OTel Resource**, metric point attributes, and Prometheus **labels/series identity**.
5. Recognize differences between `Counter` and OTLP `Sum (monotonic/cumulative or delta)`, Gauge, and Histogram.
6. Explain why **delta → cumulative** must maintain state or use a receiver/processor with the corresponding capability.
7. Configure an **OTLP→Collector→Prometheus scrape** pipeline, a **Prometheus scrape→Collector→OTLP backend** pipeline, and a **direct OTLP into Prometheus receiver** path.
8. Recognize how `OTEL_EXPORTER_OTLP_ENDPOINT` differs from `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` in **how HTTP paths are appended**.
9. Measure the accuracy of `rate`, error ratio, histogram quantile, `job/instance` labels, and duplicate data from two ingestion paths.
10. Write a verification runbook from instrumentation to TSDB/query/alerting, without treating HTTP 200 or Pod Ready as sufficient evidence.

## 2. Four layers to separate when saying “metric pipeline”

```mermaid
flowchart LR
    I["Instrumentation: Prom client / OTel SDK"] --> E["Exposure / Export: /metrics or OTLP"]
    E --> C["Collection: Prom scrape or OTel Collector"]
    C --> S["Storage / Query: Prometheus TSDB or backend"]
    S --> V["PromQL / Grafana / Rules / Alerting"]
```

| Layer | Prometheus-centric | OpenTelemetry-centric |
|---|---|---|
| Instrumentation | Client library creates Counter, Gauge, Histogram | OTel API/SDK, instruments, aggregation, attributes |
| Exposition/transport | `/metrics` text/OpenMetrics/protobuf for scrape | OTLP/gRPC or OTLP/HTTP protobuf/JSON |
| Collection | Prometheus Server/Agent scrapes per `scrape_configs` | Collector receivers `otlp` or `prometheus`, processors, exporters |
| Storage/query | Local Prometheus TSDB, remote storage | OTel **does not provide by default** a TSDB/PromQL backend |
| Querying/alerts | PromQL/recording/alerting rules | Compatible backend determines API/query/rules |

**Key point to remember:** **OpenTelemetry is a set of APIs/SDKs, data models, protocols, and telemetry processing components**, not a built-in “OpenTelemetry database” for Grafana to query. Conversely, Prometheus can also **receive** OTLP directly if the appropriate receiver is enabled, rather than being limited to scraping.

### 2.1. Traditional Prometheus pull diagram

```mermaid
flowchart LR
    PROM["Prometheus Server"] -->|GET /metrics every 15s| APP["Application / exporter: /metrics"]
    APP -->|HTTP exposition response| PROM
    PROM --> TSDB["Local TSDB"]
    TSDB --> PROMQL["PromQL, recording/alerting rules"]
    PROMQL --> G["Grafana/Alertmanager"]
```

Prometheus actively **discovers targets** and issues HTTP GET requests to each `/metrics` endpoint per `scrape_interval`. A failing target typically has `up=0` **generated by Prometheus during scraping**, not emitted by the exporter. Prometheus retains labels such as `job,instance` after relabeling, and TSDB manages its own WAL/Head/blocks.

### 2.2. Typical OTel OTLP push diagram

```mermaid
flowchart LR
    SDK["Application + OTel SDK/MeterProvider"] -->|OTLP gRPC/HTTP push| COL["OTel Collector: otlp receiver"]
    COL --> PROC["Processors: memory, batch, filter"]
    PROC -->|OTLP or Remote Write| BACK["Prometheus / metrics backend"]
    BACK --> Q["PromQL or backend query API"]
```

The SDK uses a MetricReader/exporter to emit datapoints per `OTEL_METRIC_EXPORT_INTERVAL`. The Collector receives via `receivers`, transforms/limits via `processors`, and sends from `exporters` in `service.pipelines.metrics`. **The Collector does not evaluate PromQL rules on its own**, nor does it store a long-term TSDB by default.

### 2.3. Do not confuse OTLP push with Pushgateway

Prometheus Pushgateway is intended for short-lived batch jobs with specific constraints: jobs push metrics to Pushgateway, and then **Prometheus still scrapes Pushgateway**. It **is not an OTLP receiver**, does not replace the OTel Collector or a Remote-Write receiver, and carries stale metrics risks if lifecycle is not managed. A successful HTTP POST to Pushgateway says nothing about OTLP compatibility.

## 3. Protocol table: who calls whom, on which endpoint?

| Flow | Initiator | Protocol/payload | Typical destination | Notes |
|---|---|---|---|---|
| Prometheus scrape | Prometheus/Collector Prometheus receiver | GET exposition format | `http://app:8080/metrics` | Pull, target discovery, generated `up` |
| OTLP/HTTP metrics | OTel SDK/Collector exporter | POST OTLP protobuf/JSON | `http://collector:4318/v1/metrics` | Push, metric points + Resource/Scope |
| OTLP/gRPC metrics | OTel SDK/Collector exporter | gRPC OTLP MetricsService | `collector:4317` | Push over gRPC, **no /v1/metrics path** |
| Prometheus OTLP receiver | OTel SDK/Collector exporter | POST OTLP/HTTP | `http://prometheus:9090/api/v1/otlp/v1/metrics` | Requires `--web.enable-otlp-receiver` |
| Prometheus Remote Write | Prometheus/Collector Remote Write exporter | POST PRW protobuf/Snappy | `https://receiver/api/v1/write` or vendor path | **Not OTLP** |
| Federation | Upstream Prometheus | GET exposition via `/federate` and `match[]` | `http://leaf:9090/federate` | Pull snapshot from another Prometheus |
| Prometheus query | Grafana/client | GET/POST Prometheus HTTP API | `/api/v1/query` and `query_range` | **Querying**, not ingest |

**Do not infer protocol from port number.** 4317/4318 are common conventions for OTLP receivers, 9090 is typically Prometheus HTTP web, 8889 is commonly used for the Collector Prometheus exporter; **ports can be changed** via config. Always check `scheme`, path, HTTP method, content type, and the actual listener.

### 3.1. An application can have two metric paths

A Java service uses Micrometer to expose `/actuator/prometheus` and simultaneously enables OTel SDK metrics export. When both paths are ingested into the same backend, **events/metrics can be duplicated** if instrumentation measures the same HTTP requests. If metric names differ due to translation, duplicates can be hard to spot; it does not mean there are two real sources of traffic.

**Transition rule:** choose one canonical path per metric stream/scope, document the source, unit, labels, and how Counters/Histograms are created; verify dashboards/rules before turning off the old path.

## 4. Starting point: metrics are created differently

Prometheus instrumentation usually provides the metric family directly:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",code="200"} 1234
http_requests_total{service="checkout",code="500"} 7
```

OpenTelemetry code instrumentation creates instruments (illustrative names):

```text
MeterProvider
  └── Meter("checkout.http")
        ├── Counter("http.server.request.count", unit="{request}")
        ├── Histogram("http.server.request.duration", unit="s")
        └── ObservableGauge("app.queue.depth", unit="{item}")
```

The SDK combines instruments, **Views/aggregation**, Resource, and datapoint attributes to produce **OTLP Metrics**. It does not necessarily print `http_requests_total` on `/metrics` by itself. If using a Prometheus exporter, the translation layer may convert dots, add type/unit suffixes, and produce metric families in the target format.

### 4.1. Instrument type is not metric name

An OTel `Counter` is an API instrument for increments, but OTLP transmits it as a **Sum with `is_monotonic=true` and aggregation temporality**. Mapping to a Prometheus Counter when appropriate may append `_total` and a unit suffix. Therefore:

- The metric name in the SDK might be `http.server.request.count`.
- The metric in Prometheus after translation might use underscores and suffixes per the translator.
- The exact name **must be verified in the backend**, not guessed by manually appending `_total`.

### 4.2. Metric semantics matter more than having the same name

If a legacy system defines `http_requests_total` as a cumulative Counter, while a new system produces a **delta** Sum per 15s interval, **the two values cannot be combined** simply because their names were normalized to match. You must convert temporality appropriately or use a backend that understands delta, otherwise `rate`/alerts will be wrong.

## 5. Pull and push: who knows when a target fails?

Prometheus scraping creates **a periodic observation point for each target**. If a scrape fails:

```promql
up{job="checkout",instance="checkout-1:8080"}
```

is typically `0` in Prometheus TSDB while the target remains in the scrape pool. When the target disappears from discovery, the `up` series may go stale/disappear; it does not always have a value of 0.

On a **pure OTLP push** flow:

- There is no Prometheus scrape target for each SDK exporter.
- Prometheus **does not automatically create an `up{job="otlp-app"}` for each OTLP app**.
- An application can stop exporting while the Collector remains Healthy and the receiver remains HTTP Ready.
- Missing data must be detected via **heartbeat/expected inventory, last-seen timestamp, or telemetry pipeline metrics**.

**Do not port `up == 0` alerts to an OTLP push system assuming they retain their original meaning.** They can monitor the **Collector `/metrics`** or a proxy, not the health of SDK applications directly.

### 5.1. Boundary between target labels and Resource identity

Prometheus attaches `job`/`instance` via scrape configuration and target relabeling. OTLP Resource has `service.name`, `service.namespace`, `service.instance.id`, `k8s.pod.name`, `deployment.environment.name`, etc. Resource attributes **do not automatically become labels on every Prometheus series**. Mapping depends on the receiver/exporter and attribute promotion configuration.

This is a primary cause of empty dashboards after migration: a `sum by(service)` query finds no `service` label, even though the SDK has `service.name`.

## 6. Collector: receiver, processor, and exporter are three distinct roles

```yaml
# Conceptual diagram: not a full deployment pipeline.
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch: {}

exporters:
  debug: {}

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Keys under `receivers`/`processors`/`exporters` only define components; a component **only runs** when referenced in `service.pipelines.metrics`. Traces and logs pipelines are **separate signal pipelines** and do not automatically enter Prometheus metrics TSDB.

### 6.1. Responsibility boundary

| Component | What it does | What it does not do by itself |
|---|---|---|
| OTel SDK | Accepts measurements and exports metric points | Provide a PromQL query server by default |
| Collector `otlp` receiver | Receives OTLP/gRPC and/or OTLP/HTTP | Scrape every Prometheus exporter |
| Collector `prometheus` receiver | Scrapes Prometheus exposition endpoints | Evaluate Prometheus recording/alerting rules |
| Collector processors | Transform/filter/batch/memory limiting | Rescue dropped data or invalid temporality |
| Collector `prometheus` exporter | Exposes `/metrics` endpoint for Prometheus scrape | Store TSDB/PromQL itself |
| Collector `otlphttp` exporter | Sends OTLP/HTTP to a supported destination | Send Prometheus Remote Write |
| Collector `prometheus_remote_write` exporter | Converts OTel metrics to PRW | Support every delta stream without conversion |
| Prometheus OTLP receiver | Receives OTLP/HTTP metrics into TSDB | Receive OTLP/gRPC or logs/traces on the same endpoint |

**Component availability depends on the distribution/Collector version.** `core`, `contrib`, or custom Collector images have different component lists; run `otelcol components`/`otelcol validate` for your specific build if supported, rather than assuming a YAML key is accepted in every image.

## 7. Three common connection patterns and observation stops

**Pattern A — keep Prometheus pull at the destination**

```text
OTel SDK → OTLP → Collector otlp receiver
       → Collector prometheus exporter :8889/metrics
       ← Prometheus GET /metrics every 15s → local TSDB → PromQL
```

**Benefit:** Prometheus still has a scrape target to observe `up` of the Collector endpoint. **Limitation:** `up=1` of the Collector endpoint **does not prove** the origin SDK is still sending fresh points; the exporter may return 200 with stale/minimal data or without application metrics.

**Pattern B — bring Prometheus pull sources into the OTel pipeline**

```text
Application /metrics ← Collector prometheus receiver (scrape)
       → Collector processors → OTLP exporter → telemetry backend
```

**Benefit:** leverages existing exporters and Collector processing/extensibility. **Limitation:** this is not a full Prometheus Server: Collector Prometheus receiver **does not support `rule_files`, `alerting`, `remote_read`, or `remote_write` inside its scrape config**; it does not replace local rules/TSDB/PromQL on its own.

**Pattern C — OTLP push into the Prometheus receiver**

```text
OTel SDK → OTLP/HTTP POST
       → Prometheus --web.enable-otlp-receiver
       → /api/v1/otlp/v1/metrics → local TSDB → PromQL
```

**Benefit:** no need to convert to `/metrics` exposition before ingest. **Limitation:** securing the ingest endpoint, managing ordering/temporality, and redesigning absence monitoring because there is no `up` per OTLP sender.

## 8. Choosing a flow based on system requirements, not tool hype

| Requirement | Preferred option to evaluate | Trade-off |
|---|---|---|
| Already have `/metrics` exporters, Prometheus recording/alerting rules | Keep Prometheus scrape | Simple, target-based; retains pull model |
| Want traces/logs/metrics from OTel SDK in one place | SDK → Collector OTLP → backend | Need to operate Collector and account for each signal separately |
| Want to scrape legacy exporters then export OTLP | Collector Prometheus receiver → OTLP exporter | No rule engine/TSDB Server in Collector |
| Want to keep Grafana Prometheus datasource and scrape Collector | OTel SDK → Collector Prometheus exporter → Prometheus scrape | Must handle resource mapping, TTL/missing data |
| Want local Prometheus to receive OTLP directly | Prometheus OTLP HTTP receiver | Receiver must be enabled and secured; handle push temporality/ordering |
| Backend only accepts PRW | Collector Prometheus Remote Write exporter | Requires cumulative conversion and receiver/PRW compatibility |
| Need long-term/cross-cluster storage | Backend matching retention/HA/query needs, OTLP/PRW as supported | Adding Collector does not automatically provide a distributed TSDB |

**No single path is ideal for every use case.** Within an organization, legacy exporters may continue to be scraped while new apps use the OTel SDK, but you must **establish one authoritative ingestion path per logical metric stream** to avoid duplication.

## 9. Lab pattern A — OTel SDK → Collector → Prometheus scrape

**Goal:** application sends OTLP/HTTP into Collector; Collector re-exposes metrics in Prometheus exposition format at `:8889/metrics`; Prometheus Server scrapes this endpoint.

### 9.1. Lab Collector configuration

```yaml
# otel-collector-a.yaml — illustrative config for a distribution with otlp, batch, prometheus.
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

exporters:
  prometheus:
    endpoint: 127.0.0.1:8889

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

The example uses **loopback on the same lab host**. With separate containers/Pods, `127.0.0.1` in the application will not point to a Collector in another Pod; configure service DNS and appropriate bind addresses with TLS/auth/NetworkPolicy. If using `otelcol-contrib` or a custom distribution, verify that the `prometheus` exporter component exists in the binary.

### 9.2. OTel SDK application sending to Collector

```bash
# Use an application integrated with the OTel SDK metrics exporter.
export OTEL_SERVICE_NAME=checkout
export OTEL_RESOURCE_ATTRIBUTES='service.namespace=commerce,service.instance.id=checkout-lab-1'
export OTEL_METRICS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:4318/v1/metrics
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

**15,000 is in milliseconds**, meaning an export cycle begins every 15s—not Prometheus `scrape_interval`. SDKs typically default to 60s per the corresponding spec/implementation; changing the interval affects network frequency and CPU. Some SDKs/autoconfiguration frameworks require in-code configuration or use distinct variable names; check the specific implementation.

### 9.3. Prometheus scraping Collector exposition

```yaml
# prometheus.yml — excerpt for the lab Prometheus Server.
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: otel-collector-prometheus-exporter
    static_configs:
      - targets: [127.0.0.1:8889]
```

### 9.4. Three-hop verification

1. Is the application generating new metrics via the OTel SDK (controlled debug exporter/logs)?
2. Do Collector logs show received OTLP data or transform/export errors?
3. Does `GET http://127.0.0.1:8889/metrics` contain application metrics translated to Prometheus?
4. Does Prometheus have `up{job="otel-collector-prometheus-exporter"}=1`?
5. Does querying the **actual metric name** in Prometheus show new samples per export cycle?

```bash
curl -sS http://127.0.0.1:8889/metrics
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="otel-collector-prometheus-exporter"}'
```

**Pitfall:** `up=1` only confirms Prometheus successfully scraped the **Collector exporter**. If the SDK sends no data for 10 minutes, the Collector exporter may still return HTTP 200. You also need **last-sample freshness/heartbeat** for the application.

### 9.5. Loss/retry boundaries of this model

If SDK export encounters an error, data may be lost depending on the SDK queue/retry/lifecycle. If the Collector restarts, exposition state may be lost/rebuilt depending on configuration. If the Prometheus scrape interval does not align with the export interval, you may see **repeated values** or missed points between two scrapes. Do not treat the Collector `prometheus` exporter as a TSDB with historical replay.

## 10. Lab pattern B — Collector scrapes `/metrics` then sends OTLP

**Goal:** keep legacy Prometheus exporters while bringing metrics into the OTel pipeline to filter/forward to an OTLP backend.

### 10.1. Collector configuration

```yaml
# otel-collector-b.yaml — depends on distribution having prometheus receiver + otlphttp exporter.
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: node-exporter
          scrape_interval: 15s
          static_configs:
            - targets: [127.0.0.1:9100]

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:
    timeout: 5s

exporters:
  otlphttp:
    endpoint: http://127.0.0.1:4318

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [memory_limiter, batch]
      exporters: [otlphttp]
```

The `otlphttp` exporter in this config sends to an **OTLP receiver** and uses the signal-specific path according to the Collector exporter's own configuration. `endpoint` is an example OTLP HTTP base URL; **do not send this payload to `/metrics` or `/api/v1/write`**. All targets and backends in this sample use loopback **on the same lab host**; replace with appropriate DNS when running distributed.

### 10.2. Why the Collector Prometheus receiver is not a Server

It supports Prometheus-like scrape configuration, but **does not** provide Prometheus Server features:

```yaml
# These sections MUST NOT be placed inside Collector prometheus receiver scrape config.
rule_files:
  - /etc/prometheus/rules.yml

remote_write: []
remote_read: []
alerting:
  alertmanagers: []
```

This is an **anti-example**. The Collector Prometheus receiver is not a rule evaluator and has no local Prometheus TSDB/query engine. Keep recording/alerting rules in a backend with a corresponding PromQL/rule engine.

### 10.3. Risk when scaling multiple Collector replicas

The Prometheus receiver is **stateful** and scrapes on a schedule. If you run **3 Collector replicas with the same `scrape_configs`**, each target may be scraped **3 times**, wasting exporter resources and causing the backend to receive duplicate points/label collisions.

Solutions depending on architecture:

- True **target sharding**: each Collector receives a distinct set of targets.
- OpenTelemetry Operator **Target Allocator** in Kubernetes environments where appropriate.
- HA replicas with distinct source labels and downstream dedup if true redundancy is needed.
- Do not assume scaling Collector replicas automatically distributes targets evenly.

### 10.4. Checking for semantic loss when converting Prometheus → OTLP

Prometheus Counter → OTLP monotonic cumulative Sum; Gauge → Gauge; classic Histogram is converted to OTLP Histogram per the compatibility spec, along with timestamps/attributes and the corresponding target Resource. `job`/`instance` labels may become **Resource identity**, rather than appearing verbatim as metric point attributes. **Do not compare YAML/JSON payload fields mechanically**; compare **semantic mapping**: metric name, unit, start/end, counter reset, buckets, Resource, and datapoint attributes.

## 11. Lab pattern C — sending OTLP directly into Prometheus

Prometheus supports an **OTLP HTTP metrics receiver** when enabled with the flag:

```bash
# Deploy only in a lab and allow only authorized senders.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
```

Prometheus's **OTLP metrics ingest endpoint** is:

```text
POST http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

This is **OTLP/HTTP**; direct OTLP/gRPC is not supported on this HTTP route. The receiver flag is **disabled by default** because Prometheus does not authenticate push clients by default, so never enable it publicly on the Internet. Place it behind a reverse proxy/TLS/auth or appropriate network restrictions.

### 11.1. SDK setting the exact URL

```bash
export OTEL_METRICS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_SERVICE_NAME=payments
export OTEL_RESOURCE_ATTRIBUTES='service.namespace=commerce,service.instance.id=payments-lab-1'
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

The SDK will send OTLP protobuf metric messages via HTTP POST. **Do not send to `/api/v1/write`** as that is the Remote Write receiver; **do not GET `/api/v1/otlp/v1/metrics`** as it is not an exposition path.

### 11.2. Prometheus config when keeping select Resource attributes

```yaml
# Example if the Prometheus version supports otlp.promote_resource_attributes.
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - deployment.environment.name
    - k8s.cluster.name
```

Do not promote **all** resource attributes by default: `service.instance.id`, `k8s.pod.uid`, and dynamic identifiers can increase cardinality; however, omitting necessary identity can cause label collisions. Choose intentionally and inspect the output in TSDB.

### 11.3. Checking data in Prometheus

```bash
curl -sS http://127.0.0.1:9090/-/ready
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=target_info'
```

If the SDK has sent data with identifying Resource attributes, `target_info` may appear. **Do not use the presence of `target_info` as proof that all metrics were ingested properly**: query actual app metrics and compare values/timestamps with the SDK. If `target_info` is absent, inspect Resource identity, version, translator config, and the ingest path rather than immediately concluding the receiver is down.

### 11.4. HTTP receiver does not turn Prometheus into a full OTel Collector

Prometheus ingests **OTLP/HTTP metrics** into TSDB and enables PromQL/rules; that does not turn it into an OTLP logs/traces backend, it does not run Collector processors like `k8sattributes`/`memory_limiter`, and it does not provide ingestion authorization by default. For production use cases with many senders, OTel documentation recommends **using the Collector as an intermediary**, enabling control over auth, transformations, retry/queue, and scaling.

## 12. OTLP endpoint: the easiest path-joining rule to get wrong

**Per the current OTLP Exporter specification**:

- `OTEL_EXPORTER_OTLP_ENDPOINT` is the **base URL** for OTLP/HTTP. The SDK **automatically appends** `/v1/metrics`, `/v1/traces`, `/v1/logs` per signal.
- `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` is the **metrics-specific URL**. The SDK uses **that URL as-is**, **without automatically appending** `/v1/metrics`.
- gRPC configuration uses a **gRPC target**, without adding an HTTP `/v1/metrics` path to the endpoint.

| Variable and value | Actual URL used by SDK for metrics |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` | `http://collector:4318/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://collector:4318/v1/metrics` | That exact URL |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp` | `http://prom:9090/api/v1/otlp/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | That exact URL |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp` | **Wrong path** for spec-compliant SDKs: missing `/v1/metrics` |
| `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=grpc` + endpoint `collector:4317` | gRPC service method, no HTTP path |

**Note on conflicting guides:** some examples in the Prometheus guide show `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` as a base path and describe the SDK appending `/v1/metrics`; this **does not match the current OTLP Exporter per-signal endpoint specification**. In this lesson, use the **full URL** for the per-signal variable and the **base URL** for the generic variable; for a specific language/version SDK, check exporter logs/actual HTTP requests before drawing conclusions. Reference specification: [OTLP Exporter — Endpoint URLs](https://opentelemetry.io/docs/specs/otel/protocol/exporter/#endpoint-urls-for-otlphttp).

### 12.1. What do HTTP 404, 405, 415 indicate?

- **404**: wrong route, receiver not enabled, or bad ingress rewrite; verify URL/path.
- **405**: wrong HTTP method, such as GET instead of POST to an OTLP receiver.
- **415**: unsupported content type/encoding; check `application/x-protobuf` or OTLP JSON per endpoint.
- **400**: invalid payload/schema/samples or temporality/translation error; read response body/logs.
- **401/403**: wrong auth/proxy/tenant; do not blindly increase retries.
- **429/503**: receiver overloaded/throttling; requires backoff/queue/quotas and data-loss evaluation.

**Do not use curl POST with `# HELP ...` text to test OTLP.** The payload must be a **properly encoded OTLP metrics message**. The simplest test is using the SDK/Collector debug exporter; curl is only suitable for checking reachability/method, not proving valid ingest without protobuf.

## 13. Remote Write is a different path from OTLP

When a metrics backend only accepts Prometheus Remote Write, the Collector can act as a **translator + sender**:

```mermaid
flowchart LR
    SDK["OTel SDK OTLP"] --> COL["OTel Collector otlp receiver"]
    COL --> PRW["prometheus_remote_write exporter: convert"]
    PRW -->|POST PRW protobuf + Snappy| RC["Remote Write receiver / TSDB"]
```

Sample for a distribution supporting `prometheus_remote_write`:

```yaml
# otel-collector-d.yaml — requires a PRW receiver and auth/TLS adjustments for production.
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

exporters:
  prometheus_remote_write:
    http:
      endpoint: http://127.0.0.1:9090/api/v1/write
      tls:
        insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus_remote_write]
```

The Prometheus target must enable `--web.enable-remote-write-receiver` **if using Prometheus Server as the PRW receiver**; this flag is **different** from `--web.enable-otlp-receiver`. `http.tls.insecure: true` is only for **loopback HTTP labs without TLS**, because the exporter requires TLS by default; production requires HTTPS with proper CA/certificates and authentication rather than copying this option. Many vendor backends use different paths; do not copy `/api/v1/write` for every service.

### 13.1. Converting Delta before sending PRW

According to current Collector exporter documentation, **non-cumulative monotonic**, histogram, and summary streams that are incompatible may be **dropped** unless converted to a cumulative representation. For sources sending `Delta`:

- Use an OTel SDK `cumulative` exporter if possible and appropriate.
- Or use a stateful **delta-to-cumulative** component in the Collector, with proper routing/HA design.
- Avoid turning delta values 10, 15, 8 into Counter samples 10 → 15 → 8 and running `rate`: that is not the same semantics.

**Do not assume enabling queue/retry is enough to fix wrong temporality.** Compatibility for native histograms, exemplars, metadata, and PRW 2.0 also depends on exporter and backend versions/feature gates.

### 13.2. Exporter name by version

Older OTel Collector versions typically called the component `prometheusremotewrite`; current contrib docs use `prometheus_remote_write` and treat the old name as a deprecated alias. **Verify against your actual binary** (component list/`validate`/distribution docs) before copying YAML. Similarly, `http.endpoint` is the newer form while top-level `endpoint` may be legacy compatibility; do not claim all versions support both.

### 13.3. There is no “one-size-fits-all replay”

The Collector `batch` processor groups data; exporter sending queue/retry (when enabled/supported) reduces data loss on transient errors. However, an in-memory queue is not a durable WAL; a disk-backed persistent queue or WAL only exists when configured and supported. When a receiver outage exceeds the buffer/retention, points can be dropped. **Each hop has its own policy**—do not assume the OTel Collector provides the same guarantees as Prometheus TSDB WAL.

## 14. OTel Resource, datapoint attributes, and Prometheus labels

Suppose an OTel resource:

```text
Resource:
  service.name = "checkout"
  service.namespace = "commerce"
  service.instance.id = "pod-42"
  k8s.namespace.name = "shop"
  k8s.pod.name = "checkout-7abc"
  deployment.environment.name = "production"

Metric: http.server.request.duration
Unit: s
Data point attributes:
  http.request.method = "GET"
  http.response.status_code = 200
```

Resource describes **the emitting entity**; datapoint attributes describe **the dimensions of the measurement**. A Prometheus time series is identified by **metric name + key/value label set**. Translators typically:

1. Map `service.namespace/service.name` into `job` (if namespace has a value).
2. Map `service.instance.id` into `instance`.
3. Convert **datapoint attributes** into Prometheus labels according to the translation strategy.
4. Put other Resource attributes into `target_info` or promote them to labels, depending on receiver/exporter.
5. Normalize names (for example, dots to underscores) if the translation strategy requires it.

**Do not assume every Resource attribute automatically appears on every series.** A `sum by(k8s_namespace_name)` query will not behave as expected if the attribute only lives on `target_info` without joining or promoting.

### 14.1. `target_info` is a metadata join table, not an application Counter

Prometheus OTLP receiver may create `target_info` for resources with `service.name` or `service.instance.id` per the mapping, using `job`/`instance` as join keys. An application metric after translation might look like:

```text
http_server_request_duration_seconds_count{
  job="commerce/checkout",
  instance="pod-42",
  http_request_method="GET",
  http_response_status_code="200"
}

target_info{
  job="commerce/checkout",
  instance="pod-42",
  k8s_namespace_name="shop",
  deployment_environment_name="production"
} 1
```

**These are example labels and names after translation**, not a guarantee of a fixed format across all versions. Names can depend on semantic conventions, translation strategy, SDK views, and receiver version.

### 14.2. Query join when resource is not promoted

```promql
rate(http_server_request_duration_seconds_count[5m])
  * on (job, instance) group_left (k8s_namespace_name)
  target_info
```

Conditions: `target_info` actually has the `k8s_namespace_name` label, each `job,instance` has **one matching info series**, and the app metric carries the exact join keys. If two info series share the same keys within the lookback window (for instance, resource metadata changed), a PromQL many-to-many error may occur. In versions supporting experimental `info()`, you can use that function per Prometheus documentation when enabled; do not assume older Prometheus versions have it.

### 14.3. Promoting resource attributes has a cost

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.namespace.name
    - deployment.environment.name
```

Each new label added to every series can increase the **number of labelset combinations** and RAM/index usage. Labels like `user.id`/`session.id`/`request.id` should never be promoted as metric labels; they create both high cardinality and potential sensitive-data exposure. For `service.instance.id`, it is often needed for proper identity to avoid collisions, but lifecycle/churn must be measured.

## 15. The biggest Counter boundary: cumulative and delta temporality

A Prometheus Counter is a cumulative sequence of values that generally increases over time, with restarts/resets handled by `rate`/`increase`. An OTel OTLP Sum carries **two independent properties**:

- **Monotonicity:** `is_monotonic=true` means the counter only increases (aside from resets).
- **Temporality:** `CUMULATIVE` means measured from a start point; `DELTA` means measured over each observation interval.

Example of a service handling requests:

```text
At timestamp      Events in interval    Cumulative Counter    OTLP Delta Sum
t=0                       0                    0                    —
t=15s                    10                   10                   10
t=30s                    20                   30                   20
t=45s                     5                   35                    5
t=60s                    15                   50                   15
```

It is **wrong** to feed the delta column `10, 20, 5, 15` straight into Prometheus as a continuous Counter and run:

```promql
rate(http_requests_total[1m])
```

because `rate` will interpret `20→5` as a **Counter reset**, rather than “there were five requests in the last 15s”. When properly converted from delta to cumulative, the sequence must be `10,30,35,50` (assuming no gaps/restarts and state is preserved).

### 15.1. Describing the two timestamps in OTLP

OTLP Sum/Histogram datapoints have:

- `StartTimeUnixNano`: start of the cumulative sequence or start of the delta interval.
- `TimeUnixNano`: end/observation timestamp.

For cumulative, `StartTimeUnixNano` typically **stays constant** until a reset/new process start; for delta, each consecutive interval has its start equal to the previous interval's end.

```text
Cumulative:
(t0,t15] = 10
(t0,t30] = 30
(t0,t45] = 35

Delta:
(t0,t15] = 10
(t15,t30] = 20
(t30,t45] = 5
```

Start time helps consumers detect resets/gaps; when translation drops start-time semantics, part of the ability to distinguish restarts can also be lost.

### 15.2. Delta → cumulative is a stateful transformation

A processor must remember the previous value/last timestamp **per stream identity**, then add consecutive deltas:

```text
Initial state: 0
Delta 10 → cumulative 10
Delta 20 → cumulative 30
Delta  5 → cumulative 35
Delta 15 → cumulative 50
```

If an interval gap or source restart occurs, handling depends on semantics/implementation: it might start a new series, drop late data, or log an error. **Do not “sum all batches without identity”** because two services/instances would be mistakenly merged.

**Current Prometheus versions** include the experimental feature `--enable-feature=otlp-deltatocumulative` to convert OTLP delta on ingest; **check the docs/`--help` for your exact version** and assess stability before production use. If not enabled/supported, prefer sending cumulative from the SDK or converting in the Collector.

### 15.3. HA for a delta converter is harder than HA for scraping

If two Collector replicas process deltas of the **same stream** alternately:

```text
t15 delta=10 → Collector A, state A=10
t30 delta=20 → Collector B, state B=20
t45 delta=5  → Collector A, state A=15
```

Neither Collector has the complete cumulative stream `10,30,35`. You need **sticky routing by stream identity**, appropriate sharding/aggregation state, or cumulative emission directly from the SDK. Spinning up three Collector Pods **does not automatically guarantee** accurate delta conversion.

### 15.4. Same OTel Counter, different exporters can have different temporality

Two SDKs/exporters may have different defaults or be configured via:

```bash
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
```

```bash
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
```

In the SDK config spec, `cumulative`/`delta`/`lowmemory` are preferences; how they apply to each instrument type depends on the spec and implementation. **Do not guess temporality solely from the Counter instrument name**—read the exporter config and inspect actual debug datapoints.

## 16. Gauge: do not apply `rate` or mis-aggregate quantities

OTel Gauge and Prometheus Gauge represent an observed value at a point in time:

```text
app.queue.depth = 18
process.memory.usage = 1073741824 bytes
node.temperature = 42.3 °C
```

Depending on the domain:

- Summing `queue_depth` across workers can use `sum` to get total backlog.
- `max` shows the worker with the largest queue.
- `avg` temperature is only meaningful if comparing the same unit/device class.
- `rate(queue_depth[5m])` **does not** yield jobs/second processed; that is the rate of **change in queue depth**, not actual throughput.

**Boundary:** The Collector `batch` processor does not turn a Gauge into a Counter, and renaming it `queue_depth_total` does not make it a Counter either. The metric behavior depends on semantics and the OTel metric point type.

## 17. Histogram: two bucket models and conditions for computing quantiles

A Prometheus **classic histogram** represents Counter series:

```text
http_request_duration_seconds_bucket{le="0.1"} 100
http_request_duration_seconds_bucket{le="0.5"} 180
http_request_duration_seconds_bucket{le="+Inf"} 200
http_request_duration_seconds_sum 38.4
http_request_duration_seconds_count 200
```

Bucket counts by `le` are **cumulative** (≤ boundary). An OTel **explicit bucket Histogram** in OTLP typically carries a datapoint with **count, sum, explicit_bounds, and bucket_counts**; in OTLP data, `bucket_counts` are per-bucket interval counts, **not cumulative Counter series by `le` by default**. The translator must convert semantics properly if exposing classic Prometheus histograms.

### 17.1. How to aggregate a histogram before computing p95

With a classic histogram in Prometheus:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

You must preserve `le` when summing bucket rates. Do not take `avg` of per-Pod p95 and call it service-wide p95; quantiles cannot be validly averaged like sums/counts.

### 17.2. Mean latency is not p95

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

The expression above is **mean duration**, not a quantile. It requires two additive components with matching units and labelsets. An OTLP Histogram whose sum/count was dropped or whose buckets were lost cannot reconstruct p95 afterward.

### 17.3. OTel Exponential Histogram and Prometheus Native Histogram

OTel has **ExponentialHistogram** with exponential-scale buckets; Prometheus has **native histograms** (which do not require a fixed set of classic `le` series). Conversion may be supported depending on endpoint/exporter, protobuf negotiation, feature flags, and metric type. Do not assume every OTel Histogram automatically becomes a native histogram; many pipelines still export classic buckets.

In Prometheus:

```promql
# With a compatible native histogram vector:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_request_duration_seconds[5m])
  )
)
```

**The metric name is an example**—verify that the backend is actually storing **native histogram samples** (not classic `_bucket`). If a vector contains an incompatible mix of float and native histogram samples, PromQL may drop samples and emit annotations/warnings. Check query API warnings and sample types.

### 17.4. Exemplars are not ordinary labels

OTel metric exemplars can carry a Trace ID/Span ID to link a measurement to a trace. When supported by the exporter/receiver and format, an exemplar can be converted into a Prometheus exemplar. **Do not stuff `trace_id` into labels on every metric sample** because cardinality will explode. For trace correlation, use exemplar storage/query UI/trace backends; do not assume every exporter preserves exemplars across conversion.

## 18. Metric names, units, and UTF-8: do not hardcode an assumed name

Prometheus 3.x supports UTF-8 in metric/label names; by default, the **OTLP receiver still uses normalized names** per the `UnderscoreEscapingWithSuffixes` translation strategy unless reconfigured. Example:

```text
OTel metric: http.server.request.duration
Unit: s
OTel attributes: http.request.method, http.response.status_code

Prometheus metric name (example):
http_server_request_duration_seconds
Prometheus label keys (example):
http_request_method, http_response_status_code
```

**Do not guarantee every exact suffix**: Sum/Histogram type, unit, semantic conventions, and the exporter's translation mode determine metric names. Query migration must inventory actual names in `/metrics` or TSDB.

### 18.1. Four common strategies in the Prometheus OTLP receiver

| Strategy | Meaning | Risk |
|---|---|---|
| `UnderscoreEscapingWithSuffixes` | Converts incompatible characters to underscores, adds unit/type suffix | Name differs from original OTel |
| `UnderscoreEscapingWithoutSuffixes` | Converts name, omits suffix | Collision if units/types differ |
| `NoUTF8EscapingWithSuffixes` | Preserves UTF-8 characters, still adds suffix | Requires proper PromQL syntax for special metric names |
| `NoTranslation` | Preserves names/labels most closely, no suffixes added | Prone to collision if same name has different unit/type |

Example switching to original names:

```yaml
otlp:
  translation_strategy: NoTranslation
```

**Only consider on Prometheus versions supporting UTF-8**, after checking the entire pipeline/clients/query expressions. If two metrics share a name but have different types/units, a suffix-less strategy can make them collide.

### 18.2. PromQL selector when names contain dots

If a metric name is preserved as `http.server.request.duration`, PromQL cannot write it like a legacy identifier:

```promql
{"http.server.request.duration"}
```

Example when a label name also contains dots:

```promql
{"http.server.request.duration", "http.request.method"="GET"}
```

For a normalized metric name like `http_server_request_duration_seconds`, use traditional PromQL syntax. **Do not change the production translation strategy without updating all dashboards/rules/recording queries.**

## 19. Missing data boundaries: `up`, absence, and freshness

In Prometheus scrape:

```promql
up{job="node-exporter"} == 0
```

is generated per scrape target. With OTLP pushed metrics, there is no corresponding scrape target per SDK to emit a fresh `up`. Therefore, you need an **explicitly designed** application heartbeat metric or expected service inventory.

An example where an app emits `app_heartbeat_timestamp_seconds`, holding the current UNIX timestamp (Gauge):

```promql
time() - app_heartbeat_timestamp_seconds{service="checkout"} > 120
```

This is only meaningful when the metric is present and timestamps are **actually updated** (not caching an old value). If the series disappears completely from the query, the condition above **returns empty**, so you need a separate **absence signal** based on expected identity, for example:

```promql
absent(app_heartbeat_timestamp_seconds{service="checkout"})
```

**Pitfall:** an absent heartbeat can result from renamed resource labels, a processor filter, or receiver data loss—not necessarily that the application died. A good alert includes an **investigation path distinguishing source failure from pipeline failure**.

### 19.1. Do not treat `Collector /-/healthy` as “all SDKs are healthy”

The Collector can be running fine while:

- An SDK exporter is configured with the wrong endpoint.
- The OTLP receiver has connectivity, but a processor filter drops the metric.
- The exporter to the Prometheus receiver hits 401/429/5xx.
- A Collector replica lost delta conversion state.
- The backend query uses the wrong `job/instance` or tenant.
- Only one of two pipelines (metrics/traces) is working.

**Pipeline SLOs must have telemetry at every hop**, not just a single health endpoint.

## 20. Collector HA, sharding, retries, and statefulness

The Collector can be deployed as Agent/DaemonSet, Gateway/Deployment, or sidecar depending on the goal:

```text
OTel SDK A/B/C
     ↓ OTLP
Edge Collector(s)
     ↓ OTLP
Gateway Collector(s)
     ↓ OTLP / PRW
Metrics backend
```

However, **multiple replicas do not mean automatic HA**:

- **Prometheus receiver scrape**: if every replica shares the same `scrape_configs`, targets are scraped multiple times; target allocation/sharding is required.
- **Delta-to-cumulative processor**: per-stream state requires routing affinity and reset handling.
- **PRW exporter**: multiple consumers can cause out-of-order if the backend requires ordered writes; check exporter version/queue settings.
- **OTLP push**: load-balancing senders across gateways can cause out-of-order or state dispersion depending on exporter/processor.
- **Exporter queue**: memory queues lose data on process restart; a persistent queue/WAL only exists when configured and supported.

### 20.1. Three boundaries to separate

| Failure | Pure Prometheus scrape | OTel/Collector push |
|---|---|---|
| Exporter/SDK stops | Prometheus `up=0` while target remains discovered | Receiver does not auto-generate `up` per SDK; use heartbeat/inventory |
| Collector/Prometheus node stops | Local scrape stops, TSDB has a gap if no HA replica | SDK retry/buffer may help partially, implementation-dependent |
| Backend unreachable | Local Prometheus may retain TSDB, remote write queue backlog | Collector exporter retry/queue per config; no durable TSDB by default |

Do not slap a “lossless” label onto the entire pipeline. Each path needs **measured/tested RPO/RTO, queue capacity, retry policy, timeouts, receiver quotas, security, and backpressure**.

### 20.2. A single collector gateway can be a single point of failure

If all SDKs send to `collector-gateway-1:4318`, even if the Prometheus backend is HA, the gateway remains a single point of failure. Adding two gateways only helps if **load balancing/service discovery and stateful processors** are designed properly. With the Prometheus receiver, partition targets or use the Target Allocator; with temporality conversion, avoid arbitrarily scattering chunks/deltas of the same stream.

## 21. Avoiding double ingestion: the same logical metric via two pipelines

An application has two paths:

```text
Micrometer /actuator/prometheus ──scrape──► Prometheus
OTel SDK ──OTLP──► Collector ──OTLP/PRW──► same backend
```

If both measure the **same requests**, the backend may receive **two series with the same meaning**. In the worst case, after name/label translation they share the **same labelset with invalid timestamps**, causing duplicate/out-of-order rejects. Otherwise, having different names leads metrics A+B queries to accidentally **double count**.

### 21.1. Distinguishing two types of duplication

| Type | Example | Consequence |
|---|---|---|
| **Duplicate logical measurement** | Two instruments counting the same HTTP requests | Dashboard/alert sums both paths to 2× |
| **Duplicate series identity** | Both write to `http_requests_total{job="x",instance="y"}` | Duplicate/out-of-order ingestion, sample conflict |
| **Intentional HA collection duplication** | Two replicas scrape the same target with distinct replica labels | Needs backend policy deduplication |
| **Two distinct workloads** | Two Pods of the same service with different `instance` | **Must not** be mistakenly deduplicated |

### 21.2. Canonical source contract

Every critical metric needs a specification:

```text
logical_signal: HTTP requests completed
source_owner: checkout service
canonical_path: OpenTelemetry SDK → Collector OTLP → backend
legacy_path: Micrometer /actuator/prometheus (temporarily kept for comparison)
metric_type: monotonic cumulative Sum/Prometheus Counter
unit: requests
identity: service.namespace, service.name, service.instance.id
dimensions: method, status_code, route_template
drop_policy: do not put request_id, user_id, raw_url into metric labels
retirement_gate: query parity + alert parity + missing-data coverage PASS
```

Do not use a `route` field containing raw URLs (such as `/users/1234`) instead of a stable route template `/users/{id}`. Neither Prometheus nor OTLP solves high cardinality when every request creates a new label value.

## 22. Self-observation metrics of the OpenTelemetry Collector

The Collector typically provides **internal telemetry** to distinguish:

| Group | Reference metric | Meaning |
|---|---|---|
| Ingress | `otelcol_receiver_accepted_metric_points` | Metric points accepted by receiver |
| Receiver error | `otelcol_receiver_refused_metric_points` | Points refused by receiver |
| Egress | `otelcol_exporter_sent_metric_points` | Points successfully sent by exporter |
| Export failures | `otelcol_exporter_send_failed_metric_points` | Points encountering send errors, may still retry |
| Enqueue failures | `otelcol_exporter_enqueue_failed_metric_points` | Points failing to enter sending queue |
| Queue | `otelcol_exporter_queue_size` | Current queue size (unit per metric HELP) |
| Queue capacity | `otelcol_exporter_queue_capacity` | Capacity of the corresponding sending queue |

**Names may have `_total`/unit suffixes or metadata changes depending on version/telemetry config**—inspect `/metrics`, `HELP`/`TYPE` of your actual Collector. The counter metrics above are listed in OTel docs without necessarily carrying `_total` in every version's exposed name. Do not hardcode dashboards if the Collector distro/translator changes versions.

### 22.1. Sample PromQL on a datasource scraping the Collector

```promql
rate(
  otelcol_receiver_accepted_metric_points[5m]
)
```

```promql
rate(
  otelcol_exporter_send_failed_metric_points[5m]
)
```

```promql
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
```

**These metric names are examples and must be checked against actual names/labels.** With multiple exporters, filter by `exporter` and guard against division by 0 when capacity is undeclared or the queue is disabled. A `debug` exporter can increment `sent_metric_points` even when the **primary backend** is not receiving data.

### 22.2. Do not use sent/accepted as a “zero data loss” ratio in every pipeline

The total metric points entering the Collector can **differ** from points exiting due to filtering, aggregation, routing, connectors, dropped data, batching, retries, or multiple exporters receiving the same points. A Counter showing `100 accepted` and `80 sent` in a short window does not necessarily mean 20 were lost—20 may still be sitting in the queue.

Observe **per specific pipeline/receiver/exporter** over the same time window, combined with logs/queue metrics and **backend query readback**. An HTTP 200 from an OTLP receiver does not prove the backend stored data durably or that Grafana can see it.

## 23. When the Collector exposes `/metrics` itself, who monitors it?

The Collector has **two distinct concepts**:

- **Application metrics `prometheus` exporter** in the pipeline: exposes metric points flowing through the pipeline at `:8889/metrics` in the example.
- **Collector internal telemetry**: metrics of the Collector's own receivers/processors/exporters, typically on another endpoint depending on `service.telemetry.metrics` and Collector version.

```text
Prometheus scrapes application exporter: collector:8889/metrics
Prometheus scrapes Collector self-telemetry: collector:8888/metrics (if configured)
```

**Do not assume every Collector runs both endpoints or on 8888/8889.** Some distributions do not enable a self-metrics listener unless configured; check `otelcol --config...`/startup logs and `service.telemetry` for your specific version.

### 23.1. Separating the two jobs in Prometheus

```yaml
scrape_configs:
  - job_name: collector-app-exposition
    static_configs:
      - targets: [collector-lab:8889]

  - job_name: collector-self-telemetry
    static_configs:
      - targets: [collector-lab:8888]
```

The sample assumes both endpoints **are configured and reachable**. Do not use a single job for both self-metrics and application metrics and declare `up=1` means “the application is healthy”.

### 23.2. Independent monitoring when the Collector fails

If the Collector sends its internal metrics through **the very pipeline that is failing**, those metrics will disappear along with the pipeline. An independent Prometheus Server scraping Collector self-telemetry or an external synthetic probe helps distinguish “Collector broken” from “app idle”.

## 24. Label cardinality: a concrete problem when promoting Resources

Suppose each service has:

```text
20 service instances
10 route templates
4 HTTP methods
6 status codes
2 clusters
```

Upper bound by product:

```text
20 × 10 × 4 × 6 × 2 = 9,600 series for a single metric family
```

If `request.id` with 50,000 distinct values is accidentally added to data point attributes, cardinality can far exceed stable limits. Both Prometheus TSDB and OTLP/PRW backends suffer pressure on labels, index, memory, network, and queries.

**Do not compare an OTel SDK and a Prometheus client by the number of values in one export batch**; compare:

- **Distinct metric names** after translation.
- **Distinct labelsets/time series** per source.
- Sample points/s, series created/s, and churn.
- Distribution of new dynamic labels.
- Pipeline exporter queue usage, receiver rejects, and TSDB Head.

### 24.1. A change that makes metrics seem to vanish

Suppose previously you queried:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

After migration, the name translates to `http_server_request_duration_seconds_count` and `service` is no longer a direct label, while `job="commerce/checkout"` is created from Resource. The old query may return empty, **not because the app stopped serving HTTP requests**. Review the metric catalog, mapping semantics, labels, and consumer queries instead of haphazardly “putting back the service label”.

### 24.2. Consistent units

If an OTel histogram uses `ms` while a Prometheus query assumes seconds, p95 will be off by **1,000×** even though metrics ingest cleanly. When a translator adds `_milliseconds`/`_seconds` unit suffixes per config, dashboards/thresholds must be updated. **Do not normalize names while ignoring units**; metric names are an indicator, and the source unit value must be verified.

## 25. Data freshness: scrape interval, export interval, and batch timeout

Three separate cadences:

```text
Application OTel SDK MetricReader export: every 15s
Collector batch timeout: 5s
Prometheus scrape of Collector exporter: every 30s
```

These cadences are not necessarily synchronized. An observation occurring right after an SDK export cycle may wait until the next export. The batch processor may add latency. If Prometheus only scrapes every 30s, it only sees the **current exposition snapshot**, not necessarily **every OTLP datapoint that passed through the Collector**.

### 25.1. Simple estimation

```text
From observation → SDK export:   up to ~15s scheduled, assuming no errors
SDK → Collector batch:           up to ~5s per timeout if batch is not full
Collector → Prom scrape:         up to ~30s scheduled, assuming no errors
Worst-case scheduled latency:    ~15 + 5 + 30 = 50s
```

**This is an illustrative calculation, not a hard SLA bound**: exporter network retries, scheduler jitter, queue backlog, timestamps, and scrape failures can make it larger. If reducing an interval for fresher dashboards, measure request-rate/batch-size/CPU overhead before broad rollout.

### 25.2. `rate` windows need enough real samples

If there is only 1 point in the window:

```promql
rate(http_requests_total[30s])
```

there is usually insufficient data to compute a rate. Same metric name does not guarantee cadence. When the SDK exports every 60s while Prometheus scrapes every 15s, you may observe repeated values multiple times; a `rate[1m]` query may be unreliable. Choose a range **several times larger than the actual sample interval**, aligned with SLO targets and scrape-failure cases.

### 25.3. Watch out for timestamps in the Collector Prometheus exporter

The Collector `prometheus` exporter has an option for sending original timestamps. When disabled (a common setting), Prometheus assigns the **scrape time** to fetched values, making dashboards look “fresh” even if the upstream SDK stopped exporting. Therefore, freshness must rely on **last observed source heartbeat** or application-emitted metric timestamps, not just the TSDB scrape timestamp of the Collector.

## 26. Security: OTel pipelines introduce additional ingress and egress

When adding a Collector or enabling the Prometheus OTLP receiver:

1. The OTLP receiver may open ports `4317/4318`; **do not expose publicly** without auth/TLS/rate limits.
2. Use TLS/mTLS or appropriate auth extensions and tenant headers; do not put bearer tokens into metric labels.
3. Apply network policies/ingress so only authorized clients can send telemetry.
4. Limit receiver/Collector resources and cardinality when ingesting externally.
5. Do not promote PII: `user.email`, `request.id`, access tokens, raw URLs.
6. Ensure secrets are not written to `debug` exporter logs in production.
7. Audit transformers/processors to avoid accidentally stripping identifying labels or routing telemetry to the wrong tenant.
8. Separate OTLP signal endpoints: a metrics receiver is not the place to accept traces/logs.

### 26.1. Example Collector OTLP receiver with TLS (snippet)

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
          client_ca_file: /etc/otel/certs/client-ca.crt
```

**This is only the receiver section**; it needs an exporter and a complete pipeline to run. Clients must configure TLS/mTLS properly, mounting certs, SAN, and CA. Setting `0.0.0.0` listens intentionally across network interfaces; do not copy to production without firewalling and client authentication.

## 27. Migration process from Prometheus scrape to OTel metrics

This is a **semantics + data source** migration, not merely switching a URL from `/metrics` to `/v1/metrics`.

### Phase 1 — inventory current sources

Collect per application:

- Exposition endpoints currently scraped and labels after relabeling.
- Metric families critical to recording rules, alerts, SLOs, and dashboards.
- Counter/Gauge/Histogram semantics, units, zero/absence policies.
- Baseline cardinality and sample rate in Prometheus.
- Actual emitters: Prometheus client/Micrometer/StatsD or OTel SDK.
- Existing jobs auto-generating `up`; whether any external monitoring exists.

### Phase 2 — define target pipeline

For example, choose:

```text
OTel SDK → Collector OTLP HTTP → Prometheus OTLP receiver
```

Or:

```text
OTel SDK → Collector Prometheus exporter /metrics → Prometheus scrape
```

The two paths **differ** in `up`, timestamps, possible dedup, and failure detection. Align on this before changing alerts.

### Phase 3 — reconcile metric contracts

| Before | After | What must be proven |
|---|---|---|
| `http_requests_total` Counter | OTLP monotonic Sum | Cumulative is accurate, rate stays near baseline |
| `http_duration_seconds_bucket` | OTLP Histogram | Bounds/counts/units are accurate, p95 stays near baseline |
| `job/instance/service` labels | Resource `service.name/instance.id` | Identity neither collides nor disappears |
| `up` from scrape | OTLP push | Replacement absence/heartbeat signal exists |
| Direct Prom TSDB | Collector + backend | Data visible, freshness and query semantics intact |
| 1 collection path | Potentially 2 paths during canary | No double counting in SLO reporting |

### Phase 4 — canary and shadow comparison

1. Run the OTel pipeline on a subset of services/instances with **isolated source labels** or a test backend.
2. Compare **raw logical counts/rates/histograms** before/after; do not sum both data sources in a production dashboard.
3. Verify each hop **SDK→receiver→processor→exporter→backend query**.
4. Simulate a small outage in the lab, observing retries/queue, delta conversion, and staleness.
5. Update rules/Grafana selectors since names/labels may change.
6. Audit PII/cardinality/resource promotion.

### Phase 5 — cutover with rollback

Choose one canonical source per metric and switch consumers after parity is achieved. Do not turn off `/metrics` endpoints across all services before migrating alerts relying on `up`. Maintain a rollback plan to restore the old scrape job/datasource if the OTel pipeline loses data. After cutover, monitor both app coverage and Collector internal telemetry.

## 28. Exercise A — identify the protocol from HTTP requests

Given illustrative requests:

```text
A. GET  http://app:8080/metrics
B. POST http://collector:4318/v1/metrics
C. POST http://prometheus:9090/api/v1/otlp/v1/metrics
D. POST http://prometheus:9090/api/v1/write
E. GET  http://prometheus-leaf:9090/federate?match[]=...
F. GET  http://prometheus:9090/api/v1/query?query=up
```

| Request | Classification | Typical initiator |
|---|---|---|
| A | Prometheus exposition scrape | Prometheus Server/Agent or Collector prometheus receiver |
| B | OTLP/HTTP metrics ingest | OTel SDK or Collector otlphttp exporter |
| C | Prometheus OTLP/HTTP receiver | OTel SDK/Collector; Prometheus requires receiver enabled |
| D | Prometheus Remote Write ingest | Prometheus remote-write queue or Collector PRW exporter |
| E | Prometheus federation scrape | Upstream Prometheus |
| F | Prometheus query HTTP API | Grafana or query client |

**Follow-up question:** Request D cannot replace Request C even though both use HTTP POST, because **protobuf schemas/content types and receiver flags differ**. Requests A and E are both pull, but E selects **series already stored in another Prometheus**, rather than scraping raw application exporters.

## 29. Exercise B — fix OTLP/HTTP endpoint errors

A lab Prometheus enables `--web.enable-otlp-receiver` on port 9090. Determine the right URL:

| SDK config | Which URL does the SDK send to? | Result |
|---|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp` | `/api/v1/otlp/v1/metrics` | Correct base path |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | Keeps URL as-is | Correct per-signal path |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://prom:9090/api/v1/otlp` | Keeps URL as-is | **Wrong, missing /v1/metrics** |
| `OTEL_EXPORTER_OTLP_ENDPOINT=http://prom:9090/api/v1/otlp/v1/metrics` | Appends `/v1/metrics` | **Wrong, duplicated path** |
| `OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=grpc` with Prometheus HTTP endpoint | gRPC incompatible with HTTP listener | **Wrong protocol** |

**Question:** If `GET /api/v1/otlp/v1/metrics` returns HTTP 405, is the receiver working? **Inconclusive**: the route may exist but require POST. Do not hand-craft protobuf with curl; use an OTel SDK/Collector exporter and check logs.

### 29.1. Using a verifiable environment

```bash
prometheus --version
prometheus --help
otelcol --version
otelcol validate --config=/lab/otel-collector-a.yaml
```

`otelcol` is an illustrative binary name; many distributions use `otelcol-contrib` or a custom name, and some versions have different validate syntax. **Do not claim commands were run** if you have not actually run them in a lab.

## 30. Exercise C — compute Counter delta-to-cumulative

An application exports monotonic Delta Sum points:

```text
Interval              Delta points
(00:00, 00:15]              4
(00:15, 00:30]              8
(00:30, 00:45]              6
(00:45, 01:00]              2
```

Starting cumulative at 0 with **no gaps/resets**, the converter must produce:

```text
Timestamp         Cumulative
00:15                   4
00:30                  12
00:45                  18
01:00                  20
```

Total observations in 60s is **20**; ideal average rate across the entire window:

```text
20 / 60 = 0.3333 events/s
```

**Note:** actual `rate` in Prometheus extrapolates across samples and handles offsets/resets; with only four points starting at second 15, `rate(...[1m])` will not necessarily equal the ideal 20/60 division, since boundary coverage and window alignment matter. This problem illustrates **temporality conversion**, not a guarantee of exact PromQL output.

### 30.1. Missing delta question

If interval `(00:15,00:30]` is lost completely, the converter cannot simply keep adding `6` and claim 20 events occurred in 60s. It needs **gap/reset policy** handling per the spec/implementation. Retrying late deltas can break ordering if the backend does not accept out-of-order writes; route/queue/processor design must go hand in hand.

### 30.2. Two gateways question

If gateway A receives Delta `4,6` and gateway B receives `8,2`, two gateways running delta-to-cumulative independently **will not produce the same `4,12,18,20` sequence**. The solution is **sticky routing/state sharding or cumulative export at the source**, not merely adding CPU to the gateways.

## 31. Exercise D — Resource mapping and PromQL queries

Given:

```text
Resource:
  service.namespace = "commerce"
  service.name = "checkout"
  service.instance.id = "checkout-42"
  k8s.namespace.name = "shop"

Metric point attributes:
  http.request.method = "POST"
  http.response.status_code = 500
```

When Prometheus OTLP receiver uses the default naming strategy and standard mapping:

| Field | Expected conversion to verify |
|---|---|
| `service.namespace/service.name` | `job="commerce/checkout"` |
| `service.instance.id` | `instance="checkout-42"` |
| `http.request.method` | Corresponding label, typically `http_request_method="POST"` |
| `http.response.status_code` | Corresponding label, typically `http_response_status_code="500"` |
| `k8s.namespace.name` | `target_info` if not promoted |

**Exercise:** to filter request rate by Kubernetes namespace `shop`, there are two options:

1. Promote `k8s.namespace.name` as a label in the receiver/Collector, then group/filter directly.
2. Join with `target_info` via `on(job,instance) group_left(k8s_namespace_name)`, after verifying uniqueness.

**Do not synthesize `k8s.namespace.name` using `label_replace` from the Pod name without a reliable source mapping**, and do not assume every datapoint carries all Resource fields.

## 32. Exercise E — detecting duplicate ingestion

Suppose the same logical source handles 1,000 requests in 100 seconds. Two pipelines measure HTTP requests:

```text
Micrometer → Prometheus scrape:         ~10 req/s
OTel SDK → Collector → PRW receiver:   ~10 req/s
```

If the backend keeps both under different metric names and Grafana uses:

```promql
sum(rate(http_requests_total[5m]))
  +
sum(rate(http_server_request_duration_seconds_count[5m]))
```

the dashboard may report ~20 req/s even though real traffic is ~10 req/s, if both metrics represent the same events.

**Answer:** do not add the two sources; pick a canonical metric and use the other path to **compare parity during canary**, filtering/shadowing via separate labels. If the two metrics measure **different populations** (for example, requests accepted vs completed), do not treat them as duplicates; instead, document the semantic difference.

### 32.1. Checking histogram/method/route

Do not compare only total rates. Also compare status distributions, route-template labels, p95 latency, and units. Two pipelines might both report ~10 req/s while one **filters out 5xx**, samples, or uses different route normalization; in that case, the error SLO will still be wrong.

## 33. Runbook: metrics missing, wrong values, or doubled

### 33.1. Scenario A — SDK sends but Collector sees no data

1. Is the SDK instrument actually recording measurements? Use a debug exporter in the lab.
2. Is `OTEL_METRICS_EXPORTER` set to `otlp`, is the reader initialized, and is it flushing periodically?
3. Is the export protocol `grpc` or `http/protobuf`; does the Collector have the matching listener?
4. Are you using the **base endpoint** vs **per-signal endpoint** properly? Is `/v1/metrics` duplicated or missing?
5. Is `localhost` inside a Container/Pod pointing to the app itself instead of a Collector in another Pod?
6. Are TLS CA/token/auth/tenant headers valid?
7. Is Collector `receivers.otlp` referenced in `service.pipelines.metrics`?
8. Check `otelcol_receiver_accepted_metric_points`, `refused`, and receiver logs.

**Do not edit PromQL when the SDK has not yet sent data to the Collector.** The fault is upstream of the TSDB layer.

### 33.2. Scenario B — Collector receives data but backend has nothing

1. Verify `service.pipelines.metrics.exporters` contains the target exporter.
2. Check whether `filter`/`transform`/`resource` processors drop or rename metrics/attributes.
3. Check `otelcol_exporter_queue_size`, queue capacity, enqueue failures, send failures, and retries.
4. If sending OTLP/HTTP, is the backend endpoint actually an OTLP receiver?
5. If sending PRW, does the backend enable a **PRW receiver**, and does the exporter convert cumulative/temporality properly?
6. Check HTTP 400/401/403/404/415/429/5xx, TLS, and tenant.
7. Query the actual metric name in the backend, not just the pre-migration name.
8. Check sample timestamps and resource labels, especially `job/instance`.

**HTTP 200 on a batch request does not unconditionally prove query visibility**, as the backend may have ingestion delay, compaction/tenant routing, or earlier filtering of part of the data.

### 33.3. Scenario C — Prometheus `up=1` but app has no fresh data

If Prometheus scrapes the **Collector Prometheus exporter**, `up=1` indicates the Collector endpoint is alive. To verify the app is alive:

1. Check if the source OTel SDK is emitting fresh heartbeat metrics.
2. Inspect the last reception timestamp/resource identity in the Collector/backend.
3. Check Collector exporter metric expiration/last-value cache behavior.
4. Is the app metric series present with an unchanged value because the app is idle, or truly missing?
5. Combine with an independent target/process inventory and app business events.

**Do not patch every metric with `or vector(0)`**: missing data and business zero are two different states.

### 33.4. Scenario D — Counter rate abnormally high/low after migration

1. Inspect OTLP Sum `is_monotonic` and `aggregation_temporality`.
2. If Delta, confirm converter state and routing by identity.
3. If Cumulative, confirm `StartTimeUnixNano`/reset semantics.
4. Check metric name/type suffixes, units, and labels after translation.
5. Check whether the source is both scraped and pushed simultaneously, causing double ingestion.
6. Compare `increase`/`rate` against actual event counts over a reasonable window.
7. Check out-of-order logs when multiple consumers/exporters write the same series.

**Do not increase scrape frequency to “fix” a Delta Counter misinterpreted as Cumulative.** Fix the semantics first.

### 33.5. Scenario E — OTLP ingestion out-of-order

When Collector batching, retries, or multiple replicas send points for the same series to Prometheus, samples may arrive in non-increasing timestamp order. Prometheus has **`storage.tsdb.out_of_order_time_window`** to accept late samples within limits when supported by the version:

```yaml
# Illustrative example only when needed and out-of-order risk has been measured:
storage:
  tsdb:
    out_of_order_time_window: 10m
```

**Do not blindly enable 10m/30m**: this feature consumes extra memory/storage and alters late-sample acceptance; prerequisites are receiver support and **actually understanding the ordering cause**. It does not fix **duplicate same-timestamp conflicting values**, wrong tenant routing, or a stateful Delta converter with corrupted state.

### 33.6. Scenario F — Histogram p95 wrong or missing

- Check whether the OTel Histogram is **explicit** or **exponential**, and its temporality.
- Does the translator emit classic `_bucket`/`_sum`/`_count` or native histogram samples?
- Is `le` preserved in classic histogram aggregation?
- Does Prometheus scrape have native histogram acceptance/negotiation enabled for its version?
- Are negative sums, incomplete bounds, incompatible schemas, or annotations causing drops?
- Do units match across pipelines? `ms` or `s`?
- Do instances have duplicate HA labels or missing buckets?

**Do not average the p95 of two instances to “work around” missing histograms**; quantiles cannot be combined with a scalar average.

### 33.7. Investigation hop decision table

| Symptom | Priority hop | Evidence |
|---|---|---|
| SDK logs show no export | Instrumentation/reader | Debug exporter, `OTEL_METRIC_EXPORT_INTERVAL` |
| SDK gets 404 | Endpoint mapping | Per-signal URL, HTTP path, listener |
| SDK gets 415 | Protocol/encoding | Content type, http/protobuf vs grpc |
| Collector receiver accepted = 0 | Input | DNS/auth/TLS/client/receiver pipeline |
| Collector accepted rising, sent = 0 | Processor/exporter | Filters, pipeline wiring, queue, send failures |
| Prometheus `up=0` for Collector exporter | Pull scrape | Target/port/network/exposition |
| Prometheus `up=1` but business metric stale | Upstream SDK or cache | Last source observation/heartbeat |
| Receiver 400 out-of-order | Transport/identity | Timestamps, consumers, duplicate streams |
| Metrics exist but Query empty | Naming/labels/tenant | Translation strategy, `target_info`, query selector |
| HTTP rate doubled | Double ingestion | Two SDK/Prom paths, HA dedup |
| p95 off by 1000× | Unit or type | `ms`/`s`, histogram schema |
| Queue persistently full | Backend bottleneck | Receiver quota/latency, queue size/capacity |
| Metrics lost after Collector restart | Queue/state persistence | Persistent buffering, delta converter reset |
| Cardinality spikes suddenly | New attributes/promotion | `request.id`, `service.instance.id` churn |
| OTLP traces work, metrics don't | Wrong signal pipeline | `service.pipelines.metrics`, metrics endpoint |

## 34. Self-check questions

1. **By default, does Prometheus collect apps via pull or push?** Pull/scrape.
2. **Can Prometheus receive OTLP metrics?** Yes, via the OTLP HTTP receiver when the appropriate flag is enabled.
3. **What is Prometheus's OTLP HTTP endpoint?** `/api/v1/otlp/v1/metrics`.
4. **What flag enables it?** `--web.enable-otlp-receiver`.
5. **Is the Remote Write receiver flag the same as OTLP?** No, `--web.enable-remote-write-receiver` is a separate path.
6. **Does OTLP/gRPC use the `/v1/metrics` HTTP path?** No, gRPC uses service methods.
7. **Is an app's `/metrics` called with GET or POST?** Typically GET during scraping.
8. **Does OTLP/HTTP use GET or POST?** POST.
9. **Does the generic `OTEL_EXPORTER_OTLP_ENDPOINT` variable auto-append the metrics path?** Yes, for OTLP/HTTP.
10. **Does the per-signal `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` auto-append?** No per spec; it uses the URL as-is.
11. **Must an OTel SDK expose `/metrics`?** No; an OTLP exporter can push instead.
12. **Is the Collector a PromQL database?** No.
13. **Does the Collector Prometheus receiver run recording rules?** No.
14. **What does the Collector Prometheus exporter do?** Exposes an exposition endpoint for Prometheus to scrape.
15. **Is `service.pipelines.metrics` required to activate metrics receivers/exporters?** Yes.
16. **If an `otlp` receiver is configured, do traces/logs automatically become metrics?** No, signal pipelines are separate.
17. **Does `up=1` on the Collector prove the app SDK is sending fresh metrics?** No.
18. **Does OTLP push automatically generate `up` per app?** No.
19. **What does an OTLP monotonic cumulative Sum correspond to in Prometheus?** A Counter when properly translated.
20. **Can deltas 10,20,5 be treated as Counter 10→20→5?** No.
21. **Does delta-to-cumulative require state?** Yes.
22. **Can a delta converter be arbitrarily load-balanced per interval?** No, unless state is kept per stream.
23. **Does `rate` on a `queue_depth` Gauge give job throughput?** No.
24. **Are OTLP Histogram bucket counts identical as-is to Prom classic cumulative `le`?** No, a translator is required.
25. **Can you `avg` Pod p95s to get service p95?** No.
26. **When Resource `k8s.namespace.name` is not promoted, where might it live?** `target_info`.
27. **What label does `service.namespace/service.name` usually map to?** `job`.
28. **What does `service.instance.id` usually map to?** `instance`.
29. **Can Prometheus support UTF-8 metric names while the receiver still normalizes by default?** Yes.
30. **Can using `NoTranslation` cause name collisions?** Yes.
31. **To see if the Collector is receiving metrics, what should you check?** Accepted/refused metric points and logs.
32. **If exporter `send_failed` increases, is data definitely lost forever?** No; it may still be in retry/queue.
33. **When Collector queue size stays high, should you increase workers indefinitely?** No; check receiver/backend bottlenecks.
34. **Can two pipelines counting the same requests cause reported traffic to double?** Yes.
35. **Should Trace ID become a metric label on every request?** No, use exemplars.
36. **Is an application sending no metrics due to being idle always an outage?** No; you need expected activity/heartbeats.
37. **Why compare units during migration?** A `ms`/`s` mismatch can skew p95 by 1000×.
38. **Does Prometheus returning HTTP 200 for an OTLP batch prove query visibility?** Not yet; backend query readback is required.
39. **How many evidence layers are needed for end-to-end monitoring?** Source → Collector ingress → processors/exporter → receiver/storage → query.
40. **What matters most to preserve when changing protocols?** Type/temporality/units/identity/labels/freshness and data coverage.

## 35. Prometheus ↔ OpenTelemetry pipeline acceptance checklist

| Item | Pass criteria |
|---|---|
| Migration scope | List of apps, metrics, SLOs/rules/dashboards documented |
| Canonical source | One primary source per logical metric stream |
| Source instrumentation | OTel SDK/Micrometer creates proper instruments/measurements |
| Protocol | Scrape GET, OTLP HTTP/gRPC, or PRW clearly chosen |
| HTTP path | `/metrics`, `/v1/metrics`, `/api/v1/otlp/v1/metrics`, or `/api/v1/write` matches target |
| Endpoint variables | Base vs per-signal URL has no missing/duplicated path |
| Receiver enabled | Collector pipeline/Prometheus flag exists and is active |
| Collector distro | Required component types present, config `validate` PASS |
| Pipeline wiring | Receivers/processors/exporters referenced in `service.pipelines.metrics` |
| Temporality | Cumulative/Delta and monotonicity verified with data points |
| Counter resets | `StartTimeUnixNano` and `rate` handle restarts properly |
| Delta converter | Stateful, sticky routing, and gap policy in place when used |
| Histogram | Explicit/native, bucket boundaries, sum/count, and units preserved accurately |
| Exemplars | Used where backend supports, not using `trace_id` as a regular label |
| Metric naming | Translation strategy finalized, PromQL queries updated |
| Resource mapping | `job/instance` and `target_info` have unique identity |
| Label promotion | Only useful dimensions promoted, no PII/high-cardinality IDs |
| Missing-data policy | Heartbeat/expected inventory exists, not relying on `up` for OTLP SDK |
| SDK cadence | `OTEL_METRIC_EXPORT_INTERVAL` fits latency/overhead needs |
| Prom scrape cadence | Does not assume scrape captures every OTLP export interval |
| Exporter queue/retry | Capacity and error telemetry monitored, RPO clear |
| Out-of-order | Ordering/batching/receiver window policy is sound |
| Scaling | Scrape targets sharded, stateful delta processors retain affinity |
| Collector self-telemetry | Accepted/refused/sent/failed/queue has an independent datasource |
| Data readback | Real metric queried in backend with proper tenant/labels |
| Rules/Grafana | Query/alert units and selectors match before–after |
| Duplicate ingestion | Same logical measurement is not summed across two paths |
| Security | TLS/auth/network policy, secrets/PII protected |
| Canary | Shadow comparison, control group, and baseline cardinality captured |
| Rollback | Old config/target selectors retained, owner/change window defined |
| Documentation | Version, source metric mapping, and evidence links saved |

## 36. Official references

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver `--web.enable-otlp-receiver`, OTLP HTTP path, `promote_resource_attributes`, `target_info`, delta conversion, and naming.
- [Prometheus — UTF-8 in Prometheus](https://prometheus.io/docs/guides/utf8/): UTF-8 support, translation strategy, and PromQL syntax for special metric/label names.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape, relabeling, `otlp` config, `storage.tsdb.out_of_order_time_window`.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, timeseries identity, and sample timestamps.
- [Prometheus — Remote Write 1.0 Specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): PRW protobuf/Snappy HTTP semantics, distinct from OTLP.
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Histogram, Summary, and Prometheus sample semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): calculating rate, mean/p95, and aggregating buckets properly.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): Sum monotonicity/temporality, Histogram, Exponential Histogram, StartTime, and conversions.
- [OpenTelemetry — OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): per-signal endpoint **uses URL as-is**, base endpoint **appends /v1/metrics** for HTTP.
- [OpenTelemetry — SDK OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/): protocol, endpoint, metrics temporality preference, histogram aggregation.
- [OpenTelemetry — SDK Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): `OTEL_METRIC_EXPORT_INTERVAL`, timeout, and standard config.
- [OpenTelemetry — Prometheus/OpenMetrics Compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/): mapping Prometheus Counter/Gauge/Histogram/labels ↔ OTLP, Resource/target_info.
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers/processors/exporters/service.pipelines and endpoint security.
- [OpenTelemetry — Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): accepted/refused/sent/send_failed/enqueue_failed/queue_size.
- [OpenTelemetry — Collector Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): debug exporter and investigating pipeline errors.
- [OpenTelemetry — Scaling the Collector](https://opentelemetry.io/docs/collector/scaling/): sharding Prometheus scrape receivers and backend bottlenecks.
- [OpenTelemetry — Kubernetes Collector Components](https://opentelemetry.io/docs/platforms/kubernetes/collector/components/): Prometheus receiver limitations and Target Allocator.
- [OpenTelemetry Collector Contrib — Prometheus Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusexporter/README.md): `/metrics` exposition, timestamps, translation strategy, and histograms.
- [OpenTelemetry Collector Contrib — Prometheus Remote Write Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/prometheusremotewriteexporter/README.md): exporter type, PRW compatibility, cumulative requirement, queues/WAL.

**Remember:** **Prometheus scrape** is a **pull** mechanism for exposition metrics from targets, whereas **OpenTelemetry metrics** is a **data model + instrumentation + pipeline** typically exported via **OTLP push** through an SDK/Collector. The two systems can connect in multiple directions, but **OTLP, Prometheus exposition, and Remote Write are three different protocols**. When converting, you must preserve **type, cumulative/delta temporality, timestamps, units, Resource/labels, histogram distributions, identity, and absence semantics**. Success is only confirmed when telemetry **traverses all hops and is queried accurately in the backend**, not when a Pod is Ready, Collector `up` equals 1, or an HTTP request returns 200.
