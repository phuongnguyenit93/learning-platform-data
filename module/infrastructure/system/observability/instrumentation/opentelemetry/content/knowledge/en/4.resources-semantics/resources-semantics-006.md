# Resource Detectors and Environment-Detected Data

OpenTelemetry attaches a `Resource` to telemetry to describe the entity emitting the data. Resources answer questions such as: which service created this span, which instance is running, which environment the application is in, which container or Kubernetes cluster the workload belongs to, and which cloud platform it runs on. Detectors gather that information from configuration or the execution environment so traces, metrics, and logs can be grouped and correlated consistently.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Resources form the foundation for linking Java/Spring Boot application telemetry with deployment infrastructure. This lesson explains how to distinguish a Resource from span/metric/log attributes, the categories of data commonly detected by detectors, how to configure and merge Resources in Java, and how to verify and protect environment data.

## 1. Resource Describes the Entity Emitting Telemetry

A Resource is a collection of attributes attached to the entity generating telemetry. For a Spring Boot process, the Resource typically describes the running service and instance. When the SDK creates a span, records a metric, or emits a log, the data carries the corresponding provider's Resource.

For example, a request passing through `checkout-api` may generate multiple spans, several measurements, and many logs. Those records can have different operational attributes, yet all are attached to the Resource identifying the `checkout-api` service and instance that emitted them.

```mermaid
flowchart TD
    A[Environment and deployment metadata] --> B[Resource detectors]
    C[Explicit service configuration] --> D[Resource merge]
    B --> D
    D --> E[Resource]
    E --> F[TracerProvider]
    E --> G[MeterProvider]
    E --> H[LoggerProvider]
    F --> I[Spans]
    G --> J[Metrics]
    H --> K[Log records]
```

A Resource is usually determined when initializing the SDK and remains stable over the process lifecycle. It is not a place to store data that changes per request. For example, `service.name` and `service.version` belong on the Resource; `http.request.method`, `http.response.status_code`, or an operation result are better suited as span or metric attributes.

### 1.1. Distinguishing Resource from Span, Metric, and Log Attributes

| Location | Question Answered | Example |
|---|---|---|
| Resource attributes | Which entity emitted the telemetry? | `service.name=checkout-api`, `service.version=2.8.0` |
| Span attributes | What did the specific operation do? | `http.request.method=POST`, `db.system.name=postgresql` |
| Metric attributes | Which group does the measurement belong to? | `http.request.method=GET`, `outcome=success` |
| Log attributes | What context does this event have? | `event.name=payment.declined`, `error.type=TimeoutException` |

Do not put `request.id`, `user.id`, `order.id`, or dynamic URLs into the Resource. These values change per request or business entity, causing the Resource to change continuously and generating a large number of data groups. When investigating a single request, use spans or logs under an appropriate data policy.

## 2. Commonly Used Resource Attributes

OpenTelemetry Semantic Conventions define common attribute names and meanings so libraries, detectors, and backends interpret data uniformly. The following attributes are typically useful when observing Java/Spring Boot applications.

### 2.1. Service Identity

| Attribute | Meaning | Example |
|---|---|---|
| `service.name` | Stable logical name of the service | `checkout-api` |
| `service.namespace` | Group or domain containing the service | `commerce` |
| `service.version` | Application version | `2.8.0` |
| `service.instance.id` | Unique identifier of an instance | `checkout-api-7f9c8d6b5c-k4m2p` |
| `deployment.environment.name` | Deployment environment | `production` |

`service.name` should remain consistent across replicas of the same service. `service.instance.id` distinguishes individual replicas or processes. When running multiple pods, each instance needs a distinct ID; if all replicas share the same `service.instance.id`, the backend may merge emission sources that need to stay separate.

Do not use the pod name as `service.name`, because pods often change during deployments or autoscaling. You can use the pod name or an appropriate instance ID for `service.instance.id` if that value is unique within the observability scope.

### 2.2. Process and Runtime Information

Detectors can gather attributes such as:

- `process.pid`: process PID.
- `process.executable.name`: executable name.
- `process.command`: launch command, if the environment permits reading it.
- `process.runtime.name`: runtime name, such as JVM.
- `process.runtime.version`: runtime version.
- `process.runtime.description`: runtime description.

These attributes help identify differences among instances running different JVM versions or launch configurations. However, command lines can contain sensitive arguments if secrets are passed improperly; inspect contents before exporting.

### 2.3. Host and Operating System Information

Host and OS detectors can provide information about the machine or node running the process:

- `host.name`, `host.id`, `host.arch`, and related CPU attributes.
- `os.type`, `os.description`, `os.name`, or `os.version` depending on the detector and supported conventions.

In containerized environments, the host may refer to the cluster node rather than the container. Therefore, understand which source the detector reads: node OS information and container information belong to two different identity layers.

### 2.4. Container Information

When an application runs in a container, compatible detectors can identify the container runtime, container ID, or running image. Common attributes fall under the `container.*` namespace, such as image name, tag, or ID.

Container IDs can change on every rollout or restart. This is typically deployment-instance metadata rather than the stable logical name of the service. Image name/tag helps identify the release build, but does not replace `service.version` if the application has its own versioning convention.

### 2.5. Kubernetes Information

In Kubernetes, the Resource can include cluster and workload metadata, for example:

- `k8s.cluster.name`: cluster name.
- `k8s.namespace.name`: namespace.
- `k8s.pod.name` and `k8s.pod.uid`: pod identity.
- `k8s.deployment.name`, `k8s.statefulset.name`, or corresponding workload attributes.
- Node or container attributes if the detector can access that metadata.

Detectors can retrieve data via the Kubernetes API, service account, or values injected into the container via the Downward API. Grant only the exact metadata read permissions needed; do not grant broad permissions to an application solely for telemetry collection. When using the Downward API, explicitly define which environment variables or mounted files are included in the pod spec.

### 2.6. Cloud Information

Cloud detectors can identify the provider, account, region, availability zone, or platform running the application. Common attribute groups include `cloud.provider`, `cloud.account.id`, `cloud.region`, `cloud.availability_zone`, and `cloud.platform`.

Cloud details help compare latency or errors across regions, accounts, and deployment platforms. Some detectors read the cloud provider's metadata service; this depends on networking, permissions, and the actual environment. Do not assume cloud detectors work when the application runs locally or when the metadata endpoint is blocked.

## 3. How Do Resource Detectors Work?

A resource detector is a component that discovers execution-environment details and converts them into Resource attributes. Depending on the implementation, data can come from configuration, environment variables, the operating system, container runtime, Kubernetes API, or a cloud metadata endpoint.

A general workflow:

1. The SDK or autoconfiguration mechanism initializes default Resources.
2. Enabled detectors read data from their corresponding sources.
3. Collected Resources are merged according to configuration precedence rules and merge order.
4. The final Resource is attached to providers so spans, metrics, and logs share a common source identity.

Not all detectors are enabled in every packaging model. The Java agent, Spring Boot starter, SDK autoconfiguration, and manually initialized SDK can provide different sets of detectors or activation mechanisms. Detectors also depend on metadata read permissions and the deployment environment. Verify the capabilities of the exact version in use rather than assuming simply adding the SDK automatically surfaces host, container, Kubernetes, and cloud details.

### 3.1. Common Data Sources

| Source | Example Data | How Detectors Can Access It |
|---|---|---|
| Application configuration | Service name, version, environment | Properties or environment variables |
| JVM and process | PID, runtime, executable | JVM/system properties and process info |
| OS and host | OS, architecture, hostname | OS APIs or system files |
| Container | Container ID, image | Runtime metadata or mounted files/cgroups |
| Kubernetes | Cluster, namespace, pod, workload | Downward API or Kubernetes API |
| Cloud | Provider, region, zone, account | Cloud provider metadata endpoint |

Each source has its own limitations. For example, a container may obscure part of the host information; the Kubernetes API may be restricted by RBAC; cloud metadata may be unreachable due to network policies. If a detector cannot read data, the Resource will simply omit those attributes. The application must function normally when an optional detector has no data, while logging appropriate configuration or diagnostics.

### 3.2. Detectors in the SDK vs. Detectors in the Collector

Resource detection can happen in two places:

- **Inside the application process:** the Java agent or SDK autoconfiguration reads metadata at startup and attaches the Resource to telemetry before export.
- **At the OpenTelemetry Collector:** receivers ingest telemetry, and then a processor such as `resourcedetection` can supplement host, container, Kubernetes, or cloud metadata per Collector configuration.

Detectors in the SDK know the application's process and runtime accurately. The Collector may have broader access to infrastructure metadata and centralize policies in one place. When choosing where to run detection, determine which component actually sees the needed metadata and has valid permissions.

If both the SDK and the Collector add the same attribute, control override ordering to prevent inconsistent values. For example, `host.name` detected by the application may describe the container's node, whereas an attribute with the same name detected by the Collector comes from the Collector's own environment. Verify the meaning of each value before merging.

## 4. Configuring Resources in Java/Spring Boot

With the Spring Boot starter or Java agent supporting autoconfiguration, basic attributes can be configured via properties or environment variables. Example in `application.properties`:

```properties
otel.service.name=checkout-api
otel.resource.attributes=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

Or declared in the runtime environment:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` sets the service name. `OTEL_RESOURCE_ATTRIBUTES` passes additional key-value pairs for the Resource. Configuring via environment variables is convenient when the same artifact is deployed across multiple environments; the deployment pipeline can supply the appropriate namespace, version, and environment without modifying source code.

### 4.1. Creating an Explicit Resource During Manual SDK Initialization

When initializing the SDK manually, the application can build a Resource containing attributes determined from deployment configuration and merge it with the default Resource:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource applicationResource = Resource.create(Attributes.of(
    AttributeKey.stringKey("service.name"), "checkout-api",
    AttributeKey.stringKey("service.namespace"), "commerce",
    AttributeKey.stringKey("service.version"), "2.8.0",
    AttributeKey.stringKey("deployment.environment.name"), "production",
    AttributeKey.stringKey("service.instance.id"), instanceId
));

Resource resource = Resource.getDefault().merge(applicationResource);
```

`instanceId` should come from a configuration source or environment that guarantees uniqueness per instance. The snippet above illustrates creating and merging a Resource; in a real application, use the same Resource for `SdkTracerProvider`, `SdkMeterProvider`, and `SdkLoggerProvider` so all three signals share the same service identity.

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .build();
```

`Resource.getDefault()` provides the SDK's default Resource. That does not mean all infrastructure detectors have run. With a manually initialized SDK, you must explicitly configure or invoke the appropriate detector mechanism if you want to include container, Kubernetes, or cloud metadata. When using a starter/agent, let the autoconfiguration owning the SDK manage detectors according to its configuration.

### 4.2. Merge and Precedence

A final Resource is typically merged from multiple layers:

1. Default attributes provided by the SDK.
2. Process, host, OS, or environment detector attributes.
3. Attributes provided by the deployment platform.
4. Service attributes explicitly configured for the application.

When two Resources share the same key, the value from the Resource merged later can override the earlier value according to the SDK's merge rules. Therefore, merge order matters. In the Java example, `Resource.getDefault().merge(applicationResource)` allows explicit service values in `applicationResource` to replace matching keys from the default Resource.

Avoid letting multiple sources define the same key without a precedence rule. For example, if the service name is read from an environment variable in one place and hardcoded in another, the observed value may not match the deployment environment. Establish a canonical source for each attribute group:

- `service.*` group: application release/deployment configuration.
- `k8s.*` group: Kubernetes metadata supplied by detectors or the Downward API.
- `container.*` group: container metadata from the runtime or platform.
- `cloud.*` group: metadata from cloud detectors or platform configuration.
- `process.*`, `host.*`, `os.*` groups: detectors corresponding to process, host, and OS.

If the same key has two valid values representing two different meanings, use the proper convention attributes or choose one clear source. Do not build a Resource with conflicting values and expect the backend to infer the right one.

## 5. Custom Detectors and Custom Attributes

Some environments need additional custom metadata, such as internal workload name, logical region, or role of a worker group. Before creating custom attributes, check whether Semantic Conventions already define a suitable key. Use standard keys when meanings match so dashboards and query tools can be shared across services.

If a custom detector is needed, implement it using the Resource provider/detector extension mechanism supported by your SDK autoconfiguration or distribution. Exact extension mechanisms and interfaces depend on version; check that version's API documentation. Custom detectors should:

- Read from configuration sources or metadata with restricted access.
- Run at startup, rather than calling metadata endpoints on every request.
- Have appropriate timeouts and error handling if the metadata source is unavailable.
- Produce only attributes that are stable over the instance lifecycle.
- Avoid collecting all environment variables, command lines, or secret stores.
- Document data sources, data types, access permissions, and precedence rules.

Example of a bounded-scope custom attribute set:

```text
app.component=checkout-worker
app.region_group=apac
app.workload_role=consumer
```

Custom attribute names should be namespaced to avoid collisions with Semantic Conventions or attributes from other libraries. Do not invent a name similar to a standard attribute while giving it a different meaning.

## 6. Choosing Detected Data by Deployment Environment

Not every environment requires every detectable attribute. Start from the operational questions you need to answer.

### 6.1. Running Locally or on Developer Machines

Locally, service name, version, environment, and process/runtime are usually enough to distinguish telemetry. Host/OS details can be added when investigating differences across developer machines. Never use a default `production` value for local environments, as dashboards will mix test data with production data.

### 6.2. Running in Containers

When running Docker or an equivalent container runtime, distinguish service, instance, and container. `service.name` holds the logical name; `service.instance.id` or `container.id` identifies the specific instance; `container.image.name` and tag identify the image. Never stuff the container ID into the service name.

If the application lacks permission to read runtime metadata, supply required values via environment variables or the orchestration platform. Do not mount the runtime socket into the application just to detect the container without a strong operational reason and proper security review.

### 6.3. Running in Kubernetes

Kubernetes provides metadata such as namespace, pod name, pod UID, and node. Selected values can be injected into the container via the Downward API, or detected by a Collector/agent with Kubernetes API access.

Do not copy all labels and annotations into the Resource. Some labels change frequently or have high cardinality; others may contain internal information. Select only stable, necessary keys with clear naming rules. When using a service account, grant least-privilege permissions and review token/access rotation.

### 6.4. Running on Cloud

Cloud metadata is useful when analyzing by provider, region, zone, or account. Enable only detectors matching your actual cloud and verify the metadata endpoint is reachable under platform policies. If the application runs outside the cloud, missing cloud attributes is normal.

Account, project, or subscription identifiers may be sensitive in some organizations. Define who can query Resources and data-sharing policies before exporting those identifiers.

## 7. Resource Quality and Security Controls

Because Resources are attached to many spans, metrics, and logs, an incorrect or sensitive attribute can spread across all telemetry. Treat Resource verification as part of application configuration.

Key principles:

1. **Stability:** `service.name`, `service.namespace`, and `service.version` must follow clear conventions.
2. **Uniqueness:** `service.instance.id` distinguishes instances that need separate observation.
3. **Traceability:** know whether each attribute comes from environment variables, JVM, host, container, Kubernetes, or cloud.
4. **Consistency:** traces, metrics, and logs from the same service carry compatible Resources.
5. **Restraint:** collect only attributes useful for diagnostics and analysis.
6. **Safety:** never export tokens, passwords, private keys, connection strings with credentials, or unfiltered environment variables.
7. **Convention compliance:** prefer current semantic conventions, matching data types and key meanings.

Resources also affect how backends group data. If `service.name` changes per pod or `service.version` is mistakenly set to a build ID generated on every startup, dashboards become difficult to aggregate. If `service.instance.id` is identical across all replicas, instance comparisons lose meaning. Verify these attributes in a real deployment before scaling out.

## 8. Verifying Detectors and Resources in Practice

A verification procedure to run after the application sends telemetry to the Collector:

1. Start one instance with known `service.name`, version, and environment.
2. Send a test request to generate spans and metrics.
3. Inspect Resource attributes on spans and metrics; if logs are exported via the SDK, inspect the log record's Resource.
4. Cross-check `service.instance.id`, container ID, or pod UID against the running instance.
5. Start an additional replica and confirm `service.name` stays the same while instance identifiers change.
6. Change the deployment environment and confirm `deployment.environment.name` reflects the new value.
7. Verify no secrets, sensitive command lines, or out-of-scope labels appear in the Resource.
8. Temporarily make the metadata endpoint or detector permissions unavailable in a test environment to confirm the application handles errors gracefully.

| Symptom | Possible Cause | Investigation Step |
|---|---|---|
| Missing `service.name` | Service name unconfigured or autoconfiguration did not pick up config | Check `OTEL_SERVICE_NAME`, `otel.service.name`, and final Resource |
| All pods share the same `service.instance.id` | Static value used across all replicas | Pull a unique ID from the deployment platform |
| Missing `k8s.*` | Detector disabled, missing permissions, or metadata not provided | Check Downward API, RBAC, and Collector/agent configuration |
| Missing `cloud.*` | Running locally, metadata endpoint unreachable, or incompatible detector | Confirm environment and supported detectors |
| Unexpected `host.name` | Container and node expose different host views | Identify the detector and where detection runs |
| Different Resources between traces and metrics | Providers use different Resources or initialization configs | Unify the same Resource across providers |
| Secret attributes in Resource | Overly broad detector or command line contains secrets | Narrow key allowlist and filter before export |

## 9. Recommended Implementation Workflow

When setting up Resource detection for a Java/Spring Boot application:

1. Define service name, namespace, version, environment, and instance ID per organizational conventions.
2. Choose the SDK management mechanism (starter, Java agent, or manual initialization) and list the detectors it supports.
3. Decide which detectors run inside the application and which run at the Collector.
4. Grant least-privilege access to metadata sources; prefer explicit config or the Downward API where appropriate.
5. Establish precedence among default Resource, detectors, and service configuration.
6. Use the same Resource for tracer, meter, and logger providers.
7. Verify actual Resources across all three signals and across replicas.
8. Filter sensitive attributes, bound cardinality, and validate data before promoting to production.

Resource detectors enable telemetry to be tied to the right service, process, and environment that emitted it. When data sources, precedence, and access permissions are controlled, traces, metrics, and logs share a unified identity to support error investigation and cross-service performance analysis.

## 10. Key Takeaways

- A Resource describes the entity emitting telemetry; span, metric, and log attributes describe specific operations or events.
- `service.name` stays stable across replicas; `service.instance.id` distinguishes individual instances.
- Process, host, OS, container, Kubernetes, and cloud are distinct metadata sources depending on detectors and permissions.
- `Resource.getDefault()` does not guarantee all infrastructure detectors have run; autoconfiguration governs which detectors are active.
- Resource merging is order-dependent; define canonical sources and precedence for each attribute group.
- Detectors can run in the SDK/agent or at the Collector; choose where metadata and permissions reside.
- Never put secrets, per-request data, or high-cardinality attributes into a Resource.
- Inspect Resources across traces, metrics, and logs, and compare multiple replicas before releasing.
