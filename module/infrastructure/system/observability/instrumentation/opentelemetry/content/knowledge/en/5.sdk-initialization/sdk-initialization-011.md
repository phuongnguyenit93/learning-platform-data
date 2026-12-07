# Managing the SDK in Standalone vs. Framework-Managed Applications

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain responsibilities for initializing, configuring, and closing the OpenTelemetry SDK within the application lifecycle.
- Distinguish standalone applications that manage their own SDK from applications delegating management to the Spring container or auto-configuration.
- Design a shared SDK for traces, metrics, and logs with appropriate resource, sampler, exporters, and processors.
- Structure dependency injection so business code uses the OpenTelemetry API without creating the SDK itself.
- Manage shutdown, flushing, and export error handling when the application stops.
- Recognize conflicts caused by initializing multiple SDKs, registering global multiple times, or combining overlapping instrumentation mechanisms.

## 1. Why Manage the SDK Lifecycle?

The OpenTelemetry SDK executes telemetry creation and export. It receives calls from the API, manages providers for traces, metrics, and logs, applies resource and sampling settings, processes data through processors, and ships it to backends via exporters.

The SDK typically allocates stateful components and resources that must be managed:

- Batch processors buffer spans or log records before sending.
- Metric readers collect and export measurements periodically.
- Exporters manage connections, timeouts, and data transmission.
- Providers hold configuration and resources for each signal type.
- The SDK may register a global OpenTelemetry object for libraries in the process to share.

If an application builds the SDK repeatedly, telemetry can split across pipelines, duplicate exports, carry mismatched resources, or waste system resources. If the SDK closes prematurely, buffered data may go unsent. If the application exits without closing the SDK cleanly, export threads and background resources may fail to release as expected.

Therefore, SDK management must align with the process or application context lifecycle. The SDK is initialized once at bootstrap, shared across components needing instrumentation, and closed after the application has stopped accepting observable work.

## 2. Components Inside an SDK

A complete SDK setup generally includes these layers:

| Component | Responsibility | Example |
|---|---|---|
| Resource | Describes the service and environment emitting telemetry | `service.name`, `service.version` |
| Tracer provider | Creates and manages tracers, samplers, and span processors | `SdkTracerProvider` |
| Meter provider | Creates meters, metric readers, and aggregations | `SdkMeterProvider` |
| Logger provider | Creates loggers and log record processors | `SdkLoggerProvider` |
| Processor / reader | Batches, processes, and schedules data before export | `BatchSpanProcessor`, `PeriodicMetricReader` |
| Exporter | Sends telemetry to the Collector or backend | OTLP gRPC exporter |
| Propagators | Carries trace context across service boundaries | W3C Trace Context |
| OpenTelemetry SDK | Combines providers and propagators into one shared object | `OpenTelemetrySdk` |

The three signal types have distinct providers, yet should normally share one resource so backends recognize the same service. Processors and exporters are also configured per signal. An application only needs providers for the signals it actually uses; creating all three is not mandatory in every case.

The OpenTelemetry API and SDK serve different roles. Business code and libraries should depend on the API to acquire tracers, meters, or loggers. Only the application startup layer chooses the SDK, exporters, samplers, and lifecycle rules. This separation prevents libraries from forcing a backend or telemetry configuration onto host applications.

## 3. Two SDK Ownership Models

Two design questions must be answered:

1. Which component creates and configures the SDK?
2. Which component closes the SDK when the application stops?

In a standalone application, application bootstrap code usually owns both responsibilities. In a framework-managed application, the Spring container or starter can build the SDK, expose it for dependency injection, and close it when the application context shuts down.

| Aspect | Standalone Application | Framework-Managed Application |
|---|---|---|
| Initialization point | Application `main` or bootstrap | Auto-configuration or bean configuration |
| Where the SDK lives | Created by bootstrap and passed to components | Container manages a shared bean |
| Dependency injection | Application passes manually via constructor or factory | Spring injects bean by type |
| Shutdown | Bootstrap closes the SDK after application work stops | Container invokes destroy method when context closes |
| Configuration | Initialization code and environment config | Properties, environment variables, or beans per integration |
| Primary responsibility | Application development team | Starter/framework and app config team, depending on model |

The vital point is having one primary owner for the SDK per process. If a Java agent or starter already builds and manages the SDK, the application should not instantiate another SDK for the same telemetry stream without an explicit design.

## 4. Managing the SDK in a Standalone Java Application

A standalone application controls its own entry and exit points, such as a Java process running a batch job, worker, or custom-bootstrapped service. Startup code can build the SDK, pass the `OpenTelemetry` object to consumers, and close the SDK in a `finally` block.

### 4.1. Creating the SDK at Bootstrap

The following example shows configuring all three providers and exporting over OTLP gRPC. Use compatible OpenTelemetry SDK and OTLP exporter artifacts; versions can be aligned using the OpenTelemetry BOM.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;

public final class TelemetryBootstrap {
    private TelemetryBootstrap() {}

    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.of(
                    AttributeKey.stringKey("service.name"), "order-worker",
                    AttributeKey.stringKey("service.version"), "1.4.0",
                    AttributeKey.stringKey("deployment.environment.name"), "production"
                )
            )
        );

        var spanExporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        var metricExporter = OtlpGrpcMetricExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        var logExporter = OtlpGrpcLogRecordExporter.builder()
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
                PeriodicMetricReader.builder(metricExporter).build()
            )
            .build();

        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(
                BatchLogRecordProcessor.builder(logExporter).build()
            )
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(
                ContextPropagators.create(W3CTraceContextPropagator.getInstance())
            )
            .build();
    }
}
~~~

This example focuses on management structure. Endpoints, TLS, authentication, sampling, metric intervals, and batch settings must be tuned to the environment. If the application uses only traces, omit the meter and logger providers and their exporters. If baggage needs propagation, configure the corresponding propagator rather than assuming W3C Trace Context automatically propagates every context type.

The Resource is created once and shared across providers. The sampler is configured on the tracer provider; the metric reader drives metric exports; batch processors buffer spans and log records. Never instantiate a new exporter or provider per request.

### 4.2. Passing the SDK to Consuming Components

After building the SDK, bootstrap code can pass the `OpenTelemetry` interface to components needing instrumentation:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrderWorker {
    private final Tracer tracer;

    public OrderWorker(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.order-worker");
    }

    public void processOrder() {
        var span = tracer.spanBuilder("order.process").startSpan();
        try {
            // Execute worker logic.
        } catch (RuntimeException exception) {
            span.recordException(exception);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

This snippet illustrates obtaining a `Tracer` from the injected `OpenTelemetry` object. In real processing, activate the span in the current context using `Scope` whenever nested operations must continue the trace; the condensed snippet shows only retrieving the tracer and ending the span.

Constructor injection keeps dependencies explicit and simplifies testing. Business components do not need to know where exporters send data, where the Collector runs, or which sampler the SDK uses.

### 4.3. Closing the SDK When the Application Stops

Bootstrap code is responsible for closing the SDK after the application stops accepting work and active tasks finish or cancel per policy:

~~~java
public final class Main {
    public static void main(String[] args) {
        var openTelemetry = TelemetryBootstrap.create();

        try {
            var worker = new OrderWorker(openTelemetry);
            worker.runUntilStopped();
        } finally {
            openTelemetry.close();
        }
    }
}
~~~

`runUntilStopped()` is an illustrative name for the application's processing loop or wait mechanism. In real systems, the shutdown sequence should stop accepting new work, wait for or cancel running work, and then close the SDK. Closing the SDK while workers are still producing spans can prevent final operations from exporting fully.

Closing the SDK instructs providers to stop and complete shutdown according to each component's capabilities. Configure appropriate timeouts and queues; full delivery cannot be guaranteed if the backend is disconnected or process stop time is constrained.

## 5. Managing the SDK in Spring Boot

Spring Boot manages the application context, dependency injection, and bean lifecycles. Accordingly, the SDK can be managed either through auto-configured integration or by declaring a single SDK bean managed by Spring.

### 5.1. Using a Spring Boot Starter or Auto-Configuration

When using an OpenTelemetry Spring Boot starter or compatible auto-configuration integration, the integration creates and configures the SDK per its version. The application provides configuration values such as service name, OTLP endpoint, resource attributes, sampler, and protocol via environment variables or supported properties.

Environment variable configuration example:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

`OTEL_*` variables are the standard configuration mechanism generally supported by the OpenTelemetry Java SDK and Java agent. Direct mapping from `application.yaml`, exact property names, and configuration coverage depend on the specific starter or auto-configuration in use. Consult documentation for your exact version rather than assuming every integration supports the exact same properties.

In this model:

- The integration initializes the SDK and providers from configuration.
- The Spring container manages the beans provided by the integration.
- Application code obtains `OpenTelemetry` or corresponding APIs via dependency injection when exposed as beans.
- The application does not create a parallel set of providers and exporters itself.

When business spans are needed, use the API exposed by the integration. Do not build a second SDK just to add a custom tracer.

### 5.2. Defining a Self-Created SDK Bean Managed by Spring

Some applications need custom configuration or do not use a starter. In those cases, declare a bean returning `OpenTelemetrySdk`. Spring manages the bean and invokes its destroy method when the application context shuts down.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    public OpenTelemetrySdk openTelemetrySdk() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(
                Attributes.of(
                    AttributeKey.stringKey("service.name"), "order-service",
                    AttributeKey.stringKey("service.version"), "2.3.1"
                )
            )
        );

        var exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();
    }
}
~~~

Spring instantiates the bean once per application context and calls `close` during context teardown. Services can inject the `OpenTelemetry` interface because `OpenTelemetrySdk` implements it:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer;

    public OrderService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.orders");
    }

    public void validate() {
        var span = tracer.spanBuilder("order.validate").startSpan();
        try {
            // Validate order rules.
        } finally {
            span.end();
        }
    }
}
~~~

This Spring bean example configures tracing only to highlight ownership and shutdown. If the application needs metrics or logs, add the corresponding providers and exporters to the exact same `OpenTelemetrySdk`. Never declare a second SDK bean for the same purpose.

Do not combine a custom SDK bean with a starter that already manages the SDK unless an explicit integration design exists. Two mechanisms creating providers can duplicate instrumentation, exporters, and resources.

### 5.3. Java Agent in a Spring Boot Application

The Java agent is another option: loaded into the JVM before the application starts, it automatically instruments supported frameworks and libraries and manages the SDK according to agent configuration.

Startup command example:

~~~bash
java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

When using the agent, configuration is typically passed via `OTEL_*` environment variables or system properties. Application code can add manual instrumentation via the OpenTelemetry API; when retrieving the global instance, access it only after the agent initializes as documented by the agent.

Do not run the Java agent alongside another integration that instruments the same libraries without verifying compatibility. Two mechanisms can produce duplicate spans or two collection paths. If used concurrently, clearly establish who owns the SDK and which instrumentations are enabled or disabled.

## 6. Global OpenTelemetry and Dependency Injection

OpenTelemetry Java offers `GlobalOpenTelemetry` to expose a shared `OpenTelemetry` object across the JVM. This is helpful for libraries or instrumentation needing to look up the instance registered by the application or agent.

Global is process-wide static state. Registration should happen once at startup. Registering global from service constructors, multiple modules, or per-context creation can trigger conflicts and make behavior order-dependent.

Guiding principles:

- Prefer constructor injection in Spring applications to keep dependencies visible and testable.
- In standalone applications, pass `OpenTelemetry` via constructors or factories instead of letting every class access global.
- Register global only when libraries or agents require it; never register multiple times.
- Avoid calling global too early before the expected SDK registration, especially in static initializers.
- Never let shared libraries build, register, or close the host application's SDK.

When using a Java agent or starter that manages global, follow the integration's documented way to access the instance. If a Spring bean creates the SDK without registering global, inject that bean; calling `GlobalOpenTelemetry` will not automatically resolve to every Spring-managed `OpenTelemetry` bean.

## 7. Managing Environment-Specific Configuration

The SDK should receive deployment-specific settings rather than hardcoding endpoints or credentials in source code.

Common configuration groups:

| Group | Examples | Rationale |
|---|---|---|
| Service identity | `service.name`, `service.version` | Groups telemetry by service and release |
| Resource | environment, instance, host, or container | Provides source-origin context |
| Export | OTLP endpoint, protocol, TLS | Selects destination and transport |
| Sampling | parent-based, trace ID ratio | Controls trace retention volume |
| Batch and timeout | batch size, schedule delay, export timeout | Balances latency and export efficiency |
| Metric | export interval, aggregation | Controls collection cadence and aggregation |
| Security | credentials, certificates, headers | Protects transport and export permissions |

Never commit tokens, passwords, or private certificates directly in source code or checked-in config files. Use secret stores or the deployment platform's credential injection.

Additionally, designate one authoritative configuration source for `service.name`, `service.version`, and environment. If values appear simultaneously in environment variables, system properties, and code, verify the precedence rules of your integration.

## 8. Shutdown, Flush, and Export Error Handling

Shutdown is part of SDK management, not an afterthought. Before closing the SDK, the application should finish or halt work still generating telemetry.

An appropriate sequence:

1. Stop accepting new requests, messages, or jobs.
2. Wait for running requests and tasks to finish within allowed time limits.
3. If needed, request flushing pending data via provider APIs.
4. Close the SDK so providers and processors execute shutdown.
5. Exit the process.

Batch processors and metric readers may run on independent export intervals. Telemetry created right before shutdown might not have reached the next tick yet; shutdown/flush handles completing pending items within timeout limits.

Still, flushing is not an absolute delivery guarantee. If the Collector or backend disconnects, queues fill, timeouts expire, or the process is forcefully killed, some telemetry can still be lost. Configure appropriate retries, timeouts, and queues on the SDK/Collector, and monitor export errors.

In Spring Boot, a bean destroy method aligns SDK shutdown with the application context lifecycle. Ensure graceful shutdown allows enough time to finish active work before the SDK closes. For asynchronous workers, stop executors or consumers in strict dependency order.

## 9. Dependency Versions and Compatibility

OpenTelemetry Java components ship across multiple artifacts: API, SDK, exporters, and instrumentation. Their versions must be compatible. Use the OpenTelemetry BOM to avoid accidentally mixing API, SDK, and exporter releases that do not match.

Principles:

- Do not mix API, SDK, and OTLP exporter versions arbitrarily.
- Check the minimum supported Java version for the SDK, agent, and starter.
- Verify the compatibility matrix across Spring Boot, starter, and Java agent.
- When upgrading, review changes in APIs, semantic conventions, exporters, and configuration.
- Avoid having multiple copies of OpenTelemetry libraries at different versions on the classpath without explicit control.

The Java agent, Spring Boot starter, and core SDK follow different release cadences. Pick a version set supported by your integration and inspect the dependency tree whenever initialization or class-loading errors occur.

## 10. Testing SDK Initialization and Management

Tests should validate both emitted data and the SDK lifecycle. You can use `InMemorySpanExporter` in unit tests to verify spans without a real Collector or backend.

Illustrative example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

class TelemetryTest {
    @Test
    void exportsFinishedSpanToInMemoryExporter() {
        InMemorySpanExporter exporter = InMemorySpanExporter.create();
        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        try {
            Tracer tracer = openTelemetry.getTracer("test");
            tracer.spanBuilder("test.operation").startSpan().end();

            assertEquals(1, exporter.getFinishedSpanItems().size());
        } finally {
            openTelemetry.close();
        }
    }
}
~~~

This test requires the OpenTelemetry SDK testing artifact compatible with your SDK version. `SimpleSpanProcessor` fits small unit tests because it exports synchronously when a span ends; production normally uses batch processors to avoid synchronous network overhead on business paths.

Beyond unit tests, run integration checks:

- The application initializes exactly one SDK/provider set as designed.
- Resource carries accurate `service.name`, version, and environment.
- Spans are created and trace context propagates across service calls.
- Metrics and logs export properly when those providers are enabled.
- The Collector receives the expected signals and forwards them to backends.
- On normal shutdown, final data flushes within the allowed window.
- When the backend is temporarily unavailable, the application continues serving business traffic per policy while surfacing export error indicators for troubleshooting.

## 11. Common SDK Management Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating an SDK per service or request | Multiple providers, exporters, and background threads | Create one SDK in bootstrap or a shared singleton bean |
| Libraries registering global themselves | Conflicts with SDK managed by application or agent | Libraries depend solely on the OpenTelemetry API |
| Starter and Java agent both instrument one library | Duplicate spans or double-recorded data | Pick one primary mechanism or configure explicit exclusions |
| Failing to close the SDK | Data left in batches and unreleased resources | Close SDK in `finally` or via `destroyMethod` |
| Closing the SDK before workers stop | Final spans may not export | Stop intake, drain workers, then close the SDK |
| Creating an SDK bean while services call `GlobalOpenTelemetry` | Services may get no-op or a different instance | Inject the Spring-managed `OpenTelemetry` bean |
| Calling global registration repeatedly | Startup failure or order dependence | Register once at bootstrap |
| Mixing artifact versions | Runtime errors or class-loading failures | Use the BOM and inspect the dependency tree |
| Testing only that SDK creation succeeds | Misses Collector/backend delivery failures | Test telemetry end-to-end from source to backend |

## 12. Choosing the Right Management Model

For a Java worker or standalone program, build the SDK in bootstrap, pass `OpenTelemetry` into components, and close the SDK after workers stop. This clarifies ownership and gives the application direct control over the shutdown sequence.

For Spring Boot, prefer a compatible auto-configuration integration when it satisfies your instrumentation and configuration needs. If custom SDK control is needed, define one singleton bean and let Spring manage its destroy lifecycle. Services simply inject the API to record spans, metrics, or log records.

With the Java agent, let the agent own SDK initialization and automatic instrumentation. Application code can add manual instrumentation through the instance supplied by the agent. Avoid spinning up parallel providers or enabling overlapping instrumentations.

Regardless of the chosen model, clearly document who creates the SDK, who configures resources and exporters, who closes the SDK, and how delivery to the Collector/backend is verified. Clear ownership boundaries keep telemetry consistent in Java/Spring Boot from startup through shutdown.

## Conclusion

Managing the OpenTelemetry SDK means managing the lifecycle of the providers, processors, readers, and exporters that form the telemetry pipeline. Standalone applications typically initialize the SDK at bootstrap, pass `OpenTelemetry` via dependency injection, and close the SDK once work concludes. Spring Boot applications can delegate this to a starter/auto-configuration or declare one Spring-managed SDK bean. When using the Java agent, the agent normally owns the SDK and automatic instrumentation. Avoid creating multiple SDKs or registering global repeatedly, while ensuring shutdown allows sufficient flush time and dependency versions remain aligned.
