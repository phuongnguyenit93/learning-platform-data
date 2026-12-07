# Distinguishing Auto-Configured Metrics, Opt-In Metrics, and Metrics Requiring Additional Binders

## Three Ways a Metric Appears in an Application

In Java applications built with Spring Boot and Micrometer, not all metrics are created the same way. Some are auto-registered by the framework at startup; some already have instrumentation but must be enabled or further configured; and others are not provided out of the box by libraries or business code, so the application must supply a binder.

Distinguishing these three cases helps pinpoint where to configure when a metric is missing:

1. **Auto-configured metrics:** Spring Boot or Micrometer registers them automatically when required dependencies and beans are present.
2. **Metrics requiring enablement or configuration:** instrumentation already exists, yet is disabled by configuration or needs statistical features enabled such as histograms, percentiles, or annotation support.
3. **Metrics requiring an additional binder:** nothing registers that measurement yet; you must use an existing Micrometer/library binder or write a custom `MeterBinder`.

A metric reaches the backend only when every stage succeeds: instrumentation creates the meter, the registry accepts it, the exporter publishes the data, and the ingestion pipeline works. Having the Actuator dependency does not mean all metrics are enabled; having a meter in the registry does not guarantee it was delivered to the backend.

## Auto-Configured Metrics: Framework Registration When Conditions Match

### Role of Spring Boot Actuator and Micrometer

Spring Boot Actuator integrates Micrometer to deliver operational telemetry. When Actuator and a compatible registry dependency are present, auto-configuration creates binders and instrumentation wired to running application components.

Common groups include:

| Group | Example Metrics | Typical Condition |
|---|---|---|
| JVM | `jvm.memory.used`, `jvm.threads.live`, `jvm.gc.pause` | Application runs on a JVM and metrics auto-configuration is active |
| Class loader | `jvm.classes.loaded`, `jvm.classes.unloaded` | JVM metrics binder is configured |
| Process | `process.cpu.usage`, `process.uptime` | Operating system and process metrics binder are supported |
| System | `system.cpu.usage`, `system.load.average.1m` | Platform exposes the corresponding system telemetry |
| HTTP server | `http.server.requests` | Application uses a Spring Boot–supported server and request instrumentation is configured |
| Data source | `jdbc.connections.active`, `jdbc.connections.max` | A `DataSource` bean exists and its pool can be observed |
| Cache | `cache.gets`, `cache.puts`, `cache.evictions` | A supported `CacheManager`/cache provider exists and caches are bound |
| Executor | `executor.active`, `executor.queued` | Executor is supported by the framework or binder and registered |
| Logback | `logback.events` | Logback is in use and the corresponding binder is present |

These are common groups, not a guarantee that every meter exists in every application. Exact names and conditions depend on Spring Boot version, Micrometer version, dependencies, server type, cache provider, connection pool, and configuration.

### Auto-configuration based on dependencies and beans

Spring Boot typically uses classpath and bean conditions to decide which instrumentation to create. For example:

- If the application defines a `DataSource` and a supported pool, the binder can register connection pool metrics.
- If the application defines a compatible `CacheManager`, caches can be bound to track hits, misses, puts, or evictions.
- If a supported embedded servlet container is used, HTTP server instrumentation can emit request metrics.
- If an HTTP client library integrates with Micrometer and uses a Spring Boot–managed builder, HTTP client metrics can be recorded.

Accordingly, two applications both using Actuator can still expose different metric lists. An application using HikariCP will expose pool-specific meters; another using a different `DataSource` may expose different names, metrics, or support levels.

When a metric is missing, check actual dependencies and beans first. Do not rush to write a custom binder if Spring Boot already provides one whose activation conditions simply have not been met.

### Verifying auto-configured metrics

You can inspect the registry at runtime via the metrics endpoint if exposed, or by querying `MeterRegistry` in tests.

Example inspecting meter names in Java:

~~~java
@Autowired
MeterRegistry registry;

void inspectMeters() {
    registry.getMeters().forEach(meter ->
        System.out.println(meter.getId().getName())
    );
}
~~~

This is a diagnostic approach for development or testing. Avoid dumping the entire meter list to logs routinely in production if the registry holds many meters.

With Actuator, the metrics endpoint lets you look up a specific meter. That endpoint usually needs to be explicitly exposed in web configuration; endpoint exposure is not required for a registry to push metrics over OTLP.

## Metrics Requiring Enablement or Further Configuration

### Instrumentation exists but is disabled

A supported meter can be disabled by name via configuration. Spring Boot provides `management.metrics.enable` properties to allow or deny meters.

Example disabling a specific JVM meter:

~~~yaml
management:
  metrics:
    enable:
      "jvm.memory.used": false
~~~

Or in properties format:

~~~properties
management.metrics.enable.jvm.memory.used=false
~~~

Use the Micrometer meter name before the registry applies backend renaming rules. For instance, internal names use dots, whereas Prometheus exports normalized names with underscores.

If a metric group is missing, inspect both `enable` properties and any `MeterFilter` beans registered by the application or libraries. A filter can deny meters even when properties allow them.

### Metric exists but histograms or percentiles are not enabled

A frequent scenario is a `Timer` existing and exporting `count`/`sum`, while histogram buckets or percentiles are absent. This is usually a distribution configuration issue rather than a missing binder.

You can enable percentile histograms for a specific meter:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests:
          - 100ms
          - 300ms
          - 1s
~~~

Property names and duration formatting should be checked against your Spring Boot version. Client-side percentiles can be configured separately if truly needed, though client-side percentiles and histogram buckets have different aggregation semantics.

Likewise, distribution settings can control percentiles, SLO boundaries, minimum/maximum expected values, or expiry/buffer length. These options alter published statistics and can increase cardinality or memory consumption.

### Annotations or instrumentation must be activated

Some APIs emit metrics only when supporting components are registered. For example, adding timing annotations to methods does not automatically instrument every method. Verify the API in use, required aspect or `Observation` handlers, and framework version.

With Micrometer, you can use `Timer` directly, the Observation API, or annotation support depending on the use case. If using annotations, verify the annotation-handling component is registered and AOP/proxying works properly. If using `Observation`, verify `ObservationRegistry` and the corresponding handlers are configured.

Avoid stacking annotations, aspects, and manual `Timer` calls on the same operation if they emit redundant meters. Doing so can double-count invocations or durations.

### Distinguishing meter enablement from endpoint exposure

Actuator endpoint configuration controls only whether endpoints are reachable over HTTP. For example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

This configuration exposes the listed endpoints. It does not by itself create JVM, HTTP, or business meters.

Conversely, meters can be registered and pushed via OTLP even when the Prometheus endpoint is not exposed. Separate three questions:

- Does instrumentation create the meter?
- Does the registry accept and export the meter?
- Does the endpoint or exporter publish the data to the consumer?

Each step has its own configuration, and failures at each step manifest differently.

## Metrics Requiring an Additional Binder

### When is a binder needed?

An additional binder is needed when no auto-configuration or built-in instrumentation exists for the target measurement. Examples:

- Depth of an application-managed queue.
- Active task count in a custom scheduler.
- Connection counts or states from a client library without Micrometer integration.
- Statistics from an internal library exposing only a polling/getter API.
- Business counts such as completed orders, failed transactions, or processed records.
- An infrastructure component with a stats API but no existing Micrometer binder.

Before writing a custom binder, check whether the library ships an official binder or whether Spring Boot already auto-binds the bean. Registering a duplicate meter with the same name and tags can cause conflicts or double-counted data.

### MeterBinder as the standard integration point

Micrometer defines the `MeterBinder` interface with `bindTo(MeterRegistry)`. The binder receives a registry and registers the necessary meters.

Example binder tracking queue depth:

~~~java
public final class JobQueueMetrics implements MeterBinder {

    private final JobQueue queue;

    public JobQueueMetrics(JobQueue queue) {
        this.queue = queue;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                "jobs.queue.depth",
                queue,
                JobQueue::size
            )
            .description("Number of jobs waiting to be processed")
            .baseUnit("jobs")
            .register(registry);
    }
}
~~~

Register the binder as a bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class JobMetricsConfiguration {

    @Bean
    MeterBinder jobQueueMetrics(JobQueue queue) {
        return new JobQueueMetrics(queue);
    }
}
~~~

Spring Boot detects `MeterBinder` beans and binds them to the configured registry. If the application creates multiple registries or uses a custom composite registry, verify the binder binds to the intended registry the expected number of times.

In the example, `queue` is the `Gauge` source object. The binder holds a strong reference to `queue` via a field, ensuring the object remains readable across the binder's lifetime. The `size` method should be lightweight and thread-safe when invoked from metrics collection threads.

### Choosing meter types by semantics

A binder does not pick the meter type for you. Select the type matching the quantity's semantics:

| Quantity | Appropriate Meter | Reason |
|---|---|---|
| Total completed jobs | `Counter` | Cumulative event count |
| Currently queued jobs | `Gauge` | Current instantaneous state |
| Processing time per job | `Timer` | Records individual durations |
| Batch size | `DistributionSummary` | Distribution of numeric values |
| Count and total time already accumulated by a library | `FunctionCounter`/`FunctionTimer` | Reads existing cumulative statistics |

Do not use a `Counter` for currently queued jobs because the value can decrease. Do not use a `Gauge` to record total event counts because a `Gauge` reflects only state at sampling time.

### Binders should register meters once

A `MeterBinder` is normally bound during registry initialization. Never recreate binders or re-register meters on every request. A meter is identified by name, type, and tags; the number of tag combinations should remain strictly bounded.

For instance, a `queue_name` tag makes sense when an application has a few fixed queues. Do not put job IDs, request IDs, or user IDs into tags, as each unique value creates a new time series.

If a binder tracks multiple queues, it can iterate over a fixed set at bind time. If queues are created and destroyed dynamically, design meter lifecycles carefully, cap cardinality, and clean up meters when a queue terminates where appropriate.

## Decision Table: Auto-Configured, Opt-In, or Binder Needed

| Symptom | Category | Action Required |
|---|---|---|
| Meter appears whenever Actuator and matching beans/dependencies exist | Auto-configured | Check auto-configuration conditions and registry |
| Meter is supported yet blocked by property or filter | Needs enablement/config | Adjust `management.metrics.enable` or `MeterFilter` |
| `Timer` has count/sum but lacks buckets/percentiles | Needs statistics config | Configure distribution histograms/SLOs/percentiles |
| Annotation produces no meter | Needs instrumentation activation | Verify aspect, `ObservationRegistry`, and AOP |
| No binder exists for the library or business quantity | Needs additional binder | Use library binder or implement a custom `MeterBinder` |
| Meter is in registry but missing from backend | Export/pipeline failure | Inspect registry exporter, endpoint, transport, and Collector |
| Metrics endpoint unreachable yet OTLP still receives data | Separate endpoint exposure | Check Actuator web exposure and security settings |

This table helps localize root causes. Do not assume a missing metric requires writing a custom binder; first determine which category it falls into.

## Workflow for Diagnosing Missing Metrics

Follow this order:

1. **Identify the expected meter name.** Find it in binder documentation or check the instrumentation's `Meter.Id`.
2. **Check dependencies and beans.** Confirm Actuator, registry exporter, clients, `DataSource`, `CacheManager`, or executors are actually present.
3. **Check auto-configuration.** Verify the binder's classpath/bean conditions are satisfied.
4. **Check enable properties.** Verify `management.metrics.enable` has not disabled the meter.
5. **Check `MeterFilter`.** Look for `DENY` filters, maximum allowable tag caps, or custom filters.
6. **Check distribution configuration.** If only histograms, percentiles, or SLOs are missing, check `management.metrics.distribution`.
7. **Inspect the registry.** Confirm the meter is registered in `MeterRegistry`.
8. **Inspect the exporter.** Verify endpoint, transport, authentication, and export interval.
9. **Inspect the backend.** Check whether Collector, Prometheus, or the monitoring platform receives the signal properly.
10. **Add a custom binder only when no instrumentation actually exists.**

This workflow separates instrumentation issues from registry and transport issues. It also prevents adding extra binders when the framework already registered the meter but a filter or exporter dropped it.

## Integrating with Multiple Registries

An application may export the same meters to Prometheus, OTLP, or another backend. A `MeterBinder` can be bound to framework-managed registries, while custom registries may maintain independent lifecycles and settings.

If using `CompositeMeterRegistry`, verify whether meters are registered on the composite or on individual child registries. Filters, naming conventions, and exporters can differ across registries. A meter visible in Prometheus yet missing in OTLP may point to per-registry configuration or filtering rather than a missing binder.

When switching backends, re-verify:

- Meter names after `NamingConvention`.
- Exported units.
- Cumulative vs. delta temporality.
- Histogram buckets and percentiles.
- Resource attributes and meter tags.
- Filters and cardinality limits.
- Step interval or scrape/push cadence.

Instrumentation code can stay identical while the backend's representation of the data changes.

## Testing All Three Metric Categories

### Testing auto-configured metrics

Use a Spring Boot integration test to boot the application context with real dependencies. Query `MeterRegistry` afterward and assert that expected meters appear when conditional beans exist.

Example check:

~~~java
assertThat(registry.find("jvm.memory.used").gauge())
    .isNotNull();
~~~

Verify meter names and types against your Micrometer version. Do not assume all JVM metrics retain identical names or types across versions.

### Testing opt-in / configured metrics

Boot contexts with properties enabled and disabled:

~~~java
@SpringBootTest(properties = {
    "management.metrics.enable.jvm.memory.used=false"
})
class MetricsConfigurationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void disabledMeterIsNotRegistered() {
        assertThat(registry.find("jvm.memory.used").gauge())
            .isNull();
    }
}
~~~

This example illustrates checking a property by meter name. Use the actual meter name and type, and verify how your Spring Boot version applies the property. You can similarly test histogram settings to distinguish a disabled meter from unconfigured distribution statistics.

### Testing additional binders

For custom binders, use `SimpleMeterRegistry` to verify meters register and reflect their source:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
JobQueue queue = new JobQueue();

new JobQueueMetrics(queue).bindTo(registry);

queue.enqueue(new Job());

assertThat(registry.get("jobs.queue.depth")
    .gauge()
    .value()).isEqualTo(1.0);
~~~

This test verifies that the `Gauge` reads queue state. Add tests covering multiple queues, queue lifecycles, and cardinality if the binder creates meters per group.

### Testing exporters

Finally, test the registry exporter's endpoint or payload. A meter present in `SimpleMeterRegistry` does not prove Prometheus or OTLP receives it. With real exporters, verify names, units, tags, temporality, and histograms according to the target backend.

## Common Mistakes

**Assuming Actuator alone makes every metric appear automatically.** Auto-configuration depends on dependencies, beans, and each binder's conditions.

**Writing a new binder before checking built-in binders.** This can create duplicate meters or double-record values. Inspect auto-configuration and library support first.

**Confusing a disabled meter with unconfigured histograms.** A `Timer` can still emit `count`/`sum` while buckets or percentiles remain unconfigured.

**Confusing endpoint exposure with meter registration.** Hiding `/actuator/metrics` or `/actuator/prometheus` does not stop registry pushes.

**Using the wrong meter name in properties.** Configuration evaluates against the internal Micrometer name; names normalized by exporters may differ.

**Assuming `MeterBinder` generates data by itself.** A binder only bridges a source object to the registry. The source must be updated properly and maintain a valid lifecycle.

**Registering binders or meters per request.** This can produce duplicate meters or unbounded cardinality. Register during startup lifecycle.

**Using a `Gauge` for total events or a `Counter` for current state.** Match the meter type to the quantity's semantics.

**Testing only `MeterRegistry` without testing the exporter.** Meters can exist inside the application yet never reach the backend due to broken endpoints, transport, or Collector configuration.

## Checklist for Choosing How to Create a Metric

Before implementing a metric, verify:

1. Does Spring Boot or Micrometer already provide this meter automatically?
2. Are required dependencies and beans present?
3. Is the metric blocked by `management.metrics.enable` or a `MeterFilter`?
4. Are only histograms, percentiles, or SLOs missing, or is the entire meter absent?
5. Do annotations or `Observation` require additional aspects or handlers?
6. Does the library already ship an official `MeterBinder`?
7. If writing a custom binder, does the data source expose a stable, lightweight read API?
8. Does the meter type match semantics: `Counter`, `Gauge`, `Timer`, `DistributionSummary`, or `Function` meter?
9. Is the binder registered once and does it retain the source object long enough?
10. Are tags low-cardinality with bounded value sets?
11. Does the meter appear through the actual registry and exporter?
12. Do tests cover auto-configuration, enable/disable properties, and custom binders?

## Conclusion

Metrics in Spring Boot and Micrometer originate from three paths. Auto-configured metrics are registered by the framework when dependencies and beans match; opt-in metrics already have instrumentation yet require enabling, distribution settings, or annotation wiring; and binder-backed metrics fill gaps where nothing bridges a data source to the registry.

Inspect dependencies, beans, auto-configuration, and filters before writing a binder. If a meter exists without histograms or percentiles, adjust distribution configuration. Write a `MeterBinder` only when no built-in instrumentation exists, match meter types to semantics, keep data sources stable, and test both registry and exporter. This taxonomy avoids duplicate meters, reduces maintenance, and keeps operational telemetry consistent across environments.
