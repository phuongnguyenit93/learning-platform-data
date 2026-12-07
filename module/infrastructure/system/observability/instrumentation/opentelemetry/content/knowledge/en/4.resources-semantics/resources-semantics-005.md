# Process, Host, Container, and Kubernetes Attributes

OpenTelemetry attaches a **Resource** to every trace, metric, and log record to describe the entity generating the telemetry. In Java/Spring Boot applications, a Resource can identify the service, Java process, host machine, container, and Kubernetes workload running the application. These attributes help operations teams answer questions such as: which service instance handled the failing request, which pod does that instance run in, which node hosts that pod, and which application version emitted the data.

For telemetry to be filtered and correlated consistently, it is important to select the right resource attributes, follow semantic conventions, and understand the source providing each value. A Resource describes an entity that is relatively stable over its lifecycle; information that changes per request usually belongs to span attributes or log attributes.

## 1. Resource in the OpenTelemetry Data Model

A Resource is a collection of attributes describing the telemetry source. The SDK attaches the Resource to data emitted from an entity, such as a running service process. Consequently, multiple spans, metric data points, and log records can share identifying metadata.

For example, an instance of the ordering service might have a Resource like this:

~~~text
service.name = "orders-service"
service.version = "2.4.1"
deployment.environment.name = "production"
process.pid = 184
process.runtime.name = "OpenJDK Runtime Environment"
host.name = "worker-node-07"
container.id = "8f2c..."
k8s.namespace.name = "commerce"
k8s.pod.name = "orders-service-7c8d9f6b5f-k2m8q"
~~~

When the backend displays an error span, these attributes identify which service, version, and workload produced the span. A Resource is typically created or detected when the SDK initializes; its values represent the telemetry source for the scope of that resource's lifecycle.

### 1.1. Distinguishing Resource, Span Attributes, and Instrumentation Scope

These three concepts complement one another while serving distinct roles:

| Component | Description | Example |
|---|---|---|
| Resource attributes | Identifies the entity emitting telemetry | service name, process PID, pod UID |
| Span attributes | Describes a specific operation | HTTP method, route, order type, database operation |
| Instrumentation scope | Identifies the instrumentation library or component creating telemetry | instrumentation library name and version |

For example, all spans created by the `orders-service` process can share a Resource with `service.name` set to `orders-service`. Each span still has its own route, status code, or business category. The HTTP instrumentation library creating the span has its own scope, separate from the service's Resource.

Do not put request ID, user ID, order ID, or full URLs into the Resource. Those values change continuously and are scoped per request. Placing them in the Resource distorts resource identity and can cause cardinality to spike.

## 2. Semantic Conventions for Resource Attributes

Semantic conventions are OpenTelemetry's standard specifications for attribute names, data types, and meanings. When services share the same conventions, backends and analysis tools can group data using consistent concepts rather than guessing per-application custom field names.

Common groups of resource attributes:

| Group | Representative Attributes | Meaning |
|---|---|---|
| Service | `service.name`, `service.namespace`, `service.version`, `service.instance.id` | Identifies the service, service group, version, and instance |
| Deployment | `deployment.environment.name` | Deployment environment such as staging or production |
| Process | `process.pid`, `process.executable.name`, `process.runtime.name`, `process.runtime.version` | Identifies the process and runtime |
| Host | `host.name`, `host.id`, `host.arch`, `host.type` | Identifies the host machine or host environment |
| Container | `container.id`, `container.name`, `container.image.name`, `container.image.tag` | Identifies the container and image |
| Kubernetes | `k8s.cluster.name`, `k8s.namespace.name`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.node.name`, `k8s.deployment.name` | Identifies the Kubernetes cluster and workload |

Semantic convention names and maturity status are managed by version. When upgrading the Java agent, SDK, or Collector, teams should check which convention version is being emitted, especially when an attribute transitions from development to stable or is replaced. Avoid creating custom names that collide with standard attributes while carrying different meanings.

## 3. Java Process Attributes

Process attributes describe the operating system process running the application. For Spring Boot, that process is typically the JVM hosting the application and its libraries.

Useful attributes include:

- `process.pid`: OS process ID.
- `process.executable.name`: name of the executable used to launch the process.
- `process.executable.path`: executable path if detectable.
- `process.command` or `process.command_line`: launch command or command line per convention and detection support.
- `process.runtime.name`: runtime name, e.g., `OpenJDK Runtime Environment`.
- `process.runtime.version`: runtime version.
- `process.runtime.description`: runtime description if available.

Process attributes help compare telemetry across processes, spot instances running an older runtime, or identify a PID generating errors. A PID is meaningful only within the scope of a host and while the process exists; PIDs can be reused after a process terminates. Do not use PID as a long-term unique identifier for a service instance.

A command line can contain configuration arguments, file paths, or sensitive information. Do not enable command-line collection indiscriminately if the application passes secrets via CLI arguments. Prefer secret managers and protected environment variables, and filter data before exporting.

## 4. Host Attributes

Host attributes describe the machine or OS environment where the process runs. Common attributes:

- `host.name`: host name.
- `host.id`: host identifier if provided by the environment.
- `host.type`: machine type or host environment.
- `host.arch`: CPU architecture.
- Additional CPU attributes may describe family, model, or stepping if supported by the detector.

Host identity is useful when a service has multiple replicas across several nodes. When investigating localized latency or errors, teams can compare instances on the same host against instances on other hosts.

In virtualized and containerized environments, understand which machine layer the host detector observes. The hostname seen by a process inside a container may differ from the Kubernetes node name; host attributes also do not automatically substitute for Kubernetes node attributes. Do not infer the node from the hostname without verifying platform rules.

Host identity can vary depending on machine provisioning, images, or system configuration. Use attributes with proper semantics and inspect actual values in the deployment environment.

## 5. Container Attributes

Container attributes describe the container environment where the application runs. Commonly used attributes:

- `container.id`: container identifier.
- `container.name`: container name.
- `container.image.name`: image name.
- `container.image.tag`: image tag if available.
- `container.runtime`: container runtime if detected.

These attributes help distinguish instances of the same service running from different images or runtimes. For instance, during a rollout introducing a new image into production, you can compare error rates and latency across container groups by image.

Container IDs usually change when a container is recreated. Container names may also be auto-generated by the platform. Therefore, do not treat container identity as the stable identity of the service. Combine service attributes, pod identity, and deployment metadata to establish the right scope.

Container detectors may lack access to all metadata in restricted environments. Across different container runtimes, detection of IDs and images can also vary. Verify the detector and its metadata read permissions rather than assuming all attributes are always present.

## 6. Kubernetes Attributes

Kubernetes organizes workloads by cluster, namespace, node, pod, and container. Resource attributes following semantic conventions link application telemetry with metadata managed by Kubernetes.

Representative attributes:

| Kubernetes Object | Attributes | Usage |
|---|---|---|
| Cluster | `k8s.cluster.name` | Distinguish environments or clusters |
| Namespace | `k8s.namespace.name` | Group workloads by namespace |
| Node | `k8s.node.name`, `k8s.node.uid` | Identify the node running the pod |
| Pod | `k8s.pod.name`, `k8s.pod.uid` | Identify a specific pod |
| Deployment | `k8s.deployment.name` | Group replicas managed by a Deployment |
| ReplicaSet | `k8s.replicaset.name` | Track pod group created by a ReplicaSet |
| StatefulSet | `k8s.statefulset.name` | Identify stateful workloads |
| DaemonSet | `k8s.daemonset.name` | Identify node-level workloads |
| Container | `k8s.container.name` | Distinguish containers inside a pod |

Pod names can change after a rollout or when a pod is recreated. The pod UID identifies one specific pod incarnation. Deployment name is typically more stable across rollouts and useful for aggregating by workload. Node name helps determine where the pod was scheduled, but it is not a service identifier.

### 6.1. Sources of Kubernetes Metadata

There are two common ways to attach Kubernetes metadata to telemetry:

1. **From the application or agent:** the application receives metadata via the Kubernetes Downward API or an appropriate detector, then maps the values into resource attributes.
2. **From the OpenTelemetry Collector:** the Kubernetes attributes processor looks up pod metadata and enriches attributes onto telemetry upon receipt.

The second approach centralizes enrichment logic at the Collector, reducing how much applications need to know about Kubernetes structure. However, the Collector needs permission to read Kubernetes metadata and must reliably associate telemetry with the right pod.

### 6.2. Enriching Resources with the Kubernetes Attributes Processor

Example Collector pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.node.name
        - k8s.deployment.name
        - k8s.container.name
    pod_association:
      - sources:
          - from: resource_attribute
            name: k8s.pod.uid
      - sources:
          - from: connection

  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [k8sattributes, batch]
      exporters: [debug]
~~~

This configuration shows how the processor looks up a pod by a UID already present in the Resource; if no UID is present, the connection source can be used as a fallback association method. The processor must be included in the running Collector distribution, and the ServiceAccount must have read permissions for the required Kubernetes objects. Exact permissions depend on the extracted metadata and component version.

Connection-based association is reliable only when the Collector observes the source address corresponding to the pod sending telemetry. If telemetry passes through a proxy, gateway, or load balancer, the connection address may be an intermediate address. In a gateway architecture, include the pod UID in the Resource before sending to the gateway or configure an appropriate association mechanism. Avoid attaching the wrong pod's metadata to telemetry.

The processor can enrich data only when it finds a reliable link between the data and a pod. If association fails, data still reaches the backend without Kubernetes attributes.

## 7. Creating Resource Attributes in Java/Spring Boot

You can set service identity and deployment attributes using environment variables when running the Java agent:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Where:

- `OTEL_SERVICE_NAME` sets the service name.
- `service.namespace` groups services within a business domain or organization.
- `service.version` identifies the running application version.
- `deployment.environment.name` distinguishes production, staging, or development.
- Endpoint and protocol specify where to send telemetry and the transport format.

Resource attributes describe the source, so values should stay stable during the process lifecycle. When using values like environment or service version, manage them through deployment configuration so all replicas of the same release remain consistent.

### 7.1. Providing Pod Metadata via the Downward API

If the application needs the pod UID to attach to the Resource before sending telemetry, Kubernetes can inject metadata into the environment:

~~~yaml
env:
  - name: K8S_POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: K8S_POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: K8S_NAMESPACE_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: K8S_NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
~~~

The Downward API only supplies values to the container. It does not automatically turn those variables into OpenTelemetry resource attributes. The application must map them through configuration or SDK code, or the Collector must have an appropriate enrichment mechanism. Do not assume custom variable names will be collected automatically.

## 8. Resource Attributes and Cardinality

Resource attributes can be copied or used as dimensions when the backend stores metrics. An attribute with many distinct values can increase the number of time series, storage costs, and query complexity.

Examples:

| Attribute | Typical Variability | Notes |
|---|---|---|
| `service.name` | Low | Suitable for grouping metrics by service |
| `service.version` | Per release | Useful for comparing rollouts; keep concurrent version count controlled |
| `deployment.environment.name` | Low | Suitable for separating environments |
| `k8s.namespace.name` | Per namespace | Often useful for operational partitioning |
| `k8s.pod.uid` | High | Useful for instance investigation; can increase metric cardinality |
| `container.id` | High | Changes with container lifecycle |
| `process.pid` | Reusable and variable | Meaningful only within a host and point in time |

There is no single rule that every high-cardinality attribute must be deleted. For traces and logs, pod UID or container ID can be very helpful for investigation. For metrics, consider whether the backend creates a new time series for each value. You can keep full metadata for traces/logs while reducing or normalizing metric dimensions via Collector/backend policies.

Do not use request ID, session ID, email, or user ID as metric attributes. Those values have both very high cardinality and potential sensitive data.

## 9. Resource Quality and Lifecycle

A Resource is only useful when attributes come from accurate sources, use proper types, and stay consistent across instances. Principles to apply:

- **Stable service name:** all replicas of the same service should use the same `service.name`.
- **Distinct instance ID:** each running instance needs its own identifier when distinguishing replicas; never reuse one ID across concurrent processes.
- **Clear version:** set `service.version` from a managed release or image tag.
- **Standardized environment:** use a consistent value set for `deployment.environment.name`.
- **Verifiable metadata sources:** know whether an attribute comes from an SDK detector, environment variable, Downward API, or Collector processor.
- **No arbitrary overwrites:** avoid having multiple layers assign conflicting values to the same key.
- **Respect data types:** use types and semantics matching the semantic convention; do not convert PIDs or numeric values into strings arbitrarily if the convention specifies a numeric type.

When a process starts, the Resource is usually created once and attached to providers. When a pod is replaced, the new instance's Resource must reflect the new pod. Do not reuse an old Resource for a new process or container if identity has changed.

## 10. Security and Privacy of Resource Metadata

Resource attributes may be sent to multiple backends and retained long-term under storage policies. Some seemingly harmless metadata can still reveal internal topology, machine names, namespaces, file paths, or runtime details.

Controls to apply:

- Do not put secrets, tokens, passwords, or sensitive command-line arguments into the Resource.
- Limit host- or cluster-identifying attributes if data leaves a trusted boundary.
- Restrict Kubernetes RBAC for the Collector; grant only necessary metadata read permissions.
- Review labels and annotations before bulk extraction because they may contain user- or pipeline-supplied information.
- Normalize and filter data at appropriate boundaries before exporting to external backends.
- Avoid using metadata that can identify individuals or sensitive systems as metric labels.

Not every Kubernetes label or annotation belongs in telemetry. Select an allowlist based on operational requirements.

## 11. Example Error Investigation Using Resource Attributes

Suppose the backend shows `orders-service` error rates rising after a deployment. The team can use Resource attributes step by step:

1. Filter traces by `service.name` to scope to the service under investigation.
2. Group by `service.version` to see whether errors appear only in the new version or across all versions.
3. Filter by `deployment.environment.name` to exclude staging or test environment data.
4. Check `k8s.namespace.name` and `k8s.deployment.name` to confirm the workload.
5. Use `k8s.pod.name` or `k8s.pod.uid` to identify the specific replica.
6. Cross-reference `k8s.node.name`, `host.name`, and container image to spot errors concentrated on a node or image.
7. Open related spans and logs to inspect exceptions, routes, and request trace context.

If errors occur only on one pod, check which image created that pod, which node it runs on, and any configuration differences. If errors are distributed across all pods of the new version, the cause likely lies in the release rather than an individual node.

This example works only if Resource attributes are properly attached and retained by the backend. Missing, incorrect, or overwritten attributes can lead to wrong conclusions about fault scope.

## 12. Resource Attributes Implementation Checklist

- [ ] Each service has a stable, centrally managed `service.name`.
- [ ] `service.version` and `deployment.environment.name` accurately reflect the release and environment.
- [ ] Process attributes accurately identify the Java process and runtime.
- [ ] Host attributes reflect the host observed by the detector.
- [ ] Container attributes reflect the container and image.
- [ ] Kubernetes attributes correlate with the right pod, namespace, node, and workload.
- [ ] Resource attributes are clearly separated from span/log attributes and instrumentation scope.
- [ ] Cardinality has been evaluated before adding metadata to metrics.
- [ ] Command lines, labels, annotations, and sensitive metadata are filtered appropriately.
- [ ] Semantic convention and detector versions are controlled.
- [ ] The Collector has least-privilege Kubernetes permissions and is monitored.

## 13. Conclusion

Resource attributes establish a shared context for traces, metrics, and logs by describing the service, process, host, container, and Kubernetes workload producing telemetry. Semantic conventions keep attribute names and meanings consistent across components, supporting filtering, grouping, and correlation.

In Java/Spring Boot applications, service identity and deployment metadata can be configured at startup; process and host metadata can come from resource detectors; Kubernetes metadata can be enriched via the Downward API or the Collector Kubernetes attributes processor. Telemetry quality depends on mapping accurate sources, managing identity lifecycles, controlling cardinality, and protecting metadata before export.
