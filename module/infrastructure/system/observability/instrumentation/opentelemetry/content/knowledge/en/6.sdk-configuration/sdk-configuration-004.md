# OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES

A trace or metric is only truly useful when operators know which service, version, and environment produced the data. OpenTelemetry represents this identity using a **Resource**. In Java/Spring Boot, two commonly used environment variables for configuring the Resource are `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`.

`OTEL_SERVICE_NAME` sets the service name via the standard `service.name` attribute. `OTEL_RESOURCE_ATTRIBUTES` adds other Resource attributes, such as namespace, version, deployment environment, and instance identifier. When configured properly, traces, metrics, and logs can be grouped under the same service identity in the backend, making it easier to compare replicas and isolate incidents.

This lesson belongs to module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, focusing on how to configure these two variables for Java/Spring Boot, how they are applied by the Java agent or SDK autoconfigure, and how to set the Resource when the application initializes the SDK manually.

## 1. Resource Tells Where Telemetry Comes From

A Resource is a collection of attributes describing the entity emitting telemetry. That entity can be a running service, a process, a container, or an infrastructure component. The Resource is attached to telemetry throughout export so operators can filter and group data by emitter.

For example, an e-commerce application might emit data with the Resource:

```text
service.name = orders-api
service.namespace = commerce
service.version = 1.4.0
deployment.environment.name = staging
service.instance.id = 8d6d...
```

These attributes answer different questions:

- `service.name`: which logical service is emitting telemetry?
- `service.namespace`: which group or domain does the service belong to?
- `service.version`: which software version is running?
- `deployment.environment.name`: which environment is the service running in?
- `service.instance.id`: which specific instance emitted the data?

`service.name` is typically the same across replicas of the same service. `service.instance.id` should distinguish individual running instances. If every pod shares the exact same `service.instance.id`, operators cannot easily tell which replica raised errors. Conversely, generating a new instance ID per request fragments data and fails to reflect the process lifecycle.

### 1.1 How Does a Resource Differ from Span Attributes?

A Resource describes the source entity, whereas span attributes describe a specific operation. The two layers serve different purposes:

| Data Type | Example | Scope |
|---|---|---|
| Resource | `service.name=orders-api` | All telemetry emitted by that service resource |
| Resource | `service.version=1.4.0` | Version of the process or service |
| Span attribute | `http.request.method=POST` | A specific HTTP operation |
| Span attribute | `checkout.result=success` | Outcome of a business step |
| Metric attribute | `checkout.result=success` | Grouping measurements over a bounded set of outcomes |

Do not place per-request data such as user ID, order ID, request ID, or session ID into the Resource. Those values do not describe the stable identity of the process and can increase cardinality when used in metrics. Put them on spans or logs when genuinely needed and after controlling sensitive data.

## 2. Role of the Two Environment Variables

### 2.1 OTEL_SERVICE_NAME

`OTEL_SERVICE_NAME` sets the value for the `service.name` Resource attribute. This is the logical service name operators want to identify in traces, metrics, and logs.

Example:

```bash
OTEL_SERVICE_NAME=orders-api
```

A few naming guidelines:

- Use a stable, consistent name across all replicas of the same service.
- Use distinct names for services with different responsibilities, such as `orders-api`, `inventory-api`, and `payment-api`.
- Do not include hostname, pod ID, request ID, or environment in `service.name` if those values vary per instance or deployment.
- Do not use the Collector's name as the application's `service.name`; the Collector has its own Resource.

If `service.name` is not configured, the SDK or instrumentation may fall back to a default like `unknown_service` or a variant containing the executable name, depending on initialization. Dashboards can then lump multiple applications under one generic name. Configure the service name explicitly and verify the actual value in the backend.

### 2.2 OTEL_RESOURCE_ATTRIBUTES

`OTEL_RESOURCE_ATTRIBUTES` takes a comma-separated list of `key=value` pairs. Each pair creates a Resource attribute. Example:

```bash
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

Combined with `OTEL_SERVICE_NAME`:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging
```

The expected result is a Resource with `service.name=orders-api`, `service.namespace=commerce`, `service.version=1.4.0`, and `deployment.environment.name=staging`.

Comma is the pair separator, so keep values simple without unencoded commas. Do not put arbitrary whitespace around `=` or commas. For values containing special characters, follow OpenTelemetry's percent-encoding rules for environment variable format rather than writing custom string splitting in application code.

### 2.3 Precedence Between the Two Variables

If `service.name` appears in `OTEL_RESOURCE_ATTRIBUTES` while `OTEL_SERVICE_NAME` is also set, `OTEL_SERVICE_NAME` takes higher precedence and determines the value of `service.name`.

Example:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.name=legacy-orders,service.namespace=commerce
```

In this configuration, the effective service name is `orders-api`; `service.namespace=commerce` is still retained. Even with this precedence rule, the clearest configuration is to set `service.name` in `OTEL_SERVICE_NAME` and use `OTEL_RESOURCE_ATTRIBUTES` for the remaining Resource attributes. Avoid declaring the same attribute in multiple places without a specific compatibility reason.

## 3. Designing Resource Attributes for Java/Spring Boot

A good Resource identifies the logical service, version, environment, and instance without mixing data that has different lifecycles.

| Attribute | Example | How to Choose |
|---|---|---|
| `service.name` | `orders-api` | Stable logical name of the service |
| `service.namespace` | `commerce` | Service group or business domain |
| `service.version` | `1.4.0` | Deployed application version |
| `deployment.environment.name` | `production` | Deployment environment name |
| `service.instance.id` | UUID or Pod UID | Unique value per instance |
| `host.name` | `node-17` | Host running the process, if needed and reliably detected |
| `k8s.namespace.name` | `commerce-prod` | Kubernetes namespace |
| `k8s.pod.name` | `orders-api-7c9...` | Specific pod, if a Kubernetes resource detector is present |

Not every application needs to declare all of these attributes. Add an attribute only when it helps classify, diagnose, or govern data. Some environment attributes may be supplied by resource detectors; check to avoid duplicate declarations or unintended overrides.

### 3.1 Choosing service.name

The service name must reflect the logical deployment unit managed by the operations team. If `orders-api` has multiple replicas, all replicas should share this name. When a request flows through `orders-api`, `inventory-api`, and `payment-api`, the trace will contain spans from different service resources linked under the same Trace ID via context propagation.

Do not name the service per instance, such as `orders-api-pod-1`, `orders-api-pod-2`. That causes the backend to treat each replica as a separate service and makes aggregate service-wide charts hard to use. Use `service.instance.id` or Kubernetes attributes to distinguish instances.

### 3.2 Choosing service.version

`service.version` should reflect the running software version, such as a release version, build version, or normalized image tag. Do not change it on every restart if the code and artifact have not changed. During parallel version rollouts, the Resource lets you compare errors and latency by version.

### 3.3 Choosing deployment.environment.name

Use stable environment names such as `development`, `test`, `staging`, and `production`. Names must be consistent across services so dashboards and queries can filter by the same environment. Do not use pod names or hostnames as the environment name.

Current semantic conventions use `deployment.environment.name`. If legacy systems emit `deployment.environment`, treat it as an older/deprecated convention and plan a coordinated migration across instrumentation, Collector, backend, and dashboards. Do not emit both attributes with conflicting meanings.

### 3.4 Choosing service.instance.id

`service.instance.id` distinguishes instances of the same service. The value must be unique across instances of the service and stable over the instance lifecycle. In Kubernetes, Pod UID is usually a better source than Pod name because a pod name can be reused after a pod is deleted. In standalone applications, you can generate a UUID once at process startup and keep it constant throughout that process's lifetime.

Never generate a new value per request. Likewise, avoid sharing one fixed value across all replicas.

## 4. Setting Environment Variables When Running Java

Environment variables must exist in the Java process environment before the SDK or Java agent initializes. Exporting a variable in one terminal does not automatically update already-running processes.

### 4.1 Linux or macOS

```bash
export OTEL_SERVICE_NAME="orders-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"

java -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar app.jar
```

The Java agent reads environment configuration on initialization. If using SDK autoconfigure inside the application, these variables are also read during autoconfiguration.

### 4.2 Windows PowerShell

```powershell
$env:OTEL_SERVICE_NAME = "orders-api"
$env:OTEL_RESOURCE_ATTRIBUTES = "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"

java -javaagent:C:\otel\opentelemetry-javaagent.jar -jar app.jar
```

The `$env:` syntax sets variables only for the current PowerShell session and child processes started from it. If running via an IDE or Windows Service, configure variables in the respective run configuration or service settings.

### 4.3 Docker Compose

You can declare the Resource directly in the container environment:

```yaml
services:
  orders-api:
    image: example/orders-api:1.4.0
    environment:
      OTEL_SERVICE_NAME: orders-api
      OTEL_RESOURCE_ATTRIBUTES: "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=staging"
    ports:
      - "8080:8080"
```

Keep the list on a single line to avoid unintended spaces around `key=value` pairs.

If using the Java agent in the image, make sure the agent file exists and the launch command actually loads the agent. Setting these two environment variables alone does not produce telemetry if the application has no SDK or instrumentation.

### 4.4 Kubernetes Deployment

The example below sets the service name and deployment attributes in the Pod template. Pod UID is obtained from the Downward API as the instance identity:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: example/orders-api:1.4.0
          env:
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: OTEL_SERVICE_NAME
              value: orders-api
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: "service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production,service.instance.id=$(POD_UID)"
```

Kubernetes supports referencing previously declared environment variables using `$(VAR_NAME)` syntax in env values. Therefore, `POD_UID` is placed before `OTEL_RESOURCE_ATTRIBUTES`. In real deployments, inspect the agent/SDK config and output Resource to confirm the Pod UID was substituted properly.

Do not put the Pod name into `service.name`. If you need to filter by Kubernetes namespace, pod, or node, use a resource detector or declare the corresponding Kubernetes attributes rather than stuffing all instance details into the service name.

## 5. Two Ways Environment Variables Are Applied in Java

The key point is that environment variables are read by whatever component initializes the SDK. The Java agent and SDK autoconfigure generally read this configuration; a manually built SDK using plain builders does not automatically parse all environment variables.

### 5.1 Java Agent

When running with the OpenTelemetry Java agent, the agent initializes the SDK and instrumentation. `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` are part of the agent's runtime configuration.

```bash
export OTEL_SERVICE_NAME="orders-api"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector:4317"

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

The agent uses service identity to attach the Resource to telemetry emitted by agent-managed instrumentations. If application code uses the global OpenTelemetry API, manual telemetry can also flow into the same SDK and share the same Resource configuration.

Do not create a separate `OpenTelemetrySdk` inside the application just to re-read these variables when the agent already owns the SDK. Doing so can route automatic and manual telemetry into two separate pipelines.

### 5.2 SDK Autoconfigure

If you do not use the Java agent but want the SDK to read configuration from the environment, you can use OpenTelemetry SDK autoconfigure. Initialization example:

This component is provided by the `opentelemetry-sdk-extension-autoconfigure` artifact; manage its version with the OpenTelemetry BOM alongside the API, SDK, and exporters.

```java
import io.opentelemetry.sdk.autoconfigure.AutoConfiguredOpenTelemetrySdk;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk sdk =
    AutoConfiguredOpenTelemetrySdk.initialize()
        .getOpenTelemetrySdk();
```

SDK autoconfigure reads configuration properties such as service name, resource attributes, exporters, samplers, and propagators as supported by the library version. As a result, the two environment variables can be used without writing custom string parsing in application code.

When using autoconfigure, manage the SDK lifecycle and shut it down when the application stops. In Spring Boot, you can register this instance as a bean and configure a destroy method to shut down cleanly. Avoid calling `initialize()` multiple times in the same process.

### 5.3 Plain SDK Builders and Programmatic Resource

If the application wires providers manually via `OpenTelemetrySdk.builder()`, environment variables are not read automatically just because they exist in the process environment. You must construct the Resource explicitly and attach it to each provider, or switch to SDK autoconfigure.

Example of creating a Resource via the API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

Then attach the same Resource to the providers:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(serviceResource)
    .addSpanProcessor(spanProcessor)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(serviceResource)
    .registerMetricReader(metricReader)
    .build();
```

If you have a `LoggerProvider`, attach the same Resource to that provider as well. This ensures traces, metrics, and logs share the same service identity. When configuring Resource in code, read values from application configuration or the deployment environment from a controlled source; avoid hard-coding production values in code shared across environments.

### 5.4 Avoiding Mixed Configuration Sources

An application can receive configuration from the environment, config files, system properties, and Java code. If multiple sources declare `service.name` or other attributes, understand the precedence rules of the autoconfigure component in use. Do not assume the merge order of plain SDK builders matches the Java agent or autoconfigure.

Practical rules:

- Choose one primary owner for service identity.
- Set `OTEL_SERVICE_NAME` in the deployment environment.
- Use `OTEL_RESOURCE_ATTRIBUTES` for additional Resource attributes.
- If using plain SDK builders, create the Resource explicitly and attach it to each provider.
- Avoid setting the same attribute in multiple config layers unless you have a specific override goal.
- Verify the effective Resource after the application starts.

## 6. Resource Detectors and Runtime Attributes

Besides the two environment variables, the SDK or Java agent can use resource detectors to gather runtime metadata. For example, they can detect process, host, container, or Kubernetes metadata depending on the instrumentation and enabled detectors.

Resource detectors enrich environment info without requiring application code to read each variable manually. However, not every detector is enabled by default or available in every distribution. Check the documentation of your Java agent/autoconfigure version and verify the actual Resource.

Guidelines when combining detectors with environment attributes:

- Use `OTEL_SERVICE_NAME` to establish a clear service name.
- Use `OTEL_RESOURCE_ATTRIBUTES` for namespace, version, environment, and instance ID if supplied by deployment.
- Use detectors for host/container/Kubernetes metadata when needed and supported.
- Avoid producing two conflicting values for the same attribute.
- Do not put secrets, credentials, or tokens into the Resource.

The Resource is metadata carried with telemetry and may be stored, indexed, or displayed in the backend. Therefore, include only values safe to share across the observability system.

## 7. Verifying the Resource After Initialization

Do not just verify whether the environment variables are declared. Verify the final values actually emitted by the SDK.

You can check a test span and inspect the Resource on `SpanData` in a unit test:

```java
SpanData spanData = exporter.getFinishedSpanItems().get(0);

String serviceName = spanData.getResource()
    .getAttribute(AttributeKey.stringKey("service.name"));

assertThat(serviceName).isEqualTo("orders-api");
```

In a live environment, verify by:

1. Sending a test request so the application creates a span.
2. Viewing the span in the backend or trace explorer.
3. Checking that Resource attributes have the correct `service.name`, `service.namespace`, `service.version`, and environment.
4. Checking that replicas share the same service name but have distinct instance IDs.
5. Checking that metrics and logs share the same service identity as traces.

When using a Collector, you can temporarily use a debug exporter in development to observe the Resource after receivers/processors. In production, avoid printing full telemetry containing sensitive data to logs; enable only appropriate, time-bounded diagnostics.

## 8. Diagnosing Configuration Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Backend shows `unknown_service` | Missing `OTEL_SERVICE_NAME` or config not read by the SDK initializer | Check process environment and running SDK/agent type |
| Service name differs from expected value | `OTEL_SERVICE_NAME` overrides `service.name` in resource attributes, or another config source exists | Check precedence and output Resource |
| Missing namespace/version/environment | Syntax error in `OTEL_RESOURCE_ATTRIBUTES` or variable not passed into container | Check `key=value` list and process environment |
| Every replica appears as a separate service | Pod/hostname placed in `service.name` | Use one shared service name and distinguish replicas with `service.instance.id` |
| Cannot distinguish replicas | `service.instance.id` left empty or shared | Use a unique ID per instance lifecycle |
| Traces and metrics have different Resources | Providers configured with different Resources | Share the same Resource across providers |
| Env vars set but Resource unchanged | Plain SDK builder does not automatically read environment | Use autoconfigure or create Resource explicitly and attach to providers |
| Duplicate or inconsistent attributes | Environment, detector, and code set the same key | Choose one owning source and check merge order |

Commands to inspect the process environment can aid diagnosis:

Linux/macOS:

```bash
printenv OTEL_SERVICE_NAME
printenv OTEL_RESOURCE_ATTRIBUTES
```

PowerShell:

```powershell
$env:OTEL_SERVICE_NAME
$env:OTEL_RESOURCE_ATTRIBUTES
```

These commands confirm values only in the current shell environment. If the application is launched by an IDE, container runtime, Kubernetes, or a service manager, check the environment configuration where the process is actually created.

## 9. Configuration Workflow for a Spring Boot Service

When onboarding a service into observability, follow this sequence:

1. **Set service identity.** Choose a stable `service.name` independent of replicas.
2. **Define deployment metadata.** Choose `service.namespace`, `service.version`, `deployment.environment.name`, and `service.instance.id` as needed.
3. **Choose initialization mechanism.** Use Java agent, SDK autoconfigure, or plain SDK builders; clearly establish SDK ownership.
4. **Pass configuration in the right environment.** Set variables in the shell, IDE, container, or Pod template where the Java process starts.
5. **Verify precedence.** Ensure `OTEL_SERVICE_NAME` is the primary source for `service.name`; avoid duplicate declarations unless overriding intentionally.
6. **Verify actual Resource.** Inspect spans, metrics, and log records to confirm attributes are applied.
7. **Compare across replicas.** Instances of the same service share `service.name` while having distinct `service.instance.id` values.
8. **Maintain consistency.** Align service names, namespaces, versions, and environments across services so cross-system queries remain clear.

When the Resource is well-designed, operators can filter telemetry by service, environment, version, and instance without guessing the origin. `OTEL_SERVICE_NAME` provides the logical service identity; `OTEL_RESOURCE_ATTRIBUTES` adds deployment metadata. Both must be applied by the right SDK initialization mechanism and verified in output data so traces, metrics, and logs in Java/Spring Boot share unified context.
