# Enriching Host, Service, and Kubernetes Metadata

OpenTelemetry Collector can enrich telemetry with Resource attributes before sending it to backends. Metadata such as hostname, operating system, cloud region, service identity, Kubernetes namespace, pod, node, and deployment help operators group data by origin and identify workloads causing errors or latency. Enrichment must rely on trustworthy data sources and be applied consistently across traces, metrics, and logs.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications typically send telemetry over OTLP to the Collector. This lesson covers how to use the `resourcedetection`, `resource`, and `k8sattributes` processors; distinguish Resource attributes from individual record attributes; choose pod association suited to agent/gateway topologies; configure RBAC and metadata allowlists; and control processor order, cardinality, and sensitive data.

## 1. What Questions Does Resource Metadata Help Answer?

Resource describes the entity emitting telemetry. When a backend receives a trace, metric, or log record, Resource tells it which service, process, host, or workload the data came from.

For example, a request is handled by pod `checkout-api-7f9c8` on node `worker-03` in namespace `commerce`. Resource can contain:

| Attribute | Example value | Meaning |
|---|---|---|
| `service.name` | `checkout-api` | Logical name of the service |
| `service.namespace` | `commerce` | Group or domain containing the service |
| `service.version` | `2.8.0` | Application version |
| `deployment.environment.name` | `production` | Deployment environment |
| `host.name` | `worker-03` | Host or node emitting telemetry |
| `host.id` | `node-uid-...` | Host identifier if provided by a detector |
| `k8s.namespace.name` | `commerce` | Kubernetes namespace |
| `k8s.pod.name` | `checkout-api-7f9c8` | Pod name |
| `k8s.pod.uid` | `...` | Unique UID of the pod |
| `k8s.deployment.name` | `checkout-api` | Deployment owning the workload |
| `k8s.node.name` | `worker-03` | Node running the pod |

Resource attributes are attached at the telemetry-source level. They are suitable for information that remains stable over the lifecycle of a process or workload. Values such as `http.route`, `http.request.method`, `error.type`, or `order.status` typically describe a specific span/log/measurement and should reside in record attributes per the corresponding semantic conventions.

## 2. Distinguishing Resource Attributes and Record Attributes

The Collector has multiple processors that can manipulate metadata, but their data scopes differ:

| Metadata type | Scope | Examples |
|---|---|---|
| Resource attributes | Service, process, host, pod, or instance | `service.name`, `host.name`, `k8s.pod.uid` |
| Span attributes | One span | `http.route`, `db.system`, `checkout.channel` |
| Log record attributes | One log event | `log.level`, `error.type`, `order.status` |
| Metric datapoint attributes | One metric series | `http.request.method`, `http.route` |

If you use the Resource processor to add `service.name`, all telemetry belonging to that Resource is identified under the same service. If you use the Attributes processor to add `service.name` onto each span or log record, data can be categorized at the wrong layer and become inconsistent with metrics.

Resource attributes should also not contain IDs that change per request or per user. Unique values increase the number of Resource groups and can make aggregation harder for backends, consuming more memory and storage cost.

## 3. Three Processors Commonly Used for Enrichment

The Collector can combine three processors with distinct responsibilities:

| Processor | Role | Example metadata |
|---|---|---|
| `resourcedetection` | Detects metadata from the runtime environment and infrastructure | host name, OS, cloud region, cloud instance |
| `resource` | Inserts, updates, deletes, or hashes Resource attributes by configuration | `service.namespace`, environment, service version |
| `k8sattributes` | Queries the Kubernetes API to attach pod/workload metadata | namespace, pod, deployment, node, selected labels |

`resourcedetection` and `k8sattributes` typically come from Collector Contrib or distributions bundling these components. The `resource` processor is present in common distributions, though you should still verify component availability and schema for your exact version.

No processor runs merely because it is declared. Processors must be referenced in `processors` under the corresponding signal pipeline in `service.pipelines`.

## 4. Detecting Host and Cloud Metadata with resourcedetection

The `resourcedetection` processor invokes detectors to infer Resource attributes from the environment. The `system` detector can provide host and OS information; the `env` detector reads Resource attributes passed via environment variables per OpenTelemetry mechanisms. Cloud detectors can supplement instance/region metadata when the environment and permissions allow.

Configuration example:

```yaml
processors:
  resourcedetection:
    detectors: [env, system]
    timeout: 2s
    override: false
```

Where:

- `detectors` specifies which metadata sources are allowed to be probed.
- `timeout` limits how long detection may wait.
- `override: false` preserves existing values if the incoming Resource already has the same key; detectors only add missing keys according to processor behavior.

When cloud metadata is needed, you can add corresponding detectors if supported by the Collector distribution and environment, such as detectors for AWS, GCP, or Azure. Detection may require metadata endpoints or platform permissions; do not assume every detector works on every network.

### 4.1. Choosing Detectors by Runtime Environment

| Environment | Detectors/sources to consider | Notes |
|---|---|---|
| Virtual or physical machine | `system` | Can add host and OS metadata |
| Container | `env`, `system`, and appropriate container detectors | Host metadata may reflect the container host rather than pod identity |
| AWS | Corresponding cloud detector | Requires permissions and access to metadata service |
| Google Cloud | GCP detector | Requires appropriate metadata environment |
| Azure | Azure detector | Requires metadata endpoint and matching configuration |
| Kubernetes | `k8sattributes` combined with Resource from app | Suitable for obtaining pod, namespace, deployment, and node metadata |

Host metadata and Kubernetes metadata answer two different questions. `host.name` can identify the physical/VM node; `k8s.pod.name` identifies the workload instance. In a cluster, keep both if operationally useful and unambiguous.

## 5. Setting Service Identity with the resource Processor

Service identity is usually configured explicitly rather than inferred from hostname or pod name. The `resource` processor can add shared metadata to all telemetry passing through a pipeline:

```yaml
processors:
  resource/service:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: service.version
        value: 2.8.0
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert
```

`upsert` inserts the key if absent or updates the current value. Use `insert` if you only want to fill in missing keys; use `update` if you only want to modify existing keys. Choose actions according to the authoritative data source.

`service.name` should generally be configured directly by the application or Java agent, for example `OTEL_SERVICE_NAME=checkout-api`. If the Collector needs to normalize service names, the Resource processor can be used, but clear rules are needed to avoid mistakenly overwriting the identities of multiple services sharing a gateway.

### 5.1. Do Not Apply a Static service.name on a Multi-Service Gateway

A Collector gateway can receive telemetry from many applications. Adding a static `service.name=checkout-api` to all data causes logs/traces/metrics from other services to be mislabeled. On a shared gateway, only add shared environment attributes such as `deployment.environment.name` when appropriate; preserve `service.name` provided by source applications or apply conditional mappings per verified source.

## 6. Adding Kubernetes Metadata with k8sattributes

The `k8sattributes` processor queries the Kubernetes API to associate telemetry with pods and workloads. It can extract metadata such as namespace, pod name/UID, deployment, node, container, and allowlisted labels/annotations.

Basic configuration example:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
        - k8s.pod.start_time
        - k8s.container.name
    pod_association:
      - sources:
          - from: connection
```

In this example, the Collector uses a ServiceAccount to access the Kubernetes API and finds the pod based on the IP address of the incoming connection to the Collector. This association method fits when the Collector receives direct connections from pods and the peer address remains the pod IP.

Extracted metadata becomes Resource attributes on telemetry. The processor requires permission to read the corresponding Kubernetes metadata and must be referenced in the pipeline.

### 6.1. Commonly Used Metadata Fields

| Attribute | Source/meaning |
|---|---|
| `k8s.namespace.name` | Namespace containing the pod |
| `k8s.pod.name` | Pod name |
| `k8s.pod.uid` | Pod UID |
| `k8s.pod.start_time` | Pod start timestamp |
| `k8s.deployment.name` | Deployment owning the workload via owner references |
| `k8s.node.name` | Node running the pod |
| `k8s.container.name` | Container in the associated pod |

Only extract metadata needed for querying and analysis. Every additional attribute increases Resource size and can increase data groups, especially when bringing labels with volatile values into telemetry.

## 7. Pod Association: How the Collector Identifies Which Pod Telemetry Belongs To

`k8sattributes` must associate incoming telemetry with a pod. Several association sources exist; choose based on topology and actually available metadata.

### 7.1. Association by Connection

```yaml
pod_association:
  - sources:
      - from: connection
```

The processor uses the peer address of the connection to the Collector to look up the pod with that IP. This fits agents running near the application, such as a node-level Collector DaemonSet agent, when connections retain the pod's source IP.

If telemetry traverses a proxy, load balancer, service mesh, or Collector gateway, the peer IP may be the proxy/gateway address rather than the original pod. Association may then fail to find a pod or attach wrong metadata. Verify the connection address the Collector actually observes.

### 7.2. Association by Explicit Resource Attribute

For gateways receiving telemetry remotely, applications can send the pod UID as a Resource attribute, and the Collector uses that UID for association:

```yaml
pod_association:
  - sources:
      - from: resource_attribute
        name: k8s.pod.uid
```

In Kubernetes, the Downward API can expose the pod UID to the container:

```yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "k8s.pod.uid=$(POD_UID)"
```

The application/Java agent must read `OTEL_RESOURCE_ATTRIBUTES` and include `k8s.pod.uid` in the Resource sent over OTLP. The Collector gateway then uses this value to look up the right pod. Only use Resource attributes provided by trusted workloads; do not allow external clients to arbitrarily declare pod UIDs to spoof Kubernetes identity.

### 7.3. Combining Multiple Association Sources

Multiple rules can be configured in priority order. Each rule is a `sources` group; the processor attempts association across the declared sources. Only add fallbacks when you clearly understand which sources are trustworthy and where data is present. Do not include an uncontrolled field in association just because its name resembles Kubernetes metadata.

## 8. Selectively Extracting Labels and Annotations

Kubernetes labels and annotations are useful for filtering by team, app, or environment, but you should not copy all metadata into Resource. Some labels may contain build hashes, branches, tenants, request-specific values, or sensitive data.

Example allowlisting one label and one annotation:

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
      labels:
        - tag_name: k8s.pod.label.app
          key: app
          from: pod
      annotations:
        - tag_name: k8s.pod.annotation.team
          key: team
          from: pod
```

`key` is the original key in the Kubernetes label/annotation; `tag_name` is the Resource attribute name created by the processor. This example only allows the `app` label and `team` annotation, without extracting every key in pod metadata.

To extract namespace labels or node metadata, declare the appropriate source per your running processor version's schema. Keep allowlists short and review each key before promoting to production.

## 9. RBAC and ServiceAccount for k8sattributes

When using `auth_type: serviceAccount`, the Collector runs in Kubernetes with a ServiceAccount and appropriate RBAC permissions. The processor needs read access to Kubernetes objects involved in association and requested metadata.

Illustrative ClusterRole example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: otel-collector-k8s-metadata
rules:
  - apiGroups: [""]
    resources: ["pods", "namespaces", "nodes"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
```

Actual Roles/ClusterRoles must be tailored to metadata extraction, namespace filtering, and processor version. Deployment names can be inferred via ReplicaSet owner references; therefore the processor may need read permission on ReplicaSets. Grant only least-privilege permissions and avoid `*` across all resources.

The ServiceAccount must be attached to the Collector pod; a ClusterRoleBinding or RoleBinding must bind the correct ServiceAccount and accessible namespace scope. If the Collector only handles a single namespace, consider scoping permissions rather than granting cluster-wide access.

### 9.1. Verifying Permissions

When metadata is not being enriched, check:

- Is the Collector pod running with the expected ServiceAccount?
- Is the ServiceAccount token mounted per cluster configuration?
- Does RBAC permit `get/list/watch` on the required resources?
- Is a namespace filter excluding the target pods?
- Do Collector logs show `forbidden` errors or Kubernetes API access errors?

Do not fix RBAC issues by granting `cluster-admin` to the Collector. Identify the missing resource and verb and grant the exact permission needed.

## 10. Processor Order in the Pipeline

Processors run in the order listed in the pipeline. When enriching metadata, ensure data needed for association is available before `k8sattributes` runs.

Example pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  resourcedetection:
    detectors: [env, system]
    timeout: 2s
    override: false

  resource/service:
    attributes:
      - key: service.namespace
        value: commerce
        action: upsert
      - key: deployment.environment.name
        value: production
        action: upsert

  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.pod.uid
        - k8s.deployment.name
        - k8s.node.name
    pod_association:
      - sources:
          - from: connection

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [resourcedetection, resource/service, k8sattributes, batch]
      exporters: [otlp/backend]
```

In this example:

1. `resourcedetection` supplements host/OS metadata from the Collector environment or incoming Resource depending on detectors.
2. `resource/service` adds logical namespace and environment.
3. `k8sattributes` associates telemetry with pods and adds Kubernetes metadata.
4. `batch` groups data prior to export.

This is an illustrative configuration; confirm `resourcedetection` and `k8sattributes` exist in the running distribution, exporter endpoint/TLS are valid, and pod association matches your topology. If using resource attribute association, ensure `k8s.pod.uid` is already present in the incoming Resource before the processor runs.

## 11. Agent, Sidecar, and Gateway Topologies

Collector placement directly affects pod identification capability:

| Topology | Typically suitable association | Notes |
|---|---|---|
| Node-level DaemonSet agent | `from: connection` | Apps send to the node-local agent; verify peer IP is the pod IP |
| Sidecar in the same pod | `from: connection` or Resource UID | Loopback/sidecar connections may make peer IP insufficient to distinguish containers; explicit UID is often clearer |
| Centralized gateway | `resource_attribute` such as `k8s.pod.uid` | Connections reaching a gateway usually no longer retain original pod source IPs |
| Gateway behind proxy/service mesh | Explicit Resource identity | Do not trust peer IP if proxies replace source addresses |

When a Collector gateway receives telemetry from multiple clusters or namespaces, establish clear cluster identity and avoid pod UID collisions across clusters. You can supplement `k8s.cluster.name` from a trusted metadata source and use cluster scoping in association design if supported by the processor/version.

## 12. Protecting Metadata and Controlling Cardinality

Metadata enrichment makes telemetry richer, but can also increase data size and exposure surface.

Prefer stable metadata with operational value:

- Service name, namespace, version, and environment.
- Host name/ID and cloud region when needed for infrastructure investigation.
- Kubernetes namespace, pod UID/name, deployment, and node.
- A few allowlisted labels such as app or team.

Be cautious with:

- Labels containing commit SHAs, build IDs, or values changing on every deploy if backends create many Resource groups.
- Tenant IDs, user IDs, request IDs, or personally identifiable information.
- Annotations containing secrets, tokens, internal configuration, or content not intended for telemetry.
- Entire label/annotation maps from namespaces, pods, or nodes.

Resource attributes can increase the number of Resource groups; metric datapoint attributes can further increase time-series cardinality. Do not place `k8s.pod.uid` or pod name into metric datapoint attributes without a clear reason; keep them on Resource and account for how the backend aggregates by Resource.

## 13. Handling Metadata Conflicts and Overwrites

Metadata can originate from multiple sources: application/Java agent, `resourcedetection`, `resource` processor, and `k8sattributes`. Define an authoritative source for each key.

Examples:

| Key | Preferred source | Notes |
|---|---|---|
| `service.name` | Application/deployment config | Gateways should not statically overwrite for all services |
| `service.version` | Release/deployment metadata | Keep synchronized with the actually running version |
| `deployment.environment.name` | Deployment environment | Do not infer from hostname when explicit config exists |
| `host.name` | System/cloud detector | Verify whether it identifies the workload host or Collector host |
| `k8s.pod.uid` | Kubernetes API association or Downward API | Use trusted values from the workload |
| `k8s.namespace.name` | Kubernetes API | Do not set statically on a multi-namespace gateway |

`resourcedetection.override` controls whether detectors overwrite existing Resource attributes. The Resource processor uses `insert`, `update`, or `upsert` actions to govern changes per key. Do not let multiple processors write conflicting values to the same key without explicit precedence rules.

## 14. Common Errors and How to Investigate

| Symptom | Possible cause | Remediation |
|---|---|---|
| Missing `host.name` | System detector not running or restricted by environment | Check detectors, timeout, and Collector logs |
| Host metadata shows Collector node instead of app node | Using gateway `resourcedetection` describing the Collector's host | Collect metadata at node-local agents or send Resource from the app |
| Missing Kubernetes attributes | Missing RBAC, inactive processor, or failed pod association | Check ServiceAccount, pipeline references, and association source |
| Wrong pod metadata attached | Using connection association behind proxy/NAT | Use explicit pod UID or fix topology |
| Missing deployment name | Processor cannot read owner references/ReplicaSets | Check RBAC and metadata extraction |
| Label does not appear | Wrong key or `tag_name` not allowlisted | Check `extract.labels`/`annotations` and attribute names |
| Service name changed incorrectly | Static Resource processor `upsert` at gateway | Preserve service identity from applications or map per source |
| Resource groups spike sharply | Extracting volatile labels/annotations or unique IDs | Narrow allowlist and drop unneeded metadata |
| Kubernetes API returns forbidden | ServiceAccount lacks get/list/watch permissions | Grant least-privilege RBAC for exact resources/verbs |
| Only traces have metadata | Processor only added to traces pipeline | Add processor to metrics/logs pipelines if needed |

## 15. Implementation Workflow

1. Identify metadata required for operational queries and the authoritative source for each key.
2. Configure `service.name`, version, and environment in the application/deployment.
3. Use `resourcedetection` to add host/OS/cloud metadata suited to Collector placement.
4. Use the `resource` processor for static or normalized Resource attributes.
5. Use `k8sattributes` to look up pod/workload metadata.
6. Choose pod association via connection IP or explicit Resource identity.
7. Grant least-privilege ServiceAccount/RBAC permissions for Kubernetes API access.
8. Allowlist needed labels/annotations; do not copy all metadata.
9. Order processors so association has input data and Resource attributes are written from authoritative sources.
10. Add processors to every signal pipeline requiring enrichment.
11. Inspect Resource at Collector/backend and verify against actual pods/services.
12. Monitor cardinality, telemetry size, and Kubernetes API errors after rollout.

## 16. Key Takeaways

- Resource metadata identifies the service, process, host, and Kubernetes workload emitting telemetry.
- `resourcedetection` discovers host/OS/cloud attributes; `resource` processor manages Resource keys; `k8sattributes` looks up Kubernetes metadata.
- Resource attributes differ from span, log, and metric datapoint attributes.
- `service.name` should come from the application/deployment; do not apply one static value on a multi-service gateway.
- `k8sattributes` requires accurate pod association; `from: connection` only works when peer IP reflects the source pod.
- Gateways behind proxies typically require explicit Resource identity such as `k8s.pod.uid`.
- ServiceAccount/RBAC must hold least-privilege permissions on the Kubernetes objects to read.
- Only allowlist valuable labels/annotations; avoid secrets, PII, and high cardinality.
- Processor order and references in each signal pipeline determine whether metadata gets added.
- Verify actual metadata at Collector/backend and cross-check against running workloads.
