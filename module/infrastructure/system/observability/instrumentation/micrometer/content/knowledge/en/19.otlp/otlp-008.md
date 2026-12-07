# Sending via Collector and Verifying Data with a Test Sink

Micrometer can export metrics over the OpenTelemetry Protocol (OTLP) to the OpenTelemetry Collector. The Collector receives data from the application, processes it through a pipeline, and forwards it to an exporter. When verifying the transport path before connecting a real monitoring backend, you can use the `debug` exporter as a test sink: the Collector prints received resources, metrics, attributes, and data points to logs.

This flow validates both application-side configuration and Collector-side configuration. A metric appearing only in the JVM's registry does not prove it was sent; a successful OTLP request alone does not prove the metric reached a storage backend. Reading the test sink logs confirms that the Collector actually received the data and understood it as OTLP Metrics.

## Data Flow Architecture

In a Spring Boot application, `micrometer-registry-otlp` provides the registry that exports metrics over OTLP. The application records measurements using familiar Micrometer APIs. The registry exports metrics at the configured interval to the Collector's OTLP receiver. The Collector routes data through the metrics pipeline and passes it to the `debug` exporter.

```mermaid
flowchart LR
    A[Java Service] --> B[MeterRegistry]
    B --> C[OtlpMeterRegistry]
    C -->|OTLP HTTP /v1/metrics| D[OTLP Receiver]
    D --> E[Metrics Pipeline]
    E --> F[Batch Processor]
    F --> G[Debug Exporter]
    G --> H[Collector logs]
```

Each component has a distinct responsibility:

- **Micrometer instrumentation:** defines metric names, meter types, tags, and when measurements are recorded.
- **OTLP registry:** converts meters into OTLP Metrics structures and sends them on the export schedule.
- **OTLP receiver:** receives OTLP payloads from the application.
- **Collector pipeline:** connects receivers, processors, and exporters for the metrics signal.
- **Debug exporter:** prints received data for inspection in a test environment.

The Collector does not synthesize business metrics on its own. If the service has not recorded an observation, the Collector cannot log a new business value merely by having a receiver.

## Adding the OTLP Registry to the Application

With Gradle and Spring Boot:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
    <scope>runtime</scope>
</dependency>
```

These examples assume the project uses Spring Boot dependency management or a compatible BOM to manage Micrometer versions. Do not manually pair a `micrometer-registry-otlp` version from a different line than the Micrometer Core managed by Spring Boot.

When the registry implementation is on the classpath and export configuration is enabled, Spring Boot can auto-configure the OTLP registry. Business services continue to inject `MeterRegistry`; there is no need to depend directly on `OtlpMeterRegistry`.

## Configuring the OTLP/HTTP Endpoint

Micrometer's OTLP registry sends metrics via OTLP HTTP/protobuf. The Collector's OTLP receiver typically listens for HTTP on port `4318`; the metrics receiving endpoint uses path `/v1/metrics`.

Example `application.yml` for an application running directly on the host machine:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://localhost:4318/v1/metrics
        step: 10s
        connect-timeout: 2s
        read-timeout: 5s
        resource-attributes:
          "service.name": checkout-service
          "deployment.environment": local
```

Meaning of properties:

- `url`: Collector's OTLP HTTP metrics endpoint address, including `/v1/metrics`.
- `step`: export interval of the registry. For example, `10s` means the registry sends metrics roughly every 10 seconds.
- `connect-timeout`: time limit for establishing a connection.
- `read-timeout`: time limit for waiting for a response.
- `resource-attributes`: attributes describing the resource emitting metrics, such as service name and deployment environment.

Configuration prefixes and properties may vary by Spring Boot version. Check configuration metadata for the project's version if the binder does not recognize a property. Do not place API keys or secrets directly in committed configuration files.

If the application also runs inside Docker Compose alongside the Collector, `localhost` inside the application container refers to that container itself. In that case, use the Compose network service name, e.g., `http://otel-collector:4318/v1/metrics`. If the application runs on the host and the Collector runs in a container, use `http://localhost:4318/v1/metrics` when the port is published to the host loopback.

Do not confuse OTLP/HTTP port `4318` with OTLP/gRPC port `4317`. A gRPC endpoint cannot be used as an HTTP endpoint simply by changing the port. Client protocol configuration must match the receiver enabled on the Collector.

## Recording Sample Metrics in the Application

Create a small component to record a Counter and a Timer. Example using tags with a bounded set of values:

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final MeterRegistry registry;
    private final Timer paymentDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.paymentDuration = Timer.builder("payment.processing")
                .description("Payment processing duration")
                .register(registry);
    }

    public void orderCreated(String channel) {
        registry.counter(
                "orders.created",
                "channel", normalizeChannel(channel))
                .increment();
    }

    public <T> T measurePayment(Supplier<T> operation) {
        return paymentDuration.record(operation);
    }

    private String normalizeChannel(String channel) {
        return switch (channel) {
            case "web", "mobile", "partner" -> channel;
            default -> "other";
        };
    }
}
```

Call `orderCreated(...)` after an order is confirmed according to the application's business definition. Use `measurePayment(...)` to wrap the payment operation being measured. `normalizeChannel(...)` restricts the label to four values; do not put `orderId`, email, or request ID into attributes.

Metric and attribute names in OTLP should not be guessed from Prometheus conventions. OTLP preserves metric and attribute structure per the OpenTelemetry model; debug output representation may keep dots in meter names. Inspect received payloads instead of assuming names must convert to underscores like Prometheus exposition.

## Creating a Collector Pipeline with the Debug Exporter

Create `otel-collector.yaml` in the test directory:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The `metrics` pipeline explicitly declares three stages:

- `receivers: [otlp]` receives metrics data from the OTLP HTTP receiver.
- `processors: [batch]` batches data before forwarding, reducing exporter call frequency.
- `exporters: [debug]` prints processed data to logs for verification.

The Collector only instantiates components declared in pipelines. If a receiver or exporter is not wired into the `metrics` pipeline, it will not participate in the data flow even if its component section exists.

The `debug` exporter is a test sink, not a storage backend. It provides no historical queries, retention, dashboards, or alerting. Use it to verify the Collector receives the right data during development; in real deployments, replace or supplement it with an exporter sending to an observability backend.

## Running the Test Collector with Docker Compose

Create `compose.yaml` next to the Collector configuration file:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector:<pinned-version>
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol/config.yaml:ro
    ports:
      - "127.0.0.1:4318:4318"
```

Replace `<pinned-version>` with the Collector version selected and pinned in your project environment. The port is bound to the host loopback so only the local machine can access it during testing. The receiver listens on `0.0.0.0` inside the container to accept connections through the published port.

Start the Collector:

```bash
docker compose up -d
docker compose logs -f otel-collector
```

Check startup logs to verify the OTLP receiver is listening on `4318` and the metrics pipeline has been created. If the Collector reports missing components, verify that the image distribution includes the OTLP receiver and debug exporter, and check config file syntax against the exact image version.

## Verifying Data Reached the Test Sink

Follow these steps in order:

1. Start the Collector and tail logs for the `otel-collector` service.
2. Start the Spring Boot application with the OTLP registry and URL pointing to the Collector.
3. Trigger the order creation or payment business flow to generate metrics.
4. Wait at least one `step` interval plus time for the batch processor to flush data.
5. Inspect Collector logs for resource, metric name, type, attributes, and data points.

Part of the debug log may look similar to:

```text
ResourceMetrics #0
  Resource attributes:
    -> service.name: Str(checkout-service)
    -> deployment.environment: Str(local)
  ScopeMetrics #0
    Metrics #0
      Name: orders.created
      Description: Number of created orders
      DataType: Sum
      Data points:
        Data point attributes:
          -> channel: Str(web)
        Value: 1
```

Exact log formatting varies across Collector versions. The fields to confirm are:

- Resource has the `service.name` matching the sending application.
- Metric has the name and type matching the registered meter.
- Data point attributes contain tags such as `channel=web`.
- Count or sum values change after triggering business operations.
- Timestamps and temporality are present according to the exported metric structure.

If two orders are created via the `web` channel, the corresponding counter value increases. Running the payment operation makes Timer provide count and duration data; if histograms are enabled, distribution data may also appear depending on configuration and registry.

## Distinguishing Resource Attributes and Metric Attributes

OTLP separates resource information from attributes attached to data points:

| Data type | Example | Meaning |
|---|---|---|
| Resource attributes | `service.name`, `deployment.environment`, `service.instance.id` | Describes the process or service emitting metrics |
| Metric/data point attributes | `channel`, `outcome`, `payment.provider` | Distinguishes observation groups within a metric |
| Instrumentation scope | Library or instrumentation scope name | Identifies the component producing telemetry |

Do not put `service.name` into every meter tag if it is a shared resource property already configured in resource attributes. Separating the two layers properly keeps payloads compact, keeps service identity consistent, and avoids duplicating common tags on every data point.

`service.instance.id` can distinguish individual instances if the backend needs per-process analysis. This value should remain stable over an instance's lifetime and must not be randomly generated on each scrape or publish. Resource attributes and instance ID generation depend on registry configuration, Spring Boot, and the deployment environment.

## Step, Batching, and Export Latency

The OTLP registry's `step` determines the metric aggregation/export interval. If `step: 10s` is set, do not expect every call to `increment()` to immediately produce a log line in the Collector. The registry sends data when the step closes or according to the publisher schedule.

The `batch` processor in the Collector is a separate buffering layer from Micrometer's step:

- Step belongs to the registry side and governs the application's metric export interval.
- The batch processor belongs to the Collector side and groups received requests or data chunks before passing them to the exporter.

These two intervals add to observable latency. In testing, waiting at least one step plus batch time is reasonable. In production, choose step and batch timeout based on alert latency requirements, metric volume, instance count, and ingestion cost.

If a metric does not appear right after a request, check step and publish schedule first. Do not conclude the endpoint is wrong merely because no log appears in the first few milliseconds.

## Temporality and Data Interpretation

OTLP metrics can represent data with cumulative or delta temporality depending on metric type and registry configuration. Cumulative keeps totals accumulated from a start time; delta represents increments within an interval. The backend must interpret temporality correctly to compute rates, totals, and time windows.

In debug output, inspect metric type, aggregation temporality, and start timestamp if present. Do not assume every OTLP registry sends the same temporality or histogram representation. Micrometer OTLP registry configuration and library version determine the details; the Collector forwards the received structure unless a pipeline processor transforms it.

If the backend receives delta while queries treat it as a cumulative counter, results will be wrong. Conversely, if cumulative data is summed repeatedly like independent deltas, totals will be overcounted. When changing registries or backends, verify temporality using real data before deploying dashboards and alerts.

## Replacing the Test Sink with a Real Backend

Once you confirm the debug exporter receives the expected metrics, replace it with an exporter sending to an OTLP backend. The pipeline keeps the receiver and processor, changing only the target exporter. Example structure:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

This illustrates a configuration for an OTLP/gRPC backend in a test network. Replace hostname, port, TLS, and authentication per the real backend's documentation. `insecure: true` is appropriate only for test environments without TLS; do not use it when sending telemetry across untrusted networks.

You can keep both `debug` and the backend exporter in the pipeline during comparison, but detailed logs can contain metric values and attributes. Do not leave the debug exporter enabled long-term in production unless log volume and access controls are properly managed.

## Diagnosing When the Collector Receives No Metrics

| Symptom | Common cause | How to check |
|---|---|---|
| Connection refused | Collector not running, port not published, or app using wrong hostname | Check container status, port mapping, and address from the app's network |
| HTTP 404 | Wrong path, often missing `/v1/metrics` | Check OTLP metrics endpoint URL and HTTP receiver |
| HTTP 400 or decode error | Client and receiver disagree on protocol/content type or invalid payload | Confirm client uses OTLP HTTP/protobuf and receiver enables `http` |
| Collector running but no metric logs | Metrics pipeline not wired to receiver/exporter, step not elapsed, or app recorded no observations | Check pipeline, wait for step, and trigger sample metrics |
| Metric logs present but missing attributes | Tags not added or filter drops meters/tags | Inspect meters in app and debug payload |
| Resource missing `service.name` | Resource attributes not bound or misconfigured | Check resource properties and Spring Boot export configuration |
| Metrics appear delayed | Long step or batch timeout | Compare registry interval with batch processor settings |
| Real backend has no data though debug does | Backend exporter has wrong endpoint, TLS, auth, or pipeline | Check exporter logs, auth, and backend ingestion status |
| Data duplicated | Sending same metric via multiple paths or backend merges duplicates improperly | Check pipelines and active export paths |

An effective isolation strategy checks three points in order: does the registry produce data; does the Collector receive the OTLP payload; does the final exporter deliver the payload to the backend. The debug exporter verifies the second point. If debug has data while the backend does not, the issue lies in the target exporter or backend ingestion rather than initial instrumentation.

## Automated and Manual Testing

Unit tests with `SimpleMeterRegistry` are suitable for verifying that a service calls `increment()` or `record(...)` at the right times. They do not test OTLP serialization or networking. To verify the sending path, write integration tests with a real OTLP receiver or a protocol-compatible mock receiver.

An integration test should confirm:

1. The application initializes the OTLP registry with the Collector endpoint.
2. A business operation produces a metric with the expected name.
3. Resource attributes accurately identify the service and environment.
4. Meter tags appear as data point attributes.
5. Count, sum, or histogram values change properly after the operation.
6. The Collector records the payload in the metrics pipeline.
7. When the backend is temporarily down, the application does not hang indefinitely and export errors are observable via logs or appropriate health metrics.

Do not rely on a short fixed `Thread.sleep(...)` and assert data must have arrived. Use a controllable step, sufficient timeout, collector logs, or a test receiver with a latch to confirm the request arrived. Close the registry and application after tests so background publishers shut down cleanly.

## Collector Security and Operations

An OTLP receiver can accept telemetry from many applications. In local environments, publish ports only to the host loopback as in the Compose example. In shared environments, place the receiver behind appropriate network policies, firewalls, TLS, and authentication; avoid exposing unauthenticated telemetry ports to the Internet.

Metric attributes may contain application-generated data. Do not send tokens, emails, personal information, or sensitive IDs in tags. The debug exporter prints payloads to logs, so test sink logs must also be protected and cleaned up according to environment policies.

In production, monitor the Collector's own health: whether receivers accept data, whether processors drop data due to limits, whether exporters succeed, whether queues/retries grow, and whether the Collector has enough CPU/memory. Configure batching, retries, sending queues, and memory limiters according to backend capacity and telemetry volume.

## Completion Checklist

- [ ] Application includes `micrometer-registry-otlp` compatible with Spring Boot.
- [ ] OTLP registry points to the Collector's HTTP `/v1/metrics` endpoint.
- [ ] Port and protocol match: OTLP/HTTP typically uses `4318`, OTLP/gRPC typically uses `4317`.
- [ ] `step`, timeouts, and resource attributes are deliberately configured.
- [ ] Collector has an OTLP receiver and a metrics pipeline connected to the `debug` exporter.
- [ ] Collector starts cleanly and listens on the expected address/port.
- [ ] Triggered metrics from a business flow and waited past at least one step.
- [ ] Debug output confirms resource, metric name, type, attributes, and data point value.
- [ ] Checked temporality and histogram structure before writing backend queries.
- [ ] Distinguished the test sink from a real storage backend.
- [ ] Receiver port, debug logs, and metric attributes are appropriately secured.

Once the debug exporter prints the expected resource and data points, you have verified the sending path from Micrometer through the Collector's OTLP receiver and metrics pipeline. The next step is replacing the test sink with the backend exporter, configuring security, and verifying data after ingestion. Keeping instrumentation tests, OTLP transport tests, and backend tests separate helps isolate failures quickly when metrics go missing.
