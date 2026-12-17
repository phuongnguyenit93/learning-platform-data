# Mapping the Multi-Role v2 Binary to v1 Binaries and Images

Jaeger v1 and Jaeger v2 differ in how processes are packaged and structured. In v1, production deployments typically combined multiple binaries or containers by role, such as agent, collector, query, and ingester; there was also an all-in-one image for small or test environments. Jaeger v2 shifts to a single Jaeger program built on the OpenTelemetry Collector, where capabilities are enabled and wired together through component and pipeline configurations. Therefore, migrating from v1 to v2 requires mapping roles, configurations, images, storage, and deployment topologies.

Crucially, a v2 image is not a retagged v1 image. Binaries, entrypoints, configuration schemas, bundled components, telemetry pipelines, and query/storage initialization can all differ. Likewise, having a single v2 binary does not mean every role must run in the same pod. You can deploy multiple instances of the same v2 image with different configuration files to separate ingest, query, or other pipelines as needed.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module. It helps identify v1 roles and images, understand the single-binary multi-component model of v2, map responsibilities across the two generations, verify image/configuration compatibility, design Kubernetes topologies, and execute safe canaries and rollbacks.

## 1. The Process Model of Jaeger v1

Jaeger v1 provides multiple binaries with distinct roles. A deployment may run these roles in separate containers or combine several functions inside an all-in-one image.

| v1 Binary/Role | Primary Responsibility | Typical Topology Placement |
|---|---|---|
| jaeger-agent | Receives spans from applications via supported Jaeger protocols and forwards them to collectors | Sidecar or DaemonSet on nodes |
| jaeger-collector | Receives spans, processes them, and writes to storage or Kafka as configured | Ingest deployment |
| jaeger-query | Queries traces/metadata from storage and serves the Query API/UI | Query deployment |
| jaeger-ingester | Reads data from Kafka and writes to storage | Consumer deployment |
| all-in-one | Bundles multiple Jaeger functions in one process/image for simple setups | Local development, demo, small tests |

Binary names reflect v1's role-based packaging. In distributed deployments, each role can scale and upgrade independently. Agents sit close to applications to shorten telemetry hops; collectors scale with ingest; queries scale with users and query load; ingesters scale with Kafka partitions and storage write throughput.

### 1.1. Agent

Jaeger Agent v1 typically receives data via legacy Jaeger protocols, commonly Thrift over UDP and other transports depending on release. The agent forwards spans to collectors. It is not a long-term trace store and does not host the Query UI.

In newer OpenTelemetry-based systems, applications usually send OTLP directly to a Collector or gateway. When moving to v2, do not merely rename an agent into a Jaeger v2 pod. Decide whether to retain legacy protocols through compatible receivers or migrate instrumentation and transports to OTLP.

### 1.2. Collector

Jaeger Collector v1 receives spans, performs required processing, and writes data to the storage backend. In Kafka-backed architectures, collectors can publish spans to Kafka rather than writing directly; ingesters then consume Kafka and write to storage.

Collector is an ingest role, not a query server. Separating collectors from query allows scaling for ingest throughput without scaling UI/API proportionally.

### 1.3. Query

Jaeger Query v1 reads traces from storage and serves the user interface and Query API. Query is not an OTLP ingestion component for writing spans. In production, query is typically placed behind an access-controlled Service/Ingress.

### 1.4. Ingester and Kafka

In Kafka-based topologies, collectors push spans into topics while ingesters consume topics and write to storage. Kafka acts as a buffer between ingest and storage, absorbing bursts and decoupling load. However, Kafka does not replace queryable storage itself; Query still needs a Jaeger-supported storage backend.

When using ingesters, monitor consumer lag, partitions, Kafka retention, deserialization errors, and storage writes. During migration, decide whether to keep Kafka or adopt another pipeline; do not assume v2 automatically reads the topics or message formats of every v1 deployment.

### 1.5. All-in-one

All-in-one v1 bundles multiple roles to reduce process count and simplify setup. It is convenient for demos or local development, but does not inherently provide production-grade availability, capacity, or storage durability.

A v1 all-in-one image is not equivalent to a v2 all-in-one configuration. V2 uses component configurations and pipelines; you must inspect which receivers, processors, exporters, query/storage extensions, and backends are enabled in the actual config.

## 2. The Multi-Component Single-Binary Model of Jaeger v2

Jaeger v2 is built on the OpenTelemetry Collector. Instead of shipping separate Jaeger binaries per role like agent, collector, query, and ingester, v2 provides one Jaeger program capable of instantiating components bundled in the distribution.

Components are wired via configuration:

- Receivers ingest telemetry, such as OTLP.
- Processors handle batching, filtering, transformation, or other steps supported by the distribution.
- Exporters send traces to storage or downstream systems.
- Extensions provide shared capabilities such as health checks, storage integration, or Jaeger query components.
- Service pipelines declare which receivers, processors, and exporters participate in a trace flow.

Component names, support status, and configuration schemas depend on the Jaeger v2 release. Not every component in OpenTelemetry Collector Contrib is automatically included in the Jaeger distribution.

### 2.1. One Binary Does Not Mean One Role Only

You can run the same Jaeger v2 image across multiple deployments:

~~~text
jaeger-v2 image
  ├── ingest instance: receiver + processors + storage exporter
  ├── query instance: query components + storage access
  ├── gateway instance: receiver + processors + OTLP exporter
  └── all-in-one instance: ingest + query + storage components per config
~~~

This is a logical role diagram, not a list of commands or default configs. Each instance needs a configuration file matching the components inside the binary and the deployment objective. A query-only instance does not need to open OTLP ingest if unused; an ingest-only gateway does not need to expose Query UI if it does not serve queries.

### 2.2. Components and Pipelines Replace Separate Binaries

In v1, roles were usually selected via distinct binaries or images. In v2, configuration determines which components initialize and which pipelines run.

Conceptual ingest flow example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  # Storage exporter matching the chosen Jaeger v2 release.

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [<storage-exporter>]
~~~

This configuration snippet explains how components connect, not a complete ready-to-deploy file. Replace the exporter placeholder with a component present in your Jaeger v2 distribution, configure storage accordingly, and declare extension/query components per the release documentation.

### 2.3. Separating Roles with Multiple Configurations

To separate ingest and query, you can run multiple Deployments from the same image while mounting different config files. For example:

- Ingest Deployment enables only receivers, processors, and storage exporters.
- Query Deployment enables components serving the Query API/UI and storage access.
- Gateway Deployment receives OTLP, processes or routes spans, and exports to Jaeger ingest.
- Staging all-in-one Deployment enables both ingest and query for testing.

Specific separation mechanisms must match the release's component model. Do not just mount different configs while keeping all ports/probes/Services from an old chart; each role needs appropriate endpoints, health checks, and resource settings.

## 3. Role-by-Role Comparison: v1 vs. v2

| Aspect | Jaeger v1 | Jaeger v2 |
|---|---|---|
| Primary packaging | Multiple role-based binaries and an all-in-one image | One Collector-based Jaeger program with configurable components |
| Ingest | v1 agent/collector and release receivers | Receivers in Collector-based pipelines |
| Processing | Built-in collector processing and corresponding extensions | Processor components in pipelines |
| Storage write | Collector or ingester writes to storage | Exporter/storage integration in pipelines |
| Query | `jaeger-query` binary | Query components/extensions inside the v2 program |
| Kafka | Collector can publish, ingester consumes | Used only if required receivers/exporters exist in distribution or are deployed separately |
| Configuration | Role-specific v1 flags, env vars, and configs | Collector-style YAML with component IDs and service pipelines |
| Image | Per-binary/role images or all-in-one | Jaeger v2 image containing the multi-component program |
| Scaling | Scale each binary/role independently | Scale deployments running the same image with role-specific configs |
| Health/metrics | v1 binary-specific endpoints and flags | Internal telemetry and health components per v2 config |
| Extensibility | Depends on binary, plugins, and release | Based on components packaged in the Jaeger/Collector distribution |

The most important difference lies in the runtime and configuration model. You cannot take a v1 config file, drop it into a v2 image, and expect it to run as before. You must convert it according to component and pipeline semantics.

## 4. Mapping v1 Roles to v2 Architecture

Not every v1 role has a direct 1:1 v2 binary equivalent. Migration must map responsibilities rather than file names.

| v1 Role | Responsibility to Preserve | v2 Migration Direction |
|---|---|---|
| jaeger-agent | Receive spans near apps and forward | Use OTLP SDK to Collector/Jaeger receiver; or compatible receiver if release supports legacy protocol |
| jaeger-collector | Receive, process spans, write storage | Configure receiver + processor + storage exporter |
| jaeger-query | Query traces and serve UI/API | Enable appropriate query components/extensions and configure storage access |
| jaeger-ingester | Read Kafka and write storage | Use Kafka receiver/export pipeline if distribution supports it; otherwise maintain a separately managed compatible bridge/consumer |
| all-in-one | Combine ingest/query for small environments | Enable needed components in the same v2 program, if release and storage permit |

### 4.1. Agents Do Not Always Need a Jaeger Pod Replacement

If applications already use the OpenTelemetry SDK, they can send OTLP directly to a Collector gateway or Jaeger v2 receiver. If local buffering, resource detection, or tail sampling is needed, an OpenTelemetry Collector agent/gateway may be the right layer.

If applications still emit only Jaeger v1 protocols, verify compatible receivers in your Jaeger v2 release or deploy a bridge. Do not assume all legacy protocols—especially UDP/Thrift transports—have identical support across versions.

### 4.2. Collector Converts into a Pipeline

Translate v1 ingest settings into receivers, processors, and exporters in v2. Explicitly define:

- Ingestion protocols.
- Authentication/TLS.
- Batching and memory limiter.
- Sampling/filtering.
- Resource/attribute processing.
- Storage exporter.
- Retry/queue behavior.
- Metrics and health extensions.

Do not stop at changing endpoints. Verify sampling, retry, queue, and acknowledgement semantics because differences here can change how many traces are saved.

### 4.3. Query Lives in the Same Program but Can Deploy Separately

v2 Query uses query components aligned with the Jaeger release and storage backend. You can isolate query in its own deployment to scale and protect the UI/API. Check storage access, query ports, authentication proxies, TLS, and health endpoints.

Do not expose a query service on an ingest deployment if unnecessary. Separating write and read privileges reduces blast radius.

### 4.4. Ingester and Kafka Require Separate Migration

If v1 uses Kafka, inventory topics, partitions, message encoding, consumer groups, offsets, retention, lag, and storage writers. Verify whether your v2 distribution includes the required Kafka receiver/exporter. If not, retain a compatible consumer/bridge during transition or migrate to a supported buffering architecture.

Do not switch consumer groups or delete topics mid-migration without confirming offsets and unconsumed data. Expired Kafka retention can lose data waiting to be written to storage.

## 5. Comparing Binaries and Container Images

A binary is the executable program; a container image bundles that binary with libraries, entrypoints, filesystem layout, and runtime metadata. Changing an image alters much more than the application version string.

### 5.1. Role-Specific v1 Images

A v1 environment may use separate images for agent, collector, query, ingester, or all-in-one. Image tags and registry paths depend on the release, publisher, and packaging. Some deployments build custom internal images or inject plugins.

When inventorying, record:

- Registry/repository.
- Image tag and digest.
- Executed binary/command.
- Args and environment.
- Mounted configs.
- Exposed ports.
- Entrypoint and user.
- Additional plugins or extensions.

Do not infer role solely from the Kubernetes Deployment name; verify actual commands/args and images.

### 5.2. Multi-Component v2 Image

The Jaeger v2 image contains the Collector-based Jaeger program. Configuration determines which components start. The same image can back multiple deployments with different configs.

This reduces the number of distinct images to manage, but raises the importance of config review. Even with the right image version, a pod can boot into the wrong role if the wrong config file is mounted, components are missing, or pipeline declarations are invalid.

### 5.3. Never Retag a v1 Image into v2

Avoid practices such as:

- Retagging a v1 image with a v2 tag.
- Swapping the image in a manifest while leaving old commands/args intact.
- Keeping a v1 ConfigMap and merely renaming the file.
- Retaining old probes/ports without verification.
- Assuming v1 and v2 share identical entrypoints.
- Copying v1 plugin binaries into a v2 image without checking ABI/API compatibility.

Image tags are merely reference labels. Check digests, version output, labels, and SBOMs if available. Pin digests in production to prevent unexpected tag mutations.

### 5.4. Inventorying Images Before Migration

Fetch images from running pods:

~~~bash
kubectl get pods -n observability \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'
~~~

Inspect commands and args:

~~~bash
kubectl get deployment <deployment-name> -n observability -o yaml
~~~

Combine with Helm release values/manifests or GitOps sources to locate configuration origins. Do not rely solely on `kubectl get pods`, as it does not reveal full ConfigMap/Secret references or deployment history.

## 6. Comparing v1 and v2 Configuration

### 6.1. v1 Configuration

v1 often combines command-line flags, environment variables, config files, and per-binary storage settings. Flags vary among agent, collector, query, and ingester. A valid collector flag is not necessarily valid for query.

Collect each role's config separately, including:

- Storage backend and credentials.
- Receiver protocols/ports.
- Kafka settings.
- Sampling strategy.
- Query settings.
- TLS/authentication.
- Logging/metrics.
- Resource limits.
- Service discovery.

### 6.2. v2 Configuration

v2 uses Collector-style configuration with component sections and service pipelines. Configs typically describe:

- extensions.
- receivers.
- processors.
- exporters.
- connectors if supported by the distribution.
- service.extensions.
- service.pipelines.

Jaeger v2 query/storage components have release-specific schemas. Read versioned docs and sample configs for the exact binary. Do not assume every upstream Collector extension is bundled in the Jaeger image.

### 6.3. Mapping Flags to Config

Build a mapping table instead of auto-translating flag names:

| v1 Configuration | v2 Concept to Identify |
|---|---|
| Collector receiver flags | Receiver component and protocol |
| Collector queue/batch flags | Processor/exporter queue configuration |
| Sampling strategy file | Supported sampling component/configuration |
| Storage flags | Storage extension/exporter and backend settings |
| Query flags | Query component, HTTP endpoint, and storage mapping |
| TLS flags | TLS/authentication config on receiver/exporter/query |
| Metrics flags | Internal telemetry/Prometheus reader or endpoint |
| Kafka producer/consumer flags | Kafka receiver/exporter or compatible bridge |

Verify semantics for each mapping rather than looking for similarly named keys. If v2 lacks a matching feature in its distribution, document the gap and decide on an alternative.

### 6.4. Do Not Copy v1 YAML Verbatim

v2 YAML structure differs from v1 configurations. Migration requires rebuilding pipelines, component IDs, and service references. If a component is declared but omitted from service pipelines/extensions, it may never initialize or receive data as intended.

Use config validation, startup logs, and smoke tests to confirm. Do not treat successful YAML parsing as proof of a valid pipeline.

## 7. Comparing Ports, Protocols, and Traffic Flows

v1 roles can open different ports. For example, agent typically accepts Jaeger Thrift over UDP; collector can accept Jaeger Thrift, gRPC, or other configured protocols; query serves the HTTP UI/API. Exact ports vary by release and flags.

v2 commonly uses OTLP receivers over gRPC/HTTP when enabled. Standard OTLP ports are 4317 for gRPC and 4318 for HTTP, but verify actual listeners and Services. Query ports also follow release configuration.

| Flow | v1 | v2 to Verify |
|---|---|---|
| Application → ingest | Agent or legacy collector protocol | OTLP receiver or supported legacy receiver |
| Agent → collector | Jaeger protocol/transport | Can be replaced by OTLP to a gateway |
| Collector → storage | Storage writer or Kafka producer | Storage exporter or exporter to buffer |
| Browser → query | jaeger-query HTTP/UI | Query component endpoint |
| Kafka → storage | jaeger-ingester | Kafka receiver/bridge and storage exporter if present |
| Prometheus → process | Role-specific metrics endpoint | Internal telemetry endpoint per config |

Do not open all v1 ports on v2 just to keep old manifests unchanged. Every Service and NetworkPolicy must reflect active protocols. When moving from UDP to OTLP/gRPC, verify load balancers, meshes, and firewalls support the new transport.

## 8. Comparing Storage and Query Compatibility

Storage requires its own migration plan. v1 and v2 may target the same backend type, yet you must never assume schemas, index templates, aliases, retention, or query behavior are identical.

Verify:

- Backend type and version.
- Index/table naming.
- Mappings/schemas.
- Templates and lifecycle policies.
- Storage plugins/extensions.
- Query API behavior.
- Retention and archiving.
- Backup/restore.
- Credentials and TLS.
- Data migration requirements.

Even if release docs state v2 can read the same backend/indices, test in staging with both old and new traces. If schemas change, follow supported migration procedures; do not let v1 and v2 write into the same index simultaneously unless confirmed safe.

### 8.1. Separating Write Path and Query Path

v2 ingest and query can be deployed separately, provided both reference compatible storage. A Query deployment can report Ready yet return empty searches if storage config is wrong. An ingest deployment can accept spans while its exporter fails to write to the backend.

Test both write and read paths with a known TraceId.

### 8.2. Historical Data

Before cutover, determine whether historical traces must remain queryable in the v2 UI. If required, verify schema compatibility and query behavior. If direct reading is unsupported, plan backend-level archiving/restoring or data migration.

Do not delete v1 storage merely because v2 is receiving new traces. Retain historical data per retention and compliance policies until queries and backups are verified.

## 9. When to Keep Multiple Roles vs. Combine Them?

A multi-component binary does not force every component into one process. Choose topology based on load, fault isolation, security boundaries, and pipeline state.

| Criterion | Combined Components | Separate Deployments |
|---|---|---|
| Small scale / staging | Easy to deploy and manage | Can introduce unnecessary overhead |
| Asymmetric ingest and query load | Scale together, risk CPU/memory contention | Scale independently |
| Fault isolation | Process crash affects multiple capabilities | Better failure containment |
| Security | One pod handles both ingest and query | Isolates network/auth and permissions |
| Config complexity | One large config | Multiple smaller configs requiring synchronization |
| Resource sizing | Hard to tune per workload | Tuned individually |
| Upgrades | Single release impacts everything | Can roll out per role |
| Operational overhead | Fewer Deployments | More Services/configs |

A production topology can use the exact same v2 image for ingest and query while deploying them as two separate Deployments. This keeps image consistency while isolating scaling and access permissions.

## 10. Designing Kubernetes for Migration

### 10.1. Pre-Change Inventory

List all v1 resources:

- Deployments/StatefulSets/DaemonSets.
- Containers and image digests.
- Services, ports, and selectors.
- ConfigMaps/Secrets.
- Ingress/Gateway.
- ServiceAccounts/RBAC.
- NetworkPolicies.
- PersistentVolumes/PVCs.
- HPA/PDB/affinity.
- Kafka topics/consumer groups.
- Storage indices/templates/policies.
- Prometheus scrape targets and dashboards.

Document owners, traffic direction, replicas, resource requests/limits, and SLOs for each role.

### 10.2. Standing Up v2 in Parallel

Create a dedicated namespace or release name for v2. Use a separate storage/index namespace or staging backend to prevent collisions during testing. Pin the v2 image, declare components explicitly, and expose separate canary endpoints.

Do not switch a v1 Service selector to v2 pods before verifying readiness, protocols, and storage. Shifting selectors prematurely sends legacy traffic to incompatible receivers.

### 10.3. Services and Routing

Create separate Services as needed:

- `jaeger-v2-otlp` for ingest.
- `jaeger-v2-query` for UI/API.
- `jaeger-v2-metrics` internally for Prometheus.

Names are examples only. Ports/targetPorts must come from actual config. Do not point a single Service selector at both v1 and v2 pods if their protocols or configs differ.

### 10.4. Resources and Probes

Set distinct requests/limits for ingest vs. query. Ingest is driven by span rate, batching, memory limiter, and exporter latency; query is driven by search patterns, time ranges, storage latency, and concurrency.

Readiness must reflect that traffic-serving components are ready. Liveness should not restart processes solely due to temporary storage slowdowns if the process remains healthy and retries. Set `terminationGracePeriodSeconds` to match shutdown/queue behavior.

### 10.5. Network Policies

Only permit:

- Applications/Collectors sending to ingest endpoints.
- Prometheus scraping metrics endpoints.
- Authorized users/gateways accessing query endpoints.
- Jaeger v2 connecting to storage/Kafka as needed.
- Admin automation accessing Kubernetes API within necessary scope.

Separate query access from ingest access if required by your threat model.

## 11. Role-by-Role Migration Plan

### Phase 1: v1 Inventory

Collect images, binaries, args, configs, ports, protocols, storage, Kafka, sampling, and traffic. Archive rendered manifests/values for reference.

### Phase 2: Design the v2 Component Map

For each v1 role, map the corresponding receiver, processor, exporter, extension, or bridge. Note components absent from the Jaeger v2 distribution and decide whether to use another Collector distribution or a separate compatibility service.

### Phase 3: Standardize Telemetry

Prioritize OTLP for OpenTelemetry applications. Where apps still emit only legacy Jaeger protocols, designate compatible receivers or bridges. Do not cut over all services at once.

### Phase 4: Deploy v2 in Staging

Deploy v2 against test storage with version-controlled config and full metrics. Send canary traces from representative client types.

### Phase 5: Verify Storage and Query

Confirm new traces are written, historical traces are queryable if required, Query API/UI and service metadata function, and check sampling, dependency data, and retention.

### Phase 6: Canary Traffic

Route a pilot service group or traffic slice to OTLP/v2. Monitor receiver accepted/refused, exporter sent/failed, queues, storage writes, query latency, and trace completeness.

### Phase 7: Expand Group by Group

Expand by service/domain while keeping v1 endpoints for unmigrated groups. Avoid indefinite dual-write, which increases cost and risks duplicate traces or sampling discrepancies.

### Phase 8: Decommission v1

Only shut down v1 agent/collector/query/ingester when no clients, consumer groups, dashboards, or automations remain dependent. Retain old images/configs/manifests in artifact stores along with rollback docs per retention policy.

## 12. Functional Equivalence Testing

Do not check pod Readiness alone. Compare observed results between v1 and v2 using identical workloads.

| Capability | Test Evidence |
|---|---|
| Ingest | OTLP/legacy test spans accepted by receiver |
| Sampling | Retained trace rate matches policy |
| Span structure | Parent/child, links, and events are accurate |
| Service metadata | Services/operations appear accurately in Query |
| Storage | Traces persist across restarts per durability design |
| Query | Search by TraceId, service, operation, and time range |
| Dependencies | Service dependencies accurate if deployment uses dependency data |
| Errors | Exceptions/status retained per policy |
| Security | TLS/authz and network boundaries enforced |
| Metrics | Accepted/refused/sent/failed metrics observable |
| Performance | Ingest throughput and query latency meet targets |
| Retention | Data expires per defined policy |

### 12.1. Using Canary TraceIds

Generate test workloads with known TraceIds, fixed span counts, and stable operation names. Send the exact scenario through v1 and v2 in staging. Compare span counts, service names, timestamps, status, and attributes.

If sampling differs, pin the policy during tests or explicitly document expectations. Do not compare raw trace counts when sampling or configuration differs.

### 12.2. Checking Duplicates and Dual-Write

If sending the same trace to both v1 and v2, each backend may store a copy. Inspect client/exporter retries and fan-out to avoid mistaking duplicates for double trace generation. Do not dual-write into the same storage/index without confirming semantics.

### 12.3. Failure Testing

In staging, test:

- Brief v2 receiver outage.
- Slow or unavailable storage.
- Collector/Jaeger pod restart with active backlog.
- Invalid certificate or auth credentials.
- Near-full queue.
- Elevated query load.
- Rolling out v2 while ingest continues.

Record accepted/refused counts, exporter failures, backlog depth, data loss, and recovery time.

## 13. Cutover and Rollback

### 13.1. Pre-Cutover

- Complete v1 inventory and v2 component map.
- Verified backup/restore.
- Pinned config and image digests.
- Dashboards/alerts ready for v2.
- Successful canary.
- Assigned owner and change window.
- Clear rollback criteria.
- Plan for traces still buffered in queues/Kafka.

### 13.2. Phased Cutover

Move service groups to the v2 OTLP endpoint incrementally. Keep v1 routes for unmigrated services. Monitor traffic and error rates on both sides. Do not delete v1 Services/Deployments immediately after canary success.

### 13.3. Rollback Criteria

Roll back if any predefined trigger fires:

- Receiver refused rate exceeds threshold.
- Exporter failures/queue backlog fail to recover.
- Trace completeness drops.
- Query API/UI errors or latency breach SLO.
- Storage schema/write failures occur.
- Authentication or isolation misbehavior.
- Resource consumption exceeds capacity without safe scaling.

### 13.4. Executing Rollback

- Repoint clients/gateways back to the retained v1 endpoint.
- Restore routing/Service selectors per change plan.
- Keep the v2 deployment briefly to gather logs if safe.
- Verify v1 resumes receiving traces.
- Handle queued/Kafka offsets and data already sent to v2.
- Do not blindly roll back storage schemas.
- Record test TraceIds and the impacted time window.

Rolling back an image does not reverse storage migrations or written data. Maintain a separate plan for indices/schemas and newly ingested data during cutover.

## 14. Troubleshooting v1/v2 Differences

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| v2 image fails to start with v1 config | Different config schema and entrypoint | Use Collector-style config matching the release |
| Pod runs but receives no traces | Receiver disabled or wrong Service port | Check receivers, pipelines, and targetPort |
| Legacy apps fail to send | v1 protocol not enabled/supported | Verify legacy receiver or migrate to OTLP |
| Traces received but not stored | Wrong exporter/storage component or backend error | Inspect exporter logs and storage health |
| Query misses new traces | Wrong query storage mapping or write path error | Check both ingest and query storage configs |
| Kafka lag grows after migration | Incompatible consumer/receiver or under-provisioned | Check topic, format, consumer group, and lag |
| Sampling differs from v1 | Different policy/semantics | Compare configs and test TraceIds |
| Metrics disappear | Different internal telemetry config or scrape endpoint | Check metrics endpoint and labels |
| Helm upgrade starts pods but probes fail | Old probes invalid | Use v2-compatible health endpoints |
| Dual-write creates duplicate traces | Two pipelines writing the same trace | Check fan-out and storage isolation |
| Rollback fails to restore queries | Storage schema already changed | Execute separate restore/migration plan |

### 14.1. Inspecting Images and Commands

~~~bash
kubectl get pods -n observability \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image'

kubectl get deployment <name> -n observability -o yaml
kubectl describe pod <pod> -n observability
kubectl logs <pod> -n observability
~~~

Verify image digests, commands, args, ConfigMap mounts, environment variables, and container ports. Inspect startup logs to confirm which config file loaded and which components initialized.

### 14.2. Inspecting Pipelines

Inspect the rendered/mounted v2 config and confirm receivers, processors, and exporters are listed in service pipelines. Verify component IDs match between declarations and references. Check logs for missing components or invalid config schemas.

### 14.3. Inspecting Storage

Verify backend endpoints, credentials, TLS, schema/index templates, and query mappings. If v1 and v2 share a backend, confirm compatibility before letting both write simultaneously.

## 15. Example Component Map for an Environment

Suppose a v1 system has:

- Node agents receiving Thrift UDP.
- Collector Deployment writing to Elasticsearch.
- Query Deployment serving the UI.
- Some collectors publishing to Kafka with ingesters writing to storage.

A target component map might be:

| Current Flow | v2 / Bridge Approach |
|---|---|
| OpenTelemetry app → agent | App sends OTLP to OTel Collector agent/gateway or supported receiver |
| Legacy Jaeger client → agent | Keep compatible bridge/receiver until client migrates to OTLP |
| Collector → Elasticsearch | Jaeger v2 receiver + processors + storage exporter |
| Query → Elasticsearch | Jaeger v2 query components with matching storage mapping |
| Kafka → ingester → storage | Kafka receiver/export pipeline if supported by distribution; otherwise maintain separate bridge |

This is an architectural example, not a universal template. Before deploying, verify component availability, protocol support, and storage compatibility for your specific Jaeger release.

## 16. Operational Principles

- Map by role responsibility, not merely by binary name.
- Distinguish v1 agent, collector, query, ingester, and all-in-one.
- Understand v2 as a Collector-based program with configurable components/pipelines.
- Do not assume one v2 binary forces all functions into one pod.
- Reuse the same v2 image with different configs when deployments should be separated.
- Verify receivers, processors, exporters, and extensions exist in the distribution.
- Never retag a v1 image as v2 or keep old entrypoints/configs.
- Inventory ports, protocols, Services, probes, and network policies.
- Verify storage schemas, query mappings, and retention.
- Treat Kafka/topics/consumer offsets as a separate migration.
- Deploy v2 in parallel and validate using canary TraceIds.
- Compare span structure, sampling, queries, and storage.
- Canary by service group, keeping v1 endpoints during transition.
- Define rollback covering traffic, queues, Kafka, and storage.
- Decommission v1 only after zero dependent consumers remain.

## 17. Completion Checklist

- [ ] Listed running v1 binaries/images.
- [ ] Distinguished agent, collector, query, ingester, and all-in-one.
- [ ] Recorded image repository, tag, digest, command, and args.
- [ ] Understood Jaeger v2's single-binary multi-component model.
- [ ] Identified v2 components and pipelines needed for each role.
- [ ] Verified component availability in the Jaeger v2 distribution.
- [ ] Created a v1-to-v2/bridge role mapping table.
- [ ] Identified which clients still use legacy protocols.
- [ ] Decided between migrating to OTLP or keeping compatible receivers.
- [ ] Mapped collector flags/storage settings to v2 config.
- [ ] Verified Query components and storage compatibility.
- [ ] Inventoried Kafka topics, consumer groups, and lag if present.
- [ ] Pinned the v2 image by verified tag/digest.
- [ ] Separated ingest/query deployments if scaling or isolation requires it.
- [ ] Verified Service ports, probes, resources, and NetworkPolicies.
- [ ] Deployed v2 in parallel in staging.
- [ ] Tested canary TraceIds and span structures.
- [ ] Compared accepted/refused/sent/failed metrics and query results.
- [ ] Prepared phased cutover and rollback plans.
- [ ] Shut down v1 only after confirming no remaining consumers or unretained data.

## References

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v1 — Deployment](https://www.jaegertracing.io/docs/1.57/deployment/)
- [Jaeger project releases](https://github.com/jaegertracing/jaeger/releases)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Protocol — OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Rolling updates](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)