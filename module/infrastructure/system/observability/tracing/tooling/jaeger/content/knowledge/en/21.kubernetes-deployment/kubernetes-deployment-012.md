# Verifying Cross-Pod Trace Flows and Post-Deployment Environment Configuration

After deploying Jaeger v2 on Kubernetes, seeing Pods in `Running` state or Services with endpoints does not prove traces flow across the entire application and become searchable in Jaeger. You must verify everything from span creation, trace context propagation over HTTP/gRPC or messaging, OTLP delivery to Collector, processor and storage exporter execution, through to Query reading the trace. Simultaneously, post-deployment configuration must clearly separate `dev`, `staging`, and `production` to prevent misrouted data, credential exposure, or unexpected load.

This article presents an end-to-end verification workflow across multiple pods, how to confirm trace IDs and parent relationships, checking DNS/Services/ports, inspecting OTLP pipelines, and organizing ConfigMaps, Secrets, Resource attributes, and rollouts by environment. The goal is generating repeatable evidence that a request traverses expected services/pods and appears accurately in Jaeger.

## 1. Cross-Pod Trace Flow in Kubernetes

A request may traverse ingress, frontend, backend, and one or more dependencies. Each service must create spans and propagate trace context to the next service. Collector ingests OTLP and writes data to storage; Query reads stored data.

```mermaid
flowchart LR
    U["Client / test request"] --> I["Ingress / Gateway"]
    I --> A["Pod: frontend"]
    A -->|HTTP + traceparent| B["Pod: checkout"]
    B -->|gRPC + trace context| C["Pod: inventory"]
    B -->|OTLP| D["Jaeger v2 Collector"]
    A -->|OTLP| D
    C -->|OTLP| D
    D --> P["Processors / storage exporter"]
    P --> S["Trace storage"]
    S --> Q["Jaeger Query"]
    Q --> UI["Jaeger UI"]
```

Each service normally runs multiple pods. One trace might pass through `frontend-1`, `checkout-2`, and `inventory-3`; pod names can vary per request. Trace IDs link spans belonging to the same trace, while span IDs and parent span IDs describe parent-child relationships between operations. Kubernetes only routes requests to pods; assembling spans into a trace depends on application instrumentation and context propagation.

Distinguish three network paths:

- **Application path:** requests moving from pod to pod via Kubernetes Services, ingress, gateways, or service meshes.
- **Telemetry path:** applications sending OTLP to the Collector Service, typically over gRPC or HTTP.
- **Query path:** Jaeger Query accessing storage and operators using the UI/API.

A successful business request does not guarantee telemetry succeeded. An application can call `inventory` successfully while its OTLP exporter fails to reach Collector. Conversely, Collector can receive spans while the storage exporter fails, leaving traces missing from Query.

## 2. Trace Context Must Propagate Across Service Boundaries

OpenTelemetry uses propagators to inject and extract context. With W3C Trace Context, standard headers are `traceparent` and `tracestate`. When service A calls service B, A's client instrumentation injects context into the request; B's server instrumentation extracts context and creates a child span under the same trace ID.

Expected flow:

```mermaid
sequenceDiagram
    participant A as Pod service A
    participant B as Pod service B
    A->>A: Create span A
    A->>B: HTTP request + traceparent
    B->>B: Extract context
    B->>B: Create span B, parent is span A
    B-->>A: Response
```

When propagation breaks, service B starts a new root span with a different trace ID. Jaeger then displays two disconnected traces even though the business request succeeded. Common causes include:

- Client or server instrumentation not enabled.
- Mismatched propagators on either side, e.g., one side reads B3 only while the other sends W3C only.
- Ingress, proxies, gateways, or service meshes stripping trace context headers.
- Custom HTTP clients or gRPC channels created without instrumentation.
- Execution crossing thread pools, coroutines, or background tasks without context propagation.
- Message producers/consumers failing to inject/extract context in message metadata.
- A service explicitly starting a fresh trace instead of continuing the incoming context.

Do not rely solely on logs from the calling service. Verify headers at the boundary leaving pod A and entering pod B. With gRPC, context travels in metadata; with HTTP, usually headers. With queues or event buses, context must be stored in message carriers. In asynchronous workflows, span links may fit better than direct parent-child links depending on the business model.

## 3. Verifying Service Names and Resource Attributes

Jaeger groups spans by service name. If each pod picks a different name, one logical service splits into many services in the UI. Conversely, if all applications share one name, the dependency graph cannot distinguish components.

Set `service.name` stably to the logical service or workload name, such as `checkout` and `inventory`. Use other Resource attributes to identify environment and version:

| Attribute | Example | Purpose |
|---|---|---|
| `service.name` | `checkout` | Stable logical service name |
| `service.namespace` | `commerce` | Business group or domain |
| `service.version` | `2.8.1` | Distinguish release versions |
| `deployment.environment.name` | `staging` | Distinguish environments |
| `k8s.namespace.name` | `commerce-staging` | Kubernetes namespace |
| `k8s.pod.name` | Actual pod name | Investigate specific instances |
| `k8s.deployment.name` | `checkout` | Link to Kubernetes workload |

How Resource attributes are named and emitted depends on SDKs, auto-instrumentation agents, and Collector processors. Do not assume every SDK attaches all Kubernetes attributes automatically. To enrich pod metadata, use the Kubernetes attributes processor if included in your Collector distribution and granted appropriate Kubernetes API read permissions.

Never use pod names as `service.name`. Pods change during rollouts or reschedules; turning pod names into service names creates countless nodes for one workload in Jaeger and fragments dependency graphs.

## 4. Verifying Kubernetes Services, DNS, and Ports

Applications normally send OTLP to a stable Kubernetes Service instead of pod IPs. Within the same namespace, Service DNS can use the short name; across namespaces, use the FQDN:

```text
<service-name>.<namespace>.svc.cluster.local
```

An internal endpoint might look like:

```text
jaeger-collector.observability.svc.cluster.local:4317
```

Port `4317` is typical for OTLP/gRPC and `4318` for OTLP/HTTP if Collector is configured to listen on those ports. Verify the actual Service `port` and `targetPort` in your deployment rather than relying solely on defaults. The Jaeger v2 distribution must also have the OTLP receiver enabled in its pipeline.

Network verification steps:

1. Confirm application pods and Collector reside in expected namespaces.
2. Check that the Service selector matches Collector pod labels.
3. Check that EndpointSlices or endpoints show Ready pods.
4. Confirm Service ports map cleanly to container ports.
5. Verify DNS resolution from inside a source pod.
6. Check NetworkPolicies, service mesh authorization, and firewalls.
7. Check TLS/mTLS if the OTLP endpoint enforces encryption or authentication.

A Service may exist with no endpoints if selectors are wrong or pods are unready. DNS may resolve while connections are refused due to ports or NetworkPolicies. Test from the actual source namespace and workload to avoid false confidence from an admin workstation.

## 5. Verifying the Application's OTLP Exporter

Applications require an SDK or auto-instrumentation agent configured to export traces. Common OpenTelemetry environment variables include:

```text
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
```

These are illustrative examples. With OTLP/gRPC, endpoints normally specify host and port per SDK rules; some SDKs treat generic endpoints differently from trace-specific endpoints. With OTLP/HTTP, SDKs may append the traces path automatically or expect explicit declaration per SDK conventions. Verify the exact syntax for your language and SDK.

When using TLS, do not fall back to unencrypted HTTP endpoints when cluster policy mandates TLS. Configure certificates, CAs, and authentication headers as supported by the SDK. Avoid putting tokens or passwords in plaintext manifests or startup logs.

Inspect exporter logs for DNS failures, connection refused, deadline exceeded, TLS handshakes, HTTP 401/403, or gRPC unavailable errors. If applications send OTLP cleanly yet traces remain missing, trace downstream into Collector and storage; never tweak sampling before identifying which layer dropped spans.

## 6. Verifying End-to-End Traces with a Controlled Request

Pick a simple business flow spanning at least two services. Send a test request identifiable in logs and metrics. You may include a separate business request ID, though never substitute a request ID for a trace ID.

Procedure:

1. Send the request to the application endpoint via ingress or service.
2. Record timestamp, environment, source service, and response status.
3. Capture the trace ID from response headers, application logs, or instrumentation diagnostics if exposed.
4. Confirm the source service emitted a server span and an outgoing client span.
5. Confirm the target service emitted a server span with the identical trace ID.
6. Verify parent span IDs or span links fit the call model.
7. Confirm each service exported OTLP to Collector.
8. Search the trace ID in Jaeger Query/UI.
9. Inspect span count, duration, status, and service names.
10. Correlate against logs and metrics from each pod.

A valid sample trace should show:

- One consistent trace ID across spans in the synchronous flow.
- A server span on the calling service and a client span representing the outbound call.
- A server span on the target service with proper parent linkage.
- Resource attributes identifying service, namespace, environment, and version.
- Logically ordered timestamps, accounting for clock skew.
- Status codes and exception events matching request outcomes.

If obtaining the trace ID from responses isn't possible, search by service, operation, and a narrow time window, then confirm via attributes or log correlation. In production, use a safe synthetic endpoint or transaction to avoid creating real business records.

## 7. Inspecting Spans Across Multiple Pods

Kubernetes Services distribute requests across pods. When inspecting traces, separate logical services from pod instances. For example, a request might hit a `frontend` pod, a `checkout` pod, and an `inventory` pod; pod instances change across calls while logical service names remain constant.

Check:

- `service.name` identifies which logical service emitted the span.
- `k8s.pod.name` identifies which instance processed the span if collected.
- `k8s.namespace.name` identifies the workload's namespace.
- `service.version` helps distinguish old and new pods serving traffic during rollouts.
- Trace ID stitches spans across services.
- Parent span ID defines the span tree; span links capture non-hierarchical relationships.

When a request crosses replicas of the same service, not every pod hop generates a new span. Service meshes can emit their own spans if enabled; distinguish mesh proxy spans from application spans. Two spans may describe the same network hop from two perspectives rather than being duplicates.

## 8. Verifying the Collector Pipeline and Storage

Once Collector receives spans, data traverses processors before export. Verify the active pipeline:

- Does the OTLP receiver accept requests and emit telemetry?
- Does the batch processor flush per timeouts and batch sizes?
- Does the memory limiter reject data under memory pressure?
- Do filter or sampling processors drop traces/spans per policy?
- Can the exporter reach the storage backend?
- Do bulk responses contain partial failures or item-level rejections?
- Does storage have adequate disk, shard allocation, and write permissions?

Not all components exist in every Jaeger v2 build. Verify packaged components and config schemas against your deployed release. Startup logs usually reveal missing components or invalid configurations.

Distinguish pipeline stages:

| Stage | Meaning |
|---|---|
| OTLP receiver accepted | Collector received telemetry per receiver metrics/logs |
| Processor output | Spans surviving processors |
| Exporter success | Exporter reported successful handling per component semantics |
| Storage indexed | Backend wrote documents and completed search indexing conditions |
| Query visible | Jaeger Query returns the trace for matching searches |

These stages are not synonymous. For instance, storage writes may succeed while traces do not appear immediately due to refresh/indexing lag. If the exporter errors, inspect queues, retries, and the backend. If the exporter succeeds yet Query returns nothing, verify Query reads the right backend, index prefix, time range, and sampling/filters.

## 9. Distinguishing Propagation, Sampling, and Storage Failures

When spans go missing from a trace, localize by symptom:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Target service has a different trace ID than caller | Lost or unextracted trace context | Headers/metadata, propagators, proxies |
| Client span exists without matching server span | Downstream uninstrumented, lost context, or span dropped | SDK/agent, propagation, sampling |
| No spans from any service | SDK not exporting or uninstrumented code path | Endpoints, instrumentation, OTLP exporter |
| Collector receives spans missing in storage | Processor drop, exporter error, or backend rejection | Pipeline, queues, exporter logs, bulk errors |
| Stored in backend but absent in Query | Wrong backend/index prefix, refresh delay, or query filter/time window | Query config, indices, time window |
| Spans missing on only certain pods | Config drift, differing agent versions, or pod-scoped NetworkPolicy | Deployment revision, env vars, pod logs |
| Trace splits after ingress | Gateway/proxy stripping headers | Header allowlists and propagation config |

Sampling can drop traces before reaching storage. Head sampling decides early at the SDK; tail sampling at the Collector must receive all spans and can retain traces on errors or high latency. With tail sampling, spans of the same trace must route to the same sampler instance by design; otherwise samplers decide on partial traces.

Never lower or disable sampling across all of production just to debug a single request. Create a controlled test path with targeted sampling policies or temporarily raise rates narrowly per operational procedures.

## 10. Configuring dev, staging, and production Environments

Environments differ in endpoints, sampling, retention, resource limits, and security. Keep a shared configuration structure while parameterizing environment values using standardized overlays or templating.

| Property | Dev | Staging | Production |
|---|---|---|---|
| Collector endpoint | Dev namespace | Staging namespace | Internal production endpoint |
| Sampling | High or full capture for brief tests | Close to production policy | Tuned for load and observability goals |
| Storage retention | Short | Long enough for rollout tests | Meets operational requirements |
| Replicas | Few | Approaching expected load | HA per SLO |
| Resource limits | Small, fitted to test load | Approaching expected load | Sized from real load |
| Authentication/TLS | Per dev policy | Enabled like production if possible | Mandatory per security policy |
| UI Access | Development teams | QA/engineering | RBAC and audit logging |

Do not rely solely on namespace names to separate environments. Attach environment Resource attributes and isolate endpoints/storage/indices per policy so staging traces never pollute production dashboards or vice versa. If sharing a backend, enforce clear partitioning and access controls; avoid sharing an undifferentiated index prefix or tenant when environment isolation is required.

## 11. Managing ConfigMaps and Secrets

ConfigMaps fit non-sensitive settings such as endpoints, sampling policies, pipeline names, and batch limits. Secrets hold passwords, tokens, private keys, and storage credentials. Kubernetes Secrets are only base64-encoded in YAML representations by default; configure encryption at rest, RBAC, secret management, and restricted read permissions.

Principles:

- Never commit real secrets to Git or public Helm values.
- Use External Secrets, Sealed Secrets, or a secret manager if supported by the platform.
- Mount Secrets as files or inject env vars per policy; avoid printing env vars in logs.
- Grant minimal ServiceAccount permissions.
- Separate storage write credentials from Query read credentials if supported by plugins.
- Plan credential and certificate rotations.
- Verify new pods pick up the intended Secret/ConfigMap versions.

Updates to volume-mounted ConfigMaps are synced by kubelet after a delay, though applications do not necessarily hot-reload configurations. ConfigMaps injected via environment variables generally do not change inside running processes. Use checksum annotations or controlled rollouts to recreate pods on config changes unless the component has documented hot-reload support.

## 12. Managing Configuration with Helm or Kustomize

Helm values or Kustomize overlays keep manifest structures shared while separating per-environment values. Example directory layout:

```text
deploy/
  base/
    collector-deployment.yaml
    collector-service.yaml
    query-deployment.yaml
    query-service.yaml
    configmap.yaml
  overlays/
    dev/
      kustomization.yaml
      config-patch.yaml
    staging/
      kustomization.yaml
      config-patch.yaml
    production/
      kustomization.yaml
      config-patch.yaml
```

This layout is illustrative, not mandatory. Follow your team's existing conventions. Avoid copying full manifests into three independent folders, as they quickly drift in images, ports, probes, security contexts, and resource limits.

Values that commonly differ per environment:

- Namespace and Service DNS.
- Application OTLP endpoints.
- Storage endpoints and index prefixes.
- Sampling policies and batch timeouts.
- Replica counts and CPU/memory requests/limits.
- Retention and backup policies managed by storage.
- TLS CAs, Secret references, and authentication.
- Ingress hosts, access policies, and NetworkPolicies.

Run `helm template` or `kustomize build` in CI pipelines to inspect final manifests before applying. Never print rendered Secrets into CI logs if outputs include sensitive values. Compare live cluster configurations against Git to catch drift.

## 13. Post-Deployment Configuration Rollouts

When changing OTLP endpoints, sampling, storage credentials, or Resource attributes, track which pods received the new settings. During a rollout, two versions may serve traffic simultaneously; traces from that window can reflect mixed service versions or sampling rules.

Safe procedure:

1. Update overlays/values in version control.
2. Render manifests and review diffs.
3. Verify ConfigMap/Secret references, Service selectors, ports, and resource limits.
4. Apply changes through the release pipeline.
5. Watch rollout status and pod readiness.
6. Confirm new pods run the expected image/config revision.
7. Send synthetic requests across multiple services.
8. Look up the trace ID and check `service.version`/environment attributes.
9. Monitor refused spans, exporter errors, queues, and backend health.
10. Roll back if ingestion or Query fails acceptance checks.

Readiness probes should reflect the pod's readiness to take traffic; avoid probes that only check process liveness if components are not yet ready for OTLP. Overly sensitive liveness probes can restart pods during backend slowdowns, losing RAM queues and causing extra retries. Probe endpoints depend on the health extension or Jaeger v2 packaging; verify ports and paths for your exact release.

## 14. Post-Deployment Environment Verification

After rollout, check end-to-end from workloads to storage:

- Collector/query/ingester (if present) pods are Ready and running the exact image.
- Service selectors and EndpointSlices point to the right pods.
- DNS from application pods resolves the collector Service.
- NetworkPolicies allow OTLP and Query in the right directions.
- TLS certificates are valid and hostnames match endpoints.
- Applications use the intended endpoints, protocols, and service names.
- Trace context survives ingress, service meshes, and downstream calls.
- Collector pipeline receives, processes, and exports spans.
- Storage accepts writes and Query reads cleanly.
- Jaeger UI finds test traces within expected time ranges.
- Resource attributes accurately show environment, namespace, and version.
- Sampling policies and retention match the environment.

Archive smoke test results alongside each release: timestamp, environment, commit/version, namespace, sample trace ID, observed services/pods, expected span count, and Query result. This establishes a before/after rollout baseline and helps on-call engineers pinpoint when regressions started.

## 15. Troubleshooting When Traces Fail to Cross Pods

**Case 1: Request succeeds but trace is split.** Inspect `traceparent` at service boundaries, SDK propagators, and ingress/proxy header allowlists. Compare trace IDs between client spans and server spans.

**Case 2: One pod fails to send telemetry.** Compare image, env vars, SDK/agent versions, OTLP endpoints, NetworkPolicies, and exporter logs between unhealthy and healthy pods. Check readiness and Service endpoints.

**Case 3: Collector receives spans but storage lacks traces.** Inspect filter/sampling processors, memory limiter, exporter queues, retries, and bulk rejections. Confirm the exporter writes to the same backend and index prefix that Query reads.

**Case 4: Storage contains data but UI shows nothing.** Search directly by trace ID, widen the time range, check timezones, Query backend, index prefix, and refresh delay. Ensure Query has index read permissions.

**Case 5: Spans missing only during rollouts.** Inspect ConfigMap/Secret revisions, mixed service versions, sampling policies, pod termination, and queue flushing. Align pod termination timestamps with missing span windows.

**Case 6: Staging traces leak into production.** Check Resource attributes, Collector endpoints, namespaces, tenant/index prefixes, and routing. Never rely solely on pod names to separate environments.

## 16. Post-Deployment Smoke Test Checklist

- [ ] Collector Service exists with Ready endpoints and expected OTLP ports.
- [ ] Application pods resolve collector DNS.
- [ ] OTLP protocol and TLS/authentication match server configuration.
- [ ] Test request traverses at least two services/pods.
- [ ] Trace context is injected/extracted at every hop.
- [ ] Trace ID remains consistent across the synchronous flow.
- [ ] Parent span IDs or span links reflect relationships accurately.
- [ ] Service names are stable and pod metadata is not substituted for `service.name`.
- [ ] Collector receives spans and exporter reports no errors.
- [ ] Storage writes succeed and Query reads traces cleanly.
- [ ] Test trace ID appears in Jaeger UI with expected spans.
- [ ] Environment, namespace, and version attributes are accurate.
- [ ] ConfigMap/Secret revisions match the release.
- [ ] Sampling, retention, resource limits, and replica counts fit the environment.
- [ ] Dashboards/alerts cover refused spans, exporter failures, queues, storage, and Query latency.
- [ ] Smoke test results recorded alongside the release record.

Verifying cross-pod trace flows requires confirming both in-application propagation and the OTLP path into Jaeger. Kubernetes Services, DNS, and pod readiness only confirm network routing; trace IDs, span IDs, and parent relationships prove operations are properly stitched together. After deployment, managing ConfigMaps, Secrets, Resource attributes, and per-environment overlays prevents config drift and data mixing. A repeatable smoke test from request to Jaeger Query provides concrete proof that a release works properly.
