# Reading Actual Names and Tags by Version Instead of Guessing from Sample Dashboards

Spring Boot and Micrometer can automatically register numerous meters for the JVM, HTTP servers, datasources, caches, executors, and logging. These meters give applications operational telemetry right after integrating Actuator and a suitable registry. However, metric names, tags, and registration conditions depend on Spring Boot version, Micrometer version, libraries in use, server type, and application configuration.

A sample dashboard is only an illustration of presentation. Do not lift series names or tags verbatim from a sample dashboard and assume your current application emits the identical schema. The reliable approach is to check running dependencies, list meters in the registry, inspect the Actuator metrics endpoint, and verify actual exported backend payloads.

This lesson shows how to discover metric names and tags at runtime, distinguish Micrometer names from exporter-transformed names, read common built-in metric groups, and build dashboards grounded in the actual data of your exact version.

## 1. Why Can Names and Tags Differ Across Versions?

Built-in metrics are not a fixed list guaranteed across every Spring Boot application. A meter appears only when relevant conditions hold, such as:

- Dependencies providing the binder or instrumentation exist on the runtime classpath.
- The corresponding server or library type is actively used.
- The component is managed by Spring Boot or properly registered with instrumentation.
- The meter is not disabled by configuration or dropped by a `MeterFilter`.
- Enough activity occurred to create the meter—for instance, the first HTTP request has traversed the server.

When upgrading Spring Boot, the BOM may pull in a newer Micrometer version. Framework and integration library updates can change meter names, tags, route normalization, or export rules. Application-level customizers, observation conventions, common tags, and `MeterFilter` beans can also alter the final shape.

Therefore, distinguish three sources of truth:

1. **Version-specific documentation:** describes meters the framework version intends to provide and their conditions.
2. **Runtime `MeterRegistry`:** reveals meters actually registered in the current JVM.
3. **Backend exposition:** reveals series names, labels, and units after registry export transformations.

When a dashboard fails to render a metric, inspect these three sources in order instead of immediately concluding a binder is broken.

## 2. Distinguishing Micrometer Meter Names and Backend Series Names

Micrometer uses backend-agnostic meter names, typically dot-separated:

```text
http.server.requests
jvm.memory.used
process.uptime
```

During export, each registry applies a `NamingConvention` suited to its backend. For example, Prometheus typically converts dots to underscores and normalizes units:

| Micrometer Name | Possible Prometheus Series Name |
|---|---|
| `http.server.requests` | `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` |
| `jvm.memory.used` | `jvm_memory_used_bytes` |
| `process.uptime` | `process_uptime_seconds` |

These examples illustrate common export conventions. Exact names depend on meter type, base unit, registry, and version. A `Timer` may also export `_max` or `_bucket` when histograms are enabled; a `Counter` may receive backend-appropriate counter suffixes.

When calling the Actuator metrics endpoint, pass the Micrometer meter name, for example:

```text
/actuator/metrics/http.server.requests
```

When writing PromQL, use the actual Prometheus series name, for example:

```promql
rate(http_server_requests_seconds_count[5m])
```

Never take a transformed Prometheus name and pass it verbatim to `/actuator/metrics/{name}`, unless that happens to be the exact meter name registered in the registry.

## 3. Identifying Exact Spring Boot and Micrometer Versions

Before building dashboards, determine the Spring Boot and Micrometer versions resolved on the runtime classpath. Do not rely solely on versions declared directly in build files, as BOMs or dependency management may resolve different versions.

With Maven, inspect:

```bash
mvn dependency:tree -Dincludes=org.springframework.boot,io.micrometer
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
```

Check the registry in use—such as `micrometer-registry-prometheus`—and related Micrometer modules. When using the Spring Boot BOM, it is generally best to let the BOM manage compatible Micrometer versions.

You can log the Spring Boot version at startup:

```java
import org.springframework.boot.SpringBootVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class RuntimeVersionInfo {

    private static final Logger log =
        LoggerFactory.getLogger(RuntimeVersionInfo.class);

    public static void logSpringBootVersion() {
        log.info("Spring Boot version: {}", SpringBootVersion.getVersion());
    }
}
```

Version information helps match the right documentation and release notes. When JAR implementation-version metadata is missing or altered by packaging, the dependency report remains a reliable source of truth.

## 4. Discovering Registered Meters via MeterRegistry

The most direct way to see which meters exist in the current JVM is to iterate `MeterRegistry`. Each meter carries a `Meter.Id` containing name, tags, type, base unit, and description.

Example diagnostic bean for development environments:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.util.Comparator;

@Component
public class MeterInventory {

    private static final Logger log =
        LoggerFactory.getLogger(MeterInventory.class);

    private final MeterRegistry registry;

    public MeterInventory(MeterRegistry registry) {
        this.registry = registry;
    }

    public void logInventory() {
        registry.getMeters().stream()
            .sorted(Comparator.comparing(
                meter -> meter.getId().getName()
            ))
            .forEach(this::logMeter);
    }

    private void logMeter(Meter meter) {
        Meter.Id id = meter.getId();

        log.info(
            "meter name={}, type={}, baseUnit={}, tags={}, description={}",
            id.getName(),
            id.getType(),
            id.getBaseUnit(),
            id.getTags(),
            id.getDescription()
        );
    }
}
```

Invoke `logInventory()` after the application has processed representative traffic so lazily created meters appear as well. Results reflect meters existing at the moment the method runs; if invoked immediately at startup, some HTTP, cache, or executor meters may not exist yet.

Do not leave full-registry dumps running on every request in production. Meter counts can be large and logs can expose substantial operational detail. Restrict this to development, testing, or controlled diagnostic tasks.

## 5. Discovering Names and Tags via Actuator Metrics Endpoint

If the application includes Spring Boot Actuator, the `metrics` endpoint lets you list and inspect meters over HTTP.

Add the Actuator dependency if not yet present:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Expose the required endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

List meter names:

```bash
curl http://localhost:8080/actuator/metrics
```

Inspect a single meter:

```bash
curl http://localhost:8080/actuator/metrics/http.server.requests
```

The payload may include sections such as:

```json
{
  "name": "http.server.requests",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 42
    },
    {
      "statistic": "TOTAL_TIME",
      "value": 1.27
    },
    {
      "statistic": "MAX",
      "value": 0.18
    }
  ],
  "availableTags": [
    {
      "tag": "method",
      "values": ["GET", "POST"]
    },
    {
      "tag": "status",
      "values": ["200", "404"]
    }
  ]
}
```

This is an illustrative structural example; measurement counts, tag keys, and values depend on the meter and version. `availableTags` lists tag values currently observed by the endpoint, not an exhaustive list of every value that may appear in the future.

Filter by tag using one or more `tag` query parameters:

```bash
curl "http://localhost:8080/actuator/metrics/http.server.requests?tag=method:GET&tag=status:200"
```

Use this endpoint to verify canonical names and tags before writing backend queries. In production, restrict access to the metrics endpoint according to your application's security policy; metrics data can reveal internal state and traffic patterns.

## 6. Checking Exported Names and Tags via Prometheus

If the application uses the Prometheus registry, add the runtime dependency:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Expose the Prometheus endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Inspect the output:

```bash
curl http://localhost:8080/actuator/prometheus
```

Locate the target metric and record:

- Exact series name.
- Label names and observed value sets.
- Value unit.
- Suffixes such as `_count`, `_sum`, `_max`, `_bucket`.
- Whether histograms exist or only count/total are present.

For example, an HTTP Timer may export:

```text
http_server_requests_seconds_count{method="GET",status="200",...} 42
http_server_requests_seconds_sum{method="GET",status="200",...} 1.27
```

If histograms are enabled, `http_server_requests_seconds_bucket` series with an `le` label may also appear. Never assume buckets exist simply because a sample dashboard plots p95; confirm the endpoint actually exports buckets.

## 7. Common Built-in Metric Groups

The table below serves as a reference list of common meters in the Spring Boot/Micrometer ecosystem. It is not a guarantee that every application exposes every meter or tag listed. Always verify against the runtime of your exact running version.

| Group | Common Micrometer Meter Names | Common Tags | Conditions or Notes |
|---|---|---|---|
| JVM memory | `jvm.memory.used`, `jvm.memory.committed`, `jvm.memory.max` | `area`, `id` | JVM binder; `area` generally separates heap and non-heap, `id` identifies memory pool |
| Garbage collection | `jvm.gc.pause` | `action`, `cause` | Timer recording pauses; tags and categorization depend on JVM |
| JVM threads | `jvm.threads.live`, `jvm.threads.daemon`, `jvm.threads.peak`, `jvm.threads.states` | `state` on state-based meter | JVM binder |
| Process | `process.uptime`, `process.start.time`, `process.cpu.usage` | May have no tags or binder-specific tags | Depends on OS and process info source |
| System CPU | `system.cpu.usage`, `system.cpu.count` | Usually untagged | Values may be unavailable on some platforms |
| HTTP server | `http.server.requests` | Typically `method`, `status`, `outcome`, `exception`, `uri` | Requires server instrumentation; tags vary across MVC/WebFlux, conventions, and versions |
| HTTP client | `http.client.requests` | May include `clientName`, `method`, `status`, `outcome`, `uri`, `exception` | Depends on instrumented client and request creation |
| JDBC connections | `jdbc.connections.active`, `jdbc.connections.idle`, `jdbc.connections.max`, `jdbc.connections.min` | Often `name` | Depends on datasource instrumentation |
| HikariCP | `hikaricp.connections.active`, `hikaricp.connections.idle`, `hikaricp.connections.pending`, `hikaricp.connections.max` | Often `pool` | Present only with HikariCP and registered binder |
| Cache | `cache.gets`, `cache.puts`, `cache.evictions` | May include `cache`, `name`, `result` | Depends on cache provider and enabled cache statistics |
| Executor | `executor.active`, `executor.queued`, `executor.completed`, `executor.pool.size` | Often `name` | Present only for instrumented/bound executors |
| Logback | `logback.events` | `level` | Present only when using Logback and corresponding binder |

Tag names in this table are investigative starting points, not fixed contracts across every version. Meters may also be renamed by filters or carry additional tags from common tags.

## 8. Reading HTTP Server Metrics Accurately

HTTP server meters are typically `Timer` instances, offering count, total time, max, and histograms depending on configuration. The standard canonical name is `http.server.requests`.

Common useful tags:

- `method`: HTTP method such as `GET` or `POST`.
- `status`: HTTP status code.
- `outcome`: outcome group such as `SUCCESS`, `CLIENT_ERROR`, or `SERVER_ERROR`.
- `exception`: exception type or a value indicating no exception.
- `uri`: route template or normalized path.

Do not assume `uri` always holds the literal raw URL. Web instrumentation generally attempts to use route templates to keep cardinality low. Unmapped requests may receive a special fallback value or custom handling depending on framework/version.

To verify, send several representative requests:

1. A successful request.
2. A request returning 4xx.
3. A request returning 5xx if the test environment permits.
4. A request to a route with a path variable, such as `/orders/123`.

Then inspect Actuator's `availableTags` and series on the Prometheus endpoint. If every order ID produces a separate `uri` value, investigate route conventions and custom instrumentation before promoting the metric to production.

## 9. Reading JVM and Process Metrics

JVM metrics typically answer questions about heap, memory pools, garbage collection, and threads.

Examples:

- `jvm.memory.used`: memory currently used in a memory area/pool.
- `jvm.memory.max`: maximum limit if exposed by the JVM or pool.
- `jvm.gc.pause`: duration of recorded GC pauses.
- `jvm.threads.live`: live thread count at sampling time.
- `process.uptime`: how long the process has been running.
- `process.cpu.usage`: process CPU fraction if supplied by the platform.

When reading memory metrics, never arbitrarily sum all pools and compare against heap max without understanding whether pools can resize or represent different allocations. Use `area` and `id` tags to distinguish memory areas and pools. When comparing across environments, ensure consistent aggregation and units.

One metric lacking a useful value on a given OS does not necessarily mean the entire binder failed. Several process/system metrics depend on capabilities exposed by the JVM and OS.

## 10. Reading Datasource and Connection Pool Metrics

Datasource metrics help track active connections, idle connections, and pool bounds. Meter names depend on the datasource and connection pool binders.

With HikariCP, common meters carry the `hikaricp.connections` prefix, such as:

- `hikaricp.connections.active`: connections currently in use.
- `hikaricp.connections.idle`: connections currently idle.
- `hikaricp.connections.pending`: threads waiting to acquire a connection.
- `hikaricp.connections.max`: maximum connection limit.

The `pool` tag typically distinguishes pools. If an application has multiple datasources, inspect actual tags and values before aggregating.

Do not look at `active` alone and conclude a pool is starved. Cross-check `pending`, `max`, connection acquisition wait times, and request latency. A pool with high `active` and zero `pending` may still be operating normally.

## 11. Reading Cache and Executor Metrics

Cache metrics appear only if the cache implementation supports statistics and is configured for Micrometer observation. Meters like `cache.gets` can distinguish hits and misses via the `result` tag, while `cache` or `name` identifies the specific cache.

Executor metrics must be bound to managed or instrumented executors. Meters such as `executor.active`, `executor.queued`, and `executor.completed` help detect rising queues or saturated pools. The `name` tag is commonly used to distinguish executors.

If these meters are missing, check:

- Does the cache provider support statistics?
- Are cache statistics enabled?
- Is the executor managed by Spring and is a binder registered?
- Has the meter been initialized yet—for example, has cache or task activity occurred?
- Did a filter or enable/deny setting drop the meter?

## 12. Why Sample Dashboards Often Fail to Match an Application

A dashboard built for another system may assume:

- Metric names from a specific Spring Boot version.
- A Prometheus registry and specific naming conventions.
- Tag keys emitted by a custom observation convention.
- Histograms already enabled.
- A specific datasource, cache, or servlet container implementation.
- Common tags such as `application`, `service`, `cluster`, or `environment`.

If your application does not meet those assumptions, panels may stay blank or queries may capture only partial data. Never inject fake tags into metrics solely to make a sample dashboard work. Update queries to match your runtime schema, or align instrumentation if the dashboard is an organization-wide standard.

A reconciliation workflow:

| Step | Source | Question to Answer |
|---|---|---|
| 1 | Dependency tree | Which Spring Boot and Micrometer versions are running? |
| 2 | Version-matched docs | Are that binder and metric supported in this version? |
| 3 | `/actuator/metrics` | What are the current canonical names and available tags? |
| 4 | `/actuator/prometheus` | What are the actual series names, labels, and units? |
| 5 | PromQL | Do queries preserve exact tags and units? |
| 6 | Dashboard | Which metric schema does each panel assume? |

## 13. Common Tags, MeterFilter, and Conventions Can Alter Output

Even when the framework creates meters with default names and tags, an application can reshape them via configuration:

- `MeterRegistryCustomizer` can add common tags or customize the registry.
- `MeterFilter` can rename meters, drop tags, normalize tag values, or deny meters.
- Observation conventions can alter tags emitted for HTTP/client/server observations.
- Registry naming conventions transform names and units during export.

Example common tags:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "service", "order-service",
            "environment", "staging"
        );
    }
}
```

Common tags can appear on every meter, including built-in metrics. Consequently, tags visible on runtime endpoints can exceed the default tags listed in binder documentation.

When validating dashboards, compare the full label set after all customizers and filters have run. Do not rely solely on default documentation tag lists while overlooking application-specific configuration.

## 14. Checking a Meter That Exists Yet Has No Data

Distinguish three different scenarios:

1. **Meter not registered:** the name is absent from the Actuator metrics endpoint and registry inventory.
2. **Meter registered without observations:** the meter exists, yet count may be 0 or no matching samples have arrived.
3. **Meter exported yet query is wrong:** the series exists in the backend, yet the dashboard uses the wrong name, label, unit, or time range.

For HTTP request metrics, send a request before checking. For caches, perform get/put calls; for executors, run a task; for datasources, execute a query. Some binders create meters immediately at startup, while others create meters only once the component is exercised.

When querying Prometheus, distinguish a series that never existed from a series that exists with value 0. Those two cases require different handling in dashboards and alerts.

## 15. Controlling Tag Cardinality When Exploring Built-in Metrics

During discovery, inspect not just tag keys but also how many values each tag accumulates. A tag with a large value domain can generate excessive time series.

Tags that normally have finite value domains:

- HTTP method.
- HTTP status or outcome.
- JVM memory area and memory pool.
- Connection pool name.
- Executor name.
- Cache name.

Values requiring close scrutiny:

- Full URLs containing dynamic IDs.
- Request IDs or trace IDs.
- User IDs or tenant IDs with large counts.
- Exception names or messages embedding dynamic text.
- Filenames or SQL query strings changing continuously.

Use `availableTags` to inspect observed values and use backend metrics to monitor total series counts. If you need analytics over a high-cardinality dimension, prefer logs, traces, or a dedicated analytics store rather than turning every value into a metric tag.

## 16. Process for Building a Metric Inventory for an Application

Apply this workflow after every Spring Boot or Micrometer upgrade or instrumentation change:

1. Record the running Spring Boot, `micrometer-core`, and registry versions.
2. List meters via `MeterRegistry.getMeters()` both after startup and after representative traffic.
3. Pull the meter name list from `/actuator/metrics`.
4. For each key meter, inspect `measurements` and `availableTags`.
5. Check exported series names and labels on the backend exposition endpoint.
6. Record meter type, unit, tag keys, and example values.
7. Diff existing dashboards/alerts against the new inventory.
8. Review cardinality and active filters/customizers.
9. Update queries and test dashboards with live data.

An inventory can live in your project's operational docs along with application version and verification date. During upgrades, comparing before and after inventories quickly surfaces metric schema changes.

## 17. Sample Inventory Table

Use this template to document metrics that genuinely matter to the service:

| Field | Example |
|---|---|
| Spring Boot version | Version resolved from runtime dependencies |
| Micrometer version | Resolved `micrometer-core` version |
| Registry | Prometheus, JMX, or another registry |
| Meter name | `http.server.requests` |
| Meter type | Timer |
| Base unit | seconds |
| Tag keys | `method`, `status`, `outcome`, `uri`, `exception` |
| Exported series | `http_server_requests_seconds_count`, `_sum` |
| Histogram | Enabled/disabled; actual buckets |
| Cardinality | Observed tag combinations |
| Source | JVM binder, HTTP server observation, datasource binder, etc. |
| Verified at | Timestamp when inventory was verified |

Never copy sample rows into your inventory without verifying them in the running application. Clearly flag meters that did not appear or lacked data so others do not mistakenly assume they are active.

## 18. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Dashboard shows no data | Using backend name instead of canonical name, or wrong labels | Check both Actuator and the export endpoint |
| `/actuator/metrics` lacks meter | Missing binder/dependency, no activity yet, or meter denied | Check runtime classpath, binder conditions, and traffic |
| Actuator shows meter yet Prometheus lacks series | Missing registry, unexposed endpoint, or filtered at registry | Check registry dependency, endpoint config, and exposition |
| Tags differ from sample dashboard | Different Boot/Micrometer version or custom convention/filter | Inspect `availableTags` and actual `Meter.Id` |
| p95 query returns empty | Histograms disabled or wrong bucket metric name | Check `_bucket` series and distribution configuration |
| Too many series | High-cardinality tags or wide histogram buckets | Normalize tags and enable histograms selectively |
| Some meters missing on a specific OS | Binder cannot read platform telemetry | Check JVM/OS capabilities and version-matched docs |
| Dashboard breaks after upgrade | Names, tags, units, or naming conventions changed | Diff inventories before and after upgrade |

## 19. Checklist Before Trusting a Sample Dashboard

- [ ] Verified resolved Spring Boot and Micrometer versions.
- [ ] Confirmed registry and exporter exist on the runtime classpath.
- [ ] Listed actual meters via `MeterRegistry` or Actuator.
- [ ] Used canonical Micrometer names when querying Actuator metrics endpoint.
- [ ] Used actual exported series names when writing PromQL.
- [ ] Verified tag keys and values via `availableTags` or exposition output.
- [ ] Confirmed units, meter types, and export suffixes.
- [ ] Sent representative traffic or operations before concluding a meter is missing.
- [ ] Checked common tags, `MeterFilter` beans, and observation conventions.
- [ ] Confirmed histograms are actually exported before querying percentiles.
- [ ] Evaluated cardinality and avoided unique identifier tags.
- [ ] Cross-checked version-matched documentation after every upgrade.

Built-in metrics enable Spring Boot and Micrometer to expose operational telemetry for the JVM, HTTP, datasources, caches, executors, and more. Yet exact names and tags must be verified against your specific version and runtime configuration. Use dependency reports to identify versions, `MeterRegistry` and Actuator to discover canonical meters, and export endpoints to build dashboards matching your actual schema. This discipline prevents blank panels, unit mismatches, and unexpected cardinality spikes.

## References

- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — how Spring Boot configures and exposes metrics.
- [Spring Boot Metrics and Supported Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.supported) — supported metric groups and integration conditions.
- [Micrometer MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — accessing and managing meters inside a registry.
- [Micrometer Naming Conventions](https://docs.micrometer.io/micrometer/reference/concepts/naming.html) — naming conventions and backend transformations.
- [Prometheus Registry for Micrometer](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — exporting metrics to Prometheus.
