# Collecting Micrometer Metrics via DogStatsD or Datadog Registry

Micrometer lets Java applications record measurements through a unified API, then export them using an appropriate registry. For Datadog, two common options are sending to the Agent's DogStatsD via the StatsD registry or sending directly to the Datadog API via the Datadog registry. Choosing a collection path must go hand in hand with checking metric types, tags, export intervals, and query behavior.

This lesson uses a checkout service as an example. The goal is to measure accepted operations, processing duration, and queue depth; then prove the metrics land in the right Datadog organization, carry stable tags, and are not double-collected.

## 1. Distinguish Micrometer, Registry, and Agent

A `MeterRegistry` manages Micrometer meters. `Counter`, `Timer`, and `Gauge` describe what is measured; the registry determines how those measurements are exported to the target system.

```mermaid
flowchart LR
    A["Java application: Counter, Timer, Gauge"] --> B["MeterRegistry"]
    B --> C["StatsdMeterRegistry"]
    B --> D["DatadogMeterRegistry"]
    C -->|"DogStatsD protocol"| E["DogStatsD in Agent"]
    E --> F["Datadog"]
    D -->|"Periodic HTTPS API"| F
```

The diagram shows two options. For a typical deployment of a metric set, choose one intentional path. Do not enable both just to "be sure data arrives."

| Component | Responsibility | Evidence to verify |
|---|---|---|
| Instrumentation code | Record the right events and states | Right call sites, units, and tags |
| Micrometer registry | Convert measurements to export format | Which registry is active, which meters are registered |
| Agent DogStatsD | Receive and process StatsD-path messages | Right endpoint, Agent receives data |
| Datadog registry | Export metrics over API from the JVM | Right API endpoint, key, and export outcomes |
| Datadog platform | Store, query, visualize, and alert | Right metric name, data type, time window, and tags |

Micrometer has its own StatsD implementation; using the DogStatsD path does not require adding `java-dogstatsd-client` just for the registry to work. Micrometer documentation covers both the HTTP API and DogStatsD paths. [Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html).

Installing the Datadog Java tracer for APM traces does not automatically prove business Micrometer meters are exported. Conversely, seeing custom metrics does not prove distributed tracing is configured. Verify both outcomes separately, then link them with consistent tags.

## 2. Choose the Collection Path Based on Operational Needs

| Criterion | StatsD registry → DogStatsD | Datadog registry → HTTP API |
|---|---|---|
| Export dependency | `micrometer-registry-statsd` | `micrometer-registry-datadog` |
| Direct destination from JVM | DogStatsD endpoint | Datadog site API endpoint |
| API key in app for this path | Not needed just to send to local Agent | API key required via secret configuration |
| Component sending to Datadog | Agent | Registry inside JVM |
| Container metadata enrichment from Agent | Available when supported and configured | Does not pass through DogStatsD for that enrichment |
| Initial investigation point | Registry, endpoint, and Agent | Registry, HTTPS, authentication, and export interval |
| Traffic considerations | Message rate and Agent capacity | Export frequency, batch size, and API responses |

If the organization already manages an Agent on every node, DogStatsD provides a collection point close to the app. If the app must export directly and can manage HTTPS connectivity and secrets, the Datadog registry is a straightforward choice. Pick based on topology and operational ownership, then measure resources and reliability under representative load.

Micrometer documentation notes that the API path can be effective when choosing between the two paths, while also mentioning potential API rate limits. Do not turn that remark into a guarantee that the API path is always faster for every app. A deployment decision must weigh instance count, meter count, networking requirements, and Agent operability.

## 3. Manage Dependencies and Versions

Use Micrometer's BOM or your framework's dependency management. The Maven snippets below assume versions are already managed; if your project has no BOM, declare a compatible version explicitly.

With Spring Boot, the application needs Actuator to use the auto-configuration shown in this lesson:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Choose the dependency for the DogStatsD path:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
```

Or choose the dependency for the HTTP API path:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-datadog</artifactId>
</dependency>
```

When experimenting with switching paths, you may keep both dependencies while explicitly disabling the unused path. In production, check transitive dependencies as well so a shared library does not unexpectedly pull another registry onto the classpath.

Spring Boot can auto-configure registries based on implementations found on the classpath and combine them in a composite registry. Thus, "the app started up" does not tell you only one exporter is running. [Metrics in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

The Spring Boot properties in this lesson use current names like `management.statsd.metrics.export.*` and `management.datadog.metrics.export.*`. For older projects, verify against the matching version's docs; do not mix properties from different framework generations.

## 4. Set Names and Common Tags Before Creating Meters

Pick meaningful lowercase dot-separated names. Examples:

| Meter | Meaning |
|---|---|
| `learning.checkout.accepted` | Number of successfully accepted operations |
| `learning.checkout.duration` | Processing time of checkout calls |
| `learning.checkout.queue.depth` | Current number of items in the queue |

Use tags with controlled value sets: `env`, `service`, `version`, `channel`, `operation`. Do not embed request IDs, order IDs, or URLs containing IDs into meter names.

Common configuration for the Spring Boot example:

```yaml
management:
  metrics:
    tags:
      env: "${APP_ENV:lab}"
      service: checkout-api
      version: "${APP_VERSION:local}"
```

This is Micrometer tag configuration. Do not assume setting `DD_SERVICE` for the tracer automatically makes every Micrometer registry pick up that tag. If you want to share environment variables, map them explicitly in application configuration.

In plain Java without a framework, configure before registering meters:

```java
registry.config().commonTags(
    "env", "lab",
    "service", "checkout-api",
    "version", "local"
);
```

Common tags must be applied before meters are registered. Adding tags afterward is not a reliable way to update existing meters. Micrometer also converts names to match backend naming conventions, so names in code and names in the platform must be reconciled. [Meter naming and common tags](https://docs.micrometer.io/micrometer/reference/concepts/naming.html).

On the direct API path, also design instance identity if per-JVM investigation is needed. Do not arbitrarily set `host` to one shared name across machines. If using `hostTag` to map a tag to Datadog's host field, its value must match the host identity agreed upon by operations.

## 5. Write Instrumentation That Works with Both Paths

The example class below depends only on Micrometer core. It accepts a registry from outside, suitable for being constructed and retained for the service's lifecycle.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.atomic.AtomicInteger;

public final class CheckoutTelemetry {
    private final MeterRegistry registry;
    private final Counter accepted;
    private final Timer duration;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public CheckoutTelemetry(MeterRegistry registry) {
        this.registry = registry;

        this.accepted = Counter.builder("learning.checkout.accepted")
            .description("Checkout operations accepted successfully")
            .tag("channel", "web")
            .register(registry);

        this.duration = Timer.builder("learning.checkout.duration")
            .description("Time spent handling a checkout call")
            .tag("operation", "submit")
            .register(registry);

        Gauge.builder(
                "learning.checkout.queue.depth",
                queueDepth,
                AtomicInteger::get
            )
            .description("Items currently waiting in the checkout queue")
            .register(registry);
    }

    public void handle(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            operation.run();
            accepted.increment();
        } finally {
            sample.stop(duration);
        }
    }

    public void setQueueDepth(int value) {
        queueDepth.set(value);
    }
}
```

The example encodes two distinct semantics: the counter increments when the operation finishes without throwing, while the timer records duration even if the operation throws an exception. Do not derive an error rate by combining these two measurements without reviewing business scope.

`Timer` already tracks observation count and total time. If you only want the execution count of the exact operation timed, you do not need a duplicate counter. The separate counter here specifically counts accepted outcomes. [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

`queueDepth` is retained in a field so the gauge's target object is not garbage-collected. Gauges sample values at observation moments; if the queue spikes and drains between two samples, that peak may not appear on charts. Do not use a gauge to count every event. [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

In a Spring app, register this class as a bean or instantiate it in a lifecycle-managed place, passing the framework-provided `MeterRegistry`. Simply adding a dependency does not create business measurement classes or call `handle`.

## 6. Path A: Sending via DogStatsD

### 6.1. Spring Boot Configuration for UDP

Path-specific configuration for DogStatsD:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: datadog
        protocol: udp
        host: "${DD_AGENT_HOST:127.0.0.1}"
        port: 8125
        polling-frequency: 10s
  datadog:
    metrics:
      export:
        enabled: false
```

Combine this with the common tags from the previous section using an appropriate Spring profile or app config. `127.0.0.1` is valid only when the endpoint is in a network space reachable as loopback from the app. In containers, localhost refers to the container or Pod itself depending on the model; verify your actual topology.

You must use `flavor: datadog` to emit tags in DogStatsD format. Do not choose Etsy expecting dimensions to be encoded the same way.

The Agent must listen on the right port and receive traffic from the application. If traffic crosses containers, check bind address, non-local traffic settings, and UDP port mappings. Opening a TCP port with the same number does not substitute for UDP connectivity. [DogStatsD setup](https://docs.datadoghq.com/extend/dogstatsd/).

### 6.2. Plain Java Can Instantiate the Registry Directly

Without Spring Boot, you can configure explicitly:

```java
import io.micrometer.core.instrument.Clock;
import io.micrometer.statsd.StatsdConfig;
import io.micrometer.statsd.StatsdFlavor;
import io.micrometer.statsd.StatsdMeterRegistry;

StatsdConfig statsdConfig = new StatsdConfig() {
    @Override
    public String get(String key) {
        return null;
    }

    @Override
    public StatsdFlavor flavor() {
        return StatsdFlavor.DATADOG;
    }

    @Override
    public String host() {
        return "127.0.0.1";
    }

    @Override
    public int port() {
        return 8125;
    }
};

StatsdMeterRegistry registry =
    new StatsdMeterRegistry(statsdConfig, Clock.SYSTEM);
```

This initialization belongs in application bootstrap. Register common tags before creating meters, retain the registry for the service's lifetime, and close it on shutdown using your app's resource lifecycle management.

`StatsdMeterRegistry` does not block startup waiting for a ready connection; early measurements may be lost. Do not create a registry, record one sample, exit immediately, and use that result to judge the entire path. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

### 6.3. UDS Is an Option Where Supported

On versions supporting UDS datagrams, Micrometer uses `protocol: uds_datagram` and `host` as an absolute filesystem path like `/var/run/datadog/dsd.socket`, without adding `unix://` to the host value. Verify socket, mounts, permissions, and runtime support before switching transport. This is Micrometer-specific syntax and may differ from other DogStatsD clients.

## 7. Path B: Datadog Registry Sending Directly via API

Spring Boot configuration specific to the API path:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: false
  datadog:
    metrics:
      export:
        enabled: true
        api-key: "${DD_API_KEY}"
        uri: "${DATADOG_METRICS_URI}"
        step: 30s
```

Provide `DD_API_KEY` via your environment's secret management. `DATADOG_METRICS_URI` is the full base URI of the corresponding API site; for example, the EU site uses `https://api.datadoghq.eu`. Do not use the web UI login URL and do not pre-append `/api/v1/series` to the base URI.

Setting the URI explicitly prevents accidentally sending to a default site. Having `DD_SITE` set for the Agent does not mean Micrometer's Datadog registry automatically switches endpoints.

The registry exports periodically. With `step: 30s`, run test load long enough to span complete export intervals; do not expect a single counter increment to appear instantaneously. The API key is used for metric export, whereas the application key is optional in Spring Boot integration for exporting metadata such as descriptions and units. Configure an application key only when needed and appropriately scoped. [Datadog registry configuration in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.datadog).

In plain Java, an equivalent configuration looks like:

```java
import io.micrometer.core.instrument.Clock;
import io.micrometer.datadog.DatadogConfig;
import io.micrometer.datadog.DatadogMeterRegistry;

import java.time.Duration;
import java.util.Objects;

String apiKey = Objects.requireNonNull(
    System.getenv("DD_API_KEY"), "Missing DD_API_KEY"
);
String apiUri = Objects.requireNonNull(
    System.getenv("DATADOG_METRICS_URI"), "Missing DATADOG_METRICS_URI"
);

DatadogConfig config = new DatadogConfig() {
    @Override
    public String get(String key) {
        return null;
    }

    @Override
    public String apiKey() {
        return apiKey;
    }

    @Override
    public String uri() {
        return apiUri;
    }

    @Override
    public Duration step() {
        return Duration.ofSeconds(30);
    }
};

DatadogMeterRegistry registry =
    new DatadogMeterRegistry(config, Clock.SYSTEM);
```

The Java snippet is an alternative to auto-configuration, not an extra registry to instantiate alongside the one Spring Boot manages.

On this path, the Agent may still exist to collect host metrics, logs, or traces. However, metrics exported directly from the JVM do not pass through DogStatsD to receive container metadata enrichment that way. Any tags needed to identify the service must be supplied explicitly by the app or registry.

## 8. Understand Counters, Timers, and Export Intervals

Do not equate the raw value shown locally in a meter with the number shown on the backend. Micrometer can aggregate periodically and transform representations per the registry's requirements. [Rate aggregation in Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/rate-aggregation.html).

Suppose the app steadily processes 60 successful operations over 30 seconds. Reasonable questions are:

- Is throughput near 2 operations per second during steady load?
- Is the sum over the test window near 60 after accounting for window boundaries and delayed arrival?
- Which tags are splitting one service into multiple series?

Do not assume a metric is a cumulative counter since JVM startup and apply another derivative regardless of data type. With DogStatsD, count messages are normalized by the Agent when stored as rates; use appropriate queries when you want rate or total over an interval. [Submitting metrics via DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/).

The intervals below serve different roles:

| Interval | Role |
|---|---|
| Business operation duration | What the timer measures |
| Gauge polling | When the registry reads the tracked object's value |
| StatsD path buffer | When pending messages are flushed out |
| Registry statistics window | Computes time-windowed statistics accordingly |
| Datadog registry export step | Interval for exporting data over API |
| Datadog query rollup | Merges points for display or calculation |

Changing `step` on one path does not set every interval to the same value. In the StatsD registry, `pollingFrequency`, buffering, and `step` have distinct responsibilities; `step` also governs windowed stats such as max. [StatsdConfig](https://github.com/micrometer-metrics/micrometer/blob/main/implementations/micrometer-registry-statsd/src/main/java/io/micrometer/statsd/StatsdConfig.java).

When comparing the two paths, hold steady load across multiple intervals, pick a window covering the full test, and check units. Differences on a couple of boundary points at the start or end do not prove one path "counts wrong."

## 9. Timer Histograms and Percentiles Are Not Automatically Equivalent Across Paths

A `Timer` can emit multiple metrics or multiple statistics. Do not look at a meter name in Java and assume a single series with the exact same name and type exists in every registry.

On the DogStatsD path, Micrometer defaults to emitting timers as timings, which are handled as histograms. When `publishPercentileHistogram()` is enabled on a meter in a supported implementation, Micrometer can send a timer or distribution summary as a Datadog distribution. This behavior is documented specifically for the Datadog integration; do not assume every backend treats that option identically. [Micrometer Datadog Timer behavior](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html#_through_dogstatsd_approach).

Example intentionally enabled for one timer:

```java
Timer timer = Timer.builder("learning.checkout.duration.distribution")
    .tag("operation", "submit")
    .publishPercentileHistogram()
    .register(registry);
```

Use a separate name during testing to observe the new data type rather than altering the behavior of a metric backing active monitors without assessing impact.

With the Datadog API registry, timer statistics are exported as series per implementation, such as count, average, sum, and max. Do not treat adding the same histogram option as proof that you get an identical Datadog distribution as on the DogStatsD path. [DatadogMeterRegistry implementation](https://github.com/micrometer-metrics/micrometer/blob/main/implementations/micrometer-registry-datadog/src/main/java/io/micrometer/datadog/DatadogMeterRegistry.java).

Distinguish two questions: "client-computed p95 of each individual instance" vs. "p95 of all requests across multiple instances." Averaging or taking the max of individual p95 values does not yield the system-wide p95. Client-side percentiles cannot be arbitrarily aggregated across tag sets. [Histograms and percentiles in Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Before writing a p95 monitor, verify the Datadog data type, cross-instance aggregation behavior, and time unit. Do not copy a query verbatim from one path to the other just because the dashboards look similar.

## 10. Verify from JVM Meter to Datadog

### Step 1: Confirm Instrumentation Is Called

Generate an independently countable lab load. For example, invoke 120 operations in a test phase, intentionally trigger a few failures, and hold the queue at an easily observable value. Record start time, end time, and successful operation count.

With Spring Boot, the metrics actuator endpoint helps inspect local meters when enabled and properly secured. Search by code name such as `learning.checkout.accepted`; this endpoint does not prove the exporter succeeded in delivering data. Do not expose extra endpoints to the Internet just for testing.

### Step 2: Confirm the Right Registry Is Active

Verify effective configuration, active profiles, and the actual registry bean. Ensure neither StatsD nor Datadog exporter is unexpectedly exporting the same dataset simultaneously. If the app creates a custom registry while meters are recorded on another registry, the target may receive nothing.

### Step 3: Confirm the Export Stage

For DogStatsD, inspect Agent status and logs along with the UDP or UDS endpoint. For API, inspect export logs, HTTP results, and HTTPS connectivity to the right site. Do not print secrets to logs to verify config.

### Step 4: Locate Metrics and Tags in Datadog

Select the right organization, search by prefix `learning.checkout`, then inspect the actual exported names and types. For the example gauge, you can start with:

```text
avg:learning.checkout.queue.depth{env:lab,service:checkout-api}
```

Compare values with queue state during the test window. Then check counter and timer statistics under their actual received names, data types, and units.

### Step 5: Reconcile Both Sources Over a Sufficiently Long Window

Compare business totals or throughput under identical tags and time range. If a query combines multiple versions, hosts, or instances, note that scope clearly. Averaging a gauge across instances does not equal the sum of items across all queues.

## 11. Control Duplication and Cardinality

Three common duplication patterns:

1. The same meter is exported through both DogStatsD and API by a composite registry.
2. The same business action is both manually instrumented and framework auto-instrumented with overlapping semantics.
3. Different metric names measure the same quantity and are summed together on a dashboard.

Add a stable test tag such as `collection_path:dogstatsd` or `collection_path:api` when comparing the two paths in a lab. When intentionally running in parallel, filter each path cleanly; do not sum them into production throughput. A distinguishing tag is a verification tool, not a reason to keep two duplicate streams forever.

Bound tag values where data is produced. For instance, `route:/orders/{id}` has a controlled set of values compared to paths embedding each order ID. Do not use exception messages as tag values; details belong in logs or traces with context.

You can add defensive bounds before registering meters:

```java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "learning.checkout",
        "channel",
        8,
        MeterFilter.deny()
    )
);
```

This example caps distinct `channel` tag values for meters with that prefix. Once the cap is reached, new meters matching the condition can be denied; this does not automatically fold excess values into `other`. Data normalization is still required in application code. [Meter filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

Cost does not depend solely on the number of meter names in code. Tags, instance count, and statistics generated by timers can all multiply series count. Enabling percentiles on every meter or exporting all default metrics without reviewing need can generate substantial unused data.

## 12. Isolate Faults by Symptom

| Symptom | Check first |
|---|---|
| Meter missing even inside the JVM | Whether instrumentation class is instantiated, business path executes, or MeterFilter denies it |
| Meter exists locally but no exporter runs | Dependencies, auto-configuration, and which registry is passed to code |
| DogStatsD receives no data | Host/port, UDP vs. TCP, container topology, and Agent receiver config |
| UDP send throws no error yet metric is missing | Endpoint, dropped packets, Agent reception and forwarding; never treat "no exception" as proof |
| API reports authentication errors | Secret, matching organization/site, and effective config |
| API reports rate limits or repeated network errors | Step interval, instance count, batching, egress, and retry policy of your version |
| Gauge disappears or never updates | Lifecycle of tracked object, polling, and how value is updated |
| Value looks roughly doubled | Two exporters, duplicate instrumentation, or query summing overlapping sources |
| Timer differs between the two paths | Metric type, exported statistics, unit, step, and rollup |
| Missing `env`/`service` tags | Common tags applied before meter registration; Micrometer config is separate from tracer config |
| Metric lands in unexpected site | Datadog registry URI or Agent site, depending on path |

When switching paths, avoid modifying metric names, tags, intervals, and instrumentation simultaneously unless required. A tightly scoped change helps isolate whether a difference stems from collection transport or metric semantics.

## 13. Exercise and Completion Criteria

In the lab, pick an initial path, configure dependencies, and create the three example meters. Run the app long enough to span export and sampling cycles. Keep a report recording Datadog metric names, tags, units, test timestamps, and emitted business volume.

Once the first path works, switch to the second path via a separate profile. Verify the old path is disabled, keep measurement logic identical, and repeat the exact same test. For timers, note which statistics are comparable and which follow a different model.

| Criterion | Completion evidence |
|---|---|
| Right path | Active registry matches selected profile |
| Accurate data | Counter, timer, and gauge reflect documented semantics |
| Right scope | Metrics land in target organization/site with lab tags |
| No duplication | One intentional collection source for the same metric set |
| Investigable | Able to inspect meters, exporter logs, or Agent status |
| Cost controlled | Finite tags; timer statistics enabled deliberately |

Self-check:

- Why does adding the Datadog registry not require an Agent for that metric export path itself?
- Why does adding the StatsD registry not require adding the Java DogStatsD client to work?
- Does a meter appearing in Actuator prove the data reached Datadog?
- Why must the tracer's `DD_SERVICE` and Micrometer's `service` tag be reconciled?
- Why should you not apply another derivative to every counter seen in Datadog?
- When a gauge misses a brief spike, is that definitely an exporter bug?
- What must be verified before using the same p95 monitor across both paths?
- Why does a tag-capping filter not replace normalizing tag values in code?

The goal is an explainable metric pipeline: what quantity code measures, how the registry exports it, what supplies tags, and which query reflects the true business meaning.