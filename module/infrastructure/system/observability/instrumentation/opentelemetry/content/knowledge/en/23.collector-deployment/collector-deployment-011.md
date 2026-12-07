# OpenTelemetry Operator and Automated Instrumentation Injection Where Appropriate

OpenTelemetry Operator helps manage OpenTelemetry Collectors and automate instrumentation injection for Kubernetes workloads. For Java/Spring Boot applications, the Operator can manage one or more Collectors via the `OpenTelemetryCollector` custom resource while using the `Instrumentation` custom resource and an admission webhook to inject the Java agent into Pods upon creation. This allows operations teams to standardize endpoints, propagators, samplers, and instrumentation settings per namespace without modifying individual application Docker images.

The Operator does not replace the OpenTelemetry SDK, Java agent, or Collector. It orchestrates Kubernetes resource lifecycles and mutates Pod specs according to configuration. The Java agent still runs inside the JVM to instrument libraries; Collector still receives, processes, and exports telemetry. Clearly distinguish these three layers to deploy, upgrade, and troubleshoot effectively.

## 1. Three Components in the Architecture

A typical deployment comprises three components:

1. **OpenTelemetry Operator:** controller and admission webhook watching custom resources, creating/updating Collector workloads, and supporting auto-instrumentation.
2. **OpenTelemetry Collector:** ingests OTLP from applications, processes traces/metrics/logs, and forwards them to backends.
3. **Java auto-instrumentation agent:** injected into Pods and loaded into the JVM to automatically generate telemetry from supported libraries.

```mermaid
flowchart TD
    A[OpenTelemetry Operator] --> B[OpenTelemetryCollector CR]
    A --> C[Instrumentation CR]
    B --> D[Collector Deployment / DaemonSet]
    C --> E[Mutating admission webhook]
    E --> F[Spring Boot Pod injected with Java agent]
    F -->|OTLP| D
    D --> G[Processors]
    G --> H[Telemetry backend]
```

The Operator governs Kubernetes configuration and resources. The agent instruments applications at runtime. Collector processes and transports telemetry. If an application receives no agent injection and has no manual SDK instrumentation, Collector still runs normally yet generates no spans for calls inside that application.

## 2. What Does the Operator Manage?

Deployed inside Kubernetes, the Operator typically installs:

- Controllers watching custom resources.
- Custom Resource Definitions (CRDs) such as `OpenTelemetryCollector` and `Instrumentation`.
- A mutating admission webhook modifying Pod specs at Pod creation when annotations request instrumentation.
- RBAC and ServiceAccounts enabling the controller to manage required resources.
- TLS certificates/secrets for the webhook per the Operator version's installation method.

The Operator does not automatically turn every workload into a telemetry-emitting workload. You must create an `Instrumentation` resource and enable injection via annotations or a mechanism supported by your Operator version. Webhooks act only on Pods admitted after configuration takes effect; existing running Pods generally require a rollout/restart to receive injection.

## 3. Installing and Verifying the Operator

You can install the Operator via Helm chart or official release manifests. Pick an installation method matching your cluster management workflow, and pin the Operator version rather than tracking the latest tag.

High-level deployment workflow:

1. Verify the Kubernetes version and permissions to install CRDs/RBAC/webhooks.
2. Pick an Operator version compatible with Kubernetes and target CRDs.
3. Install CRDs and the Operator into an administrative namespace, such as `opentelemetry-operator-system`.
4. Configure certificate management for the admission webhook per release instructions.
5. Confirm the Deployment, Service, webhook configurations, and CRDs are ready.
6. Create `OpenTelemetryCollector` and `Instrumentation` resources in application or observability namespaces as designed.

Basic verification commands:

```bash
kubectl get pods -n opentelemetry-operator-system
kubectl get crd | grep opentelemetry
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

Namespace and resource names depend on the installation method. Use your cluster's actual namespaces. If the webhook is not Ready or certificates are invalid, Pod admission may be delayed or skip mutation depending on the failure policy.

Do not delete CRDs casually when upgrading or uninstalling the Operator. CRDs hold API definitions for custom resources; deleting CRDs can affect managed resources. Perform upgrades/rollbacks following your release documentation.

## 4. `OpenTelemetryCollector` Custom Resource

An `OpenTelemetryCollector` CR describes a Collector instance managed by the Operator. This resource commonly specifies deployment mode, replica count, Collector config, image/version, and resource options.

Example Collector gateway running as a Deployment:

```yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: otel-gateway
  namespace: observability
spec:
  mode: deployment
  replicas: 2
  config:
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318
    processors:
      memory_limiter:
        check_interval: 1s
        limit_mib: 1024
      batch:
        timeout: 5s
    exporters:
      debug:
        verbosity: basic
    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
        metrics:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
        logs:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [debug]
```

This example uses the `debug` exporter to verify Collector ingests data. Do not use debug output as a production backend. For real deployments, replace it with your target exporter and configure endpoints, TLS, authentication, queues, and retries.

CRD `apiVersion` and schemas vary across Operator releases. Check installed CRDs in the cluster and release docs before applying manifests. Do not assume manifests from an older version remain compatible with current CRDs.

## 5. Collector Deployment Modes

The Operator supports several ways to run Collector. The right mode depends on telemetry collection locations, traffic volume, network needs, and processing scope.

| Mode | How It Runs | Common Use Cases |
|---|---|---|
| `deployment` | A group of Collector Pods behind a Service | Centralized gateway processing and exporting telemetry for many workloads |
| `daemonset` | One Collector Pod per eligible node | Near-workload agent collecting node/container telemetry and local OTLP |
| `statefulset` | Pods with stable identity/volumes | Pipelines needing per-replica identity or dedicated persistent storage |
| `sidecar` | Collector alongside application Pods | Isolating pipelines per workload or providing a local telemetry path |

Not every mode fits every component or topology. Verify Operator version capabilities and Kubernetes environment constraints before choosing.

### Agent and Gateway

A common architecture uses DaemonSet for agents and Deployment for gateways:

- Agents receive telemetry from applications on the node, enrich Kubernetes metadata, and forward onward.
- Gateways handle centralized tasks such as tail sampling, routing, filtering, or exporting to multiple backends.

Java/Spring Boot workloads can send OTLP directly to the gateway if networking and throughput permit. When near-node Collectors are needed to reduce cross-node traffic or gather host metrics/logs, use a DaemonSet as the first tier.

## 6. Kubernetes Service and Collector Endpoints

The Operator usually creates a Service for each Collector CR. Service names can depend on the custom resource name, mode, and Operator version. After applying a CR, inspect the actual Service:

```bash
kubectl get svc -n observability
kubectl get pods -n observability -o wide
```

Applications in other namespaces can use the full Service DNS, formatted as:

```text
http://<collector-service>.observability.svc:4318
```

Do not guess Service names solely from CR names. Read the name created by the Operator or declare a separate Service as designed. Ensure the Service targets the right Pod port and NetworkPolicy permits traffic from application namespaces to Collector.

## 7. `Instrumentation` Custom Resource

An `Instrumentation` CR defines how the Operator injects and configures auto-instrumentation for workloads. For Java, the resource can specify the auto-instrumentation agent image, exporter endpoint, propagators, sampler, and required environment variables.

Example `Instrumentation` config in namespace `apps`:

```yaml
apiVersion: opentelemetry.io/v1alpha1
kind: Instrumentation
metadata:
  name: default
  namespace: apps
spec:
  exporter:
    endpoint: http://otel-gateway.observability.svc:4318
  propagators:
    - tracecontext
    - baggage
  sampler:
    type: parentbased_traceidratio
    argument: "0.10"
  java:
    image: ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-java:<compatible-version>
    env:
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: deployment.environment.name=production
```

`<compatible-version>` is a placeholder; replace it with an image tag compatible with your Operator release, Java runtime, and cluster registry policy. Never apply this placeholder verbatim to production.

In the config above, `exporter.endpoint` points to the Collector gateway's OTLP HTTP endpoint. The `parentbased_traceidratio` sampler with argument `0.10` samples 10% of root traces while inheriting parent decisions per sampler semantics. If running tail sampling at Collector, align upstream head samplers so spans needed by the tail sampler are not dropped prematurely.

The `Instrumentation` CRD and `spec.java` fields depend on Operator version. Check the schema installed in your cluster; unsupported fields may cause Kubernetes to reject manifests or the Operator to ignore settings.

## 8. Enabling Auto-Instrumentation on Spring Boot Pods

To ask the Operator to inject the Java agent, add the annotation to the Pod template's metadata inside the Deployment, not solely to the Deployment object's top-level metadata.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        instrumentation.opentelemetry.io/inject-java: "true"
    spec:
      containers:
        - name: application
          image: registry.example.com/order-service:1.4.2
          ports:
            - name: http
              containerPort: 8080
```

When the Pod is created, the mutating webhook finds the matching `Instrumentation` resource and modifies the Pod spec to attach the Java agent. Injection typically adds an init container/volume and configures JVM settings such as `JAVA_TOOL_OPTIONS`; implementation details depend on Operator version and runtime.

The annotation can reference a specific resource rather than `"true"`, depending on Operator version rules. Typically you can specify a resource name in the same namespace or `namespace/name` for another namespace. Check version docs before relying on cross-namespace references.

Common injection annotations look like:

```yaml
instrumentation.opentelemetry.io/inject-java: "true"
```

`"true"` usually selects the default `Instrumentation` resource in the workload's namespace. If a namespace holds multiple `Instrumentation` resources, name the target resource explicitly to avoid selecting the wrong config.

## 9. Selecting Containers to Inject

A Pod can contain multiple containers: the main app, proxies, sidecars, or helpers. Not all containers run Java. When a Pod has multiple candidate containers or Pod-level injection annotations, use the container-selection mechanism supported by your Operator version to limit injection strictly to the target application container.

Inspect the Pod after admission:

```bash
kubectl get pod -n apps <pod-name> -o yaml
```

Check:

- The init container was added.
- The agent volume is mounted into the target container.
- Environment variables such as `JAVA_TOOL_OPTIONS` are set.
- Non-Java containers were not unintentionally modified.
- Image pulls and volume mounts succeed.

Container-selection annotation names and list syntax can change across releases. Do not invent unsupported annotations; verify schemas/documentation before use.

## 10. Agent Injection Requires No Changes to Application Docker Images

Auto-instrumentation typically supplies the Java agent from an Operator-managed image and mounts it into the Pod during admission. Thus, Spring Boot application images can remain untouched while instrumentation config is managed in Kubernetes.

This does not eliminate compatibility requirements. Verify:

- Container JDK/JRE version.
- Injected Java agent version.
- Whether frameworks and libraries appear in the agent's support matrix.
- Image pull policies, registry mirrors, and image signing.
- Pod permissions and volume mount mechanisms.
- Whether `JAVA_TOOL_OPTIONS` is already used by the application or entrypoint.

If the application already includes another `-javaagent` or loads the OpenTelemetry Java Agent manually, injecting a second agent can produce duplicate instrumentation or conflicts. Inspect command lines/JVM options and pick one clear owner for agent management.

## 11. Configuring Resource, Sampler, and Propagators

An `Instrumentation` CR can apply shared settings across applications in a namespace. Key fields include:

- `service.name`: logical service identifier, kept stable across replicas.
- `service.version`: application version for analyzing regressions.
- `deployment.environment.name`: environment such as `staging` or `production`.
- OTLP endpoint/protocol: telemetry destination and transport.
- Propagators: such as W3C Trace Context and Baggage.
- Sampler: decides which traces the SDK records before exporting.

Resource attributes can be set via environment variables in the `Instrumentation` resource or per-workload configs. Avoid setting one shared `service.name` across all apps if services must be distinguished. Set values per workload or allow workload overrides per policy.

Never place high-cardinality user IDs, emails, tokens, or request IDs in Resource. Resource describes the service/process/deployment; per-request data belongs in controlled span/log attributes free of sensitive information.

## 12. Endpoint and Protocol Between Agent and Collector

If the `Instrumentation` CR configures an HTTP Protobuf endpoint:

```yaml
spec:
  exporter:
    endpoint: http://otel-gateway.observability.svc:4318
  java:
    env:
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: http/protobuf
```

Collector must enable the OTLP HTTP receiver on port `4318`. When using gRPC, the endpoint typically uses port `4317` with matching protocol. Do not append `/v1/traces` to the general endpoint if the exporter appends signal paths automatically; per-signal endpoints follow separate rules.

Verify DNS from the application namespace, Service selectors, target ports, NetworkPolicies, and TLS. A Pod can be injected successfully yet fail to emit telemetry if the endpoint does not resolve or Collector is not listening on the matching protocol.

## 13. Security Configuration for Collector and Agent

Avoid plaintext OTLP across untrusted networks. In production:

- Enable TLS on Collector receivers.
- Configure appropriate CA/trust chains and hostnames.
- Use authentication extensions or gateway auth per topology.
- Manage tokens/client certificates via Kubernetes Secrets or secret managers.
- Mount secrets only into containers that need them.
- Restrict NetworkPolicies between applications, edge Collectors, and gateways.
- Never place credentials in annotations or public ConfigMaps.

If passing authentication headers from the Java agent, use mechanisms supported by the Operator and source values from Secrets. Principle example:

```yaml
spec:
  java:
    env:
      - name: OTEL_EXPORTER_OTLP_HEADERS
        valueFrom:
          secretKeyRef:
            name: otel-export-credentials
            key: headers
```

Verify schema support for `valueFrom` environment variables against the `Instrumentation` CRD of your running Operator version. If the CRD rejects that structure, reference Secrets via Operator-supported Pod env injection or workload templates; never convert secrets into plaintext inside manifests.

## 14. Kubernetes Permissions and Admission Webhooks

The Operator needs permissions to read custom resources and create/update Collector resources. The admission webhook must be reachable by the Kubernetes API server during Pod creation. Therefore, verify:

- RBAC on the Operator ServiceAccount.
- `MutatingWebhookConfiguration` and its Service endpoint.
- Webhook TLS certificates and CA bundle.
- Namespace/object selectors if the webhook limits scope.
- Failure policy and impact when the webhook is unavailable.
- Permissions to pull auto-instrumentation images.
- Pod security standards, volume mounts, and security contexts.

With `failurePolicy: Fail`, matching Pods cannot be created while the webhook is unavailable. With `Ignore`, Pods can be created without receiving injection. Choose based on application availability requirements and how uninstrumented Pods are detected; never switch failure policy solely to silence certificate errors.

## 15. Lifecycle and Upgrades

The Operator manages Collector lifecycles via custom resources. When CR configs change, the Operator reconciles and updates corresponding workloads. When an `Instrumentation` resource changes, newly created Pods receive the updated injection settings; running Pods generally require a rollout/restart to pick up new agent images or environment variables.

Safe upgrade workflow:

1. Check release notes and the compatibility matrix across Operator, CRDs, Collector, and Java agent.
2. Back up active custom resources.
3. Upgrade CRDs and the Operator in the order specified by release docs.
4. Verify webhooks, certificates, and controller readiness.
5. Upgrade Collector images/configs in staging.
6. Update the Java agent image/version in the `Instrumentation` resource.
7. Roll out workloads one by one, checking Pod specs and JVM startup.
8. Compare traces/metrics/logs before and after upgrading.
9. Monitor CPU, memory, startup time, and exporter errors.
10. Expand gradually while keeping a rollback path compatible with CRD/API versions.

Never upgrade the Operator and swap agent/Collector versions across all of production simultaneously without a canary. When rolling back, confirm CRD versions and Operator binaries remain compatible with stored custom resources.

## 16. When to Use Operator Auto-Instrumentation?

Suitable when:

- Workloads run on Kubernetes and operations can manage CRDs/webhooks.
- Many Java applications need a uniform instrumentation configuration.
- You want to update agents or endpoints via Kubernetes manifests.
- Admission mutation and controlled Pod lifecycles are acceptable.
- Core frameworks/libraries are covered by the Java agent support matrix.

Not necessarily suitable when:

- Applications do not run on Kubernetes.
- Environments prohibit mutating admission webhooks.
- Pod security or image policies forbid init containers/volume injection.
- Applications already manage custom instrumentation/agents independently.
- Deep manual instrumentation is needed for business logic or unsupported libraries.

Operator injection is usually a strong fit for standard auto-instrumentation. Custom business spans may still require the OpenTelemetry API in code; the Operator cannot infer application domain logic.

## 17. Avoiding Overlap with Spring Boot Starters or Manual SDKs

An Operator-injected Java agent instruments HTTP servers/clients, JDBC, messaging, and other libraries. If an application also bundles the OpenTelemetry Spring Boot starter, initializes its own SDK, or adds Micrometer Tracing bridges instrumenting the same boundaries, duplicate spans/metrics or competing SDK pipelines can occur.

Before combining mechanisms, determine:

- Which component owns the SDK, sampler, Resource, and exporter.
- Which agent modules instrument HTTP, JDBC, and messaging.
- Whether the starter/bridge creates spans for the exact same boundaries.
- Whether application code creates manual server/client spans overlapping auto-instrumentation.
- How many OTLP exporters send duplicate data to Collector/backends.

Pick one primary owner for automatic instrumentation. If mixing approaches, split boundaries clearly, disable overlapping modules per version documentation, and test actual traces/metrics. Do not add a starter merely to obtain an `OpenTelemetry` bean if it spins up a second SDK; use the global agent API or an adapter bean as designed.

## 18. Verifying Pods After Injection

After rolling out the Deployment:

```bash
kubectl rollout restart deployment/order-service -n apps
kubectl rollout status deployment/order-service -n apps
kubectl get pods -n apps
```

Inspect the Pod spec:

```bash
kubectl get pod -n apps <pod-name> -o yaml
```

Verify init containers/volumes, mounts, and environment variables. Then inspect application logs to confirm the JVM received `JAVA_TOOL_OPTIONS` and initialized the agent. If a container uses an entrypoint that overwrites or clears environment variables, inspect actual runtime commands/args.

Do not assume auto-instrumentation works just because the annotation appears in the Deployment. The annotation is only a request to the webhook; verify the Pod was mutated and the agent actually loaded inside the JVM.

## 19. Verifying Telemetry End-to-End

Post-deployment verification checklist:

1. Confirm Operator controller and admission webhook are Ready.
2. Confirm the `Instrumentation` CR was accepted with expected endpoint/sampler/propagators.
3. Confirm the `OpenTelemetryCollector` CR reconciled into workloads and Services.
4. Confirm the Spring Boot Pod was mutated and loaded the Java agent.
5. Send a representative HTTP request to the application.
6. Verify server spans and client/database spans are created.
7. Verify Trace IDs propagate to downstream services.
8. Verify Collector receivers ingest OTLP and pipelines process data.
9. Verify exporters deliver telemetry to backends.
10. Verify Resource `service.name`, `service.version`, and environment match expectations.
11. Verify sampling and log correlation behave as configured.
12. Measure CPU, memory, startup, and latency overhead with the agent enabled.

If traces reach backends while metrics/logs do not, check per-signal instrumentation/exporters and their corresponding Collector pipelines. Injecting the Java agent via Operator does not guarantee every signal is configured and exported.

## 20. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Instrumentation` CR rejected | API version or fields mismatch CRD | Inspect CRDs/schema for your Operator release |
| Pod not injected | Annotation placed in wrong location, webhook selector mismatch, or resource not found | Place annotation in Pod template and check webhook/resource namespaces |
| Pod creation fails | Webhook unavailable, invalid TLS cert, or wrong CA bundle | Inspect webhook Service, certificates, and Operator logs |
| Pod has init container but image pull fails | Registry unreachable or wrong image tag | Check image/tag, `imagePullSecrets`, and registry policies |
| JVM does not load agent | Volume/mount or `JAVA_TOOL_OPTIONS` ineffective | Check Pod spec, container command, and startup logs |
| No spans generated | Agent not loaded, sampler drops traces, or library unsupported | Check JVM options, support matrix, and sampler |
| Duplicate spans | Agent, starter, Micrometer bridge, or custom instrumentation overlap | Assign one instrumentation owner per boundary |
| Collector receives no OTLP | Wrong endpoint/DNS/port/protocol or NetworkPolicy block | Check Service, receivers, and Pod connectivity |
| Collector receives data yet backend is empty | Pipeline/exporter error or sampling/filtering drops data | Inspect Collector logs, pipelines, and exporter health |
| Wrong Resource | `Instrumentation` env or workload override misconfigured | Inspect final Resource in the backend |
| Injection stops after upgrade | Mismatched CRD/webhook/API versions | Check upgrade sequence and compatibility matrix |
| New Pods have agent, old Pods do not | Old Pods have not rolled out | Restart/roll out workloads systematically |

## 21. Production Checklist

- [ ] Operator, CRDs, and webhooks pinned to compatible versions.
- [ ] RBAC, ServiceAccounts, and webhook TLS certificates verified.
- [ ] `OpenTelemetryCollector` CR defines suitable mode, replicas, config, and resource limits.
- [ ] Collector Service/DNS, receivers, and NetworkPolicies verified.
- [ ] `Instrumentation` CR placed in the right namespace with a compatible Java agent image.
- [ ] Exporter endpoint, protocol, sampler, and propagators configured intentionally.
- [ ] Annotation placed in the Pod template selecting the intended `Instrumentation` resource.
- [ ] Only target Java containers receive injection.
- [ ] Pod spec shows agent init container/mounts/env variables added.
- [ ] No second agent/starter/SDK creating overlapping instrumentation.
- [ ] TLS, authentication, and Secrets managed securely.
- [ ] Verified traces/metrics/logs end-to-end in backends.
- [ ] Rollout, upgrade, rollback, and old-Pod refresh procedures documented.
- [ ] Measured overhead and verified startup compatibility.

## 22. Design Principles

OpenTelemetry Operator manages Collectors and automates instrumentation in Kubernetes. `OpenTelemetryCollector` CRs describe Collector workloads; `Instrumentation` CRs define agent configurations; a mutating admission webhook injects the Java agent into Pods carrying matching annotations. The agent runs inside the JVM to instrument libraries, while Collector ingests, processes, and exports telemetry.

Choose Collector modes according to agent/gateway topologies, use accurate Service endpoints, scope `Instrumentation` resources to proper namespaces, and enable injection in Pod templates. Pin Operator/CRD/agent versions, inspect Pods post-admission, avoid overlap with starters or other SDKs, secure endpoints with TLS/Secrets, and verify telemetry end-to-end. Controlled deployment provides Java/Spring Boot applications with consistent instrumentation while preserving safe Kubernetes upgrades, rollbacks, and operations.
