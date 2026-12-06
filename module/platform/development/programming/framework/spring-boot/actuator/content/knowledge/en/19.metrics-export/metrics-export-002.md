# Choosing the right MeterRegistry for your observability stack

`MeterRegistry` is where Micrometer registers and manages measurements such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. The registry also determines how those measurements are formatted for delivery to a monitoring system.

In a Spring Boot Actuator application, choosing a registry starts from your operational stack's ingestion path. A familiar backend name is not enough to pick configuration: it might ingest data through a collector, OTLP, StatsD, or a Prometheus pipeline. The right registry must match the ingestion path actually deployed.

This lesson guides choosing by protocol, pull/push model, distribution representation, and application lifecycle, then verifying data through the full observability flow.

## 1. Distinguishing the four components

```mermaid
flowchart LR
    A[Application code and instrumentation] --> B[MeterRegistry]
    B --> C[Scrape endpoint or exporter]
    C --> D[Collector or ingestion tier]
    D --> E[Storage and query backend]
```

Not every architecture includes an intermediary collector. With Prometheus pull, Prometheus actively reads the endpoint; with push exporters, the application or an intermediary actively sends data.

| Component | Responsibility | Example |
|---|---|---|
| Instrumentation | Defines operations and quantities to measure | Recording order processing duration |
| MeterRegistry | Manages meters and maps to export model | Prometheus or OTLP registry |
| Collector/agent | Receives, processes, and routes pipeline data | Collector receiving OTLP on internal network |
| Backend | Storage, querying, dashboards, and alerting | Organization's time-series platform |

Actuator provides management endpoints and auto-configuration integration. It does not turn every registry into a historical time-series store. JSON from `/actuator/metrics` is useful for diagnostics, not a replacement for the export protocol required by a backend.

## 2. Questions to answer before choosing

Before adding dependencies, clarify:

1. **What is the ingestion point?** A Prometheus scraper, OTLP collector, StatsD agent, or vendor-specific API?
2. **Who initiates connections?** Is the monitoring system allowed to reach application endpoints, or can the app only initiate outbound connections?
3. **How long does the application live?** Continuous service, multi-minute worker, or very short-lived job?
4. **What data types are needed?** Only counts/gauges, average durations, SLO ratios, or cluster-wide aggregated percentiles?
5. **Which intervals matter?** How must scrape intervals, publish intervals, and evaluation windows align?
6. **Where is identity managed?** Are service name, environment, instance, and cluster added by the app or collector?
7. **Which costs need control?** Cardinality, buckets, app memory, network bandwidth, and backend ingestion volume?

The outcome should be a concrete statement, such as: "Long-running service; internal Prometheus reaches the management port; need HTTP 5xx ratio and service-aggregated p95; 15-second scrapes." That decides architecture far better than "we use Grafana." Grafana queries many data-source types and does not dictate the application's registry.

## 3. Comparing registry families

| Registry group | Common model | Fits when | What to verify |
|---|---|---|---|
| Prometheus registry | Pull via exposition endpoint | Prometheus or compatible scraper reaches app | Discovery, scrape path, permissions, histograms |
| OTLP registry | Periodic push to OTLP receiver | Collector or backend ingests OTLP metrics | Right protocol/endpoint, temporality, histograms, resource attributes |
| Backend-specific API registry | Push to service API | Org standardized that backend's API and accounts | Credentials, publish interval, API limits, meter support |
| StatsD registry | Sends to compatible agent/receiver | Infra already has StatsD path for agent forwarding | Protocol flavor, transport, labels, data loss behavior |
| Simple registry | Holds measurements in-process | Learning, testing, or local meter inspection | Does not ship data to any backend |
| Composite registry | Fans measurements out to child registries | Backend migrations or deliberate multi-target export | Cost, duplicate data, semantic differences across targets |

Rows in this table are guidelines, not a guarantee every registry supports identical features. Check exact dependencies and configuration for your project's Spring Boot and Micrometer versions.

## 4. Choosing the Prometheus registry for pull flows

The Prometheus registry fits when collectors can discover and reach application instances.

Typical flow:

```text
Application records meters
  → registry builds exposition output
  → Actuator exposes /actuator/prometheus
  → Prometheus proactively scrapes
  → data is stored and queried
```

Gradle dependency example, letting Spring Boot manage versions:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Configuration example under Spring Boot 3.x property structure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  prometheus:
    metrics:
      export:
        enabled: true
```

Use the property namespace matching your project version; never mix property keys from different Spring Boot generations expecting identical behavior.

Illustrative local scrape config:

```yaml
scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets: ['localhost:8080']
```

`localhost` resolves from the Prometheus process. If Prometheus runs in a container, it points to that container's loopback, not automatically to the host or Spring Boot container.

The Prometheus registry does not mean the application directly sends remote-write requests. Scrape exposition and remote write are distinct protocols. If your org uses Prometheus or an agent to scrape and then remote-write to a backend, remote write belongs to that pipeline tier.

This model's advantage is easy inspection of app output and Prometheus scrape status. Challenges to solve are discovery, inbound reachability, and target lifecycle. A job exiting before the first scrape may leave zero collected data.

Exposure only publishes the endpoint over web. Authentication, management port, TLS, and network limits must align with the collector. Expose only needed endpoints over the designed management access path.

## 5. Choosing the OTLP registry when a matching receiver exists

The OTLP registry fits when applications send metrics to a collector or backend exposing a compatible OTLP receiver. The collector can centralize routing, metadata enrichment, and backend forwarding.

Dependency example:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-otlp'
```

Configuration example under Spring Boot 3.x property structure, with an environment-provided OTLP HTTP metrics receiver:

```yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector:4318/v1/metrics
        step: 30s
```

`otel-collector` is an illustrative hostname; the receiver must exist, listen on `/v1/metrics`, and accept the format sent by the exporter. Never point it at an OTLP gRPC-only port assuming all OTLP variants are interchangeable.

In this model, you do not need to expose the Prometheus endpoint just for the OTLP exporter to ship metrics. If you also expose Prometheus, have an explicit separate reason for doing so.

Before choosing, verify with the ingestion pipeline:

- Supported metric types and units.
- Cumulative vs. delta temporality across pipeline stages.
- How histograms and boundaries are represented.
- How service, instance, and resource attributes are populated.
- Auth, TLS, timeouts, batch limits, and send-failure handling.

Do not assume Micrometer tags automatically become every resource attribute expected by the backend. Align identity mapping across application, exporter, and collector.

Configuring OTLP metrics also does not configure tracing or logging. If the app already runs an OpenTelemetry agent or another metrics export path, verify you are not collecting the exact same measurement twice. Two paths sending one signal into one backend can create duplicates or hard-to-distinguish series.

## 6. When to use backend-specific or StatsD registries?

Backend-specific registries fit when an org has standardized accounts, ingestion APIs, and operational practices for that vendor. The upside is direct integration; the trade-off is managing endpoint config, credentials, and API limits inside applications.

Questions to clarify:

- Does the exporter send periodically or per event?
- Are exported metrics cumulative or interval-based?
- Does the backend support tags and histograms as the app expects?
- On publish failure, is data retried, buffered, or dropped?
- How are credentials rotated and injected per environment?

For StatsD, pick the matching flavor and receiver. Variants extend tag support or distribution handling differently; never assume every StatsD-named server shares identical semantics.

Transport matters too. UDP fits low-overhead telemetry without delivery guarantees like a durable queue. Running an agent close to the app shortens network hops, yet does not turn monitoring metrics into an exact durable event ledger.

Adopt these registries when that ingestion path is an intentional part of your architecture, rather than adding multiple exporters simply because dependencies are easy to include.

## 7. Distribution representation is a key selection criterion

Counters and gauges are relatively easy to map; histograms and percentiles often decide whether a registry satisfies dashboard and SLO needs.

Suppose you need p95 across all requests of ten instances. That requires distribution data aggregable in a way the backend understands. You cannot average ten per-instance p95 numbers and call it service p95.

With Prometheus classic histograms, the app exports buckets, count, and sum, and the backend derives percentiles from summed buckets. With OTLP or vendor-specific paths, verify how histograms are represented and aggregated in that pipeline.

A timer does not automatically export full histograms just because a registry was chosen. Distribution policy must still be configured on target meters, for example:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: true
      minimum-expected-value:
        checkout.processing: 5ms
      maximum-expected-value:
        checkout.processing: 5s
      slo:
        checkout.processing: 200ms,1s,5s
```

Keys use the Micrometer name `checkout.processing`, not a backend-converted name. The registry and backend must also support this configuration with the intended semantics.

Ask verification questions:

1. Can you compute the ratio at or below `200 ms` from ingested data?
2. Can you aggregate the same histogram across instances?
3. What is the exported unit of duration?
4. How are observations exceeding the finite upper bound represented?
5. Do generated buckets and series stay within budget?

Until those answers are clear, adding a dependency does not mean integration is done.

## 8. SimpleMeterRegistry for local observation

`SimpleMeterRegistry` keeps data in-process and is useful for learning or testing instrumentation:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class LocalMetricsExample {
    public static void main(String[] args) {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter counter = registry.counter("orders.created", "channel", "web");
            counter.increment(3);

            System.out.println(counter.count());
        }
    }
}
```

This prints `3.0`, yet no external backend receives that value. Seeing a meter in `/actuator/metrics` also does not prove an exporter is shipping it externally.

Simple registry works well for checking meter names, tags, and recording logic. It is insufficient for validating production export names, wire protocols, histograms, or temporality. Those must be tested against the actual selected registry and receiver.

In Spring Boot apps, inject the application-configured `MeterRegistry`. Never create a standalone simple registry inside business code expecting measurements recorded there to appear in Prometheus or OTLP.

## 9. CompositeMeterRegistry when multiple export targets are needed

A composite registry lets instrumentation record once while forwarding measurements to multiple child registries. Valid use cases include:

- Running old and new backends in parallel during a migration.
- Sending to two systems with distinct, well-defined roles.
- Validating a new pipeline on a bounded test scope.

Spring Boot coordinates auto-configured registries automatically; when multiple registries coexist, verify which registry gets injected and which child registries are active.

Composite does not force every backend into one statistical model. The same timer can be represented by two registries with different names, units, and export structures.

Key considerations:

- Each target can add memory, network, and backend cost.
- If two paths terminate at one backend, check for duplicate ingestion.
- Evaluate histogram policies per registry rather than assuming every target needs equal granularity.
- Adding a child registry later does not replay past events; never treat composite as a durable buffer.
- Once migration ends, remove the retired exporter rather than leaving it shipping indefinitely.

Never add a second registry "just as a backup" without defining who operates and queries that second destination.

## 10. Application lifecycle and collection cadence

| Workload pattern | What to evaluate |
|---|---|
| Long-running services | Discovery, scrape/publish intervals, restart resets, query windows |
| Bursty workers | Preserving signals after bursts end; separating zero from missing data |
| Very short-lived jobs | May finish before scrape/publish; need lifecycle-aligned collection path |
| Rapidly churning instances | Instance cardinality, churn, target cleanup, stale data handling |

Push does not magically solve every short-lived job issue. If an exporter publishes every `30 s` while a process runs for `2 s`, data may still go unsent. On abrupt termination, shutdown hooks may not run.

For short jobs, evaluate a suitable pipeline such as an agent/collector, supported flush-on-completion publishing, or a longer-lived orchestrator reporting job outcomes. If considering a pull gateway, design job identities and stale-data cleanup carefully to prevent alerts from obsolete runs.

Scrape interval, publish step, and dashboard windows are distinct concepts. Never assume changing an exporter's `step` makes Prometheus scrape faster, or that faster dashboard refresh creates more samples.

## 11. Keeping instrumentation code backend-agnostic

Example business code using Micrometer's abstraction:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processing;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .register(registry);
    }

    public void observe(Runnable action) {
        processing.record(action);
    }
}
```

This code imports no concrete registry class. Backend policy, endpoints, and credentials live in integration config.

Source-code independence does not mean switching backends leaves dashboards untouched. When changing registries, still verify:

- Metric names and unit conventions.
- Tags/attributes and instance identity.
- How count, sum, max, and histograms are represented.
- Cadence, temporality, and aggregation windows.
- Queries, recording rules, dashboards, and alerts tied to old schemas.

Avoid static or ad-hoc registries across classes when the app already provides a managed registry. Otherwise meters easily land somewhere outside the monitored export path.

## 12. Controlling cardinality before adding export destinations

A registry cannot make an unbounded tag design cheap. A meter tagged with `user_id`, `order_id`, or dynamic URLs can spawn massive series counts even with one backend.

For a classic histogram with `B` buckets including `+Inf`, the core footprint is roughly:

```text
(B + 2) × actual tag combinations × instances
```

The two additional series are count and sum; auxiliary series increase total counts further. If your combination count already spans all instances, do not multiply by instances again.

When exporting to two targets, calculate backend and network cost separately for each target; never assume composite adds negligible constant overhead.

Use stable tags like service, environment, operation type, or templated route. Put per-request details into traces or logs under proper data governance instead of unbounded metric labels.

## 13. Workflow to verify the chosen registry

### 13.1. Confirm config and active registry

Verify expected dependencies, ensure exporter `enabled` flags apply in the target environment, and confirm code uses the managed registry. The same application can start cleanly while recording only in memory if the export path is misconfigured.

### 13.2. Generate a clear test signal

Pick a counter or timer with finite tags. Record representative test activity, including slow or SLO-exceeding samples if testing distributions.

Never use random request IDs to "tag" test metrics; pick a dedicated test metric name and small controlled tag instead.

### 13.3. Check at the application boundary

- For Prometheus: read exposition from an authorized management endpoint.
- For OTLP/API push: inspect exporter status, send errors, and receiver logs.
- For StatsD: verify the agent/receiver gets the right transport and flavor.

A log line saying "exporter initialized" does not prove the backend stored data.

### 13.4. Check at the backend

Look up the metric by exported name, right service/instance, and matching time window. Verify units, tags, counts, and distributions. For periodic scrape or push counters, wait long enough for multiple samples before evaluating rates.

### 13.5. Exercise lifecycle and disconnect scenarios

In a test environment, observe restarts, scaling, and controlled disconnects. Determine what data can be lost, how signal loss is detected, and whether recovery causes double-counting.

Standard registries and exporters are not durable queues guaranteeing replay of every measurement. If architecture demands durable buffering/retry, solve and test that requirement inside the collection pipeline.

## 14. Selection scenarios

### Scenario A: HTTP service on a cluster already running Prometheus

Prometheus has discovery and reaches management endpoints. Operations need RPS, error ratios, and aggregated p95. Pick the Prometheus registry, enable histograms deliberately, verify scraping, and query over consistent label scopes.

Do not add OTLP just because tracing uses OTLP if there is no requirement to export metrics over that path.

### Scenario B: Network policy allows only outbound traffic to a collector

Platform engineering provides an OTLP HTTP metrics receiver and handles forwarding to the backend. The OTLP registry is a natural candidate, provided endpoint, credentials, temporality, histograms, and service identity are verified.

Do not open a public scrape endpoint to circumvent an agreed network architecture.

### Scenario C: Migrating backends while comparing numbers

Run two registries for a bounded transition period. Share instrumentation, align units and windows rather than demanding every raw point match identically across export models. Remove the legacy exporter once verification completes and queries are migrated.

### Scenario D: Job finishing in seconds

Do not decide based solely on Prometheus existing in the backend. Evaluate whether scrapers can catch the job or exporters can flush before exit. Pick a pipeline aligned with job lifecycle and handle stale results cleanly.

## 15. Hands-on exercise

Pick a Spring Boot app with a business counter and timer:

1. Document the ingestion path actually provided by your environment.
2. Choose a registry, stating reasons based on network direction and lifecycle.
3. Add dependencies and config using the namespace matching your project version.
4. Define finite tags and keep business code using the injected `MeterRegistry`.
5. Record measurements, verify at app/receiver, then locate them in the backend.
6. Verify count, sum, units, and one timer SLO boundary.
7. Restart the test app and observe resets and missing-data states.
8. Estimate series count and send volume before considering a second registry.

Your notes should document registry, protocol, ingestion endpoint, interval/step, histogram policy, tags, and how exporter failures are detected. Never put credentials in reports or metric labels.

## 16. Completion criteria

A `MeterRegistry` selection meets requirements when:

- It matches the monitoring stack's real protocol and receiver.
- It fits network connection direction and application lifecycle.
- It supports needed counts, gauges, SLOs, and percentiles as handled by the backend.
- Names, units, and service/instance identities follow clear conventions.
- Cardinality, bucket, and multi-target export costs fit within evaluated budgets.
- Measurements are confirmed in the backend, not merely in-app memory.
- Missing data, export failures, and restart effects have clear detection mechanisms.

A registry bridges in-code measurements and the monitoring system's data model. Selecting by ingestion path and operational questions yields a verifiable integration rather than merely an installed metrics dependency.
