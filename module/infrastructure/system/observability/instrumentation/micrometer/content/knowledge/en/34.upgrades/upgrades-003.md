# Migrating Prometheus Java Client Generations and Registration Constraints

Prometheus Java Client has two commonly encountered API generations in Java applications. The older generation, commonly called **simpleclient 0.x**, uses the `io.prometheus.client` package and `CollectorRegistry`. The newer generation, **Prometheus Java Client 1.x**, is split into smaller modules and uses `io.prometheus.metrics.*` packages and `PrometheusRegistry`.

When upgrading Micrometer, determine whether the application uses the client directly or uses Micrometer solely as a facade. If the application only calls `MeterRegistry`, most instrumentation code can stay untouched and changes focus on dependencies/exporters. If the code calls Prometheus Java Client directly, metric classes, registries, exporters, and registration rules must be migrated to the new API.

Crucially, do not mix generations on the same export path without a plan. Both clients can coexist on the classpath because their packages differ, but they have separate registries, lifecycles, APIs, and endpoints. A metric registered in one registry does not automatically appear in the other; if both are exposed and Prometheus scrapes the same data from both, dashboards can double-count.

## 1. Identify Which API Layer the Application Uses

A Micrometer application can involve three layers:

| Layer | Role | Common APIs |
|---|---|---|
| Application instrumentation | Defines Counter, Timer, Gauge, Observation | `MeterRegistry`, `Counter`, `Timer`, `ObservationRegistry` |
| Prometheus registry/client | Stores and converts meters to Prometheus format | Micrometer Prometheus registry or direct Prometheus Java Client |
| Exposition and scrape | Exposes an endpoint for Prometheus to read | Spring Boot Actuator, servlet exporter, or HTTP server exporter |

If business code only injects `io.micrometer.core.instrument.MeterRegistry`, that indicates the application uses the Micrometer abstraction. The code does not need to know whether the underlying registry is Prometheus, OTLP, or another backend.

If code imports `io.prometheus.client.Counter`, `CollectorRegistry`, or `io.prometheus.client.exporter.*`, the application uses the simpleclient API directly. In that case, upgrading the client directly impacts source code.

Search for imports and dependencies in application modules before choosing a migration path. Do not assume all instrumentation uses the direct client merely because a Prometheus dependency appears on the classpath.

## 2. Two Generations of Prometheus Java Client

| Aspect | simpleclient 0.x | Prometheus Java Client 1.x |
|---|---|---|
| Main package | `io.prometheus.client.*` | `io.prometheus.metrics.*` |
| Registry | `CollectorRegistry` | `PrometheusRegistry` |
| Metric API | `Counter.build()` style builder | `Counter.builder()` style builder |
| Label values | `labels(...)` | `labelValues(...)` |
| Library packaging | simpleclient artifacts and integration modules | Core/model/exporter/instrumentation metrics modules |
| Exporters | simpleclient exporter modules | New client exporter modules |
| Micrometer integration | Corresponding simpleclient registry | Micrometer registry for the new Prometheus client |

Different packages allow both generations to exist simultaneously on the classpath, but they do not make the APIs binary-compatible. An old `CollectorRegistry` instance cannot be passed directly to an API expecting a new `PrometheusRegistry`.

## 3. Select the Appropriate Micrometer Registry

For a Spring Boot application using Actuator and Micrometer, choose the registry artifact matching the desired Prometheus Java Client generation.

Example Maven dependencies for the registry based on the new Prometheus Java Client:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

If you need to retain the registry based on the older simpleclient in a Micrometer application, there is a corresponding artifact:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus-simpleclient</artifactId>
    <scope>runtime</scope>
</dependency>
```

These two artifacts represent a choice of client generation; do not add both just "in case." If both are configured and exposed, the application may create two independent registries, two endpoints, or two metric streams. Pick one primary registry per scrape target unless executing a deliberate migration plan.

Use Spring Boot dependency management/BOM to select compatible versions. Do not independently bump Micrometer core, registry, and Spring Boot starters to versions that are not managed together.

## 4. Inspect the Dependency Tree Before Upgrading

A transitive dependency can pull the old simpleclient onto the classpath even after adding the new registry. Before making changes, inspect the dependency tree to check:

- Whether `micrometer-registry-prometheus` or `micrometer-registry-prometheus-simpleclient` is present.
- Whether `simpleclient`, `simpleclient_common`, or old exporter modules are present.
- Whether `prometheus-metrics-core`, `prometheus-metrics-model`, or new exporter modules are present.
- Whether another library imports `io.prometheus.client.*`.
- Whether version overrides skew Prometheus client modules.

Example Maven command:

```bash
mvn dependency:tree -Dincludes=io.micrometer,io.prometheus
```

Example Gradle commands:

```bash
./gradlew dependencyInsight --dependency micrometer-registry-prometheus --configuration runtimeClasspath
./gradlew dependencyInsight --dependency simpleclient --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Read the output by tracing the dependency path. Do not exclude an artifact merely because its name contains `simpleclient` if a library still requires it; first identify which component uses the old API and whether it can be upgraded.

## 5. simpleclient 0.x API: Registering a Collector into CollectorRegistry

Example using the older direct client:

```java
import io.prometheus.client.CollectorRegistry;
import io.prometheus.client.Counter;

public class LegacyRequestMetrics {

    private final Counter requests;

    public LegacyRequestMetrics(CollectorRegistry registry) {
        this.requests = Counter.build()
            .name("application_requests")
            .help("Number of application requests")
            .labelNames("method")
            .register(registry);
    }

    public void record(String method) {
        requests.labels(method).inc();
    }
}
```

Notable characteristics:

- Metrics are created using the static `build()` builder.
- `register(registry)` registers the collector into the registry.
- Label values are selected via `labels(...)`.
- `inc()` updates the counter.
- The registry is usually a `CollectorRegistry`, either a dedicated instance or the global default registry.

A common mistake is creating and registering a Counter on every request. Meter registration should happen during component initialization; requests should only update the corresponding child series.

## 6. Prometheus Java Client 1.x API: Metrics and PrometheusRegistry

Equivalent example using the new client API:

```java
import io.prometheus.metrics.core.metrics.Counter;
import io.prometheus.metrics.model.registry.PrometheusRegistry;

public class CurrentRequestMetrics {

    private final Counter requests;

    public CurrentRequestMetrics(PrometheusRegistry registry) {
        this.requests = Counter.builder()
            .name("application_requests")
            .help("Number of application requests")
            .labelNames("method")
            .register(registry);
    }

    public void record(String method) {
        requests.labelValues(method).inc();
    }
}
```

Clear changes:

- Package moves from `io.prometheus.client` to `io.prometheus.metrics.core.metrics`.
- Registry moves from `CollectorRegistry` to `PrometheusRegistry`.
- Builder moves to `Counter.builder()`.
- Label children are selected with `labelValues(...)`.
- Metrics are registered into the new registry.

This shows direct API migration for Counter. When migrating Gauge, Histogram, Summary, or exporters, read the API of the corresponding module; do not assume every old method has a one-to-one identically named replacement.

## 7. Modular Artifacts of the New Client

The new client separates responsibilities into modules. Common module names include:

| Module | Responsibility |
|---|---|
| `prometheus-metrics-core` | Metric types and builders |
| `prometheus-metrics-model` | Registry, metric families, and data model |
| `prometheus-metrics-exposition-formats` | Text/OpenMetrics formats and writers |
| `prometheus-metrics-exporter-httpserver` | Exposition via built-in HTTP server |
| `prometheus-metrics-exporter-servlet` | Servlet integration |
| `prometheus-metrics-instrumentation-jvm` | Corresponding JVM instrumentation |

Not every application needs to declare all modules directly. When using the Micrometer registry, the registry dependency usually manages the required integration pieces. When using the direct client, add only the modules for the metric types and exporters actually used.

Avoid copying a dependency list from another application without checking server architecture, servlet container, and client version.

## 8. The Micrometer Facade Reduces Change Scope

If the application uses Micrometer, business code should continue working with the Micrometer API:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderMetrics {

    private final Counter paidOrders;

    public OrderMetrics(MeterRegistry registry) {
        this.paidOrders = Counter.builder("business.orders.paid")
            .description("Orders that reached the paid state")
            .tag("domain", "order")
            .register(registry);
    }

    public void orderPaid() {
        paidOrders.increment();
    }
}
```

When switching the registry from simpleclient to the new client, this component does not need to import `PrometheusRegistry` or Prometheus Counter. The Micrometer registry handles translating meters for the backend.

This establishes a clean boundary: domain/application code depends on Micrometer, while the adapter/exporter depends on Prometheus. Avoid having part of the codebase use Micrometer Counter and another part use direct Prometheus Counter for the same business event.

## 9. Register Metrics Once and Reuse Them

Metric registration is a configuration operation, not a business operation. Create meters in a constructor or bean initialization, and only record/increment when events occur.

Do not do the following:

```java
void requestHandled() {
    Counter.builder("application.requests")
        .help("Request count")
        .register(registry)
        .inc();
}
```

This code repeats registration and risks collision errors or unnecessary overhead. Retain a reference to the metric:

```java
final class RequestMetrics {

    private final Counter requests;

    RequestMetrics(PrometheusRegistry registry) {
        this.requests = Counter.builder()
            .name("application_requests")
            .help("Request count")
            .register(registry);
    }

    void requestHandled() {
        requests.inc();
    }
}
```

With Micrometer, the same principle applies to `MeterRegistry`: register the meter once, keep a reference where appropriate, and avoid creating dynamic tag values on the hot path.

## 10. The Registry Is the Registration Scope and Collision Boundary

The registry manages the set of registered metrics. A metric family whose name is already in use cannot be arbitrarily registered again with an incompatible metric type or metadata structure.

Situations to avoid:

- Two components registering the same metric name with different metric types.
- The same metric name declared with different label names.
- Two components registering the same metric family without sharing the same meter.
- Creating a new registry per request and neglecting its lifecycle.
- Using the global default registry in one part of the code and a Spring-managed registry in another.

When a collision occurs, the exact behavior and exception depend on the client generation and registration method. Do not rely on "the second registration will surely be merged." Treat metric names and label structures as a centrally governed contract.

## 11. Label Names Must Be Stable for a Metric Family

With the direct Prometheus client, label names are declared when creating the metric. Subsequent calls to `labels(...)` or `labelValues(...)` must pass the exact number of values matching the registered label names list.

Example:

```java
Counter requests = Counter.builder()
    .name("http_requests")
    .help("HTTP requests")
    .labelNames("method", "status")
    .register(registry);

requests.labelValues("GET", "200").inc();
requests.labelValues("POST", "500").inc();
```

You cannot register label `method` in one place and add `tenant` in another on the same metric family without changing its definition. If a new dimension is needed, update the schema deliberately and check dashboards/alerts depending on that metric.

Label values must have bounded cardinality. Do not use request IDs, order IDs, emails, full URLs, or exception messages as labels.

## 12. Metric Names and Semantics Can Change on Export

The name declared in the API does not always appear verbatim on the endpoint. Naming conventions, Counter/Timer suffix rules, and registry mappings can affect the final name.

For instance, Micrometer uses its own metric naming convention and the Prometheus naming convention transforms it into an appropriate form. A Timer may be exported as count, sum, and histogram bucket series. Direct Prometheus clients have their own naming and exposition rules.

When upgrading, compare actual endpoint output before and after:

- Metric family name.
- Suffixes such as `_total`, `_count`, `_sum`.
- Label names and label values.
- Units and help text.
- Histogram buckets and quantiles.
- Exemplars or exported metadata.

Do not edit dashboards based on predicted names. Save an exposition sample before upgrading, then compare it against the new endpoint using identical requests and data.

## 13. Check Histograms and Summaries Carefully

Histograms and Summaries do not always share equivalent semantics between the two client generations or between direct clients and Micrometer.

Histograms typically export bucket counts, sum, and count; the backend can aggregate buckets across instances to compute quantiles. Summaries can export quantiles calculated in-process, and local quantiles generally cannot be aggregated into a service-wide quantile.

When switching clients or registries, verify:

- Are bucket boundaries preserved?
- Does the `+Inf` bucket appear properly?
- Are SLO buckets preserved?
- Are count and sum in the expected unit?
- Are client-side percentiles still configured as before?
- Do dashboards using `histogram_quantile()` still match the right metric names/labels?

Do not compare a Summary's p95 with a histogram-derived p95 as if they were always equivalent. They may use different algorithms, windows, and aggregation methods.

## 14. Do Not Register the Same Metric in Two Registries and Expose Both Together

During a transition period, you may need to run two clients side by side to compare output. Each registry, however, must have a clear boundary.

A temporary pattern can look like:

```text
Application instrumentation
    |                         |
Legacy registry          New registry
    |                         |
/metrics-legacy          /metrics-v2
    |                         |
Prometheus job legacy    Prometheus job candidate
```

The two endpoints must use distinct labels/jobs and must not be summed together in aggregate dashboards. If both export the same metric name and label set into the same backend, queries may add two duplicates.

Do not attach the same meter handler or custom instrumentation to two registries if recording operations would be unintentionally duplicated. If dual-write is required for verification, mark it clearly as a shadow path, monitor it separately, and set an end date.

## 15. Avoid the Global Default Registry in Spring Applications

Older clients often show examples using a static default registry. While convenient for small programs, it makes control difficult in Spring Boot applications where registries should be managed via dependency injection.

Risks of the global registry:

- Tests share state across test cases.
- Components register metrics in a different registry from the one Actuator exposes.
- Static initializers run before configuration finishes.
- Multiple application contexts in the same JVM share state unexpectedly.
- The registry is not closed or cleaned up with the application lifecycle.

In Spring Boot, inject `MeterRegistry` or the appropriate registry bean. If using the direct Prometheus client, create a Spring-managed `PrometheusRegistry` bean and inject it into components; avoid the global default registry unless there is a clear reason.

## 16. Spring Boot Actuator Endpoint and Selected Registry

When using the Micrometer Prometheus registry, Spring Boot Actuator typically provides the `/actuator/prometheus` endpoint. This endpoint exposes data from the configured Micrometer registry.

Exposure example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Changing the registry dependency may preserve the endpoint path, but it does not guarantee identical output. Verify:

- Is the endpoint created and exposed?
- Does security policy still protect the endpoint?
- Do Prometheus scrape targets still use the right port/path?
- Are metric families and label schemas free of unintended changes?
- Is an old endpoint still being scraped in parallel?

If the direct client creates its own HTTP exporter, that exporter's endpoint does not automatically merge with the Actuator endpoint. Combining them into a single endpoint requires an explicit integration layer; do not open two servers on the same port or expect the Micrometer registry to automatically discover direct-client collectors.

## 17. Collisions When Mixing Micrometer and Direct Prometheus Client

An application might accidentally define the same metric in two APIs:

```java
// Micrometer
meterRegistry.counter("application.requests").increment();

// Direct Prometheus client
prometheusCounter.labelValues("GET").inc();
```

These two writes belong to two different registries. If both registries export the same metric family name and label schema to two endpoints, the backend may store both sources. If both are scraped and aggregated, totals are doubled.

If keeping the direct client temporarily while migrating to Micrometer:

1. Use distinct metric names during the transition or keep a single scrape source.
2. Separate endpoints/jobs and source labels.
3. Do not sum series from both sources in dashboards.
4. Decide which component owns the metric after migration.
5. Remove the old direct client instrumentation once parity is confirmed.
6. Inspect the dependency tree to remove unused modules.

The end goal is a single authoritative source for each metric's semantics, not merely a single library on the classpath.

## 18. Test the Registry Before and After Upgrading

A test suite should verify both the API level and the exposition level.

**API-level tests:**

- The metric is registered exactly once.
- Counters increment by the expected call count.
- Label names/values are correct.
- Timer count, total time, and histogram samples are accurate.
- A fresh registry is created per test.

Micrometer example:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderMetricsTest {

    @Test
    void incrementsPaidOrderCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        metrics.orderPaid();

        assertThat(
            registry.get("business.orders.paid").counter().count()
        ).isEqualTo(1.0);

        registry.close();
    }
}
```

The test above verifies Micrometer semantics but does not verify the Prometheus exporter. Add integration tests using an actual Prometheus registry.

**Exposition-level tests:**

- Call the scrape endpoint.
- Verify metric family names and types.
- Verify label names and label values.
- Verify histogram buckets, counts, and sums.
- Confirm removed old metrics do not appear on the new endpoint.
- Confirm a single operation does not produce two samples under the same metric identity.

Save a normalized exposition snapshot before upgrading for comparison. Do not compare timestamps or absolute counter values if two runs do not execute the exact same workload; compare schemas and results in reproducible test fixtures.

## 19. Compatibility Checks and Rollout

An upgrade path can be broken down into steps:

1. **Inventory:** find direct imports, registry artifacts, exporters, endpoints, and dashboards.
2. **Version alignment:** choose a compatible Spring Boot/Micrometer BOM and identify the client generation.
3. **Dependency change:** swap the registry artifact or direct client modules.
4. **Source migration:** modify source code only where the old API is used directly.
5. **Registration review:** verify metric names, labels, registry lifecycle, and collisions.
6. **Test:** run unit, integration, and exposition tests.
7. **Shadow comparison:** if needed, expose new output on a separate endpoint/job.
8. **Dashboard validation:** confirm rates, counts, histograms, and label schemas.
9. **Cutover:** switch Prometheus scrapes to the new endpoint.
10. **Cleanup:** remove old dependencies, exporters, and endpoints once no consumers remain.

Do not delete the old endpoint before checking Prometheus scrape configs, recording rules, alert rules, and dashboards. Conversely, do not allow both old and new endpoints to be aggregated indefinitely.

## 20. Common Errors When Switching Generations

| Symptom | Possible cause | Resolution |
|---|---|---|
| Compilation fails after upgrade | Remaining `io.prometheus.client.*` imports | Migrate to the new API or intentionally retain the simpleclient registry |
| Registry class not found | Using `CollectorRegistry` with the new client | Use `PrometheusRegistry` in the new direct API |
| Duplicate registration | Two components register the same metric family | Assign a single owner and share the meter |
| Metric disappears from Actuator | Direct client registry is not part of the Micrometer registry | Choose one integration path or a separate endpoint |
| Counter doubles | Two instrumentation paths scraped/aggregated together | Check registries, endpoints, jobs, and queries |
| Dashboards lose data | Metric name, suffix, or labels changed | Compare pre/post exposition and update queries |
| Histogram p95 shifts | Bucket boundaries or distribution semantics changed | Compare boundaries, count, sum, and queries |
| Tests interfere with each other | Global/default registry used | Create a separate registry for each test |
| Classpath contains both clients | Transitive dependency or parallel migration | Use dependencyInsight and identify owners |
| Exporter does not open endpoint | Missing corresponding server/integration module | Check exporter dependencies and lifecycle |

## 21. Checklist Before Completing Migration

- [ ] Identified whether code uses the Micrometer facade or direct Prometheus Java Client.
- [ ] Distinguished simpleclient 0.x from Prometheus Java Client 1.x.
- [ ] Registry artifact matches the selected client generation.
- [ ] Micrometer/Prometheus modules have synchronized version management.
- [ ] Checked dependency tree and libraries still referencing old packages.
- [ ] Migrated imports, registries, and builder APIs in direct client code.
- [ ] Reviewed metric names, types, help text, units, and label schemas.
- [ ] Each metric family has a single registration owner.
- [ ] No metrics registered on the request hot path.
- [ ] Global/default registry not unintentionally mixed with Spring-managed registry.
- [ ] Histograms, Summaries, buckets, and percentiles compared.
- [ ] Actuator endpoint or direct exporter verified.
- [ ] Not scraping identical data from two endpoints and summing them.
- [ ] Both API-level and exposition-level tests pass.
- [ ] Dashboards, alerts, and recording rules verified.
- [ ] Old dependencies and endpoints cleaned up after cutover.

Upgrading the Prometheus Java Client is more than changing package names. You must identify whether the application uses Micrometer or the direct client, select the right-generation registry, migrate registration patterns, and preserve the metric contract with Prometheus. Keep a single owner per metric family, register once in the application lifecycle, check labels/buckets, and compare exposition before switching scrape targets. Once migration is complete, business code should continue depending on Micrometer unless there is a compelling reason to couple directly to the Prometheus API.

## References

- [Prometheus Java Client](https://prometheus.github.io/client_java/) — new client documentation, registries, metric types, and exporters.
- [Prometheus Java Client migration guide](https://prometheus.github.io/client_java/migration/) — differences between simpleclient and the new-generation client.
- [Micrometer Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — configuring the Prometheus registry in Micrometer.
- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer integration and metrics endpoints.
- [Prometheus Data Model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, and time series.
