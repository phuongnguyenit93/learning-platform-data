# Push Exporting and Pull Collection

The OpenTelemetry Metrics SDK supports multiple ways to move measurements out of an application process. With **push**, the SDK actively exports data periodically to a Collector or backend. With **pull**, the application or Collector exposes a metrics endpoint for Prometheus or a collection system to call and read data on a scrape schedule. The two models differ in who initiates collection, how instances are discovered, and how temporary destination unavailability is handled.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, a Java/Spring Boot application can pair `PeriodicMetricReader` with an OTLP exporter to push metrics, or use a Prometheus exporter to expose a scrape endpoint. OpenTelemetry Collector can receive OTLP pushes, scrape Prometheus endpoints itself, or expose a metrics endpoint for Prometheus to scrape further downstream. This lesson covers those flows, configuration, architecture choices, and operational checks.

## 1. The Metric Pipeline and the Role of MetricReader

Applications record measurements into instruments such as Counter, Histogram, UpDownCounter, or observable instruments. The SDK applies Views and aggregations to produce metric data. `MetricReader` controls when data is collected and how it leaves the SDK.

A metrics pipeline typically includes:

1. **Instrument:** receives measurements from application code or observable callbacks.
2. **View and aggregation:** selects attributes, aggregation, and how data is combined.
3. **MetricReader:** determines when to collect and hands data to an exporter or endpoint.
4. **Exporter/endpoint:** converts data into a format and protocol supported by the receiver.
5. **Collector/backend:** ingests, processes, stores, and visualizes metrics.

```mermaid
flowchart TD
    A[Application instruments] --> B[OpenTelemetry Metrics SDK]
    B --> C[Views and aggregation]
    C --> D[MetricReader]
    D --> E[Push: PeriodicMetricReader]
    D --> F[Pull: PrometheusHttpServer]
    E --> G[OTLP MetricExporter]
    G --> H[OpenTelemetry Collector]
    F --> I[Prometheus scraper]
```

`MetricReader` is the key boundary between recording measurements and collecting data. `PeriodicMetricReader` collects on a schedule and calls an exporter. `PrometheusHttpServer` provides a scrape endpoint and acts as a reader for the SDK; when a scraper sends a request, the endpoint collects data and returns the exposition format Prometheus understands.

## 2. Push: Application Actively Exports Metrics

In the push model, the application or SDK actively sends metrics to a configured destination. In OpenTelemetry Java, the common approach combines `PeriodicMetricReader` with a `MetricExporter`, such as OTLP/gRPC or OTLP/HTTP.

```mermaid
sequenceDiagram
    participant App as Java/Spring Boot
    participant Reader as PeriodicMetricReader
    participant Exporter as OTLP MetricExporter
    participant Collector as OpenTelemetry Collector
    participant Backend as Metrics backend
    App->>Reader: Record measurements
    Note over Reader: Collection interval reached
    Reader->>Exporter: Export MetricData
    Exporter->>Collector: OTLP request
    Collector->>Backend: Process and export
```

The application controls the endpoint, protocol, and export interval. The Collector is usually the receiving hop close to the application; the Collector then handles batching, resource attributes, filtering, or routing before sending to the backend.

### 2.1. Configuring OTLP push in Java

Example using OTLP/gRPC and `PeriodicMetricReader`:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

This example configures the provider when the application manages the SDK directly. `resource` should include attributes such as `service.name`, `service.version`, `deployment.environment.name`, and `service.instance.id` appropriate for the deployment. A 30-second interval is illustrative only; choose the interval based on desired update latency, traffic, and export cost.

If the application uses a Spring Boot starter or Java agent that already manages `SdkMeterProvider`, do not create a competing provider. Configure the exporter and interval using properties supported by your starter/agent version, or use the corresponding extension APIs.

### 2.2. Configuring via environment variables

With SDK autoconfigure or distributions supporting standard properties, OTLP can be configured as:

```bash
OTEL_METRICS_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Some distributions allow configuring the metrics endpoint separately via signal-specific properties. Check your exact version and initialization mechanism. OTLP/gRPC typically uses port `4317`; OTLP/HTTP protobuf typically uses port `4318` with protocol `http/protobuf`. Endpoint and protocol must match an enabled receiver on the Collector.

### 2.3. Advantages and limitations of push

**Advantages:**

- Applications only need outbound connections to the Collector; no inbound scrape endpoint needs to be opened.
- Fits environments with difficult instance discovery, NAT, short-lived containers, or serverless workloads.
- Can centralize ingestion at a nearby Collector before routing to backends.
- Export schedule is controlled by the application rather than Prometheus scrape schedules.

**Limitations:**

- Applications must know the endpoint and handle connection/export errors.
- Many instances pushing simultaneously can place heavy load on the Collector if intervals and volume are not sized properly.
- When the Collector or network is disrupted, exports can time out or fail; the SDK reader is not an infinitely durable storage queue.
- Data is only sent at collect/export intervals; long intervals delay arrival at the backend.

## 3. Pull: Collection System Actively Scrapes an Endpoint

In the pull model, the application exposes a metrics endpoint. Prometheus or the Collector sends requests to the endpoint on a scrape schedule, receives the data, and stores or forwards it. The application does not actively push metric batches to the backend.

```mermaid
sequenceDiagram
    participant App as Java/Spring Boot metrics endpoint
    participant Scraper as Prometheus / Collector
    participant Store as Metrics backend
    Note over App: Instruments record measurements
    Scraper->>App: GET /metrics
    App-->>Scraper: Prometheus exposition data
    Scraper->>Store: Store or forward samples
```

In OpenTelemetry Java, `PrometheusHttpServer` can provide an endpoint for Prometheus to scrape directly. In the Collector pull model, the Collector uses a Prometheus receiver to scrape the application's endpoint and can then forward data over OTLP.

### 3.1. Exposing a Prometheus endpoint from the Java SDK

Example registering `PrometheusHttpServer` as a MetricReader:

```java
PrometheusHttpServer prometheusReader = PrometheusHttpServer.builder()
    .setHost("0.0.0.0")
    .setPort(9464)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(prometheusReader)
    .build();
```

This exporter opens a metrics endpoint, typically at `/metrics`, for scrapers to read data using the Prometheus protocol. The application must declare a Prometheus exporter dependency compatible with its OpenTelemetry SDK version. In production, expose the endpoint only on required interfaces/networks and apply appropriate network policies, firewalls, or access controls.

Example Prometheus scrape config:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api:9464
```

`static_configs` fits simple examples. In Kubernetes or autoscaling environments, use service discovery or an appropriate discovery mechanism so Prometheus finds active instances accurately.

### 3.2. Advantages and limitations of pull

**Advantages:**

- The collection system controls the scrape schedule and can assess which targets are reachable.
- Easy to detect unreachable instances via scrape status/target health.
- Individual applications do not need to know the final backend address.
- Fits long-lived services with stable, discoverable endpoints.

**Limitations:**

- The scraper must reach the endpoint; NAT, firewalls, service discovery, and network policies can add friction.
- Instances living shorter than the scrape interval may terminate before being scraped.
- Each scrape sends an HTTP request to the application; scraping too frequently or concurrently can add load.
- Metrics endpoints must be protected because they can reveal topology, operation names, and operational details.

## 4. Distinguishing PrometheusHttpServer, Prometheus Receiver, and Prometheus Exporter

Prometheus component names in the OpenTelemetry ecosystem are easy to confuse. They sit at different places in the pipeline:

| Component | Location | Role | Collection direction |
|---|---|---|---|
| `PrometheusHttpServer` in Java SDK | Application | Exposes SDK metrics via an HTTP endpoint | Prometheus scrapes application |
| Collector `prometheus` receiver | Collector | Scrapes Prometheus endpoints of applications or other systems | Collector pulls from targets |
| Collector `prometheus` exporter | Collector | Exposes Collector pipeline metrics as a Prometheus endpoint | Prometheus scrapes Collector |
| Collector `otlp` receiver | Collector | Receives metrics pushed by applications via OTLP | Application pushes to Collector |
| Collector `otlp` exporter | Collector | Sends metrics from pipeline to an OTLP backend | Collector pushes to backend |

Prometheus receiver and Prometheus exporter are two distinct components. The receiver scrapes targets and feeds metrics into a Collector pipeline. The exporter exposes post-pipeline metrics for another Prometheus server to scrape. Check whether your Collector distribution includes the required component; some components are only available in contrib or custom distributions.

## 5. Using the Collector as an Intermediary

The Collector decouples how applications emit metrics from the storage backend. Two main deployment patterns are common.

### 5.1. Application pushes OTLP to Collector

The application exports OTLP to the Collector. The Collector receives via an OTLP receiver, processes, and exports to the backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is a skeleton configuration illustrating the flow; TLS certificates, authentication, retries, and endpoints must be configured for your actual backend. Do not bind receivers to all interfaces unnecessarily. Protect OTLP ingestion ports with network policies and appropriate authentication.

### 5.2. Collector scrapes application endpoint

The Collector can use the Prometheus receiver to scrape the application's endpoint. Then the pipeline can export OTLP to the backend:

```yaml
receivers:
  prometheus:
    config:
      scrape_configs:
        - job_name: checkout-api
          scrape_interval: 15s
          static_configs:
            - targets: ["checkout-api:9464"]

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [prometheus]
      processors: [batch]
      exporters: [otlp/backend]
```

In real environments, use proper service discovery rather than a static target list if instances change frequently. The Prometheus receiver must be supported by the deployed Collector build, and the Collector must be able to reach the scrape endpoint under network policies.

### 5.3. Prometheus scrapes Collector endpoint

Another option is for applications to push OTLP to the Collector, and then the Collector exposes a metrics endpoint using the Prometheus exporter for Prometheus to scrape:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:

exporters:
  prometheus:
    endpoint: "0.0.0.0:9464"

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

In this topology, applications still push OTLP to the Collector; Prometheus pulls data from the endpoint exposed by the Collector. This combines both directions at two separate boundaries. Do not confuse this with Prometheus scraping each application's endpoint directly.

## 6. Choosing Push or Pull?

Neither model is universally better across all environments. The decision depends on workload lifecycle, network topology, discovery mechanisms, security requirements, and the backend system.

| Condition | Push fits better when | Pull fits better when |
|---|---|---|
| Network | Applications only allow outbound traffic | Scraper can reach application endpoints |
| Discovery | Instances churn rapidly or are hard to discover | Stable service discovery exists |
| Workload | Short-lived jobs, batch tasks, serverless | Long-running services |
| Schedule control | Application needs to export on its own interval | Collection platform needs to govern scrape intervals |
| Health | Monitor export/receiver errors | Monitor target scrape success/failure |
| Infrastructure | Collector endpoint sits close to applications | Prometheus or Collector scraper manages targets |

Questions to answer before deciding:

1. Do instances live long enough to be scraped?
2. Can the collection system discover and reach every instance?
3. Do network policies allow inbound scraping or only outbound OTLP?
4. Is a centralized Collector gateway needed?
5. How much metric latency is acceptable?
6. When the Collector/backend is unreachable, how should applications handle export failures?
7. How can metrics endpoints be secured and access-controlled?

## 7. Temporality and Data Semantics on Export

The OpenTelemetry Metrics SDK can export metric data with aggregation temporality such as cumulative or delta depending on instrument, reader, and exporter support. This is a property of the metric data, not synonymous with push or pull:

- **Cumulative:** data points represent cumulative totals since the start of the data series.
- **Delta:** data points represent changes within a time interval.

Push does not inherently imply delta, and pull does not inherently imply cumulative. Exporter/reader and backend must agree on semantics. Prometheus exposition typically represents counters as cumulative; when translating data between OTLP and Prometheus, verify how the exporter handles temporality, resets, and histogram aggregations.

For Counter, cumulative resets on process restart can be identified via Resource/instance and timestamps. For Histogram, bucket boundaries and aggregation must be compatible with the backend. For UpDownCounter, the data is a non-monotonic Sum; it must not be treated like an increment-only Counter.

## 8. Export Interval and Scrape Interval

Push interval and pull scrape interval are two independent schedules:

- `PeriodicMetricReader` governs how often the SDK collects/exports.
- Prometheus scrape config governs how often the scraper calls the endpoint.

If an application pushes every 60 seconds while a dashboard expects 10-second updates, new data still arrives only at the push interval. If Prometheus scrapes every 5 seconds while a metric only updates once per minute, repeated scrapes read the same cumulative value.

When choosing intervals, consider:

- Latency from measurement recording to backend availability.
- Number of services and instances.
- Number of instruments and cardinality.
- Payload size per export/scrape.
- Load imposed by scrape requests and export processing.
- Collector/backend processing capacity.

Do not set overly aggressive intervals solely to make dashboards look faster. Measure actual load and choose an interval fitting your observability goals.

## 9. Multiple MetricReaders in One SDK

A single `SdkMeterProvider` can register multiple `MetricReader` instances when metrics must be exported via multiple pipelines—for example, one reader pushing OTLP and another exposing a Prometheus endpoint. This can aid backend migrations or dual integrations, though it also increases collection work, memory, and resource usage.

Before registering multiple readers:

- Identify which backend or use case each reader serves.
- Verify Views, aggregation, and temporality required by each reader.
- Assess the overhead of additional collections/exports.
- Avoid feeding two copies of the same metric into one backend unintentionally.
- Manage shutdown for all readers/exporters.

Example structure:

```java
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(otlpPeriodicReader)
    .registerMetricReader(prometheusReader)
    .build();
```

Only use this setup when two export paths are genuinely needed. If a starter or agent already owns `MeterProvider`, creating a second provider manually to expose an endpoint can split Resource identity or generate duplicate series.

## 10. Securing Endpoints and Export Channels

Metrics can reveal operation names, routes, service versions, topology, system load, and internal dimensions. Therefore:

- With push, use TLS and authentication when sending OTLP across untrusted networks.
- With pull, expose endpoints only on networks that scrapers are authorized to reach.
- Do not expose metrics endpoints directly to the public Internet without proper protection.
- Restrict access to endpoints and Collector receivers.
- Never put secrets or PII into metric attributes.
- Control cardinality to prevent both operational risk and storage cost spikes.
- Do not treat running an endpoint on an internal port as a substitute for network policies.

## 11. Spring Boot Actuator and the OpenTelemetry Prometheus Endpoint

Spring Boot Actuator can expose metrics via a Micrometer registry, such as `/actuator/prometheus` when an appropriate Prometheus registry is present. That is Micrometer's pipeline. `PrometheusHttpServer` is an exporter/reader for the OpenTelemetry Metrics SDK. Both endpoints can coexist, though they do not automatically expose the same data source.

Before enabling both, determine:

- Which metrics are recorded by Micrometer and which by the OpenTelemetry API.
- Whether any bridge or registry translates metrics between the two systems.
- Whether there is a risk of exporting duplicate metric names or double-counting the same measurement across two endpoints.
- Which Prometheus scrape target is the authoritative source for each metric.

Do not assume `/actuator/prometheus` automatically includes all OpenTelemetry SDK metrics without configuring a bridge/registry. Likewise, `PrometheusHttpServer` does not automatically expose every metric created by Micrometer.

## 12. Common Pitfalls and Investigation

| Symptom | Possible cause | Resolution |
|---|---|---|
| Push does not reach Collector | Wrong endpoint, protocol, TLS, or network route | Check exporter, receiver, and OTLP connectivity |
| Pull scrape fails | Endpoint unreachable, wrong port/path, or target not discovered | Check `/metrics`, scrape config, and network policy |
| Metrics arrive slowly at backend | Push interval or scrape interval too long | Tune interval per requirements and load |
| Short-lived instances lose metrics | Job exits before the next scrape | Use push to a Collector suited to the workload lifecycle |
| Metric appears twice | Multiple readers/registries/endpoints emit the same measurement | Identify the owning pipeline and remove the duplicate path |
| Cardinality spikes unexpectedly | Attributes contain IDs or unbounded free-form values | Use Views/attribute filtering and bounded dimensions |
| Data resets after restart | New process/instance or misinterpreted temporality | Check Resource instance and reset semantics |
| Collector runs out of memory or overloads | Many instances pushing simultaneously or overly frequent scrapes | Tune intervals, batching, capacity, and scale Collector |

## 13. Deployment Workflow in Java/Spring Boot

1. Determine whether the workload is a long-running service, short-lived job, or serverless function.
2. Review network topology and discovery capabilities to choose push or pull.
3. For push, configure `PeriodicMetricReader`, OTLP exporter, endpoint, protocol, and interval.
4. For pull, expose `PrometheusHttpServer` or a compatible Prometheus endpoint and configure the scraper.
5. If using a Collector, select OTLP receiver for push or Prometheus receiver for scraping; choose the exporter matching the target backend.
6. Verify Resource, metric names, attributes, cardinality, and temporality.
7. Choose intervals balancing update latency against load.
8. Secure endpoints and export channels with network policies, TLS, and authentication.
9. If using multiple readers or Micrometer endpoints, verify no duplicate series exist and establish ownership per metric.
10. Test temporary Collector/scraper unavailability and verify recovery behavior.

## 14. Key Takeaways

- Push means the SDK/application actively exports; pull means a scraper calls an endpoint to collect.
- `PeriodicMetricReader` paired with a `MetricExporter` is the standard push pattern in OpenTelemetry Java.
- `PrometheusHttpServer` exposes an endpoint for Prometheus scraping and is registered as a `MetricReader`.
- Collector provides an OTLP receiver for pushes, a Prometheus receiver for scraping, and a Prometheus exporter to expose an endpoint for scrapers.
- Collector's Prometheus receiver and Prometheus exporter serve opposite directions.
- Push fits outbound-only networks, short-lived workloads, or hard-to-discover environments; pull fits stable targets reachable by scrapers.
- Push/pull is independent of cumulative/delta temporality; verify reader, exporter, and backend semantics.
- Multiple MetricReaders can share a provider, though they add cost and require avoiding duplicate metrics.
- Protect scrape endpoints and OTLP channels; keep sensitive data out of metric attributes.
- Distinguish Micrometer Actuator's Prometheus endpoint from the OpenTelemetry SDK's Prometheus exporter.
