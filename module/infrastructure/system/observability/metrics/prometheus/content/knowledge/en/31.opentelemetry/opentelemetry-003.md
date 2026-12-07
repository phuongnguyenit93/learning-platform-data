# Prometheus OTLP ingestion capability and version-specific enablement

## 1. Problem: applications send OpenTelemetry, yet Prometheus does not receive it

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus is typically deployed to **scrape** application/exporter `/metrics` endpoints, discover targets via service discovery, manage labels, write data to TSDB, evaluate PromQL, and power recording/alerting rules alongside Grafana. However, an application using OpenTelemetry (OTel) can **push metrics** over the **OpenTelemetry Protocol (OTLP)** instead of exposing Prometheus format.

Typical operational symptoms:

- An OTel SDK exports to `http://prometheus:9090` and receives **404**.
- A Collector sends via **OTLP/gRPC** to port 9090 and cannot connect.
- `otlp:` is written into `prometheus.yml`, yet the endpoint is still not enabled.
- HTTP 2xx requests reach the receiver, yet PromQL does not find the expected metric because **names or resource labels were translated**.
- Two Collector replicas send data out of order, causing **out-of-order** errors or duplicate samples.
- Features from Prometheus 3.x documentation are enabled and then copied to Prometheus 2.47, causing startup/config validation to fail.

This lesson focuses on **Prometheus's OTLP Metrics ingestion capability and how to enable it properly per version**, then extends to practical OTel SDK/Collector configs, labels, temporality, histograms, security, monitoring, and runbooks. Prometheus/Collector versions evolve over time: **verify the binary/version and schema of your exact deployment** before applying changes.

### Learning outcomes

Learners should be able to:

1. Distinguish OTLP/HTTP metrics, OTLP/gRPC, Prometheus scrape, and Prometheus Remote Write.
2. Identify **which Prometheus versions** support the native OTLP metrics receiver.
3. Enable the receiver with the exact **CLI flag** or **Prometheus Operator** field.
4. Choose the **standard endpoint URL**, distinguishing base URL from per-signal URL.
5. Use `prometheus.yml` to control OTLP resource attribute promotion/name translation without **confusing it with the flag that enables the receiver**.
6. Select a Collector pipeline or SDK to export metrics into Prometheus.
7. Explain `job`/`instance`/`target_info`, metric naming, and cardinality.
8. Understand how cumulative/delta metrics, histograms, exemplars, and out-of-order data are handled per version.
9. Validate configs, practice labs only in authorized environments, and diagnose HTTP/protocol errors.

> **Scope:** `example.invalid` URLs, Services, and token paths below are illustrative only. Never enable public ingestion endpoints, alter production Prometheus/Collectors, or send test metrics into a real tenant solely for lab practice. The content distinguishes capabilities **supported in a version** from capabilities **enabled in a specific deployment**.

## 2. Defining OTLP accurately and the scope Prometheus supports

**OTLP** is an observability data exchange protocol with three common signals: **metrics**, **traces**, and **logs**. OTLP uses transports such as **gRPC** or **HTTP**, with protobuf as the common payload format.

The native Prometheus **OTLP receiver** is currently officially described as **receiving OTLP Metrics over HTTP**. Receiver endpoint on Prometheus server:

```text
POST http(s)://<prometheus-host>:<web-port>/api/v1/otlp/v1/metrics
```

Do not infer that Prometheus becomes a generic OTLP gateway:

- **Do not** treat Prometheus port 9090 as an OTLP/gRPC receiver on port 4317.
- **Do not** send OTLP traces or logs to the metrics endpoint expecting Prometheus to store them.
- **Do not** confuse `/api/v1/otlp/v1/metrics` with `/metrics` serving Prometheus self-metrics.
- **Do not** confuse it with Prometheus Remote Write `/api/v1/write` or vendor-specific receivers.

### Why does Prometheus not open OTLP ingress by default?

Prometheus can run without authentication on its web endpoint. Enabling push ingestion without authorization risks letting any client cause a cardinality explosion, write bad samples, or fill up TSDB. Therefore, the OTLP receiver is **disabled by default**, and Prometheus docs warn it is **not an efficient ingestion path to replace all scraping at large scale**. [Source 1](https://prometheus.io/docs/guides/opentelemetry/)

## 3. Architecture of four metric paths to distinguish

```mermaid
flowchart LR
  A["Prometheus client app"] -->|"Exposes /metrics"| P["Prometheus Server"]
  P -->|"Pull scrape"| A
  B["OTel SDK app"] -->|"OTLP HTTP/gRPC"| C["OTel Collector"]
  C -->|"OTLP/HTTP POST"| O["Prometheus OTLP receiver"]
  O --> T["Prometheus TSDB / PromQL"]
  P -->|"Remote Write push"| R["Remote backend"]
  T --> G["Grafana / Rules / Alerts"]
```

The diagram shows **selectable architectural branches**, not a requirement to simultaneously scrape and push the same metric.

| Flow | Sender / Receiver | Protocol / Path | Notes |
| --- | --- | --- | --- |
| Prometheus scrape | Prometheus actively pulls exporter | GET `/metrics` | Default and recommended collection method |
| OTLP SDK → Collector | SDK sends to Collector | OTLP gRPC `:4317` or HTTP `:4318/v1/metrics` | Collector provides pipelines/batch/filter |
| Collector → Prometheus OTLP | Collector pushes to Prometheus | OTLP/HTTP POST `/api/v1/otlp/v1/metrics` | Requires receiver enabled |
| Prometheus Remote Write | Prometheus/Collector pushes to remote-write receiver | Remote Write protobuf POST `/api/v1/write` on Prometheus if enabled | **Different protocol from OTLP** |
| PromQL | Grafana/query client queries Prometheus | `/api/v1/query` or `/query_range` | Querying, **not ingress** |

Prometheus can still **scrape other targets** when the OTLP receiver is enabled. Enabling OTLP **adds** an ingress path; it does not disable service discovery, relabeling, TSDB, or query server mode.

## 4. Version matrix: what exists since when?

| Prometheus version | Key OTLP milestone | Action |
| --- | --- | --- |
| **Before 2.47** | No documented native Prometheus OTLP Metrics HTTP receiver | Use scrape exporter/Collector or plan an upgrade |
| **2.47+ (2.x)** | Adds **OTLP Metrics HTTP receiver** via `--web.enable-otlp-receiver` | Check minor-version-specific flags/schema |
| **3.0+** | UTF-8 metric/label names in Prometheus; OTLP `translation_strategy` gains corresponding options | Choose naming contract and migrate dashboards with verification |
| **3.1+** | `keep_identifying_resource_attributes` available per Operator compatibility matrix | Retain identifying attributes on `target_info` when needed |
| **3.2+** | `--enable-feature=otlp-deltatocumulative`, **experimental** feature | Enable only when OTLP delta exists and is tested |
| **3.4+** | `convert_histograms_to_nhcb` per Operator compatibility | Evaluate histogram mapping/payloads and queries |
| **3.5+** | `promote_all_resource_attributes`/`ignore_resource_attributes` in config per Operator matrix | Use only with cardinality controls |
| **3.6+** | `promote_scope_metadata` per Operator matrix | Watch scope metadata and labels carefully |
| **3.8+** | Certain label underscore sanitization options per Operator matrix | Enable only when schema and compatibility are clear |

Verification sources: [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver) (noting receiver **new in v2.47**, Delta **new in v3.2**) and [Prometheus Operator API reference](https://prometheus-operator.dev/docs/api-reference/api/) for per-field version thresholds. [Source 1](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver) [Source 2](https://prometheus-operator.dev/docs/api-reference/api/)

**Do not interpret “3.2 supports delta” as delta being enabled by default.** It is an **experimental feature flag**; cumulative remains the standard Prometheus-compatible approach.

### More to know about “v3”

Prometheus 3.x accepts broader UTF-8 names, yet the **current default OTLP translation remains `UnderscoreEscapingWithSuffixes`** for compatibility. Upgrading versions **without changing `translation_strategy`** does not mean `http.server.request.duration` automatically appears in PromQL with dots. [Source 1](https://prometheus.io/docs/guides/opentelemetry/)

## 5. Enabling the receiver in the Prometheus binary: exact flag?

Example **Prometheus server mode in a lab**:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-otlp-receiver
```

Explanation:

- `--web.enable-otlp-receiver`: enables the **HTTP route for OTLP metrics ingestion**.
- `--config.file`: configures scraping, rules, and `otlp:` translation policy if supported by the version.
- `--storage.tsdb.path`: Prometheus server TSDB data/WAL directory.
- `--web.listen-address`: example binds loopback only; in a cluster, bind Pod IP/0.0.0.0 paired with network policies.

**The flag enabling the receiver does not sit under `scrape_configs` and is not `remote_write:`.** It is a process flag; editing `otlp:` in YAML and merely reloading **will not enable** the route if the process lacks the flag.

### Three easily confused flag patterns

```text
CORRECT: --web.enable-otlp-receiver

NOT the OTLP ingress flag name:
  --web.enable-remote-write-receiver
  --enable-feature=otlp-receiver

Specifically for Delta depending on version and only when truly needed:
  --enable-feature=otlp-deltatocumulative
```

The two flags `--web.enable-otlp-receiver` and `--enable-feature=otlp-deltatocumulative` have **different purposes**: the first opens the HTTP route, while the second controls **Delta → Cumulative conversion**.

## 6. Minimal Prometheus configuration — separating CLI and YAML

A **lab** Prometheus server `prometheus.yml` can be:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

**You do not need an `otlp:` block merely to open the route** once the process starts with `--web.enable-otlp-receiver`. With Prometheus 3.x and explicit label requirements, you can add:

```yaml
otlp:
  # Promote only labels serving approved query requirements.
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - k8s.namespace.name
```

This `otlp:` section configures **how OTLP Resource attributes map to Prometheus labels**, not ports/URLs; if a Prometheus 2.x minor release does not recognize a field, `promtool check config` will report an error. [Source 1](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)

### Check version before using flags

```bash
prometheus --version
prometheus --help
promtool check config ./prometheus.yml
```

If `prometheus --help` for your specific binary lacks a flag, **do not copy 3.x manifests onto a 2.x binary**. Read validation output to distinguish a **flag** error from a **YAML schema** error or **runtime network/auth** failure.

## 7. OTLP/HTTP endpoint: what is the full URL?

Suppose Prometheus web listens on `http://prometheus:9090` in a lab network:

```text
Complete OTLP metrics URL:
http://prometheus:9090/api/v1/otlp/v1/metrics

Base OTLP endpoint for client signal auto-append:
http://prometheus:9090/api/v1/otlp

NOT an OTLP metrics endpoint:
http://prometheus:9090/metrics
http://prometheus:9090/api/v1/write
http://prometheus:9090/v1/metrics
```

OTLP metrics use **HTTP POST**, typically `Content-Type: application/x-protobuf` with an `ExportMetricsServiceRequest` protobuf payload; issuing `GET` to the endpoint is not a valid test of metric ingestion. HTTP 404/405 on GET does not prove whether the receiver can ingest payloads.

### Why is `/api/v1/otlp` not the same as `/api/v1/otlp/v1/metrics`?

A base URL can have `/v1/metrics` **automatically appended** by an OTLP exporter. A complete URL may be used **verbatim** by the exporter. Check which category your exact client option falls into; never join paths by guesswork.

## 8. OpenTelemetry SDK: generic endpoint vs per-signal endpoint have different rules

According to the **OTLP Exporter Specification**, both options below can produce the same request URL:

**Option A — Use generic (base) endpoint; client appends `/v1/metrics`:**

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_TRACES_EXPORTER=none
export OTEL_LOGS_EXPORTER=none
```

**Option B — Use metrics-specific endpoint; client uses URL verbatim:**

```bash
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_METRICS_EXPORTER=otlp
export OTEL_TRACES_EXPORTER=none
export OTEL_LOGS_EXPORTER=none
```

**Important caveat to verify:** Prometheus guides contain an example setting `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:9090/api/v1/otlp` with a note that the client appends the path. However, the **OTLP exporter specification** mandates that the **per-signal** variable `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` be used **as-is**, while only the generic `OTEL_EXPORTER_OTLP_ENDPOINT` appends `/v1/metrics`. To avoid implementation ambiguity, this lesson uses **Option B with the full URL** or **Option A with the base URL**, then checks actual network traces/requests. [Source 1](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) [Source 2](https://prometheus.io/docs/guides/opentelemetry/)

### Metric export interval

For SDKs supporting env config:

```bash
# Value in milliseconds: 15000ms = 15s.
export OTEL_METRIC_EXPORT_INTERVAL=15000
export OTEL_SERVICE_NAME=orders-lab
```

Many SDKs default to an export interval around 60s, though behavior depends on language/exporter; do not assume env vars affect an uninstrumented runtime. Use the proper OpenTelemetry SDK and verify data points are actually produced.

## 9. OTLP/gRPC is not Prometheus's native ingress protocol

Many OTel SDKs/Collectors default to **OTLP/gRPC** on `4317`; Prometheus's documented native receiver is **OTLP/HTTP Metrics** on the web port (for example `9090`). If you configure:

```text
otlp/grpc exporter -> prometheus:9090
```

whether TCP connects or not **does not prove the server speaks HTTP/2 gRPC service**. Switch the client/exporter to `http/protobuf` or route through a Collector receiving gRPC and **exporting HTTP** into Prometheus.

```mermaid
flowchart LR
    SDK["OTel SDK"] -->|"OTLP/gRPC :4317"| COL["OpenTelemetry Collector"]
    COL -->|"OTLP/HTTP POST /api/v1/otlp/v1/metrics"| P["Prometheus server"]
    P --> TSDB["TSDB / PromQL"]
```

**Do not** expose port 4317 directly on the Prometheus Pod and think you added native OTLP/gRPC support. A port only works when an actual gRPC server (typically the Collector) is listening.

## 10. Collector configuration: receive OTLP/gRPC then send OTLP/HTTP to Prometheus

Current Collector example, intended for a **staging environment with the Prometheus receiver enabled**:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus:9090/api/v1/otlp
    metrics_endpoint: http://prometheus:9090/api/v1/otlp/v1/metrics
    encoding: proto

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp_http/prometheus]
```

**The two endpoint options on the exporter illustrate how it works**: `endpoint` is the base; `metrics_endpoint` overrides the metrics target with the **complete** URL. On Collectors verified to support it, you can omit `metrics_endpoint` and use only base `endpoint` to auto-append `/v1/metrics`. Per current Collector core, the canonical name is `otlp_http`, while the old alias `otlphttp` is marked deprecated; match the component name to **your installed Collector version**. [Source 1](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md)

### Do not confuse `receivers` and `exporters`

- `receivers.otlp` on the Collector accepts gRPC/HTTP from applications.
- `exporters.otlp_http/prometheus` **pushes to Prometheus**.
- `service.pipelines.metrics` is required for receivers, processors, and exporters to actually participate in the pipeline.
- `processors.batch` reduces HTTP requests and provides buffering; it does not guarantee **zero data loss** if the Collector crashes.
- `memory_limiter` protects Collector RAM, though when the backend overloads it can trigger backpressure/drops depending on queue/retry policy.

Do not use `exporters.prometheus` (which exposes `/metrics` for Prometheus to scrape) as if it were an OTLP/HTTP exporter; likewise, never point `prometheus_remote_write` exporter at `/api/v1/otlp/v1/metrics`—those are **two distinct protocols**.

## 11. Collector should have retries and queues per data requirements

Example additions to `exporters.otlp_http/prometheus` after reviewing version/schema:

```yaml
exporters:
  otlp_http/prometheus:
    endpoint: https://prometheus-ingest.example.invalid/api/v1/otlp
    metrics_endpoint: https://prometheus-ingest.example.invalid/api/v1/otlp/v1/metrics
    encoding: proto
    timeout: 15s
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 10s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 1000
      num_consumers: 4
```

This is a **logical sample**, not production tuning. Queue/retry fields and `queue_size` units can change across Collector releases; validate with the exact `otelcol` binary and exporter docs. Default queues may be RAM-only; to survive restarts, evaluate a **persistent queue storage extension** along with disk/RPO limits.

**Do not set infinite retries to compensate for a Prometheus TSDB that cannot sustain the data rate.** If the receiver handles at most 20k metric points/s while the source continuously emits 50k/s, the backlog grows regardless of queue size.

## 12. How to enable across deployment environments

| Deployment form | Configuration point | Example/check |
| --- | --- | --- |
| Direct binary | Process arg `--web.enable-otlp-receiver` | Inspect actual command-line flags |
| Docker/Compose | `command: ["--config.file=...", "--web.enable-otlp-receiver"]` | Preserve other flags |
| Kubernetes container | `spec.containers[].args` | Must restart Pod to apply flag |
| Prometheus Operator | `Prometheus.spec.enableOTLPReceiver: true` | Supported by CRD/Operator version |
| Prometheus Operator with `spec.otlpConfig` | Receiver enabled by Operator per API reference | Inspect generated flags/actual config |
| Helm chart | Chart-specific values or `extraArgs` | `kube-prometheus-stack` differs from `community/prometheus` chart |

**There is no universal Helm field `enableOTLPReceiver` across all charts.** Read the exact chart version and run `helm template` before deploying.

## 13. Docker/Compose: running an OTLP-enabled Prometheus lab

Abbreviated Compose snippet, **without an actual OTel Collector/exporter**, requiring `prometheus.yml` from section 6:

```yaml
services:
  prometheus:
    image: prom/prometheus:YOUR_PINNED_VERSION
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-otlp-receiver
    ports:
      # Expose web API only on lab loopback.
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus

volumes:
  prometheus-data: {}
```

Replace `YOUR_PINNED_VERSION` with a tested version **at least 2.47**. For containers on the same Compose network, the Collector can use `http://prometheus:9090/api/v1/otlp`. For an SDK running on the host, use `127.0.0.1:9090`.

### Why not bind port 4318 on Prometheus?

`4318` is the typical OTLP/HTTP port for the **Collector**, whereas Prometheus's native HTTP receiver uses the **web listener** managed by `--web.listen-address`. Expose the **proper route on 9090** in the example environment.

### Data durability

`prometheus-data` is a Docker named volume. It preserves TSDB across normal container recreates, but it is **not a backup** and does not protect against volume/disk deletion; retention and snapshots are still needed separately.

## 14. Kubernetes: adding the flag to self-managed Prometheus Pods

In an operations **self-managed** StatefulSet/Deployment:

```yaml
spec:
  template:
    spec:
      containers:
        - name: prometheus
          image: prom/prometheus:YOUR_PINNED_VERSION
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
            - --web.enable-otlp-receiver
          ports:
            - name: web
              containerPort: 9090
```

This is a **Pod template snippet**, missing `volumeMounts`, PVC, readiness/startup probes, securityContext, Service, and NetworkPolicy. Do not apply it verbatim as a complete Kubernetes manifest.

### Service and networking

A ClusterIP Service should only be reachable by authorized Collector namespaces. Ingress/gateways can enforce mTLS/JWT/rate limits; **never expose port 9090 publicly** with the OTLP receiver enabled without auth.

```text
OTel SDK -> Collector:4317/4318
Collector -> Prometheus ClusterIP:9090/api/v1/otlp/v1/metrics
Grafana -> Prometheus query API:9090/api/v1/query
```

**NetworkPolicy:** allow inbound to Prometheus from required Collector Pods/namespaces, outbound from Collector to the Prometheus Service, and separate query/ingest permissions at the gateway if present. A Kubernetes Service does not turn on authentication.

## 15. Prometheus Operator CR: `enableOTLPReceiver` field

When using **Prometheus Operator with a supporting CRD**, for example:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 1
  enableOTLPReceiver: true
  serviceAccountName: prometheus-platform
  # Selectors, storage, and resources must be declared separately.
```

Per the Prometheus Operator API reference, `enableOTLPReceiver` requires Prometheus **>= 2.47.0**. Operator docs also state that configuring `.spec.otlpConfig` **automatically enables the endpoint**. Even so, in initial labs, explicitly setting `enableOTLPReceiver: true` helps readers separate the intent of **enabling ingress** from **label mapping policy**. [Source 1](https://prometheus-operator.dev/docs/api-reference/api/)

### CR for Prometheus 3.x with OTLP labels

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: metrics-platform
  namespace: monitoring
spec:
  replicas: 1
  enableOTLPReceiver: true
  otlpConfig:
    promoteResourceAttributes:
      - service.name
      - service.namespace
      - k8s.cluster.name
    translationStrategy: UnderscoreEscapingWithSuffixes
    keepIdentifyingResourceAttributes: true
```

**Important:** `otlpConfig` uses **camelCase per the CRD**, whereas native Prometheus YAML uses **snake_case** `otlp: promote_resource_attributes`. Never copy `otlpConfig` into `prometheus.yml` or `otlp:` into `spec`. `keepIdentifyingResourceAttributes` requires Prometheus >=3.1; `translationStrategy` requires >=3.0 per the Operator matrix.

### Checking version and reconciliation

```bash
# Inspect CRD schema on an authorized cluster.
kubectl explain prometheus.spec.enableOTLPReceiver
kubectl explain prometheus.spec.otlpConfig

# Read specific CR without modifying the cluster:
kubectl -n monitoring get prometheus metrics-platform -o yaml
```

The Operator reconciles into StatefulSet/flags. If the CR contains a field unsupported by an older Pod/image version, startup may fail. **Check actual process flags/Pod logs and the runtime route**, rather than relying solely on Kubernetes API accepting the CR.

## 16. Helm: chart values differ from Prometheus YAML

Example for **kube-prometheus-stack** if the chart version exposes `prometheus.prometheusSpec.enableOTLPReceiver`:

```yaml
# Excerpt from values.yaml per chart-specific contract.
prometheus:
  prometheusSpec:
    enableOTLPReceiver: true
    otlpConfig:
      promoteResourceAttributes:
        - service.name
        - k8s.cluster.name
```

With the `prometheus-community/prometheus` chart (not kube-prometheus-stack), values typically use `server.extraArgs` and `server.otlp` corresponding to **the specific chart release**. Do not assume `prometheusSpec` exists in every chart.

**Safe workflow:**

1. Verify chart **name, repository, version**, and Operator compatibility.
2. Read `helm show values <chart> --version <version>`.
3. Use `helm template` to verify the rendered `Prometheus.spec.enableOTLPReceiver` or `containers.args`.
4. Inspect generated Service/Ingress/NetworkPolicy; enabling the receiver does not automatically expose or secure the route.
5. Canary in a lab cluster; rollback via GitOps/Helm source-of-truth.

Never manually edit an Operator-managed StatefulSet expecting changes to survive reconciliation.

## 17. Why does `otlp:` in YAML not open the HTTP route automatically?

`prometheus.yml` has multiple configuration sections with distinct roles:

```yaml
# Expresses how received OTLP should be handled — DOES NOT open the port.
otlp:
  promote_resource_attributes:
    - service.name
    - k8s.cluster.name
```

`--web.enable-otlp-receiver` is a **startup option** that decides whether the OTLP route exists.

### Case easily confused with Operator

Operator API states `.spec.otlpConfig` can automatically enable the receiver because **Operator is a controller generating flags** from the CR. That is **Operator behavior**, not what happens when the Prometheus binary reads `otlp:` directly. Keep contexts clear: raw binary, Helm chart, and Operator do not share the same schema.

## 18. Does enabling the receiver mean accepting every OTLP signal?

No. Several URLs must be distinguished:

| URL | Function | Data |
| --- | --- | --- |
| `/api/v1/otlp/v1/metrics` | Native OTLP/HTTP receiver | **Metrics** |
| `/api/v1/otlp/v1/traces` | Not a native Prometheus traces API | **Do not send here** |
| `/api/v1/otlp/v1/logs` | Not a native Prometheus logs API | **Do not send here** |
| `/api/v1/write` | Prometheus Remote Write receiver | Prometheus Remote Write payload |
| `/metrics` | Prometheus exposition/self-scrape | Text/OpenMetrics/Prometheus metrics |
| `/api/v1/query` | PromQL query HTTP API | JSON query response |

If an application instruments traces, logs, and metrics via one SDK, **route signals**:

```text
metrics -> Prometheus OTLP HTTP receiver or metrics backend
traces  -> trace backend/collector (e.g. Tempo/Jaeger)
logs    -> log backend/collector
```

**Do not** send all three to the Prometheus web endpoint just because “it says OTLP”. The Collector is designed to route each signal to its proper backend.

## 19. From OTLP Resource attributes to labels: not all promoted by default

An OTLP Resource may describe:

```text
service.name=orders
service.namespace=checkout
service.instance.id=f92d-example
k8s.cluster.name=prod-hcm
k8s.namespace.name=apps
k8s.pod.name=orders-7d9b4b-mnp12
deployment.environment.name=production
cloud.region=ap-southeast-1
```

This is a **hypothetical example**; `cloud.region` must not be assumed to reflect any learner's real environment.

In Prometheus, a series is identified by `__name__` and its full metric label set. By default, Prometheus **does not promote all resource attributes to labels on every metric**. Instead, it maps `job`/`instance` and provides an info metric `target_info` to hold resource metadata.

### Why should not all attributes be promoted?

- Attributes like Pod UID, container ID, build SHA, and request ID change frequently.
- Every new label multiplies series combinations, increasing TSDB head/WAL and query costs.
- Uncontrolled attributes may hold tenant identifiers or metadata unsuitable for exposure.
- Any label value change alters series identity, causing churn and broken Grafana lines.

**Default strategy:** only promote a set **defined in the metric contract**, driven by questions to answer, query patterns, and cardinality budget.

## 20. `target_info` and `job`/`instance` mapping

According to the Prometheus OTLP guide, if a resource contains `service.name` and/or `service.instance.id`, Prometheus may generate a `target_info` info series:

```text
target_info{
  job="checkout/orders",
  instance="f92d-example",
  k8s_cluster_name="prod-hcm",
  k8s_namespace_name="apps"
} 1
```

Key rules to remember:

- `job` comes from `service.name`; if `service.namespace` exists, it takes the form `namespace/name`.
- `instance` comes from `service.instance.id`.
- Other resource attributes (not promoted) can appear on `target_info`.
- The three identifying resource attrs `service.name`, `service.namespace`, `service.instance.id` are converted into `job`/`instance` and **do not necessarily** remain as direct labels on `target_info` by default.
- If the resource lacks both `service.name` and `service.instance.id`, **no corresponding `target_info` is created** per the docs.

Dotted resource attribute names like `k8s.cluster.name` are typically normalized to `k8s_cluster_name` under the default strategy. [Source 1](https://prometheus.io/docs/guides/opentelemetry/)

### Keeping identifying attributes on the info metric when needed

On supporting versions:

```yaml
otlp:
  keep_identifying_resource_attributes: true
```

This allows `target_info` to also carry `service_name`, `service_namespace`, and `service_instance_id` alongside `job`/`instance`. **Do not mistake this for enabling the OTLP receiver**; it only affects identity metadata.

## 21. Querying resource attributes via `target_info`

Suppose an application metric was mapped by the OTLP receiver to `http_server_request_duration_seconds_count` (exact name depends on conversion; verify first):

```promql
# Metric series and info metric share job/instance.
rate(http_server_request_duration_seconds_count[5m])
* on (job, instance) group_left (k8s_cluster_name)
target_info
```

Meaning: enrich the series with `k8s_cluster_name` from `target_info`. **Only valid when `job`/`instance` are consistently defined** and `target_info` has at most one matching series per identifying label set at evaluation time.

### Limitations of the join

When resource metadata changes and old `target_info` series remain within the lookback window, PromQL may fail with **many-to-many matching** or “multiple matches”. Never delete labels or drop metrics arbitrarily to mask the error. Check identity/staleness and consider using the `info` function.

### The `info` function when experimental features are enabled

In supporting versions:

```promql
info(
  rate(http_server_request_duration_seconds_count[5m]),
  {k8s_cluster_name=~".+"}
)
```

`info` belongs to **PromQL experimental functions** in the relevant versions, requiring `--enable-feature=promql-experimental-functions`. It is **not** required to ingest OTLP metrics; standard joins work without enabling it. [Source 1](https://prometheus.io/docs/guides/opentelemetry/)

## 22. Naming: OTLP uses dots, Prometheus has suffix conventions

An OTel metric named `http.server.request.duration` with unit `s` or `ms` may map to a Prometheus name with `_seconds` (when unit conversion applies), and classic histograms include `_bucket`, `_sum`, `_count`.

Do not guess names from the exporter:

```promql
# Inspect the actual series names after ingestion.
{__name__=~"http_server_request_duration.*"}
```

**Exact metric existence depends on OTel semantic conventions version, unit, metric type, histogram conversion, and translation strategy.** Do not write alerts targeting `http_server_request_duration_seconds_bucket` if the receiver actually stores native histogram samples or UTF-8 dotted names.

### Suffixes are not merely cosmetic

- `_total` typically indicates a Prometheus-style Counter.
- `_seconds` indicates a normalized time unit.
- `_bucket`/`_sum`/`_count` represent a classic histogram.
- Dropping suffixes can cause two OTel metrics with the same name but different units/types to **collide into the same series**.

Therefore, establish a naming contract for PromQL, recording rules, dashboards, and alerts **before changing translation strategy in production**.

## 23. `translation_strategy`: options in Prometheus 3.x

Current Prometheus documents four strategies:

| Strategy | Metric/label name | Unit/type suffix | Risk |
| --- | --- | --- | --- |
| `UnderscoreEscapingWithSuffixes` | Escapes incompatible chars to underscore | **Yes** | Safer compatibility; PromQL name differs from OTel |
| `UnderscoreEscapingWithoutSuffixes` | Similar escaping | **No** | Collisions when metrics differ in unit/type |
| `NoUTF8EscapingWithSuffixes` | Keeps special chars/dots via UTF-8 support | **Yes** | Clients/dashboards must understand UTF-8 names |
| `NoTranslation` | Preserves OTLP name verbatim | **No** | **Experimental**, collision risk / awkward PromQL UX |

The default is **`UnderscoreEscapingWithSuffixes`**, even though Prometheus 3.x can store UTF-8 metric/label names. [Source 1](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)

### Prometheus 3.x example — keeping traditional Prometheus names

```yaml
otlp:
  translation_strategy: UnderscoreEscapingWithSuffixes
  promote_resource_attributes:
    - service.name
    - k8s.cluster.name
```

### Example only when all tooling supports UTF-8

```yaml
otlp:
  translation_strategy: NoUTF8EscapingWithSuffixes
```

**Do not change the production strategy merely to see dots in metric names.** Changing the translator creates **new series names**: existing recording rules, alerts, Grafana dashboards, and dedup logic will break. Perform canary/dual-query migration against a source-of-truth.

## 24. Why can `NoTranslation` cause collisions?

Suppose an OTel application has two instruments:

```text
Name: cache.lookup.duration
Unit: ms
Type: histogram

Name: cache.lookup.duration
Unit: s
Type: histogram
```

If the translator **adds no suffixes and does not distinguish unit/type**, both metrics map to the same `__name__` and labelset, creating duplicate/out-of-order samples or mixed values where PromQL has no idea which unit applies.

### Another risk: downstream tools

Older tooling assumes metric names match `[a-zA-Z_:][a-zA-Z0-9_:]*`. Prometheus 3.x supports broader UTF-8, yet rules/dashboards/query parsers and downstream receivers might not escape names properly.

**Workflow:** export a representative set of metrics (Counter, Gauge, Histogram with units), inspect names/labels after ingest, compare PromQL and recording rules, and only then adjust translation.

## 25. `promote_resource_attributes`: selecting labels with query value

Prometheus 3.x example:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - k8s.namespace.name
    - deployment.environment.name
```

OTel resource attribute names map to Prometheus labels per the translation strategy, typically `service_name`, `k8s_cluster_name`, `k8s_namespace_name`, and `deployment_environment_name`.

### When should you promote?

Promote when the team needs to:

- Query using `{k8s_cluster_name="prod-hcm"}` without joining `target_info`.
- Group by service/namespace in dashboards/Grafana.
- Route alerts by cluster/environment with stable labels.

Do not promote when an attribute has very high cardinality, changes constantly, or contains sensitive data unnecessary for metrics.

### Quantifying cardinality before enabling

```text
100 metric name families
× 20 services
× 3 environments
× 6 pods/service
= 36,000 possible combinations (hypothetical)
```

Adding `request_id` with 100,000 distinct values **per combination** pushes the theoretical combinations into billions—far beyond TSDB budgets. In reality not every Cartesian combination exists; use the formula to **assess risk**, then measure `prometheus_tsdb_head_series`/ingest rate on a canary.

## 26. `promote_all_resource_attributes` is a risky choice

On newer Prometheus versions supporting it (per Operator compatibility **>=3.5**):

```yaml
otlp:
  promote_all_resource_attributes: true
  ignore_resource_attributes:
    - service.instance.id
    - k8s.pod.uid
    - process.command_line
```

**Example only to explain the option, not a production recommendation.** `service.instance.id` still relates to `instance` in resource identity; ignoring it for promotion does not remove all identity in the system.

### Two schema rules

1. `promote_all_resource_attributes: true` **cannot be used alongside** `promote_resource_attributes`.
2. `ignore_resource_attributes` is only used when promote-all is enabled.

Even with an ignore list, any new attribute added by an app immediately becomes a label on **every metric series**, causing unpredictable churn. **Prefer the `promote_resource_attributes` allowlist.**

## 27. OTLP scope metadata and label-explosion risk

OTel metrics also carry **Instrumentation Scope**: instrumentation library name, version, schema URL, and scope attributes. In newer versions:

```yaml
otlp:
  promote_scope_metadata: true
```

Per the Operator matrix, this field requires Prometheus **>=3.6**. It includes scope metadata in series identity via labels; useful if distinguishing metrics emitted by multiple instrumentation libraries, but it can **increase series cardinality**, especially when versions/schemas change.

This field is not required for the SDK to send metrics. Enable it separately only after verifying label impacts and accepting the extra series count.

## 28. OTLP Cumulative and Delta temporality: different quantities

OTLP Metrics can emit:

- **Cumulative temporality:** each Counter point carries the total since instrument start; aligns with Prometheus Counter thinking.
- **Delta temporality:** each point reports the **increment within a single interval**; the sender resets each export cycle.

Illustrative example:

| Interval | Delta requests | Cumulative requests |
| --- | ---: | ---: |
| 00–15s | 10 | 10 |
| 15–30s | 20 | 30 |
| 30–45s | 15 | 45 |

Treating delta values `10,20,15` as a cumulative Counter causes `rate` to miscalculate increments and see false “Counter resets”.

### Compatibility options

1. Prefer **cumulative SDK/exporters** when the pipeline targets Prometheus metrics.
2. If the source only emits delta, pick a version-supported Collector processor/conversion feature, or enable native Prometheus conversion **when version >=3.2 and tested**.
3. Validate reset/start timestamps, Collector restarts, and out-of-order batches; delta-to-cumulative requires **stateful conversion** and is not automatically safe across restarts or load balancing.

## 29. Delta-to-cumulative in Prometheus 3.2+

Prometheus HTTP API reference describes built-in OTel Delta-to-Cumulative conversion, enabled via:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.enable-otlp-receiver \
  --enable-feature=otlp-deltatocumulative
```

**Status: experimental** per docs; do not turn it on as a “fix all” for ingestion issues. If Prometheus pre-3.2 does not recognize the flag, do not invent custom YAML options to substitute for it.

### Risks of stateful conversion

- If multiple Collector replicas send deltas for the same series along different paths, the converter may receive skewed or duplicate intervals.
- Restarting Prometheus/Collector drops state/StartTime, potentially altering cumulative continuity.
- Late, reordered, or duplicate deltas can corrupt cumulative totals even when HTTP requests succeed.
- A mixed **cumulative + delta** pipeline cannot be handled under one naive assumption.

**Benchmark in staging** comparing generated Counters against ground-truth request counts, testing both Collector restarts and Prometheus failover. Do not take a plausible-looking rate chart as proof of accurate counting.

## 30. Out-of-order samples and `storage.tsdb.out_of_order_time_window`

OTLP ingestion is **push-based**, involving batching, retries, load balancing, and multiple collectors. Data points sharing the same labelset may **not arrive in strictly increasing timestamp order**.

Example:

```text
Request A (slow) contains sample @12:00:00
Request B (fast) contains sample @12:00:15

Receiver ingests B first, then A:
  sample @12:00:00 has an older timestamp than the already-ingested sample.
```

Prometheus provides a TSDB option permitting out-of-order samples within a window:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

This is an **example from official docs**, not a default setting required for all traffic. [Source 1](https://prometheus.io/docs/guides/opentelemetry/)

### Why not set 30m on every cluster automatically?

- Wide windows raise memory/disk complexity as Prometheus accommodates out-of-order samples.
- It **does not fix** duplicate labelsets from multiple writers on the same series, wrong start timestamps, or metrics outside retention windows.
- It does not guarantee arbitrarily old samples will be accepted.
- If retry ordering is broken by architecture, fix routing, aggregation, or queue policies first.

**Do not make enabling an OOO window your first step** when errors appear in logs. Verify timestamps, labels, and writer count first, and only size the window to measured delay distributions.

## 31. OTLP Histograms: explicit buckets and exponential histograms

OpenTelemetry has histogram metrics (explicit bucket or exponential) alongside Sum/Gauge data points. Prometheus has classic histogram time series and native histogram samples.

| Source format | How it can be represented | Check |
| --- | --- | --- |
| OTLP explicit buckets | Classic histogram buckets/sum/count per translator | Query `_bucket`/`_sum`/`_count` |
| OTLP exponential histogram | Native histogram when receiver/version supports | Query native histogram sample and `histogram_count` |
| OTLP explicit buckets → NHCB | Depends on new `convert_histograms_to_nhcb` option | Check encoding, schema/compatibility |
| Counter/Gauge | Float time series after conversion | Check type/suffix/labels |

**Do not assume all OTLP histograms produce classic `_bucket` series.** Native histograms use a different representation and dashboards/queries must use the matching functions. Moreover, downstream receivers/backends might not understand native histograms even if local Prometheus can store them.

## 32. `convert_histograms_to_nhcb` on supporting versions

Prometheus 3.x currently offers:

```yaml
otlp:
  convert_histograms_to_nhcb: true
```

Per Operator compatibility, this requires **Prometheus >=3.4**. It converts OTLP explicit-bucket histograms into native histograms with custom buckets where applicable. [Source 1](https://prometheus-operator.dev/docs/api-reference/api/)

**Verify:**

- Receiver version and compatible PromQL native histogram features.
- Whether output metric families keep `_bucket` or switch to native samples, since dashboards may need updates.
- Payload/TSDB costs and whether remote write backends support that histogram type.
- Counter vs Gauge histogram semantics and bucket boundaries.
- Queries like `histogram_quantile(0.95, ...)` are written for the proper representation.

Do not turn this on to “improve accuracy” without benchmarking; conversion changes data representation without adding observations or fixing instrumentation errors.

## 33. Exemplars and trace linkage: not trace ingestion

An exemplar links a metric observation to trace/span identifiers. When OTLP metrics carry exemplars and the receiver/TSDB supports them:

- Prometheus can store exemplars per version policy.
- Grafana can display links to the trace backend **if datasource and trace-id mappings are configured properly**.
- Prometheus **does not become trace storage** just because exemplars contain trace IDs.

### Environment checks

1. The SDK actually emits exemplars inside OTLP Metrics data points.
2. The Collector/exporter does not drop exemplars during conversion.
3. The Prometheus version/flags/storage support ingesting and querying exemplars.
4. Trace IDs are valid and users have permission to query the trace backend.
5. No user secrets/PII are placed into exemplar labels or resource attributes.

**Do not conclude “not seeing exemplars in Grafana” means all OTLP metrics were rejected.** Primary data points may have ingested fine; inspect responses/logs and query each signal separately.

## 34. `up` is not auto-generated for an OTLP push source

In a scrape pipeline, Prometheus generates `up{job=...,instance=...}` for **each scrape target**. With OTLP push over HTTP:

```text
OTLP client ---> POST /api/v1/otlp/v1/metrics
```

There is no corresponding scrape target forcing Prometheus to generate `up` for the OTel app. Thus:

```promql
up{job="orders-lab"}
```

may be **completely empty** even when Prometheus ingests OTel metrics fine. This reflects a difference in **collection mechanism**, not proof the app is down.

### Replace with real freshness metrics

Have the application emit a stable heartbeat gauge (e.g., `otel_application_heartbeat` intentionally instrumented by the team) and check:

```promql
time() - timestamp(otel_application_heartbeat{job="orders-lab"})
```

The metric name is illustrative; verify the exact name after translation. A heartbeat metric **does not replace** independent monitoring of the Collector, application, or endpoint health.

## 35. Ingestion security: OTLP push can fill TSDB

When a metrics ingestion endpoint is exposed, a client can push thousands of arbitrary metric names and labels. Prometheus indexes time series by `__name__` and label sets, so the risk goes beyond HTTP request CPU:

- Sudden spikes in `prometheus_tsdb_head_series`, WAL, and PVC usage.
- Spoofed data corrupting alerts/SLOs if senders are unauthenticated.
- Labels containing internal info/PII exposed through Grafana queries.
- Samples that are too old, duplicate-timestamp, or out of order triggering TSDB rejections.
- I/O contention hurting critical scrape jobs and recording/alerting rules.

### Defense in depth

1. Enable the receiver only for an **approved use case**, never “just for convenience”.
2. Keep Prometheus on a **private network**; never expose the OTLP route publicly.
3. Enforce **TLS/mTLS**, authentication, and authorization at a proxy/gateway or Prometheus web config as appropriate.
4. Enforce **sender/tenant allowlists**, IP/network policies/rate limits, and body size limits at the gateway.
5. Filter risky resource/metric attributes early at the SDK/Collector.
6. Set RAM/CPU/PVC budgets and monitor ingest/series churn/HTTP errors.
7. For heavy multi-tenant push ingest, consider a **backend designed for multi-tenant push workloads** rather than a single shared Prometheus server.

**Do not treat `service.name` or a `tenant` label as an authorization boundary.** Clients can forge resource attribute values; tenant isolation must be enforced at the auth gateway/backend.

## 36. Prometheus web config, reverse proxy, and metric ingestion paths

Prometheus web supports HTTPS/basic auth via `--web.config.file` per docs; in Kubernetes, Ingress/Gateway/API proxies are also common.

### Architecturally safe route example

```mermaid
flowchart LR
    COL["OTel Collector<br/>mTLS client"] --> GW["Ingress / Gateway<br/>AuthN/AuthZ + rate limit"]
    GW -->|"Private HTTP(s) to /api/v1/otlp/v1/metrics"| P["Prometheus server"]
    P --> T["TSDB"]
    Q["Grafana users"] --> AQ["Separate query gateway"] --> P
```

**Do not share an unrestricted token across ingest and query/admin** when the platform can separate permissions. Prometheus web config capabilities differ from gateway policies; choose based on mTLS, OIDC, quotas, and observability stack requirements.

### Secret management

Never commit `Authorization: Bearer <token>` in ConfigMaps, source code, or Markdown lessons run in production. Use Kubernetes Secrets/secret managers, supplying exporter headers/credentials via environment variables or restricted files. Never print tokens in `curl -v`/HTTP traces pasted into tickets.

### Lab

On localhost, bind Prometheus to `127.0.0.1:9090`. In Kubernetes, bind `0.0.0.0:9090` so the Service can reach it, **while NetworkPolicy/Gateway restricts** who can connect. Do not equate loopback binding with a production remote-access solution.

## 37. Protecting data correctness: client identity, duplicates, and HA

Two SDK instances sharing:

```text
service.name=orders
service.instance.id=same-id
metric=orders_processed_total
attributes={status="ok"}
```

produce the same series identity in Prometheus. If both push independently, timestamps/values **collide** or trigger out-of-order errors; this does not “sum across instances”.

### Setting OTel Resource attributes properly

- `service.name`: a stable logical name for the service.
- `service.namespace`: distinguishes service groups when used.
- `service.instance.id`: **unique** per running instance; aligned with instance restart lifecycle.
- `k8s.cluster.name`, `k8s.namespace.name`: align with scraped sources if queried together.

If HA Collector replicas receive the same data, design route/shard ownership or a backend-aware dedup strategy. **Do not simply double Collector replicas and assume accurate HA ingest.**

### Temporal identity

OTLP Sum carries `start_time_unix_nano` and `time_unix_nano`; Counter resets/Collector restarts must be interpreted according to temporality. Never “fix” collisions by assigning a new `instance` per request: that causes massive series churn and hides lifecycle ownership.

## 38. When both scraping and pushing the same metrics

An application might expose `/metrics` (Prometheus client) **and** push an equivalent OTel SDK version via Collector:

```text
App -> /metrics -> Prometheus scrape
App -> OTLP -> Collector -> Prometheus receiver
```

If both paths write to the **same Prometheus TSDB**:

- Identical metric names/labelsets cause **duplicate/out-of-order** errors.
- Differing labels create **two separate series**, causing `sum` dashboards to double count.
- Metric naming and histogram representations across the two paths may **differ**, creating gaps or inconsistent panels.

### Establish a clear source of truth

| Choice | Condition |
| --- | --- |
| **Scrape only** | App/exporter already exposes good Prometheus endpoints, existing SD/PromQL |
| **OTLP/HTTP only** | Need OTel native metric pipeline, controlled Prometheus receiver, and small/suitable throughput |
| **Both paths, partitioned** | Metrics/scopes/tenants are cleanly partitioned with zero overlap |
| **Collector → Remote Write backend** | Need large-scale push via a backend built for ingestion/tenancy rather than overloading single-node Prometheus |

**Do not enable the OTLP receiver just to convert all scrape targets to push.** Prometheus HTTP API docs warn that the OTLP push receiver is not considered an efficient replacement for scraping at scale.

## 39. OTLP Collector vs `prometheus_remote_write` exporter

The same OTel Collector has two ways to push into the Prometheus ecosystem:

**A — Send OTLP to Prometheus's native receiver:**

```yaml
exporters:
  otlp_http/prometheus:
    endpoint: http://prometheus:9090/api/v1/otlp
```

**B — Convert to Prometheus Remote Write:**

```yaml
# DIAGRAM component name depends on Collector distribution/version.
exporters:
  prometheus_remote_write/backend:
    http:
      endpoint: https://remote-write.example.invalid/api/v1/push
```

**Do not treat these two snippets as interchangeable by swapping URLs.** Style B requires the prometheus-remote-write exporter in your Collector distribution and a compatible Remote Write backend/receiver; recent schemas use `http.endpoint` while older ones use `endpoint`. There are limitations regarding temporality, histograms, and metadata when converting OTel to Remote Write—check the exact exporter release notes.

### When to choose which?

- If running a **standalone Prometheus 2.47+** receiving bounded OTel metrics for local querying: A can fit well.
- If running a **long-term backend** supporting Remote Write needing tenant/ingest scaling: B can fit after benchmarking.
- If collecting Prometheus exposition targets from the OTel Collector, use the **appropriate Prometheus receiver/exporter**, not Prometheus's native OTLP receiver.

## 40. Timeouts, batching, retries, and HTTP status codes when sending OTLP

| Symptom | Possible cause | Action |
| --- | --- | --- |
| TCP connect refused | Wrong host/port, Service not listening | Check Prometheus listen address, Service endpoints |
| `404 Not Found` | Wrong route, receiver disabled, reverse proxy rewrite | Check `--web.enable-otlp-receiver` and URL |
| `405 Method Not Allowed` | Sent GET instead of POST, or proxy policy | Use a real OTLP/HTTP exporter |
| `400 Bad Request` | Bad protobuf/content type, invalid temporality/schema | Inspect logs and payload contract |
| `401/403` | Auth token/scope/tenant rejected | Fix credentials/ACL; do not disable auth |
| `413 Payload Too Large` | Body exceeds gateway/receiver limit | Reduce batch/payload, check histogram sizes |
| `415 Unsupported Media Type` | Wrong Content-Type/encoding | Configure `http/protobuf` properly |
| `429 Too Many Requests` | Ingest quota/rate limit | Backoff/quota/reduce traffic |
| `5xx` | Receiver overloaded, TSDB disk full, or proxy error | Fix backend/storage, avoid retry storms |
| HTTP 2xx yet query empty | Translated labels/names, wrong tenant, SDK has no samples | Check raw metric selectors/receiver health |

**This table is a diagnostic guide, not a guarantee every error returns one fixed code**; middleware and versions can alter responses. A GET returning 404/405 does not prove whether a valid OTLP POST will fail or succeed.

### Retry semantics

OTLP exporters can retry transient errors with exponential backoff; certain validation errors are non-retryable. **Do not increase timeouts/retries indefinitely** to hide an under-provisioned receiver, as queues will swell, SDK/Collector memory/disk will come under pressure, and data risks being dropped.

## 41. Sizing batches and queue lifecycles from ingest rate

Suppose the Collector receives `R_in=40,000 metric points/s`, while the Prometheus OTLP endpoint sustainably processes `R_out=30,000/s`.

\[
R_{\text{backlog}}=\max(0,R_{\text{in}}-R_{\text{out}})
=10{,}000\ \mathrm{points/s}.
\]

Over 10 minutes:

\[
B=10{,}000\times600=6{,}000{,}000\ \mathrm{points}.
\]

**Do not try to solve this by setting a 6-million-item RAM queue** and claiming zero data loss: growing queues can OOM the Collector; scale the receiver/backend, reduce series/attributes, or route data to a pipeline engineered for durable storage.

### Batch/retry relationships

- Larger batches reduce request overhead but increase body bytes and per-request latency.
- Larger queues absorb brief spikes but do not increase steady-state receiver capacity.
- More consumers raise concurrency but can introduce **out-of-order** samples for the same series.
- Retries must be bounded and failure classifications monitored.
- Persistent Collector queues require configuring an extension/storage, disk, and separate restore policies.

## 42. Self-metrics: monitoring both Collector and Prometheus receiver

| Side | Example metric/group | Purpose |
| --- | --- | --- |
| Collector receiver | `otelcol_receiver_accepted_metric_points` | Are points being accepted by the Collector? |
| Collector receiver | `otelcol_receiver_refused_metric_points` | Are inputs being rejected? |
| Collector exporter | `otelcol_exporter_sent_metric_points` | Points reported successfully sent? |
| Collector exporter | `otelcol_exporter_send_failed_metric_points` | Are backend sends failing? |
| Collector exporter queue | `otelcol_exporter_queue_size`, capacity | Is the queue nearing capacity? |
| Prometheus TSDB | `prometheus_tsdb_head_samples_appended_total` | Ingestion append rate |
| Prometheus TSDB | `prometheus_tsdb_head_series` | Active series/cardinality |
| Prometheus TSDB | `prometheus_tsdb_head_series_created_total` | Series churn |
| Prometheus HTTP | `prometheus_http_requests_total` or equivalent | HTTP status/path when senders hit the endpoint |
| Kubernetes/host | RSS, CPU, disk free, OOM, PVC usage | Push ingestion pressure |

**All metrics are examples:** Collector v0.x → v1.x and Prometheus 2.x → 3.x may alter names/labels. Before putting queries on dashboards, read actual `/metrics`, splitting by exporter/receiver, route, and instance. Do not equate an empty metric with zero.

### Monitoring PromQL if exposed by your version

```promql
# How many samples/s has Prometheus appended to head?
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Current series count.
prometheus_tsdb_head_series

# Churn over 15 minutes.
increase(prometheus_tsdb_head_series_created_total[15m])

# Collector successfully exporting OTLP metric points, if metrics exist.
rate(otelcol_exporter_sent_metric_points[5m])

# Collector failing to send metric points.
rate(otelcol_exporter_send_failed_metric_points[5m])
```

**Do not demand `rate(prometheus_tsdb_head_samples_appended_total)` equal Collector sent metric points**: other scrape jobs, `target_info` resource metadata, histogram samples, Collector filtering, and exporter retries also affect the count.

## 43. Observing HTTP routes without leaking tokens

Prometheus self-metrics can expose HTTP handler/status counters. Some versions include `handler` and `code` labels; **check your actual instance**:

```promql
# Illustrative; use only if self-metric has these exact labels.
sum by (code) (
  rate(prometheus_http_requests_total{
    handler=~".*otlp.*"
  }[5m])
)
```

Some HTTP instrumentations do not expose expected route labels; an empty query can mean the selector is too narrow, not that HTTP ingestion is absent.

### Additional logs/metrics needed from the Gateway

| Telemetry | Role |
| --- | --- |
| Requests by status, path | Distinguish 404/401/429/500 at the endpoint |
| HTTP request duration p95 | Detect a slow receiver |
| Bytes/request body | Check if batches/Histograms exceed limits |
| Auth failures by client identity | Bad tokens/permissions without logging raw secrets |
| Collector retries/queue | Spot backpressure before Prometheus |
| Prometheus TSDB appends/series | Confirm data entered storage |
| PromQL sample freshness | Confirm queried data is actually recent |

Never use **HTTP 2xx alone** as an ingestion SLO. You also need queried data with the right names/labels/time range and no duplicates or missing samples across exporters.

## 44. Verifying metric names and labels after ingestion

After the exporter sends data successfully, use the **read-only PromQL query API**:

```bash
# Read-only API, run against lab Prometheus.
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=target_info'
```

For service metrics:

```promql
target_info

count by (job, instance) (target_info)

{__name__=~"http_server_request_duration.*"}
```

**These are illustrative selectors only**. If the app does not emit matching resource attributes, `target_info` will be absent; if OTel semantic metric names differ, the regex will return empty. Prefer an **intentionally instrumented test metric** with a known name.

### Label example

```promql
count by (job, instance, k8s_cluster_name) (
  {__name__=~"orders_.*"}
)
```

If `k8s_cluster_name` was not promoted, `group by` will fail to categorize metrics even though the attribute sits on `target_info`. Understand promotion/joins instead of adding redundant metric filters to mask missing labels.

## 45. Lab A — Verify version and capabilities before enabling the receiver

**Goal:** verify the exact binary/flags without touching a production process.

### Setup

One lab Prometheus binary or container image; no OTel app/Collector is needed yet at this step.

```bash
# Inspect the binary you plan to deploy.
prometheus --version
prometheus --help
promtool check config ./prometheus.yml
```

### Interpretation checklist

1. Is version **>=2.47**?
2. Does `--web.enable-otlp-receiver` appear in `--help` of the actual binary?
3. Is `prometheus.yml` valid for that exact version?
4. Do `translation_strategy`, `keep_identifying_resource_attributes`, and `promote_all_resource_attributes` meet verified version thresholds?
5. Are the HTTP listener/port clearly defined?
6. Are auth/network policies and storage budgets in place?

### Expected results

| Case | Conclusion |
| --- | --- |
| Prometheus 2.46 | Lacks the native receiver introduced in v2.47 |
| Prometheus 2.47 with `--web.enable-otlp-receiver` | Can test OTLP/HTTP metrics; watch older config schema |
| Prometheus 3.1 with `translation_strategy` | Can select UTF-8 translation; requires proper flags/config |
| Prometheus 3.2 with `otlp-deltatocumulative` feature | Can **experimentally** test Delta conversion |
| Prometheus 3.8 with newer fields | Only enable fields supported by the actual binary/config parser |

**Do not assume “having the flag” means it is enabled in the running process.** Check runtime args and test the endpoint with a real exporter.

## 46. Lab B — Base endpoint vs full URL without mangled paths

**Prerequisites:** lab Prometheus server with OTLP receiver enabled, an OTel SDK app emitting `orders_processed` or an equivalent test metric.

### Base option

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_METRIC_EXPORT_INTERVAL=15000
```

Expected target URL for metrics:

```text
http://127.0.0.1:9090/api/v1/otlp/v1/metrics
```

### Per-signal option

```bash
export OTEL_EXPORTER_OTLP_METRICS_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://127.0.0.1:9090/api/v1/otlp/v1/metrics
export OTEL_METRICS_EXPORTER=otlp
```

### Comparison

1. Run the exporter with one of the two configs (no need to run both in parallel on the same metric).
2. Use Collector/SDK debug logs **containing no secrets** to verify the actual request URL.
3. Inspect Prometheus HTTP handler/TSDB append metrics.
4. Query the actual test metric.
5. Test the wrong config `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://.../api/v1/otlp` in the **lab** and note SDK-specific behavior; never blindly copy guide snippets without verifying behavior.

**Key takeaway:** generic endpoint auto-appends `/v1/metrics`; **metrics-specific** endpoint uses the URL verbatim per the OTel spec.

## 47. Lab C — Collector receives gRPC then exports OTLP HTTP

**Goal:** connect a gRPC SDK to a Prometheus offering only OTLP HTTP.

### Topology

```text
OTel SDK
  --OTLP/gRPC--> Collector:4317
  --OTLP/HTTP--> Prometheus:9090/api/v1/otlp/v1/metrics
  --query-----> Prometheus:9090/api/v1/query
```

### Practice steps

1. Pick a tested Collector binary/OCI image; verify component name `otlp_http` vs `otlphttp`.
2. Use the Collector config from section 10 in the lab environment, adjusting real hostnames/namespaces.
3. Verify the gRPC receiver listens on 4317 and HTTP exporter targets the right path.
4. Ensure `service.pipelines.metrics` contains the right receiver, processor, and exporter.
5. Start the test application emitting metrics via OTel SDK.
6. Check Collector accepted/sent/failed counters.
7. Query the metric and `target_info` in Prometheus.
8. Stop the receiver **only in the lab** and observe queue/retry/backoff; verify you do not confuse “not sending” with “not generating data”.
9. Restore the receiver; verify data freshness and missing sample windows.

### What not to do

Do not try to enable native gRPC on Prometheus: gRPC is handled solely by the Collector. Do not configure the OTel SDK to push traces/logs into Prometheus's metrics route.

## 48. Lab D — Resource promotion vs `target_info`

**Simulated input:**

```text
service.name=orders
service.namespace=checkout
service.instance.id=instance-a
k8s.cluster.name=lab-hcm
metrics: orders.processed = 10
```

### Config 1 — without promoting `k8s.cluster.name`

Prometheus can still create `target_info` carrying `k8s_cluster_name` if the resource has sufficient identity. The app metric may only carry `job="checkout/orders"`, `instance="instance-a"`, and metric attributes.

Query:

```promql
target_info{job="checkout/orders"}
```

### Config 2 — promote

```yaml
otlp:
  promote_resource_attributes:
    - k8s.cluster.name
```

After config reload/canary and **receiving new samples**, the metric can gain `k8s_cluster_name` directly, creating a **new series labelset**.

**Lesson:** Attribute promotion does not retroactively rewrite labels on previously stored samples. Compare metric coverage and storage/churn before/after the change.

## 49. Lab E — Computing cardinality impact when promoting extra resource labels

Given:

```text
Metric families          = 150
Services                 = 20
Instances/service        = 6
Status values/metric     = 3 (assumed)
Potential total series   = 150×20×6×3 = 54,000
```

Adding a label with **5 independent values per combination**:

\[
S_{\mathrm{new}}\approx 54{,}000\times5=270{,}000.
\]

If the label has 100 values per combination:

\[
54{,}000\times100=5{,}400{,}000.
\]

**Explanation:** This is a Cartesian upper bound. In practice, a given Pod belongs to one cluster/namespace, so correlated labels do not multiply every combination. However, a `request_id` label causes extreme churn; benchmark with real data instead of relying solely on multiplication.

### Question

Should you enable `promote_all_resource_attributes` to avoid managing an allowlist?

**Answer:** No. Any new attribute becomes a label on every metric, driving unbounded TSDB growth, especially in multi-service systems.

## 50. Lab F — Temporality: delta cannot be read as cumulative

An OTel instrument emits:

```text
First 15s   delta=20
Next 15s    delta=30
Next 15s    delta=10
```

### Correct cumulative conversion result

```text
@15s -> 20
@30s -> 50
@45s -> 60
```

If a Collector replays the `@30s` batch **after** `@45s` was ingested, you face ordering issues; if a delta is sent twice, cumulative may double count depending on converter/dedup.

**This paper lab** asks learners to compute cumulative at 45s (**60**) and explain why proper semantics are required instead of running `rate` straight on raw deltas.

### In a real lab

Only test `--enable-feature=otlp-deltatocumulative` on Prometheus >=3.2 with delta metrics, then compare the sum against source ground truth across collector restarts and batch retries.

## 51. Lab G — Verifying receiver enablement via Prometheus Operator

**Prerequisites:** Operator/CRD and authorized lab namespace, Prometheus image >=2.47.

### Steps

1. Run `kubectl explain prometheus.spec.enableOTLPReceiver` to check schema.
2. Inspect the current CR and note version/image.
3. Submit a GitOps/staging change adding `enableOTLPReceiver: true`.
4. If `otlpConfig` is needed, use camelCase names and version-valid fields.
5. Let the Operator reconcile; verify Pod args contain `--web.enable-otlp-receiver`.
6. Verify Pod Ready and Prometheus self-scrape.
7. Verify a test OTLP/HTTP POST from the lab Collector succeeds.
8. Verify metric queries and network policies; roll back the canary upon any unexpected errors/series churn.

### What not to do

Never manually edit the generated StatefulSet, and never flip `enableOTLPReceiver` fleet-wide just to see “an endpoint exists”.

## 52. Lab H — Designing an end-to-end ingestion SLO

**Assumptions:**

```text
OTel metric export interval  = 15s
Collector batch timeout      = 5s
Network + receiver ingest    = 2s (assumed)
Grafana refresh              = 30s
```

A **scheduled maximum-wait model** under **error-free** conditions:

\[
L_{\text{display}}\lesssim15+5+2+30=52\ \mathrm{s}.
\]

However, `52s` is **not a hard upper bound or guaranteed p95**. Batches may flush early, export/scheduler timing and queueing vary, retries/outages add long delays, and Prometheus query lookback can still display stale data after a source dies.

### Acceptance

Emit a heartbeat metric with a timestamp/source value and monitor:

```promql
time() - timestamp(otel_application_heartbeat)
```

alongside **missing series**, Collector queues, HTTP 429/5xx, and Prometheus appends. Sample age must be interpreted accurately depending on whether the exporter/Collector preserves event/source timestamps or assigns scrape/ingest timestamps.

## 53. Runbook A — OTLP endpoint 404 or 405

**Symptom:** SDK/Collector reports `HTTP 404` when sending metrics.

### Verification order

1. Verify Prometheus version **>=2.47** and the right binary instance.
2. Check whether process args include `--web.enable-otlp-receiver`.
3. Check `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`/`OTEL_EXPORTER_OTLP_METRICS_PROTOCOL`, not gRPC.
4. Check the **actual URL** (especially base vs signal-specific).
5. Exact route path: `/api/v1/otlp/v1/metrics`.
6. Is a proxy rewriting the prefix twice or stripping `/api/v1/otlp`?
7. Verify Service/Ingress targets the Prometheus pod, not Grafana/Thanos Query.
8. Distinguish a **GET test** from a real exporter **POST protobuf**.
9. After fixing, query the metric for fresh samples rather than relying solely on HTTP status changes.

**Do not try to fix with `--web.enable-remote-write-receiver`**: that flag opens a **different** receiver/protocol.

## 54. Runbook B — gRPC connection failure / HTTP 415

**Symptom:** Collector `otlp` (gRPC) exporter calls Prometheus 9090, hitting TLS handshake failures or gRPC `UNIMPLEMENTED`.

### Remediation

1. Determine whether the exporter uses `otlp` (gRPC) or `otlp_http` (HTTP).
2. For Prometheus's native receiver, select **HTTP/protobuf**.
3. In Collector: `exporters.otlp_http/...` with base `http(s)://prometheus:9090/api/v1/otlp` or full `metrics_endpoint`.
4. Check HTTP `Content-Type`/encoding; `encoding: proto` per exporter.
5. If gRPC input is required, let the **Collector receive gRPC on 4317** and forward HTTP into Prometheus.
6. Never disable TLS validation to bypass handshake errors; fix CA/server names.
7. Verify receiver 2xx and PromQL data.

**Do not conclude port 4317 must be opened on Prometheus**: 4317 is the convention for Collector's OTLP/gRPC receiver.

## 55. Runbook C — HTTP 2xx yet PromQL sees no data

**Symptom:** Collector `sent_metric_points` rises; Prometheus queries remain empty.

### Pipeline checks

1. Has the SDK instrumented the metric and actually recorded new points?
2. Is the exporter wired into the **metrics pipeline**, not just traces/logs?
3. Are you querying the right Prometheus/tenant/time range (there may be multiple instances)?
4. Did `translation_strategy` rename the metric or add unit/type suffixes?
5. Were Resource attributes promoted, or do they only sit in `target_info`?
6. What `job`/`instance` does the metric carry after OTLP translation?
7. Is the OTel metric type/temporality supported by the receiver in this version?
8. Does Prometheus TSDB report failed appends/out-of-order/duplicate errors?
9. Are Prometheus retention, lookback, and timestamp source dropping too-old/future samples?
10. Query the raw series using the **verified metric name**, not a guessed dashboard regex.
11. Could a load balancer be hitting a different independent Prometheus replica?
12. Record expected counts/labels and compare ingress acceptance against query reality.

### Distinguishing `target_info`

If `target_info` has data while the app metric is missing, investigate instrumentation, translation, type/temporality, or query selectors. If the app metric has data while `target_info` is empty, inspect resource identity `service.name`/`service.instance.id`. Both metric types do not have to appear or disappear together for every workload.

## 56. Runbook D — Out-of-order or duplicate timestamps

**Symptom:** Prometheus logs report out-of-order/duplicate samples; metric points drop or series stall.

### Investigation

1. Identify the exact **metric name + full labelset** and timestamps causing errors.
2. Is the SDK sending cumulative or delta? Are two exporters sending the same series?
3. Do multiple Collector replicas share the same route/shard ownership?
4. Can batches/queues process **out of timestamp order**?
5. Is OTel `service.instance.id` duplicated across instances?
6. Is an app simultaneously **scraping + OTLP pushing** the same metric?
7. Are system clocks, source timestamps, and Collector replays/retries accurate?
8. Is `out_of_order_time_window` enabled, and is there a valid reason?
9. If using Delta conversion, are there duplicate/late deltas or state resets?
10. Fix the underlying identity/order cause, then verify queried data and zero remaining errors.

**Do not strip labels distinguishing replicas/instances** just to make collisions “disappear”. That merges two logical streams into one labelset and worsens corruption.

## 57. Runbook E — Cardinality spike, WAL/TSDB overload after enabling OTLP

**Symptom:** after enabling `promote_all_resource_attributes`, `prometheus_tsdb_head_series`, RSS, disk usage, or compaction latency spikes.

### Analysis

1. Check the rollout timestamp of `otlp:`/Collector changes.
2. Pull growth rates for active series, append rate, and storage bytes.
3. Diff the resource attrs list between old and new configs.
4. Hunt for high-churn labels (`request_id`, `trace_id`, `pod_uid`, build hashes).
5. Inspect actual labels on series, not just total counts.
6. Roll back promote-all to a reviewed allowlist without filtering out SLIs.
7. Evaluate metric views/SDK attribute filtering/Collector transforms upstream of ingest.
8. Monitor series churn and WAL replay after rollout/rollback.

### Why not just enlarge the PVC?

High cardinality first inflates **TSDB head memory and triggers OOM**; adding disk does not cure RAM/CPU/query cost. On every HTTP ingestion batch, TSDB also has to index labels and create series.

## 58. Runbook F — HTTP 429/5xx or slow receiver

**Symptom:** Collector retry queue grows, `send_failed_metric_points` rises, OTLP POST latency spikes.

### Remediation

1. Inspect proxy, ingress, and Prometheus receiver HTTP codes/logs.
2. Check Kubernetes Pod RSS/CPU/PVC/compaction, not just networking.
3. Measure received points/s, exporter sent/s, queue growth, and retries.
4. Verify source rate is **sustainably** below receiver capacity; if not, address capacity/traffic.
5. Trim non-essential metric/resource attributes per the contract.
6. Tune batch size/request frequency if HTTP overhead/body limits are the bottleneck.
7. Tune max consumers/queue/retry carefully; excess concurrency increases OOO errors.
8. If single-node Prometheus cannot keep up, move to a backend built for remote push workloads.
9. During recovery, monitor backlog drain and remote query data continuity.

**Never disable authentication, turn off TLS, or crank up all batch/shard counts simultaneously** to mask quotas/throttling.

## 59. Runbook G — Feature enabled on Operator yet endpoint still returns 404

**Symptom:** `Prometheus.spec.enableOTLPReceiver: true` is accepted by the API, yet the Collector cannot send.

### What to verify

1. Does the current Operator CRD actually define `enableOTLPReceiver`?
2. Is the Prometheus image version >=2.47?
3. Do the generated StatefulSet args contain `--web.enable-otlp-receiver`?
4. Has the Pod finished rolling out/restarting with the new CLI flag?
5. Do Service ports/selectors point to the right Pods?
6. Is a Gateway rewriting paths or stripping prefixes?
7. Does NetworkPolicy permit Collector → Prometheus HTTP port?
8. Is another Prometheus instance without the receiver sitting behind the load balancer?
9. Is an authorization proxy returning 404 to hide the endpoint?
10. Test using a real HTTP/protobuf exporter/SDK, then query the test metric.

### Why not edit the StatefulSet manually?

The Operator reconciles generated resources and will overwrite manual edits. Apply fixes in the **Prometheus CR or Helm values** and inspect Operator logs and schema compatibility.

## 60. Runbook H — Metrics have data, but histogram/quantile or Counter is wrong

### Classification

| Symptom | Questions |
| --- | --- |
| `rate` negative/spiky or empty | Are metrics Delta or Cumulative? Are at least two samples present? |
| Unexpected Counter resets | Did `start_time_unix_nano` change, app restart, or converter lose state? |
| `_bucket` missing | Is the receiver storing native histograms? Different translation strategy? |
| `histogram_quantile` empty | Classic `le` bucket labels or actual native histogram samples? |
| Traces have no links | Were exemplars sent/stored? Is trace backend configured? |
| Sample count differs from Collector | Processor filter, dropped points, `target_info`, data type mapping? |

### Remediation path

1. Pick **one metric instrument** and capture its type, unit, and start/end timestamps.
2. Inspect OTLP payload semantics at the Collector before the receiver.
3. Verify Prometheus version and `otlp-deltatocumulative`/`convert_histograms_to_nhcb` flags.
4. Query actual series names/labels in Prometheus.
5. Compare Counters against ground-truth events, and histogram buckets/count/sum against test inputs.
6. Never average `p95` across multiple services; use proper bucket/native histogram aggregation.
7. When changing translation strategy, plan dashboard/rule migrations and watch series churn.

**Numerical accuracy matters more than a graph “showing a line”.** A metric ingested under the right name can still be wrong if temporality/aggregation/bucket semantics are inconsistent.

## 61. Alerting for receiver health: separating HTTP from final data

A Prometheus server can **evaluate rules on ingested OTLP data itself**, but if that server OOMs or fills disk, rules stop; monitor from an **independent Prometheus or platform monitoring**.

```yaml
groups:
  - name: otlp-ingest-observability
    interval: 1m
    rules:
      - alert: PrometheusTSDBSeriesGrowthUnexpected
        expr: |
          prometheus_tsdb_head_series > 1000000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Active TSDB series exceeded configured threshold"

      - alert: CollectorOTLPSendFailures
        expr: |
          increase(otelcol_exporter_send_failed_metric_points[10m]) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "OTLP Collector exporter has failed metric point sends"
```

**Sample only**: the 1M threshold must match real capacity/budget, self-metric names vary by Collector version, and `send_failed` may reflect retried errors rather than permanently dropped data. Add policies for **missing heartbeats**, queue age/capacity, disk/RSS, and ingestion success ratio.

### Why can self-OTLP metrics over the same path go silent?

If the Collector only exports **its own health metrics** over the exact OTLP path that failed, Prometheus will not receive new metrics to fire alerts when needed most. Maintain an **independent Collector/receiver scrape** or Kubernetes/remote monitor decoupled from the failing ingress path.

## 62. Dashboard for pipeline acceptance

| Panel | Source | Value |
| --- | --- | --- |
| SDK export attempts/failures | SDK logs/metrics (if available) | Is the SDK sending data? |
| Collector accepted/refused metric points | Collector self-metrics | Is the receiver accepting inputs? |
| Collector exporter sent/failed | Collector self-metrics | Are sends to Prometheus failing? |
| Collector queue size/capacity | Collector | Backlog/saturation risk |
| HTTP status/p95 latency | Gateway/Prometheus | Path/auth/protocol/overload |
| TSDB append rate | Prometheus | Are samples being appended? |
| Active/head series | Prometheus | Cardinality |
| Head series created | Prometheus | Label-driven churn |
| Latest sample freshness | PromQL | Can fresh samples be queried? |
| `target_info` by job/instance | PromQL | Resource identity translation |
| Histogram/Counter correctness | Ground-truth test | Are semantics accurate? |
| PVC/disk/RSS | Kubernetes | Is push ingestion overloading local Prometheus? |

**Do not put up a single “OTLP HTTP 2xx” panel and call it an SLO.** End-to-end verification must check **sender → Collector → receiver → TSDB → PromQL** plus behavior under retries/HA.

## 63. Version upgrades: changes requiring canary testing

Suppose a team wants to move **2.47.x → 3.x**:

1. Review Prometheus 3.x release notes and TSDB/WAL compatibility/rollback behavior.
2. Run `promtool check config` with the target binary before rollout.
3. Document current naming contracts, query families, `target_info`, and resource attrs.
4. If changing `translation_strategy`, identify **new series names and labelsets**.
5. If enabling Delta conversion, pick a test metric and verify accuracy across restarts.
6. If enabling NHCB conversion, check histogram representation and downstream queries/backends.
7. Check Prometheus Operator CRD/Helm values field availability.
8. When canarying behind an ingress/load balancer, route test traffic **only to the canary** to avoid mixing 2.x and 3.x behaviors.
9. Measure queues/retries/HTTP statuses, TSDB series churn, and data gaps.
10. Prepare a rollback strategy understanding **new data formats may be incompatible with older binaries**.

**Do not change all options at once**; swapping binary, translator, scope metadata, promote-all, and delta conversion simultaneously makes root-causing data loss very difficult.

## 64. Decision guide: when to use the native OTLP receiver?

| Need | Native Prometheus OTLP receiver? | Appropriate design |
| --- | --- | --- |
| Small OTel app metrics wanting direct Prometheus queries | **Can fit well** | OTLP/HTTP + controlled ingress + TSDB budget |
| OTel SDK uses gRPC | Not directly | Collector receives gRPC, converts to HTTP |
| Traces/logs | No | Dedicated traces/logs backends |
| Scraping traditional exporters | No need to enable OTLP | `scrape_configs` and SD |
| Multi-million-series push ingest with multi-tenancy | **Not the default choice** | Dedicated ingestion/tenancy backend + Collector |
| Need remote write from Collector | Different protocol | PRW exporter + compatible receiver |
| Sending metrics from multiple HA collectors | Conditionally | Identity, ordering, dedup, retry design |
| Need multi-day historical backfill | Not by default | Separate migration/backfill pipeline |
| Only need to adjust scrape target labels | Unrelated directly | Target/metric relabeling for scrape |
| Need OTel resource attr enrichment | Yes | `otlp:` promotion/`target_info` per version |

**There is no single all-purpose “Prometheus OTLP mode”.** A process flag opens the route, YAML governs translation, Collector/SDK handles transport and pipelines, while storage/HA/security remain operational responsibilities.

## 65. Knowledge-check exercises (30 questions with answers)

### Exercise 1 — Since which version was the native OTLP receiver added to Prometheus?

**Answer:** Prometheus **2.47** per the HTTP API reference. Requires a binary supporting `--web.enable-otlp-receiver`.

### Exercise 2 — Is the OTLP receiver enabled by default?

**Answer:** **No.** Because Prometheus web APIs can run unauthenticated, the receiver is off by default and must be deliberately enabled.

### Exercise 3 — Flag to enable the native OTLP Metrics receiver?

**Answer:** `--web.enable-otlp-receiver`. Do not confuse with `--web.enable-remote-write-receiver`.

### Exercise 4 — OTLP metrics URL?

**Answer:** `/api/v1/otlp/v1/metrics` on the Prometheus web listener, over HTTP POST.

### Exercise 5 — Is Prometheus's native receiver OTLP/gRPC or OTLP/HTTP?

**Answer:** **OTLP/HTTP Metrics**. For gRPC clients, use a Collector receiving gRPC and exporting HTTP.

### Exercise 6 — Sending OTLP logs and traces to Prometheus?

**Answer:** Prometheus's native OTLP receiver only ingests metrics; traces/logs must go to their appropriate backends.

### Exercise 7 — Does adding `otlp:` to `prometheus.yml` automatically open the route?

**Answer:** **No** for self-managed binaries. `otlp:` configures translation/resource mapping; you need the CLI flag. With Operator, `spec.otlpConfig` may auto-generate the flag per controller contract.

### Exercise 8 — Why do per-signal endpoints easily cause 404s?

**Answer:** Per the OTel spec, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` is used **as-is**; setting base `/api/v1/otlp` without `/v1/metrics` sends requests to the wrong URL.

### Exercise 9 — How do you use the generic endpoint?

**Answer:** `OTEL_EXPORTER_OTLP_ENDPOINT=http://prometheus:9090/api/v1/otlp` with `http/protobuf`; the SDK auto-appends `/v1/metrics` when no per-signal endpoint is set.

### Exercise 10 — What is port 4317 used for?

**Answer:** **OTLP/gRPC** convention typically on the Collector; not a native Prometheus OTLP/gRPC listener.

### Exercise 11 — What is port 4318 used for?

**Answer:** **OTLP/HTTP** convention on the Collector; Prometheus's native endpoint in examples uses web port **9090**.

### Exercise 12 — Does Prometheus 3.x automatically preserve dots in OTLP metric names?

**Answer:** Not by default. Default `translation_strategy` is typically `UnderscoreEscapingWithSuffixes` despite 3.x UTF-8 support.

### Exercise 13 — Is `NoTranslation` safe as a default?

**Answer:** **No.** Experimental and carries risk of name/unit/type collisions, affecting PromQL/tooling.

### Exercise 14 — How do `service.namespace` and `service.name` affect `job`?

**Answer:** `job` may become `<namespace>/<name>`; `instance` comes from `service.instance.id`.

### Exercise 15 — What is `target_info` used for?

**Answer:** Holds OTel resource metadata not promoted to metric labels; can be joined via `job`/`instance`.

### Exercise 16 — Does `target_info` always exist?

**Answer:** No. If both `service.name` and `service.instance.id` are absent, Prometheus does not generate the corresponding info series per the guide.

### Exercise 17 — What are the risks of promoting all resource attributes?

**Answer:** Increased cardinality/series churn, WAL/TSDB/memory cost, metadata exposure risk, and out-of-order collisions.

### Exercise 18 — Using `promote_all_resource_attributes` with `promote_resource_attributes`?

**Answer:** Cannot be configured simultaneously under the current schema. Prefer a specific allowlist.

### Exercise 19 — How do Delta and Cumulative differ?

**Answer:** Delta records increments over a single interval; Cumulative records totals since start. Prometheus Counter/`rate` semantics fit Cumulative.

### Exercise 20 — In which version is Delta conversion enabled?

**Answer:** Prometheus **3.2+** with `--enable-feature=otlp-deltatocumulative`, **experimental**.

### Exercise 21 — Why must Delta conversion be tested across restarts?

**Answer:** Conversion holds state/start time; when the process/Collector restarts or deltas replay, state continuity/duplicates can break.

### Exercise 22 — When should `out_of_order_time_window: 30m` be used?

**Answer:** Only when measured late samples must be accepted on supporting versions; it does not fix identity collisions and is not required for every OTLP pipeline.

### Exercise 23 — Version requirement for `convert_histograms_to_nhcb`?

**Answer:** Per Operator compatibility, **Prometheus >=3.4**. Verify output histogram representation before changing PromQL.

### Exercise 24 — `up{job="orders"}` is empty even though OTLP metrics arrive?

**Answer:** Normal when `orders` is purely a **push source**; `up` is auto-generated for **scrape** targets.

### Exercise 25 — HTTP 2xx yet PromQL metric is empty; what to investigate?

**Answer:** Did SDK generate points? Collector metrics pipeline? Right endpoint/tenant? Translator renamed/suffixed? Resource promotion? TSDB append errors/timestamps? Query window? Query verified raw metric.

### Exercise 26 — Two Collector replicas sending the same labelset/timestamps?

**Answer:** Risk of duplicates/out-of-order, not automatic HA dedup. Design explicit identity/sharding/ordering/replication.

### Exercise 27 — Should you both scrape and OTLP push the same metric?

**Answer:** No, unless partitioned/labeled/deduped. Easily causes double counting or collisions; define a source of truth.

### Exercise 28 — Which Kubernetes Operator field enables the receiver?

**Answer:** `Prometheus.spec.enableOTLPReceiver: true`. `spec.otlpConfig` uses camelCase mapping and may auto-enable the receiver per Operator behavior; version must match.

### Exercise 29 — Does standalone Prometheus scale infinitely for push?

**Answer:** No. Prometheus HTTP API warns the OTLP receiver is not an efficient ingest path to replace large-scale scraping; size carefully and consider dedicated backends.

### Exercise 30 — Does full acceptance require PromQL verification?

**Answer:** Yes. Verify **SDK → Collector → HTTP receiver → TSDB → PromQL** with right names/labels/timestamps/semantics, not just 2xx or Pod Ready.

## 66. Version-aware OTLP receiver acceptance checklist

### Capability and activation

1. Verified running Prometheus binary is **>=2.47**?
2. `prometheus --help` lists `--web.enable-otlp-receiver`?
3. Separated the flag enabling the HTTP receiver from `otlp:` YAML config?
4. Verified the receiver was **disabled by default** before enabling?
5. Understood the native receiver accepts **OTLP Metrics over HTTP** only?
6. Did not confuse Collector's OTLP/gRPC 4317 with Prometheus's web port?
7. Did not confuse `/api/v1/otlp/v1/metrics` with `/metrics` and `/api/v1/write`?
8. Not sending OTLP traces/logs to Prometheus's metrics route?
9. Ran `promtool check config` with the exact binary/schema?
10. After changing CLI flags, rolled out/restarted and checked actual runtime args?

### SDK and Collector transport

11. `OTEL_EXPORTER_OTLP_PROTOCOL` or `_METRICS_PROTOCOL` set to `http/protobuf`?
12. `OTEL_EXPORTER_OTLP_ENDPOINT` uses the proper **base** `/api/v1/otlp`?
13. `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` uses the **full** `/api/v1/otlp/v1/metrics`?
14. Tested the actual POST URL instead of just GETting the endpoint?
15. Verified the SDK/runtime actually instruments and exports data points?
16. Export interval aligns with latency/SLO and payload limits?
17. Collector receivers enabled gRPC/HTTP on the right ports if used?
18. Collector exporter component name matches **version/distribution**?
19. `service.pipelines.metrics` references the right receiver/processors/exporter?
20. Did not confuse `otlp_http` and `prometheus_remote_write` exporters?
21. Batch/timeout/retry/queue sized and measured in staging?
22. Not relying on oversized retries/queues to mask unsustainable receiver throughput?

### Configuration and version compatibility

23. Documented permitted Prometheus 2.47 vs 3.x features?
24. If using `translation_strategy`, Prometheus >=3.0 and parser accepts it?
25. If using `keep_identifying_resource_attributes`, verified >=3.1?
26. If using Delta conversion, verified >=3.2 and **experimental** status?
27. If using `convert_histograms_to_nhcb`, verified >=3.4?
28. If using promote-all/ignore-resource, verified >=3.5?
29. If using `promote_scope_metadata`, verified >=3.6?
30. If using label underscore sanitization options, verified >=3.8?
31. Distinguished snake_case `prometheus.yml` from camelCase Operator CR?
32. If using Helm, rendered the exact chart and verified resulting CR/args?
33. Not modifying Operator-generated StatefulSets as source-of-truth?
34. Checked Collector version before using new retry/queue schemas?

### Semantic correctness

35. `service.name`/`service.instance.id` have consistent, non-colliding identities?
36. `job`/`instance` mapping verified on actual series?
37. `target_info` queried and any absence properly explained?
38. Resource attrs promoted via a reviewed allowlist?
39. Not promoting unnecessary request ID/trace ID/Pod UID across all metrics?
40. Default `translation_strategy` and naming suffixes documented in contract?
41. Not enabling `NoTranslation` without testing collisions/UTF-8 tooling?
42. When changing translators, prepared migration for recording rules/Grafana panels?
43. For Counters, confirmed whether source is Cumulative or Delta?
44. Tested Delta conversion across restarts, replays, and out-of-order behavior?
45. Verified classic/native/NHCB histogram representation?
46. Confirmed trace backend and access rights for exemplars if needed?
47. Not relying on scrape target `up` to monitor an OTLP push source?
48. Dedicated heartbeat/freshness and expected series inventory exist?

### Security, performance, and operations

49. Receiver route is never exposed publicly without auth/TLS/rate limits?
50. Gateway/Prometheus web config enforces proper client/tenant scope?
51. Credentials/secrets never appear in URLs, labels, or logs?
52. Body/batch/quota/CPU/RAM/PVC limits enforced for ingestion?
53. Monitoring Collector accepted/refused/sent/failed points?
54. Monitoring exporter queues, retries, and backpressure?
55. Monitoring Prometheus TSDB appends, head series/churn, and disk?
56. HTTP status/p95 latency collected on the proper route?
57. Procedures exist to diagnose 404, 415, 401, 429, and 5xx by root cause?
58. Independent meta-monitoring exists if the OTLP path itself breaks?
59. HA collectors/source identity designed to handle duplicates/OOO?
60. Policy prevents duplicate ingestion across scrape and OTLP push?
61. Benchmarked receiver capacity before sending large data volumes?
62. Rules/alerts watch for **missing series** rather than only querying existing ones?
63. Tested failover/restart and data continuity in the lab?
64. Rolling upgrade/rollback plan accounts for TSDB format/series name changes?
65. Accepted the **full data path from SDK to PromQL**, not just 2xx endpoints?

## 67. Summary: enable OTLP per version, verify the full data path

**Prometheus can ingest OTLP Metrics over HTTP starting in v2.47**, though the receiver **is not enabled automatically**. For raw Prometheus binaries, pass `--web.enable-otlp-receiver`; for Prometheus Operator, use `spec.enableOTLPReceiver` (or `spec.otlpConfig` per controller behavior), then inspect generated process args. The ingestion URL is `/api/v1/otlp/v1/metrics`; OTLP/gRPC is **not** a native Prometheus endpoint and can be bridged via an OpenTelemetry Collector converting to HTTP.

Enabling is more than flipping one switch:

```text
OpenTelemetry SDK / metric instruments
  -> OTLP HTTP or gRPC
  -> [Collector pipeline/batch/retry (optional)]
  -> OTLP/HTTP POST /api/v1/otlp/v1/metrics
  -> Prometheus OTLP metric translation
  -> TSDB append / WAL / cardinality
  -> PromQL / Recording & Alerting rules / Grafana
```

To keep data **semantically accurate and fresh**:

- Choose **base endpoint vs per-signal endpoint** per the OTel specification, avoiding one URL for both variables.
- Design stable `service.name`, `service.instance.id`, `job/instance`, and `target_info`.
- Use `otlp.promote_resource_attributes` selectively to control cardinality.
- Confirm translation strategy before writing alerts/queries; Prometheus 3.x supports UTF-8 yet **does not preserve dots in OTel metric names by default**.
- Verify Counter Cumulative/Delta, histogram type, and OOO/duplicate behavior for your **exact version**.
- Protect the receiver with network/auth/TLS/rate limits; measure queues, TSDB appends, disk, and query freshness.

**Definition of done** is not “Pod Ready”, “flag set”, or “HTTP 2xx”, but **real requests from a valid OTel SDK/Collector accepted, TSDB storing samples with accurate names/labels/timestamps, PromQL returning correct data, and operations alerted on errors/missing data**.

### Official references to cross-check by version

- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — HTTP API: OTLP receiver (new in v2.47), Delta (new in v3.2)](https://prometheus.io/docs/prometheus/latest/querying/api/#otlp-receiver)
- [Prometheus — Configuration reference: otlp, translation_strategy, resource promotion](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Command-line flags: web.enable-otlp-receiver, feature flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Feature flags: experimental PromQL and OTLP features](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — Storage: TSDB, WAL, out-of-order, and cardinality](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Querying basics: PromQL, labels, UTF-8 names](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — UTF-8 metric and label names guide](https://prometheus.io/docs/guides/utf8/)
- [Prometheus Operator — API reference: enableOTLPReceiver and otlpConfig version matrix](https://prometheus-operator.dev/docs/api-reference/api/)
- [OpenTelemetry — OTLP exporter specification: base vs per-signal endpoint URLs](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
- [OpenTelemetry — OTLP metrics export to Prometheus](https://opentelemetry.io/docs/compatibility/prometheus/otlp-metrics-export/)
- [OpenTelemetry — Collector configuration: receivers, processors, exporters, pipelines](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — OTLP HTTP exporter canonical name, metrics_endpoint](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md)
- [OpenTelemetry — Prometheus and OpenMetrics interoperability overview](https://opentelemetry.io/blog/2024/prom-and-otel/)
- [Prometheus — Remote Write tuning: when choosing an alternative ingestion design](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model for HTTP endpoints](https://prometheus.io/docs/operating/security/)
