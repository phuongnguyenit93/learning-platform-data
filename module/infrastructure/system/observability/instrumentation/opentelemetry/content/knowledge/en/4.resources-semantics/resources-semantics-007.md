# Merging Resources and Handling Overwritten Values

A Java/Spring Boot system typically runs multiple replicas of the same service across different hosts, containers, or pods. Each replica can independently collect metadata about the service, version, environment, process, and infrastructure. When these sources contribute OpenTelemetry data, they must be merged into a consistent set of Resource attributes. If the same key is declared in multiple places, the system must have clear rules to determine the final value.

A Resource describes the entity generating telemetry. Resources are attached to traces, metrics, and logs so the backend knows which service, version, and instance the data came from. Therefore, Resource merging directly affects data grouping, querying, version comparison, and incident investigation.

This lesson explains the structure of a Resource, merge rules, how duplicate keys are handled, precedence between application configuration and the Collector, and how to verify the results in a Java/Spring Boot environment.

## 1. What Is a Resource and Where Is It Used?

A Resource is a collection of attributes describing the telemetry source. A Resource can contain the service name, version, deployment environment, instance identifier, host, container, Kubernetes metadata, and details about the SDK generating the data.

For example, an instance of the checkout service might carry a Resource like this:

~~~json
{
  "service.name": "checkout-service",
  "service.namespace": "commerce",
  "service.version": "1.8.0",
  "service.instance.id": "checkout-7f8c9d",
  "deployment.environment.name": "production",
  "host.name": "node-03",
  "telemetry.sdk.name": "opentelemetry",
  "telemetry.sdk.language": "java"
}
~~~

This is illustrative data. The actual attribute set depends on the SDK, Java agent, resource detectors, deployment environment, and application configuration.

A Resource has three key characteristics:

- **Bound to the data source:** spans, metric data points, and log records produced by the same source can share a Resource.
- **Broader than a single operation:** Resources describe the service or instance; span attributes describe an operation; metric attributes categorize a measurement.
- **Stable within the instance scope:** Resources should not contain per-request changing values such as request ID, order ID, or user ID.

### 1.1. Distinguishing Resource from Span and Metric Attributes

These three attribute groups serve different purposes:

| Group | Question Answered | Examples |
|---|---|---|
| Resource attributes | Which component generated the data? | service.name, service.version, host.name |
| Span attributes | What is the specific operation doing? | http.request.method, http.route, db.system.name |
| Metric attributes | Along which dimensions should measurements be grouped? | http.request.method, http.response.status_code |

For example, `service.name=checkout-service` describes the service emitting telemetry and belongs on the Resource. `http.route=/orders/{orderId}` describes a request's endpoint and belongs on the span. When counting requests, a route template can be a metric attribute if cardinality is kept under control.

Putting attributes at the wrong level makes data harder to query and can increase costs. Do not put request ID into the Resource because its value changes per request. Do not add `service.name` as a custom metric label when it can already be queried from the Resource.

### 1.2. Common Resource Attributes

| Attribute | Meaning | Usage Rule |
|---|---|---|
| service.name | Logical name of the service | Keep stable across replicas of the same service |
| service.namespace | Group or domain containing the service | Use to distinguish services with the same name in large organizations |
| service.version | Software version | Update per release |
| service.instance.id | Identifier of an instance | Distinguish individual running replicas |
| deployment.environment.name | Deployment environment | Use uniform values such as development, staging, production |
| host.name | Host name | Reflect the actual host running the process |
| host.id | Host identifier | Suitable when hosts may share identical names |
| process.pid | Process ID | Useful when investigating processes on the same host |
| container.id | Container identifier | Present only when provided by the environment or detector |
| k8s.namespace.name | Kubernetes namespace | Useful when deploying on Kubernetes |
| k8s.pod.name | Pod name | Distinguish workload instances in Kubernetes |
| telemetry.sdk.name | SDK name | Indicates the component producing telemetry |
| telemetry.sdk.version | SDK version | Assists investigating differences after upgrades |

Attribute names and meanings must follow the OpenTelemetry Semantic Conventions version used by the system. Some attributes may change names or status across convention versions; align versions across components and avoid inventing names similar to standard attributes.

## 2. Sources of Resources in an Application

A Resource can be constructed from multiple sources. Each source contributes part of the information, so you must know which source is responsible for each attribute.

### 2.1. Default Resources and Detectors

The SDK or instrumentation can build a default Resource with attributes describing the telemetry SDK, process, host, or environment. Detectors can supplement details from the OS, container, or orchestration platform.

For example:

- A process detector can supply the process name or PID.
- A host detector can supply the host name or host identifier.
- A container detector can supply the container ID if the environment permits detection.
- A Kubernetes detector can add namespace, pod, or workload details when configured with the necessary read permissions.

Not all SDKs or distributions enable the same set of detectors. Never assume the default Resource always contains complete container or Kubernetes metadata. Inspect exported data to verify which attributes are actually present.

### 2.2. Configuration from Environment Variables

OpenTelemetry defines environment variables for configuring Resources. Two key variables are:

- `OTEL_SERVICE_NAME`: sets the logical service name.
- `OTEL_RESOURCE_ATTRIBUTES`: declares Resource attributes as a comma-separated `key=value` list.

Example on Linux:

~~~bash
export OTEL_SERVICE_NAME=checkout-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.8.0,deployment.environment.name=production"
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

`OTEL_SERVICE_NAME` is the dedicated way to declare `service.name`. If both this variable and `service.name` inside `OTEL_RESOURCE_ATTRIBUTES` are set, the value from `OTEL_SERVICE_NAME` takes precedence per OpenTelemetry configuration rules.

Environment attributes fit information that changes per deployment, such as version and environment. Do not hardcode the same `service.instance.id` across all replicas. Each instance needs a distinct identifier if the system needs to tell them apart.

### 2.3. Configuration via Java System Properties

When launching the JVM, equivalent configuration can be passed via system properties:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=checkout-service -Dotel.resource.attributes=service.namespace=commerce,service.version=1.8.0,deployment.environment.name=production -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 -Dotel.exporter.otlp.protocol=grpc -jar app.jar
~~~

The Java agent and SDK autoconfiguration read configuration values according to the component's mechanism. In many launch setups, system properties can override corresponding environment configuration. Check the documentation and version of your deployed agent/SDK when establishing precedence across configuration sources.

Do not confuse configuration variable precedence with Resource merge order. These are two related yet distinct steps: configuration determines input values for each source; merging determines how already-constructed Resources are combined.

### 2.4. Resources Declared Directly in Java Code

An application can construct a Resource with stable business attributes and merge it with the default Resource:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

public final class ApplicationResource {
    private ApplicationResource() {}

    public static Resource create() {
        Resource applicationResource = Resource.create(
            Attributes.of(
                AttributeKey.stringKey("service.name"),
                "checkout-service",
                AttributeKey.stringKey("service.namespace"),
                "commerce",
                AttributeKey.stringKey("service.version"),
                "1.8.0",
                AttributeKey.stringKey("deployment.environment.name"),
                "production"
            )
        );

        return Resource.getDefault().merge(applicationResource);
    }
}
~~~

In this example, the default Resource is on the left and the application-declared Resource is on the right. If both contain the same key, the value from the Resource on the right wins. Thus, the `service.name` specified by the application replaces the matching key in the default Resource.

`Resource` is an immutable object. The `merge` method returns a new `Resource`; it does not mutate the input Resources. Create the Resource once during SDK initialization and use it consistently across trace, metric, and log providers.

Example attaching the Resource to providers:

~~~java
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;

Resource resource = ApplicationResource.create();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .build();
~~~

The snippet above illustrates two providers. If the application manages the Logs SDK itself, set the same Resource on `SdkLoggerProvider`. If using the Java agent or Spring Boot starter to manage the SDK, configure the Resource through the corresponding autoconfiguration mechanism rather than creating a second parallel provider.

## 3. Resource Merge Rules

Merging Resources combines the attributes of two Resources into a new Resource. The most important rule is that **the Resource passed as the argument to `merge` takes precedence when both Resources contain the same key**.

Suppose there are two Resources:

~~~text
Resource A (default)
  service.name = unknown_service
  host.name = node-03
  telemetry.sdk.language = java

Resource B (application)
  service.name = checkout-service
  service.version = 1.8.0
  deployment.environment.name = production
~~~

When executing `A.merge(B)`, the result is:

~~~text
Merged Resource
  service.name = checkout-service
  host.name = node-03
  telemetry.sdk.language = java
  service.version = 1.8.0
  deployment.environment.name = production
~~~

`service.name` comes from Resource B because the key appears in both Resources. Keys present only in A or only in B are preserved.

### 3.1. Merge Order Determines the Final Value

Given two Resources A and B:

~~~java
Resource result1 = A.merge(B);
Resource result2 = B.merge(A);
~~~

If both contain `service.name` with different values, `result1` keeps the value from B whereas `result2` keeps the value from A. Reversing the merge order changes the data sent to the backend.

| Operation | Final service.name Value |
|---|---|
| defaultResource.merge(applicationResource) | checkout-service |
| applicationResource.merge(defaultResource) | Value from defaultResource |
| Resource A.merge(Resource B) | Value from Resource B when keys collide |

An easy rule to remember: **the source merged later can overwrite an earlier source**. When reading code or configuration, verify the exact order in which Resources are merged.

### 3.2. Duplicate Keys Are Replaced Completely

Suppose Resource A contains:

~~~json
{
  "deployment.labels": ["blue", "stable"],
  "service.version": "1.8.0"
}
~~~

And Resource B contains:

~~~json
{
  "deployment.labels": ["green"],
  "service.version": "1.9.0"
}
~~~

When merging A with B, the `deployment.labels` value from B completely replaces the value from A. OpenTelemetry does not concatenate the two arrays into `["blue", "stable", "green"]`. Likewise, a string value is not merged with a numeric value or another structure.

Therefore, clarify the ownership of each key. If an attribute needs to represent multiple values, construct the intended array at the authoritative source rather than expecting merging to combine values.

### 3.3. Overwritten Values Can Lose Important Information

Overwriting is helpful when replacing a default value with more accurate information. However, accidental overwrites can corrupt data:

- A shared Collector setting `service.name=backend` for all telemetry erases individual service names.
- An environment variable shared across replicas setting the same `service.instance.id` makes instances indistinguishable.
- A deployment config specifying an old `service.version` causes dashboards to misgroup telemetry after an upgrade.
- A processor deleting `deployment.environment.name` mixes production and staging data together.

Do not treat every collision as an error. A default value such as an unknown service name is meant to be replaced by an explicit value. However, if two sources declare different values for `service.version` or environment, that usually indicates a configuration inconsistency worth investigating.

## 4. Handling Resources with Duplicate Keys and Conflicting Sources

Before deciding to overwrite, identify which source owns the attribute and which value reflects actual deployment reality.

### 4.1. Establish Attribute Ownership Rules

Data sources can be assigned as follows:

| Attribute | Authoritative Source | Reason |
|---|---|---|
| service.name | Service configuration or deployment platform | Logical name must remain stable across replicas |
| service.namespace | Organizational or application group convention | Classifies services by domain |
| service.version | Release pipeline or build artifact | Must accurately reflect the running version |
| service.instance.id | Runtime or orchestration platform | Each instance needs a distinct identifier |
| deployment.environment.name | Deployment environment configuration | Distinguishes production, staging, and development |
| host.name, host.id | Host detector or infrastructure platform | Reflects where the process actually runs |
| k8s.namespace.name, k8s.pod.name | Kubernetes detector or metadata enrichment | Reflects workload placement |

This table is a suggested allocation. In a specific system, another source may be chosen if it provides reliable, centrally managed data. What matters is that each attribute has one primary owning source.

### 4.2. Do Not Overwrite Service Identity with a Single Generic Value

A Collector typically receives telemetry from many services. If a processor is configured to overwrite `service.name` with a shared constant, all traces, metrics, and logs receive the same service name.

The following configuration carries risk when the Collector receives data from multiple applications:

~~~yaml
processors:
  resource/overwrite-service:
    attributes:
      - key: service.name
        value: backend
        action: upsert
~~~

Every Resource passing through the processor can be changed to `service.name=backend`. This is appropriate only when a pipeline genuinely serves a single service with that identity. For a shared Collector, preserve `service.name` from the telemetry source and enrich only attributes the Collector is authoritative for, such as a verified region or environment label.

### 4.3. Using the Appropriate Action When Processing Resources in the Collector

The OpenTelemetry Collector's Resource processor can manipulate Resource attributes using actions. Commonly used actions:

| Action | Behavior | Use Case |
|---|---|---|
| insert | Adds the key only if it does not exist | Add default labels without overwriting existing values |
| update | Modifies only an existing key | Normalize an attribute already sent by the source |
| upsert | Adds a new key or overwrites an existing key | Enforce a canonical value managed by the Collector |
| delete | Removes the key | Strip unnecessary or disallowed attributes |
| hash | Hashes the value as supported by the processor | Reduce direct exposure of an identifier when policy allows |

Example:

~~~yaml
processors:
  resource/normalize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
      - key: process.command_line
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resource/normalize, batch]
      exporters: [otlp/backend]
~~~

This example assumes the Collector includes the referenced components and the pipelines declare appropriate receivers and exporters. `upsert` forces environment to `production`; use this only when the Collector is authoritative for the environment of all data in that pipeline. `insert` preserves any `service.namespace` already sent by the source. `delete` strips the command line field if unneeded or potentially sensitive.

A processor affects only the pipeline in which it is declared. If traces, metrics, and logs use separate pipelines, apply consistent policies to each pipeline. Processor order also matters: later processors see and can further modify results from earlier processors.

### 4.4. Distinguishing Resource Processor from Attributes Processor

The Collector provides a dedicated processor for Resource attributes and separate processors for span, log record, or metric data point attributes. Choosing the wrong processor leaves data unchanged at the intended level.

- Use the **resource processor** when normalizing `service.name`, `service.version`, `deployment.environment.name`, or host metadata.
- Use the **attributes processor** when modifying attributes of individual spans or log records, such as a business attribute.
- Use **metric transform or an appropriate metric processor** when renaming metrics, units, or metric structure.

For example, deleting `http.request.header.authorization` from span attributes is a span-level operation. Deleting `process.command_line` from the Resource is a Resource-level operation. Verify the data type and attribute location before choosing a processor.

## 5. Schema URL When Merging Resources

Beyond attributes, a Resource can carry a **schema URL**. The schema URL indicates the convention set used to interpret the Resource's attributes. It is not a regular Resource attribute.

Schema URLs are especially important when upgrading OpenTelemetry Semantic Conventions or when components use different schema versions. If two Resources have non-empty, differing schema URLs, Resource merge rules cannot keep both schemas; the merged result gets an empty schema URL. Therefore, do not silently merge Resources described by incompatible schemas.

When encountering schema conflicts:

1. Identify which Semantic Conventions version each source uses.
2. Verify whether the Java agent, SDK, Collector, and instrumentation libraries use compatible versions.
3. Choose a controlled schema upgrade or conversion strategy.
4. Re-verify attribute names and meanings after conversion.
5. Avoid assigning a new schema URL unless the data has actually been converted to that schema.

An empty schema URL after merging does not mean attributes were automatically converted. It only indicates that a single shared schema URL could not be preserved under that merge operation. Downstream consumers still need to interpret the existing attribute names and meanings properly.

## 6. Applying Merge Rules in Java/Spring Boot

An application should have a clear Resource policy so traces, metrics, and logs share the same service identity. You can merge the default Resource with application- or platform-supplied Resources, then attach the result to the providers.

### 6.1. Choosing Merge Order Intentionally

Suppose the Resource detector provides host and process details, while the application supplies service name, namespace, and version. Then:

~~~java
Resource detected = Resource.getDefault();

Resource application = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.8.0"
    )
);

Resource resource = detected.merge(application);
~~~

Place the application Resource last so intentional application values override matching keys from the default Resource. Revisit this if a detector provides a more accurate `service.name`; merge order should reflect whichever source is trusted for each attribute.

### 6.2. Keeping Resources Consistent Across Signals

When an application configures the SDK manually, pass the same Resource to all providers:

~~~java
Resource resource = detected.merge(application);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .build();
~~~

When configuring the Logs SDK, apply the same Resource to `SdkLoggerProvider`. If using the Java agent or Spring Boot starter, configure the Resource via autoconfiguration and verify all three signals receive the required attributes.

Avoid having the agent initialize global providers while also creating your own separate providers unintentionally. Two providers can have different Resources, samplers, or exporters, fragmenting or duplicating data from the same application.

### 6.3. Generating Properly Scoped Instance IDs

`service.name` identifies the logical service; `service.instance.id` identifies a specific replica. In a deployment with multiple pods, all pods typically share `service.name` while each pod requires its own `service.instance.id`.

Example:

~~~text
Pod checkout-7f8c9d
  service.name = checkout-service
  service.instance.id = checkout-7f8c9d

Pod checkout-2a4b6c
  service.name = checkout-service
  service.instance.id = checkout-2a4b6c
~~~

Do not use hostname or pod name as `service.name`, because that turns every replica into a different service in the backend. Also do not assign the same fixed instance ID to all replicas. Use deployment-platform metadata or an ID-generation mechanism aligned with the instance lifecycle.

## 7. Inspecting and Diagnosing Overwritten Resource Values

When the backend displays the wrong service name, version, or environment, trace back the Resource creation sources and each processing step.

A practical troubleshooting workflow:

1. **Inspect input configuration.** Read effective `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, system properties, and SDK configuration.
2. **Inspect application Resources.** Verify the default Resource, explicitly declared Resource, and `merge` call order.
3. **Inspect instrumentation.** Identify whether the Java agent, starter, or manually configured SDK owns the providers.
4. **Inspect the Collector.** Review the processor list per pipeline, applied actions, and processing order.
5. **Inspect exported data.** Compare Resource attributes across traces, metrics, and logs to see if they match and accurately reflect the instance.
6. **Inspect schema URLs.** If attribute names or meanings are inconsistent, inspect source schemas and Semantic Conventions versions.

The table below maps symptoms to common causes:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| All services show the same name | Collector upserts `service.name` with a constant | Inspect shared resource processor |
| `service.name` stays at default value | Application Resource merged before default Resource | Check merge order |
| Old version appears after deployment | Environment variable or processor overwrites version | Compare runtime configuration with pipeline |
| Replicas cannot be distinguished | `service.instance.id` set to the same value | Check instance ID generation source |
| Traces and metrics have different Resources | Two providers use separate Resource configs | Compare provider and autoconfiguration settings |
| Environment attribute disappears | Processor deletes or mutates key | Inspect processor action and order |
| Schema URL becomes empty | Merged Resources have incompatible schema URLs | Inspect schema URL of each source |

When fixing, modify the owning source or the processor causing the overwrite. Then send a test trace, metric, and log to verify the output across all three signals. Do not check only one signal type, because providers or pipelines may be configured differently.

## 8. Design Principles to Avoid Resource Conflicts

- Assign one primary owning source for each critical attribute.
- Use `service.name` for stable logical identity and `service.instance.id` for individual replicas.
- Place the default Resource first, then intentionally merge higher-priority Resources afterward.
- Use `insert` when only filling missing values; use `upsert` when authoritative to replace existing values.
- Never hardcode a shared `service.name` or `service.version` on a Collector serving multiple services.
- Never put per-request changing data into a Resource.
- Keep traces, metrics, and logs on the same Resource when emitted from the same service instance.
- Verify schema URLs and Semantic Conventions versions when upgrading the agent, SDK, or Collector.
- Inspect exported data after every change to merge order or processors.

## 9. Implementation Checklist

- [ ] Sources for `service.name`, `service.namespace`, `service.version`, and `service.instance.id` are defined.
- [ ] `service.name` is identical across replicas of the same service.
- [ ] `service.instance.id` distinguishes individual instances.
- [ ] `deployment.environment.name` uses a standardized value set.
- [ ] `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` do not conflict.
- [ ] Merge order and overwrite rules in the Java SDK are verified.
- [ ] Resources are attached consistently to traces, metrics, and logs.
- [ ] Collector uses `insert`, `update`, `upsert`, or `delete` intentionally.
- [ ] Collector pipelines do not overwrite multiple services' identities with a single generic value.
- [ ] Schema URLs and Semantic Conventions are compatible across components.
- [ ] Actual Resources are verified in the backend after deployment.

## Conclusion

Resources identify the service and instance generating telemetry. When multiple sources contribute attributes, merge order determines which value wins: a Resource merged later can overwrite colliding keys from an earlier Resource. Java/Spring Boot applications need clear ownership per attribute, one consistent Resource across all three signals, and Collector configurations scoped to the right data level. This ensures the backend can accurately group traces, metrics, and logs by service, version, environment, and instance, without a processor or default configuration accidentally corrupting telemetry identity.
