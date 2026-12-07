# Meter exists in memory, but data is not yet published

A meter can be registered and recording values inside the JVM while data still has not appeared in the monitoring system. The cause usually lies at a boundary between instrumentation, registry, and exporter: a component writes to a different MeterRegistry than the one being exported; the meter is filtered out by a MeterFilter; the registry only stores data in memory; the exporter is not enabled; the step has not completed; the endpoint is not exposed or scraped; or the Collector/backend rejects the payload.

An effective approach is to trace the data stage by stage. First confirm the meter and values in the right registry, next confirm the registry has an appropriate exporter, then check the publication mechanism (pull or push), and finally check transport and backend. This lesson builds a diagnostic workflow following that chain, complete with verification commands, configuration examples, and layer-isolated tests.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module guides Java application instrumentation with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; Spring Boot integration; exporting metrics to monitoring systems; cardinality control; instrumentation testing; and interpreting operational measurements.

## Learning objectives

After this lesson, you can:

- Distinguish a created meter, a meter with measurements, and data published by an exporter.
- Confirm that a component is writing to the right MeterRegistry.
- Recognize SimpleMeterRegistry, CompositeMeterRegistry, and specific registry implementations.
- Diagnose meters denied or renamed/retagged by MeterFilter.
- Distinguish pull registries like Prometheus from step-based push registries like OTLP.
- Inspect Actuator endpoints, exposure configuration, and scrape status.
- Diagnose DNS, network, TLS, authentication, protocol, and Collector errors.
- Test instrumentation, exposition, and exporters layer by layer.
- Build an end-to-end troubleshooting checklist from application to backend.

## 1. Distinguishing three states of data

The phrase "a meter exists in memory" can refer to three different states:

1. **Meter registered:** MeterRegistry knows the Meter.Id consisting of name, type, and tags. Registration alone does not prove the meter has received samples.
2. **Meter has measurements:** Counter has incremented, Timer has recorded, DistributionSummary has recorded values, or Gauge can read from its data source.
3. **Data published:** The registry/exporter has exposed measurements on an endpoint or sent a payload to the backend.

```mermaid
flowchart TD
    A["Instrumented code"] --> B["Meter registered"]
    B --> C{"Has measurements?"}
    C -->|"No yet"| D["Meter may not have useful values yet"]
    C -->|"Yes"| E["Meter contains measurements"]
    E --> F{"Registry has exporter?"}
    F -->|"No"| G["Stays in memory only"]
    F -->|"Yes"| H{"Pull or Push?"}
    H -->|"Pull"| I["Endpoint is scraped"]
    H -->|"Push"| J["Exporter sends periodically"]
    I --> K["Backend receives data"]
    J --> K
```

When a dashboard lacks a metric, do not start by tweaking the query right away. First determine whether the data was not recorded, not exported, not scraped, or reached the backend but is stored/queried under a different name.

## 2. First step: confirm the meter in the right registry

First, check whether the recording component injects the Spring-managed MeterRegistry or creates its own standalone registry.

Example not recommended in a production component:

```java
public class CheckoutService {

    private final MeterRegistry registry =
            new SimpleMeterRegistry();

    private final Counter completed =
            registry.counter("checkout.completed");

    public void checkout() {
        completed.increment();
    }
}
```

The Counter above increments inside CheckoutService's private SimpleMeterRegistry. Spring Boot may be exporting a different CompositeMeterRegistry. Because the two registries are not the same instance, the exporter cannot see this meter.

Use constructor injection:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final Counter completed;

    public CheckoutService(MeterRegistry registry) {
        this.completed = registry.counter("checkout.completed");
    }

    public void checkout() {
        completed.increment();
    }
}
```

If a component needs to use the registry directly, inject the application-managed registry rather than constructing a new one. Do not create a MeterRegistry per request or per method call.

### Checking the injected registry type

You can log the registry type at application startup:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class RegistryDiagnostics {

    private static final Logger log =
            LoggerFactory.getLogger(RegistryDiagnostics.class);

    public RegistryDiagnostics(MeterRegistry registry) {
        log.info("MeterRegistry type: {}", registry.getClass().getName());

        if (registry instanceof CompositeMeterRegistry composite) {
            composite.getRegistries().forEach(child ->
                    log.info("Registry child: {}", child.getClass().getName())
            );
        }
    }
}
```

CompositeMeterRegistry distributes recordings to its member registries. If the composite has no exporter member, meters can still exist without anywhere to publish data.

When diagnosing, confirm:

- Business components and the exporter use the same Spring-managed registry.
- What actual type the injected registry is.
- Which child registries the composite contains.
- Whether the child registry matches the intended backend.
- That no configuration unexpectedly creates an extra standalone SimpleMeterRegistry.

Do not log all tag values if they may contain personal data, tokens, or sensitive information.

## 3. Confirming the meter has received measurements

After confirming the right registry, check whether the meter has real values or was only registered.

Example with Counter:

```java
Counter counter = registry.counter(
        "checkout.completed",
        "channel", "web"
);

counter.increment();

double value = registry.get("checkout.completed")
        .tag("channel", "web")
        .counter()
        .count();
```

With Timer:

```java
Timer timer = registry.timer("checkout.payment.duration");

timer.record(() -> paymentService.pay());

long count = timer.count();
double totalMillis = timer.totalTime(TimeUnit.MILLISECONDS);
```

With DistributionSummary:

```java
DistributionSummary summary =
        registry.summary("checkout.payload.size");

summary.record(512);

long count = summary.count();
double total = summary.totalAmount();
```

Gauge has different semantics: the registry reads a value from a referenced object rather than receiving increment commands. If the source object has been garbage collected, the Gauge may return NaN or fail to provide useful values.

```java
AtomicInteger queueDepth = new AtomicInteger();

Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
        .register(registry);

// The Gauge source must remain referenced and be updated.
queueDepth.set(7);
```

Do not use a temporary object created only inside a constructor and then dereferenced. Keep the source object in a field of a bean with an appropriate lifecycle.

### Checking exact names and tags

A meter is identified by its name and tag set. Same name with different tags produces different Meter.Ids:

```java
registry.counter("checkout.completed", "channel", "web");
registry.counter("checkout.completed", "channel", "mobile");
```

If a dashboard queries `channel=browser` while the application records `channel=web`, the query will not return the expected series.

Check:

- Is the meter name spelled correctly and following conventions?
- Is the tag key named accurately?
- Does the tag value match the normalized value?
- Are common tags added via MeterRegistryCustomizer?
- Were any tags renamed or dropped by a MeterFilter?
- Was the meter registered on a different registry?

Names exported to a backend may be normalized. For example, dots in Micrometer names can become underscores in Prometheus; Timers can get unit suffixes such as seconds. Always inspect the actual name at the exposition endpoint rather than inferring it from Java names.

## 4. Checking MeterFilter and registration policies

MeterFilter can:

- Accept or deny a meter.
- Rename a meter.
- Modify tags.
- Limit the number of allowed tag values for a meter.
- Configure histograms or meter properties.

Example filter denying internal meters:

```java
@Bean
MeterFilter denyInternalMetrics() {
    return MeterFilter.denyNameStartsWith("internal.debug");
}
```

Example limiting the number of uri values:

```java
@Bean
MeterFilter limitUriTags() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
    );
}
```

If a meter does not appear, look for filters applied before the meter is registered. A denied meter may be replaced with a no-op meter, so code still calls increment() without producing exportable data.

MeterFilter typically applies at registration time. Changing a filter after a meter already exists does not automatically update all existing meters. When investigating, check configuration order and when meters are created.

Do not delete cardinality filters just to make a metric appear. If a filter denies due to too many tag values, fix the tag design or normalize values into a finite set.

## 5. Checking whether an exporter is actually configured

Micrometer core provides the meter API; it does not send data to every backend on its own. A corresponding registry implementation is required.

Example Gradle dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Choose a registry for your backend.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Without another backend registry, Spring Boot may fall back to an in-memory SimpleMeterRegistry. SimpleMeterRegistry is useful for tests or development, but it does not export data to a monitoring system by itself.

For OTLP:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
```

Let Spring Boot dependency management manage compatible versions of Micrometer and registries. If source code directly references concrete registry classes, the dependency must be on the compile classpath; if only the MeterRegistry abstraction is used, runtimeOnly is usually appropriate.

### Checking enablement properties

A registry may be on the classpath while its exporter is disabled by a property.

Example OTLP configuration:

```properties
management.otlp.metrics.export.enabled=true
management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics
management.otlp.metrics.export.step=30s
```

You can disable all registries by default and enable only the needed one:

```properties
management.defaults.metrics.export.enabled=false
management.otlp.metrics.export.enabled=true
```

Property names and support depend on the registry implementation and Spring Boot version. Check the configuration metadata of the running application version.

Points to confirm:

- The registry dependency is on the runtime classpath.
- The enablement property is not set to false in the active profile.
- Environment variables or command-line arguments do not override application.yml.
- No auto-configuration is excluded.
- Custom registry beans do not cause the corresponding auto-configuration to back off unexpectedly.
- URL, credentials, protocol, and export step are configured.

You can run the application with `--debug` to view the condition evaluation report. The report shows which auto-configurations were applied or skipped due to which conditions. Do not expose diagnostic endpoints publicly without proper security policies.

## 6. Distinguishing pull vs. push: different publication points

The two common groups of registries have different publication models.

| Characteristic | Pull registry (Prometheus) | Push registry (OTLP and some other backends) |
| --- | --- | --- |
| Who initiates data collection? | Backend scrapes the application | Application sends data |
| First point to check | HTTP exposition endpoint | Exporter and export schedule |
| Cadence | Per backend scrape interval | Per step or batch/flush interval |
| Common errors | Endpoint not exposed, target DOWN, wrong path | Exporter disabled, step not reached, network or Collector error |
| Data at backend | Scraped and stored at scrape timestamps | Ingested from sent payloads |

Do not use pull-registry checks to diagnose a push registry. Prometheus does not require the application to actively POST metrics to the Prometheus server; the Prometheus server scrapes the application endpoint. Conversely, the OTLP registry requires the exporter to send payloads to a receiver.

## 7. When Prometheus does not see metrics

The Prometheus registry typically exposes data via an Actuator endpoint:

```properties
management.endpoints.web.exposure.include=health,metrics,prometheus
```

When using Spring Boot Actuator with the Prometheus registry, the endpoint is typically:

```text
http://localhost:8080/actuator/prometheus
```

Check the endpoint directly:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Look for the metric name normalized by the Prometheus naming convention. For example, a Micrometer Counter named `checkout.completed` may be exposed as `checkout_completed_total`. A Timer may output count, sum, max, or histogram bucket series depending on configuration and registry/client version.

### Checking the Actuator metrics endpoint

The metrics endpoint can be used to diagnose meters inside the application:

```bash
curl -s http://localhost:8080/actuator/metrics/checkout.completed
```

To filter by tag, pass the tag parameter according to Actuator metrics endpoint syntax:

```bash
curl -s "http://localhost:8080/actuator/metrics/checkout.completed?tag=channel:web"
```

This endpoint is an in-process meter diagnostic interface. It does not replace the Prometheus exposition endpoint and does not prove Prometheus has scraped the data.

If `/actuator/metrics` has the meter but `/actuator/prometheus` does not have the series, check:

1. Is PrometheusMeterRegistry actually configured in the context?
2. Was the meter filtered or renamed?
3. Does the meter belong to another child registry, not the Prometheus registry?
4. Is the meter type supported and exported by the Prometheus registry?
5. Does the metric have measurements yet?
6. Does the series name have a different suffix or naming convention?

### Checking endpoint and exposure

If it returns 404:

- Check the Actuator dependency.
- Check management.endpoints.web.exposure.include.
- Check management.endpoints.web.base-path.
- Check whether the application uses a separate management.server.port.
- Check whether a reverse proxy rewrites the path.

If it returns 401 or 403:

- Check Spring Security and Actuator access permissions.
- Confirm Prometheus has the required credentials or network policy.
- Only expose metrics endpoints on an appropriate management network.

If the endpoint returns 200 without the metric:

- Check the name and tags.
- Check whether the meter has received samples.
- Check MeterFilter.
- Check registry identity and child registries.

### Checking the Prometheus server side

Open the Prometheus Targets page and check:

- Is the target UP?
- Does the scrape URL have the right host, port, and path?
- Is the scrape interval appropriate?
- Did the last scrape succeed?
- Do scrape errors indicate timeout, 404, 401, TLS, or DNS?
- Does the metric appear under the normalized name?

A target being UP only proves Prometheus fetches the endpoint successfully. It does not guarantee a specific metric is in the payload or that a query uses the right name/tags.

## 8. When OTLP or a push exporter does not send data

With a push registry, check the export schedule. Example:

```properties
management.otlp.metrics.export.enabled=true
management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics
management.otlp.metrics.export.step=30s
```

If the step is 30 seconds, data may not be sent immediately after a Counter increments. Wait until the next step in a live environment; in unit tests, use a mock clock or appropriate test mechanism instead of waiting 30 seconds.

### Checking exporter logs

Look for logs around the export timestamp:

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Connection refused | Collector not listening or wrong port | Check receiver and port |
| Unknown host / DNS failure | Hostname does not resolve in container/network | Check DNS, service name, and network |
| Connection timeout | Firewall, routing, or unresponsive endpoint | Check network policy and timeout |
| 401 / 403 | Missing or invalid credentials | Check token/API key and permissions |
| 404 | Wrong URL path or receiver not enabled | Check OTLP path and receiver configuration |
| TLS handshake failure | Mismatched certificate, truststore, or protocol | Check CA, hostname, and TLS config |
| 400 / rejected payload | Payload or resource attributes not accepted | Check receiver logs and schema |
| 429 / throttling | Backend limits ingest | Check quota, batching, and retry policy |
| Export success but backend lacks series | Wrong Collector pipeline or backend routing | Check receiver, processor, exporter, and tenant |

With OTLP HTTP/protobuf, the metrics endpoint typically uses path `/v1/metrics`. If configuring a base endpoint rather than a signal-specific endpoint, check how the exporter appends the path for that version. Do not append the path twice.

### Checking OpenTelemetry Collector

A Collector can receive payloads successfully yet fail to output to the backend due to a misconfigured pipeline. Check:

- Is the OTLP receiver enabled for the right protocol, HTTP or gRPC?
- Does the receiver bind on an interface/port reachable from the application?
- Does the service pipeline declare the metrics receiver?
- Does any processor drop or transform the metric?
- Can the exporter connect to the backend?
- Does the pipeline reference the right exporter?
- Do tenant, namespace, or resource attributes route the metric into a different dataset?

Distinguish "receiver accepted" logs from "exporter delivered" logs. These two events occur at different stages.

## 9. Checking step, flush, and shutdown

Some push registries publish data on a step boundary. If you observe too early, the meter may have incremented in memory while the publish boundary has not yet been reached.

Example with a 30-second step:

- At second 5, the Counter increments.
- The application continues recording into the current step.
- At the step boundary, the registry finalizes and publishes the data.
- Then the next step begins.

Do not assume every exporter sends immediately after each increment. Read the semantics of the registry implementation and the step property.

During application shutdown, a registry may provide close or flush mechanisms depending on the implementation. Do not rely on shutdown as the sole way to publish data: the process may be forcefully killed or the container's termination grace period may expire before flushing completes.

If you need to ensure final data is sent, use the registry's lifecycle management, configure appropriate shutdown timeouts, and test exporter behavior. With Prometheus pull, the application does not push on a step; data is read while the scrape endpoint remains active.

## 10. Checking meters created without useful values

A meter can exist yet not produce series as expected.

| Meter | Cases to check |
| --- | --- |
| Counter | `increment()` not called yet, denied, or looking at the wrong registry |
| Timer | No samples recorded yet; merely creating a Timer does not mean request durations exist |
| DistributionSummary | No values recorded yet or invalid values per application logic |
| Gauge | Source garbage collected, object not referenced, or callback returns NaN |
| LongTaskTimer | No active tasks currently running |
| FunctionCounter / FunctionTimer | Observed source has not changed or function returns invalid values |

Gauge usually holds a weak reference to its source object. If the object has no remaining strong references, the Gauge value may become NaN. Hold the source in a field or bean with a sufficiently long lifecycle.

For Timer and DistributionSummary, creating the meter does not generate samples automatically. Actual recordings are required. With some backends, zero or unsampled meters may not appear as expected; verify the exposition and semantics of the specific registry.

## 11. Checking naming conventions, units, and tags

Micrometer meter names can be transformed upon export. Backends have their own rules for characters, suffixes, and units.

Example:

| In Micrometer | May export to Prometheus as |
| --- | --- |
| checkout.completed | checkout_completed_total |
| checkout.payment.duration | checkout_payment_duration_seconds |
| worker.queue.depth | worker_queue_depth |
| Tag channel=web | Label channel="web" |

This table only illustrates common naming conventions; exact names depend on meter type, registry, and client version.

If a metric is on the endpoint but a query does not find it:

- Use the actual series name from exposition.
- Check label names and values.
- Check added common tags.
- Check that the query filters the right job, instance, namespace, and service.
- Check the Timer's unit suffix.
- Check whether the metric was renamed by a filter or naming convention.

Do not use request ID, user ID, order ID, or raw URL as tags just to "find metrics easily." Those values create high cardinality and can cause the registry or backend to reject or limit data.

## 12. Separating instrumentation errors from export errors

A diagnostic workflow should be divided into independent checkpoints:

| Checkpoint | Question | Verification tool |
| --- | --- | --- |
| Instrumentation | Does code call increment/record? | Unit test, breakpoint, controlled logging |
| Registry identity | Which registry does code write to? | Constructor injection, registry class, composite children |
| Meter state | Does the meter have measurements? | registry.find(), Actuator metrics |
| Filter | Is the meter denied/mapped? | MeterFilter config, condition report |
| Exporter | Is the backend registry created and enabled? | Dependency tree, Spring condition report |
| Publication | Pull endpoint or push step? | curl endpoint, exporter logs |
| Transport | Does the payload reach the receiver? | Network, TLS, HTTP status, Collector logs |
| Backend | Did the receiver route and store data? | Collector pipeline, backend ingest status |
| Query | Does the query have the right name/tag/time range? | Exposition, query explorer |

If an instrumentation test proves a Counter increments in SimpleMeterRegistry, that only verifies the instrumentation code. It does not test the production exporter.

If the Prometheus endpoint already shows the metric, instrumentation and the Prometheus registry are connected. Focus next on the scrape target and query.

If the Collector already received OTLP but the backend lacks the metric, check the Collector pipeline and backend routing rather than editing the Counter in the service.

## 13. Testing layer by layer

### Unit testing instrumentation with SimpleMeterRegistry

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CheckoutMetricsTest {

    @Test
    void incrementsCompletedCounter() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter counter = registry.counter(
                    "checkout.completed",
                    "channel", "web"
            );

            counter.increment();

            assertThat(registry.get("checkout.completed")
                    .tag("channel", "web")
                    .counter()
                    .count())
                    .isEqualTo(1.0);
        }
    }
}
```

This test uses no network and does not validate an exporter. It only verifies instrumentation and the in-memory registry.

### Integration testing Prometheus exposition

When a test needs to reference PrometheusMeterRegistry directly, place the registry dependency on the test compile classpath:

~~~kotlin
dependencies {
    testImplementation("io.micrometer:micrometer-registry-prometheus")
}
~~~

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;

@SpringBootTest
class PrometheusExportTest {

    @Autowired
    PrometheusMeterRegistry registry;

    @Test
    void exposesCounterInPrometheusFormat() {
        registry.counter(
                "checkout.completed",
                "channel", "web"
        ).increment();

        String exposition = registry.scrape();

        assertThat(exposition).contains("checkout_completed_total");
    }
}
```

This example uses the package of the newer Prometheus client supported by Micrometer. For older Micrometer versions, the registry class package may differ; use the package managed by the project's Spring Boot BOM.

### Testing push exporters

Use a mock HTTP server or fake sender if supported by the registry. Verify the payload, endpoint, headers, status code, and retry behavior. With OTLP, you can run a Collector in an integration test to confirm the receiver gets the resource, scope, and metric data points.

Do not treat an "export scheduled" log as proof that the payload reached the backend. Verify at the receiver or fake server.

## 14. Ordered troubleshooting checklist

When a meter exists in memory but data is missing in the backend, follow this order:

1. Confirm the component injects the shared MeterRegistry.
2. Inspect the actual registry and child registries of CompositeMeterRegistry.
3. Confirm the meter has samples, not just registration.
4. Check that Gauge sources are alive and returning valid values.
5. Check names, tags, common tags, and naming conventions.
6. Check whether MeterFilter denies, maps, or limits tags.
7. Confirm the registry implementation is on the runtime classpath.
8. Check enablement properties and the active profile.
9. Determine whether the backend uses pull or push.
10. For Prometheus, check the Actuator endpoint and Prometheus Targets.
11. For push exporters, check step, exporter logs, and shutdown lifecycle.
12. Check DNS, network, TLS, credentials, protocol, and endpoint.
13. If using a Collector, check receiver, processor, exporter, and pipeline.
14. Check backend ingest, tenant, resource attributes, and query.
15. Write separate tests for instrumentation, exposition, and transport.

## 15. Common errors

| Error | Symptom | Resolution |
| --- | --- | --- |
| Creating a private SimpleMeterRegistry in a service | Meter increments, but exporter does not see it | Inject Spring's MeterRegistry |
| Having only micrometer-core | Has API, but no backend exporter | Add a registry implementation |
| Using SimpleMeterRegistry in production | Data stays in memory only | Configure a real exporting registry |
| Registry disabled by property | No active exporter | Check profile and enablement |
| MeterFilter denies meter | Code runs, but no series appear | Check filters and tag policy |
| No samples recorded yet | Meter exists without useful data | Confirm recording code paths |
| Gauge source garbage collected | Gauge becomes NaN or loses value | Hold a strong reference |
| Wrong name/tag | Endpoint has data, but query misses it | Read exposition and fix query |
| Checking push exporter too early | Publish step not reached yet | Check step and export timing |
| Prometheus does not scrape endpoint | Local endpoint has metric, backend empty | Check target, path, and security |
| Wrong OTLP URL/protocol | Collector receives no payload | Check signal endpoint and receiver |
| Collector receives but does not export | App exports cleanly, backend empty | Check Collector pipeline |
| Cardinality exceeds limit | Some meters denied or backend drops | Normalize tag values |
| Running only unit tests | Instrumentation works, export still fails | Add exporter integration tests |

## Conclusion

A meter existing in memory only proves that the registry has registered or holds a measurement. For data to reach the backend, components must write to the right registry, meters must have valid measurements, the registry must have an enabled exporter, and publication must complete. Afterward, the endpoint must be scraped or the exporter must send the payload successfully, and the Collector/backend must receive and store the data.

Diagnose from the inside out: registry identity, meter state, filters, exporter, publication mode, endpoint or step, transport, Collector, and query. Use SimpleMeterRegistry to verify instrumentation, exposition to verify pull registries, and a mock receiver/Collector to verify push exporters. When every checkpoint has its own evidence, you can pinpoint where data stops without randomly changing instrumentation or dashboards.

## References

- [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — registry auto-configuration, Actuator metrics endpoint, and exporter properties.
- [Spring Boot Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus) — Prometheus registry and scrape endpoint.
- [Micrometer Registry Concepts](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — MeterRegistry, CompositeMeterRegistry, and registry lifecycle.
- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — deny, map, configure, and tag limits.
- [Micrometer OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html) — configuring push metrics over OTLP.
- [Prometheus Exposition Formats](https://prometheus.io/docs/instrumenting/exposition_formats/) — scrape data format.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — receiver, processor, exporter, and service pipelines.
