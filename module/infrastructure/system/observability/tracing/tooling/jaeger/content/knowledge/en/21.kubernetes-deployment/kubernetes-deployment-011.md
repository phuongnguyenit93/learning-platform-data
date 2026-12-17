# Replication, Pod Distribution, and Rolling Updates

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers deploying multiple replicas, distributing pods across nodes or zones, and updating Jaeger v2 using a rolling update strategy. Jaeger v2 ingests traces via OpenTelemetry/OTLP and runs pipelines based on OpenTelemetry Collector. Ingestion, query, and storage components differ in load characteristics, statefulness, and availability needs. Replication improves serving capacity and fault tolerance at the application tier, but only works when pods do not all depend on a single node, single zone, or single backend.

A Kubernetes Deployment can maintain multiple replicas and replace pods when updating images or configuration. However, if the scheduler places all replicas on one node, a single node failure can still wipe out the entire component's capacity. If a rolling update terminates old pods before new pods are ready, ingestion can be disrupted or query capacity degraded. You must coordinate replica count, topology spread, anti-affinity, readiness, PodDisruptionBudget (PDB), graceful shutdown, and rollout strategies.

## 1. Determining Which Components Need Replication

Before raising replica counts, classify components in your Jaeger v2 deployment:

| Component | Characteristics | Common Deployment Considerations |
|---|---|---|
| OTLP receiver / Collector pipeline | Receives and processes spans; typically stateless if state lives outside the process | Multiple replicas behind a load-balancing Service or gateway |
| Query/API | Handles search requests and reads traces from storage | Multiple replicas if backend and queries can handle the load |
| UI | Serves user interface | Horizontally scalable behind an ingress/service |
| Storage backend | Holds trace data, indices, and metadata | Use the backend's own HA architecture; replicating Jaeger pods does not replicate storage |
| Kafka or intermediate queue (if present) | Holds messages and consumer progress | Manage replication, partitions, and consumer groups per broker design |

Jaeger v2 uses Collector pipelines and extensions built into the distribution. Process names, components, and workload splits depend on deployment configuration. Some setups run multiple functions inside one workload; others separate ingestion and querying into dedicated workloads. Verify your actual topology before applying Deployment patterns.

Replicating Collector increases span ingestion and processing capacity when replicas share the same configuration, target the same backend, and avoid mandatory local in-memory state. Query replicas increase concurrent read request handling without automatically increasing storage capacity. If storage is already saturated on CPU, IOPS, or connection pools, adding Query pods can overload the backend further.

Do not equate Jaeger replica counts with data durability. Collector replicas do not replace persistent queues, Kafka replication, storage replication, or backups. Each tier requires its own availability and recovery targets.

## 2. Choosing Replica Counts Based on Load and Availability Goals

A single-replica Deployment creates a single point of failure at the pod level. Increasing to two or three replicas allows continued service when a pod or node fails, provided traffic is distributed and surviving replicas have enough capacity.

When choosing replica counts, evaluate:

- Average and peak OTLP traffic, in requests/second or spans/second.
- CPU and memory per pod during peak hours.
- Batch sizes, queues, retries, and export durations.
- Concurrent query requests and p95/p99 latency.
- Startup, config loading, and readiness durations.
- Number of nodes/zones actually eligible to schedule the workload.
- Capacity of storage, Kafka, networks, and load balancers.

For example, if three Collector pods each steadily handle 4,000 spans/second at target resource utilization, nominal capacity is 12,000 spans/second. Never plan right up to that ceiling: keep headroom for losing one pod, traffic bursts, retries, and rolling update transitions.

A simple calculation for surviving a single-replica loss is: remaining capacity equals surviving replicas multiplied by measured per-pod capacity. Remaining capacity must exceed the peak load to be ingested, accounting for overhead and downstream limits.

If the goal is surviving a full zone outage, calculate remaining replicas after all pods in one zone become unavailable. Three replicas spread across three zones maintain two replicas during a single-zone failure; three replicas in one zone do not.

## 3. Distributing Pods Across Nodes and Zones

The Kubernetes scheduler places pods based on resources and scheduling constraints. Without explicit distribution rules, multiple replicas may land on the same node or zone due to cluster state at scheduling time.

Two common mechanisms:

- **Pod topology spread constraints:** cap the skew in pod counts across topology domains such as zones or hostnames.
- **Pod anti-affinity:** require or prefer that pods not colocate on the same node/zone as pods with matching labels.

Topology spread fits when balancing pod counts evenly across multiple domains. Anti-affinity fits when avoiding placing replicas within the same failure domain. Both can be combined, though hard constraints can leave pods `Pending` if the cluster lacks enough nodes or resources.

Example topology spread for a Collector workload:

| Config Field | Illustrative Value | Meaning |
|---|---|---|
| `replicas` | 3 | Run three Collector pods |
| `topologyKey` | `topology.kubernetes.io/zone` | Balance across zones |
| `maxSkew` | 1 | Maximum pod count difference across zones is one |
| `whenUnsatisfiable` | `DoNotSchedule` | Do not schedule if constraint cannot be satisfied |
| `labelSelector` | `app=jaeger-collector` | Count only pods of the same workload |

This describes scheduling configuration, not a complete Jaeger v2 manifest. Apply it to the appropriate deployment pod template. In a single-zone cluster, a zone constraint with `DoNotSchedule` can prevent pods from scheduling. Choose `whenUnsatisfiable` to match actual cluster topology and availability goals.

Kubernetes only balances across topology domains possessing the corresponding labels. Verify node labels and eligible node counts before applying.

## 4. Using Pod Anti-Affinity to Separate Replicas from the Same Node

Pod anti-affinity specifies that pods of the same workload should not share a topology domain. A `preferred` rule expresses a scheduling preference; a `required` rule enforces a hard constraint.

Example `preferred` hostname anti-affinity fields:

- `podAntiAffinity.preferredDuringSchedulingIgnoredDuringExecution`
- `weight` set to 100
- `topologyKey` set to `kubernetes.io/hostname`
- `labelSelector` matching `app=jaeger-collector`

This encourages Collector pods to land on distinct nodes. To strictly enforce node separation, use `requiredDuringSchedulingIgnoredDuringExecution`, keeping in mind that if available nodes are fewer than replicas or resources fall short, extra pods will stay `Pending`.

Considerations:

- **Preferred anti-affinity:** more flexible; pods can still colocate if the cluster runs short of placement options.
- **Required anti-affinity:** stronger fault isolation, though it can block scheduling and rollouts.
- **Hostname topology:** mitigates single-node failures.
- **Zone topology:** mitigates zone failures, requiring multi-zone clusters and proper cloud/provider labels.

Do not enforce hard anti-affinity without verifying capacity. During rolling updates, Kubernetes may need to start new pods before deleting old ones; `required` anti-affinity combined with limited node counts can stall rollouts.

## 5. Readiness, Liveness, and Startup Probes

Probes dictate whether Kubernetes adds pods to Service endpoints, restarts containers, or waits sufficiently during application startup.

- **Readiness probe:** is the pod ready to receive traffic?
- **Liveness probe:** is the process still healthy or does it require a restart?
- **Startup probe:** has the application finished initializing?

For Collector/ingest, readiness should reflect the ability to accept and process requests as designed. If a pod has not loaded config or opened listeners, exclude it from the Service. For Query, readiness should verify query-serving components have initialized. However, avoid tying liveness to every storage dependency; transient storage disconnects should not cause Kubernetes to repeatedly restart all pods.

Use only health endpoints actually enabled in your Jaeger v2 distribution or configured health extension. Never assume every binary exposes the same path or port.

Readiness and liveness do not have to share identical conditions. Readiness can remove pods from Services when unserviceable; liveness should only catch wedged processes or unrecoverable states. If liveness directly depends on storage, a storage outage can trigger a restart storm, reducing ingest capacity right when stability is needed most.

## 6. Services and Load Balancing Across Replicas

With multiple pods running, a Service provides a stable endpoint for applications or gateways. For OTLP, clients send to the internal Service rather than individual pod IPs. Kubernetes updates EndpointSlices as readiness changes.

Key items to verify:

- Service selectors match only the intended workload.
- Unready pods receive no traffic from standard Services.
- Port names/`targetPort` align with actual container listeners.
- gRPC load balancing and connection reuse can cause uneven traffic distribution across pods.
- Clients implement appropriate retries/backoff when endpoints drop or connections reset.
- NetworkPolicies permit required callers and destinations.

Long-lived gRPC connections can pin a channel to one backend pod indefinitely, resulting in unequal request distribution across pods. If even distribution is needed, evaluate client-side load balancing, proxies/gateways, and per-pod metrics.

Never hardcode pod IPs for traffic. Rely on Service DNS or Kubernetes-managed endpoint discovery so pods can be replaced cleanly during rollouts.

## 7. PodDisruptionBudget for Protection During Node Maintenance

A PodDisruptionBudget (PDB) limits how many pods can be disrupted simultaneously by voluntary disruptions, such as node drains or controlled maintenance. PDBs do not prevent sudden node failures, kernel panics, or zone outages.

Example PDB for a three-replica Collector:

| Field | Illustrative Value |
|---|---|
| `apiVersion` | `policy/v1` |
| `kind` | `PodDisruptionBudget` |
| `metadata.name` | `jaeger-collector` |
| `spec.minAvailable` | `2` |
| `selector` | `app=jaeger-collector` |

With three replicas and `minAvailable: 2`, Kubernetes blocks voluntary disruptions that would drop ready pods below two. Consequently, node drains will wait if insufficient healthy replacements exist.

PDBs must be coordinated with:

- Replica counts and readiness.
- Node capacity to schedule replacement pods.
- Topology spread and anti-affinity.
- Cluster upgrade and node drain workflows.
- Jaeger v2 startup duration.

A PDB does not govern Deployment rolling updates in the same manner as `maxUnavailable`. Deployment rollouts use their own strategy; PDBs primarily govern evictions during voluntary disruptions. Configure both according to availability goals rather than assuming a PDB alone protects every rollout.

## 8. Rolling Updates with maxSurge and maxUnavailable

Deployments execute rolling updates by creating a new ReplicaSet and gradually replacing old pods. Two key parameters:

- **maxSurge:** how many pods above the desired replica count may be created during an update.
- **maxUnavailable:** maximum pods allowed to be unavailable during the rollout.

Example strategy for three replicas:

| Parameter | Value |
|---|---:|
| `replicas` | 3 |
| `strategy.type` | `RollingUpdate` |
| `maxSurge` | 1 |
| `maxUnavailable` | 0 |

Kubernetes can spin up one new pod before terminating an old one, avoiding proactively dropping Ready pods below three during rollout. However, this works only if the cluster has sufficient resources and topology capacity to schedule the extra pod.

If `maxSurge` is zero and `maxUnavailable` is greater than zero, Kubernetes deletes old pods first to free room for new ones. This saves resources at the expense of reduced capacity during rollouts. For telemetry ingestion, reduced capacity can build queue backlogs or increase retries.

A safe rolling update requires:

1. New image pinned by version or digest.
2. Config and Secrets compatible with the new binary.
3. New pods start and pass startup/readiness probes.
4. Service sends traffic only to Ready pods.
5. Old pods stop accepting new requests and get time to finish in-flight requests.
6. Exporters/queues flush or persist according to configuration.
7. Rollout monitors errors, latency, dropped spans, and storage writes.

Do not stop at seeing the Deployment report `Available`. Confirm telemetry continues flowing through new pods and new traces remain queryable.

## 9. Graceful Shutdown to Minimize Span Loss

When a rolling update replaces a pod, Kubernetes sends a termination signal to the container and force-kills the process after the grace period expires. If Collector holds batches or exporter queues in RAM, abrupt termination drops unsent data.

Configure and verify:

- `terminationGracePeriodSeconds` is long enough for actual shutdown.
- Application handles `SIGTERM` and stops accepting new requests.
- Pipeline flushes pending data if supported by components.
- Exporter retries and timeouts do not exceed shutdown duration.
- Persistent queues or Kafka are used when backlogs must survive restarts.
- `preStop` hooks perform only verified actions without stalling pods excessively.

Example shutdown timing policy:

| Field | Illustrative Value |
|---|---|
| `terminationGracePeriodSeconds` | 60 |
| `preStop` action | Brief wait to drain traffic if required by the workflow |
| Shutdown handler | Stop accepting new requests, flush pipelines, and exit cleanly |

Waiting in a `preStop` hook does not flush spans by itself and does not replace application graceful shutdown. Verify the image's entrypoint, signal handling, and shutdown behavior. Avoid arbitrary long sleeps in `preStop`, as they consume the grace period and slow rollouts.

For gRPC, give clients and servers time to complete active RPCs. Readiness may transition to false before process exit so Services stop sending new connections; exact behavior depends on endpoints and workload lifecycle.

## 10. Updating Configuration Without Mixed-Config Pods

ConfigMap or Secret changes do not automatically restart pods or force applications to reload config. If Jaeger v2 reads configuration only at startup, existing pods keep running old settings while newly created pods load the new ones.

For controlled rollouts:

- Version ConfigMaps/Secrets or embed a checksum annotation in the pod template.
- Roll out image and configuration changes together as traceable releases.
- Ensure all replicas maintain schema and backend compatibility.
- Do not alter storage endpoints in a way that leaves only some pods able to connect.
- Check startup logs to verify pods load the intended config.
- Keep previous revisions ready for rollback.

Checksum annotations are typically computed by Helm templates from config contents. If a checksum remains unchanged or unrendered in the pod template, ConfigMap updates will not trigger a new ReplicaSet. Never hardcode a static string expecting Kubernetes to detect ConfigMap edits automatically.

When changing pipeline configs, assess data compatibility between old and new versions. If storage mappings or schemas change, rolling pod by pod can cause two versions to write conflicting formats simultaneously. Plan compatible migrations or staged cutovers.

## 11. Canaries and Risk Control During Upgrades

For major changes to Jaeger v2, Collector components, storage exporters, or schemas, standard rolling updates may not catch issues early enough. Canary deployments route a small slice of traffic or a subset of services through the new version before broad rollout.

A canary workflow:

1. Stand up the new workload with updated image/config and distinct labels.
2. Verify health, readiness, resource usage, and storage connectivity.
3. Send test traces via OTLP to the canary.
4. Confirm traces have full spans, attributes, events, and status in Query.
5. Shift a controlled fraction of traffic to the canary.
6. Compare accepted/refused spans, exporter failures, queues, latency, and dropped spans against baseline.
7. Expand traffic if metrics remain stable.
8. Revert to the prior version if errors or data loss cross thresholds.

Canaries can use separate Services, gateway routing, or mesh/ingress traffic splitting. Never split traffic by creating two overlapping Service selectors assuming an exact percentage split; verify how clients or proxies select endpoints.

If both versions write to shared storage, confirm schema and semantic compatibility before running side by side. Canaries are unsafe if the new version runs migrations that break the old version's read path.

## 12. Autoscaling and Limits of Horizontal Scaling

HorizontalPodAutoscaler (HPA) scales replicas based on CPU, memory, or custom/external metrics. For Collector, CPU rises with traffic, though CPU does not expose all bottlenecks. Queue sizes, exporter failures, receiver throughput, or downstream latency can be better signals when metrics and autoscaling adapters are available.

When designing HPA:

- Set `minReplicas` high enough to meet availability goals.
- Cap `maxReplicas` based on node capacity and storage limits.
- Pick metrics correlated with actual load or backlogs.
- Use stabilization windows to avoid rapid scale oscillation.
- Tune scale-up/down behavior around startup times.
- Ensure PodDisruptionBudgets and topology constraints do not conflict with replica counts.

Scaling Collector increases concurrent connections and bulk writers hitting storage. If the backend is already overloaded, HPA adding pods increases HTTP 429s and retries. Scaling Query increases query concurrency and drives more scans against storage. Monitor downstream health before raising `maxReplicas`.

HPA also does not replace queues. During brief storage disconnects, adding Collector replicas does not protect spans if queues stay solely in RAM without proper backpressure/persistence.

## 13. Verified Rolling Update Procedure

Before rollout:

1. Record current image digest, config, replica count, and revision.
2. Confirm storage, Kafka, or queues are healthy with spare capacity.
3. Check topology, node capacity, PDBs, and resource requests/limits.
4. Confirm readiness/liveness/startup probes point to real endpoints.
5. Verify shutdown timeouts, queue flushing, and termination grace periods.
6. Validate new config and compatibility with storage/schemas.
7. Choose `maxSurge`/`maxUnavailable` matching available capacity.

During rollout:

1. Watch Ready pod counts and Pending pods.
2. Confirm new pods load the intended image/config.
3. Monitor Service endpoints and traffic distribution.
4. Watch OTLP accepted/refused metrics, exporter failures, and queue backlogs.
5. Monitor storage write latency, errors, and query latency.
6. Halt rollout if dropped spans, errors, or latency breach thresholds.

After rollout:

1. Confirm the new ReplicaSet reaches desired replica count.
2. Send test traces via OTLP.
3. Retrieve traces via Query API/UI and verify complete spans.
4. Compare RED metrics, queues, resource usage, and backend load against baseline.
5. Confirm old pods exited cleanly with no stranded backlogs.
6. Document results and retain the previous revision throughout the rollback window.

## 14. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| New pods `Pending` | Unsatisfied required anti-affinity or topology spread; insufficient CPU/RAM/nodes | Inspect scheduling events, node labels, and resource requests |
| All replicas land on one node | Missing spread/anti-affinity or missing topology labels | Check node topology and pod constraints |
| Rollout stalls waiting for Ready | Wrong probe path/port, invalid config, or slow storage init | Check events, logs, and probe endpoints |
| OTLP errors spike during rollout | Reduced capacity, shifting Service endpoints, abrupt shutdowns | Check `maxUnavailable`, readiness, and graceful termination |
| Traces lost when pods are replaced | RAM-only queues or shutdown failed to flush | Check queue persistence, exporter shutdown, and dropped spans |
| PDB blocks node drain | `minAvailable` too high or insufficient Ready replicas | Check PDB status and replacement capacity |
| Storage overloaded after scaling | More Collector replicas driving higher write concurrency | Check 429s, connection pools, queues, and backend capacity |
| Query p95 rises after adding Query replicas | Increased concurrency or scans hitting backend | Check storage CPU/IOPS, query limits, and caches |
| New config applied to only some pods | ConfigMap edit did not trigger rollout or unchanged checksum | Check pod template, mounted config, and revision |
| Rollout finishes but traces miss spans | Partial write failures, sampling, processor/filters, or export drops | Check receiver, exporter, storage item errors, and Query |

When investigating, distinguish scheduling failures from application failures. Pods `Pending` due to topology constraints cannot be fixed by raising readiness timeouts. Conversely, Ready pods failing to export to storage require pipeline and backend fixes rather than anti-affinity adjustments.

## 15. Replication and Rolling Update Checklist

- [ ] Identified which Jaeger v2 workloads need replication and which hold state.
- [ ] Replica count based on measured load and fault-tolerance targets.
- [ ] Collector and Query replicas have appropriate resource requests/limits.
- [ ] Pods distributed across nodes/zones via topology spread or anti-affinity.
- [ ] Topology labels exist with enough domains to schedule.
- [ ] Required constraints do not strand new pods in `Pending` during rollouts.
- [ ] Service selectors and `targetPort` match live listeners.
- [ ] Readiness, liveness, and startup probes hit verified health endpoints.
- [ ] Liveness does not trigger restart storms during brief storage disconnects.
- [ ] PDB aligns with replica counts and node drain procedures.
- [ ] `maxSurge`/`maxUnavailable` maintain sufficient capacity during rollouts.
- [ ] Graceful shutdown allows appropriate time for draining and flushing.
- [ ] Queue persistence understood; Collector replicas not treated as durability guarantees.
- [ ] ConfigMap/Secret updates trigger controlled rollouts.
- [ ] Canary strategy used for major changes or high compatibility risks.
- [ ] HPA cannot scale past storage/Kafka capacity.
- [ ] Post-rollout checks verified OTLP ingest and Jaeger trace querying.
- [ ] Previous revision, rollback runbook, and abort thresholds prepared.

Replicating pods improves availability only when replicas span failure domains and downstream capacity remains sufficient. Rolling updates remain safe only when new pods pass readiness before old pods leave traffic, and old pods have time to complete or hand off pending data. Combining topology spread, anti-affinity, PDBs, probes, graceful shutdown, and rollout metrics helps Jaeger v2 keep ingestion and querying steady through node maintenance and version upgrades.
