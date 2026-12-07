# Configuring Shared Resource Across Signals

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain what a Resource is in OpenTelemetry and distinguish it from instrumentation scope and per-signal attributes.
- Design a consistent service identity for Java/Spring Boot applications.
- Merge the default resource with attributes supplied by the application or deployment environment.
- Attach the same Resource to traces, metrics, and logs when these signals are produced by the OpenTelemetry SDK.
- Configure resources via the Java agent, SDK autoconfigure, or Java code; correctly identify data sources when metrics/logs use separate integration paths.
- Test resource attributes and avoid high cardinality or leaking environment information.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, while using spans, propagation, sampling, semantic conventions, and the Collector to diagnose request flows across services.

When investigating a trace, operators need to know which service, version, and environment produced the trace. When opening a metrics dashboard or searching logs, they also need to identify the exact service and instance. If each signal uses a different set of service attributes, correlating and filtering data becomes difficult. OpenTelemetry solves this shared identification need with `Resource`.

## 1. What Is a Resource?

A Resource is a collection of attributes describing the entity producing telemetry. In a Java application, that entity is usually a running service instance or process. A Resource can describe the service name, version, deployment environment, runtime, host, container, or orchestration platform.

Example Resource for `orders-api`:

```text
service.name = orders-api
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
service.instance.id = orders-api-pod-7f9c
telemetry.sdk.language = java
```

The Resource is attached to telemetry when signals are created. Spans, metric data points, or log records emitted from the same provider can share the same Resource. As a result, backends can group data by `service.name`, filter by environment, or compare application versions.

A Resource does not describe an individual request. Request ID, user ID, order ID, actual URL, and processing outcome belong in span or log record attributes. Putting per-request changing values into a Resource defeats the purpose of service identity and can create an excessively large number of data groupings.

## 2. Distinguishing Resource, Instrumentation Scope, and Signal Attributes

These three metadata layers complement one another:

| Layer | Question | Example |
|---|---|---|
| Resource | Which entity emits the telemetry? | `service.name=orders-api`, `deployment.environment.name=production` |
| Instrumentation scope | Which instrumentation component creates the telemetry? | Name and version of the Spring Web instrumentation library or business library |
| Signal attributes | What characteristics does the specific operation or event have? | `http.request.method=POST`, `http.response.status_code=500`, `app.order.channel=web` |

For example, an HTTP span can have Resource `service.name=orders-api`, the instrumentation scope of the HTTP server instrumentation, and attributes `http.request.method=POST`, `http.route=/orders`. The Resource identifies the service; the scope identifies the component generating the data; span attributes describe the request.

A Resource is typically shared for the lifetime of a provider. Signal attributes vary per span, metric data point, or log record. Do not place request attributes into a Resource just to filter dashboards.

## 3. Important Resource Attributes

Semantic conventions define names and meanings for many resource attributes. For Java/Spring Boot services, start with the service identity group:

| Attribute | Example | Usage |
|---|---|---|
| `service.name` | `orders-api` | Stable logical name of the service; should be set explicitly. |
| `service.namespace` | `commerce` | Groups services belonging to the same domain or system. |
| `service.version` | `2.4.1` | Version of the deployed application. |
| `service.instance.id` | `orders-api-pod-7f9c` | Distinguishes concurrently running instances when needed. |
| `deployment.environment.name` | `production` | Environment such as development, staging, or production. |

You can supplement this with runtime and platform metadata if useful for investigations:

| Group | Example | Notes |
|---|---|---|
| SDK | `telemetry.sdk.name`, `telemetry.sdk.language`, `telemetry.sdk.version` | Information about the SDK generating telemetry; the SDK can populate these automatically. |
| Process/runtime | `process.pid`, `process.runtime.name`, `process.runtime.version` | Useful when analyzing differences across runtimes or processes. |
| Host/OS | `host.name`, `os.type`, `os.version` | Collect only when needed and permitted by environment policy. |
| Container | `container.id`, `container.name` | Depends on detectors and container environment. |
| Kubernetes | `k8s.namespace.name`, `k8s.pod.name`, `k8s.deployment.name` | Depends on detectors, metadata access permissions, and convention versions. |
| Cloud | `cloud.provider`, `cloud.region`, `cloud.availability_zone` | Describes where the workload runs if regional analysis is needed. |

Not every SDK, agent, or Resource detector automatically supplies the exact same set of attributes. Inspect the actual emitted data and enable only the detectors you need.

### 3.1. Choosing a Stable `service.name`

`service.name` is the logical identifier of a service and should stay stable across replicas. For example, all pods of the order-processing service can use `orders-api`. Do not set `service.name` to a pod name, hostname, or process ID, because each replica would then appear as a separate service.

`service.instance.id` distinguishes instances of the same service. This value should be unique among concurrently running instances. You can use a platform-assigned UID or an identifier generated at startup. Never generate a new instance ID per request.

### 3.2. Choosing a Traceable `service.version`

The `service.version` value should match the artifact, container image, or release version used by the team during deployment. Avoid generic values like `latest` when they do not pinpoint the exact running code build. During canary deployments or rolling updates, version enables comparing error rates and latency across releases.

### 3.3. Choosing Consistent Environment Names

`deployment.environment.name` should use a consistent set of values system-wide, such as `development`, `staging`, and `production`. Avoid having teams use variants like `prod`, `prd`, `live`, and `production` for the same environment when dashboards need unified filtering.

## 4. Sharing Resource Across Traces, Metrics, and Logs

OpenTelemetry has providers corresponding to each signal. When an application initializes its own SDK, build the Resource once and pass it to every provider.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;

Resource applicationResource = Resource.builder()
    .put(AttributeKey.stringKey("service.name"), "orders-api")
    .put(AttributeKey.stringKey("service.namespace"), "commerce")
    .put(AttributeKey.stringKey("service.version"), "2.4.1")
    .put(AttributeKey.stringKey("deployment.environment.name"), "staging")
    .put(AttributeKey.stringKey("service.instance.id"), instanceId)
    .build();

Resource resource = Resource.getDefault().merge(applicationResource);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    // Add sampler, span processor and exporter for the deployment.
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    // Add metric reader and exporter for the deployment.
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    // Add log record processor and exporter when using OTel Logs SDK.
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
```

This is an illustrative configuration skeleton for an OpenTelemetry Java SDK version that supports the Logs SDK. Add exporters, processors, a metric reader, and lifecycle management before using in a real application. If the application does not use the OpenTelemetry Logs SDK and instead writes logs to stdout for the Collector to gather, `loggerProvider` is not the application's logging path; the Resource for logs will be attached during collection according to the Collector or platform configuration.

`Resource.getDefault()` provides default attributes supported by the SDK, such as telemetry SDK metadata. `merge(applicationResource)` combines the default Resource with application attributes; when the same key appears in both Resources, the value from the Resource merged second takes precedence. Consequently, the example above lets the application set its service identity explicitly.

### 4.1. Do Not Confuse SDK Resource with Every Telemetry Path's Resource

An application may have multiple data paths:

- Traces generated by the OpenTelemetry SDK and exported via OTLP.
- Metrics generated via a Micrometer `MeterRegistry` and exported through a separate registry.
- Logs written via SLF4J/Logback to stdout and gathered by the Collector.

The Resource attached to the OpenTelemetry tracer provider does not automatically apply to a standalone Micrometer registry or logs read by the Collector from stdout. Configure the matching service identity on each path. When the Collector gathers logs or metrics outside the SDK, you can attach the Resource at a receiver or processor depending on your architecture; ensure final values remain consistent with traces.

## 5. Configuring Resource via Environment Variables

OpenTelemetry defines standard environment variables to configure service identity and resource attributes in components that support environment configuration, such as the Java agent or SDK autoconfigure.

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` sets the service name. If `service.name` is also declared inside `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME` takes higher precedence according to OpenTelemetry configuration conventions.

`OTEL_RESOURCE_ATTRIBUTES` contains comma-separated key-value pairs. Use attribute names matching semantic conventions and verify value escaping rules if values contain delimiter characters. Avoid placing secrets or personal data in resource variables.

### 5.1. Java Agent

When launching an application with the OpenTelemetry Java agent, pass the environment variables above into the process. The agent reads the configuration, merges the default Resource and supported resource detectors, and attaches the Resource to telemetry it generates.

Startup example:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

The exporter variables here merely illustrate sending telemetry to the Collector. Verify the protocol and values supported by your agent version. Unencrypted endpoints are suitable only for controlled test environments; production requires TLS, authentication, secret management, and network policies.

### 5.2. SDK Autoconfigure

If the application manages its own SDK and wants to use environment configuration, it can use the compatible OpenTelemetry SDK autoconfigure mechanism. This mechanism reads supported properties and environment variables to configure the Resource, sampler, exporters, and providers.

A key distinction: `OTEL_*` variables are not automatically read simply because the application calls `OpenTelemetrySdk.builder()` manually. With plain SDK builders, the application must construct the Resource from its own configuration or explicitly use autoconfigure. Never assume environment variables have taken effect without verifying how the SDK is initialized.

### 5.3. Configuration in Spring Boot

In Spring Boot, the Resource can be configured via the Java agent, OpenTelemetry autoconfigure, or the starter's configuration mechanism. Exact property names, bean construction, and precedence rules depend on the Spring Boot version and integration library.

Designate a single primary owner for service identity, such as deployment environment variables or centralized SDK configuration. If you configure `service.name` in the agent while setting a different name in a separate SDK bean, telemetry can split into two service groups. Check the Resource on traces, metrics, and logs after the application starts.

## 6. Resource Detectors and Environment Metadata

Resource detectors gather metadata from the runtime or deployment environment. Depending on the SDK/agent and installed modules, detectors can read process, host, container, Kubernetes, or cloud information.

### 6.1. Process and Runtime

Process/runtime details help identify the JVM version, process, or operating system. They are useful when investigating issues occurring only on a specific runtime or node. Keep in mind that a process ID can be reused and does not replace a system-wide unique instance ID.

### 6.2. Container and Kubernetes

In container environments, attributes like container ID, pod name, namespace, and deployment help correlate telemetry with workloads. Detectors may require access to metadata or environment variables injected by the platform. Enable only genuinely needed detectors; avoid granting overly broad permissions to an application just to read a few attributes.

### 6.3. Cloud and Host

Cloud provider, region, availability zone, or host identity help analyze incidents by deployment region. However, hostnames, topology, and infrastructure metadata may be internal information. Review the telemetry backend's user scope and data-sharing policies before exporting these attributes.

### 6.4. Avoiding Untrusted Metadata

Do not pull resource values from arbitrary client-supplied request headers, query parameters, or payloads. Those values are not a trusted source for service identity. If you need to record tenant or customer information, place it in controlled signal attributes compliant with data policies; do not use it to replace `service.name`.

## 7. Resource in Multi-Service Architectures

Each service should have its own consistent `service.name`. Services in the same domain can share `service.namespace`. Example:

| Service | `service.namespace` | `service.name` | `service.version` |
|---|---|---|---|
| Orders API | `commerce` | `orders-api` | `2.4.1` |
| Inventory management | `commerce` | `inventory-api` | `1.8.0` |
| Payments | `commerce` | `payment-api` | `3.1.2` |

When a request traverses three services, trace context links the spans into one trace. Each span's Resource still identifies the service that emitted that span. Do not assign `orders-api`'s Resource to spans created by `inventory-api`; each process/service must emit telemetry under its own identity.

In canary deployments, two versions of the same service may run concurrently. Keep `service.name` identical and vary `service.version` to compare behavior across versions. `service.instance.id` distinguishes replicas; you do not need a new service name per pod.

## 8. Resource and the Collector

The Collector can receive telemetry that already carries a Resource or supplement metadata in pipelines. The `resource` processor is commonly used to insert, update, upsert, or delete resource attributes depending on the Collector distribution/version policies.

Illustrative configuration snippet adding environment if the source did not provide it:

```yaml
processors:
  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [resource, batch]
      exporters: [otlp]
```

This is a condensed configuration illustrating the principle; receivers, exporters, and components must be fully declared for the actual Collector distribution. `upsert` writes or replaces the key's value; if environment is already configured at the application, establish which source is the source of truth so the Collector does not accidentally overwrite a valid value.

The Collector is well suited for enriching environment metadata or normalizing Resources when aggregating from multiple sources. However, core service identity should be configured right at the application/agent so data is meaningful from the moment of creation and stays accurate even if routed along another path.

## 9. Resource, Cardinality, and Privacy

Resource attributes usually have broad scope: each unique Resource combination can form a distinct data grouping in the backend. Adding too many attributes whose values change continuously makes data harder to group and can drive up costs.

Best practices:

- Use `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name` as the core service identity.
- Only add `service.instance.id` when distinguishing instances is necessary; use a value stable for the instance's lifetime.
- Do not put request IDs, user IDs, order IDs, emails, tokens, or session IDs into a Resource.
- Avoid using raw URLs, query strings, exception messages, or payloads as Resource attributes.
- Review whether host/container/Kubernetes/cloud metadata is necessary and permitted for export.
- Keep the same service identity conventions across traces, metrics, and logs.

A Resource is not a place to store every field for filtering data. Per-request data should be recorded in span/log attributes governed by proper policies; metric dimensions should maintain low cardinality.

## 10. Testing Resource Across All Three Signals

A Resource configuration is only proven right when live emitted data reflects the expected service identity. Verify each path separately.

### 10.1. Unit Tests for Resource

With a self-configured SDK, you can construct the Resource in tests and verify key attributes:

- `service.name` matches the logical name of the application.
- `service.namespace`, `service.version`, and `deployment.environment.name` match the test environment.
- `service.instance.id` has a value if required by the design.
- Per-request values do not appear in the Resource.
- Merging the default Resource and application Resource yields the expected precedence.

### 10.2. Integration Tests for Traces

Create a span, export it to an in-memory exporter or test Collector, and inspect the Resource attached to the span. Verify `service.name`, version, environment, and instrumentation scope. When the Java agent is enabled, check whether the agent-generated Resource conflicts with application configuration.

### 10.3. Integration Tests for Metrics

Record a measurement and inspect the Resource accompanying the metric data point/resource metric. If metrics use a Micrometer registry, verify the registry carries equivalent service identity configuration. Do not assume metrics have the right Resource solely because traces have `service.name`.

### 10.4. Integration Tests for Logs

If using the OpenTelemetry Logs SDK, check the Resource attached to exported log records. If the Collector gathers stdout or files, verify the Resource attached at the receiver/processor aligns with traces/metrics. Check that trace ID/span ID appear as log attributes/context; they do not replace the Resource.

### 10.5. Testing Across Multiple Instances and Versions

Run two instances of the same service and confirm `service.name` matches while `service.instance.id` differs as needed. Deploy two versions to confirm `service.version` differentiates the running builds. Query the backend to confirm traces, metrics, and logs can be filtered by the same service identity.

## 11. Workflow for Configuring Resource in a Spring Boot Service

1. **Define service identity.** Choose `service.name`, namespace, version, and environment following organization-wide conventions.
2. **Identify the configuration source.** Pick environment variables, Java agent, SDK autoconfigure, or SDK bean as the primary owner.
3. **Merge the default Resource.** Retain helpful SDK/runtime metadata and supplement with application-controlled service attributes.
4. **Share the Resource across providers.** If configuring the SDK manually, pass the same Resource to the tracer, meter, and logger providers.
5. **Configure separate integration paths.** Set service identity for the Micrometer registry or log collection if they do not use the same OTel SDK providers.
6. **Evaluate detectors.** Enable only required process, host, container, Kubernetes, or cloud detectors.
7. **Inspect the Collector.** Determine which processors supplement or overwrite Resource fields; keep one source of truth per key.
8. **Run end-to-end data checks.** Cross-check the Resource of traces, metrics, and logs in staging backends before broad rollout.

## 12. Common Misconceptions

- **Resource and span attributes are the same.** Resource describes the emitting entity; span attributes describe a specific operation.
- **`service.name` should differ across pods.** `service.name` is the shared logical name; `service.instance.id` distinguishes instances.
- **Setting Resource on the tracer provider covers all signals.** Standalone Micrometer registries and stdout-collected logs need Resource configured on their respective paths.
- **Environment variables are always read by SDK builders.** Manual SDK builders do not automatically read all `OTEL_*` variables; use autoconfigure or construct the Resource in code.
- **The Collector should be the sole place setting service identity.** Configure identity at the source; the Collector can supplement or normalize metadata per policy.
- **You can put request ID or user ID into Resource for easier searching.** Those values are request-scoped and unsuitable for a Resource.
- **Resource detectors always have all metadata available.** Detectors depend on components, versions, permissions, and the deployment environment.

## 13. Self-Assessment Checklist

- [ ] I can distinguish Resource, instrumentation scope, and signal attributes.
- [ ] I have a stable `service.name` for each service.
- [ ] `service.version` and `deployment.environment.name` have consistent values.
- [ ] `service.instance.id` distinguishes instances when needed and never changes per request.
- [ ] I merge the default Resource with the application Resource in a controlled way.
- [ ] Traces, metrics, and logs share the same service identity even if exported through different paths.
- [ ] I understand the differences between the Java agent, SDK autoconfigure, and manual SDK builders.
- [ ] Resource detectors collect only necessary and permitted metadata.
- [ ] The Collector does not unintentionally overwrite service identity from the application.
- [ ] I have verified the Resource on live data across all three signals.

## Conclusion

The Resource provides the shared identity and metadata of the telemetry-emitting entity. In a Java/Spring Boot application, configure stable service name, namespace, version, and environment values; merge the default Resource with application or runtime metadata; and pass that same Resource to the OpenTelemetry SDK providers. When metrics use a Micrometer registry or logs are gathered from stdout, configure service identity on those separate paths rather than assuming the tracer provider's Resource propagates automatically to every signal. Testing the Resource in backends across traces, metrics, and logs ensures data can be grouped, filtered, and correlated consistently when diagnosing multi-service systems.
