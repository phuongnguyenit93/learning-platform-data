# Collecting Metrics with Micrometer and Choosing the Right Export Mechanism

> **Chapter:** Spring Boot Integration. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how Spring Boot Actuator and Micrometer collect metrics inside a Java application, and how to choose the appropriate export path to InfluxDB: direct push via `InfluxMeterRegistry`, shipping through Telegraf via StatsD, or having Telegraf scrape a Prometheus endpoint. The focus is on meter semantics, export intervals, tags/cardinality, API compatibility across InfluxDB 1.x/2.x/3.x, and pipeline reliability.

## 1. Objectives and Scope

Spring Boot can automatically collect numerous metrics for the JVM, HTTP server, datasources, caches, and framework components. Micrometer provides a unified API for applications to record custom counters, timers, gauges, and distribution summaries. The registry determines how those meters are exported to the target monitoring system.

After this lesson, learners can:

1. Explain the roles of Actuator, Micrometer, `MeterRegistry`, and exporters.
2. Choose the right meter type for event counts, processing durations, current values, and size distributions.
3. Add custom metrics and tags with controlled cardinality.
4. Configure `micrometer-registry-influx` to send directly to InfluxDB 1.x or 2.x.
5. Understand the limitations of using InfluxMeterRegistry with InfluxDB 3 via compatibility write APIs.
6. Configure Telegraf to accept StatsD from Micrometer or scrape Spring Boot's Prometheus endpoint.
7. Choose among direct push, UDP StatsD, Prometheus pull, and OTLP/collector pipelines.
8. Verify step intervals, batching, export failures, timestamps, retention, and observability when the application loses connectivity.

**Scope:** this lesson focuses on Spring Boot application metrics and export paths to InfluxDB. Micrometer is a metrics collection facade; this lesson does not go deep into tracing, logging, alert rules, or dashboard queries. Configuration examples must be adapted to the deployed Spring Boot, Micrometer, Telegraf, and InfluxDB versions.

## 2. Metrics Collection and Export Architecture

### 2.1. Four Components

- **Spring Boot Actuator:** provides operational endpoints and automatic instrumentation for components such as HTTP servers, JVM, datasources, caches, and executors.
- **Micrometer:** unified measurement API; application code creates meters and records values without coupling to a backend.
- **MeterRegistry:** holds meters, manages identities, aggregates per step, and formats measurements for the target registry.
- **InfluxDB or Telegraf:** stores time-series data; Telegraf can receive metrics from applications or scrape endpoints before forwarding to InfluxDB.

### 2.2. Three Common Export Flows

~~~mermaid
flowchart TD
    A[Spring Boot application] --> B[Actuator + Micrometer]
    B --> C[InfluxMeterRegistry]
    C --> D[InfluxDB v1/v2 API]
    C --> E[InfluxDB 3 compatibility write]
    B --> F[StatsdMeterRegistry]
    F -->|UDP StatsD| G[Telegraf inputs.statsd]
    B --> H[PrometheusMeterRegistry]
    H -->|HTTP scrape /actuator/prometheus| I[Telegraf inputs.prometheus]
    G --> J[Telegraf processors / outputs]
    I --> J
    J -->|outputs.influxdb_v3| K[InfluxDB 3 native write API]
    J -->|outputs.influxdb_v2| L[InfluxDB 2]
    D --> M[(Time-series storage)]
    E --> M
    K --> M
    L --> M
~~~

An application can use multiple registries simultaneously. Spring Boot creates a composite registry and adds each corresponding registry present on the runtime classpath. Consequently, having both Influx and Prometheus registries on the classpath can cause metrics to be sent to both destinations; enable/disable them intentionally to avoid unintended duplicate exports.

## 3. Actuator and Micrometer in Spring Boot

### 3.1. Minimal Dependencies

With Maven, use Spring Boot dependency management/BOM to manage versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-influx</artifactId>
    </dependency>
</dependencies>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "io.micrometer:micrometer-registry-influx"
}
~~~

Do not declare separate versions for Micrometer registries when the Spring Boot BOM already manages compatible versions. If managing Micrometer manually, keep `micrometer-core`, registries, and Spring Boot integration modules aligned.

### 3.2. Spring Boot Auto-Configures the Registry

When `micrometer-registry-influx` is on the runtime classpath, Spring Boot auto-configures `InfluxMeterRegistry` and adds it to the composite `MeterRegistry`. Applications normally only need to inject `MeterRegistry`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }
}
~~~

There is no need to manually create `InfluxMeterRegistry` in each service. Manually constructing an extra registry when auto-configuration already creates one can export the same metric twice.

### 3.3. Actuator Endpoints Are Not Export Pipelines

`/actuator/metrics` is for inspecting meters inside the application, for example:

~~~text
GET /actuator/metrics/http.server.requests
GET /actuator/metrics/jvm.memory.used
~~~

This endpoint is not an API that pushes metrics to InfluxDB. Exporting is performed periodically by the registry. If Telegraf needs to scrape metrics, the application requires the Prometheus registry and an explicitly exposed `/actuator/prometheus` endpoint.

### 3.4. Customizing Common Tags

You can attach stable metadata to all meters, such as service, environment, and region. A common approach is `MeterRegistryCustomizer`; the import package for `MeterRegistryCustomizer` varies across Spring Boot generations, so use the import matching your Spring Boot version.

~~~java
registry.config().commonTags(
    "service", "orders-api",
    "environment", "production",
    "region", "ap-southeast-1"
);
~~~

Configure common tags before meters are registered. Never put user IDs, request IDs, session IDs, emails, or URLs containing path parameters into common tags.

## 4. Choosing the Right Meter Type

Micrometer supports `Counter`, `Timer`, `Gauge`, `DistributionSummary`, `LongTaskTimer`, `FunctionCounter`, `FunctionTimer`, and `TimeGauge`. Each meter type has specific semantics; choosing the wrong one makes dashboards hard to interpret.

| Meter Type | Question It Answers | Example |
| --- | --- | --- |
| Counter | How many events occurred? | Number of rejected orders |
| Timer | How many executions occurred and how long did they take? | HTTP handling or report generation duration |
| Gauge | What is the current value? | Requests currently waiting in a queue |
| DistributionSummary | Distribution of non-duration measurements? | Payload sizes, items per batch |
| LongTaskTimer | How long has a long-running task been running? | Long-running data sync job |
| FunctionCounter | Reads a cumulative counter from another object | Total events inside a library |

### 4.1. Counter

A Counter only increases by positive amounts. When building dashboards or alerts, rate over a time window usually matters more than the cumulative sum since process startup. Counters reset when the application restarts.

~~~java
Counter rejected = Counter.builder("orders.rejected")
    .description("Number of rejected orders")
    .tag("reason", "validation")
    .register(registry);

rejected.increment();
~~~

Do not create a separate Counter for events already counted by a Timer or DistributionSummary. Timers and DistributionSummaries already emit count alongside related statistics.

### 4.2. Timer

A Timer records execution count and total duration; the registry can export count, total time, max, and histograms depending on configuration.

~~~java
Timer processing = Timer.builder("orders.processing")
    .description("Order processing duration")
    .tag("operation", "submit")
    .register(registry);

processing.record(() -> orderService.submit(order));
~~~

Once a method is measured with a Timer, do not create an extra Counter merely to count method invocations. If you need latency percentiles, use a Timer and query the exact fields/units exported by your registry.

### 4.3. Gauge

A Gauge reflects the current value, not a cumulative total. Micrometer typically holds a weak reference to the measured object; the application must keep that object alive, otherwise the gauge can disappear.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

private final AtomicInteger queueDepth = new AtomicInteger();

public void registerQueueGauge(MeterRegistry registry) {
    Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
        .description("Current number of queued jobs")
        .register(registry);
}
~~~

Never use a Gauge to count events that have occurred. Use a Counter for cumulative request counts, and a Gauge for currently active requests.

### 4.4. DistributionSummary and Histograms

DistributionSummary fits payload sizes or item counts per batch. Timer fits durations. Histograms create additional buckets/series; enable them only when distribution analysis or SLO tracking is required. Percentiles computed locally on each instance do not aggregate accurately across multiple instances; histogram buckets aggregate better when bucket configurations match.

## 5. Designing Metric Names and Tags

### 5.1. Meter Identity

A meter is identified by its name and set of dimensions/tags. Every new tag value combination can create another time series. Cardinality grows as the product of tag combinations:

\[
\text{Series count} \approx
\text{Metric names} \times
\prod \text{distinct values of each tag}
\]

This is an approximation to understand dimensional impact; actual series count also depends on which tag combinations appear and which fields/measurements are stored.

### 5.2. Tags to Use and Tags to Avoid

| Suitable Tags (Finite Values) | Dangerous High-Cardinality Tags |
| --- | --- |
| `service=orders-api` | `user_id=...` |
| `environment=production` | `request_id=...` |
| `region=ap-southeast-1` | `session_id=...` |
| `method=POST` | `email=...` |
| `status=2xx/4xx/5xx` | `full_url=/orders/12345` |
| `operation=checkout` | `exception_message=...` |

If you need to trace a specific request, use traces/logs with a correlation ID rather than creating time-series tags per request.

### 5.3. Separating Stable Dimensions from Measured Values

- Tags: service, instance, region, operation, status class, queue name.
- Fields: count, duration, payload bytes, queue depth, CPU usage.
- Timestamp: sample recording timestamp or registry export timestamp.

Keep metric names and units consistent, such as `http.server.requests`, `orders.processing`, `worker.queue.depth`, `payload.size`. Never mint a new metric name for each tag value.

## 6. Direct Export via InfluxMeterRegistry

### 6.1. How It Works

`InfluxMeterRegistry` supports InfluxDB 1.x API and InfluxDB v2 API. The registry rate-aggregates metrics and pushes them on a `step` interval; data is buffered and combined before sending rather than issuing an HTTP request on every `increment()` or `record()`.

Key properties:

| Property | Meaning |
| --- | --- |
| `uri` | InfluxDB URL |
| `api-version` | Selects v1 or v2 API |
| `db` | Target database for v1 API |
| `org`, `bucket` | Organization and bucket for v2 API |
| `token` | Authentication token |
| `step` | Metric publish interval |
| `batch-size` | Maximum measurements in a single request batch |
| `compressed` | GZIP-compress batches before sending |
| `connect-timeout`, `read-timeout` | Network timeouts |
| `enabled` | Enable/disable the exporter |

### 6.2. Spring Boot Configuration for InfluxDB 2.x

Example `application.yml`:

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v2
        uri: https://influx.example.net:8086
        org: platform
        bucket: application-metrics
        token: ${INFLUX_TOKEN}
        step: 30s
        batch-size: 10000
        compressed: true
        connect-timeout: 2s
        read-timeout: 10s
~~~

In Spring Boot 3.x and 4.x, the property namespace is `management.influx.metrics.export`. Some older Micrometer guides show `management.metrics.export.influx`; follow the property metadata for your exact Spring Boot version rather than copying legacy configuration verbatim.

### 6.3. Spring Boot Configuration for InfluxDB 1.x

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v1
        uri: http://influxdb-v1:8086
        db: application_metrics
        user-name: metrics_writer
        password: ${INFLUX_PASSWORD}
        retention-policy: autogen
        step: 30s
        batch-size: 10000
        compressed: true
~~~

`db`, `user-name`, `password`, and `retention-policy` are v1 settings. Do not use `org`/`bucket` for InfluxDB 1.x. If authentication is enabled on the server, the account only needs write permission on the target database.

### 6.4. Step Is Not the Sampling Interval of Every Meter

`step: 30s` means the registry publishes approximately every 30 seconds. It does not mean methods are only measured once every 30 seconds. Every meter update is still recorded by Micrometer in process counters/accumulators; the registry exports snapshots/aggregates at each step.

An overly long step makes dashboards sluggish and smooths away short-lived spikes. An overly short step increases batch frequency, network requests, and storage overhead. Pick a step balancing desired observability latency and system load, aligned with downstream scrape or rollup intervals if applicable.

### 6.5. Enabling/Disabling Exporters Deliberately

Disable only the Influx registry:

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: false
~~~

Disable all default registries:

~~~yaml
management:
  defaults:
    metrics:
      export:
        enabled: false
~~~

When multiple registries exist on the classpath, verify each registry's configuration. If the same metric is pushed directly to Influx and scraped by Telegraf, dashboards may see two series with identical meaning yet different pipelines/timestamps.

## 7. Using InfluxMeterRegistry with InfluxDB 3

### 7.1. Distinguishing Registry APIs from Compatibility APIs

Micrometer's `InfluxMeterRegistry` currently supports v1 and v2 APIs. It is not a native InfluxDB 3 registry and does not send directly to `/api/v3/write_lp`.

InfluxDB 3 Core/Enterprise provides write compatibility endpoints:

- `/write`: v1 compatible.
- `/api/v2/write`: v2 compatible.
- `/api/v3/write_lp`: recommended native write API for new workloads.

Accordingly, you can test InfluxMeterRegistry against InfluxDB 3 via the v1 or v2 compatibility endpoint. This is a compatibility path for migrating existing workloads to the new server; run integration tests against the exact InfluxDB 3 and Micrometer versions you run.

### 7.2. Example Using v1 Compatibility Write

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v1
        uri: http://influxdb3:8181
        db: application_metrics
        token: ${INFLUX_DATABASE_TOKEN}
        auto-create-db: false
        step: 30s
        batch-size: 5000
        compressed: true
~~~

In the InfluxDB 3 v1 compatibility API, `db` specifies the target database; `Bearer` tokens are supported. Micrometer Influx v1 uses the Bearer scheme when `token` is configured. Create the database and write-scoped token before enabling the exporter; do not rely on legacy client auto-create behavior.

If choosing the v2 compatibility API, InfluxDB 3 uses the `bucket` parameter as the database name; `org` is ignored. This remains a compatibility write endpoint, not the native v3 API.

### 7.3. Compatibility Limitations to Verify

- The v1/v2 compatibility APIs accept Line Protocol but do not implement the full management APIs of InfluxDB 1.x/2.x.
- In InfluxDB 3, tags in a table are immutable; a tag and a field cannot share the same name within the same table.
- The `/write` and `/api/v2/write` compatibility write endpoints process batches all-or-nothing: a single invalid line can cause the entire batch to be rejected.
- `accept_partial` does not turn compatibility endpoints into partial-write endpoints. Native `/api/v3/write_lp` has separate partial-write semantics.
- `InfluxMeterRegistry` does not expose native v3 write endpoints; if native semantics or partial-write handling are needed, use Telegraf `outputs.influxdb_v3` or a dedicated bridge as the export layer.

### 7.4. When Not to Use the Direct Path

Avoid direct InfluxMeterRegistry via compatibility APIs if:

- Organizational standards require all new writes to use the native v3 endpoint.
- Partial writes and per-line error handling are needed.
- Multiple metric sources need standardization at a single agent.
- You want centralized retries/buffering/transforms in Telegraf.
- You need to scrape both application metrics and other node/service exporters.

In those cases, use Prometheus scraping or StatsD/Telegraf to feed metrics into an agent and write via `outputs.influxdb_v3`.

## 8. Exporting via Telegraf Using StatsD

### 8.1. StatsD Flow

Micrometer includes `StatsdMeterRegistry`. To emit the format Telegraf parses directly, configure `StatsdFlavor.Telegraf`. The registry sends metrics over UDP to the StatsD agent; Telegraf `inputs.statsd` opens a listener and converts messages into internal metrics.

Maven dependency:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
~~~

Spring Boot configuration:

~~~yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: telegraf
        host: telegraf
        port: 8125
        protocol: udp
        step: 10s
~~~

Micrometer uses the Telegraf flavor to generate tagged StatsD lines. If sending Etsy or DogStatsD flavors, ensure Telegraf's parser is configured to match; never mix formats without verifying.

### 8.2. Telegraf Receiving StatsD

~~~toml
[[inputs.statsd]]
  protocol = "udp"
  service_address = ":8125"
  delete_gauges = true
  delete_counters = true
  delete_sets = true
  delete_timings = true
  percentiles = [50.0, 90.0, 99.0]

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

`inputs.statsd` is a service input: it listens continuously rather than polling on the global interval. The `delete_*` options control caching/resetting of gauges, counters, sets, and timings. Configure them to match how you want to observe metrics:

- Resetting counters each interval yields per-interval counts; keeping the cache causes cumulative growth.
- Deleting gauges each interval stops reporting stale values after updates stop; retaining gauges may emit stale values after an application stops sending.
- Timings/histograms are aggregated and percentiles computed by Telegraf as configured.

### 8.3. Advantages and Limitations of StatsD

Advantages:

- The application only fires small datagrams to a nearby agent.
- Telegraf centralizes transforms, tagging, buffering, and routing to multiple outputs.
- No need to expose an HTTP scrape endpoint on every application.
- Works well with a local sidecar to minimize network latency.

Limitations:

- UDP provides no delivery acknowledgement; packets can be dropped on full queues, network glitches, or when Telegraf is down.
- No end-to-end backpressure; the application keeps sending even if the agent is overloaded.
- Requires controlling packet sizes, emission rates, and tag cardinality.
- StatsD formats have distinct semantics across counters, gauges, timings, and histograms; do not assume every meter translates identically.

StatsD fits best-effort telemetry with a local agent. If metrics require zero data loss, use a pipeline with proper acknowledgements/buffering or record business events in a dedicated reliable store; metrics never replace an event ledger.

## 9. Exporting via Prometheus Scrape and Telegraf

### 9.1. When to Choose the Pull Model

In the pull model, the application exposes `/actuator/prometheus`; Telegraf periodically scrapes the endpoint and converts the exposition format into internal metrics. This fits well when:

- A central agent should control scrape intervals and target lists.
- Multiple applications/instances are collected via service discovery.
- You want to use native `outputs.influxdb_v3` to write to InfluxDB 3.
- You want to inspect the metrics endpoint independently of the application's write path.

### 9.2. Spring Boot Dependency and Endpoint

Add the Prometheus registry:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Expose the endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

The endpoint is typically `/actuator/prometheus` unless the management base path was changed. Expose it only on the monitoring network with appropriate security/network policies; never leave metrics endpoints open publicly if they can reveal internal details.

### 9.3. Telegraf Scraping and Writing to InfluxDB 3

~~~toml
[[inputs.prometheus]]
  urls = [
    "http://orders-api-1:8080/actuator/prometheus",
    "http://orders-api-2:8080/actuator/prometheus"
  ]
  metric_version = 2
  url_tag = "scrape_target"

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

`metric_version = 2` is the layout recommended in Telegraf documentation for scraping metrics into InfluxDB 3. Metric version affects how metric families, labels, and values map to measurements, tags, and fields; inspect sample output before finalizing queries and dashboards.

### 9.4. Timestamps and Scrape Interval

Prometheus exposition text may include explicit timestamps. Telegraf has options to ignore source timestamps and use scrape time; by default, the plugin preserves payload timestamps when present. For Micrometer endpoints, verify timestamp output and Telegraf precision settings so resolution is not accidentally coarsened.

The scrape interval is the cadence at which Telegraf reads the endpoint. It is distinct from a push registry's `step`. Never enable both direct Influx push and Telegraf scraping for the same metrics unless intentionally storing two streams.

### 9.5. Advantages and Limitations

Advantages:

- Telegraf centrally manages targets and scrape schedules.
- Applications do not need to manage retries toward InfluxDB.
- Other Prometheus exporters can be scraped in the same pipeline.
- Telegraf can attach `url` tags, service discovery metadata, Kubernetes pod metadata, and transforms before writing.

Limitations:

- Targets must be reachable by Telegraf.
- Requires exposing and securing the endpoint.
- If an app restarts or a scrape misses a cycle, points may be absent; scraping is not a replay mechanism.
- Histogram/summary metrics can expand into multiple series/fields; verify the resulting schema after switching `metric_version`.

## 10. Comparing Export Mechanisms

| Criterion | Direct InfluxMeterRegistry | StatsD → Telegraf | Prometheus Scrape → Telegraf |
| --- | --- | --- | --- |
| Transport model | Periodic HTTP push per step | UDP push | HTTP pull |
| Intermediate component | None | Telegraf StatsD input | Telegraf Prometheus input |
| InfluxDB 1.x/2.x | Native v1/v2 APIs | Matching Telegraf output | Matching Telegraf output |
| InfluxDB 3 native write | No; uses v1/v2 compatibility | Yes via outputs.influxdb_v3 | Yes via outputs.influxdb_v3 |
| Backpressure/ack | HTTP responses exist, yet registry handles batches per step | No UDP ack | Scrape gets HTTP response; agent observes scrape failures |
| Configuration | Simplest | Needs StatsD listener and Telegraf | Needs exposed endpoint and target discovery |
| Best fit | Small/medium apps, v1/v2 targets, minimal ops footprint | UDP sidecar, best-effort metrics | Multi-instance environments wanting centralized scraping |
| Main risks | Failed batches or compatibility mismatches | Packet loss, format mismatches | Unreachable targets, exposed endpoint leakage |

### 10.1. Quick Selection Rules

- **InfluxDB 1.x or 2.x with minimal components:** use `micrometer-registry-influx`.
- **InfluxDB 3 wanting native `/api/v3/write_lp`:** use Telegraf as the agent, preferring Prometheus scrape when apps can expose the endpoint.
- **InfluxDB 3 wanting apps to fire datagrams to a sidecar with best-effort semantics:** use StatsD Telegraf flavor.
- **Organization standardized on OpenTelemetry:** use the Micrometer OTLP registry to OpenTelemetry Collector; configure a collector exporter or bridge compatible with the target InfluxDB. Never assume InfluxMeterRegistry is an OTLP exporter.
- **Need native v3 write semantics, partial writes, or custom Line Protocol:** build a dedicated client/bridge calling the native v3 write API, or let Telegraf handle it.

## 11. Step, Batching, and Data Semantics

### 11.1. Distinguishing Intervals

| Parameter | Belongs To | Meaning |
| --- | --- | --- |
| Micrometer `step` | Push registry | Cadence at which registry publishes aggregates |
| Telegraf `interval` | Periodic agent/input | Cadence at which input plugins collect |
| Prometheus scrape interval | Scraper | Interval between `/metrics` requests |
| StatsD listener | Telegraf service input | Receives datagrams continuously; caches/resets per interval |
| InfluxDB timestamp | Storage | Timestamp attached to stored points |

Misaligned intervals can produce gaps, duplicated points, or visible dashboard lag. For example, Micrometer pushing every 30 seconds while Telegraf scrapes an endpoint every 60 seconds represents two different models; never apply both to the same meter without establishing the canonical source.

### 11.2. Batch Size and Compression

Larger batches reduce request counts yet increase memory requirements and the blast radius of a single failed batch. Smaller batches reduce per-request payload size yet increase HTTP overhead. GZIP reduces network bandwidth at the cost of CPU for compression/decompression.

Measure:

- Meter count and tag combinations per instance.
- Points/measurements per step.
- Serialized batch size.
- HTTP 4xx/5xx, timeout, and batch retry rates.
- Elapsed time from meter update to query visibility.

Never pick `batch-size` or `step` solely from default examples; load-test with production-like cardinality.

### 11.3. Counter Resets on Process Restart

A Micrometer Counter is an in-memory counter inside the process. After a restart, its value starts from zero again. Dashboards should compute windowed rates/deltas that handle resets; never treat a single instance's counter total as the system-wide count since day one.

### 11.4. Timers and Histograms

Timers typically export count and total time per step; histograms/SLO buckets generate additional series. When enabling percentiles, distinguish instance-local percentiles from aggregatable buckets across instances. Never sum or average p95 values from two instances to estimate cluster-wide p95.

## 12. Instrumentation in Spring Boot

### 12.1. Measuring a Business Operation

Example using a Timer for order submission duration and a separate Counter for an event not covered by the Timer:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer submitTimer;
    private final Counter rejectedCounter;

    public CheckoutMetrics(MeterRegistry registry) {
        this.submitTimer = Timer.builder("checkout.submit")
            .description("Time spent submitting a checkout")
            .tag("operation", "submit")
            .register(registry);

        this.rejectedCounter = Counter.builder("checkout.rejected")
            .description("Checkouts rejected by validation")
            .tag("reason", "validation")
            .register(registry);
    }

    public void submit(Runnable operation) {
        submitTimer.record(operation);
    }

    public void rejected() {
        rejectedCounter.increment();
    }
}
~~~

Create meters once and reuse them. Never call `registry.counter("...")` repeatedly with tags that vary per request.

### 12.2. Measuring Current Queue Depth

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class QueueMetrics {
    private final AtomicInteger depth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", depth, AtomicInteger::get)
            .description("Current queue depth")
            .register(registry);
    }

    public void onEnqueue() {
        depth.incrementAndGet();
    }

    public void onDequeue() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
~~~

Hold `AtomicInteger` as a field on a long-lived object. Passing a temporary object into Gauge builder without retaining a strong reference lets the gauge get garbage collected.

### 12.3. Never Measure the Same Event Twice

If an HTTP request is already instrumented by Spring Boot via `http.server.requests`, do not create a duplicate Timer for the same request just to attach extra tags. Instead, add business metrics for specific operations or add controlled tags through customization.

## 13. Managing Tag Cardinality and Metric Volume

### 13.1. Estimating Before Release

Suppose:

- 10 service instances.
- 5 regions.
- 6 HTTP method/status combinations.
- 4 operations.

One meter can reach up to `10 × 5 × 6 × 4 = 1,200` tag combinations if every combination occurs. Adding `user_id` with 100,000 values pushes series count dramatically higher.

### 13.2. Using MeterFilter to Constrain

Micrometer lets you filter meters by ID, rename, add tags, or deny meters. Use filters to block invalid metric names or bound tag sets, yet design the schema properly up front rather than relying on filters to rescue runaway cardinality.

Example denying meters with unwanted tags:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.deny(id ->
        id.getTag("user_id") != null ||
        id.getTag("request_id") != null
    )
);
~~~

This illustrates the control principle; register filters before meters are created and consider logging/counting denied meters to catch instrumentation bugs.

### 13.3. Maintaining Consistent Naming Conventions

Name metrics by domain and operation, and use tags for dimensions. Never embed build versions, timestamps, pod UIDs, or dynamic request paths inside metric names. For instance identity, prefer environment-stable tags; if pod/container tags churn frequently, account for series growth and retention.

## 14. Security, Export Failures, and Operations

### 14.1. Protecting Credentials

- Store Influx tokens in a secret manager or environment injection; never commit them to `application.yml`.
- Grant tokens write-only permission scoped to the target database/bucket.
- Use HTTPS/TLS when traffic crosses untrusted networks.
- Never log authorization headers or secrets when HTTP debug logging is enabled.
- With Prometheus scraping, protect `/actuator/prometheus` via network policies, authentication, or a private management port.

### 14.2. Monitoring the Exporter Itself

Verify:

- Whether Spring Boot auto-configured the registry.
- Whether the exporter is disabled via `enabled=false` or `management.defaults.metrics.export.enabled=false`.
- Whether URL, API version, database/bucket, org, and token match the server.
- Whether logs show 401/403, 404, 413, 429, 5xx, or timeouts.
- Whether batch size and request body size stay within server/proxy limits.
- Whether Telegraf's StatsD listener is bound to the expected interface/port.
- Whether Prometheus scrape targets are up and returning 200.
- Whether Telegraf outputs report buffer saturation, dropped metrics, or errors.

### 14.3. Registry Export Is Not a Durable Queue

A Micrometer registry is a telemetry layer, not a message broker or event store. When a process terminates abruptly or the backend becomes unreachable, never assume every recorded meter will be replayed completely after restart. When business events require guaranteed persistence, use an appropriate database/queue and emit separate observability metrics for processing status.

### 14.4. Controlled Failure Testing

In staging:

1. Stop InfluxDB or block exporter connectivity briefly.
2. Generate traffic to emit metrics.
3. Restore connectivity.
4. Inspect logs, batch retries, gaps, and timestamps.
5. With StatsD, check packet loss and Telegraf queues.
6. With Prometheus, check scrape gaps and target status.

Never assume all three export paths behave identically during backend outages.

## 15. Lab: Spring Boot → Telegraf → InfluxDB 3

### 15.1. Objective

Create a Spring Boot application with Actuator, expose Prometheus metrics, have Telegraf scrape them, and write via the native InfluxDB 3 output.

### 15.2. Add Dependencies

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

### 15.3. Configure Actuator

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Start the application and verify `/actuator/prometheus` returns exposition text. Expose the endpoint only on the monitoring network.

### 15.4. Configure Telegraf

~~~toml
[[inputs.prometheus]]
  urls = ["http://spring-app:8080/actuator/prometheus"]
  metric_version = 2

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

Adjust hosts/ports for your lab network. Issue a token scoped strictly to writing `application_metrics`.

### 15.5. Create Custom Metrics

Inject `MeterRegistry`, create a Timer for `checkout.submit` and a Counter for `checkout.rejected`. Send several requests to generate samples.

### 15.6. Verify Results

1. Confirm Telegraf scrapes succeed in logs.
2. Confirm the output plugin writes successfully.
3. Query `application_metrics` in InfluxDB 3 with SQL.
4. Inspect measurements, tags, fields, timestamps, and values.
5. Toggle `metric_version` in the lab to compare layouts; restore the chosen version afterward.

### 15.7. Try Direct Influx Registry

To compare, swap the Prometheus dependency for `micrometer-registry-influx` and configure `api-version: v1` or `v2` matching the server. Against InfluxDB 3, test the compatibility endpoint on a test database and inspect logs and write semantics. Never run both the direct registry and Telegraf scraping for the same meters unless deliberately testing duplicates.

### 15.8. Completion Criteria

- Application exposes metrics endpoint or pushes metrics to a registry.
- Telegraf receives/scrapes metrics.
- InfluxDB receives points.
- Tags and fields are distinguishable in query results.
- Can identify which export path uses the native v3 API versus compatibility APIs.
- Failures are observable when the backend or agent disconnects.

## 16. Deployment Context Decision Table

| Context | Appropriate Mechanism | Reason |
| --- | --- | --- |
| Single Spring Boot service, InfluxDB 1.x | InfluxMeterRegistry v1 | Minimal components, v1 API |
| Spring Boot, InfluxDB 2.x | InfluxMeterRegistry v2 | Org/bucket/token and step-based push |
| Spring Boot, InfluxDB 3, legacy workload | InfluxMeterRegistry via v1/v2 compatibility | Keeps legacy code during migration; must test |
| Spring Boot, InfluxDB 3, native write required | Prometheus scrape → Telegraf → outputs.influxdb_v3 | Telegraf uses native v3 endpoint |
| Many services with sidecar agents | StatsD Telegraf flavor | Local UDP emission, centralized routing in agent |
| Many Prometheus exporters | Telegraf Prometheus input | Centralized target scraping and service discovery |
| Systems standardized on OpenTelemetry Collector | Micrometer OTLP → Collector → matching Influx bridge/exporter | Preserves unified telemetry pipeline |
| Metrics needing business-grade integrity | Dedicated event/queue/database; metrics only observe | Registries are not durable event logs |

## 17. Self-Check Questions

1. **How do Actuator and Micrometer differ?** Actuator provides Spring Boot operational endpoints and auto-instrumentation; Micrometer provides the metrics facade and registries.
2. **What does MeterRegistry do?** Accepts meters and exports measurements to backends per the registry implementation.
3. **When should you use a Counter?** When counting monotonically increasing events; dashboards usually compute windowed rates.
4. **Does a Timer already include a count?** Yes; no second Counter is needed for the same timed events.
5. **What is a Gauge used for?** Current values such as queue depth or active connection counts.
6. **What does `step` mean in the Influx registry?** Aggregate publish cadence, not per-method sampling frequency.
7. **Which APIs does InfluxMeterRegistry support?** InfluxDB v1 and v2 APIs.
8. **Does InfluxMeterRegistry support native v3 writes?** No; it can target InfluxDB 3's v1/v2 compatibility endpoints.
9. **What is InfluxDB 3's native write API?** `/api/v3/write_lp`.
10. **How does StatsD transmit data?** Typically over UDP to Telegraf `inputs.statsd`.
11. **What is the major limitation of UDP StatsD?** No end-to-end acknowledgement or backpressure, so datagrams can be lost.
12. **What does Telegraf's Prometheus input do?** Scrapes exposition endpoints like `/actuator/prometheus` and converts them to internal metrics.
13. **Why avoid user IDs in tags?** Each distinct value can create a new series, inflating cardinality rapidly.
14. **Why can a Timer and Counter double-count?** A Timer already exports the count of timed events.
15. **Is a Micrometer registry a durable queue?** No; it does not guarantee full replay like a message broker.
16. **Why should `/actuator/prometheus` not be exposed publicly?** The endpoint can reveal application structure, state, and internal details.

## 18. Pre-Deployment Checklist

- [ ] Identified InfluxDB 1.x, 2.x, or 3.x and target write API.
- [ ] Selected direct Influx registry, StatsD, or Prometheus scrape.
- [ ] Verified property namespaces against the Spring Boot version.
- [ ] Used the BOM to lock compatible Spring Boot/Micrometer versions.
- [ ] Selected the right Counter, Timer, Gauge, or DistributionSummary.
- [ ] Not double-counting timed events with both Timer and Counter.
- [ ] Tags contain only dimensions with controlled cardinality.
- [ ] Common tags configured before meters are registered.
- [ ] Chose step/scrape intervals matching latency and load budgets.
- [ ] Configured appropriate batch-size, compression, and timeouts.
- [ ] Token has write-only permissions scoped to the target database/bucket.
- [ ] TLS and management endpoints secured.
- [ ] If using StatsD, evaluated UDP packet loss and Telegraf cache/reset options.
- [ ] If using Prometheus scrape, targets/endpoints and service discovery verified.
- [ ] If using InfluxDB 3 compatibility APIs, tested batch failures/all-or-nothing behavior.
- [ ] If native v3 writes are needed, pipeline uses Telegraf `outputs.influxdb_v3` or a proper bridge.
- [ ] Monitored exporter logs, Telegraf inputs/outputs, and data gaps.
- [ ] Tested backend outages and verified retry/loss behavior.

## 19. Official Reference Documentation

- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registry auto-configuration, common tags, exporters, and Prometheus endpoint.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.influx.metrics.export.*`, `management.statsd.metrics.export.*`, `management.otlp.metrics.export.*`.
- [Micrometer — Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx): InfluxMeterRegistry v1/v2, step, batching, compression, and StatsD/Telegraf.
- [Micrometer — Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter primitives, identity, and dimensions/tags.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter increments, rates, and avoiding duplication with Timers/DistributionSummaries.
- [Micrometer — StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD): Telegraf flavor, UDP, and StatsD registry.
- [Telegraf — StatsD Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/statsd/): service input, listener, gauges/counters/timings, and caching/resetting.
- [Telegraf — Prometheus Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/): scraping endpoints, metric_version, labels/tags, and service discovery.
- [Telegraf — Scrape Prometheus endpoints into InfluxDB 3](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/): configuring inputs.prometheus and outputs.influxdb_v3.
- [InfluxDB 3 Core — Compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): v1/v2 compatibility writes, native v3 endpoint, authentication, and all-or-nothing behavior.
- [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/): native write API and timestamp precision.

**Key Takeaway:** Micrometer defines how to measure; the registry or agent determines how to export. Direct InfluxMeterRegistry is simple for v1/v2 APIs; StatsD is convenient for sidecars yet UDP can drop packets; Prometheus scraping lets Telegraf manage collection centrally and write via the native InfluxDB 3 output. Choose meters with matching semantics, keep tag cardinality low, align step/scrape intervals, and test export failures before deploying to production.
