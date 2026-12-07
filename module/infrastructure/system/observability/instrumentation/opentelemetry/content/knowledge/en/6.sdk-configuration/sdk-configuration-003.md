# Configuration Precedence and Effective Applied Values

The OpenTelemetry SDK in a Java/Spring Boot application can receive configuration from several sources: SDK defaults, environment variables, JVM properties, Spring Boot configuration, or Java code that initializes the SDK directly. If multiple sources set the same property, the final value depends on the initialization mechanism in use and the precedence rules for each configuration type. Therefore, reading a single config file or seeing an environment variable is not enough to conclude which value the application is actually applying.

In operations, what matters is identifying the **effective configuration**: the configuration actually used by the SDK or Java Agent after reading sources, applying defaults, and resolving precedence rules. This article covers OpenTelemetry Java autoconfigure precedence, specific rules for exporters and Resource, how Spring Boot participates, and how to inspect runtime values when configuration is overridden.

## Sources That Can Provide Configuration

In a Java/Spring Boot application, common sources include:

| Source | Example | Role |
|---|---|---|
| Default values | Default sampler, default batch processor, integration default exporter config | Used when no other suitable configuration value is provided |
| Environment variables | OTEL_SERVICE_NAME, OTEL_EXPORTER_OTLP_ENDPOINT | Supply configuration from containers, Kubernetes, VMs, or deployment environments |
| JVM system properties | -Dotel.service.name, -Dotel.traces.sampler | Pass configuration when launching the Java process |
| Spring Boot configuration | application.yml, application.properties, command-line arguments | Supply application config; affects OpenTelemetry only if the starter or integration code reads and maps those properties |
| Java code configuration | SdkTracerProvider.builder(), SdkMeterProvider.builder() | Application directly builds and controls providers, sampler, processor, exporter, or Resource |
| Java Agent configuration | Environment variables and system properties supported by the agent | Agent initializes the SDK and instrumentation before the application runs |
| Collector configuration | Receivers, processors, exporters, routing, sampling | Processes telemetry after the application exports it; does not directly override in-process SDK configuration |

Not every source participates in the same mechanism. OpenTelemetry Java autoconfigure reads OpenTelemetry properties; Spring Boot has its own property source system; the Java Agent initializes the SDK itself; and Java code can construct an independent SDK. Before comparing values, determine which component owns the SDK that the application actually uses.

## Precedence Order in OpenTelemetry Java Autoconfigure

When using OpenTelemetry Java SDK autoconfigure or Java Agent configuration built on autoconfigure, the common rule for configuration properties is:

1. **JVM system properties** take higher precedence than the corresponding environment variables.
2. **Environment variables** are used if no corresponding system property is set.
3. **Default values** are used when neither of the above sources provides a valid value.

For example, two ways of expressing the same property:

| Type | Property Name | Example Value |
|---|---|---|
| Environment variable | OTEL_SERVICE_NAME | orders-api |
| JVM system property | otel.service.name | checkout-canary |

If both are read by the same Java autoconfigure instance, the system property otel.service.name wins and the effective service name is checkout-canary. If the system property is removed, orders-api from the environment variable is used. If neither is set, the SDK or integration applies its corresponding default.

System properties can be passed directly when running Java:

~~~bash
java -Dotel.service.name=checkout-canary -jar app.jar
~~~

Or environment variables can be passed from the shell/container:

~~~bash
OTEL_SERVICE_NAME=orders-api
java -jar app.jar
~~~

In Kubernetes, environment variables are usually declared in the Deployment or loaded from a ConfigMap/Secret. System properties are typically passed into JVM arguments via JAVA_TOOL_OPTIONS or launch arguments. Inspect the configuration of the exact running container and Java process; values on a developer machine do not prove values inside a production pod.

The rule above applies to the same property when read from those sources by autoconfigure. Do not overgeneralize it into a single universal order for every config system, Spring bean, or Java snippet that constructs an SDK manually.

## Property-Specific Precedence Rules

Beyond the order between system properties and environment variables, several property groups have specific rules to resolve general versus specialized settings.

### General Endpoint and Per-Signal Endpoints

OTLP supports a shared endpoint across signals and dedicated endpoints per signal. A signal-specific endpoint has higher precedence than the shared endpoint for that signal.

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

In this example, traces are sent to trace-gateway; the other signals use the shared endpoint if their exporters are enabled and that endpoint is supported. Check per-signal endpoints against the exact signal and protocol in use. With OTLP/HTTP, the shared endpoint is typically a base URL to which the SDK appends signal paths; a signal-specific endpoint typically must contain the full path per the exporter specification.

Similar rules can apply to headers, timeouts, and protocols when general and signal-specific settings coexist. Check the exact property names for your SDK/Agent version because each signal has its own corresponding environment variable and system property.

### Service Name and Resource Attributes

Service name can be declared with OTEL_SERVICE_NAME, while Resource attributes can be declared with OTEL_RESOURCE_ATTRIBUTES. If both supply service.name, OTEL_SERVICE_NAME has higher precedence than service.name inside OTEL_RESOURCE_ATTRIBUTES.

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-name,service.namespace=commerce,deployment.environment.name=production
~~~

The effective Resource uses orders-api as service.name while keeping other Resource attributes such as service.namespace and deployment.environment.name if valid. This gives service name a dedicated setting and prevents a broad Resource attributes string from accidentally replacing it.

When the system property otel.service.name is set, it also participates in the system property vs. environment variable precedence order. Therefore, inspect both system properties and environment variables when investigating an unexpected service name.

### Sampler and Sampler Arguments

The sampler can be configured via the sampler selection property and the sampler argument property:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

If corresponding system properties are set, such as otel.traces.sampler.arg, they can override the environment variable according to autoconfigure rules. The sampler argument value must be valid for the selected sampler. For example, a 0.10 ratio is meaningful for ratio-based samplers; it is not a universal parameter with the same meaning across all samplers.

## Spring Boot Configuration Does Not Automatically Equal OpenTelemetry Configuration

Spring Boot has its own externalized configuration system and precedence order across command-line arguments, system properties, environment variables, configuration files, and other property sources. However, a value in application.yml affects OpenTelemetry only when the integration actually reads or binds that property.

Example:

~~~properties
otel.service.name=orders-api
otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
~~~

The application.properties snippet above illustrates flat property names. Whether it takes effect depends on the OpenTelemetry Spring Boot starter version, the integration's binding mechanism, and how the application initializes the SDK. Do not assume every Java Agent or SDK autoconfigure version automatically reads application.properties.

Distinguish these cases:

- **Spring Boot starter:** can integrate OpenTelemetry into the ApplicationContext and provide property binding/auto-configuration depending on the starter version. Use the exact property names published by the starter.
- **Java Agent:** the agent usually initializes the SDK before the Spring ApplicationContext is created. Agent configuration reads sources supported by the agent, such as system properties and environment variables; it does not wait for Spring Boot's application.yml by default.
- **SDK initialized manually in Java:** application code creates providers and attaches samplers/exporters/Resources directly. Values in application.yml take effect only if the application binds them and passes them into the builder or autoconfigure.
- **Micrometer/Actuator:** Spring Boot Actuator's metrics exporter configuration is a separate mechanism. It does not automatically become OpenTelemetry SDK configuration merely because it also exports metrics.

If multiple mechanisms initialize an SDK simultaneously, the application may end up with multiple providers or two duplicate telemetry streams. Identify one component as the primary SDK owner, and let Spring beans, the Java Agent, or application code use that exact provider by design.

## Java Code Configuration and Autoconfigure Values

When an application builds the SDK with builders directly, values passed to the builder become the configuration of the provider created by that builder. Autoconfigure's system property/environment/default precedence does not automatically apply to a builder that does not read those properties.

Example:

~~~java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.25)))
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
~~~

In this example, the sampler is configured directly as parent-based with a 0.25 ratio. If the application wants environment variables or system properties to control the sampler, it must use autoconfigure or manually read and map those properties into the builder. Do not expect setting OTEL_TRACES_SAMPLER_ARG alone to alter any manually constructed SDK.

Similarly, if Spring Boot creates an SDK bean via property binding, the actual value depends on Spring Boot's property sources, binding order, and bean logic. Inspect the created bean and any applied customizers instead of inferring solely from OpenTelemetry autoconfigure precedence.

## Example of Determining Effective Values

Suppose a container running the checkout-service application has the following configuration:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-name,service.namespace=commerce
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4317
~~~

Meanwhile, the JVM is launched with:

~~~bash
-Dotel.service.name=checkout-canary
-Dotel.traces.sampler.arg=0.25
~~~

If the application uses the same Java autoconfigure pipeline and these properties are supported, the result can be determined as follows:

| Property | Value from Environment | System Property Value | Effective Applied Value |
|---|---|---|---|
| service.name | orders-api | checkout-canary | checkout-canary |
| service.namespace | commerce | Not set | commerce |
| traces.sampler | parentbased_traceidratio | Not set | parentbased_traceidratio |
| traces.sampler.arg | 0.10 | 0.25 | 0.25 |
| Shared OTLP endpoint | otel-collector:4317 | Not set | otel-collector:4317 for signals without a dedicated endpoint |
| Traces endpoint | trace-gateway:4317 | Not set | trace-gateway:4317 |

This example assumes the corresponding OTLP exporter and sampler are enabled, the endpoints are reachable, and no programmatic config or other integration creates a separate SDK. Effective values in a real application must be verified at runtime rather than calculated solely from config files.

## How to Inspect Effective Configuration in Java/Spring Boot

When telemetry values do not match expectations, inspect in this order:

1. **Identify the SDK owner.** Does the application use the Java Agent, Spring Boot starter, SDK autoconfigure, or manual builders? Identify which provider the instrumentation actually invokes.
2. **Inspect the running process.** Check the JVM command line, JAVA_TOOL_OPTIONS, environment variables inside the exact container/pod, and active Spring Boot profiles.
3. **Look for overlapping properties.** Compare system properties against environment variables; check for signal-specific settings that may override general properties.
4. **Inspect the Resource.** Verify service.name, service.namespace, service.version, and deployment environment in actual telemetry.
5. **Inspect sampler and exporter.** Verify the selected sampler, ratio, endpoint, protocol, headers, timeouts, and enabled signals.
6. **Observe data at the Collector/backend.** Check resource attributes, span attributes, retained trace ratio, export errors, and whether the backend receives data under the expected service.
7. **Cross-check versions.** A property might not yet be supported or may have a different name/meaning in the running Java Agent, SDK, or starter version.

You can enable Java Agent diagnostic logs in a test environment if you need insight into initialization. Avoid enabling broad debug logging in production without evaluating log volume and potential exposure of sensitive info. Also avoid printing all system properties or environment variables to logs, as they may contain passwords, tokens, or connection secrets.

A reliable verification step is to send a test request and inspect the Resource and spans received by the backend. Check both trace sampling and the exporter endpoint to distinguish cases where the SDK applied the wrong config from cases where data was created properly but dropped by the Collector or backend.

## Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| Service name differs from env var | System property override, dedicated service name overriding Resource attributes, or another SDK emitting data | Check -Dotel.service.name, OTEL_SERVICE_NAME, and the active provider |
| Changing application.yml does not change telemetry | Java Agent does not read Spring config files; starter does not bind that property; SDK is built with a custom builder | Check the integration and config path of the SDK owner |
| Traces sent to wrong endpoint | Signal-specific endpoint overrides shared endpoint, or JVM system property is set | Check OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and otel.exporter.otlp.traces.endpoint |
| Sampling rate does not match target | System property overrides sampler argument, sampler does not support that argument, or parent trace dictates sampling | Check sampler, sampler argument, and sampled flag in context |
| Some services use different settings | Inconsistent ConfigMaps, Secrets, JVM args, images, or agent versions | Compare deployment and runtime config per workload |
| Data visible in app logs but missing in backend | Exporter disabled, wrong endpoint, Collector rejects it, or backend ingest failure | Check exporter, Collector receiver/pipeline/exporter, and backend |

## Safe Configuration Change Procedure

When changing configuration values, follow these steps:

1. Record the current values and configuration sources of each critical property.
2. Designate one primary configuration source per property, avoiding redundant layers unless needed.
3. Scope the change: one service, one environment, or the full workload.
4. Modify one related group of properties and roll out via canary.
5. Verify effective configuration via the Resource, sample telemetry, startup logs, or appropriate observability checks.
6. Verify Collector and backend to confirm data is ingested as expected.
7. Expand deployment and remove stale overriding settings once verified.

For sensitive properties such as endpoints with credentials, authentication headers, or user-identifying Resource info, use Secrets or the platform's secret management mechanism. Never put secrets into source code, public dashboards, or debug logs.

## Checklist When Investigating Effective Configuration

- Identified the component owning the SDK: Java Agent, Spring Boot starter, autoconfigure, or manual builder.
- Inspected system properties and environment variables of the exact running process.
- Applied the correct order among system properties, environment variables, and defaults in autoconfigure.
- Checked special rules such as per-signal endpoints and service.name vs. Resource attributes.
- Verified Spring Boot properties are actually bound and used by the integration.
- Verified sampler, exporter, protocol, endpoint, and Resource in actual telemetry.
- Inspected the Collector/backend when data is missing or altered.
- Removed old values or duplicate settings after confirming the change.
- Avoided logging secrets or full environment dumps in diagnostic logs.

Configuration precedence is only meaningful once you identify the exact SDK creation mechanism. With OpenTelemetry Java autoconfigure, system properties typically override environment variables and defaults apply when no matching configuration exists. Specialized properties such as per-signal endpoints and service name have their own rules. Spring Boot, the Java Agent, and SDK builders own and load configuration differently; therefore, verify both the provider and actual telemetry data to know the final applied values.
