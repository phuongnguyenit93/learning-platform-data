# Programmatic Configuration vs. Autoconfigure

OpenTelemetry Java provides two main ways to configure the SDK. An application can create providers, processors, readers, and exporters directly in Java code, or use the **autoconfigure** mechanism so the SDK reads configuration from environment variables, system properties, and built-in configuration sources. Both approaches produce an `OpenTelemetry` instance for instrumentation and business code to use.

For Java/Spring Boot applications, this choice determines where the SDK is managed, how configuration changes across environments, and how its lifecycle connects to the application. This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, focusing on choosing the right configuration approach, coordinating Resource and the three signals (traces/metrics/logs), managing precedence, and verifying the effective configuration before release.

## 1. Two Ways to Configure the SDK

**Programmatic configuration** means the application directly creates the `Resource`, exporters, processors, or readers and attaches them to the providers. This approach provides granular control over pipeline structure and values generated from application logic.

**Autoconfigure** means an SDK initialization component reads configuration properties, selects the appropriate exporters, samplers, propagators, and Resource, and builds the providers. The application mainly supplies deployment-environment values rather than assembling each component manually.

| Criterion | Programmatic Configuration | Autoconfigure |
|---|---|---|
| How it is declared | Create providers and pipelines in Java | Properties, environment variables, system properties, or property supplier |
| Control | Granular down to each processor, reader, and exporter | Based on options supported by the SDK/distribution |
| Environment changes | Requires injecting configuration into code or a factory | Easy to change via deployment configuration |
| Spring Boot integration | Register beans and manage lifecycle | A starter can autoconfigure the SDK following the Spring lifecycle |
| Best suited when | A custom pipeline or controlled dynamic configuration is needed | Consistent configuration and multi-environment operations are needed |

The two approaches should not create two independent SDK instances in the same process. Choose one mechanism to own provider initialization. If you need to add a few custom values, prefer autoconfigure extension mechanisms or a property supplier rather than building a parallel SDK.

## 2. Preparing Dependencies and Managing Versions

For manual configuration, the application typically needs the OpenTelemetry API, SDK, and the corresponding exporters. For autoconfigure, add the autoconfigure module along with the exporters the configuration will use. Use a BOM to keep OpenTelemetry artifacts on compatible versions.

Example Maven dependency management:

```xml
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

<dependencies>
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

This is an illustrative dependency set for an application using the SDK and autoconfigure directly. If you use a Spring Boot starter or the Java agent, most dependencies and SDK initialization are already managed by that integration; avoid adding duplicate modules just to create a second SDK. Choose a BOM version compatible with Java, Spring Boot, the agent/starter, and the instrumentations in use.

## 3. Direct Configuration in Java

With programmatic configuration, the application decides the Resource, sampler, processors, readers, and exporters itself. This approach is useful when a custom pipeline is required, such as specific metric Views or custom span processors.

### 3.1. Creating the Resource

The Resource describes the service and instance emitting telemetry. You should create the Resource once and share it across the providers:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), environment
    ))
);
```

`environment` should come from deployment configuration such as `staging` or `production`. Do not attach request IDs, user IDs, or order IDs to the Resource because they change per request.

### 3.2. Creating Exporters and Providers

The following example illustrates a Java configuration using OTLP/gRPC for all three signals:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter)
            .setInterval(Duration.ofSeconds(30))
            .build()
    )
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

The `0.10` ratio and 30-second interval are illustrative values only. Choose sampling based on traffic and investigation goals; choose the metric interval based on update latency and export cost. Queue sizes, batch sizes, and timeouts also need tuning according to actual load.

### 3.3. Combining into OpenTelemetrySdk

After creating the providers, attach them to a shared facade:

```java
OpenTelemetrySdk openTelemetrySdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .setPropagators(ContextPropagators.create(
        TextMapPropagator.composite(
            W3CTraceContextPropagator.getInstance(),
            W3CBaggagePropagator.getInstance()
        )
    ))
    .build();
```

Application code and instrumentation use this same instance to obtain a `Tracer`, `Meter`, or logger. In Spring Boot, register the SDK as a singleton bean and inject it into the components that need it. Do not create new providers inside each service bean or per request.

When managing providers manually, the application must also manage flushing and shutdown. When the Spring context closes, call `forceFlush()` if needed and then `shutdown()` on the providers within a bounded timeout. If your SDK version provides an API to close the combined facade, you still need to understand which providers the facade owns to avoid duplicate shutdowns.

## 4. Configuration with Autoconfigure

Autoconfigure builds the SDK from standard properties. The application provides values such as service name, endpoint, protocol, exporter, propagator, and sampler; the initialization mechanism constructs the corresponding providers and components.

### 4.1. Configuration via Environment Variables

Example configuration in a deployment environment:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production

OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage

OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Environment variables separate configuration from the artifact. The same image can run across multiple environments with the appropriate `OTEL_SERVICE_NAME`, version, environment, and endpoint. For OTLP/gRPC, the default port is typically `4317`; for OTLP/HTTP protobuf, it is typically `4318` and the protocol is `http/protobuf`. The endpoint and protocol must match the receiver enabled on the Collector.

### 4.2. Configuration via System Properties

If launching the JVM directly, properties can be passed with the `-D` option:

```bash
java \
  -Dotel.service.name=checkout-api \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -Dotel.metrics.exporter=otlp \
  -Dotel.logs.exporter=otlp \
  -jar checkout-api.jar
```

System properties are useful when configuration is passed via startup scripts or container JVM options. Avoid placing secrets directly on the command line because command lines can be observed by users or processes with sufficient privileges. Use a secret store and authentication mechanisms supported by the exporter.

### 4.3. Using AutoConfiguredOpenTelemetrySdk in Java

The application can invoke SDK autoconfigure directly instead of creating each provider manually. Example using a property supplier to supply values from application configuration:

```java
Map<String, String> properties = Map.of(
    "otel.service.name", "checkout-api",
    "otel.resource.attributes", "service.namespace=commerce,service.version=2.8.0",
    "otel.exporter.otlp.endpoint", "http://otel-collector:4317",
    "otel.exporter.otlp.protocol", "grpc",
    "otel.traces.exporter", "otlp",
    "otel.metrics.exporter", "otlp",
    "otel.logs.exporter", "otlp",
    "otel.propagators", "tracecontext,baggage"
);

AutoConfiguredOpenTelemetrySdk configuredSdk =
    AutoConfiguredOpenTelemetrySdk.builder()
        .addPropertiesSupplier(() -> properties)
        .build();

OpenTelemetrySdk openTelemetrySdk = configuredSdk.getOpenTelemetrySdk();
```

A property supplier is useful when you want to pull part of the configuration from internal configuration while still letting autoconfigure build the providers and pipelines. Extension APIs such as customizers or suppliers may vary across versions; use the exact API of the autoconfigure artifact managed in your BOM. If registering the SDK into the global slot, do so intentionally and only once per JVM; if the application uses Spring dependency injection, you can usually inject the instance instead of registering globally.

### 4.4. Configuration via Properties Files

Some distributions have their own mechanism for loading configuration files. For example, the Java agent supports `otel.javaagent.configuration-file` to specify an agent properties file. This is a Java agent mechanism and should not be confused with standalone SDK autoconfigure automatically reading any Spring Boot `application.properties` file.

When using a Spring Boot starter, whether `otel.*` properties are bound from the Spring Environment depends on the starter and its version. Check the documentation for your exact version. For standalone SDK autoconfigure, the common sources are system properties, environment variables, and property suppliers registered in code. Spring's `application.properties` does not automatically become a configuration source for every distribution.

## 5. Important Configuration Property Groups

| Group | Example Keys | Purpose |
|---|---|---|
| Service/Resource | `otel.service.name`, `otel.resource.attributes` | Identify the service and environment |
| Exporter | `otel.traces.exporter`, `otel.metrics.exporter`, `otel.logs.exporter` | Enable/disable exporters per signal |
| OTLP | `otel.exporter.otlp.endpoint`, `otel.exporter.otlp.protocol` | Select Collector endpoint and protocol |
| Sampling | `otel.traces.sampler`, `otel.traces.sampler.arg` | Control the ratio of traces retained |
| Propagation | `otel.propagators` | Select context propagation formats |
| Instrumentation | `otel.instrumentation.*` | Control supported integrations |

Not every key is supported by every version or distribution. Some options apply only to the Java agent, some belong to SDK autoconfigure, and a starter may add its own properties. When configuration has no effect, check the reference for the exact version in use and inspect SDK startup logs.

## 6. Configuration Sources and Precedence

An application can receive configuration from multiple places: default values, application properties, system properties, environment variables, property suppliers, or Spring Environment. If the same key is set in multiple sources, the final value depends on the resolution order of the autoconfigure mechanism and distribution.

In standard Java SDK configuration, system properties and environment variables are common sources; system properties can typically take precedence over environment variables when the same key is declared. Property suppliers and Spring integrations may introduce additional rules. Do not rely on implicit ordering if the application requires predictable configuration.

An operationally clean convention:

1. Place non-sensitive defaults in deployment configuration or a property supplier.
2. Set service name, version, environment, and endpoint in release/deployment management.
3. Store credentials in a secret store or secure authentication mechanism.
4. Avoid declaring the same key across code, system properties, and environment without a clear reason.
5. Verify the effective Resource, exporters, and sampler after SDK initialization.

For Resources merged from multiple sources, Resource merging also has its own order: attributes of a Resource merged later can replace matching keys from an earlier Resource. Therefore, distinguish between precedence across **configuration sources** and precedence when **merging Resources**; those two steps are not necessarily identical.

## 7. Integrating with Spring Boot

For a Spring Boot application, choose one mechanism to manage the SDK:

- **OpenTelemetry Spring Boot starter:** integrates the SDK and instrumentation following Spring conventions. Configure the properties supported by the starter and let the starter manage provider lifecycle.
- **Java agent:** configure via JVM options or environment; the agent initializes the SDK and instruments libraries at JVM startup.
- **Manual SDK/autoconfigure:** the application registers a bean holding `OpenTelemetry`/`OpenTelemetrySdk` and manages its lifecycle.

Do not combine the starter and the Java agent to instrument the same library unless explicit exclusions are configured. Likewise, do not create an `SdkTracerProvider` alongside a provider owned by the starter or agent. Those setups can produce duplicate spans, metrics with different Resources, or multiple log export paths.

If you need to use `application.properties`, confirm whether the specific starter binds `otel.*` keys from the Spring Environment. With manual configuration, you can read Spring's `Environment` and pass the needed values into a factory or property supplier. Do not copy the entire Spring Environment into telemetry; extract only allowed keys.

## 8. Choosing an Approach by Scenario

| Scenario | Suitable Approach | Reason |
|---|---|---|
| Standard Spring Boot service across multiple environments | Starter/autoconfigure | Share deployment configuration and reduce initialization code |
| Using the Java agent to instrument a legacy application | Agent configuration | No source code changes needed for common instrumentation |
| Need custom Views/processors or a specialized pipeline | Programmatic SDK | Direct control over SDK components |
| Only need to vary endpoint, service version, and sampler by environment | Autoconfigure | Easily changed via deployment variables |
| Need properties pulled from an internal config system | Property supplier or Spring factory | Connects application config with autoconfigure in a controlled way |

You can combine declarative configuration with some code-level customization, while still maintaining a single SDK instance and one lifecycle owner. For example, a property supplier can provide the endpoint and service metadata while autoconfigure still builds the providers and exporters.

## 9. Verifying Effective Configuration

A successful application startup does not prove the SDK is sending telemetry correctly. After configuring, send a test request and verify:

1. Does the Resource have the correct `service.name`, `service.version`, and `deployment.environment.name`?
2. Do traces appear at the Collector; does the sampler retain traces as expected?
3. Are metrics read periodically and exported via the intended reader/exporter?
4. Are logs forwarded through the chosen bridge/appender with trace correlation where appropriate?
5. Is `traceparent` injected/extracted when requests cross to another service?
6. Do the endpoint and protocol match the Collector receiver?
7. Does shutdown flush buffered batch data within the bounded wait timeout?

| Symptom | Common Cause | How to Check |
|---|---|---|
| No telemetry seen | Only API present, SDK not initialized, or exporter disabled | Check dependencies, providers, and exporter config |
| Configuration value has no effect | Key placed in a source not read by the distribution | Check supported sources and effective values |
| Only traces are sent | Only trace exporter enabled or missing reader/processor for other signals | Check each signal individually |
| Collector rejects connections | Wrong endpoint, protocol, TLS, or port | Compare exporter config against the OTLP receiver |
| Duplicate spans | Agent, starter, and custom instrumentation all creating spans | Assign a single owner per integration |
| Telemetry lost on stop | Missing flush/shutdown or timeout too short | Check lifecycle handling and shutdown result |

## 10. Configuration Security and Reliability

Endpoints, protocols, samplers, and Resources are usually not secrets, but credentials, certificates, and auth headers must be managed separately. Do not put tokens into source code, command lines, or Resource attributes. When sending across untrusted networks, configure appropriate TLS and authentication for the exporter/Collector.

Do not dump all environment variables into the Resource or logs. Select only attributes useful for diagnostics; exclude secrets, personal data, and unnecessary business data. Limit metric attribute cardinality to avoid increased memory usage and backend costs.

Autoconfigure does not replace pipeline monitoring. Batch queues can fill up, the Collector can lose connectivity, and exporters can time out. Set appropriate queue, batch, timeout, and shutdown limits, and ensure telemetry failures do not break the primary business flow.

## 11. Implementation Workflow

When configuring OpenTelemetry for a Java/Spring Boot application:

1. Choose one mechanism to own the SDK: programmatic, autoconfigure, Spring Boot starter, or Java agent.
2. Manage API, SDK, autoconfigure, exporter, and instrumentation versions with a compatible BOM.
3. Define the Resource and standard sources for service name, version, environment, and instance.
4. If configuring in code, create the Resource, exporters, processors/readers, and three providers, then attach them to one `OpenTelemetrySdk`.
5. If using autoconfigure, declare `otel.*` keys in sources supported by your distribution; use a property supplier when pulling config from the application.
6. Verify precedence among system properties, environment variables, Spring Environment, and suppliers.
7. Verify each pipeline—traces, metrics, logs—and propagation through the Collector.
8. Manage flush/shutdown, credentials, TLS, cardinality, and sensitive data.

## 12. Key Takeaways

- Programmatic configuration builds providers and pipelines directly in Java code.
- Autoconfigure reads configuration properties and creates the SDK; supported sources depend on the SDK, agent, or starter in use.
- Choose one SDK owner per process to avoid duplicate providers and instrumentation.
- The three signals require separate exporter and pipeline configuration; enabling traces does not automatically enable metrics or logs.
- Resource, endpoint, protocol, sampler, and propagators should be managed per deployment environment.
- `application.properties` is not automatically read by every autoconfigure distribution; check support for your specific starter/version.
- Verify effective configuration values using actual telemetry at the Collector/backend.
- Manage credentials, TLS, queues, timeouts, and shutdown as part of production configuration.
