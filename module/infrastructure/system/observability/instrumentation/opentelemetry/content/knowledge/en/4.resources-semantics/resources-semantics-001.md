# Resources: Telemetry Source Identity

## Learning Objectives

After this lesson, you will be able to:

- Explain what a resource is in the OpenTelemetry data model and its role for traces, metrics, and logs.
- Distinguish between service identity, instance identity, and per-operation information.
- Select appropriate resource attributes for Java/Spring Boot applications.
- Configure resources using environment variables or the OpenTelemetry SDK.
- Recognize naming mistakes, cardinality issues, sensitive data exposure, and inconsistencies across deployment environments.
- Inspect exported resources through the Collector to ensure telemetry can be properly grouped and queried.

## 1. What Is a Resource?

A Resource is a set of attributes describing the entity that produces telemetry. That entity is typically a running service, a process, a container, a host, or a cloud workload. A Resource answers the question: **where was this data emitted from?**

For example, an ordering system might run multiple replicas of `order-service`. Each replica generates spans, metrics, and logs. A Resource attaches the service identity, version, environment, and instance to the telemetry so operators know which service, which deployment, and which specific process produced the data.

An illustrative resource:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: order-pod-7f9c
deployment.environment.name: production
host.name: node-03
~~~

When telemetry is sent, the resource helps the backend group data along stable dimensions. For example, operators can view all errors for `order-service`, compare two versions, or isolate a single instance experiencing high latency.

A Resource is not a record of an individual request. An HTTP request might have method, route, and status code attributes; this information describes the operation and usually belongs to a span or metric. A Resource describes the telemetry source throughout the lifecycle of the corresponding provider or process.

## 2. Resource in the OpenTelemetry Data Model

OpenTelemetry defines dedicated data structures for traces, metrics, and logs. In the telemetry transport model, these data groups are attached to a resource to indicate the entity that created them. You can visualize this as:

~~~text
Resource: service.name=order-service
|
+-- Traces
|   +-- Trace A
|   |   +-- Span: POST /orders
|   |   +-- Span: inventory.reserve
|   +-- Trace B
|
+-- Metrics
|   +-- http.server.request.duration
|   +-- jvm.memory.used
|
+-- Logs
    +-- INFO: order accepted
    +-- ERROR: inventory timeout
~~~

A single resource can be attached to many spans, metric data points, and log records produced by the same source. When multiple instances of a service export data, each instance typically has its own resource because the instance attributes differ, yet those resources still share the service identity such as `service.name` and `service.version`.

A Resource is part of the telemetry context, not a fourth signal type. The three primary signals remain traces, metrics, and logs; the resource provides source information for each signal.

### 2.1. Resource and Instrumentation Scope

Both Resource and instrumentation scope help identify the origin of data, but they describe two different entities:

| Component | Question Answered | Example |
|---|---|---|
| Resource | Which entity emitted the telemetry? | order-service, version 2.3.1, instance order-pod-7f9c |
| Instrumentation scope | Which instrumentation component created the telemetry? | HTTP instrumentation library, specific library version |
| Span attributes | What context does this operation have? | HTTP method, route, status code |
| Log attributes | What information does this event have? | error.type, internal error code |
| Metric attributes | Along which dimensions is this measurement grouped? | normalized route, method, status |

For example, a span created by HTTP server instrumentation still belongs to the resource of `order-service`. The scope identifies that the HTTP instrumentation library created the span; the resource identifies which running service emitted that span.

### 2.2. Stability of Resources

A Resource is typically created when configuring the SDK or provider. During operation, resource attributes should remain stable so the backend can group data consistently. Values that change per request—such as order ID, user ID, or request ID—are not suitable as resource attributes.

The OpenTelemetry SDK represents `Resource` as an immutable object. When information from multiple sources needs to be combined, the SDK or configuration component creates a new resource by merging the input resources. Applications should not modify the resource per request; data tied to an individual operation should be placed on the appropriate span, log, or metric.

## 3. Commonly Used Resource Attributes

OpenTelemetry semantic conventions standardize attribute names and meanings so multiple libraries and services can exchange telemetry uniformly. Some common resource attributes include:

| Attribute | Meaning | Example |
|---|---|---|
| service.name | Logical name of the service | order-service |
| service.namespace | Group or namespace containing the service | commerce |
| service.version | Version of the running service | 2.3.1 |
| service.instance.id | Unique identifier of an instance | order-pod-7f9c |
| deployment.environment.name | Deployment environment | production |
| host.name | Host name | node-03 |
| host.id | Host identifier | host-83a1 |
| process.pid | Process ID | 1842 |
| process.runtime.name | Runtime name | Java |
| process.runtime.version | Runtime version | 21.0.2 |
| container.id | Container identifier | container-abc123 |
| k8s.namespace.name | Kubernetes namespace | commerce-prod |
| k8s.pod.name | Kubernetes pod name | order-service-7f9c |
| cloud.provider | Cloud provider | aws |
| cloud.region | Cloud region | ap-southeast-1 |

Not every application needs all of these attributes. Collect only the fields that are useful for querying, analysis, or operations. An application running directly on a virtual machine might need service, process, and host attributes; an application running in Kubernetes might also need container and Kubernetes attributes.

### 3.1. service.name — Logical Service Name

`service.name` is the key attribute for identifying a service. Its value needs to remain stable across instances belonging to the same service. For example, all order-processing replicas use `order-service`, even though each replica has a different pod name or instance ID.

Do not set `service.name` to:

- An individual pod or container name, because every scale event or deployment can generate a new name.
- The host name of the machine, because multiple services may run on the same host.
- A request URL or route, because each request may hit a different endpoint.
- A user ID or tenant ID, because that is not the service identity.

The service name should be consistent across development, staging/testing, and production environments. If you need to distinguish environments, use `deployment.environment.name` instead of creating a different `service.name` for each environment.

### 3.2. service.namespace — Service Group

`service.namespace` helps group related services or services belonging to the same system domain. For example, `commerce` might contain `order-service`, `inventory-service`, and `payment-service`. A namespace helps prevent confusion when multiple teams use the same service name in independent systems.

Here, namespace is an organizational attribute of the service, not synonymous with a Java package, Kubernetes namespace, or OS namespace. If you need to describe a Kubernetes namespace, use the corresponding Kubernetes attribute.

### 3.3. service.version — Running Version

`service.version` indicates the version of the service emitting telemetry. This value is useful when comparing behavior before and after a deployment, detecting bugs that appear in only one release, or checking the impact of source code changes.

Use a consistent versioning convention, such as the release version or build version managed by your organization. Avoid putting a full commit hash or per-request changing value into metric labels if doing so creates high cardinality. You can use a concise, release-stable version.

### 3.4. service.instance.id — Instance Identity

`service.instance.id` distinguishes a specific instance among replicas of the same service. The value must be unique within an appropriate scope and must not change during the lifetime of the instance. For example, each pod of `order-service` has its own instance ID, while all share the same `service.name`.

An instance identifier helps isolate a pod with a high error rate or compare load distribution across replicas. When an instance is replaced, the new ID helps distinguish the new process from the old one.

Do not use `service.instance.id` as an unbounded metric label if the system has a highly dynamic number of instances. Weigh query needs and cardinality cost before applying this attribute to every metric.

### 3.5. deployment.environment.name — Deployment Environment

This attribute describes the environment in which the service is running, such as `development`, `staging`, or `production`. Values should be used consistently across services so dashboards and queries can filter by environment.

Do not put machine names, cluster names, or pod names into the environment field. Those details describe deployment infrastructure and have their own attributes.

## 4. Choosing Resources by Runtime Environment

A Java/Spring Boot service can run on a developer machine, a virtual machine, a container, or Kubernetes. The Resource should reflect the logical identity of the service and add infrastructure details when they aid diagnostics.

### 4.1. Running Directly on a Machine or Virtual Machine

Example resource for a service running as a Java process:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: order-vm-03
deployment.environment.name: production
host.name: app-node-03
process.runtime.name: Java
process.runtime.version: 21.0.2
~~~

The service fields identify the service; host and process fields add information about where the process is running. If the host runs multiple applications, `service.name` must still distinguish each logical service.

### 4.2. Running in a Container

In a container environment, each replica usually has its own container ID. The Resource can include `service.name`, `service.version`, and `service.instance.id` along with `container.id`. The container name or container ID helps isolate incidents, but should not replace `service.name`.

If a container is recreated, the container ID may change. This is normal behavior; the system still groups replicas under the same `service.name` and can compare by `service.version`.

### 4.3. Running on Kubernetes

Kubernetes provides context such as cluster, namespace, pod, node, and container. Resource detectors can collect several of these attributes from the runtime environment or metadata APIs.

Example:

~~~yaml
service.name: order-service
service.namespace: commerce
service.version: 2.3.1
service.instance.id: 8a17f0d2-7f9c-4a4d-8f9c-3b6e7a9c12ab
deployment.environment.name: production
k8s.namespace.name: commerce-prod
k8s.pod.name: order-service-7f9c
k8s.node.name: worker-03
container.id: 5f4d...
~~~

Pod and node details assist infrastructure-level incident investigation. However, pod names can change after a rollout or reschedule; `service.name` and `service.version` remain the primary grouping dimensions for the service.

Kubernetes or cloud resource detectors may require permission to read metadata. Grant only the minimum required permissions; inspect the data returned by detectors and do not allow telemetry to contain service account tokens or workload secrets.

### 4.4. Running on Cloud

Cloud resource attributes can describe the provider, region, availability zone, account, or running resource. This information is useful when comparing latency across regions or investigating a node in a specific zone.

Collect only necessary cloud metadata. Some fields may expose account structure, project names, or internal topology. Review backend access permissions and data policies before exporting them.

## 5. Configuring Resources in Java/Spring Boot

You can configure resources using environment variables when using the OpenTelemetry Java agent, or through the SDK when the application manages providers directly. For Spring Boot, the Java agent is often a convenient starting point because it can instrument supported frameworks and libraries.

### 5.1. Configuration via Environment Variables

Example configuration when running an application:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.3.1,deployment.environment.name=staging,service.instance.id=order-local-01"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export JAVA_TOOL_OPTIONS="-javaagent:/otel/opentelemetry-javaagent.jar"
~~~

`OTEL_SERVICE_NAME` sets the service name. `OTEL_RESOURCE_ATTRIBUTES` passes comma-separated `key=value` pairs. The endpoint and protocol variables configure the telemetry export destination. The example above uses OTLP/HTTP; the endpoint and protocol must match the receiver enabled on the Collector.

In production environments, do not use an unencrypted HTTP endpoint over an untrusted network. Configure TLS, authentication, and secrets according to your deployment platform. If an attribute value contains special characters, follow the OpenTelemetry configuration encoding rules instead of arbitrarily adding commas or equals signs to the string.

`OTEL_SERVICE_NAME` is the direct way to configure `service.name` and takes precedence over setting `service.name` inside `OTEL_RESOURCE_ATTRIBUTES`. Therefore, set the service name in one clear place and avoid conflicting configurations between the two variables.

### 5.2. Configuring Resources with the OpenTelemetry SDK

When the application manages the OpenTelemetry SDK directly, it can create a `Resource` and attach it to the provider. Concise example:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

public final class TelemetryConfiguration {
    public SdkTracerProvider createTracerProvider() {
        Resource applicationResource = Resource.create(
            Attributes.of(
                AttributeKey.stringKey("service.name"), "order-service",
                AttributeKey.stringKey("service.namespace"), "commerce",
                AttributeKey.stringKey("service.version"), "2.3.1",
                AttributeKey.stringKey("deployment.environment.name"), "staging"
            )
        );

        Resource resource = Resource.getDefault().merge(applicationResource);

        return SdkTracerProvider.builder()
            .setResource(resource)
            .build();
    }
}
~~~

This snippet demonstrates creating a resource from application attributes, merging it with the default resource, and attaching it to `SdkTracerProvider`. In a real application, the provider must be registered and lifecycle-managed properly; you must also configure the exporter, sampler, and shutdown hooks to flush data when the application stops.

If using the Spring Boot starter or Java agent, check the configuration mechanism provided by that component before creating additional providers yourself. Creating unexpected extra providers can split telemetry into separate configuration pipelines or break shared context propagation.

## 6. Resource Detectors and Merging Attributes

A resource detector is a component that discovers information about the runtime environment to add to the resource. Detectors can read environment variables, system properties, container metadata, Kubernetes metadata, or cloud metadata.

For example, the application can explicitly declare `service.name` and `service.version`, while detectors supplement `host.name`, `process.runtime.version`, or pod information. When combining them, determine which source is authoritative for each attribute to avoid inconsistent values.

A sensible configuration workflow:

1. Declare the logical service identity using `service.name` and `service.namespace` if needed.
2. Declare `service.version` and `deployment.environment.name` from the build/deploy pipeline.
3. Generate `service.instance.id` for each instance according to the workload lifecycle.
4. Enable the required detectors for process, host, container, Kubernetes, or cloud.
5. Inspect the merged resource result to catch duplicate attributes or incorrect values.
6. Export only fields that are permitted and operationally useful.

Merge order can affect the final value when two resources contain the same key. Check the rules of the SDK, Java agent, or distribution in use; do not assume all detectors have the same precedence. A clear policy should designate one authoritative source for each critical attribute.

## 7. Resources, Semantic Conventions, and Schema URLs

Semantic conventions define the names, data types, and meanings of common attributes. When services share conventions, the backend can group and query data consistently. For example, `service.name` must have the same meaning across traces, metrics, and logs; `deployment.environment.name` must represent the deployment environment rather than the cloud region.

Semantic conventions evolve and are updated across versions. During transitions, some attributes may be renamed or marked deprecated. Do not rename attributes arbitrarily based on team preference. Identify which convention version your libraries and backend support, then plan a controlled migration.

A Schema URL can be attached to a `Resource` to indicate the schema describing the structure and meaning of the attributes. This tells processing components how to interpret the data and supports transformations when schemas change. The Schema URL does not replace attribute values; it provides metadata about the schema convention applied to the resource.

When upgrading the Java agent, SDK, or semantic conventions, check:

- Which attributes were added, renamed, or marked deprecated?
- Do the backend and dashboards understand the new attribute names?
- Is data transformation needed in the Collector during a compatibility period?
- Are existing queries and alerts affected?

## 8. Resources and Cardinality

Resource attributes are typically attached to all telemetry from an instance. If an attribute changes too frequently, the backend may have to create many new data groups or time series.

For example:

- `service.name` has a small set of values, stable with the number of services.
- `service.version` grows with releases, usually manageable.
- `service.instance.id` varies by instance; the count can be large in autoscaling systems.
- `request.id`, `user.id`, and `order.id` change with every operation and are unsuitable as resource attributes.

Especially for metrics, resource attributes may be converted into labels or dimensions in the backend. If instance IDs or pod names generate too many time series, ingest and query costs will increase. Evaluate the impact on your actual backend and select the necessary attributes for each metric type.

Not every high-cardinality attribute must be removed from all signals. Traces and logs may need identifiers to investigate a specific request, but indexing and retention limits should be considered. The principle is to place information at the right data level and use it only with a clear query objective.

## 9. Resource Security and Privacy

Resources can reveal details about infrastructure, environments, versions, and deployment topology. Therefore, resources must also follow telemetry security policies.

Do not place the following information into a resource:

- Passwords, tokens, API keys, or credentials.
- Kubernetes secrets or sensitive environment variable contents.
- Personal user information.
- Order, session, or request IDs that change per operation.
- Internal configuration details unnecessary for observability.

Enable only detectors that have access to the required metadata. If a detector must call a metadata service, restrict network and access permissions. When using the Collector to normalize or filter resources, verify that policies apply across traces, metrics, and logs rather than filtering only one signal.

## 10. Inspecting Exported Resources

After configuring resources, do not rely solely on checking environment variables or configuration files. Inspect the actual data received by the Collector and stored by the backend.

A verification procedure:

1. Start one Java/Spring Boot instance in a test environment.
2. Send a few requests to generate spans, metrics, and logs.
3. Use the Collector debug exporter or an appropriate inspection tool to inspect the resource attached to the data.
4. Confirm `service.name` and `service.version` match the running application.
5. Start two instances of the same service and confirm `service.name` is identical while `service.instance.id` differs.
6. Verify `deployment.environment.name` matches the current environment.
7. Confirm resource attributes appear consistently across traces, metrics, and logs.
8. Verify there are no tokens, secrets, or personal data in the resource.

Example expected results:

| Instance | service.name | service.version | service.instance.id | environment |
|---|---|---|---|---|
| Replica A | order-service | 2.3.1 | order-pod-a | production |
| Replica B | order-service | 2.3.1 | order-pod-b | production |

The results show two instances belonging to the same service and version, each with its own instance identity. If `service.name` differs between the two replicas, dashboards may treat them as two independent services. If the instance IDs are identical, operators may be unable to distinguish the telemetry source.

## 11. Common Mistakes When Designing Resources

| Mistake | Consequence | Fix |
|---|---|---|
| Using pod name as `service.name` | Each pod is treated as a separate service | Use a stable logical service name; put pod in Kubernetes attributes |
| Omitting `service.version` | Hard to compare behavior across releases | Populate version from build or deployment metadata |
| Using the same `service.instance.id` across all replicas | Unable to identify which instance caused errors | Generate a distinct ID per instance |
| Putting request ID or user ID into resource | Resource changes constantly and increases cardinality | Place request context on spans or logs where appropriate |
| Using inconsistent environment values | Production/staging queries become fragmented | Standardize `deployment.environment.name` |
| Enabling overly broad detectors | Collects unnecessary or sensitive metadata | Enable only purposeful detectors with least privilege |
| Configuring `service.name` in multiple conflicting places | Hard to predict the final value | Choose one authoritative configuration source and verify output |
| Not inspecting resources at the Collector/backend | Misconfigurations persist undetected | Verify actual telemetry after deployment |

## 12. Principles for Building Resource Identity

When deploying OpenTelemetry for Java/Spring Boot, establish service identity before adding detailed instrumentation. `service.name` must be stable across replicas; `service.namespace` helps organize service groups; `service.version` identifies the release; `service.instance.id` distinguishes individual processes or workloads; `deployment.environment.name` specifies the environment.

Next, add process, host, container, Kubernetes, or cloud information when it helps explain where and under what conditions the workload runs. Use semantic conventions to unify attribute names, verify schemas and detectors against library versions, and control cardinality and sensitive data.

Finally, verify the resource in telemetry received by the Collector and queryable in the backend. When resources are consistent across traces, metrics, and logs, operations teams can group data by service, compare versions, isolate instances, and investigate cross-service incidents with reliable context.

## Conclusion

A Resource is the identity of the entity emitting telemetry. It helps identify the service, version, instance, environment, and infrastructure associated with traces, metrics, and logs. A well-designed resource should be stable, follow consistent semantic conventions, have clear configuration sources, and contain only useful, safe attributes. In Java/Spring Boot, resources can be configured via environment variables, the SDK, or runtime environment detectors; the output should be verified at the Collector and backend to ensure every signal carries the proper context.
