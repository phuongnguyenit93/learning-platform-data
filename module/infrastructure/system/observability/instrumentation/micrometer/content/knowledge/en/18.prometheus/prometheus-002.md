# Choosing a Prometheus registry compatible with the Prometheus Java Client generation

Micrometer provides a Prometheus registry to convert meters in a Java application into a format that Prometheus can scrape. When adding the dependency, you need to identify the Prometheus Java Client generation that the application is using. Prometheus Java Client 0.x (commonly referred to as simpleclient) and Prometheus Java Client 1.x have major changes in packages, APIs, and how registries are managed. Micrometer provides different artifacts to connect to each generation.

The registry choice must match the Micrometer version, Spring Boot's dependency management, and other Prometheus libraries on the runtime classpath. Mixing two client generations or pairing a registry with an incompatible client can cause compilation errors, class loading failures, or errors when initializing the registry.

## 1. Two generations of Prometheus Java Client

Prometheus Java Client 0.x is the legacy generation, commonly known as simpleclient. This generation's API uses the io.prometheus.client package and types such as CollectorRegistry, Collector, or Counter.

Prometheus Java Client 1.x is the new generation, changing the namespace to io.prometheus.metrics. Artifacts and APIs are reorganized, including the registry, metrics model, and exporters. This is an important compatibility change when an application has code integrating directly with the Prometheus client.

| Aspect | Client 0.x (simpleclient) | Client 1.x |
| --- | --- | --- |
| Main namespace | io.prometheus.client.* | io.prometheus.metrics.* |
| Client-side registry | CollectorRegistry | PrometheusRegistry |
| Common artifacts | simpleclient, simpleclient_hotspot | prometheus-metrics-core, prometheus-metrics-* artifacts |
| Micrometer integration in newer Micrometer lines | micrometer-registry-prometheus-simpleclient | micrometer-registry-prometheus |
| Suitable when | Legacy libraries or code still depend on simpleclient | New applications or ecosystems that have moved to client 1.x |

You cannot replace a client 0.x artifact with a 1.x artifact merely by changing the version number. Namespaces and API contracts have changed; code that directly uses client classes also needs to be migrated.

## 2. Corresponding registry artifacts in Micrometer

Starting from Micrometer 1.13, Prometheus integration is clearly split by client generation:

- micrometer-registry-prometheus uses Prometheus Java Client 1.x.
- micrometer-registry-prometheus-simpleclient uses Prometheus Java Client 0.x (simpleclient).

In Micrometer lines older than 1.13, the micrometer-registry-prometheus artifact belongs to the legacy simpleclient integration. Therefore, when reading guides or examples on the Internet, check the Micrometer version that the documentation is referring to. The same micrometer-registry-prometheus artifact name can carry different implementations across Micrometer lines.

| Micrometer line | Registry artifact | Client generation |
| --- | --- | --- |
| Micrometer before 1.13 | micrometer-registry-prometheus | Prometheus Java Client 0.x |
| Micrometer 1.13 and later | micrometer-registry-prometheus | Prometheus Java Client 1.x |
| Micrometer 1.13 and later, needing to keep legacy client | micrometer-registry-prometheus-simpleclient | Prometheus Java Client 0.x |

Check the documentation for the exact Micrometer version selected by dependency management. Do not take an artifact name from a newer example and apply it verbatim to a project using an older Micrometer version.

## 3. Choosing a registry via Spring Boot dependency management

Spring Boot manages Micrometer versions through a dependency BOM. When a project uses Spring Boot, you should let the BOM select compatible Micrometer and registry versions, unless there is a clearly verified upgrade requirement.

Gradle Kotlin DSL example for a Spring Boot application using the current Prometheus registry:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Maven example:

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
</dependencies>
~~~

Both examples above rely on Spring Boot's dependency management to select versions. If the application needs to keep Prometheus Java Client 0.x in a Micrometer line that supports the legacy artifact, replace the registry artifact with:

~~~kotlin
runtimeOnly("io.micrometer:micrometer-registry-prometheus-simpleclient")
~~~

Only choose the legacy artifact when there is a specific compatibility reason, such as an internal library or custom collector still depending on the simpleclient API. Before switching, inspect the entire runtime classpath and any code directly importing Prometheus packages.

### Spring Boot transition milestones

Spring Boot 3.3 moved to the Micrometer 1.13 line, so this line's default Prometheus integration uses Prometheus Java Client 1.x. Spring Boot 3.2 belongs to the Micrometer 1.12 line and integrates the legacy Prometheus simpleclient.

These are reference milestones based on platform release lines. Projects can override the BOM or upgrade individual dependencies, so the actual version on the runtime classpath is the final authority. Do not infer the client generation solely from the Spring Boot name or a single dependency declaration.

## 4. API packages that identify the client generation

When an application creates PrometheusMeterRegistry itself, the import package indicates which generation the registry uses.

With Prometheus Java Client 1.x and the micrometer-registry-prometheus artifact in Micrometer 1.13 and later:

~~~java
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

PrometheusMeterRegistry registry =
    new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
~~~

With Prometheus Java Client 0.x and the micrometer-registry-prometheus-simpleclient artifact:

~~~java
import io.micrometer.prometheus.PrometheusConfig;
import io.micrometer.prometheus.PrometheusMeterRegistry;

PrometheusMeterRegistry registry =
    new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
~~~

Both examples have similar initialization syntax but different packages. Do not change packages by guessing; let the IDE or compiler confirm which registry artifact on the classpath provides the class.

If the application only injects MeterRegistry and lets Spring Boot auto-configure it, you typically do not need to import PrometheusMeterRegistry directly. In that case, the registry implementation is chosen by the dependencies and auto-configuration.

## 5. Differences when coding directly against the Prometheus client

Some applications only use the Micrometer API, while others also declare collectors, registries, or exporters directly from the Prometheus Java Client. When migrating from 0.x to 1.x, this direct integration code must be reviewed.

Registry namespace example:

~~~java
// Prometheus Java Client 0.x
import io.prometheus.client.CollectorRegistry;

CollectorRegistry collectorRegistry = new CollectorRegistry();
~~~

~~~java
// Prometheus Java Client 1.x
import io.prometheus.metrics.model.registry.PrometheusRegistry;

PrometheusRegistry prometheusRegistry = new PrometheusRegistry();
~~~

CollectorRegistry and PrometheusRegistry belong to two different APIs. Do not pass an object from one generation into a constructor or adapter of the other generation. Custom collectors, JVM instrumentation, and HTTP exporters also need to use artifacts/APIs of the right generation.

If code only calls Micrometer APIs like registry.counter(...), Timer.builder(...), or Gauge.builder(...), most instrumentation code does not need a direct dependency on the Prometheus client. This is a benefit of Micrometer's abstraction layer: you can swap registries without rewriting business measurement logic, provided it is not coupled to backend-specific APIs.

## 6. Configuring the scrape endpoint in Spring Boot

When using Spring Boot Actuator with the Prometheus registry, the endpoint is typically exposed at /actuator/prometheus. You can configure:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
~~~

Prometheus scrapes the application's endpoint using a configuration similar to:

~~~yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
~~~

The Actuator endpoint serves data according to the registry configured by Spring Boot. With the same endpoint and exposure configuration, switching the client generation mainly happens in dependencies and application-side implementation; the Prometheus scrape configuration generally does not need to change just because the Java client changed.

However, inspect the exposition content after switching the registry. Naming conventions, histogram types, exemplars, or client-specific capabilities can affect how data is exported and queried.

## 7. Inspecting the dependency graph before choosing

Do not look only at the build file. Another library may pull in simpleclient or Prometheus client 1.x via transitive dependencies. Inspect the runtime classpath to see which artifacts are actually resolved.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency micrometer-registry-prometheus \
  --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency prometheus \
  --configuration runtimeClasspath
~~~

With Maven:

~~~bash
./mvnw dependency:tree -Dincludes=io.micrometer,io.prometheus
~~~

Common indicators:

| Artifact or package | Suggested generation |
| --- | --- |
| io.prometheus:simpleclient | Client 0.x |
| io.prometheus:simpleclient_hotspot | Client 0.x JVM instrumentation |
| io.prometheus:prometheus-metrics-core | Client 1.x |
| io.prometheus:prometheus-metrics-model | Client 1.x |
| io.prometheus.metrics.* | Client 1.x API |
| io.prometheus.client.* | Client 0.x API |

Exact artifact names can vary by version and features used. Inspect the entire dependency tree, including exporter and instrumentation modules, rather than checking only a single line in the build declaration.

## 8. Avoiding mixing two client generations

Situations that easily cause conflicts:

- Adding both micrometer-registry-prometheus and micrometer-registry-prometheus-simpleclient without an explicit requirement.
- Directly adding a simpleclient version that does not match the legacy registry.
- Upgrading the registry to client 1.x while still using custom collectors written for io.prometheus.client.
- Having another library require client 0.x while the application has moved to client 1.x.
- Overriding a single Micrometer module individually, causing other Micrometer modules to have mismatched versions.

Errors can appear as ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError, cast errors, or registry initialization failures. Some conflicts only occur at runtime, so successful compilation is not sufficient proof of classpath compatibility.

Do not try to resolve issues by adding every artifact to the dependency list. First identify which library requires which client, then standardize on one generation or plan a migration for the dependent library. Only use both generations in the same application if architectures and integrations are genuinely isolated, verified conflict-free, and there is a specific reason.

## 9. Procedure for migrating from simpleclient to client 1.x

When migrating an application from Prometheus Java Client 0.x to 1.x:

1. Check the Spring Boot BOM and the managed Micrometer version.
2. List direct and transitive dependencies related to io.prometheus.
3. Identify any custom collectors, servlet exporters, or instrumentation importing io.prometheus.client.
4. Choose micrometer-registry-prometheus when using client 1.x in Micrometer 1.13 or later.
5. Migrate direct Prometheus client code to the 1.x namespace and API if any exists.
6. Remove legacy simpleclient artifacts once no library needs them.
7. Check the runtime dependency tree to confirm there are no unexpected conflicts.
8. Start the application and verify that the registry is created successfully.
9. Scrape the endpoint and verify metric names, tags, counters, timers, and histograms.
10. Test key queries/dashboards/alerts to detect changes in exposition.

If not all dependent libraries can be migrated yet, you can continue using the corresponding simpleclient registry in a Micrometer line that supports it. Document clearly why the legacy client is retained and the plan to remove the legacy dependency.

## 10. Testing the chosen registry

Testing should verify both layers: Micrometer registers meters properly and the Prometheus registry exports data properly.

Example testing a meter with the Micrometer API:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderMetrics {

    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = registry.counter(
            "orders.created",
            "channel", "web"
        );
    }

    public void recordCreated() {
        created.increment();
    }
}
~~~

In an integration test, you can start the application with the selected Prometheus registry, call recordCreated(), and read the scrape endpoint or the registry's scrape output. Verify:

- The orders.created metric appears.
- The channel tag has value web.
- The counter increments properly after the operation.
- Timers and histograms have buckets as configured if the application uses them.
- There are no initialization errors due to missing classes or incompatible APIs.
- The endpoint is exposed and Prometheus can scrape it.

A unit test using only SimpleMeterRegistry cannot verify Prometheus client generation, because that registry does not use a Prometheus exporter. You need at least one integration test with the exact registry dependency that will run in production.

## 11. Registry selection decision table

| Project situation | Choice |
| --- | --- |
| New application, current Spring Boot/Micrometer, and no simpleclient dependency | micrometer-registry-prometheus |
| Micrometer 1.13+, a library still requires Prometheus Java Client 0.x | Consider micrometer-registry-prometheus-simpleclient and verify the entire dependency graph |
| Project using Micrometer before 1.13 | Use the micrometer-registry-prometheus artifact matching that line's simpleclient implementation |
| Code has custom collectors using io.prometheus.client.* | Keep the compatible simpleclient registry or migrate collectors to the 1.x API before switching |
| Application only uses the Micrometer API and wants to reduce backend coupling | Prefer the registry managed by the current BOM, avoiding direct Prometheus API imports |

The final decision must be based on the actual Micrometer version and runtime classpath. A project can declare the right artifact and still be incompatible if another library pulls in the Prometheus API of the other generation.

## 12. Pre-release checklist

- [ ] Identified the Micrometer version managed by the Spring Boot BOM.
- [ ] Identified the registry artifact corresponding to Prometheus Java Client 0.x or 1.x.
- [ ] Not overriding individual Micrometer modules piecemeal.
- [ ] Checked the runtime dependency tree and transitive dependencies.
- [ ] Custom collectors/exporters use the correct namespace and API.
- [ ] The application initializes the registry in an integration environment.
- [ ] The /actuator/prometheus endpoint returns data when configured.
- [ ] Prometheus scrapes successfully.
- [ ] Metric names, tags, counters, and histograms are verified.
- [ ] Key dashboards and alerts still query the right data after changes.

Micrometer keeps business code independent of the Prometheus Java Client, yet the registry still has to be paired with the right client generation. Let the Spring Boot BOM manage versions whenever possible, check packages and the dependency graph when the project has direct Prometheus integrations, and verify with an actual scrape endpoint. This approach reduces compatibility errors and makes client upgrades controllable.
