# Choosing a Registry by Protocol, Statistical Capabilities, and Runtime Environment

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `MeterRegistry` is the connection point between instrumentation in the Java application and the metrics receiving system. Micrometer provides a common API for `Counter`, `Gauge`, `Timer`, `DistributionSummary`, and other meters; the concrete registry determines naming, meter type mapping, collection, and how data is forwarded to the backend.

Therefore, choosing a registry is an architectural decision. You must consider how data is transported (pull or push), the protocols supported by the backend, histogram/percentile representation capabilities, cumulative vs. step semantics, deployment environment, security, and behavior when the network or backend fails. No single registry fits every system.

## 1. Where Does MeterRegistry Sit in the Metrics Flow?

The application records measurements into meters. The registry manages meters and connects them to the corresponding exporter or backend. The monitoring system then stores, queries, and visualizes time series.

```mermaid
flowchart LR
    A[Application code] --> B[Micrometer meters]
    B --> C[MeterRegistry]
    C --> D{Export model}
    D -->|Pull / scrape| E[Prometheus endpoint]
    D -->|Push / publish| F[Backend or Collector]
    E --> G[Monitoring backend]
    F --> G
    G --> H[Dashboards and alerts]
```

The instrumentation API can stay the same when changing registries, but the exported data is not necessarily identical. A registry may normalize metric names, convert units, map a `Timer` into separate series, or support certain statistics that another registry does not. Treat the registry as an integration layer with the backend, not just a place to store meters.

## 2. Distinguishing Pull and Push

The two common transport models operate differently.

**Pull (scrape):** the monitoring system actively calls the application's metrics endpoint on a periodic schedule. Prometheus commonly uses this model: the application exposes an endpoint, and Prometheus discovers targets and scrapes the data.

**Push (publish):** the application or registry actively sends metrics to a backend, gateway, or collector on a periodic schedule or over a protocol supported by the registry. Many SaaS registries and step-based registries operate under this model.

| Criterion | Pull / scrape | Push / publish |
| --- | --- | --- |
| Data transfer initiator | Monitoring server | Application, registry, or agent |
| Connection point | Backend calls the application's endpoint | Application connects outbound to backend/collector |
| Instance discovery | Backend needs service discovery or a target list | Application usually knows the receiving endpoint |
| Target inspection | Can monitor scrape status and scrape duration | Must monitor send errors, publish latency, and collector health |
| Suitable environment | Infrastructure that allows the backend to access application endpoints | Environments allowing only outbound traffic or backends providing an ingestion API |
| Short-lived tasks | Requires an appropriate retention/scrape solution to prevent jobs from finishing before the scrape | Can send data before the process exits, depending on the registry and flush mechanism |

Pull generally gives the monitoring server control over sampling cadence and reveals which targets cannot be scraped. Push fits when applications cannot expose an endpoint to the monitoring system, or when the organization already has a collector/backend receiving data. With push, the application must handle endpoint configuration, authentication, timeouts, retries, and shutdown according to the registry's guidelines.

Do not choose based on protocol name alone. Consider the actual network path between the application, collector, and backend, as well as who is responsible for discovering new or vanished instances.

## 3. Common Registry Groups

Micrometer provides many registries integrated with different backends. The table below describes common roles; specific capabilities depend on the Micrometer version, backend client, and configuration.

| Registry | Common model | When to consider |
| --- | --- | --- |
| `PrometheusMeterRegistry` | Pull via scrape endpoint | Systems using Prometheus or Prometheus-compatible exposition |
| `DatadogMeterRegistry` | Periodic push to Datadog or configured endpoint | Organizations using Datadog with corresponding API keys/agent/network |
| `OtlpMeterRegistry` | OTLP push to OpenTelemetry Collector or OTLP endpoint | Wanting to standardize metrics export paths through the OpenTelemetry Collector |
| `StatsdMeterRegistry` | Send datagrams over the StatsD protocol | Systems that already have a StatsD-compatible agent or daemon receiving metrics |
| `GraphiteMeterRegistry` | Push over the Graphite protocol | Infrastructure using Graphite/Carbon |
| `InfluxMeterRegistry` | Push over the InfluxDB protocol | InfluxDB backend is the existing metrics/time-series platform |
| `SimpleMeterRegistry` | Stored in memory, not exported to an external system | Unit tests or local examples |
| `CompositeMeterRegistry` | Forwards the same meters to multiple child registries | Need to fan out to multiple backends or perform controlled migration |

`CompositeMeterRegistry` is not a standalone storage backend. It is a composite registry that forwards recording operations to the child registries added to it. `SimpleMeterRegistry` is also not a production choice for sending metrics; data exists only in the process's memory.

## 4. Choosing by Protocol and Network Topology

Before adding a dependency, sketch the data path:

- With Prometheus pull, Prometheus must be able to resolve target addresses and connect to the metrics endpoint. If applications sit behind NAT, in a private network, or only have outbound access, resolve the topology first.
- With OTLP push, applications typically send to an OpenTelemetry Collector. The collector can receive metrics from multiple services, apply processors, add resource attributes, and export onward to backends.
- With Datadog or SaaS registries, determine whether the application sends directly to the service or via an agent on the internal network. Configure endpoints and credentials according to the chosen architecture.
- With StatsD, determine UDP/TCP transport, agent address, datagram loss tolerance, and how the backend interprets metric types.

Questions to answer before choosing:

1. Can the application expose an endpoint for the monitoring server?
2. Does the infrastructure allow inbound, outbound, or only communication through a collector/agent?
3. Is there service discovery for pods, VMs, and short-lived jobs?
4. When the network disconnects, does the registry buffer/retry or can step data be lost?
5. Who operates the collector, credentials, certificates, and protocol upgrades?

The protocol must align with network policies and the team's operational capabilities. A centralized collector architecture can reduce direct backend connections from individual services, but adds a component that needs monitoring and scaling.

## 5. Choosing by Statistical Capabilities

Not every registry represents all meters or statistics the same way. Before choosing, list the questions dashboards and alerts need to answer:

- Are count and total time of a `Timer` needed?
- Are histogram buckets needed to compute aggregated p95/p99 across multiple instances?
- Are client-side percentiles needed per instance?
- Are SLO buckets at specific thresholds needed?
- Does the backend support `LongTaskTimer`, `FunctionCounter`, `FunctionTimer`, and `Gauge` the way the application needs?
- Are exemplars or linking metrics with traces needed?

`publishPercentiles(...)` computes percentiles on the client side. Per-instance percentile values cannot be accurately aggregated into a service-wide percentile. Histogram buckets allow the backend to aggregate buckets before computing quantiles, but increase time series count and storage cost.

Example histogram configuration for a timer:

```java
import java.time.Duration;

Timer requestTimer = Timer.builder("http.server.requests.custom")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1))
    .register(registry);
```

Before relying on this configuration, verify whether the registry and backend export/receive histograms in the required format. A builder API may accept the configuration, yet actual support and export format are still determined by the specific registry.

## 6. Step-Based vs. Cumulative Semantics

An important criterion is how the registry exports cumulative values.

- Cumulative registries typically export counters that increase monotonically over the meter/process lifetime. Prometheus scrapes snapshots and uses `rate()` or `increase()` to compute rates or increases over a query window.
- Many push registries are based on `StepMeterRegistry`, dividing data into step windows and exporting the increment produced during the completed window. How the backend receives and interprets deltas depends on the registry.

| Question | Cumulative registry | Step-based registry |
| --- | --- | --- |
| What a counter represents | Cumulative total | Usually the increase within the step |
| Rate calculation | Backend computes from samples, e.g., PromQL `rate()` | Backend may receive step-based delta/rate |
| Window | Determined by query or backend | Configured on the registry via step duration |
| What to check | Resets, scrape interval, instance labels | Step duration, publish schedule, retries, and delta semantics |

Do not mechanically apply PromQL `rate()` to data that is already a per-step delta. If you switch registries, review queries, dashboards, and alerts because the same meter name can carry different semantics.

## 7. Choosing by Runtime Environment

**Kubernetes and Prometheus:** pull is usually natural when Prometheus or the Prometheus Operator can discover services/pods and scrape endpoints. You must manage annotations/service monitors, ports, paths, network policies, and endpoint security.

**Systems using SaaS metrics services:** push registries can fit when the organization already uses a backend like Datadog, has API keys or agents, and has established credential management processes. Check ingest limits, retries, and costs for custom metrics.

**Multi-network or multi-backend environments:** the OpenTelemetry Collector can act as an OTLP receiver, processing and routing data. This decouples application configuration from individual target backends, though it requires operating the collector, pipelines, and backpressure handling.

**Short-lived or batch jobs:** pull carries the risk of jobs finishing before the next scrape occurs. You can use a push gateway or an appropriate push registry, but you need policies for cleaning up job data, identifying jobs, and avoiding keeping stale series indefinitely. A push gateway does not replace Prometheus's scrape mechanism; Prometheus still scrapes the gateway.

**Unit tests:** use `SimpleMeterRegistry` to verify meter logic without sending data externally. These tests do not verify the protocol or export format of the production registry.

## 8. Integrating a Registry in Spring Boot

In Spring Boot, add the desired registry dependency so auto-configuration creates the appropriate registry. For example, with Prometheus:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose the Prometheus endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Prometheus can scrape `/actuator/prometheus` when the application is running and the endpoint is properly secured/exposed. With a push registry, add the corresponding dependency and configure the endpoint, step, and credentials according to the Spring Boot and registry versions in use. Datadog example in Spring Boot 3.x:

```yaml
management:
  datadog:
    metrics:
      export:
        api-key: ${DD_API_KEY}
        step: 30s
```

Do not commit API keys to the repository. Use a secret manager or environment variables provided by the deployment platform. Configuration prefixes may differ across Spring Boot versions; check your project version's configuration metadata before applying.

In business code, inject `MeterRegistry` via constructor:

```java
@Component
public class CheckoutMetrics {
    private final Counter accepted;

    public CheckoutMetrics(MeterRegistry registry) {
        this.accepted = registry.counter("checkout.accepted");
    }

    public void orderAccepted() {
        accepted.increment();
    }
}
```

Do not create a new registry inside each service or request. If Spring Boot has already configured a registry, use the injected registry so the exporter can read the application's meters.

## 9. When to Use CompositeMeterRegistry?

`CompositeMeterRegistry` is useful when you need to send the same instrumentation to multiple registries, such as Prometheus and a SaaS backend during a migration phase. You can create a composite and add child registries:

```java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
composite.add(prometheusRegistry);
composite.add(datadogRegistry);

Counter requests = composite.counter("api.requests");
requests.increment();
```

Each increment is forwarded to the child registries. This avoids writing two pieces of instrumentation for the same event. However, fan-out increases traffic and cost; the same data exported to two backends can also be double-counted if dashboards query both sources.

Avoid accidentally registering the same child registry multiple times or using both an auto-configured composite and a manually created composite that is not managed by the exporter. In Spring Boot, understand which registries are auto-configured and which registry is actually injected before assembling your own.

Composite does not resolve semantic differences. One child registry may export cumulative values while another exports step deltas; histogram and tag naming may also differ. Dashboards must understand the source backend and avoid summing duplicates of the same event.

## 10. Security and Label Data Management

Metrics endpoints and push paths can expose operational information. Pull endpoints should restrict network access, consider authentication/TLS at the appropriate layer, and avoid exposing unnecessary management endpoints to the Internet.

For push registries:

- Store API keys and tokens in a secret manager or environment variables.
- Use TLS and environment-appropriate endpoints.
- Configure timeouts, retries, and buffer limits according to registry capabilities.
- Do not log credentials when publish errors occur.
- Monitor authentication errors, ingest limits, and send durations.

Do not include sensitive data or personal identifiers in tags. Avoid `userId`, `orderId`, email, tokens, request ID, trace ID, and raw URLs. Tags should have a bounded set of values such as `method`, `status`, `region`, or `result`. High cardinality both increases backend costs and risks leaking data that should not be exported.

## 11. Operating When the Backend or Network Fails

Push registries may send periodically and retain part of the data in memory. If publishing fails, retry, buffering, data dropping, and shutdown flush behaviors depend on the implementation. Pull registries can continue serving the metrics endpoint even when the scraping backend is temporarily unreachable, though missed scrapes will not automatically be backfilled from application history.

Determine beforehand:

- Is data lost if the application stops abruptly?
- Does the registry retry and limit retry duration?
- Is the buffer bounded to avoid excessive memory usage?
- Does shutdown flush the final step and have a timeout?
- Are there logs/metrics reporting export errors and export latency?
- When the backend returns errors or throttles, is application request latency impacted?

Metrics are observability signals, not durable transaction stores. Do not use a registry as a replacement for event logs or business data that must not be lost.

## 12. Testing and Verifying the Chosen Registry

Layer-by-layer verification helps distinguish instrumentation bugs from export failures:

1. **Unit tests:** use `SimpleMeterRegistry` to verify counter increments, timer count/time recording, and correct tags.
2. **Registry tests:** instantiate the actual production registry, register sample meters, and inspect how it maps names, units, tags, and meter types.
3. **Export tests:** for pull, call the exposition endpoint; for push, inspect requests sent to a test server or collector.
4. **Integration tests:** start the application with deployment configuration, verify the backend receives data, and confirm dashboards query correctly.
5. **Failure tests:** simulate an unavailable backend or invalid credentials to verify timeouts, retries, logging, and shutdown.

Example unit test independent of any backend:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Counter counter = registry.counter("checkout.accepted");

counter.increment();

assertThat(registry.get("checkout.accepted").counter().count())
    .isEqualTo(1.0);
```

This test only verifies meter logic. It does not prove Prometheus can scrape the endpoint, Datadog receives API requests, or an OTLP collector receives batches. Those checks require real registries and transports or suitable test doubles.

## 13. Registry Selection Process

You can use the following sequence to make a verifiable decision:

1. **Choose the backend and protocol:** identify the existing metrics storage system and the communication standards it supports.
2. **Choose the transport model:** pull if the backend can scrape; push if the application must send to an agent/collector/backend.
3. **Confirm required meters:** list the Counter, Gauge, Timer, DistributionSummary, LongTaskTimer, function meters, and histograms needed.
4. **Confirm semantics:** cumulative or step, units, percentile calculation, and reset handling.
5. **Evaluate the environment:** service discovery, network policies, TLS, credentials, short-lived jobs, and shutdown.
6. **Estimate costs:** number of meters, tag combinations, bucket counts, scrape/publish intervals, and ingest limits.
7. **Test export:** verify actual data at the endpoint or collector before building dashboards and alerts.

| Scenario | Initial choice direction | Points to verify |
| --- | --- | --- |
| Kubernetes with Prometheus scraping | Prometheus registry | Service discovery, endpoint, histograms, and labels |
| Outbound-only to SaaS | Backend's push registry | API key, step, retries, ingest limits |
| Standardize through a collector | OTLP registry | OTLP endpoint, temporality, collector processors and exporters |
| Need to send to multiple places simultaneously | Composite or collector fan-out | Avoid duplicate sending, semantic differences, and costs |
| Unit tests | SimpleMeterRegistry | Do not use it to draw conclusions about production export |

## 14. Common Pitfalls

| Symptom | Causes to check |
| --- | --- |
| Prometheus endpoint not visible | Missing registry dependency, endpoint not exposed, or security configuration blocking access |
| Push registry not sending data | Wrong endpoint/credentials, blocked network egress, or publisher not configured |
| Counter appears to drop periodically | Registry may export per-step deltas; verify semantics before assuming a reset |
| Dashboard p95 does not aggregate properly | Backend is not receiving histogram buckets or client-side percentiles are in use |
| Data is doubled | Same meter exported to multiple registries/backends and then summed together |
| Data lost on shutdown | Not flushed or shutdown timeout shorter than publish duration |
| Cardinality spikes sharply | Tags contain IDs or histograms enabled for too many meters/buckets |
| Unit tests pass but production has no metrics | SimpleMeterRegistry does not test transport and exporter |

When troubleshooting, check in order: dependencies and auto-configuration, the actual injected registry, endpoint/step configuration, raw exported data, and finally dashboards and PromQL. This isolates the fault at the right layer.

## 15. Application Principles

Choose a registry based on backend, protocol, network topology, meter types, and required statistical capabilities. Pull fits when the monitoring server can scrape endpoints; push fits when the application needs to send to a backend or collector. Prometheus typically uses cumulative semantics, whereas many push registries use step-based semantics; this directly affects how data is queried and interpreted.

In Spring Boot, add the registry dependency and use auto-configuration along with the injected `MeterRegistry`. Verify histograms, percentiles, units, and labels at the export endpoint before writing dashboards. Finally, account for security, cardinality, retries, shutdown, and ingest costs. A suitable registry must satisfy both technical requirements and long-term system operability.
