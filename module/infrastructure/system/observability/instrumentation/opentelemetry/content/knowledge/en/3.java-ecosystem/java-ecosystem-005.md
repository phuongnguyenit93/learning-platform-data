# Built-in library instrumentation and bridging mechanisms (bridge or shim)

Java/Spring Boot applications often already produce many measurements before integrating OpenTelemetry. The JVM provides information about memory, garbage collection, and threads; web servers track requests and connections; connection pools expose active or waiting connection counts; and business libraries may expose counters, timers, and gauges through Micrometer, Dropwizard Metrics, or JMX.

When introducing OpenTelemetry into a running system, development teams do not necessarily have to rewrite all existing instrumentation. Existing measurements can continue to be used and connected into the shared telemetry pipeline via compatible instrumentation, registry bridges, or shims. This approach preserves existing knowledge and dashboards while bringing data into the same observability platform alongside traces, metrics, and logs.

What matters is understanding where data is generated, which API is in use, and what a bridge actually converts. A bridge can adapt an older library API to the OpenTelemetry API; an exporter merely transports generated data; and instrumentation reads or produces measurements from a library. These roles relate to one another but are not interchangeable.

## 1. Existing measurements in the Java ecosystem

Frameworks and libraries commonly provide metrics at several layers:

| Component | Example measurements | Common collection mechanism |
|---|---|---|
| JVM | Heap/non-heap memory, GC count and pauses, threads, class loading | Micrometer binder, runtime instrumentation, or JMX |
| Spring Boot and web server | Request count, processing time, response status, connection count | Spring Boot Actuator, Micrometer, and HTTP instrumentation |
| Connection pool | Active/idle connections, wait count, connection acquisition time | Micrometer binder or pool MBeans |
| Database and ORM | Connection, transaction, query, or cache statistics | Library instrumentation, Micrometer binder, or JMX |
| Messaging client | Message count, consumer lag, processing time, retries | Client metrics API, Micrometer, or compatible instrumentation |
| Cache and business libraries | Hit/miss, evictions, invocation counts, operation duration | Library-specific metrics API or Micrometer |

For example, an application may already use Spring Boot Actuator and Micrometer to measure HTTP requests, the JVM, and HikariCP. When adopting OpenTelemetry, those measurements remain valuable. You must decide how to bring them into the OpenTelemetry pipeline or send them to the same observability platform, while checking whether metric names and attributes stay consistent.

### Micrometer in Spring Boot

Micrometer provides a metrics facade for Java. Applications create counters, timers, gauges, or distribution summaries via the Micrometer API; `MeterRegistry` receives meters and a concrete registry decides how data is stored or exported. Spring Boot Actuator integrates with Micrometer and auto-configures many meters and binders when corresponding dependencies and components are present.

Several common binders can add JVM measurements:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.ProcessorMetrics;

@Bean
MeterBinder jvmMetrics() {
    return registry -> {
        new JvmMemoryMetrics().bindTo(registry);
        new JvmGcMetrics().bindTo(registry);
        new ProcessorMetrics().bindTo(registry);
        new ClassLoaderMetrics().bindTo(registry);
    };
}
```

This is a Micrometer binder example. In Spring Boot, several binders may already be auto-configured; inspect the existing registry before registering additional ones to avoid duplicate meters. Binders requiring specific resources or libraries can only provide metrics when those components are actually present in the application.

Micrometer also supports recording business measurements:

```java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of orders created")
    .tag("channel", "web")
    .register(meterRegistry);

Timer paymentTimer = Timer.builder("payment.authorization")
    .description("Time spent authorizing a payment")
    .register(meterRegistry);

ordersCreated.increment();
paymentTimer.record(() -> paymentGateway.authorize(request));
```

A Counter fits monotonically increasing event counts; a Timer records execution durations and counts; a Gauge observes values that can rise or fall, such as items waiting in a queue. When integrating with OpenTelemetry, preserve the semantics of each measurement type rather than simply renaming metrics.

## 2. Three ways to bring existing metrics into OpenTelemetry

Three integration paths are common. Choosing one depends on the libraries in use, level of source-code control, and version compatibility.

### Using available instrumentation

The OpenTelemetry Java Agent and instrumentation libraries can automatically instrument many popular frameworks and libraries. They create spans for supported HTTP, database, messaging, or framework operations; some instrumentations can also emit metrics. This approach fits when you want to observe library calls without modifying business code.

However, automatic instrumentation does not mean every metric exposed by a library is collected. An agent may create spans for JDBC calls without necessarily exporting all connection-pool-specific metrics. Consult the instrumentation list and supported features for the exact agent version deployed.

### Using a bridge for a registry or metrics API

A bridge connects two API models. For example, applications and libraries continue calling Micrometer `MeterRegistry`, while a compatible registry translates those meters into OpenTelemetry `MeterProvider` instruments. From the application code's perspective, the Micrometer API stays intact; from the pipeline's perspective, data can be processed and exported by the OpenTelemetry SDK.

The OpenTelemetry Java ecosystem includes Micrometer integration modules for matching versions. Some releases provide `OpenTelemetryMeterRegistry`, acting as an adapter registry between Micrometer and OpenTelemetry. Exact artifact names, packages, and initialization APIs depend on the Micrometer/OpenTelemetry versions; consult documentation for the versions managed in your project's dependency BOM.

The diagram below illustrates the registry bridge concept:

```mermaid
flowchart LR
    A[Libraries and Spring Boot code] --> B[Micrometer Meter API]
    B --> C[OpenTelemetry MeterRegistry bridge]
    C --> D[OpenTelemetry MeterProvider]
    D --> E[MetricReader and OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Metrics backend]
```

A bridge lets you reuse existing Micrometer instrumentation, but it does not automatically turn every library-specific API into metrics. If a library has not registered meters with Micrometer, the registry bridge has no data to forward. A binder or suitable instrumentation is needed first.

### Using a shim to adapt legacy APIs

A shim typically provides a compatibility layer so code using an older API can work with a new implementation. In Java, a prominent example on the tracing side is the OpenTracing shim: applications or libraries still call the OpenTracing API, and the shim translates those operations to OpenTelemetry. This supports gradual migration when instrumented libraries cannot all be replaced at once.

The OpenTracing shim is a bridge for tracing, not a metrics registry. It does not convert Micrometer counters or timers to OpenTelemetry. When integrating, verify exactly which API the shim adapts and which signals are supported.

## 3. Distinguishing bridge, shim, instrumentation, and exporter

These terms are sometimes used interchangeably, but they describe distinct points along the data path.

| Component | Responsibility | Example in a Java application |
|---|---|---|
| Instrumentation | Observes library calls or application code and generates telemetry | Java Agent instrumenting HTTP clients, JDBC, or frameworks |
| Binder | Reads measurements from a component and registers meters into a registry | Micrometer JVM binder or connection pool binder |
| Bridge | Forwards or maps one API/registry to another API | Micrometer registry backed by OpenTelemetry MeterProvider |
| Shim | Provides a compatibility API so legacy code calls into a new implementation | OpenTracing shim translating tracing API calls to OpenTelemetry |
| Exporter | Encodes and sends telemetry to a destination | OTLP exporter sending data from the SDK to the Collector |

A single data path can combine multiple components. For instance, HikariCP exposes metrics; a Micrometer binder registers them into `MeterRegistry`; a registry bridge maps the meters to OpenTelemetry; a metric reader and OTLP exporter send them to the Collector. Skipping the binder leaves the bridge unable to infer internal pool metrics on its own.

Another option is using a Micrometer registry that exports OTLP directly. In that model, the Micrometer registry itself exports metrics to the Collector; data does not necessarily pass through the OpenTelemetry SDK's `MeterProvider` inside the application. This is a valid export path, but must be distinguished from a registry bridge that feeds meters into the OpenTelemetry SDK. Choose one clear architecture to avoid inadvertently sending the same metric through two pipelines.

## 4. Choosing the right bridge for the library in use

Before adding dependencies, identify the existing API and data sources:

1. If the library is supported by the OpenTelemetry Java Agent and you need spans for its calls, check automatic instrumentation first.
2. If the library publishes measurements through Micrometer, check active meters/binders and select an appropriate registry bridge or registry exporter.
3. If the library uses Dropwizard Metrics, JMX, or a custom API, look for an instrumentation/adapter compatible with your exact version. If none exists, consider writing a thin binder reading public metrics from the library.
4. If legacy code uses OpenTracing, use the tracing shim during migration and plan to gradually replace the API with the OpenTelemetry API.
5. If you only need to send metrics to the Collector, decide whether data needs to pass through the OTel SDK or whether an existing registry can export OTLP directly.

Do not add a bridge merely because a library name includes OpenTelemetry. Check its conversion direction: Micrometer to OpenTelemetry, OpenTelemetry to Micrometer, OpenTracing to OpenTelemetry, or OpenTelemetry to a backend. A wrong-direction bridge can prevent data from appearing or create a separate independent pipeline.

## 5. Example Micrometer integration in Spring Boot

Suppose the `order-service` already uses Spring Boot Actuator and Micrometer to measure requests, the JVM, and order counts. The goal is to feed those meters into a centralized observability system using the OpenTelemetry Collector.

First, inspect the already-registered meters:

- Which meters are in `MeterRegistry`, and what are their names/tags?
- Have JVM, web server, and database pool binders already been auto-configured by Spring Boot?
- Which business metrics are created manually?
- Is another registry exporting metrics to Prometheus or a separate backend?

If choosing a Micrometer-to-OpenTelemetry registry bridge, the integration structure is:

```text
Spring Boot / libraries
        |
        v
Micrometer MeterRegistry API
        |
        v
OpenTelemetry-backed Micrometer registry
        |
        v
OpenTelemetry MeterProvider
        |
        v
MetricReader -> OTLP exporter -> Collector
```

The registry initialization example below shows the API concept; exact class names, packages, and constructors must match the chosen bridge version:

```java
// Conceptual example: Micrometer registry wired to an OTel MeterProvider.
MeterRegistry registry = createOpenTelemetryBackedMicrometerRegistry(
    openTelemetry.getMeterProvider());

// Binders and business code continue registering meters via Micrometer.
new JvmMemoryMetrics().bindTo(registry);
new JvmGcMetrics().bindTo(registry);

Counter ordersCreated = Counter.builder("orders.created")
    .register(registry);
ordersCreated.increment();
```

`createOpenTelemetryBackedMicrometerRegistry` is an illustrative name, not a standard API. The project must replace it with the actual constructor or builder of the selected bridge module. This example highlights the integration point: binders and business code keep using `MeterRegistry`, while the registry forwards meters into the OpenTelemetry SDK.

In a Spring Boot deployment, manage the registry and `OpenTelemetry` within the application context lifecycle. Do not create a new registry per request or per service invocation. Ensure meters use the same managed registry; if Actuator already creates a default registry, configure beans/auto-configuration following your Spring Boot version's guidance to avoid two unintended registries.

## 6. Micrometer Tracing bridge is not a metrics bridge

Spring Boot commonly uses Micrometer Observation and Micrometer Tracing to connect framework instrumentation to a tracing backend. The `micrometer-tracing-bridge-otel` dependency is an example of a bridge forwarding Micrometer Tracing to an OpenTelemetry Tracer. It lets components integrated with Micrometer Tracing create spans handled by OpenTelemetry.

This bridge serves tracing. It does not automatically convert all Micrometer `Counter`, `Timer`, or `Gauge` instances into the OpenTelemetry Metrics API. If the goal is consolidating metrics, configure a separate metrics path, such as a Micrometer registry bridge or an appropriate registry/exporter.

This distinction is critical when reading Spring Boot configuration: an application might already emit traces via the Micrometer Tracing bridge while metrics are still exported by a different registry. Seeing traces in the Collector does not prove Micrometer metrics are also passing through the OTel SDK.

## 7. Mapping meter types and attributes

A bridge must map source API concepts to appropriate OpenTelemetry instrument types. Consult the bridge documentation for exact rules; the table below outlines common conceptual mappings:

| Micrometer | Typical OpenTelemetry equivalent | What to preserve |
|---|---|---|
| Counter | Counter | Monotonically increasing value and count unit |
| Timer | Duration histogram and count | Time unit, count, histogram buckets, and measurement meaning |
| DistributionSummary | Value histogram | Unit and distribution of recorded values |
| Gauge | Observable gauge or appropriate observation instrument | Current value, not cumulative over time |
| Long task timer | Active-duration measurements depending on bridge | Number of active tasks and elapsed time of open tasks |

Not every meter type has a one-to-one mapping. A bridge may convert a Timer into a histogram while the backend renders count, sum, and buckets differently. Gauges must be sampled at collection time; current values should not become cumulative counters. Inspect units, aggregation, temporality, and histogram boundaries after data passes through the bridge.

### Metric names and semantic conventions

Micrometer and OpenTelemetry have different naming conventions and attribute normalization rules. A bridge may normalize dots, underscores, units, or tag names. Do not assume metric names in the backend look identical to the strings passed into `Counter.builder()` or `Timer.builder()`.

For system and library metrics, prefer current semantic conventions when standard attributes exist. For custom business metrics, choose names describing the measured quantity and unit; keep tags stable such as `payment.method` or `order.channel` when value counts are bounded. Avoid tags containing user ID, order ID, session ID, or full URLs because they rapidly inflate cardinality.

### Cardinality and storage cost

Each attribute combination can produce a separate time series. If a metric has `service`, `route`, `status`, and `customerId` tags, the number of time series can grow by the product of each tag's distinct values. A bridge does not automatically reduce cardinality if the source API already attaches too many tags.

Use route templates instead of URLs with real IDs; group statuses by code or class appropriately; keep tenant or customer tags within controllable bounds. Do not add `trace_id` or `span_id` as ordinary metric tags. When you need to jump from a metric to a specific trace, use exemplars if supported by your pipeline and backend.

## 8. Avoiding duplicate collection

An application can accidentally emit the same measurement through multiple paths:

- Spring Boot Actuator registers Micrometer binders for the JVM.
- The OpenTelemetry Java Agent may also be configured to export JVM runtime metrics.
- A bridge forwards Micrometer meters to the OTel SDK.
- Another Micrometer registry still exports the same metrics directly to the Collector or backend.

The result can be two similar time series, two different metric names for the same quantity, or unintended double counting. Before enabling a new source, inventory metrics by producer and export path. For each quantity, define one authoritative source or clear rules for distinguishing them.

Signs to watch for include:

- Two metrics with similar names but identical meaning, unit, and attributes.
- The same metric appearing under different Resource or service identities due to independently initialized registries.
- Counters doubling after adding an agent or bridge.
- Histograms showing unexpected counts/sums because two pipelines record the same events.
- Dashboards having to manually filter or combine data to remove duplicates.

Do not remove a metric based on name alone. First confirm whether the two sources actually measure the same quantity, scope, and unit. For example, server request duration and client request duration represent two different perspectives even though they involve the same HTTP call.

## 9. JMX, Dropwizard, and other metrics APIs

Not every Java library uses Micrometer. Some legacy applications use Dropwizard Metrics, JMX MBeans, or vendor-defined metrics APIs.

For JMX, MBeans can be collected via in-process instrumentation or via the OpenTelemetry Collector JMX receiver depending on architecture. If using the Collector, data is scraped from MBeans outside the application process; ensure JMX access permissions, networking, and authentication are securely configured. Using the JMX receiver does not mean the application itself has ingested those meters into the OpenTelemetry SDK.

For Dropwizard Metrics, check whether a compatible instrumentation or adapter exists for your library version. If not, you can write an adapter that reads public metrics and registers them with the OTel Meter API or a Micrometer registry. Keep adapters limited to needed measurement types, preserve units, and avoid relying on unstable internal library fields.

For vendor-specific APIs, prefer public APIs or official MBeans. Avoid reading internal structures via reflection because library upgrades can silently break the adapter. If maintaining a custom adapter, package and test it against each library version.

## 10. Verifying a bridge works properly

A bridge works well when source meters are translated into meaningful telemetry, exported to the right pipeline, and queryable in the backend. Verify using this workflow:

1. Identify the metric source: binder, framework, library, or business code.
2. Confirm meters appear in the source registry with expected names, units, and tags.
3. Confirm the bridge or shim matches the signal type and conversion direction.
4. Verify `MeterProvider`/reader/exporter or registry exporter is configured with a valid endpoint.
5. Confirm the Collector receives the metric; inspect Resource, attributes, unit, aggregation, and temporality.
6. Compare a known measurement value between the source registry and backend to catch lost or duplicated data.
7. Test cardinality and behavior under load, Collector downtime, or application shutdown.

For instance, increment the `orders.created` counter exactly 10 times in an integration test. Confirm the source registry records 10 increments and the backend receives the matching value according to configured temporality/aggregation. For a Timer, record several invocations with known durations and confirm count, sum, and histogram buckets. For a Gauge, change the observed value and verify the next collection reflects the new value.

When a metric fails to appear, troubleshoot from source to destination: was the binder bound, was the meter registered, did the registry bridge receive it, is the reader/exporter running, did the Collector route it to the right pipeline, and does the backend support that representation? When data is duplicated, compare export paths and Resource identities before renaming metrics or editing dashboards.

## 11. Safe migration roadmap

For a system using multiple metrics libraries, migrate incrementally:

1. **Map the current state:** document active metrics APIs, registries, binders, exporters, dashboards, and key metrics.
2. **Select an authoritative source per quantity:** identify which metrics come from Micrometer, OTel instrumentation, JMX, or adapters.
3. **Trial the bridge on one service:** integrate a registry or shim, then compare telemetry before and after switching.
4. **Standardize Resource and attributes:** align `service.name`, version, environment, metric names, units, and tags.
5. **Control export paths:** decide whether data flows through the OTel SDK or a direct registry exporter; disable the duplicate path once the new one is verified.
6. **Roll out with monitoring:** expand to other services while tracking dropped measurements, export failures, cardinality, and storage cost.

You do not need to replace every library's API in one deployment. Bridges and shims provide a transition path so applications keep using existing instrumentation while observability gradually unifies on OpenTelemetry. As libraries are upgraded or legacy code is refactored, parts can be replaced incrementally with the native OpenTelemetry API or instrumentation.

## 12. Selection principles

When measurements already exist in Java libraries, start from the measurement source and the API exposing it. Use automatic instrumentation when observing supported library calls; use binders when reading component metrics; use a registry bridge when bringing Micrometer meters into the OpenTelemetry SDK; use a shim when retaining legacy APIs during transition; and use exporters when transporting data to the Collector or backend.

A sound architecture preserves measurement semantics, units, Resources, and attributes while keeping an easy-to-operate export path. A bridge or shim is only useful when it converts the right data type in the right direction without creating unintended duplicates. When those guarantees hold, existing JVM, Spring Boot, and Java library metrics can participate alongside traces and logs in OpenTelemetry observability to explain application performance and behavior.
