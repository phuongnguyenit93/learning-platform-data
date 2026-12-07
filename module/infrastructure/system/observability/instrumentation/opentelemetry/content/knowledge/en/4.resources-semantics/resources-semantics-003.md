# Identifying Services with service.name and service.namespace

When multiple Java/Spring Boot applications send telemetry to an OpenTelemetry Collector, the backend needs to know which service created each span, metric, and log. If every application uses a default name or inconsistent names, operators cannot easily distinguish the order service from the inventory service, compare replicas, or filter data by system group.

OpenTelemetry describes the telemetry source using a **Resource**. Within a Resource, two essential attributes for identifying a service are `service.name` and `service.namespace`. `service.name` specifies the logical name of the service; `service.namespace` groups related services or distinguishes services with the same name across different scopes. When configured consistently, these two attributes allow the backend to group telemetry by the right service across traces, metrics, and logs.

## Resources Describe the Telemetry Source

A Resource is a collection of attributes describing the entity that generates telemetry. For a running Java application, the Resource typically includes information about the service, version, environment, and instance. Resource attributes are attached to data produced by a provider, allowing many spans or metrics to share identifying metadata without repeating it on every operation.

For example, a request passing through `order-service` might create several spans: receiving the HTTP request, validating the order, calling the inventory service, and writing data to the database. All spans produced by the same service should carry the same Resource identifying `order-service`. Order count metrics and related logs should also identify the same service so operators can pivot across signals.

```mermaid
flowchart TD
    A[Resource of order-service] --> B[Traces]
    A --> C[Metrics]
    A --> D[Logs]
    B --> E[Observability backend]
    C --> E
    D --> E
```

A Resource differs from span attributes. A Resource answers **which entity created the data**; span attributes describe **the specific operation taking place**. For instance, `service.name=order-service` belongs to the Resource, whereas `http.request.method=POST` or `order.item_count=3` describes a specific request or operation.

## service.name: Stable Logical Service Name

`service.name` is the name identifying the service generating telemetry. This name should describe a logical service and remain constant across instances running the same service. For example, all replicas of the order-processing application use `service.name=order-service`, even though they run on different machines, containers, or pods.

A good name has these characteristics:

- **Stable:** does not change per deployment, per container, or per request.
- **Meaningful:** reflects the service's responsibility, such as `order-service`, `inventory-service`, or `payment-service`.
- **Consistent:** the same service uses the same spelling across all environments and replicas.
- **Distinguishable:** avoid generic names like `java-app`, `spring-boot`, or `backend` when the system has multiple services.

Do not put frequently changing information into `service.name`. Values such as release version, pod name, hostname, deployment region, or environment should be represented by separate Resource attributes. For example, use `service.name=order-service` together with `service.version=2.4.0` and `deployment.environment.name=production`, rather than creating `service.name=order-service-v2-production-pod-17`.

If `service.name` is not configured, the SDK may fall back to a default such as `unknown_service` (some SDKs append the executable name). That default helps spot missing configuration, but it is inadequate for analyzing and operating multiple services. Therefore, set an explicit name in deployment environments.

## service.namespace: Grouping Related Services

`service.namespace` is the namespace for the service name. It provides a scope to group services and enables large systems to have services with identical names belonging to different teams or domains. Within a namespace, `service.name` should be consistent and distinct across logical services.

For example, an e-commerce platform might use namespace `commerce` for order, inventory, and payment services:

| service.namespace | service.name | Meaning |
| --- | --- | --- |
| `commerce` | `order-service` | Order processing |
| `commerce` | `inventory-service` | Inventory management |
| `commerce` | `payment-service` | Payment processing |
| `identity` | `user-service` | User account management |
| `analytics` | `order-service` | An independent order analytics service |

In this example, `commerce` and `analytics` can both have a service named `order-service`, but they belong to two different scopes. The namespace helps the backend and naming conventions distinguish those services.

`service.namespace` is optional. If an organization has only one group of services or service names are already globally unique, setting a namespace may not be necessary. When used, choose a meaningful and stable value such as a business domain or product group. Do not use namespace as an arbitrary string that changes per deployment team.

## Distinguishing service.namespace from Environment and Kubernetes Namespace

Several concepts have similar names but describe different aspects:

| Attribute | Question Answered | Example |
| --- | --- | --- |
| `service.namespace` | Which group or logical scope does the service belong to? | `commerce` |
| `service.name` | What is the logical name of the service? | `order-service` |
| `service.version` | Which version of the service is emitting telemetry? | `2.4.0` |
| `service.instance.id` | Which specific instance generated the data? | `orders-pod-7f8c9` |
| `deployment.environment.name` | Which environment is the service running in? | `production` |
| `k8s.namespace.name` | Which Kubernetes namespace is the workload running in? | `commerce-prod` |

`service.namespace` is not synonymous with a Kubernetes namespace. One logical namespace can contain services deployed across multiple Kubernetes namespaces, and one Kubernetes namespace can host multiple services belonging to different `service.namespace` values. If Kubernetes details help incident investigation, keep them in the corresponding Kubernetes attributes rather than replacing the logical service identifier.

Similarly, the deployment environment should not be concatenated into `service.name`. `order-service` in `staging` and `production` is still the same logical service, differing only in `deployment.environment.name`. Separating them allows queries to select the same service across environments or compare environments against each other.

## service.instance.id: Distinguishing Individual Instances

A service often runs multiple replicas. `service.name` and `service.namespace` identify the logical service; `service.instance.id` distinguishes each specific instance of that service. Each active instance should have a distinct ID value within the service's scope.

For example, three replicas of `commerce/order-service` might have the following Resources:

| service.namespace | service.name | service.instance.id |
| --- | --- | --- |
| `commerce` | `order-service` | `orders-pod-7f8c9` |
| `commerce` | `order-service` | `orders-pod-a31d2` |
| `commerce` | `order-service` | `orders-pod-b90e4` |

Do not name individual replicas `order-service-1` and `order-service-2` in `service.name`; doing so causes the backend to treat them as separate logical services. When instance-level investigation is needed, use `service.instance.id` and appropriate infrastructure attributes.

The `service.instance.id` value must be unique during any period in which instances can be observed concurrently. In Kubernetes, you can use a pod identifier or an ID generated at instance startup, depending on deployment design. Avoid using the same fixed value for all replicas. At the same time, do not use this ID as a metric label if it creates unnecessary cardinality in the metrics backend.

## Naming Resources for Java/Spring Boot

When using the OpenTelemetry Java agent, Resource attributes can be configured using environment variables. Example:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production,service.instance.id=orders-pod-7f8c9
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar app.jar
```

`OTEL_SERVICE_NAME` sets `service.name`. `OTEL_RESOURCE_ATTRIBUTES` accepts a comma-separated list of Resource attributes in `key=value` format; in this example, it sets the namespace, version, environment, and instance ID. Endpoint and protocol configure the OTLP export destination to the Collector. The example uses gRPC on port `4317`; if using OTLP/HTTP, configure the protocol and endpoint matching the HTTP port, typically `4318`.

Corresponding system properties can be used when application packaging favors JVM arguments:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.resource.attributes=service.namespace=commerce,service.version=2.4.0,deployment.environment.name=production \
  -jar app.jar
```

Choose one primary configuration source for `service.name` to avoid confusion when multiple configuration layers set the attribute. If `OTEL_SERVICE_NAME` is set, it takes precedence for `service.name` over a value of the same name in `OTEL_RESOURCE_ATTRIBUTES`. Verify the effective configuration of the agent or SDK in use, especially when Resources are also populated automatically from the runtime environment.

With Spring Boot integration or SDK autoconfiguration, the principle remains the same: configure the Resource at the SDK/provider level during application initialization. Do not create a new Resource per request and do not attach `service.name` manually to every span. If the application uses the Java agent to manage the SDK, avoid initializing a second independent SDK just to rename the service.

## Example Resource Structure in a Multi-Service System

Suppose an e-commerce system consists of three Java/Spring Boot applications:

```text
commerce
  ├── order-service
  ├── inventory-service
  └── payment-service
```

Each application configures its own Resource:

```text
order-service:
  service.namespace = commerce
  service.name = order-service
  service.version = 2.4.0
  deployment.environment.name = production

inventory-service:
  service.namespace = commerce
  service.name = inventory-service
  service.version = 1.8.2
  deployment.environment.name = production

payment-service:
  service.namespace = commerce
  service.name = payment-service
  service.version = 3.1.0
  deployment.environment.name = production
```

When `order-service` calls `inventory-service`, trace context is propagated over HTTP. Spans created by the two processes can belong to the same trace, while each span's Resource still reflects the service that actually created that span. This is why a single shared `service.name` like `commerce-backend` should not be used for all applications: the backend would lose the ability to identify which component caused latency or errors.

## Naming Rules and Lifecycle Management

When designing Resource conventions for an organization, standardize on the following rules:

1. **One name per logical service:** all replicas of the same service share `service.name`.
2. **Intentional namespaces:** use `service.namespace` to group services by business domain or organizational scope when needed.
3. **Separate changing attributes:** version, environment, instance, and infrastructure details live in separate attributes.
4. **Configure at telemetry initialization:** establish the Resource for the SDK/agent before generating data; avoid changing identity per request.
5. **Align across signals:** traces, metrics, and logs from the same process should use the same Resource conventions.
6. **Keep dynamic or sensitive data out of identity:** never use user IDs, order IDs, tokens, or request data as a service name.
7. **Version-control naming changes:** if changing naming or namespace conventions, update dashboards, alerts, queries, and operational runbooks that depend on those attributes.

A stable service name enables historical data to be queried across many deployments. When splitting one service into two logical services, decide when to change `service.name` and update related queries. When only upgrading software versions or scaling replicas, keep the logical name unchanged and update the version or instance attribute accordingly.

## Verifying That Resources Are Configured Correctly

After configuring the Java agent or Spring Boot SDK, send a representative request and inspect telemetry at the Collector or backend:

- Is `service.name` the proper logical service name rather than a generic name or pod name?
- Do all replicas of the same service share `service.name` and `service.namespace`?
- Do distinct logical services have distinct names within the chosen namespace?
- Does `service.instance.id` distinguish instances when investigation is needed?
- Are `service.version` and `deployment.environment.name` separated from the service name?
- Is the Resource consistent across traces, metrics, and logs?
- Are infrastructure attributes like `k8s.namespace.name` kept with their own distinct meanings?

If the backend displays `unknown_service`, check environment variables, JVM arguments, SDK configuration, and initialization order. If every replica appears as a separate service, check whether hostname, pod name, or instance ID was mistakenly placed into `service.name`. If multiple services are merged into one, check whether they share an overly generic name.

## Connecting Service Identity to Observability

`service.name` and `service.namespace` form the foundation for organizing telemetry in a multi-service system. When each Java/Spring Boot application sets its Resource properly, operators can filter traces by service, aggregate metrics by system group, and find logs belonging to the right process. `service.instance.id`, `service.version`, and `deployment.environment.name` add observability dimensions for individual instances, releases, and deployment environments.

When rolling out OpenTelemetry, agree on naming conventions before scaling instrumentation. Configure the Resource at the SDK or Java agent level, keep `service.name` stable across replicas, use `service.namespace` to group services where helpful, and keep environment/infrastructure attributes separate. As a result, traces, metrics, and logs can be correlated and analyzed under a unified service model across the entire system.
