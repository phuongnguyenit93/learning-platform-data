# Missing Metrics Due to Missing Registry or Auto-Configuration

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between errors caused by a missing MeterRegistry, a missing ObservationRegistry, a missing observation handler, and a missing exporter/Actuator endpoint.
2. Understand the role of Spring Boot auto-configuration and the classpath/bean/property conditions that prevent metrics from being created.
3. Verify whether Spring AI VectorStore emits an Observation and whether that Observation is converted into a meter.
4. Check dependencies, active profiles, properties, bean overrides, and registry configuration according to the exact version.
5. Use Actuator, Prometheus, and a controlled probe to identify which layer is dropping data.
6. Write tests to detect regressions when upgrading Spring Boot, Spring AI, Micrometer, or changing auto-configuration.

## 1. Symptom: The Application Runs, but No Metrics Appear

A Spring AI application calls VectorStore successfully. The logs show no exceptions and the RAG answers are still correct, yet no vector query metrics appear on the dashboard. One of several situations may be occurring:

- The code has not emitted an Observation.
- The Spring AI adapter in use does not instrument that operation, or instrumentation is disabled.
- An Observation is created, but ObservationRegistry has no handler to convert the Observation into a meter.
- There is no suitable MeterRegistry to receive the meter.
- The meter exists in the registry, but there is no exporter or scrape endpoint.
- The Actuator endpoint exists, but is not exposed, is blocked by security, or Prometheus is scraping the wrong target.
- The metric has a different name or tag than expected, is filtered out, or belongs to a different profile.
- The operation has not run within the observation window, or data is obscured by sampling/aggregation.

**The absence of metrics on a dashboard does not prove that VectorStore is not emitting telemetry.** You must inspect every hop from code to backend.

### 1.1. Metric Path Map

~~~mermaid
flowchart TD
  A["VectorStore operation"] --> B["Spring AI Observation"]
  B --> C["ObservationRegistry"]
  C --> D["MeterObservationHandler"]
  D --> E["MeterRegistry"]
  E --> F["Exporter / registry integration"]
  F --> G["Actuator endpoint or scrape"]
  G --> H["Prometheus / metrics backend"]
  H --> I["Dashboard / alert"]
  B -.-> T["Tracing ObservationHandler"]
  T --> X["Tracing exporter"]
  C -.-> N["Custom ObservationRegistry"]
  N -.-> Z["Handlers may be missing"]
  E -.-> M["Meter exists but no exporter"]
  G -.-> P["Endpoint hidden or protected"]
~~~

Each component has its own responsibility. An application can have traces without metrics, or have metrics in-process without exporting them. Installing a tracing exporter does not automatically prove that MeterRegistry and a metrics exporter are also configured.

### 1.2. Four Irreplaceable Components

| Component | Role | Sign When Missing |
|---|---|---|
| **ObservationRegistry** | Receives and coordinates Observations emitted by Spring AI/application | Observations are not recorded through the expected registry |
| **ObservationHandler** | Handles Observation lifecycle; meter handler converts Observations into meters, tracing handler creates spans | Observations exist, but no corresponding meters or traces |
| **MeterRegistry** | Stores meters/counters/timers in-process | Nowhere to receive metric measurements |
| **Exporter / Actuator endpoint** | Publishes data to external systems or a scrape endpoint | Meters may exist in-process, but nothing appears on the dashboard |

An ObservationRegistry is not a MeterRegistry. Likewise, a MeterRegistry does not automatically guarantee every Observation is converted into a Timer/Counter; a suitable handler is required.

## 2. Understanding Spring Boot Auto-Configuration

Spring Boot configures many components based on classpath, properties, environment, and existing beans. Auto-configuration commonly uses conditions such as:

- Presence or absence of a class on the classpath.
- Presence or absence of a bean of the same type.
- Whether a property is enabled or disabled.
- Whether the application is running in a matching context/profile.
- Whether auto-configuration has not been excluded or replaced.

Therefore, with the exact same source code, two deployments with different dependencies or profiles can produce different metrics setups.

### 2.1. Dependencies to Check

In a Spring Boot application, the commonly involved dependency groups are:

| Dependency / Group | Purpose |
|---|---|
| Spring Boot Actuator | Provides management endpoints and metrics integration |
| Micrometer Observation | ObservationRegistry and Observation APIs |
| Micrometer Core | MeterRegistry, Timer, Counter, and meter primitives |
| Micrometer registry implementation | Exports metrics to Prometheus or the corresponding backend |
| Spring AI VectorStore starter/adapter | Provides the VectorStore implementation and version-specific observability integration |
| JDBC / datasource instrumentation (if used) | Observes client/database operations at the JDBC layer |
| Tracing bridge/exporter (if traces are needed) | Converts Observations into spans and exports traces |

In a typical Spring Boot starter setup, part of the Micrometer dependencies may already be pulled in transitively. Do not manually add multiple Micrometer versions to fix errors. Use Spring Boot dependency management and a compatible Spring AI BOM, then inspect the dependency tree when conflicts occur.

### 2.2. Maven Example

Minimal example for a Spring Boot application using Actuator and Prometheus:

~~~xml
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

    <!-- Project's Spring AI VectorStore starter/adapter -->
</dependencies>
~~~

The snippet above only illustrates dependencies related to Actuator and Prometheus; you must keep the exact VectorStore starter and dependency management used in your project. The Spring AI starter name depends on the backend—there is no single generic VectorStore artifact for all providers.

### 2.3. Gradle Example

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Add the Spring AI VectorStore starter/adapter for the backend in use.
}
~~~

Do not pin `micrometer-core`, `micrometer-observation`, and registry versions individually if the Spring Boot BOM already manages them, unless there is a verified compatibility reason. A registry version misaligned with Micrometer Core can cause initialization failures, `NoSuchMethodError`, or auto-configuration not behaving as expected.

### 2.4. Inspecting the Dependency Tree

With Maven:

~~~bash
mvn dependency:tree
~~~

You can filter for Micrometer/Actuator using a plugin or pipe appropriate for your shell. With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Check:

- `spring-boot-starter-actuator` is present if management endpoints are needed.
- Compatible Micrometer Core/Observation are present.
- A registry implementation is present if metrics need to be exported to Prometheus or a specific backend.
- The right Spring AI VectorStore adapter is present.
- Multiple different Micrometer versions are not pulled into runtime.
- The dependency is not only in `test` scope when the production application needs it.

## 3. Distinguishing ObservationRegistry from MeterRegistry

This is the most common source of confusion.

### 3.1. ObservationRegistry Coordinates Events

Spring AI emits an Observation around an operation such as a VectorStore query. An Observation contains lifecycle and context, for example:

- Operation name.
- Low-cardinality key values.
- High-cardinality key values.
- Start/stop and error.

An Observation only becomes a metric when a suitable handler processes it.

### 3.2. MeterRegistry Stores Meters

MeterRegistry holds meters such as:

- Counter: number of times an event occurs.
- Timer: measurement count and total duration, optionally with a histogram.
- DistributionSummary: distribution of values such as number of documents returned.
- Gauge: observed value at a point in time.

A custom counter can be registered directly with MeterRegistry without going through ObservationRegistry.

### 3.3. MeterObservationHandler Connects the Two Systems

In Micrometer, a meter handler can translate Observation lifecycles into meters. Spring Boot auto-configuration normally sets up these components when conditions match. If the application creates its own ObservationRegistry or replaces metrics configuration, verify whether the handler has been registered.

An easy mistake to make:

~~~java
@Bean
ObservationRegistry observationRegistry() {
    return ObservationRegistry.create();
}
~~~

A custom bean can cause default auto-configuration to back off due to a `ConditionalOnMissingBean` condition. The newly created registry here does not automatically include all handlers that Spring Boot configures for the application. As a result, code may still invoke Observations while having no meter handler or tracing handler.

**In a Spring Boot application, prefer using the ObservationRegistry provided by Boot.** Only create a registry yourself when you genuinely need an independent registry and proactively configure all required handlers.

### 3.4. Standalone Example with MeterObservationHandler

If running Micrometer outside Spring Boot, you can wire the registry and meter handler explicitly:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class ObservationMeterProbe {
    public static void main(String[] args) {
        var meters = new SimpleMeterRegistry();
        var observations = ObservationRegistry.create();

        observations.observationConfig()
                .observationHandler(
                        new DefaultMeterObservationHandler(meters));

        Observation.createNotStarted(
                        "app.telemetry.observation.probe", observations)
                .lowCardinalityKeyValue("outcome", "success")
                .observe(() -> {
                    // Test work.
                });

        var timer = meters.find(
                "app.telemetry.observation.probe").timer();
        if (timer == null || timer.count() != 1) {
            throw new IllegalStateException(
                    "Observation was not converted into a meter");
        }
    }
}
~~~

This is a standalone example to illustrate the Observation → meter wiring. In Spring Boot, do not create an additional separate registry like this just to replace the auto-configured registry; use the injected bean or write a dedicated test context.

## 4. Verifying Spring AI VectorStore Emits an Observation

Spring AI provides observations for VectorStore operations, typically named:

~~~text
db.vector.client.operation
~~~

The operation name can be `query`, `add`, `delete`, or an operation supported by the adapter. Attributes may include backend system, operation name, collection/namespace, and query details depending on the implementation/version.

### 4.1. Not Every Code Path Creates the Same Observation

Check the following points:

1. Is the application actually calling Spring AI's VectorStore, or calling the backend's SDK directly?
2. Does the adapter in use support Observation in that exact version?
3. Is the specific operation instrumented? Query and batch/indexing may go through different code paths.
4. Is Observation disabled by a property, custom configuration, or convention?
5. Is the application injecting the Spring-managed ObservationRegistry?
6. Is there a meter handler receiving the Observation?

If the code calls the database SDK directly, Spring AI VectorStore observations will not appear around that call automatically. In that case, you need SDK/JDBC instrumentation or a business Observation at the service boundary.

### 4.2. Try a Minimal Operation

Run an actual query operation in a test environment:

~~~java
var request = SearchRequest.builder()
        .query("Fixture question containing no real data")
        .topK(3)
        .build();

var documents = vectorStore.similaritySearch(request);
~~~

After calling it, check the exported meter name and tags. Do not assume every version produces the exact same tag set. Use the metrics endpoint to discover the actual meters.

### 4.3. Separating Observability Errors from VectorStore Errors

| Result | Meaning |
|---|---|
| Query succeeds, no Observation | The adapter may not instrument it or Observation is disabled |
| Observation exists, no meter | Check MeterObservationHandler and MeterRegistry |
| Meter exists in registry, not visible on endpoint | Check exporter/Actuator exposure |
| Endpoint shows meter, not in Prometheus | Check scrape target, path, network, and scrape errors |
| Prometheus has series, dashboard does not | Check query, label filters, time range, and datasource |
| Query fails before entering adapter | Do not expect a completed query operation; inspect error path and instrumentation behavior |

An empty query that completes can still produce a meter. Zero returned documents does not mean the meter does not exist.

## 5. Checking Auto-Configuration and Actual Beans

### 5.1. Enable the Condition Evaluation Report

Start the application with the debug condition report:

~~~bash
java -jar app.jar --debug
~~~

Look for relevant auto-configurations:

- Metrics/Micrometer.
- Actuator endpoints.
- Prometheus registry exporter.
- Observation.
- Datasource/pool metrics.

The condition evaluation report shows which auto-configurations matched or did not match and which condition failed. This is how you find the root cause when a bean is not created due to missing classpath classes, properties, or another existing bean.

### 5.2. Check the Conditions Endpoint

If the Actuator `conditions` endpoint is exposed and permissions allow, you can view:

~~~text
/actuator/conditions
~~~

This endpoint provides runtime condition report information. Do not expose diagnostics endpoints broadly in production; restrict them using network policy and Spring Security.

### 5.3. Inspect Beans in the ApplicationContext

A diagnostic runner can confirm that key beans exist:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TelemetryBeanDiagnostics {
    @Bean
    ApplicationRunner reportTelemetryBeans(
            ApplicationContext context,
            MeterRegistry meters,
            ObservationRegistry observations) {
        return args -> {
            System.out.println("MeterRegistry: "
                    + meters.getClass().getName());
            System.out.println("ObservationRegistry: "
                    + observations.getClass().getName());
            System.out.println("MeterRegistry bean names: "
                    + String.join(", ",
                    context.getBeanNamesForType(MeterRegistry.class)));
            System.out.println("ObservationRegistry bean names: "
                    + String.join(", ",
                    context.getBeanNamesForType(
                            ObservationRegistry.class)));
        };
    }
}
~~~

This snippet only diagnoses bean existence and types. It does not prove handlers are registered or the exporter is working. Do not log the entire bean graph or configurations containing secrets into production logs.

If injecting MeterRegistry or ObservationRegistry fails right at startup, that is a sign of a dependency/auto-configuration/bean definition issue that must be resolved before checking metric names.

## 6. Configuring Actuator and Prometheus

Having a MeterRegistry in-process does not mean an HTTP endpoint publishes the meters.

### 6.1. Expose Metrics Endpoints

Example Actuator configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - info
          - metrics
          - prometheus
~~~

The exposed endpoint list must comply with security policy. Do not expose all endpoints just for debugging. If an endpoint is blocked by a security filter, reverse proxy, or network policy, scrape requests can receive 401/403/404 even while MeterRegistry is still working.

### 6.2. Check the Metrics Endpoint

Open:

~~~text
GET /actuator/metrics
~~~

The endpoint typically lists existing meter names. Then query a specific meter:

~~~text
GET /actuator/metrics/db.vector.client.operation
~~~

The actual name depends on the convention and version. If a meter name has special characters or the exporter normalizes names, use the name listed by the endpoint instead of guessing.

The Actuator metrics endpoint is a diagnostic endpoint, not the Prometheus scrape protocol. It may return a snapshot/summary of in-process meters.

### 6.3. Check the Prometheus Endpoint

Once the Prometheus registry implementation has been added, check:

~~~text
GET /actuator/prometheus
~~~

Search for metrics related to VectorStore. Micrometer names may be normalized into underscore format in Prometheus. For example, a dot-separated observation name may be exported as a different metric name depending on the naming convention/exporter.

If `/actuator/metrics` has the meter but `/actuator/prometheus` does not, check:

- Is the Prometheus registry dependency on the runtime classpath?
- Was the registry created by Spring Boot and attached to the composite registry?
- Is the exporter disabled by a property?
- Is the meter denied or renamed by a MeterFilter?
- Is the metric filtered out by exporter configuration or naming convention?

### 6.4. Check Prometheus Scrape

In Prometheus, inspect target status and scrape errors. Check:

- Target URL/host/port are correct.
- Path is `/actuator/prometheus`.
- Target is UP.
- Scrape HTTP status succeeds.
- Scrape interval and time range are appropriate.
- Network/security allows Prometheus access.
- Not scraping the wrong instance or environment.

If the endpoint returns the right metrics but the target is DOWN, the problem lies between Prometheus and the application, not Spring AI Observation.

## 7. Analyzing Properties, Profiles, and Overridden Configuration

### 7.1. Check Environment-Specific Configuration

An application may have:

- `application.yml`
- `application-dev.yml`
- `application-staging.yml`
- `application-prod.yml`
- Environment variables.
- Command-line arguments.
- Config server or mounted config.

The final value depends on Spring Boot's configuration property source precedence. Do not read only the default file and conclude which property is in effect.

Inspect active profiles and bound property values safely. Avoid printing the entire Environment because it may expose credentials.

### 7.2. Properties That Disable Observation

Some components have dedicated properties to enable/disable observations or control content capture. Property names and defaults can change across Spring AI versions. You should:

1. Read the reference documentation for the exact Spring AI version in dependency management.
2. Search for properties with the prefix of the component under investigation.
3. Check whether a profile/environment overrides it to `false`.
4. Check whether a custom ObservationConvention/Filter drops or alters data.
5. Execute a test operation and observe the actual span/meter.

Do not copy properties from another Spring AI version without verifying. In particular, a property disabling response content logging only controls payload capture; it does not necessarily disable or enable all metrics.

### 7.3. Custom Beans Causing Auto-Configuration to Back Off

Common scenarios:

- Declaring a custom `ObservationRegistry` without registering meter/tracing handlers.
- Declaring a custom `MeterRegistry` without attaching the desired exporter.
- Creating a `SimpleMeterRegistry` in production, leaving metrics in memory only.
- Excluding an auto-configuration class to work around another error.
- Using `@TestConfiguration` or a test slice that replaces the registry.
- Creating multiple ApplicationContexts so application code and endpoints read different registries.

If there is a custom bean, check the condition report to see which auto-configuration backed off. Only remove an override after confirming it is no longer needed; the custom bean may be serving a specific application requirement.

## 8. Diagnosing with a Controlled Probe

A short procedure helps distinguish the MeterRegistry path from the Observation path.

### 8.1. Probing MeterRegistry Directly

In a test/dev environment, register a counter and increment it once:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MeterRegistryProbe {
    @Bean
    ApplicationRunner meterProbe(MeterRegistry meters) {
        return args -> Counter.builder("app.telemetry.meter.probe")
                .tag("probe", "startup")
                .register(meters)
                .increment();
    }
}
~~~

If the probe meter appears in `/actuator/metrics` or the exporter, MeterRegistry and the basic export path are working. If the bean can be injected but the meter does not appear, inspect the registry in use, filters, and endpoints.

Only use probe metrics in test environments or remove them after verification; avoid generating junk metrics in production.

### 8.2. Probing Observation → Meter

With the injected ObservationRegistry:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ObservationProbe {
    @Bean
    ApplicationRunner observationProbe(
            ObservationRegistry observations) {
        return args -> Observation.createNotStarted(
                        "app.telemetry.observation.probe", observations)
                .lowCardinalityKeyValue("probe", "startup")
                .observe(() -> {
                    // Do not perform I/O or call models here.
                });
    }
}
~~~

If the counter probe appears but the Observation probe does not create a meter, focus on inspecting ObservationRegistry and MeterObservationHandler. If both probes appear but VectorStore metrics are missing, focus on the Spring AI adapter, properties, or query code path.

### 8.3. Do Not Mistake a Probe for Proof of the Adapter

The Observation probe only proves that the registry/handler can convert a generic Observation into a meter. It does not prove that the VectorStore adapter emits observations. You must run a query through the actual VectorStore bean and inspect the result.

## 9. Table of Symptoms and Likely Causes

| Symptom | Causes to Check | Verification Step |
|---|---|---|
| Cannot inject MeterRegistry | Missing Micrometer/Actuator or registry configuration | Dependency tree, condition report |
| Cannot inject ObservationRegistry | Missing Observation integration or custom config | Bean report, classpath, auto-config |
| MeterRegistry exists, but no meters at all | No operations yet, filter drops meters, or code does not register | Counter probe, meter list |
| Custom Counter exists, Observation meter does not | Missing meter observation handler or custom registry | Observation probe, handler config |
| Observation probe exists, VectorStore metric does not | Adapter does not instrument, operation has not run, or disabled | Real query, adapter/version, properties |
| VectorStore metric in Actuator, not in Prometheus | Missing registry exporter or exporter config | Runtime dependency, /actuator/prometheus |
| Prometheus endpoint has metric, target is DOWN | Scrape URL/network/security error | Target status, HTTP scrape error |
| Prometheus has series, dashboard is empty | Wrong query/labels/time range/datasource | Explore raw series, label selectors |
| Dev has metrics, prod does not | Different profile, env var, dependency packaging, or security | Compare effective config and runtime classpath |
| Metric only appears after running a query | No operation occurred in the previous observation window | Run a controlled fixture query |
| Timer count increases, p95 is missing | Histogram/buckets not enabled or wrong series name queried | Check `_bucket`, registry config |
| Meter disappears after version upgrade | Convention, dependency alignment, or property changed | Dependency diff, condition report, integration test |

## 10. Testing in Spring Boot

### 10.1. Unit Testing MeterRegistry

Testing a custom service can use `SimpleMeterRegistry`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterRegistryTest {
    @Test
    void customCounterIsRecorded() {
        try (var registry = new SimpleMeterRegistry()) {
            registry.counter(
                    "app.vector.query.outcomes",
                    "outcome", "success").increment();

            assertThat(registry.get(
                    "app.vector.query.outcomes")
                    .tag("outcome", "success")
                    .counter()
                    .count()).isEqualTo(1.0);
        }
    }
}
~~~

This test verifies that a Micrometer counter works. It does not verify Spring Boot auto-configuration, exporters, or Spring AI instrumentation.

### 10.2. Unit Testing the Observation Handler

An isolated test can wire the handler:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationToMeterTest {
    @Test
    void observationIsRecordedByMeterHandler() {
        try (var meters = new SimpleMeterRegistry()) {
            var observations = ObservationRegistry.create();
            observations.observationConfig()
                    .observationHandler(
                            new DefaultMeterObservationHandler(meters));

            Observation.createNotStarted(
                            "app.vector.query.probe", observations)
                    .lowCardinalityKeyValue("outcome", "success")
                    .observe(() -> {
                    });

            assertThat(meters.find(
                    "app.vector.query.probe").timer()).isNotNull();
        }
    }
}
~~~

This test checks the Micrometer Observation API and handler in isolation. In Spring Boot, integration tests must use a real context and check the registries/handlers provided by auto-configuration.

### 10.3. Integration Testing the Spring AI Adapter

A reliable integration test should:

1. Start an ApplicationContext with dependencies and properties matching the target environment.
2. Obtain VectorStore, ObservationRegistry, and MeterRegistry from the context.
3. Call a fixture query through the actual adapter.
4. Verify the operation completes or emits an error according to the fixture.
5. Check that the meter/observation appears with the version-appropriate operation name.
6. Check the tag set and privacy policy.
7. If using Prometheus, check that the exporter endpoint has the corresponding series.
8. Ensure tests do not depend on external services if the goal is solely to verify auto-configuration; use an appropriate test backend/stub.

Do not merely assert that the bean exists. An empty MeterRegistry bean does not prove the observation pipeline is working.

## 11. Histograms and Percentiles: Metrics Exist, Yet p95 Remains Empty

A common case is that the endpoint has timer count/sum, yet PromQL `histogram_quantile` returns no results.

Common causes:

- Histogram is not enabled for the meter.
- Prometheus registry does not export buckets.
- Dashboard uses the wrong metric name or labels.
- Time window does not have enough samples.
- A MeterFilter or exporter dropped the bucket series.

PromQL example when buckets are exported:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket{
      db_operation_name="query"
    }[5m])
  )
)
~~~

If only `_count`, `_sum`, and `_max` exist, p95 cannot be computed from those series. `_max` is not p95. Check the histogram configuration for your Spring Boot/Micrometer version and verify actual `_bucket` series before modifying the dashboard.

## 12. Troubleshooting Runbook

Follow these steps in order to find the exact broken layer:

1. **Confirm the operation:** call a VectorStore fixture query and verify the code path actually executes.
2. **Check dependencies:** verify Actuator, Micrometer, registry exporter, and Spring AI adapter are present at runtime.
3. **Check beans:** confirm MeterRegistry and ObservationRegistry are injected from the intended ApplicationContext.
4. **Check handlers:** run the Observation probe; if the Counter probe works but the Observation probe yields no meter, investigate the meter handler.
5. **Check the adapter:** verify the version and that the operation emits an Observation; check disable properties.
6. **Check the meter list:** open `/actuator/metrics` and find the actual meter name.
7. **Check the exporter:** open `/actuator/prometheus` if using the Prometheus registry.
8. **Check scrape:** verify the Prometheus target is UP, along with URL/path and scrape errors.
9. **Check the dashboard:** use Explore/raw series to verify names, labels, time range, and datasource.
10. **Check privacy/filters:** verify MeterFilter, ObservationFilter, and exporter are not accidentally dropping required metrics or leaking content.
11. **Document the root cause:** dependency, auto-config condition, custom bean, profile, adapter, handler, exporter, or scrape.
12. **Add a regression test:** test the meter/observation path in a context close to production runtime.

### 12.1. Investigation Record Template

| Field | Value to Record |
|---|---|
| Application build/profile | Build ID and active profile |
| Spring Boot / Spring AI | Pinned versions |
| VectorStore adapter | Artifact and version |
| MeterRegistry | Bean class and registry implementation |
| ObservationRegistry | Which context the bean was injected from |
| Observation handlers | Whether required meter handler/tracing handler are present |
| Counter probe | PASS/FAIL |
| Observation probe | PASS/FAIL |
| VectorStore query observation | PASS/FAIL |
| Actuator metrics | Endpoint and meter name |
| Prometheus exporter | Series present/absent |
| Scrape target | UP/DOWN and errors |
| Root cause | Verified layer |

Do not include credentials, raw queries, document content, or full environment properties in an incident report.

## 13. Common Mistakes

1. **Assuming having ObservationRegistry means you already have metrics.** A handler is required to convert Observations into meters.
2. **Assuming having MeterRegistry means Spring AI automatically emits all meters.** The adapter must emit Observations and the code path must run.
3. **Installing a tracing exporter and expecting Prometheus to have metrics.** Traces and metrics are distinct signals.
4. **Adding only Actuator and forgetting the registry exporter.** The Actuator metrics endpoint does not replace the Prometheus registry.
5. **Creating a custom ObservationRegistry without adding handlers.** Auto-configuration may have backed off.
6. **Using SimpleMeterRegistry in production and expecting data in the backend.** This registry primarily stores meters in-process and does not export automatically.
7. **Checking only the default application.yml file.** Active profiles and environment variables can override it.
8. **Guessing metric names.** Observation names and Prometheus series names may differ due to conventions.
9. **Not running a fixture query.** Without an operation, there is no new timer count.
10. **Treating an Actuator endpoint blocked by security as proof that the registry does not exist.** Check beans and endpoint exposure separately.
11. **Overlooking MeterFilter.** Meters can be denied, renamed, or tag-limited.
12. **Expecting p95 when histogram buckets are not exported.** Count/sum/max are insufficient for calculating percentiles.
13. **Manually adding mismatched Micrometer versions.** This can cause binary/runtime conflicts.
14. **Testing only bean existence.** An empty bean does not prove Observation → meter → exporter works.
15. **Exposing every Actuator endpoint for debugging.** This can unintentionally expand the operational information surface.

## 14. Self-Practice Exercise

**Scenario:** A Spring Boot and Spring AI application calls PostgreSQL VectorStore successfully. The operations team sees no VectorStore metrics in Prometheus, even though the health endpoint works.

Tasks:

1. Inspect the runtime dependency tree and confirm Actuator, Micrometer, Prometheus registry, and Spring AI VectorStore adapter.
2. Confirm MeterRegistry and ObservationRegistry are injected from the ApplicationContext.
3. Check whether any custom ObservationRegistry bean or MeterRegistry bean is causing auto-configuration to back off.
4. Start with the condition evaluation report and look for auto-configuration conditions that did not match.
5. Run the Counter probe to verify MeterRegistry.
6. Run the Observation probe to verify the meter observation handler.
7. Invoke a fixture query through the actual VectorStore adapter.
8. Inspect `/actuator/metrics` and actual meter names.
9. Inspect `/actuator/prometheus`, histogram buckets, and naming conventions.
10. Inspect the Prometheus target, scrape URL/path, and scrape errors.
11. Compare effective properties between dev and prod without outputting secrets.
12. Write an integration test to catch failures when upgrading Spring Boot/Spring AI/Micrometer.

**Self-Check Questions:**

- How do MeterRegistry and ObservationRegistry differ?
- What role does ObservationHandler play in creating meters?
- Why can a custom ObservationRegistry cause auto-configuration to back off?
- Why does having Actuator not mean the Prometheus registry exists?
- If a custom Counter appears but VectorStore meters do not, what should you check next?
- When `/actuator/metrics` has the meter but Prometheus does not, which layer is the fault at?
- Why does a tracing exporter not replace a metrics exporter?
- Why is it necessary to inspect active profiles and the runtime dependency tree?
- Why cannot `_max` substitute for histogram p95?
- How do you verify that the adapter actually emits an Observation?

## 15. Deployment Checklist

- [ ] Actuator is present if management endpoints are needed.
- [ ] Micrometer Core/Observation compatible with the Spring Boot BOM are present.
- [ ] A registry implementation is present if exporting to Prometheus/backend is needed.
- [ ] The correct Spring AI VectorStore adapter and version supporting instrumentation are present.
- [ ] MeterRegistry is created and injected from the intended ApplicationContext.
- [ ] ObservationRegistry is created and has an appropriate MeterObservationHandler.
- [ ] No custom bean unintentionally causes auto-configuration to back off.
- [ ] No property/profile unintentionally disables observations or metrics.
- [ ] A VectorStore fixture query has been executed through the actual adapter.
- [ ] Actual meter names have been checked via Actuator.
- [ ] The exporter endpoint and Prometheus scrape target have been checked.
- [ ] Histogram buckets have been verified if dashboards require p95/p99.
- [ ] MeterFilter, endpoint security, and network exposure have been checked.
- [ ] Unit tests exist for MeterRegistry and the Observation handler.
- [ ] An integration test exists for Spring AI VectorStore observation in a real context.
- [ ] A regression test exists after upgrading Spring Boot, Spring AI, Micrometer, or the exporter.

## Summary

When VectorStore metrics are missing, look for the break in the path **VectorStore operation → Observation → ObservationRegistry → MeterObservationHandler → MeterRegistry → exporter → Actuator/scrape → metrics backend**. MeterRegistry and ObservationRegistry serve different roles; having a registry is not enough if no handler converts Observations into meters. Likewise, having meters in-process is not enough if an exporter is missing or the scrape endpoint is not exposed.

Spring Boot auto-configuration depends on classpath, properties, profiles, and existing beans. A custom registry can cause default configuration to back off, while mismatched dependency versions can cause runtime failures. An effective workflow is to inspect the dependency tree and condition report, confirm beans, run the Counter probe and Observation probe, invoke a query through the real adapter, and then inspect Actuator, the Prometheus endpoint, and the scrape target in turn. When integration tests cover the entire path, missing-metrics bugs are caught immediately whenever configurations or dependencies change.

## References

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, registries, and metrics auto-configuration.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.
- [Spring Boot — Auto-configuration](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html): conditions and condition evaluation report.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observations for ChatClient, ChatModel, EmbeddingModel, and VectorStore.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): ObservationRegistry, handlers, and context.
- [Micrometer — Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): MeterRegistry, composite registry, and meter lifecycle.
- [Micrometer — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus registry and export.
- [Prometheus — Getting Started](https://prometheus.io/docs/prometheus/latest/getting_started/): scrape targets and metric collection.
