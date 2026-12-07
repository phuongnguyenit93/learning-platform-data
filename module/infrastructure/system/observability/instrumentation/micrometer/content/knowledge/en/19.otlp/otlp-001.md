# OtlpMeterRegistry and the Role of the OTLP Protocol for Metric Data

`OtlpMeterRegistry` is Micrometer's registry for exporting metrics using the OpenTelemetry Protocol (OTLP). Applications still instrument using familiar Micrometer APIs such as `Counter`, `Gauge`, `Timer`, and `DistributionSummary`; the registry converts meters into metric data according to the OTLP data model and sends them to an OTLP-receiving endpoint, typically the OpenTelemetry Collector.

OTLP is a protocol that standardizes how telemetry is transmitted between applications, collectors, and observability backends. It defines data structures, how resources, metrics, and attributes are represented, and how they are transported over HTTP or gRPC. OTLP is not a database, dashboard, or alerting system. The downstream Collector or backend is responsible for receiving, processing, storing, and providing query tools.

## 1. Data Flow from Micrometer over OTLP

When using a Prometheus registry, the application typically exposes an endpoint for Prometheus to actively scrape. With `OtlpMeterRegistry`, the application typically pushes metrics periodically to an OTLP endpoint. This is a push model.

```mermaid
flowchart LR
    A[Java application] --> B[Micrometer meters]
    B --> C[OtlpMeterRegistry]
    C -->|OTLP HTTP export| D[OpenTelemetry Collector]
    D --> E[Processors]
    E --> F[Metrics backend]
    F --> G[Queries and dashboards]
```

Typical flow:

1. Application code updates meters through the Micrometer API.
2. `OtlpMeterRegistry` converts measurements into OTLP Metrics structures.
3. The registry exports data periodically to the OTLP receiver.
4. The OpenTelemetry Collector receives the data and can batch, filter, add attributes, or transform the data.
5. The Collector forwards metrics to one or more appropriate backends.
6. The backend stores the data and provides queries, dashboards, or alerts.

The Collector creates a useful boundary between the application and the backend. The application only needs to know the OTLP endpoint; operations teams can change backends or add processing pipelines in the Collector without changing instrumentation code in the application.

## 2. How OTLP Standardizes Metric Data

OTLP Metrics describes measurements using interrelated components:

| Component | Role | Example |
| --- | --- | --- |
| Resource | Describes the entity emitting telemetry | `service.name=order-service`, `deployment.environment=production` |
| Instrumentation scope | Describes the instrumentation library or scope | Instrumentation library name and version, if present |
| Metric | Describes the quantity being measured | `shop.orders.created`, `shop.request.duration` |
| Data point | A data point at a specific timestamp or time interval | Counter, gauge, or histogram bucket value |
| Attributes | Classification dimensions attached to a metric/data point | `channel=web`, `result=success` |
| Temporality | How cumulative or interval data is interpreted | Cumulative or delta for supported metric types |

Resource attributes answer the question **which service or process the telemetry comes from**. Metric attributes answer the question **which business group the data point belongs to**. For example, `service.name=order-service` should be a resource attribute; `channel=web` can be an attribute of an order metric.

Separating these two attribute groups allows the backend to filter by service, environment, or deployment version without repeating infrastructure identity details on every measurement. Metric attributes still need low, controlled cardinality.

## 3. Adding the OTLP Registry to an Application

With Maven, the Micrometer registry dependency is typically:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

In Spring Boot, you can also use Actuator to integrate the registry with the application context and auto-configured metrics. Let Spring Boot dependency management manage compatible Micrometer versions; do not upgrade the registry independently to a version that does not match the Spring Boot ecosystem in use.

Business code still injects `MeterRegistry` and does not need to depend directly on `OtlpMeterRegistry`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("shop.orders.created")
                .description("Number of successfully created orders")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }
}
```

Spring Boot can auto-configure the OTLP registry when the dependency and corresponding export configuration are provided. The component only updates meters; the registry is responsible for exporting according to configuration.

## 4. Configuring OTLP Export in Spring Boot

Example `application.yml` configuration for a Collector receiving OTLP/HTTP:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        resource-attributes:
          service.name: order-service
          service.namespace: commerce
          deployment.environment: production
```

Key properties in the example:

- `url` is the OTLP Metrics receiving endpoint. With OTLP/HTTP, the metrics path typically ends with `/v1/metrics`.
- `step` is the export interval of the push-based registry. Choose an interval suited to observability latency and Collector/backend ingestion capacity.
- `resource-attributes` provides stable identifying information for the service or environment emitting metrics.

Property names and available export options can vary across Spring Boot/Micrometer versions. Verify the configuration reference for the exact project version in use, especially when configuring headers, timeouts, batch size, or temporality. Do not copy a property from a newer version into an older application without verifying that it is supported.

### 4.1. Resource Attributes and Common Tags

Resource attributes and metric tags serve different purposes:

| Attribute | Example | Should be used for |
| --- | --- | --- |
| `service.name` | `order-service` | Name of the service emitting telemetry |
| `service.namespace` | `commerce` | Logical group or namespace of the service |
| `deployment.environment` | `production` | Deployment environment |
| `service.version` | `2.4.1` | Running application version |
| `channel` | `web`, `mobile` | Classifying business events or requests |
| `result` | `success`, `error` | Outcome of the measured operation |

Service/process identity should be placed in the resource. Dimensions needed for metric analysis should be metric attributes. Avoid repeating resource attributes on every meter if the registry or exporter already attaches them at the resource level.

Resource attributes typically remain stable over the lifetime of a process. Do not put request IDs, user IDs, or per-event changing values into resource attributes. Those values neither describe the resource nor keep cardinality bounded.

## 5. OTLP/HTTP and OTLP/gRPC

OTLP defines two common transports:

| Protocol | Common default port | Characteristics |
| --- | ---: | --- |
| OTLP/gRPC | 4317 | Uses gRPC and the OTLP services defined in the protocol |
| OTLP/HTTP | 4318 | Uses HTTP; metrics are sent to the `/v1/metrics` path |

When configuring `OtlpMeterRegistry` for HTTP export, the endpoint typically looks like `http://collector-host:4318/v1/metrics`. Do not point an OTLP/HTTP URL at gRPC port 4317 or vice versa. Verify which protocol the registry and receiver are enabled to support.

OTLP/HTTP can use protobuf or JSON encoding depending on the exporter and configuration. Micrometer registries/exporters typically select the encoding based on the implementation of the version in use. The Collector must enable an OTLP HTTP receiver compatible with the requests sent by the client.

If an organization requires gRPC, check the capabilities of the specific exporter. Do not assume every registry with OTLP in its name supports both transports identically.

## 6. Configuring the OpenTelemetry Collector to Receive OTLP

The Collector can receive OTLP/HTTP on port 4318, batch data, and forward it to a backend. Example minimal configuration using the debug exporter to verify data reaches the Collector:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The `debug` exporter is suitable for development environments or verifying pipelines. In production, replace or supplement it with an exporter to a real metrics backend, and configure retry, queue, TLS, and authentication according to deployment requirements.

The Collector can also receive metrics from multiple applications, apply processors to add or normalize resource attributes, drop unnecessary attributes, filter data, and send to multiple destinations. Design pipelines according to actual requirements and monitor export errors on the Collector.

### 6.1. Prometheus Can Sit Behind the Collector

OTLP and Prometheus can coexist in the same architecture. Applications send metrics over OTLP to the Collector; the Collector can then forward data to an OTLP-capable backend or expose a Prometheus endpoint for Prometheus to scrape.

This differs from an application using `PrometheusMeterRegistry` directly. In the direct case, the application exposes an exposition endpoint for Prometheus to scrape. In the OTLP case, the application pushes to the Collector; Prometheus can scrape an endpoint exposed by the Collector or another component if the pipeline is configured that way.

Do not mix the two models just because both ultimately deliver metrics to Prometheus. Clearly determine who pushes, who scrapes, and which endpoint serves each protocol.

## 7. Mapping Micrometer Meters to OTLP Metrics

Micrometer converts meter types into corresponding OTLP data structures. The exact mapping depends on the meter type, distribution configuration, and registry version, but conceptually it works as follows:

| Micrometer Meter | Common OTLP Representation | Meaning |
| --- | --- | --- |
| `Counter` | Monotonic Sum | Cumulative event total, only increases within a lifecycle |
| `FunctionCounter` | Monotonic Sum read from external source | Cumulative total managed by the source object |
| `Gauge` | Gauge data point | State at the time of reading, can go up or down |
| `Timer` | Duration Histogram | Distribution of operation durations, count, and total duration |
| `DistributionSummary` | Value Histogram | Distribution of numeric quantities such as bytes or item counts |

Metric names, units, and attributes are mapped to the corresponding OTLP fields. Backends may normalize or display names according to their own conventions; therefore, check data at the Collector or backend when queries do not match the name declared in Micrometer.

### 7.1. Counter and Monotonic Sum

A Counter represents a total number of events. In OTLP, it is typically represented as a Sum with the monotonic property. Monotonic means the total does not decrease across the series, except on resets caused by process or source restarts recognized according to system semantics.

Do not use a Counter to represent in-flight requests or queue length. Values that can increase and decrease belong to a Gauge.

### 7.2. Timer and Histogram

A Timer records the duration of an operation. When exporting a histogram, the data can include sample count, total duration, and buckets. The backend can use the histogram to compute percentiles after aggregating data across multiple instances.

Histograms generate additional per-bucket data and can increase cardinality. Enable histograms or additional buckets only when distribution analysis, SLOs, or tail latency monitoring are needed.

## 8. Cumulative and Delta Temporality

OTLP Metrics includes the concept of aggregation temporality to express how certain data types are accumulated:

- **Cumulative**: each data point represents the cumulative total from a start or reset timestamp up to the current time.
- **Delta**: each data point represents the increment within a time interval between two exports.

For example, a counter can be represented as follows:

| Export interval | Cumulative value | Delta value |
| --- | ---: | ---: |
| 10:00–10:01 | 100 | 100 |
| 10:01–10:02 | 135 | 35 |
| 10:02–10:03 | 160 | 25 |

With cumulative, the points are 100, 135, and 160 respectively. With delta, the points are 100, 35, and 25. Both approaches carry the same aggregate information if the backend interprets temporality correctly, but the same processing logic cannot be applied to both while ignoring metadata.

Gauge does not use temporality in the same way as Sum or Histogram. When receiving metrics from multiple sources, the Collector/backend must understand temporality to handle resets, compute rates, and avoid double counting or data loss.

Do not assume the registry and backend always share the same default temporality. Check configuration, Micrometer version capabilities, and backend requirements. If you change temporality, test the entire export and processing path through the Collector and backend.

## 9. Export Interval and Observation Latency

A push-based registry typically aggregates measurements over an interval and exports them per `step`. If the step is 30 seconds, data may arrive at the Collector delayed by roughly up to one interval, plus network and pipeline processing time.

A shorter step delivers data to the backend more frequently but increases export request volume and overhead. A longer step reduces send frequency but increases latency and can lose more data if the application stops abruptly before the next export completes, depending on how the registry stores state and handles shutdown.

Choose the step based on:

- Dashboard and alert latency targets.
- Number of metrics, cardinality, and histogram buckets.
- Number of instances exporting to the Collector simultaneously.
- Ingestion, batching, and storage capacity of the Collector/backend.
- Shutdown duration and ability to flush data when the application stops.

Do not set a very short step just to make dashboards look real-time if the backend does not need that resolution.

## 10. Security and Reliability of OTLP Export

Metrics often contain information about services, routes, dependencies, and operational behavior. The OTLP transport path should be secured like an internal telemetry channel:

- Use TLS when data traverses untrusted networks or environment boundaries.
- Use headers/tokens or authentication mechanisms supported by the Collector/backend.
- Store secrets in a secret manager or secure configuration mechanism; do not commit tokens to source control.
- Allow applications to connect only to the required Collector endpoints.
- Do not put passwords, emails, user IDs, request IDs, or sensitive data into metric attributes.
- Limit cardinality to avoid overloading the Collector and backend.
- Monitor export errors, retries, queues, and Collector health.

If the Collector is unreachable, the registry may log errors or retry depending on its implementation and configuration. Check the exact behavior of the version in use and avoid assuming data will be durably buffered indefinitely while the endpoint is down.

## 11. Testing OTLP Export

Testing should be split into two layers:

1. **Instrumentation testing**: use `SimpleMeterRegistry` to verify that business code updates the right meters, names, and tags.
2. **Export testing**: use a test OTLP receiver or HTTP test server to verify that the registry sends requests to the right endpoint with the expected format and resource attributes.

Do not check a counter in `SimpleMeterRegistry` alone and conclude the OTLP pipeline works. That test does not verify the URL, protocol, payload, authentication, or Collector receiver.

Integration test checklist:

- The receiving endpoint uses the `/v1/metrics` path when using OTLP/HTTP.
- Requests use a content type/encoding supported by the receiver.
- Resource attributes include the expected `service.name` and environment.
- Metric names, units, attributes, and data types match the instrumentation.
- Counters or histograms are exported according to the configured temporality.
- HTTP errors or receiver unavailability are surfaced in an observable way.
- The registry is closed properly in the test lifecycle to complete pending exports if the API supports flush/shutdown.

For tests using real time, configure a short step and bounded timeouts. Avoid arbitrary long `Thread.sleep()` calls; if the registry or exporter supports a mock clock or controllable scheduler, prefer using that mechanism.

## 12. Troubleshooting Common OTLP Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Connection refused | Collector is not listening or wrong host/port | Check the service, container network, and receiver endpoint. |
| HTTP 404 | Wrong path, often missing `/v1/metrics` | Check the OTLP/HTTP URL and proxy routes. |
| HTTP 415 | Encoding/content type unsupported by receiver | Match the exporter's protocol and encoding with the receiver. |
| HTTP 401/403 | Missing or invalid authentication credentials | Check headers, tokens, TLS, and policies. |
| Export timeout | Slow Collector/backend or network issue | Check timeouts, batching, queues, and Collector load. |
| Metrics missing in backend | Collector receives data but pipeline/exporter does not forward it | Check receiver, processor, exporter, and metrics pipeline. |
| Missing resource attributes | Resource configuration not applied or wrong property name | Check registry configuration and data arriving at the Collector. |
| Abnormal counter/rate values | Temporality or resets misinterpreted | Check cumulative/delta settings and how the backend processes data. |
| Delayed data | Long step or pipeline batching | Compare export interval, batch timeout, and scrape/query window. |

Check each stage in sequence: does the application create the registry, does the registry export, does the Collector receive, does the pipeline process, and does the final exporter send successfully. Seeing application startup logs alone does not prove data has reached the backend.

## 13. Comparing Prometheus Registry and OTLP Registry

| Criterion | `PrometheusMeterRegistry` | `OtlpMeterRegistry` |
| --- | --- | --- |
| Common model | Pull | Push |
| Who initiates exchange | Prometheus scrapes application endpoint | Application exports to OTLP endpoint |
| Format | Prometheus exposition | OTLP Metrics |
| Receiving component | Prometheus server | OTLP receiver, typically a Collector |
| Configuration focus | Scrape endpoint, targets, scrape interval | Export URL, step, resource attributes, transport, and auth |
| Intermediate processing | Can use Prometheus relabeling/remote write | Collector can batch, filter, transform, and route |
| When to use | Infrastructure operates on a Prometheus scrape model | Standardizing telemetry via OTLP and supporting Collectors/backends |

Both registries implement the Micrometer API but differ in transport and operational configuration. Choose based on your organization's observability architecture, not solely on the name of the final backend.

## 14. OtlpMeterRegistry Implementation Checklist

- [ ] Add `micrometer-registry-otlp` with a version compatible with Spring Boot/Micrometer.
- [ ] Confirm the application creates the expected `OtlpMeterRegistry`.
- [ ] Configure the OTLP endpoint with the right protocol and path.
- [ ] Enable the corresponding OTLP receiver on the Collector.
- [ ] Set `service.name`, namespace, environment, and version in resource attributes.
- [ ] Use metric attributes with low cardinality.
- [ ] Choose a step suited to observability latency and export load.
- [ ] Verify mapping for Counter, Gauge, Timer, and DistributionSummary.
- [ ] Check cumulative/delta temporality on both exporter and backend.
- [ ] Protect the transport path with TLS and authentication when needed.
- [ ] Test export end-to-end through the Collector, not just local meter unit tests.
- [ ] Monitor export errors, batching, queues, and Collector ingestion capacity.

`OtlpMeterRegistry` allows Micrometer applications to export metrics using a standardized telemetry protocol. OTLP defines the data structure and transport; the Collector receives, processes, and forwards metrics to the backend. By clearly distinguishing resource attributes from metric attributes, understanding temporality, and choosing the right OTLP transport, you can build a flexible metrics pipeline without coupling business code to a specific backend.
