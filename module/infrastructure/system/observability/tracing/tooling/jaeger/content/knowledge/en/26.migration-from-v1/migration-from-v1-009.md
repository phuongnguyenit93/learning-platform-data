# Migrating Kubernetes Deployments from Legacy Operator Configurations

The legacy Jaeger Operator managed Jaeger v1 through the `Jaeger` custom resource. Jaeger v2 is built on the OpenTelemetry Collector and uses the receiver, processor, exporter, and extension configuration model alongside the `OpenTelemetryCollector` resource managed by the OpenTelemetry Operator. Therefore, moving from the legacy operator to Jaeger v2 is a change in Kubernetes deployment and configuration model, not simply renaming a custom resource.

This guide walks through inventorying a Jaeger v1 deployment, mapping legacy settings to the OpenTelemetry Operator, standing up Jaeger v2 workloads in parallel, verifying end-to-end trace paths, and shifting traffic incrementally. The focus is on preserving trace queryability, controlling storage changes, and maintaining a clear rollback path.

## Objectives

After completing this lesson, you will be able to:

- Distinguish the legacy Jaeger Operator from the OpenTelemetry Operator.
- Inventory Kubernetes components and configurations currently used by Jaeger v1.
- Shift design from the `Jaeger` custom resource to `OpenTelemetryCollector`.
- Map storage, collectors, queries, agents, sampling, ingresses, and Pod resources.
- Deploy Jaeger v2 in a test environment and verify end-to-end traces.
- Migrate OTLP endpoints by service group and roll back when necessary.

## 1. Understanding the Differences Between the Two Operator Models

The legacy Jaeger Operator watches custom resources of kind `Jaeger` under the `jaegertracing.io` API group. From high-level specs in that resource, the operator provisions workloads and supporting resources for Jaeger v1. Depending on strategy, a Jaeger instance could be all-in-one or split into separate collector, query, agent, and ingester roles.

Jaeger v2 uses the OpenTelemetry Collector as its telemetry engine. Jaeger v2 configuration therefore follows the OpenTelemetry Collector structure:

- **Receivers** ingest traces, such as OTLP/gRPC and OTLP/HTTP.
- **Processors** process traces, such as `batch`, `memory_limiter`, or `tail_sampling`.
- **Exporters** write traces to storage, such as `jaeger_storage_exporter`.
- **Extensions** provide auxiliary capabilities like `jaeger_storage` and `jaeger_query`.
- **Service** wires components into pipelines and enables required extensions.

The OpenTelemetry Operator reconciles `OpenTelemetryCollector` resources, managing Deployments, DaemonSets, or other workloads according to the declared mode. Pod containers can run the Jaeger v2 image while the operator manages Kubernetes workload lifecycles.

| Aspect | Legacy Jaeger Operator | OpenTelemetry Operator with Jaeger v2 |
|---|---|---|
| Custom resource | `Jaeger` | `OpenTelemetryCollector` |
| API group | `jaegertracing.io` | `opentelemetry.io` |
| Core configuration | Jaeger v1 config and Jaeger CR-specific fields | OpenTelemetry Collector configuration |
| Trace ingest component | Jaeger Collector or Jaeger Agent | OTLP receiver in Jaeger v2 or OTel Collector |
| Processing component | Jaeger v1 pipelines and built-in configs | Receivers, processors, exporters, and extensions |
| Query | Jaeger Query service | `jaeger_query` extension in Jaeger v2 config |
| Storage | Storage fields in Jaeger CR and related configs | `jaeger_storage` extension, storage exporter, and Query config |
| Kubernetes management | Jaeger Operator provisions Jaeger v1 resources | OpenTelemetry Operator reconciles `OpenTelemetryCollector` |
| Config format | Jaeger v1 configuration | OpenTelemetry Collector YAML |

The legacy Jaeger Operator is deprecated and tied to Jaeger v1. To deploy Jaeger v2, use the OpenTelemetry Operator and follow both projects' documentation. Do not assume the legacy Jaeger Operator understands or manages Jaeger v2 configurations.

## 2. Do Not Migrate by Renaming the Custom Resource

A legacy resource typically looks like this:

    apiVersion: jaegertracing.io/v1
    kind: Jaeger
    metadata:
      name: jaeger-prod
      namespace: observability
    spec:
      strategy: production
      storage:
        type: elasticsearch
        options:
          es:
            server-urls: https://elasticsearch.observability.svc:9200
        secretName: jaeger-storage-auth
      collector:
        replicas: 2
      query:
        replicas: 2

This is a condensed example illustrating common config groups, not a complete manifest for every legacy Jaeger Operator version. Actual fields and structures must be inspected from live resources and your legacy CRD version.

You cannot simply change `apiVersion` to `opentelemetry.io/v1beta1` and `kind` to `OpenTelemetryCollector`. The two custom resources have distinct schemas and semantics. For example:

- `spec.strategy` in Jaeger v1 does not map 1:1 to `spec.mode` in `OpenTelemetryCollector`.
- `spec.storage` cannot be copied directly into Collector config; backends must be declared under `jaeger_storage`.
- `spec.collector` and `spec.query` must be translated into corresponding pipelines and workloads.
- Legacy sampling settings must move to wherever sampling actually runs—typically the SDK or a processor.
- Ingresses, routes, Services, RBAC, and auxiliary resources must be inspected and managed separately under the new model.

Use the legacy resource as an inventory input, then author fresh `OpenTelemetryCollector` and Kubernetes manifests. Never edit an existing CR into a different schema in place.

## 3. Inventorying Jaeger v1 Deployments Before Migrating

Before installing the new operator, gather details on active workloads. Read cluster and config-management state using authorized access only; avoid printing Secrets or private keys into terminal transcripts.

Useful inventory commands:

    kubectl get jaegers.jaegertracing.io -A
    kubectl get deployments,statefulsets,daemonsets,services -n observability
    kubectl get ingress -n observability
    kubectl get configmaps -n observability
    kubectl get pvc -n observability
    kubectl get pods -n observability -o wide

If the legacy operator runs in another namespace, inspect that namespace to record image versions and operator health. Save the active `Jaeger` CR manifests and any GitOps-managed resources. Never run `kubectl get secret -o yaml` to paste secret values into inventory documents.

Catalog items across these groups:

| Group | Details to Capture | Migration Questions |
|---|---|---|
| Versions | Jaeger Operator, Jaeger image, Kubernetes | Which Jaeger v2 and OpenTelemetry Operator versions are validated? |
| Topology | all-in-one, production, streaming; collector/query/agent/ingester | Which roles should be preserved, merged, or separated? |
| OTLP and receivers | Protocol, endpoint, port, TLS, auth | Will apps send straight to Jaeger v2 or through an OTel Collector gateway? |
| Storage | Backend type, URL, indices, retention, credentials | Is the backend compatible with Jaeger v2 and the data upgrade plan? |
| Sampling | Head sampling, remote sampling, tail sampling | Do sampling decisions live in SDKs or the Collector? |
| Query and ingress | UI, Query API, hostname, TLS, auth, allowlists | Do new access paths preserve legacy security policies? |
| Resources | Replicas, requests/limits, HPA, PDB, node affinity | Do new workloads have sufficient resources and resilience? |
| Secrets and volumes | Secrets, CAs, certificates, volume mounts, PVCs | How are secrets distributed and rotated in the new setup? |
| Observability | Metrics, alerts, dashboards, logs, SLOs | Which alerts must be migrated or rewritten? |
| Dependencies | Kafka, databases, ingress controllers, service mesh | Which neighboring components must change alongside Jaeger? |

In particular, record the Service DNS names and OTLP endpoints used by every application. This is the single most critical cutover point: if an app keeps sending to an old Service after legacy workloads are removed, traces will never reach Jaeger v2.

## 4. Mapping Jaeger v1 Config to the New Model

The table below gives a conceptual conversion map. Exact field details must be verified against the schemas of Jaeger v2, the OpenTelemetry Operator, and your backend.

| Legacy Configuration | Representation in New Model | Action Required |
|---|---|---|
| `kind: Jaeger` | `kind: OpenTelemetryCollector` | Create new CR under the OpenTelemetry API group |
| `strategy: allInOne` | One `OpenTelemetryCollector` running Jaeger v2 with needed components | Use `mode: deployment`; declare receiver, storage, query, and pipeline |
| `strategy: production` | Collector/Query workloads designed per role | Create one or more `OpenTelemetryCollector` CRs with matching configs; not a single-field swap |
| `strategy: streaming` | Collector, Kafka, and Ingester per needed topology | Redesign pipelines and Kafka flows; check Jaeger v2 component support |
| `storage.type/options` | `extensions.jaeger_storage.backends` | Migrate URLs, TLS, auth, indices, and backend-specific options |
| Storage exporter | `exporters.jaeger_storage_exporter` | Point `trace_storage` to the registered backend |
| Query storage | `extensions.jaeger_query.storage.traces` | Point Query to the same backend the exporter writes to |
| Collector replicas | `spec.replicas` on ingest workload | Evaluate load, queues, backend, and horizontal scaling |
| Query replicas | Jaeger v2 workload enabling Query extension | Separate if Query must scale or isolate independently from ingest |
| Jaeger Agent | OTel Collector agent/gateway or direct OTLP from SDK | Update endpoints and app configs; Jaeger v2 does not use the Jaeger Agent v1 model |
| Sampling | SDK sampler or `tail_sampling` processor | Determine sampling decision point and consistent trace routing |
| Ingress/Route | Kubernetes Service, Ingress, or Gateway | Recreate hostnames, TLS, auth, and policies |
| Storage secrets | `env` with `secretKeyRef`, Secret volumes, or secret manager | Migrate credentials and certificates securely |
| Pod resources | `spec.resources` and workload settings | Set requests/limits, autoscaling, and disruption budgets |
| Volume mounts | `spec.volumes` and `spec.volumeMounts` | Migrate CAs, certificates, config files, and required volumes |
| Config overrides | Jaeger v2 Collector YAML | Rewrite under receivers/processors/exporters/extensions/service |

### 4.1. Migrating the All-in-One Topology

For small environments, you can start with one `OpenTelemetryCollector` in `deployment` mode running Jaeger v2 with an OTLP receiver, storage extension, storage exporter, and Query extension inside the same process. This is easy to inspect during initial validation.

Do not treat an all-in-one Pod as a default production topology. As load grows, evaluate splitting collector and query, shared storage, and scaling behavior. The memory backend is suitable only for demos or brief verification.

### 4.2. Migrating the Production Topology

If Jaeger v1 ran multiple collector and query replicas, design corresponding workloads rather than forcing everything into one `OpenTelemetryCollector`. You can create separate CRs for ingestion and querying, each carrying tailored Jaeger v2 configuration.

When splitting workloads, ensure both reference a shared supported backend consistently. Query must read the exact storage Collector writes to. If Kafka or Ingesters are involved, verify your Jaeger v2 release supports those components and migrate topics, consumer groups, TLS, auth, and retention settings.

### 4.3. Replacing the Jaeger Agent

Jaeger Agent v1 typically ran near applications to receive SDK traces and forward them to Collectors. In the new model, applications send OTLP directly to Jaeger v2 or to an OpenTelemetry Collector deployed as a DaemonSet, sidecar, or gateway.

If a per-node agent is required, deploy an OpenTelemetry Collector in `daemonset` mode. Point the agent's exporter to the gateway or Jaeger v2 endpoint. Never try to construct a Jaeger Agent v2 by copying the legacy DaemonSet.

## 5. Installing the OpenTelemetry Operator and Checking CRDs

Before applying `OpenTelemetryCollector`, install your selected and tested OpenTelemetry Operator version. Installation may require `cert-manager` or webhook certificates; follow the instructions for your release.

Verify the Operator and CRDs:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io
    kubectl api-resources --api-group=opentelemetry.io

Proceed only when the Operator is Ready, CRDs are registered, and admission webhooks operate as required by the version. If the cluster uses GitOps or centralized CRD management, place Operator manifests under that same workflow.

Do not uninstall the legacy Jaeger Operator immediately after installing the OpenTelemetry Operator. Both operators can coexist during transition as long as they manage separate custom resources and workloads. However, prevent two operators from managing the same resource or overwriting the same Deployment, Service, or ConfigMap.

## 6. Creating a Test Jaeger v2 Instance

The example below creates a Jaeger v2 all-in-one instance backed by memory storage. Replace the image tag with a tested Jaeger v2 release. This example validates CRDs, the operator, OTLP, and Query; never use the memory backend in place of durable production storage.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2-canary
      namespace: observability
    spec:
      mode: deployment
      replicas: 1
      image: jaegertracing/jaeger:<jaeger-v2-version>
      ports:
        - name: query
          port: 16686
      config:
        extensions:
          jaeger_storage:
            backends:
              memstore:
                memory:
                  max_traces: 10000
          jaeger_query:
            storage:
              traces: memstore
            http:
              endpoint: 0.0.0.0:16686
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
            limit_percentage: 75
            spike_limit_percentage: 15
          batch:
            timeout: 5s
        exporters:
          jaeger_storage_exporter:
            trace_storage: memstore
        service:
          extensions: [jaeger_storage, jaeger_query]
          pipelines:
            traces:
              receivers: [otlp]
              processors: [memory_limiter, batch]
              exporters: [jaeger_storage_exporter]

Save as `jaeger-v2-canary.yaml` and apply:

    kubectl apply -f jaeger-v2-canary.yaml

Check status:

    kubectl get opentelemetrycollector jaeger-v2-canary -n observability
    kubectl get deployments,pods,services -n observability
    kubectl describe opentelemetrycollector jaeger-v2-canary -n observability

The Deployment and Service names created by the Operator depend on version conventions. Inspect actual names in the cluster instead of assuming a `-collector` suffix. Confirm the Service exposes required receiver and Query ports; `spec.ports` can declare extra Service ports per your installed Operator schema.

## 7. Migrating Storage and Data

Storage requires the deepest evaluation. Jaeger v1 and Jaeger v2 use different configuration models, and data compatibility depends on the backend and version. Never assume pointing Jaeger v2 at the same URL guarantees index, schema, and query compatibility.

Follow this procedure:

1. Identify active backend, version, indices/templates/schemas, retention, and size.
2. Read storage compatibility guidance for the target Jaeger v2 release.
3. Check whether data migration, new indices, or mapping updates are required.
4. Create backups/snapshots using backend-supported tools.
5. Restore backups in staging and test writes, queries, and retention.
6. Prefer separate storage or indices for canary runs if shared use is not confirmed safe.
7. Cut Query over to the new backend only after test data writes and reads succeed.

In Jaeger v2 config, backends are declared under `jaeger_storage.backends`. Both the storage exporter and Query must reference the exact same backend name:

    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
      jaeger_query:
        storage:
          traces: primary

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

This is an illustrative skeleton only. Add auth, TLS, indices, and options matching your backend schema and Jaeger version. Pass storage usernames/passwords or certificates through Kubernetes Secrets, never plaintext in ConfigMaps or Git.

Never delete old indices right after switching endpoints. Retain Jaeger v1 data per retention policies and investigation needs until formal confirmation that data has been migrated or is no longer required.

## 8. Migrating Sampling Configuration

Sampling can reside in the SDK or the Collector. When migrating from Jaeger v1, determine whether current policy uses head sampling, remote sampling, or tail sampling, and where its config lives.

- **Head sampling in SDK:** decides sampling at trace start. Migrate samplers, sampling ratios, and remote sampling endpoints to the matching SDK/collector configs.
- **Tail sampling in Collector:** decides after receiving trace spans. Use the `tail_sampling` processor if topology and version support it.
- **Remote sampling:** check whether applications rely on the Jaeger v1 remote sampling endpoint. Design endpoints and strategy delivery mechanisms compatible with active SDKs.

For distributed tail sampling, spans sharing a trace ID must route to the same decision node. Spreading spans randomly across multiple load-balanced gateways causes the sampler to see partial traces and decide erroneously.

Do not enable sampling in both the SDK and Collector without accounting for compounded effects. If the SDK drops 90% of traces before the Collector sees them, the tail sampler cannot recover dropped traces. Document effective sampling rates and test both successful and error traces.

## 9. Switching Application Endpoints and Network Policies

Once the Jaeger v2 canary is healthy, migrate a test group of applications to the new OTLP endpoint. Configure via environment variables:

OTLP/HTTP:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-canary-collector.observability.svc.cluster.local:4318
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

OTLP/gRPC:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-canary-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc

Service names are examples; check actual names via `kubectl get services`. When enabling TLS, use HTTPS or configure exporter TLS with proper CA/client certificates. Do not keep lab insecure settings when promoting to production.

Verify:

- NetworkPolicies permit applications to reach the new receiver.
- Services and EndpointSlices have Ready Pods.
- Internal DNS resolves the hostname properly.
- TLS SANs match the hostname and the CA is trusted by applications.
- OTLP protocol matches the declared port.
- W3C Trace Context propagates across HTTP/RPC so spans stay in one trace.

Do not update endpoints for all applications at once. Migrate group by group, verifying traces and monitoring exporter errors before expanding.

## 10. Migrating Query UI, Ingress, and Access Controls

The legacy Jaeger Operator may have generated Ingresses or Routes from the Jaeger CR and platform-specific annotations. In the new model, inventory and recreate proper access paths: internal Services, Ingresses, Gateway APIs, or reverse proxies.

Items to migrate:

- Hostnames and DNS records.
- TLS certificates, CA chains, and renewal policies.
- Authentication/authorization for the UI and Query API.
- NetworkPolicies, allowlists, and internal access restrictions.
- Service ports and path routing.
- CORS or proxy headers if used.
- Dashboards and internal links pointing to Jaeger UI.

Never expose Query UI or APIs to the public Internet merely because the new Service works. Queries can return sensitive span data. When sitting behind a reverse proxy, block direct access to Query ports so users cannot bypass authentication.

After migrating ingress, test browser UI, REST APIs, and gRPC Query if internal apps use it. The UI opening alone does not prove all query clients work.

## 11. Migrating Resources, Volumes, and Operational Policies

Fields like requests/limits, node selectors, affinity, tolerations, topology spread, security contexts, priority classes, and volume mounts may have been generated by the old operator from the Jaeger CR. Inspect each field and map it into `OpenTelemetryCollector` specs or separate Kubernetes manifests.

`OpenTelemetryCollector` supports fields for image, mode, replicas, resources, env, volumes, and volumeMounts depending on CRD version. Read your installed CRD schema to confirm supported fields; do not copy legacy Jaeger CR fields into the new spec.

Policies to preserve:

- Resource requests/limits to prevent Pod contention.
- Readiness/liveness/startup probes tuned for startup times and backends.
- PodDisruptionBudgets and node upgrade strategies.
- Least-privilege ServiceAccounts and RBAC.
- NetworkPolicies across applications, Collectors, Query, and storage.
- Secret volumes for CAs, certificates, and auth configs.
- Autoscaling on meaningful metrics; avoid CPU-only scaling when storage is the bottleneck.
- Alerts for exporter failures, queue saturation, dropped spans, storage latency, and Pod restarts.

If converting a legacy Jaeger Agent DaemonSet into an OTel Collector DaemonSet, inspect `nodeSelector`, tolerations, `hostNetwork`/`hostPort`, resources, and Kubernetes metadata permissions. Never carry over `cluster-admin` or host access privileges if the new workload does not require them.

## 12. Pre-Cutover Verification

Validation must follow a trace from the application through to Query:

    Test application
        |
        | OTLP
        v
    Jaeger v2 Service
        |
        v
    OTLP receiver
        |
        v
    Processor
        |
        v
    jaeger_storage_exporter
        |
        v
    Storage
        |
        v
    jaeger_query
        |
        v
    UI / Query API

Send test traces with a recognizable `service.name`, stable operation names, and at least one child span. Record the trace ID for querying afterward.

Check step by step:

1. Application connects to the right OTLP endpoint without TLS/auth errors.
2. Receiver ingests spans without decode or handshake errors.
3. Processors run without dropping spans unexpectedly.
4. Exporter writes cleanly to backend.
5. Query reads from that same backend.
6. Trace ID is found in Query/UI.
7. Root span, child spans, parent IDs, timestamps, statuses, and resource attributes are accurate.
8. Across two services, both share the same trace ID without broken propagation.
9. Traces remain queryable after flush/batch windows; with durable storage, test across controlled staging restarts.

Never treat Pod Running status or "listening" logs as end-to-end proof. If a trace is missing, pinpoint the first failing hop via logs, metrics, Service endpoints, and storage health.

## 13. Cutover by Service Group

Once the canary meets criteria, migrate applications in waves. For each wave, record the service list, old endpoint, new endpoint, change timestamp, and owner.

One cutover cycle includes:

1. Choose a low-risk application group and verify OTLP exporter configs.
2. Switch endpoints to Jaeger v2 or the new OTel gateway.
3. Restart/roll out applications per the owning team's process.
4. Issue business requests and verify traces appear in the new backend.
5. Monitor export errors, dropped spans, queues, CPU, memory, and storage.
6. Proceed to the next wave only after the current group remains stable through the agreed observation period.
7. After all applications migrate cleanly, keep the legacy system ready for rollback for the agreed retention window.

If switching endpoints via service mesh or DNS, document TTLs, route weights, and revert steps. Ensure zero applications still point to the old Service before deleting Jaeger v1.

## 14. Stop Conditions and Rollback

Halt cutover if any of these occur:

- Traces fail to reach the receiver or span loss breaches agreed thresholds.
- Persistent exporter failures, monotonically growing queues, or storage write rejections.
- Query cannot find sent traces even though the receiver confirms ingestion.
- Broken parent/child hierarchies or trace context across services.
- CPU, memory, restarts, or latency breach SLOs.
- TLS, authentication, ingress, or NetworkPolicies expose endpoints or block legitimate traffic.
- Incompatible storage schemas/indices or risk of corrupting Jaeger v1 data.
- Inability to verify legacy data access or restore backups.

Application rollback typically points the OTLP endpoint back to the legacy Jaeger v1 Service or restores pre-cutover routes/weights. Next, send new traces through the old endpoint and verify Query. Do not check old traces alone, as previously stored data stays queryable even while new ingestion fails.

If storage schemas or indices changed, rolling back binaries does not revert data modifications. Execute the tested restore plan; never delete new indices or run reverse migrations without assessing impact.

Retain Jaeger v1 and legacy storage until:

- All applications have switched endpoints.
- New traces write and query reliably on Jaeger v2.
- Dashboards, alerts, and access controls have migrated.
- Zero clients still rely on legacy remote sampling or Query endpoints.
- Observation windows and retention requirements allow retiring the legacy stack.

## 15. Removing the Legacy Operator and Jaeger v1 Resources

Only remove the legacy operator after confirming zero `Jaeger` custom resources remain for it to reconcile and zero production workloads depend on resources it created.

Before removing:

1. Check all `Jaeger` custom resources across the cluster.
2. Check legacy Deployments, Services, Ingresses, ConfigMaps, Secrets, PVCs, and ServiceAccounts.
3. Confirm zero applications use the legacy OTLP endpoint.
4. Confirm zero clients or dashboards rely on the legacy Query UI.
5. Archive manifests and evidence needed for auditing/rollback.
6. Determine whether legacy CRDs can be deleted or must be retained during an archive window.

Never delete CRDs just to tidy the cluster while custom resources or controllers still rely on them. Deleting a CRD deletes all objects of that kind and breaks management. Removing the operator, CRDs, and workloads are distinct actions; execute them in approved sequence.

## 16. Migration Checklist

| Item | Complete When |
|---|---|
| Inventory | Recorded versions, topologies, endpoints, storage, sampling, ingress, and dependencies |
| Operator | OpenTelemetry Operator is Ready, CRDs and webhooks operate |
| Configuration | Jaeger v2 config uses accurate receivers, processors, exporters, extensions, and pipelines |
| Storage | Compatible backend, auth/TLS working, backups/retention verified |
| Query | `jaeger_query` reads the right backend; UI/API have auth and TLS |
| Agent | Replaced Jaeger Agent pattern with direct OTLP or OTel Collector agent/gateway |
| Sampling | Policies migrated to right tier and tail sampling routes by trace |
| Kubernetes | Services, Ingresses, resources, volumes, RBAC, PDBs, and NetworkPolicies verified |
| Canary | End-to-end test traces queryable with accurate span trees |
| Cutover | Applications migrated in waves, errors monitored, rollback endpoint available |
| Decommission | Zero workloads or clients depend on legacy Jaeger Operator v1 |

## References

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — Jaeger v2 deployment patterns.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — OpenTelemetry Collector-style configuration.
- [Jaeger Operator repository](https://github.com/jaegertracing/jaeger-operator) — Deprecated status of the legacy Jaeger Operator and Jaeger v1 support info.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — Installing and operating the OpenTelemetry Operator.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — Declaring `OpenTelemetryCollector` on Kubernetes.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — Receivers, processors, exporters, extensions, and pipelines.
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — Propagating trace context across services.
- [Kubernetes - Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRDs and custom resources.
- [Kubernetes - Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling out and managing Deployments.