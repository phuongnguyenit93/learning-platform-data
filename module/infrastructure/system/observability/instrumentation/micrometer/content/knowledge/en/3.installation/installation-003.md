# Distinguishing micrometer-core, micrometer-observation, and Registry Modules

Micrometer is divided into multiple modules so applications can use the metrics measurement API, describe operations to be observed, and export data to monitoring systems according to their specific needs. During installation, it is important to understand what each module is responsible for in order to choose just the right dependencies and avoid mixing instrumentation APIs with backend adapters.

The three most important groups are:

- **micrometer-core** provides the metrics model and APIs to create, register, and update meters.
- **micrometer-observation** provides the API to describe the lifecycle of an observable operation, such as a request or a service call.
- **Registry modules** connect Micrometer meters to the format and protocol of a specific monitoring system, such as Prometheus, OTLP, StatsD, or Datadog.

These modules work together. In a Spring Boot application, Spring Boot Actuator and auto-configuration can wire them together so the application both records measurements and publishes data for monitoring systems.

## 1. Micrometer Module Map

| Group | Representative Artifacts | Responsibility |
| --- | --- | --- |
| Metrics API | micrometer-core | Defines Meter, MeterRegistry, Counter, Gauge, Timer, DistributionSummary, filters, and measurement utilities. |
| Observation API | micrometer-observation | Describes an operation using Observation, ObservationRegistry, context, conventions, filters, and handlers. |
| Metrics registry | micrometer-registry-prometheus, micrometer-registry-otlp, micrometer-registry-statsd, micrometer-registry-datadog | Converts meters into data that the corresponding backend can ingest or scrape. |
| Tracing integration | micrometer-tracing and corresponding bridges | Connects tracing APIs with a specific tracing library or system. This is a separate group that can integrate with Observation. |

Not every application needs to declare all these artifacts directly. A Spring Boot application typically receives most foundational dependencies via starters and only needs to add the registry for its chosen backend. A standalone Java application can directly declare the modules its source code actually uses.

## 2. micrometer-core: Metrics Model and API

### Role

micrometer-core is Micrometer's measurement foundation. It provides a backend-neutral API for application code to record metrics. Business code works with concepts like meters and registries instead of calling vendor-specific APIs for Prometheus, Datadog, or another provider.

Common meter types:

| Meter Type | When to Use | Examples |
| --- | --- | --- |
| Counter | Count how many times an event occurs; monotonically increasing value. | Number of accepted transactions, number of failed operations. |
| Gauge | Observe a value that can go up or down at sampling time. | Queue depth, number of active connections. |
| Timer | Measure duration and count of an operation's executions. | Request processing time, database query time. |
| DistributionSummary | Record the distribution of a numeric quantity not necessarily representing time. | Request size, number of bytes processed. |

Meters are registered in a MeterRegistry. The registry manages meters, names, units, tags, and how data is supplied to the target system. Core also provides components such as SimpleMeterRegistry for testing or cases where exporting to a backend is unnecessary, CompositeMeterRegistry for coordinating multiple registries, and mechanisms for filtering and customizing meters.

### Meter Creation Example

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Counter completedCheckouts;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completedCheckouts = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);
    }

    public void markCompleted() {
        completedCheckouts.increment();
    }
}
~~~

In this example, application code depends only on the core API. It does not need to know whether the registry writes data to Prometheus or another backend. The registry is supplied by Spring Boot or application configuration via MeterRegistry.

Register meters once and reuse them, such as in a bean constructor. Avoid creating meters with a new name or tag value on every request. Each combination of meter name and tag values can create a separate time series in the backend; continuously creating meters with high-variance tag values causes cardinality to grow rapidly.

## 3. micrometer-observation: Describing Observable Operations

### Why Does the Observation API Exist?

The Metrics API is suitable when developers already know exactly which meter to record and how to update it. However, an operation like payment processing often has multiple aspects to observe: start and end times, success or failure status, contextual metadata, aggregated metrics, and associated traces.

The Observation API provides a unified model to describe the lifecycle of such an operation. Business code creates an Observation, attaches context information, and executes the operation within the Observation's scope. Registered ObservationHandlers receive start, error, and stop events to forward information to the corresponding systems.

Key concepts:

- **Observation** represents an observable operation with a name and lifecycle.
- **ObservationRegistry** manages configuration and the handlers applied when creating an Observation.
- **Observation.Context** holds contextual data throughout the operation's lifecycle.
- **ObservationConvention** standardizes the name and key-values of a particular type of Observation.
- **ObservationFilter** allows adjusting context before handlers process it.
- **ObservationHandler** receives lifecycle events and translates them into outputs, such as metrics or tracing.

An Observation is not a metrics registry, and creating an Observation does not by itself send data to Prometheus. Appropriate handlers are required to translate an Observation into metrics, tracing, or other outputs.

### Observing an Operation Example

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final ObservationRegistry observationRegistry;
    private final PaymentGateway paymentGateway;

    public PaymentService(
            ObservationRegistry observationRegistry,
            PaymentGateway paymentGateway) {
        this.observationRegistry = observationRegistry;
        this.paymentGateway = paymentGateway;
    }

    public PaymentResult pay(String paymentMethod, PaymentCommand command) {
        return Observation.createNotStarted("payment.process", observationRegistry)
                .lowCardinalityKeyValue("payment.method", paymentMethod)
                .observe(() -> paymentGateway.charge(command));
    }
}
~~~

This snippet creates an Observation named payment.process, attaches payment.method information, and executes the payment gateway call within the observation scope. The observe method manages the start and stop lifecycle, even when the operation throws an error.

In a Spring Boot application with Observation support, ObservationRegistry is usually auto-configured and can be injected into beans. Corresponding handlers can be configured by Spring Boot based on present dependencies. In standalone applications, developers must create an ObservationRegistry and register the desired handlers.

### Low-Cardinality and High-Cardinality Key-Values

Observation distinguishes two groups of key-values:

- **Low-cardinality** is for values from a finite, stable set, suitable for conversion into metric labels. Examples: HTTP method, operation type, or success/failure outcome.
- **High-cardinality** is for values that can vary widely, typically useful in traces. Examples: request IDs or resource identifiers.

Do not put user IDs, order IDs, emails, tokens, or URLs containing identifiers into low-cardinality key-values. If a metrics handler turns these values into labels, the number of time series can explode. High-cardinality values should also be evaluated for privacy and storage costs in the tracing system.

## 4. Registry Modules: Connecting to Metrics Backends

### What Problem Does a Registry Solve?

Core defines how an application creates and updates meters, but each monitoring system has its own data format, protocol, and collection mechanism. A registry is the adapter that performs that translation.

Examples:

| Artifact | Target System or Protocol | Integration Characteristics |
| --- | --- | --- |
| micrometer-registry-prometheus | Prometheus | Provides an exposition endpoint for Prometheus to scrape under a pull model. |
| micrometer-registry-otlp | OpenTelemetry Protocol (OTLP) | Exports metrics over OTLP to a collector or compatible backend. |
| micrometer-registry-statsd | StatsD | Sends measurements over the StatsD protocol to an agent or ingestion service. |
| micrometer-registry-datadog | Datadog | Exports metrics via Datadog's integration mechanism. |
| micrometer-registry-influx | InfluxDB | Exports data in the format accepted by InfluxDB. |
| micrometer-registry-graphite | Graphite | Converts meters into metric lines following Graphite conventions. |
| micrometer-registry-jmx | JMX | Exposes meters for inspection via JMX in Java environments. |

These are common examples, not an exhaustive list. Specific artifact names, protocols, and capabilities can vary by Micrometer version. Choose a registry based on your actual backend and the documentation for the version you are using.

### Prometheus Registry Example

In Spring Boot, when Actuator and a compatible Prometheus registry are on the classpath, Spring Boot can auto-configure a PrometheusMeterRegistry and the /actuator/prometheus endpoint. Prometheus actively requests this endpoint on its scrape interval.

A Java application not using Spring Boot can instantiate the registry directly:

~~~java
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import io.micrometer.prometheusmetrics.PrometheusConfig;

PrometheusMeterRegistry registry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

String exposition = registry.scrape();
System.out.println(exposition);
~~~

The Prometheus registry API and package depend on the artifact generation and Micrometer version. The example above illustrates creating the registry in versions using the newer Prometheus client; if your project uses an older version, use the API published in that version's documentation. In Spring Boot applications, you normally do not instantiate the registry manually because auto-configuration handles it.

### Single or Multiple Registries?

An application may need to export metrics to multiple backends. CompositeMeterRegistry allows a single meter to be recorded across multiple constituent registries. However, each export target adds connections, configuration, and operational overhead. Only add a registry when there is a concrete monitoring requirement and an identified destination.

You do not need to declare every registry just to keep application code backend-independent. Choose the registry at the deployment layer or runtime configuration while business code continues using the core API.

## 5. How the Three Groups Work Together

~~~mermaid
flowchart LR
    A[Business code] --> B[Micrometer Observation]
    A --> C[Micrometer Core API]
    B --> D[ObservationRegistry]
    D --> E[ObservationHandler]
    E --> C
    C --> F[MeterRegistry]
    F --> G[Registry adapter]
    G --> H[Prometheus / OTLP / StatsD / Backend]
~~~

This flow can be read in two ways:

1. When code needs to record a specific measurement, it calls the micrometer-core API directly, such as incrementing a Counter or recording a Timer.
2. When code needs to wrap an operation with a lifecycle and context, it creates an Observation. Handlers receive events from the Observation and can translate that operation into metrics via core, into traces via tracing integration, or into other outputs.

Afterward, MeterRegistry and the registry adapter handle delivering metrics to the backend. Observation and core can be used together; Observation does not replace the metrics API, and registries do not replace Observation.

## 6. Choosing Dependencies by Application Type

### Spring Boot Applications

For a Gradle project using Spring Boot dependency management, here is an example with Prometheus integration:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

The Actuator starter integrates Spring Boot's metrics and management ecosystem. The Prometheus registry provides the adapter required to export metrics in Prometheus format. Spring Boot dependency management should manage compatible versions of Micrometer dependencies.

If your source code directly imports Observation or Metrics APIs, the corresponding artifacts are often already brought in transitively via starters. Inspect the dependency tree before adding duplicate declarations. If the project does not use starters or wants to explicitly declare the APIs its module depends on, you can add micrometer-core or micrometer-observation directly.

For example, when using a different registry, replace the Prometheus artifact with the corresponding registry, such as micrometer-registry-otlp or micrometer-registry-statsd. Do not add multiple registries if the application only sends metrics to one backend.

### Standalone Java Applications

An application not using Spring Boot can explicitly declare the modules it needs. Gradle example with the Micrometer BOM:

~~~groovy
dependencies {
    implementation(platform("io.micrometer:micrometer-bom:$micrometerVersion"))

    implementation("io.micrometer:micrometer-core")
    implementation("io.micrometer:micrometer-observation")
    implementation("io.micrometer:micrometer-registry-prometheus")
}
~~~

In this example, micrometerVersion is the BOM version managed elsewhere in the project. The BOM keeps Micrometer artifacts on compatible versions. If source code directly instantiates a registry's classes, that dependency must be on the compile classpath; when a registry is only discovered and configured at runtime, runtimeOnly can be suitable.

With Maven, you can import the BOM and declare similar artifacts:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-bom</artifactId>
            <version>${micrometer.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-observation</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

If the project already uses the Spring Boot parent or BOM, let Spring Boot's dependency management control Micrometer versions instead of importing another Micrometer BOM without reason. Mixing incompatible versions can cause runtime errors or class linkage errors.

### When Do You Need micrometer-tracing?

The Observation API can serve as a shared integration point for both metrics and tracing, but micrometer-observation is not a complete tracing system. When you need to create and export distributed traces, the application also needs appropriate tracing components, such as the micrometer-tracing API, a bridge for Brave or OpenTelemetry, and an exporter or agent to ship traces to the backend.

Choose tracing dependencies according to your target backend and Spring Boot/Micrometer version. Do not add a tracing bridge if your current goal is only to export metrics.

## 7. Which Module Fits Each Need?

| Need | Recommended Component | Reason |
| --- | --- | --- |
| Count successful orders | micrometer-core | Counter represents how many times an event occurs. |
| Measure processing time of a method | micrometer-core or Observation with a metrics handler | Timer records duration; Observation fits when managing a general operation lifecycle. |
| Track a request across multiple layers | micrometer-observation | Observation carries context and lifecycle across the operation. |
| Export metrics for Prometheus | micrometer-registry-prometheus | Adapter converts meters to Prometheus format. |
| Send metrics over OTLP | micrometer-registry-otlp | Adapter exports via the OTLP protocol. |
| Send metrics to StatsD | micrometer-registry-statsd | Adapter communicates via the StatsD protocol. |
| Create distributed traces | Observation combined with micrometer-tracing and an appropriate bridge | Observation provides the integration point; the tracing bridge and exporter handle tracing specifics. |

A practical rule of selection: first identify the signal type to collect, then the right API to record that signal, and only then choose the adapter or backend receiving the data.

## 8. Inspecting Dependencies and Verifying Installation

After declaring dependencies, inspect the dependency graph to confirm actual versions and detect artifacts pulled in at multiple versions.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-observation --configuration runtimeClasspath
~~~

In Windows PowerShell, you can use:

~~~powershell
.\gradlew dependencies --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency micrometer-observation --configuration runtimeClasspath
~~~

Some basic checks:

1. Confirm the application compiles when importing the required Micrometer APIs.
2. Check that the runtime classpath contains the chosen registry adapter.
3. Start the application and confirm Spring Boot creates the corresponding MeterRegistry.
4. For Prometheus, call /actuator/prometheus and confirm exposition content is returned.
5. Record a test meter or execute a business operation to confirm measurements update as expected.
6. If using Observation, confirm ObservationRegistry exists and required handlers are configured.

In unit tests, SimpleMeterRegistry is useful for verifying Counters, Gauges, or Timers without running a real monitoring backend. In integration tests, you can start the application and verify the endpoint or output emitted by the registry.

## 9. Common Installation Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| MeterRegistry or Counter classes not found at compile time | Missing micrometer-core or dependency management does not place core on compile classpath. | Inspect the dependency tree and declare core directly if the module uses this API. |
| Observation or ObservationRegistry classes not found | Missing micrometer-observation on compile classpath or Micrometer version does not provide the API. | Check version and declare the dependency directly when needed. |
| Application fails to create PrometheusMeterRegistry | Missing Prometheus registry, incompatible version, or importing an API from a different generation. | Check artifacts, BOM, and dependency insight. |
| /actuator/prometheus endpoint returns 404 | Missing Prometheus registry, endpoint not exposed, or base path changed. | Check dependencies, Actuator configuration, and path. |
| Meters exist in app but backend receives no data | Registry not configured, endpoint unreachable, or backend not scraping/receiving data. | Check registry config, networking, and backend collection status. |
| NoSuchMethodError or NoClassDefFoundError | Micrometer artifacts or backend libraries are using incompatible versions. | Use a unified BOM or dependency management; inspect the dependency tree. |
| Unexpectedly high number of time series | Tags or low-cardinality key-values receive too many distinct values. | Normalize value sets and avoid putting variable identifiers into metric labels. |

## 10. Misconceptions to Avoid

- **Core is not a backend registry.** Core defines the API and meters; the registry adapter determines how data is exported to the target system.
- **Observation does not automatically mean metrics.** Observation describes an operation and emits lifecycle events; handlers translate data into metrics, tracing, or other outputs.
- **A registry does not replace instrumentation.** A registry does not know what business events to measure; the application or integration instrumentation must create meters or Observations.
- **Actuator is not a registry.** Actuator is Spring Boot's management integration layer, providing endpoints and wiring to configured registries.
- **Do not pin individual versions separately per artifact.** Use Spring Boot dependency management or the Micrometer BOM to align modules.
- **Do not add every registry to the classpath.** Each registry adds an adapter and operational configuration; install only the backends actually in use.

When roles are cleanly separated, business code can continue using Micrometer's stable APIs while the deployment layer decides the appropriate registry and backend. This structure makes it possible to switch monitoring systems without rewriting all instrumentation across the application.
