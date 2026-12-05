# Exporting metrics via OpenTelemetry Protocol (OTLP)

OTLP (OpenTelemetry Protocol) is the telemetry exchange protocol between applications, Collectors, and observability systems. With Spring Boot Actuator, you can keep recording metrics via Micrometer and use `micrometer-registry-otlp` to send data to an OTLP receiver.

In the **Metrics Exporters** chapter, this lesson walks through the flow from an application's meters to an OpenTelemetry Collector. The scope is **metrics via the Micrometer OTLP registry**, using Spring Boot 3.5 as the configuration baseline. Exporting traces or logs over OTLP uses separate configuration pipelines; enabling the metrics exporter does not automatically enable all three signals.

## 1. Choosing the right export flow

Basic flow:

```mermaid
flowchart LR
    A[HTTP and business code] --> M[Micrometer MeterRegistry]
    J[JVM and binders] --> M
    M --> O[OtlpMeterRegistry]
    O -->|OTLP HTTP protobuf| C[OpenTelemetry Collector]
    C --> P[Processors]
    P --> B[Metrics backend]
```

Roles:

| Component | Responsibility |
|---|---|
| Actuator/Micrometer | Records and manages meters inside the application |
| OTLP registry | Converts meter data to OTLP and pushes periodically |
| Collector receiver | Ingests data over the configured protocol |
| Collector pipeline | Processes, enriches, or filters data and forwards |
| Backend | Stores data and powers queries, charts, and alerts |

A Collector is not strictly mandatory. The registry can send directly to a compatible backend, yet a Collector is often helpful for centralizing network policies, authentication, routing, and telemetry processing.

This is a **push** flow from the application. It differs from Prometheus scraping: the receiver does not call into an Actuator endpoint to fetch batches. Exposing `/actuator/prometheus` also does not configure the OTLP flow.

## 2. Distinguishing the Micrometer registry from the OpenTelemetry SDK

Two designs can both involve OTLP while using different configuration layers:

| Design | Where metrics are recorded | Where metrics are exported |
|---|---|---|
| Micrometer OTLP registry | Micrometer `Counter`, `Timer`, `Gauge` | `OtlpMeterRegistry` |
| OpenTelemetry metrics SDK/agent | OpenTelemetry instruments or agent instrumentation | SDK/agent exporter |

This lesson uses the first design. Normally you do not need to manually build an OpenTelemetry SDK just for Micrometer's registry to export metrics.

If the project already runs a Java agent or SDK exporting metrics, check before adding this registry. The same signal collected and shipped through two paths can create duplicate metrics, mismatched schemas, or differing units. Presence of an agent does not mean `management.otlp.metrics.export.*` properties control that agent.

## 3. Adding dependencies

In a Maven project using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

With Gradle configured under Boot's dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-otlp'
}
```

If Actuator is already present, do not add it twice. Let Boot manage compatible Micrometer versions; avoid mixing core and registry artifacts across incompatible lines.

Boot auto-configures the registry when present on the classpath. The standard integration pattern is injecting the Spring-managed `MeterRegistry`, not instantiating a standalone registry and recording into it. Dependencies and registry options are documented in [Micrometer OTLP](https://docs.micrometer.io/micrometer/reference/1.15/implementations/otlp.html).

## 4. Minimal Spring Boot configuration

An application and Collector running directly on the same lab machine:

```yaml
spring:
  application:
    name: orders-service

management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://localhost:4318/v1/metrics
        step: 10s
        aggregation-temporality: cumulative
  opentelemetry:
    resource-attributes:
      "[service.name]": orders-service
      "[service.namespace]": learning
      "[service.instance.id]": orders-local-1
      "[deployment.environment.name]": local
```

Explanation of decisions in the example:

- The URL explicitly targets the **metrics** receiver path `/v1/metrics`.
- A 10-second step makes observation convenient in a lab environment.
- Temporality is declared explicitly so both sides agree on cumulative values.
- Resource attributes identify the telemetry source and distinguish instances.

In Spring Boot 3.5, the metrics exporter sits under `management.otlp.metrics.export`; resource attributes use `management.opentelemetry.resource-attributes`. Never copy a pure-Java `OtlpConfig` layout straight into YAML assuming Boot binds every property at identical paths. You can check [Boot 3.5's OTLP config adapter](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/metrics/export/otlp/OtlpMetricsPropertiesConfigAdapter.java).

Additional YAML snippets in this lesson should be merged into the same `management` tree. Never declare multiple top-level `management` keys in one file.

### No Actuator OTLP endpoint needs exposing

The application sends outbound HTTP requests to the Collector. Therefore, you do not add `otlp` to `exposure` and there is no `/actuator/otlp` endpoint to create for this flow.

You may expose the `metrics` endpoint to inspect meters in a protected environment, yet that is not the OTLP export switch. Boot's metrics exporter supports URL, headers, and sender customization; see [Spring Boot: OTLP metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.otlp).

## 5. Choosing the right protocol, port, and path

Micrometer OTLP's default sender ships protobuf over HTTP. A Collector typically listens for OTLP/HTTP on 4318 and OTLP/gRPC on 4317. The two transports are not interchangeable simply by changing the port number.

| Target | Typical URL/port | What must match |
|---|---|---|
| OTLP/HTTP metrics | `http://collector:4318/v1/metrics` | HTTP POST, OTLP protobuf payload |
| OTLP/gRPC | `collector:4317` | Client must actually support gRPC |
| Direct backend | Provider-supplied URL | Path, auth, TLS, and transport |

Do not point an HTTP URL at a gRPC-only port and assume failures are password errors. The default registry does not switch to gRPC based on port number or an OpenTelemetry SDK protocol property.

Micrometer offers the `OtlpMetricsSender` abstraction to customize sending; building a custom transport is separate work and rarely needed for basic integration. See [Micrometer OTLP custom sender](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html#_customize_metrics_sender).

OTLP/HTTP follows protocol-defined requests. Opening `/v1/metrics` with a GET in a browser and seeing 404 or 405 does not prove the receiver is down; a GET request is not a valid metrics export test. See [OTLP/HTTP specification](https://opentelemetry.io/docs/specs/otlp/#otlphttp).

### Localhost from the sender's perspective

If the application runs inside a container, `localhost` refers to that app container. A Collector running in another container on the same network needs an address like:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
```

`otel-collector` must resolve from inside the app container. Being able to reach port 4318 from your workstation does not prove the containerized app can reach it.

## 6. Lab Collector to inspect received data

A minimal local-only configuration:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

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

Crucially, defined components must be wired into `service.pipelines.metrics`. A receiver declared in the file yet left out of a pipeline creates no active data flow.

Your Collector distribution must include the configured components. Validate and start using the corresponding binary, for example:

```powershell
.\otelcol.exe validate --config=.\otel-collector.yml
.\otelcol.exe --config=.\otel-collector.yml
```

These commands illustrate sequential execution; the binary may be named `otelcol-contrib` or similar depending on distribution. Receiver/processor/exporter/pipeline structure is explained in [Collector configuration](https://opentelemetry.io/docs/collector/configuration/).

Binding the receiver to loopback accepts clients only in the same network namespace. If the app lives in another container or host, bind an appropriate address, configure routing, and restrict allowed sources. Never copy an all-interfaces bind config into a public environment without network controls.

The `debug` exporter is handy for inspecting metric names, resources, and data points in a lab. `verbosity: detailed` can produce verbose logs and expose attribute data; lower or remove it in production pipelines. See [Debug Exporter](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/debugexporter/README.md).

## 7. Creating a meter to verify end-to-end

A custom meter helps spot your lab data among JVM metrics.

Place the component in a Spring-scanned package:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("demo.orders.accepted")
                .description("Number of accepted demo orders")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordAccepted() {
        accepted.increment();
    }
}
```

Call `recordAccepted` in business logic only when a qualifying event actually completes. Do not count right at the start if the metric name means "accepted" while the operation can still fail afterward.

Example lab controller:

```java
package com.example.orders;

import java.util.Map;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoOrderController {

    private final OrderMetrics metrics;

    public DemoOrderController(OrderMetrics metrics) {
        this.metrics = metrics;
    }

    @PostMapping("/demo/orders")
    public Map<String, String> accept() {
        metrics.recordAccepted();
        return Map.of("status", "accepted");
    }
}
```

If the application uses Spring Security, use proper permissions and request mechanisms for your environment. Never disable CSRF globally just to test one POST example.

After several requests, wait through at least one export step and the Collector's batch timeout. In debug logs, look for:

- Resource `service.name` as `orders-service`.
- Instance as `orders-local-1`.
- Matching metric `demo.orders.accepted`.
- Attribute `channel=web`.
- Data point type, temporality, timestamp, and value.

Do not mechanically search for the Prometheus name `demo_orders_accepted_total`. Exported names, suffixes, and units can differ depending on backend or conversion processors.

## 8. Resource attributes vs. meter tags

Resources describe **the source producing telemetry**. Meter tags describe **classification dimensions of the measurement**.

| Data | Example | Proper placement |
|---|---|---|
| Service name | `orders-service` | Resource `service.name` |
| Instance | `orders-2` | Resource `service.instance.id` |
| Environment | `staging` | Environment resource or shared policy |
| Business outcome | `accepted`/`rejected` | `outcome` tag |
| Processing channel | `web`/`batch` | `channel` tag |
| Request ID | New value per request | Logs/traces; avoid as metric dimension |

Resources do not make cardinality free. If instance ID changes on every export, data sources still become unstable. Instance identity should remain steady across a process's lifetime while distinguishing concurrent processes.

Never attach user IDs, tokens, or payload bodies as resources or tags. Beyond cost, those attributes leave the application.

The Collector can also enrich environment metadata. Agree on which layer owns each attribute so the app does not send `environment=local` while the backend treats it as production. Resource semantics are covered in [OpenTelemetry Resources](https://opentelemetry.io/docs/concepts/resources/).

## 9. Export step, timeouts, and batching

Commonly used properties in Boot 3.5:

```yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        connect-timeout: 2s
        read-timeout: 5s
        batch-size: 1000
        aggregation-temporality: cumulative
```

| Property | Governs |
|---|---|
| `step` | Export cadence; balances freshness against send/receive load |
| `connect-timeout` | Limit waiting to establish connection |
| `read-timeout` | Limit waiting to read response |
| `batch-size` | Batch quantity limit in units supported by the registry |
| `aggregation-temporality` | Cumulative or interval-delta semantics |

Check the exact meaning of `batch-size` in your registry version; it is not a fixed byte size of one HTTP request. Histograms with many buckets or meters with many tags can produce large payloads even when meter count is modest.

A 30-second export step does not guarantee dashboards update in exactly 30 seconds. Publish timing, Collector batching, forwarding, indexing, and query lag all add up.

Supported properties depend on Boot and Micrometer versions. Never copy newer options like `compression` from the latest Micrometer docs if your Boot version does not bind them yet. See [Spring Boot 3.5 OTLP properties appendix](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

## 10. Cumulative and delta must align with the backend

Temporality tells you what timespan a total value represents.

Suppose cumulative totals are 10, 25, and 40 across three checkpoints:

| Representation | Illustrative values |
|---|---|
| Cumulative | 10, 25, 40 from a suitable start point |
| Delta | 10, 15, 15 across consecutive intervals |

This is an illustrative model, not guaranteed exact figures at every registry publish tick.

If a backend reads cumulative values as deltas, summing them double-counts. If it reads deltas as cumulative, rates and reset detection break. Pipelines can convert temporality, yet conversion requires explicit configuration and state; never assume every Collector converts automatically.

With delta temporality, dropping one interval loses that interval's increase unless reliable retries exist. With cumulative temporality, a later export can still preserve the total across an outage while the process remains alive, yet loses fine timing detail and cannot fix every reset case.

Check backend requirements and verify temporality in received data points. OpenTelemetry defines temporalities and resets in [Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#temporality).

## 11. Exporting timing distributions

You can continue configuring `Timer`s via Boot's distribution properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": true
      slo:
        "http.server.requests": 100ms,250ms,500ms,1s
      minimum-expected-value:
        "http.server.requests": 1ms
      maximum-expected-value:
        "http.server.requests": 5s
```

In an OTLP flow, verify which histogram type exported by the registry your backend supports. Micrometer generations can support explicit bucket histograms and exponential histograms depending on config. Toggling an exporter option does not guarantee existing dashboards already query the new data model properly.

Client-side percentiles are not a way to aggregate service-wide percentiles. If you need shared p95 across instances, the backend needs aggregable distribution data.

Verify data-point units too. Do not take a PromQL threshold of 0.25 in seconds and apply it without conversion to an OTLP field carrying milliseconds.

Histograms increase payload and cost with bucket count and tag combinations. `slo` boundaries represent measurement targets, not timeouts, and do not modify application health/readiness.

## 12. Adding authentication and TLS

In an environment requiring a Bearer token:

```yaml
management:
  otlp:
    metrics:
      export:
        url: https://telemetry.internal.example/v1/metrics
        headers:
          Authorization: "Bearer __OTLP_TOKEN_FROM_SECRET_STORE__"
```

The string `__OTLP_TOKEN_FROM_SECRET_STORE__` is an illustrative placeholder that must be supplied by your environment's secret mechanism at runtime. Never commit real tokens. Add headers only when the receiver is configured to accept that identity and grant corresponding permissions.

TLS and authentication are separate concerns:

- HTTPS requires a valid server certificate trusted by the client.
- Headers must match the format expected by the Collector, proxy, or backend.
- A valid identity still needs permission to ingest metrics.
- Endpoints inside containers or clusters need network reachability.

Micrometer sends using the active sender's HTTP client. Trust stores, proxies, or mTLS must be configured via mechanisms supported by that client; do not assume a TLS property meant for tracing exporters automatically applies to the metrics registry.

Boot lets you supply an `OtlpMetricsSender` bean when custom sending behavior is required. Use it only when built-in config falls short, and test sending behavior afterward. Sender selection is visible in [Boot's OTLP auto-configuration](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/metrics/export/otlp/OtlpMetricsExportAutoConfiguration.java).

Never disable certificate verification as an operational fix for CA or hostname errors. Fix trust and identity properly on both sides.

## 13. Moving data from Collector to backend

The debug exporter only proves data reached the lab pipeline; it does not store metrics in a long-term query system.

When wiring a real backend:

1. Pick an exporter available in your Collector distribution.
2. Check the endpoint and auth method required by the backend.
3. Wire the exporter into the metrics pipeline.
4. Confirm the Collector exports cleanly.
5. Query using the right resource, metric name, time range, and unit.

Collector exporter configs follow their own schemas. Never copy `management.otlp.metrics.export.url` verbatim into a Collector field of the same name. One exporter accepts a base endpoint and appends paths, while another has signal-specific options; check docs for your exact component version.

Also avoid shipping the same metric into the same store via two paths and summing both. If running dual export for comparison, tag pipeline identity intentionally and filter queries cleanly.

Collector ingestion success does not prove the backend accepted every data point. Monitor both application → Collector and Collector → backend hops.

## 14. Four-layer verification

### Layer 1: Is the meter recorded?

Generate controlled events and inspect count/timer inside the app. If the `metrics` endpoint is needed, expose it selectively in a protected environment. A meter never recorded—or recorded into a different registry—cannot be fixed by changing Collector endpoints.

### Layer 2: Is the application sending?

Wait longer than one `step` interval. Inspect registry logs at an appropriate logger scope without leaving application-wide debug logging on indefinitely. Look for connection errors, timeouts, HTTP status codes, or serialization failures.

Do not infer export success merely because the application started. The scheduler may send later, and the first send can fail.

### Layer 3: Is the Collector receiving and processing?

Use the debug exporter temporarily and Collector internal telemetry to confirm your lab metric arrives. Check resources and timestamps to avoid mistaking old data or another source for your test.

### Layer 4: Does the backend have queryable data?

Search by actual exported metric name, sufficient time span, matching service/instance, and correct tenant credentials. If the Collector received data yet the backend lacks it, focus troubleshooting on downstream exporters, policies, transforms, and indexing.

For systematic isolation, consult [Collector troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/).

## 15. Common pitfalls

| Symptom | Causes to inspect | How to isolate |
|---|---|---|
| Connection refused | Receiver not running, wrong port, or loopback bind | Check listeners from the app's network |
| Timeout | Network, proxy, or slow receiver | Check routing, timeouts, and load on both sides |
| 404 | Wrong URL/path or proxy rewrite | Verify full metrics endpoint |
| 405 in browser | Sent GET to a POST endpoint | Test with exporter and inspect receiver logs |
| Protocol error | Sent HTTP to gRPC port or vice versa | Confirm actual receiver transport |
| 401/403 | Header, token, or permissions mismatch | Check receiver/proxy/backend auth policy |
| Certificate error | CA, hostname, or sender trust store | Inspect cert chain and client trust |
| Collector logs no metrics | Receiver not wired into metrics pipeline | Check `service.pipelines` |
| Seen in debug, missing in backend | Downstream forwarding failure | Check Collector exporter and backend tenant |
| No data right after startup | Step, batch, or indexing hasn't elapsed | Wait through full cycles and trigger explicit events |
| Service grouped under `unknown_service` | Missing or wrong resource attributes | Inspect received resource metadata |
| Values jump abnormally | Duplicate pipelines, wrong temporality, or wrong unit | Audit identity, data-point type, and export paths |
| Property change has no effect | Wrong version or wrong exporter | Verify Boot/Micrometer/agent properties |
| App exits before exporting | Short lifecycle, forced shutdown | Check publish cadence and shutdown hooks |

Metrics exporters should not be treated as durable queues guaranteeing zero event loss. Retry, buffering, and flushing depend on sender, registry, Collector, and process exit handling. Test receiver outages and recovery rather than assuming automatic backfill of every datum.

## 16. Impact on application operations

A broken telemetry path should not automatically break business traffic. Never tie metrics-export errors into readiness probes and take down every replica when the Collector has an outage, unless a specific business contract requires it and cascading failure is designed against.

Conversely, ignoring exporter errors completely leaves you blind when you need visibility most. Monitor the collection pipeline, rate-limit error logs, and alert from the observability platform.

Choices to evaluate:

- Is `step` fresh enough for alerts?
- Are payloads and tag combinations within budget?
- What is the impact of losing the Collector for 5 minutes?
- What interval is lost on restarts or forced shutdowns?
- Does exported data contain attributes that must be scrubbed before leaving the app?
- Do replicas carry distinct resources while still aggregating cleanly by service?

Never use metrics in place of a transaction ledger or audit trail when exact, durable business counts are required.

## 17. Hands-on exercise and completion criteria

Run in a test environment:

1. Add Actuator and `micrometer-registry-otlp`.
2. Configure OTLP/HTTP URL, `step`, and explicit resources.
3. Start a Collector with a metrics pipeline and `debug` exporter.
4. Record ten `demo.orders.accepted` events.
5. Verify metric, resource, tags, and temporality in received output.
6. Point the URL to an unused port and observe send errors.
7. Restore the URL, observe when data resumes, and note backfill limits.
8. If a backend is available, swap `debug` for the matching exporter and query the metric.
9. With two instances, verify resources distinguish sources while service filters aggregate the group.

Integration is complete once you can prove the meter was recorded, the registry shipped it, the Collector received it, and the backend stored/queried it if in scope.

Be ready to answer:

- Why do OTLP metrics not require exposing `/actuator/otlp`?
- Why does changing port 4318 to 4317 not create a gRPC client?
- Why are resources different from per-meter tags?
- Why does configuring metrics not automatically enable tracing?
- Why must the backend understand cumulative vs. delta accurately?
- Why is seeing data in the `debug` exporter insufficient proof the backend stored it?
- When the Collector goes down, how should the app keep serving business requests and what data can be lost?

A reliable OTLP flow aligns dependencies, transport, resources, temporality, permissions, and ingestion pipelines. Verifying each hop turns Spring Boot Actuator metrics into explainable operational data rather than merely an enabled exporter config.
