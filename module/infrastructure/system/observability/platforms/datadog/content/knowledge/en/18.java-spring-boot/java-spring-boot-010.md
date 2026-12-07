# Combining Micrometer, JMX, and Tracing Without Duplicate Data

A Spring Boot application can simultaneously include Micrometer, JMX, the Datadog Java tracer, and multiple exporters. Each component is useful, yet without assigning clear ownership for every signal, the same measurement can be shipped over multiple paths or the same request can be instrumented multiple times.

This lesson belongs to the **Java and Spring Boot** chapter of the Datadog module. The goal is coordinating three observability sources: Micrometer for application metrics, JMX for targeted MBeans, and tracing for request execution paths. You will map signals, designate primary sources, verify duplication cases, and adjust configuration without losing investigative visibility.

The Spring Boot configuration examples below target the **3.5** line. For other versions, cross-check matching properties and dependencies; do not mix properties from multiple Boot generations in the same file.

## 1. Separate Measurement Tool, Export Path, and Received Data

A metrics pipeline has at least three parts:

```text
Value inside the application
       |
       v
Meter or MBean
       |
       v
Registry / collector / exporter
       |
       v
Datadog metric series
```

For example, a queue depth can be exposed as a Micrometer Gauge, a JMX attribute, or both. Having two ways to read the value does not require creating two shipping paths for the same signal to Datadog.

Micrometer supports shipping to Datadog directly via the HTTP API or via a StatsD registry using DogStatsD. These are two selectable export paths for the same meter system. [Source: Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog.html).

For tracing, the path differs:

```text
A request / business operation
       |
       v
Instrumentation creates spans and propagates context
       |
       v
Tracing pipeline ships APM data
       |
       v
Traces for investigating individual executions
```

A total-orders counter and a single-order trace are not duplicate data merely because both relate to checkout. They answer different questions. What needs fixing is two sources measuring the same meaning and shipping to the same destination without a clear purpose or usage plan.

## 2. Identify Components Commonly Lumped Together as JMX

In a Java application, the term "JMX" can refer to several distinct pieces:

| Component | Role |
| --- | --- |
| MBean Server in the JVM | Exposes attributes and operations |
| Micrometer JMX registry | Exposes Micrometer meters as MBeans |
| JMXFetch run by the Datadog Agent | Reads configured JVM MBeans |
| JMX collection inside the Datadog Java tracer | JMX collection path bundled with the tracer in the app |
| Application/Actuator JMX exposure | Exposes management objects per framework configuration |

The Micrometer JMX registry is not a collector shipping directly to Datadog. However, if the Agent reads MBeans created by that registry, data can loop through a second path:

```text
Micrometer Meter
   |
   +--> Datadog/StatsD registry --> Datadog
   |
   +--> JMX registry --> MBean --> JMXFetch --> Datadog
```

This is a common source of duplication overlooked when operators inspect only HTTP exporters.

The Datadog Java integration uses JMXFetch to connect to the MBean Server and collect metrics; Agent-based collection requires an appropriate JMX connection. [Source: Datadog Java integration](https://docs.datadoghq.com/integrations/java/).

Do not assume disabling the Micrometer JMX registry disables all JVM MBeans. Nor should you turn off all JMX in the application when the goal is merely stopping one set of meters from exporting through the JMX registry.

## 3. Three Types of Duplication Requiring Different Fixes

### Export Path Duplication

A Micrometer counter ships via both the Datadog HTTP registry and DogStatsD to the same Datadog organization. Depending on metric names, tags, and aggregation, data may add up, land in separate series, or become hard to tell apart in the UI.

### Measurement Duplication

JVM memory is collected by the Micrometer JVM binder, tracer runtime metrics, and an external JMX check. They may carry different names or tags while answering the same question about JVM memory.

### Instrumentation Duplication

An HTTP request is simultaneously instrumented/exported by one Java agent and another tracing pipeline. Results can include spans describing the same boundary twice, split traces, or two APM datasets for the same traffic.

No single generic "deduplicate" toggle solves all three. Identify the data source and shipping path first, then stop the exact duplicating segment.

Some patterns look like duplicates yet are valid: server spans and client spans on opposite sides of an HTTP call; aggregated request metrics alongside individual traces; two app nodes emitting the same per-instance gauge. Deleting one source just because two charts look similar can destroy needed visibility.

## 4. Build an Ownership Matrix per Signal Group

An illustrative architecture for service `orders-api`:

| Signal group | Chosen primary source | Path to Datadog | What to avoid double-exporting |
| --- | --- | --- | --- |
| Request traces | Datadog Java tracer | APM Agent | Second tracing pipeline creating/exporting request spans |
| JVM runtime | Datadog Java tracer runtime metrics | Configured runtime path | Equivalent Micrometer JVM meters or external JMX defaults |
| Business metrics | Micrometer | One StatsD registry → DogStatsD | Datadog HTTP registry / JMX registry re-exporting same meters |
| Specific legacy pool MBean | Narrowly included external JMXFetch | Datadog Agent | Micrometer gauge re-measuring the same pool |
| Host/container | Matching Agent integration | Datadog Agent | Mislabeling a JVM metric as host-wide |

This is an example decision, not a rule that runtime metrics must always belong to the tracer. A team can pick external JMX as the primary source instead, provided scope is documented and equivalent paths are turned off after verification.

Datadog supports Java runtime metrics to view memory, garbage collection, and runtime activity alongside APM data. They have their own collection and transport settings that must be verified. [Source: Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Each row in the matrix should record an owner, intended use, metric names, tags, units, and dependent dashboards/monitors. "Primary source" must bind to a specific meaningful quantity, not merely a product name.

## 5. Pick One Micrometer Export Path to Datadog

In this example, the application has Actuator and `io.micrometer:micrometer-registry-statsd` compatible with Spring Boot's BOM. Use the framework-managed registry and inject `MeterRegistry` into code.

Expected lab configuration:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: datadog
        host: 127.0.0.1
        port: 8125
        protocol: udp

  datadog:
    metrics:
      export:
        enabled: false

  jmx:
    metrics:
      export:
        enabled: false

  metrics:
    tags:
      service: orders-api
      env: lab
```

Spring Boot 3.5 provides dedicated configuration per registry; StatsD lets you configure host, port, protocol, and flavor. The Micrometer JMX registry is a separate export mechanism with its own JMX domain. [Source: Spring Boot 3.5 Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

`127.0.0.1` only fits when the Agent/DogStatsD actually sits on the application's loopback. In containers, use the address or socket matching the deployment.

Any other registries existing in the project must still be inventoried. A YAML snippet does not automatically find and disable a registry instantiated manually in Java code.

A composite registry shipping to multiple backends may be intentional. What this architecture avoids is multiple branches sending the same meter set to the same Datadog destination without a distinct purpose.

If choosing the HTTP API over DogStatsD, invert the export decision: keep the Datadog registry, disable the corresponding StatsD path, and configure site/credentials per environment. Do not enable both "just to make sure data arrives."

## 6. Use the Managed MeterRegistry and Record Events Once

The lab controller below defines one counter and one gauge. This is test data, not a production management endpoint:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class MetricsOwnershipLabController {

    private final Counter accepted;
    private final AtomicInteger queueDepth = new AtomicInteger();

    public MetricsOwnershipLabController(MeterRegistry registry) {
        accepted = Counter.builder("lab.orders.accepted")
                .description("Successful lab acceptance operations")
                .register(registry);

        Gauge.builder("lab.orders.queue.depth",
                        queueDepth, AtomicInteger::get)
                .description("Current lab queue depth")
                .register(registry);
    }

    @PostMapping("/lab/accepted")
    public Map<String, String> accept() {
        accepted.increment();
        return Map.of("state", "accepted");
    }

    @PostMapping("/lab/queue")
    public Map<String, Integer> queue(
            @RequestParam("depth") int depth) {
        if (depth < 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "depth must be non-negative");
        }
        queueDepth.set(depth);
        return Map.of("depth", depth);
    }
}
```

A gauge reads the current value; a counter records incremental events. Gauges do not preserve intermediate values between scrapes, so do not substitute a gauge for a counter when tracking total requests. [Source: Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

The `queueDepth` field keeps the measured object alive alongside the controller. Do not instantiate a new gauge object per request.

Design rules in the example:

- Do not instantiate an extra `DatadogMeterRegistry` beside the Boot-managed registry.
- Do not increment a counter manually while also having another mechanism count the same business event.
- Do not use Trace ID, order ID, or timestamp as metric tags.
- Clearly define the boundary where "accepted" is recorded.

Adding another meter with the same name does not create an independent measurement. Conversely, calling `increment()` twice on the same counter definitely distorts data semantics even with only one exporter.

## 7. Exclude JVM Meter Groups That Already Have a Primary Source

If the ownership matrix designates tracer runtime metrics for the JVM, you can omit exporting Micrometer's JVM meter group. Example configuration scoped to that decision:

```yaml
management:
  metrics:
    enable:
      jvm: false
```

This configuration merges into the existing `management` tree; do not create two separate top-level `management` keys in the same YAML file.

An equivalent registry-level approach uses `MeterFilter`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MeterOwnershipConfiguration {

    @Bean
    MeterFilter omitJvmMetersOwnedByTracer() {
        return MeterFilter.denyNameStartsWith("jvm.");
    }
}
```

Pick one clear approach for your example. `MeterFilter` can deny meters, transform meter IDs, or configure statistics; filters must be applied before the affected meters are registered/used. [Source: Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).

Do not broaden the filter to all `process.*`, `system.*`, or pool metrics simply because the names look similar. First verify the replacement source provides the needed scope, units, and semantics.

Nor do you need to disable Actuator or all of Micrometer just to drop one JVM meter group. That can wipe out useful business metrics and HTTP observations.

After changing config, verify both sides: unwanted meters stop exporting, and the designated primary JVM metrics still receive fresh data.

## 8. Keep External JMXFetch Scoped to Specific MBeans

Suppose a legacy library exposes an MBean:

```text
ObjectName: lab.orders:type=LegacyPool
Attribute: WaitingThreads
Meaning: number of threads currently waiting for a resource from this pool
Type: gauge, unit thread
```

This is a hypothetical contract for the illustrative config. Apply it only when the actual application exposes a matching MBean and attribute; do not treat this name as a default Spring Boot MBean.

Expected JMX check config:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: false
  conf:
    - include:
        bean: "lab.orders:type=LegacyPool"
        attribute:
          WaitingThreads:
            alias: lab.orders.legacy_pool.waiting_threads
            metric_type: gauge

instances:
  - host: 127.0.0.1
    port: 9999
    name: orders-legacy-pool
    user: "<JMX_USER>"
    password: "<JMX_PASSWORD>"
    tags:
      - service:orders-api
      - env:lab
```

The example assumes a JMX endpoint is already configured for the Agent to connect with proper credentials. It does not set up an RMI endpoint or create MBeans.

The Datadog JMX integration supports filtering by bean/attribute, aliasing, and setting metric type. `collect_default_metrics: false` in the example keeps this check focused on the chosen custom MBean instead of re-enabling the default JVM set. [Source: JMX collection configuration](https://docs.datadoghq.com/integrations/java/#configuration).

Avoid including every bean under the `metrics` domain when Micrometer already exports those same meters directly. If you must collect a specific bean in that domain, pick the exact bean and attribute intentionally.

With multiple JMX check instances, verify they are not accidentally scraping the same JVM or same bean. A second config file does not create a distinct data source.

## 9. Check JMX Collection Bundled Inside the Java Tracer Too

An important source is `dd-java-agent`'s own JMX collection. Java tracer configuration includes `DD_JMXFETCH_ENABLED` and related JMXFetch options; therefore, an external JMX check is not the only place to audit. [Source: Java SDK JMX configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Two architectural options exist:

| Option | Tracer/JVM metrics | External JMX |
| --- | --- | --- |
| A: this lesson's example | Keep chosen runtime/JVM metrics | Collect only the legacy MBean, not JVM defaults |
| B: external JMX as primary | Disable equivalent collection inside tracer via matching config | Collect the chosen JVM/MBean set |

Do not treat a flag containing the word "runtime" as proof that all JMX paths in the running tracer version have stopped. Read effective configuration, check JMXFetch options, and inspect fresh data.

When switching sources, list old and new metric names. Dashboards may rely on old metric names, tags, or metric types; turning off the old source before migrating queries can leave monitoring gaps.

Disabling equivalent metrics does not mean disabling Java agent tracing. Modify only the identified feature, then verify request traces still connect downstream.

## 10. Micrometer Metrics Differs from Micrometer Tracing

Micrometer Metrics uses `MeterRegistry` for counters, gauges, timers, and aggregated measurements. Micrometer Tracing provides a facade for tracing libraries. Spring Boot can auto-configure tracing bridges and exporters when corresponding dependencies are present. [Source: Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).

Thus, keeping Micrometer business metrics does not force an application to run a second independent tracing pipeline alongside the Datadog Java tracer.

In architecture A of this lesson:

```text
Micrometer Metrics --> StatsD registry --> DogStatsD
Datadog Java tracer --> APM Agent
Dedicated JMXFetch --> Selected legacy MBean
```

Inventory tracing with these questions:

- How many Java agents are attached to the JVM?
- Are any tracing bridges/providers instantiated inside the application?
- Which spans are auto-created and which are created by custom code?
- How many exporters send those spans?
- Do components share one context or produce two parallel traces?

Nested spans are not automatically an error. However, if the same HTTP boundary is created/exported twice by two pipelines, designate one responsible pipeline or configure supported interoperability for your version combination.

Another case is using the OpenTelemetry API to create application spans while letting the Datadog SDK process data via a supported mechanism. That differs from running a second standalone SDK/exporter; verify exact integration guidance before applying. [Source: Server-Side Custom Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/server-side/).

Do not fix duplicate spans by deleting all Micrometer dependencies. Dependencies used solely for metrics may have nothing to do with span creation.

## 11. Verify Semantics Before Summing or Replacing Metrics

One HTTP request can simultaneously contribute to:

- A Micrometer HTTP server timer.
- APM request metrics.
- Business counter `lab.orders.accepted`.
- Client HTTP metrics for a dependency call.

These signals can differ in denominator, measurement point, and sample set. Do not sum them into "total requests" merely because all rise with traffic.

Similarly, an identical name does not guarantee identical units or types. Document:

| Attribute | Example question |
| --- | --- |
| Meaning | Counts attempts or completed transactions? |
| Unit | Seconds, milliseconds, bytes, or items? |
| Type | Gauge, count, rate, or distribution? |
| Scope | One process, pool, or entire service? |
| Tags | Are there different hosts/instances/pools? |
| Aggregation interval | Step delta or cumulative value? |

Datadog defines metric submission types and how they map to display types; aggregation must match the actual type. [Source: Metrics Types](https://docs.datadoghq.com/metrics/types/).

Do not take a cumulative value from JMX and give it the same name as a counter converted into a rate by a registry. Two paths can produce very different graphs without a collector bug.

Nor should you average two sources to mask double-counting. That does not fix the source data and breaks further if one exporter stops.

## 12. Duplicate Data Does Not Always Appear as Two Lines

In Datadog, custom metrics are identified by the combination of metric name and tag values, including host. Changing tags can spawn additional series; many tag combinations increase the number of custom metrics to manage. [Source: Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Two cases to distinguish:

### Two Paths Sharing the Same Identity

If two sources send the same name and identical tags, the UI may display only one identity. For counts or deltas, values may sum together; for gauges, you may see more frequent updates or competing values rather than a clean 2× figure.

### Two Paths with Different Identities

One path carries `host:app-1` while the other omits host or tags a different instance; or two exporters format names under different naming conventions. Multiple series or metric names then appear for the same concept.

Therefore, seeing only one chart line does not prove there is no duplication. Conversely, seeing two series for two processes does not automatically prove an error.

During diagnosis, you can use a temporary source tag in the lab to separate shipping paths. Afterward, revert to the designed tag set; diagnostic labels are not a plan for keeping two publishers running indefinitely.

Avoid attaching `trace_id`, `order_id`, or random send IDs as tags on metrics. They fragment series and do not replace trace correlation.

## 13. Lab Exercise: Confirm Ownership of Each Signal

Prepare a lab Spring Boot app with APM, Actuator, the StatsD registry, and the controller from section 6. The legacy JMX MBean is optional; run it only when a matching MBean exists.

### Step 1 — Inventory Before Making Changes

Record active registries/exporters, Java agents, tracing bridges, external JMX checks, and tracer JMX/runtime metrics.

For each path, record the target Datadog organization/site, metric names, tags, and owner. Inspecting only a single YAML file can miss registries created in Java code or configured via environment variables.

### Step 2 — Test a Steady Gauge Value

Send:

```powershell
curl.exe -X POST "http://127.0.0.1:8080/lab/queue?depth=7"
```

Hold the value across enough scrape/export cycles, then find the actual metric in Datadog. Check its normalized name, tags, unit, and instance.

Change depth to 11 and observe the step change. Do not expect every intermediate gauge value to appear.

### Step 3 — Test a Counter with a Known Operation Count

For example, send 20 lab operations without automatic caller retries:

```powershell
1..20 | ForEach-Object { curl.exe -s -X POST "http://127.0.0.1:8080/lab/accepted" }
```

Record start/end times and successful response count. Check the metric type and matching aggregation window before comparing against 20.

With UDP, sampling/transport, window boundaries, and export latency, explain discrepancies with evidence; do not treat one display differing from 20 as proof of duplication. Also verify code increments exactly once per operation.

### Step 4 — Verify Runtime and Tracing Still Work

After dropping the selected Micrometer JVM meters, verify JVM metrics from the primary source still receive fresh data. Send a request hitting a dependency and verify traces retain expected relationships.

If all JVM metrics disappear, that indicates a missing replacement source or transport issue to fix; do not mark success simply because series counts dropped.

### Step 5 — Check Custom JMX if Present

Confirm the Agent reads the legacy MBean properly and exports only included attributes. Verify the external JMX check did not re-enable JVM defaults against the ownership matrix.

If the MBean does not exist, mark this part unexecuted. Do not fabricate aliases and treat an absent metric as a successful deduplication result.

### Step 6 — Change One Shipping Path per Run

When suspecting two duplicate publishers, pause one path within lab scope, emit fresh data, and compare. Do not change metric names, tags, export intervals, and dashboard queries all at once, or results become hard to explain.

Wait long enough past export delay and display windows. Historical data from the old path can still show up; separate fresh data points from history.

## 14. Migrate Sources Without Creating Monitoring Gaps

In real environments, before turning off a metric source:

1. Identify dashboards and monitors using that source.
2. Compare the replacement source on meaning, type, unit, and tags.
3. Build verifiable replacement queries.
4. Compare over a bounded period while explicitly avoiding summing both sources.
5. Switch consumers to the chosen primary source.
6. Turn off the old export path and confirm fresh data stops arriving.

If parallel operation is required during migration, use distinct names or scopes for intentional comparison. That phase needs an end date; keeping two sources forever just because one legacy dashboard was not updated is operational debt.

For tracing, save sample traces before and after changes. Check actual HTTP attempts, parent–child relationships, context propagation, and span sources. A shorter trace does not automatically prove cleaner tracing.

A results table can track the work:

| Signal | Retained source | Retired source | Migrated consumers | Fresh data verified | Owner |
| --- | --- | --- | --- | --- | --- |
| JVM memory | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual |
| Business counter | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual |
| Legacy pool | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual |
| HTTP traces | Fill actual | Fill actual | Fill actual | Fill actual | Fill actual |

## 15. Quick Triage and Self-Assessment

| Symptom | Hypothesis to test |
| --- | --- |
| Counter near double known operations | Two exporters or double increment |
| Gauge shows two tag sets | Two sources with different identities or two valid instances |
| Two JVM name groups describe memory | Micrometer binder, tracer runtime, and external JMX overlap |
| Disabled JMX registry yet metric still arrives | Direct registry or another JMX collector still active |
| Disabled external JMX yet JVM metric still arrives | Tracer JMX/runtime metrics or Micrometer still shipping |
| Duplicate spans after adding tracing starter | Second provider/instrumentation/exporter |
| HTTP timer and APM hits mismatch | Different definitions, timing, sources, or aggregation |
| Series drop yet monitors lose data | Consumer not migrated or replacement source missing |
| Config disabled yet graph persists | History, rollup window, or config not yet active |

Ask yourself three questions:

- For each key signal, can you point to one measurement source and one primary export path?
- Can you distinguish two sources measuring the same meaning from two complementary metrics?
- After stopping duplicates, is there evidence dashboards, monitors, and traces still support investigations?

The desired outcome is an architecture with clear ownership: Micrometer measures chosen application metrics, JMX collects targeted MBeans, and tracing links execution steps. Each part contributes purposeful, verifiable information, keeping collected volume under control while preserving data-driven operations.