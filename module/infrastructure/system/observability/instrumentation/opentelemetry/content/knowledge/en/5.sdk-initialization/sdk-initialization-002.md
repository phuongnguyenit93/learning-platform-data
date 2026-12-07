# Choosing API, SDK, Exporter, and Autoconfigure Dependencies

For a Java/Spring Boot application to emit telemetry with OpenTelemetry, you need to choose the right libraries by role. The **API** provides the interfaces called by application code or instrumentation libraries. The **SDK** implements the API and manages the Resource, sampling, processors, and readers. The **Exporter** sends traces, metrics, or logs out of the process. **Autoconfigure** initializes and configures the SDK from environment variables, system properties, and exporters available on the classpath.

Dependency selection depends on how the application integrates OpenTelemetry: using the Java agent, using a Spring Boot starter, configuring the SDK manually, or only developing a library that contains instrumentation. Choosing the right model prevents missing exporters, version conflicts, and multiple SDKs running simultaneously in a single process.

## 1. Four Component Groups and Responsibilities

| Component | Role | When Needed |
| --- | --- | --- |
| OpenTelemetry API | Provides Trace, Metrics, Logs, and Context APIs | Application code or library needs to create telemetry |
| OpenTelemetry SDK | Implements the API and manages Resource, sampling, processors, readers, and lifecycle | Application needs to emit actual telemetry |
| Exporter | Sends data to the Collector or backend | When telemetry needs to be exported out of the JVM |
| SDK autoconfigure | Builds the SDK from configuration and discovers integration components on the classpath | When you want configuration via environment/system properties and minimal initialization code |

These components depend on each other, though they do not always need to be declared directly in the same module. For example, a Java library using the API to create spans may only need the API dependency. The application running that library decides which SDK and exporter are used.

### 1.1 API: The Contract for Instrumentation

The API provides types such as `Tracer`, `Span`, `Meter`, `Counter`, `Histogram`, `Context`, and corresponding log types. Application code calls the API to create spans or record measurements without needing to know which backend the data goes to.

The API does not send data by itself. If an application only has the API without an active SDK, calls may pass through a no-op implementation and produce no exportable telemetry.

For shared libraries, an API dependency is usually the right choice. A library should not create its own SDK, pick an endpoint, or send data directly, because those decisions belong to the host application.

### 1.2 SDK: In-Process Data Processing

The SDK receives data from the API and manages the pipeline for each signal:

- Trace: sampler, span processor, and span exporter.
- Metrics: instrument, view, aggregation, metric reader, and metric exporter.
- Logs: log record processor and log record exporter when the Logs SDK is used.

The SDK also attaches the Resource to data and manages flush/shutdown. The SDK is what makes instrumentation take effect in the application.

### 1.3 Exporter: Sending Telemetry Outward

An exporter transfers data from the SDK to a receiving destination. In modern OpenTelemetry architectures, OTLP is a common choice for sending traces, metrics, and logs to the OpenTelemetry Collector.

Common options:

| Exporter | Protocol or Destination | When Appropriate |
| --- | --- | --- |
| OTLP gRPC | OTLP over gRPC | Sending to a Collector with a gRPC receiver |
| OTLP HTTP | OTLP over HTTP with Protobuf | Environments favoring HTTP or HTTP network proxies |
| Prometheus exporter/reader | Prometheus scrape endpoint | Metrics systems using a scrape model |
| Logging exporter | Output for local debugging | Testing or diagnostics, not a default production pipeline |

Do not choose an exporter solely based on a backend's name. Prefer a common transport standard and let the Collector route data to the required backends. This makes it easier to change storage destinations with minimal configuration changes in each application.

### 1.4 Autoconfigure: Configuration-Driven SDK Initialization

SDK autoconfigure reads configuration from environment variables, system properties, and auto-registered components on the classpath. When an appropriate exporter is present, it can create the exporter and wire it into the corresponding pipeline without writing builders for each signal manually.

Autoconfigure is useful when the same application runs across multiple environments. For instance, staging and production can share the same artifact while differing in `OTEL_SERVICE_NAME`, endpoints, sampling, and Resource attributes.

Autoconfigure does not replace the SDK or exporter. It is an initialization and configuration layer over those components.

## 2. Choosing Dependencies by Integration Model

Before adding dependencies, determine who is responsible for creating the SDK and configuring the exporter.

| Model | API | SDK | Exporter | Autoconfigure |
| --- | --- | --- | --- | --- |
| Java library with instrumentation | Yes | Does not bundle SDK | Does not bundle exporter | No |
| Application configuring SDK manually | Yes | Yes | Yes | Optional |
| Application using SDK autoconfigure | Yes | Yes | Compatible exporter on classpath | Yes |
| Application using Java agent | API if source code calls API directly | Agent provides runtime SDK | Agent provides supported exporters | Agent manages configuration |
| Application using Spring Boot starter | Per starter dependencies | Starter manages or configures per version | Per starter features and config | Starter provides auto-configuration |

What to avoid is having the same application let the agent manage an SDK, manually build a separate SDK, and enable another starter that also creates an SDK. This can cause duplicate telemetry, inconsistent Resource configuration, or some instrumentation using a different global instance than the rest of the application.

## 3. Managing Versions with the OpenTelemetry BOM

OpenTelemetry consists of multiple artifacts with coordinated release cycles. If you specify separate versions manually for the API, SDK, and exporter, the dependency tree can end up with incompatible versions.

A BOM (Bill of Materials) lets you manage a unified set of versions. The application sets a single OpenTelemetry version property and imports the BOM; OpenTelemetry dependencies in that group inherit the managed version.

Maven example:

```xml
<properties>
    <otel.version>1.x.y</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The string `1.x.y` is a placeholder for the version chosen by your organization, not a released version to copy verbatim. When picking an actual version, check release notes and compatibility with your Java runtime and integrations in use.

With Gradle Kotlin DSL:

```kotlin
val otelVersion = providers.gradleProperty("otelVersion").get()

dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
}
```

Declare the BOM once in the appropriate dependency configuration so modules in the application use the same version. If the project uses multiple BOMs, check version precedence rules and dependency constraints so one module does not unexpectedly override the version.

## 4. Dependencies for an Instrumentation Library

A Java library that uses the OpenTelemetry API to create spans or metrics should declare the API as its primary dependency. A library should not force host applications to use a specific SDK or exporter.

Maven:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
```

Gradle:

```kotlin
dependencies {
    implementation("io.opentelemetry:opentelemetry-api")
}
```

If the library only exposes API types in its public signatures, consider the appropriate scope matching how the library is published and your project's dependency rules. In a library reused across different applications, do not package or initialize a separate SDK.

An instrumentation library may need additional instrumentation APIs, but creating the SDK and choosing the exporter, endpoint, and sampling should be delegated to the application. This allows the same library to work inside an application using the Java agent, an application using a Spring Boot starter, or an application configuring the SDK manually.

## 5. Dependencies for an Application Managing Its Own SDK

When an application configures its own SDK, it typically needs:

- `opentelemetry-api` for application code to call the API.
- `opentelemetry-sdk` to build providers and pipelines.
- The exporter matching the protocol to be used.
- `opentelemetry-sdk-extension-autoconfigure` if initializing the SDK with autoconfigure.

Maven example for OTLP gRPC:

```xml
<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk-extension-autoconfigure</artifactId>
    </dependency>
</dependencies>
```

Gradle example:

```kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))

    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    implementation("io.opentelemetry:opentelemetry-sdk-extension-autoconfigure")

    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

If choosing OTLP/HTTP, use the corresponding HTTP exporter artifact instead of the gRPC exporter:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp-http</artifactId>
</dependency>
```

Do not put both exporters on the classpath if the application uses only one protocol. If multiple exporters exist on the classpath, configure the intended exporter explicitly so autoconfigure does not pick an unintended component.

For logs, verify support in the selected SDK and exporter versions. Depending on the version, the Logs SDK or the logging framework integration bridge may be a separate dependency. Do not assume that adding the trace SDK automatically collects all Logback or Log4j logs.

## 6. Distinguishing OTLP gRPC and OTLP HTTP

Both protocols transmit data using OTLP, but differ in transport, endpoints, and configuration.

| Criterion | OTLP gRPC | OTLP HTTP |
| --- | --- | --- |
| Transport | gRPC | HTTP |
| Common Collector port | 4317 | 4318 |
| Protocol config | `grpc` | `http/protobuf` |
| Best suited for | Environments with stable gRPC support | Environments with HTTP proxies or HTTP-first networks |
| Java exporter | `opentelemetry-exporter-otlp` | `opentelemetry-exporter-otlp-http` |

gRPC endpoint example:

```text
http://otel-collector:4317
```

HTTP endpoint example:

```text
http://otel-collector:4318
```

With OTLP/HTTP, receivers typically expose signal-specific paths such as `/v1/traces`, `/v1/metrics`, and `/v1/logs`. Exporters usually handle appending those paths automatically when given the root endpoint. Check the endpoint documentation of the SDK and Collector to avoid appending paths twice.

Production transport requires TLS and proper authentication. Unencrypted HTTP examples are suitable only for test environments or controlled networks.

## 7. Using SDK Autoconfigure

Once the SDK, autoconfigure, and exporter are on the classpath, the application can initialize the SDK from configuration instead of manually wiring every provider and exporter.

Example:

```java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.autoconfigure.AutoConfiguredOpenTelemetrySdk;

public final class TelemetryRuntime {
    private final OpenTelemetrySdk sdk;

    public TelemetryRuntime() {
        this.sdk = AutoConfiguredOpenTelemetrySdk.builder()
            .build()
            .getOpenTelemetrySdk();
    }

    public OpenTelemetrySdk getSdk() {
        return sdk;
    }

    public void shutdown() {
        sdk.close();
    }
}
```

This code illustrates how to initialize the SDK via autoconfigure. In a Spring Boot application, create and manage this object in a central configuration aligned with the application lifecycle, then inject the OpenTelemetry API into components requiring instrumentation. Do not instantiate the SDK inside every controller or service.

Autoconfigure can read configuration from environment variables or system properties. Example:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

This configuration assumes the OTLP gRPC exporter is on the classpath and the Collector accepts gRPC at the declared endpoint. If using HTTP, update the exporter dependency, protocol, and endpoint accordingly. Confirm that enabled signals have matching implementations in your SDK version.

### 7.1 How Does Autoconfigure Discover Exporters?

Exporters and extensions typically register integrations via Java's Service Provider Interface (SPI). Autoconfigure scans components packaged on the classpath, reads configuration, and builds the corresponding pipelines.

This means:

- Having the SDK without an exporter: the SDK can still initialize, but the desired OTLP exporter will not be present.
- Having an exporter without enabling autoconfigure or configuring the pipeline: the exporter may remain unused.
- Selecting an exporter in configuration without the dependency on the classpath: initialization may fail or fail to create the exporter.
- Having multiple extensions: verify their ordering, compatibility, and configuration.

Autoconfigure reduces initialization boilerplate, but does not eliminate the need to manage dependencies. The dependency tree still needs review and versions must stay aligned.

## 8. Integration in a Spring Boot Application

There are several common integration paths. Your choice depends on whether the team wants to manage the SDK directly or let a starter or agent handle it.

### 8.1 Configuring the SDK Manually in Spring

If the application manages its own SDK, declare a bean or configuration class that builds the OpenTelemetry SDK once for the application lifecycle. Services receive `Tracer` or `OpenTelemetry` via dependency injection.

Principles:

- Create the SDK in one central configuration location.
- Share the Resource and propagation configuration across signals.
- Have only one SDK owner in the process.
- Ensure the SDK shuts down when the application stops.
- Do not instantiate separate exporters or providers inside individual business beans.

When using the Spring lifecycle, use a shutdown callback or bean destruction hook to close the SDK. Shutdown must allow processors and exporters time to flush queued data.

### 8.2 Using the Spring Boot Starter

OpenTelemetry Java instrumentation provides a starter for Spring Boot for corresponding versions. The starter integrates configuration and instrumentation following Spring conventions. When choosing a starter:

- Use an artifact and version compatible with Spring Boot, Java, and OpenTelemetry.
- Read the documentation for your exact major version, as configuration properties and instrumentation scope can change.
- Identify which SDK and exporters the starter already provides.
- Avoid declaring another self-managed SDK if the starter already owns the SDK.
- Check whether other auto-configurations in the application create duplicate exporters or providers.

Do not mix configuration guides for the starter, Java agent, and self-managed SDK without defining which component owns the SDK. If you only need automatic JVM-level instrumentation, the Java agent may be simpler. If you want configuration tightly tied to the Spring lifecycle, the starter may be a good fit.

### 8.3 Using the Java Agent

The Java agent typically bundles the SDK and many instrumentation modules. If you use the agent to manage telemetry, you normally do not need to add an independent SDK just to enable exporters or configure pipelines. Business code can reference the OpenTelemetry API to add custom spans, while keeping the API version compatible with the agent runtime.

Agent configuration is usually passed via environment variables or system properties. The agent initializes before the application and automatically instruments supported libraries. Check startup logs to confirm that the agent and instrumentations actually loaded.

## 9. Manual SDK Configuration or Autoconfigure?

| Criterion | Manually Configured SDK | SDK Autoconfigure |
| --- | --- | --- |
| Initialization | Create providers, processors, readers, and exporters with builders | Reads configuration and discovers exporters/extensions |
| Control | Explicit control over each component and order | Depends on configuration and classpath components |
| Best suited for | Applications with custom pipelines or code-driven configuration | Applications needing environment-driven configuration |
| Changing endpoints | May require code configuration changes | Typically changes environment/system properties |
| Risks | More boilerplate and easy to miss lifecycle handling | Missing dependencies or config mismatch with classpath |

A manual SDK is helpful when complex pipeline customization is needed. Autoconfigure fits when the same application deploys across environments where differences mainly involve endpoints, Resource, sampling, or exporters.

Neither option replaces testing actual data. After initialization, verify that spans, metrics, and logs are created properly, the Resource is accurate, and the exporter sends data successfully.

## 10. Managing Dependencies and Avoiding Conflicts

OpenTelemetry often coexists with the Java agent, a Spring Boot starter, logging bridges, and instrumentation libraries. If each component brings a different API or SDK version, class loading errors, `NoSuchMethodError`, or inconsistent behavior can occur.

Management principles:

1. Use the OpenTelemetry BOM to synchronize artifacts from the same release line.
2. Inspect the dependency tree after adding starters or instrumentations.
3. Avoid bundling the SDK into a shared library when the host application already manages the SDK.
4. Do not initialize global OpenTelemetry multiple times.
5. Avoid putting both gRPC and HTTP exporters on the runtime classpath unnecessarily.
6. Clearly designate the agent, starter, or application code as the SDK configuration owner.
7. Pin agent and starter versions to tested releases.
8. Verify compatibility with your Java and Spring Boot versions.

You can inspect the dependency tree with Maven:

```bash
mvn dependency:tree
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

If multiple OpenTelemetry versions are detected, trace which dependency pulls them in and resolve via the BOM, constraints, or targeted exclusions. Do not add broad exclusions indiscriminately, as they may strip modules that a starter needs to function.

## 11. Choosing Dependencies for Traces, Metrics, and Logs

Not every application needs all three signals from day one. Define your observability goals and matching dependencies.

| Need | Required Components | Points to Verify |
| --- | --- | --- |
| Create manual spans | Trace API | Active SDK present to collect spans |
| Export traces via OTLP | Trace SDK + OTLP exporter | Protocol, endpoint, sampling |
| Create manual metrics | Metrics API | SDK MeterProvider and reader |
| Export metrics via OTLP | Metric SDK + OTLP exporter | Temporality, aggregation, reader interval |
| Create log records via OTel API | Logs API | Compatible Logs SDK and exporter |
| Send framework logs with trace context | Appropriate logging bridge/appender or instrumentation | No duplication with existing logging pipeline |
| Initialize pipelines from config | SDK autoconfigure | Exporter and extensions present on classpath |

If the application already uses a dedicated log collection system, you do not necessarily have to migrate all logs to OpenTelemetry immediately. You can keep the existing logging pipeline while adding trace ID/span ID to the log pattern if supported by the integration. What matters is having correlated context and avoiding duplicate shipping.

## 12. Verifying Configuration After Initialization

After adding dependencies and configuration, run a small verification flow:

1. Confirm the application starts without class loading or autoconfigure errors.
2. Check startup logs showing that exporters and instrumentations are configured.
3. Send a test request to a Spring Boot endpoint.
4. Confirm the server span appears with a Resource containing the right `service.name`.
5. Trigger a dependency call such as JDBC or HTTP client and verify child spans.
6. Record a test metric and confirm the metric reader/exporter works.
7. If using a logs pipeline, verify log records include trace context and are not duplicated.
8. Verify the Collector receives the expected protocol and forwards data successfully.
9. Stop the application gracefully and confirm final data is flushed.

Common issues:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No telemetry despite API calls | Only API is present without SDK, or SDK is not registered | Add SDK or use an agent/starter that manages the SDK |
| Autoconfigure cannot find exporter | Missing exporter dependency or wrong artifact chosen | Add the right exporter for the protocol |
| Cannot connect to Collector | Wrong endpoint, port, protocol, TLS, or DNS | Check receiver and exporter configuration |
| Class loading errors | Conflicting dependency versions | Use the BOM and inspect the dependency tree |
| Duplicate spans | Overlapping agent, starter, and custom instrumentation | Clarify the SDK owner and instrumentation scope |
| Metrics do not appear | Missing reader or metrics exporter not enabled | Check MeterProvider, reader, and pipeline |
| Logs lack trace ID | Logging bridge does not propagate context or log occurs outside a span | Check logging integration and context |
| Data lost on shutdown | SDK not flushed or closed too early | Tie SDK shutdown to application lifecycle and configure timeout |

## 13. Dependency Selection Checklist

- [ ] Identify whether the application uses the Java agent, Spring Boot starter, or self-managed SDK.
- [ ] Add only the API to libraries being instrumented; let the host application choose the SDK.
- [ ] Add the SDK when the application manages its own pipeline.
- [ ] Choose the right exporter: OTLP gRPC or OTLP HTTP.
- [ ] Add SDK autoconfigure if initialization via environment/system properties is needed.
- [ ] Use the OpenTelemetry BOM to align versions.
- [ ] Check separate logs modules or logging bridges if exporting logs.
- [ ] Avoid multiple SDKs or multiple global instances in the same process.
- [ ] Inspect the dependency tree and compatibility.
- [ ] Verify traces, metrics, logs, Resource, and shutdown flush in the runtime environment.

Choosing the right API, SDK, exporter, and autoconfigure components gives a Java/Spring Boot application a consistent telemetry pipeline. The API keeps instrumentation code decoupled from backends; the SDK manages data in-process; the exporter ships data over OTLP; autoconfigure simplifies environment-specific configuration. By designating a single component responsible for SDK initialization and managing dependencies with a BOM, the application can expand instrumentation while maintaining control over versions, performance, and telemetry lifecycle.
