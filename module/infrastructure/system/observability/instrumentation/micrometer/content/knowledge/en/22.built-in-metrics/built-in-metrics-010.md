# Verifying Library or Framework Conditions to Confirm Metrics Are Actually Created

Micrometer and Spring Boot can automatically register many measurements from the JVM, HTTP servers, datasources, caches, executors, and integrated libraries. However, adding a dependency or enabling Actuator does not guarantee every meter will appear. Each built-in metric group is typically created only when classpath, bean, property, and application-type conditions are met.

To know whether a measurement is actually created, check both activation conditions and the running registry. The condition evaluation report explains why an auto-configuration or binder matched or did not match; `MeterRegistry` and Actuator endpoints prove whether the meter was actually registered. These two forms of evidence complement each other.

## 1. Through Which Layers Are Built-in Metrics Created?

A built-in measurement typically flows through the following chain:

~~~mermaid
flowchart TD
    A["Dependency on classpath"] --> B{"Matching auto-configuration?"}
    B -- "No" --> X["No binder / instrumentation created"]
    B -- "Yes" --> C{"Required beans and properties present?"}
    C -- "No" --> X
    C -- "Yes" --> D["Binder or instrumentation configured"]
    D --> E["Meter registered in MeterRegistry"]
    E --> F{"Data or measured operation occurred?"}
    F -- "Not yet" --> G["Meter may be absent or lack samples"]
    F -- "Yes" --> H["Actuator / exporter reads and publishes metric"]
~~~

This breaks down into four questions:

1. **Is the right library present?** Required classes and integration modules must be on the runtime classpath.
2. **Did the framework activate the integration?** Auto-configuration must satisfy class, bean, property, and application-type conditions.
3. **Was the meter registered?** The binder or instrumentation must execute against the active `MeterRegistry`.
4. **Has data been recorded and is the endpoint reachable?** Some meters appear only after the measured operation occurs; endpoints must also be exposed and accessible.

Do not collapse these four steps into a single assumption. For example, a dependency may be present while auto-configuration fails to match because a bean is missing. Conversely, a binder may be registered, yet no HTTP request has executed so the request meter has not appeared yet.

## 2. Classpath Conditions: Is the Library Actually Present?

Many integrations are guarded by conditions like `ConditionalOnClass`. Spring Boot applies the configuration only when required classes can be loaded from the runtime classpath.

Examples:

- JVM metrics require Micrometer binders and appropriate JVM APIs.
- HTTP server metrics require a supported web server stack and its instrumentation.
- Datasource metrics require a datasource and metadata or integration for the pool in use.
- Cache metrics require a cache abstraction/provider or cache manager supported by the binder.
- Third-party library metrics require the corresponding Micrometer integration module when packaged separately.

Having a dependency declared in a build file does not guarantee its classes are present at runtime. The dependency could be scoped to `test`, excluded, overridden by a version conflict, or omitted from the deployed artifact.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer --configuration runtimeClasspath
~~~

With Maven:

~~~bash
./mvnw dependency:tree -Dincludes=io.micrometer,org.springframework.boot
~~~

Inspect the runtime classpath of the module that actually runs the application, not just a library module holding instrumentation code. If a class exists on the compile classpath but is absent from the runtime classpath, auto-configuration may fail to activate at startup.

## 3. Bean Conditions: Does the Framework Have an Object to Measure?

Some auto-configurations create a binder only when an eligible bean already exists. This is how Spring Boot avoids emitting metrics for components the application does not use.

Examples:

| Component to Measure | Common Conditions |
| --- | --- |
| Datasource | A `DataSource` bean and a supported pool/provider exist |
| Cache | A `CacheManager` or compatible cache implementation exists |
| HTTP server | Application runs a supported web stack |
| Executor | An executor bean of an instrumentable type exists |
| HTTP client | A framework-instrumented client or builder exists |

Bean names and types matter. A library may sit on the classpath while the application never instantiates the corresponding bean, leaving the binder with no state source to read.

Common bean conditions include:

- `ConditionalOnBean`: configures only when the required bean already exists.
- `ConditionalOnMissingBean`: creates a default bean only if the application has not supplied an alternative.
- `ConditionalOnSingleCandidate`: matches only when one eligible candidate or one primary candidate exists.

Illustrative example of an auto-configuration:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnClass(DataSource.class)
class ExampleDataSourceMetricsConfiguration {

    @Bean
    @ConditionalOnBean(DataSource.class)
    @ConditionalOnMissingBean(DataSourcePoolMetrics.class)
    DataSourcePoolMetrics dataSourcePoolMetrics(DataSource dataSource) {
        return new DataSourcePoolMetrics(dataSource);
    }
}
~~~

This example shows how conditions combine; actual class names and implementations depend on your Spring Boot/Micrometer version. When troubleshooting a specific binder, read the condition evaluation report for the actual auto-configuration running.

### Replacement beans can cause default configurations not to match

If an application defines its own replacement bean, `ConditionalOnMissingBean` can suppress creation of the default bean. This is normally intentional to avoid two components managing the same state source.

For example, providing a custom `MeterBinder` or datasource metrics binder can cause the default auto-configuration to back off. In that case, identify which bean owns meter registration and confirm it registers the expected measurements.

## 4. Property Conditions: Does Configuration Allow Instrumentation?

Auto-configuration can depend on properties. Common conditions:

- `ConditionalOnProperty`: activates only when a property matches an expected value.
- Properties can enable/disable metric groups or exporters.
- Management settings can restrict exports, distributions, or specific instrumentation types.

Example of a custom configuration:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "app.metrics.queue",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false
)
class QueueMetricsConfiguration {
    // Declare the queue binder when app.metrics.queue.enabled=true.
}
~~~

This example property belongs to the application, not to Spring Boot's standard properties. When verifying built-in metrics, look up the exact property for your Spring Boot version and integration; never guess property names from meter names.

An important distinction:

- **Binder not created:** auto-configuration condition failed to match, so instrumentation was never registered.
- **Binder created but meter filtered:** the binder ran, yet a `MeterFilter` or enable/deny setting blocked the meter.
- **Not exported:** the meter exists in the registry, yet the registry/exporter or endpoint is not configured to expose it externally.

These three states produce different symptoms and must be checked separately.

## 5. Application Type and Web Stack Conditions

Not every Spring Boot application exposes the same set of metrics. A command-line application, a servlet web application, and a reactive web application have different runtime components.

Examples:

- HTTP server metrics are meaningful only when a server handles requests.
- Servlet instrumentation and reactive instrumentation may rely on different integrations.
- Client metrics depend on client type and how it was constructed.
- An application without a datasource will not have connection pool metrics.

When using `WebClient` or `RestTemplate`, creating clients via Boot-managed builders is usually essential for instrumentation to apply. Instantiating clients directly via constructors or custom factories can bypass framework customizers.

Illustrative example:

~~~java
@Configuration
class ClientConfiguration {

    @Bean
    RestTemplate partnerRestTemplate(RestTemplateBuilder builder) {
        return builder.build();
    }
}
~~~

Using a Spring Boot–customized builder allows the client to receive built-in observation customizers. If you construct a standalone `RestTemplate`, do not assume it gets the same instrumentation automatically. Verify actual client configuration and inspect meters after sending a request.

## 6. Common Built-in Metric Groups and Creation Conditions

Exact meter names and conditions vary across Spring Boot, Micrometer, web stacks, and pool libraries. The table below points to what to inspect.

| Group | Common Example Meter Names | Conditions to Verify |
| --- | --- | --- |
| JVM | `jvm.memory.used`, `jvm.threads.live`, `jvm.gc.pause` | JVM binders bound to registry |
| Process/system | `process.uptime`, `system.cpu.usage` | Corresponding system binders and runtime read permissions |
| HTTP server | `http.server.requests` | Supported web server, observation/metrics auto-configuration, and requests passing through server |
| Datasource | `jdbc.connections.active`, `jdbc.connections.idle` | `DataSource` bean, pool metadata, and matching binder |
| Cache | `cache.gets`, `cache.puts` | `CacheManager`/provider and instrumented caches |
| Executor | `executor.active`, `executor.queued`, `executor.pool.size` | Executor bean of supported type and bound |
| HTTP client | `http.client.requests` | Client created via instrumented integration/builder |

Do not treat this table as a list of meters guaranteed to exist in every project. A meter may be absent because the application does not use that component, the binder is unconfigured, or names/semantics changed across versions.

## 7. JVM Metrics: Checking Binders and Registry

JVM metrics are generally supplied by Micrometer binders. Common meters include:

- `jvm.memory.used` and `jvm.memory.max`: memory by memory area.
- `jvm.threads.live`: current thread count.
- `jvm.classes.loaded`: loaded class count.
- `jvm.gc.pause`: duration or events tied to garbage collection.

If the JVM group is missing:

1. Check that `micrometer-core` is on the runtime classpath.
2. Check which registry Spring Boot/Micrometer binds JVM binders to.
3. Check whether a `MeterFilter` blocks the `jvm` prefix.
4. Confirm you are inspecting the right application context and `MeterRegistry`.
5. Look up canonical names via Actuator Metrics.

JVM binders do not need HTTP requests to record baseline state values, though the export endpoint must still be reachable. Certain measurements update only when the corresponding JVM activity occurs, such as garbage collection.

## 8. HTTP Server Metrics: Requests Must Pass Through the Server

HTTP server metrics are recorded when requests traverse server instrumentation. Application startup success and an exposed metrics endpoint do not by themselves guarantee the request meter already exists.

Verification steps:

1. Confirm the application is a web application running a supported server.
2. Confirm Actuator/Micrometer observation integration is present.
3. Send a request to an application endpoint.
4. Check `http.server.requests` in Actuator Metrics.
5. If using Prometheus, check the normalized name in the exposition output.

Example:

~~~bash
curl http://localhost:8080/actuator/health
curl http://localhost:8080/actuator/metrics/http.server.requests
~~~

Meter names may appear only after the first request. If requests travel through a proxy, gateway, or handler path bypassing the expected server instrumentation, they may not appear in that meter.

Tags like `method`, `status`, `outcome`, and `uri` help analyze requests. URIs are normally normalized into route templates; avoid tagging raw URLs with dynamic IDs, as that explodes cardinality.

## 9. Datasource Metrics: Checking the Connection Pool Type

Datasource metrics generally depend on `DataSource` and the pool implementation. Spring Boot/Micrometer extract metadata from supported pools to expose metrics like active, idle, max, and min connections.

Things to verify:

- Is the `DataSource` actually registered as a bean in the `ApplicationContext`?
- Does the `DataSource` use HikariCP, Tomcat JDBC Pool, DBCP2, or another pool?
- Is the corresponding pool support module on the runtime classpath?
- Does the pool expose the metadata/getters required by the binder?
- Does any `MeterFilter` block `jdbc` meters or related prefixes?

Example checking a meter after startup:

~~~java
Gauge active = registry.find("jdbc.connections.active")
    .tag("name", "dataSource")
    .gauge();
~~~

Actual tags depend on configuration and version. In tests, avoid hard-coding unverified tags; inspect `availableTags` in Actuator or list `Meter.Id` entries in the registry first.

If the application constructs `DataSource` instances outside the `ApplicationContext` or creates multiple pools dynamically, default auto-configuration may miss them. In that case, register binders explicitly or adjust bean creation.

## 10. Cache and Executor Metrics: Having a Bean Is Not Enough

Cache metrics depend on the cache manager, provider, and how binders access individual caches. Having a cache manager without instrumented caches—or before caches are created—can yield fewer meters than expected.

Executor metrics depend on the executor implementation. An executor created with `Executors.newFixedThreadPool()` and stored in a field will not automatically be bound like a Spring-recognized executor bean. For built-in metrics, use supported bean/integration types or register a custom `MeterBinder`.

For executors, meaningful indicators typically include:

- `active`: threads currently executing.
- `queued`: tasks currently waiting.
- `pool size`: current threads in the pool.
- `completed`: total completed tasks, if exposed by the implementation.

When verifying, ensure you inspect the exact executor to which the application actually submits tasks. If multiple executors exist, meters are typically distinguished by `name` or executor name tags.

## 11. Condition Evaluation Report Explains Why Configurations Match or Fail

Spring Boot can output an auto-configuration condition evaluation report. Run the application with debug logging:

~~~bash
./gradlew bootRun --args='--debug'
~~~

Or when running a JAR:

~~~bash
java -jar app.jar --debug
~~~

In the logs, locate `CONDITIONS EVALUATION REPORT`. The report groups entries into:

- Positive matches: conditions that matched.
- Negative matches: conditions that did not match.
- Exclusions: excluded auto-configurations.
- Unconditional classes: configurations without standard conditions.

When a built-in metric is absent, search for the corresponding auto-configuration or binder class name. Negative matches usually explain why: missing class, missing bean, disabled property, or mismatched application type.

The condition report explains configuration decisions only. It does not prove meters were registered or exporters delivered data. Even after conditions match, inspect the bean/binder and `MeterRegistry`.

## 12. Inspecting Conditions via the Actuator Conditions Endpoint

If the application includes Actuator and the Conditions endpoint is enabled, you can visit:

~~~text
/actuator/conditions
~~~

This endpoint displays condition evaluation results from the `ApplicationContext`. To expose it:

~~~properties
management.endpoints.web.exposure.include=health,metrics,conditions
~~~

The `conditions` endpoint is a sensitive diagnostic tool because it reveals class names, bean names, and internal application structure. Expose it only in protected admin environments; never expose it publicly.

If the endpoint returns 404 or is unavailable, check Actuator dependencies, exposure settings, management port/path, and security rules. Do not mistake a hidden endpoint for a failed auto-configuration match.

## 13. Verifying Meters Are Actually Registered

After the condition report shows auto-configuration matched, inspect the registry:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsDiagnostics {

    @Bean
    ApplicationRunner listMeters(MeterRegistry registry) {
        return args -> registry.getMeters().stream()
            .map(Meter::getId)
            .sorted(java.util.Comparator.comparing(Meter.Id::getName))
            .forEach(id -> System.out.println(
                id.getName() + " " + id.getTags()
            ));
    }
}
~~~

Use this snippet only temporarily in development or testing; avoid printing the full meter list in production where lists may be huge or tags may contain data unsuitable for logs.

You can query a specific meter:

~~~java
Meter meter = registry.find("jvm.memory.used").meter();
if (meter == null) {
    // Meter has not been registered in this registry.
}
~~~

If the meter is missing, step back and inspect binders, conditions, and filters. If the meter exists in the registry yet is missing from the Prometheus endpoint, inspect registry exporters, endpoint exposure, and naming rules.

## 14. Actuator Metrics Endpoint as Application-Layer Evidence

Generic endpoint:

~~~text
GET /actuator/metrics
~~~

Lists meter names managed by the registry and visible to Actuator. Inspect a specific meter:

~~~text
GET /actuator/metrics/jvm.memory.used
~~~

Filter by tag:

~~~text
GET /actuator/metrics/http.server.requests?tag=method:GET
~~~

Responses include `measurements` and `availableTags` depending on the meter. If a name is absent from the list, the meter was not registered or belongs to a different registry than the one the endpoint reads.

Some meters register lazily upon first activity. Therefore, for HTTP, cache, or client metrics, trigger a representative operation before concluding a binder is broken.

## 15. Distinguishing Uncreated, Filtered, and Unexported Meters

| State | Condition Report | Registry | Endpoint/Export |
| --- | --- | --- | --- |
| Auto-configuration did not match | Negative match present | No meter from that binder | No data |
| Binder not created due to missing bean/property | Related condition did not match | No corresponding meter | No data |
| Meter denied by `MeterFilter` | Auto-configuration may still match | Meter not registered or denied | No data |
| Meter registered but no activity yet | Condition may match | Meter may hold initial value or remain uncreated depending on instrumentation | Sample may be missing or count 0 |
| Meter in registry yet absent from exporter | Condition and binder may both match | Meter present | Check registry type, naming, filter, and endpoint |
| Endpoint unreachable | Does not reflect conditions | Meter may still exist | Check exposure, port, path, and security |

This table helps choose the right investigative step. Do not tweak dependencies if the issue is merely endpoint exposure; conversely, do not merely open endpoints if the binder was never created.

## 16. Checking MeterFilter and Enable/Deny Configuration

A `MeterFilter` can deny, rename, add tags to, or cap meters. Thus auto-configuration can match while the meter still fails to appear in the registry.

Example denying a prefix:

~~~java
registry.config().meterFilter(
    MeterFilter.denyNameStartsWith("jvm.")
);
~~~

Here the JVM binder may still be instantiated, yet meters starting with `jvm.` are rejected upon registration. The condition report will not necessarily indicate an auto-configuration failure because filtering occurs at the `MeterRegistry` layer.

Spring Boot also provides properties to configure metrics enable/disable and distributions. Syntax, precedence, and scope depend on version. Consult configuration metadata for your exact dependency; do not assume a meter enable/disable property toggles auto-configuration or binder beans.

## 17. Testing Auto-Configuration Conditions

With Spring Boot, `ApplicationContextRunner` tests conditions without booting the full application:

~~~java
import io.micrometer.core.instrument.binder.MeterBinder;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import static org.assertj.core.api.Assertions.assertThat;

class QueueMetricsAutoConfigurationTest {

    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(QueueMetricsConfiguration.class);

    @Test
    void createsBinderWhenEnabled() {
        contextRunner
            .withPropertyValues("app.metrics.queue.enabled=true")
            .withBean(JobQueue.class, JobQueue::new)
            .run(context -> {
                assertThat(context).hasSingleBean(MeterBinder.class);
            });
    }

    @Test
    void doesNotCreateBinderWhenDisabled() {
        contextRunner
            .withPropertyValues("app.metrics.queue.enabled=false")
            .withBean(JobQueue.class, JobQueue::new)
            .run(context -> {
                assertThat(context).doesNotHaveBean(MeterBinder.class);
            });
    }
}
~~~

This example demonstrates testing an application auto-configuration. For Spring Boot auto-configurations, pass the exact auto-configuration class into the runner and supply or omit beans/properties to exercise each condition branch.

Verify at least:

- Presence/absence of integration modules on the classpath.
- Presence/absence of source beans.
- Enable/disable properties.
- Whether custom beans cause `ConditionalOnMissingBean` not to match.
- Whether the binder actually registers meters into the registry.
- Whether `MeterFilter` blocks meters as expected.

## 18. Integration Tests Confirming Built-in Metrics

Unit tests on conditions cannot replace tests with a real `ApplicationContext`. Use `@SpringBootTest` to verify binders and meters:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class BuiltInMetricsIntegrationTest {

    @Autowired
    MeterRegistry registry;

    @Test
    void registersJvmMemoryMetric() {
        assertThat(registry.find("jvm.memory.used").gauge())
            .isNotNull();
    }
}
~~~

Concrete tests must use your project's real dependencies and auto-configuration. For HTTP metrics, send a request before checking the meter. For datasource/cache/executor metrics, ensure the corresponding beans exist and trigger relevant operations if meters register lazily.

To validate Prometheus exports, use `PrometheusMeterRegistry` or test the HTTP endpoint `/actuator/prometheus`. `SimpleMeterRegistry` validates in-memory meter logic only; it does not prove naming conventions or exporters work.

## 19. Troubleshooting Workflow When a Built-in Metric Is Missing

Execute in order:

1. Identify the expected canonical name and instrumentation group.
2. Check dependencies and the application's runtime classpath.
3. Confirm application type and web/client stack compatibility.
4. Check source beans such as `DataSource`, `CacheManager`, `Executor`, or HTTP clients.
5. Enable the debug condition report or inspect the Conditions endpoint in a safe environment.
6. Look up positive/negative matches for the relevant auto-configuration.
7. Verify the binder bean exists and was bound to the target registry.
8. Inspect `MeterFilter` beans and enable/deny properties.
9. Trigger a business operation to emit samples if instrumentation registers lazily.
10. Look up the canonical name via `/actuator/metrics`.
11. Check exposition via `/actuator/prometheus` or the corresponding exporter.
12. Verify endpoint exposure, management port/path, and security rules.

Gathering evidence at each layer pinpoints the exact cause instead of blindly adding dependencies or enabling properties by trial and error.

## 20. Checklist Before Concluding Metrics Are Created

- [ ] Integration dependencies are present on the runtime classpath.
- [ ] Appropriate auto-configuration classes are imported and not excluded.
- [ ] Classpath, bean, property, and application-type conditions match.
- [ ] Binder or instrumentation bean is instantiated.
- [ ] Binder is bound to the right `MeterRegistry`.
- [ ] No `MeterFilter` or enable/deny property blocks the meter.
- [ ] Triggering operation executed if meters register lazily.
- [ ] Meter appears in `registry.getMeters()` or Actuator Metrics.
- [ ] Name and tags match expectations.
- [ ] Exporter and endpoint are configured, exposed, and reachable.
- [ ] Integration tests verify the export path when backend delivery must be validated.

Built-in metrics appear only when library or framework conditions are met and instrumentation actually registers meters into the registry. Condition reports explain why auto-configuration ran or backed off; inspecting `MeterRegistry` and endpoints confirms the final outcome. Separating dependencies, conditions, binders, filters, and export makes diagnosing missing measurements clear and repeatable.
