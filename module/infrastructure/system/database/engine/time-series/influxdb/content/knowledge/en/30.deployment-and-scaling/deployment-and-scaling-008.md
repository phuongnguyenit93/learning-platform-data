# Evaluating Kubernetes and Cluster Deployment Tooling

> **Chapter:** Deployment and Scaling. **Scope:** evaluating when to use Kubernetes for InfluxDB, distinguishing orchestration platforms from database clustering capabilities, comparing InfluxDB products by generation/edition, and selecting appropriate deployment tools. Focuses on InfluxDB 3 Clustered, InfluxDB 3 Enterprise on Kubernetes, and the limits of single-node OSS editions.

Kubernetes can schedule Pods, maintain workload identities, attach persistent volumes, spread replicas, recover containers, and manage rollouts. These capabilities are very helpful when operating InfluxDB. However, Kubernetes does not automatically provide database-level replication, consensus, sharding, or failover. Running three Pods of a single-node InfluxDB edition yields three independent processes; it does not form a shared, consistent database.

Therefore, evaluating a cluster deployment must answer two distinct questions:

1. **Does the InfluxDB product support the required cluster/HA model?**
2. **Do Kubernetes and the deployment tooling properly manage that product's lifecycle, storage, networking, identity, and failure domains?**

A sound decision must align product, edition, storage engine, licensing, workload, operations team skills, and vendor support scope. Never choose Kubernetes simply because a cluster already exists.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between Kubernetes replicas and database replicas.
2. Identify which InfluxDB products are single-node vs. cluster-capable.
3. Distinguish InfluxDB 3 Clustered from InfluxDB 3 Enterprise and their respective charts.
4. Evaluate StatefulSets, Deployments, PVCs, Services, Ingress, PDBs, and operators.
5. Compare `kubectl`, `kubit`, and Helm when deploying InfluxDB Clustered.
6. Identify external dependencies such as object storage, PostgreSQL Catalog, and WAL storage.
7. Assess fault tolerance across nodes, zones, storage, and networking.
8. Select scaling strategies per component across ingest, query, and compaction.
9. Plan safe upgrades, drains, scale-downs, and decommissioning.
10. Build a verification checklist before promoting a cluster to production.

## 2. What Does Kubernetes Do—and Not Do?

Kubernetes manages workload lifecycles and infrastructure resources:

- The scheduler places Pods based on resource requests, affinity, taints/tolerations, and topology.
- StatefulSets create Pods with stable names/ordinals and manage per-replica PVCs.
- Deployments fit stateless workloads where Pods can be replaced with new names.
- Services provide stable endpoints for clients reaching Pods.
- Ingress or Gateways expose APIs outside the cluster and attach TLS.
- ConfigMaps/Secrets supply configurations and credentials.
- PodDisruptionBudgets (PDBs) limit simultaneous voluntary Pod disruptions.
- Readiness/liveness/startup probes orchestrate traffic routing and detect unhealthy processes.

These primitives do not replace InfluxDB's data mechanics. The database itself must manage node identity, write replication, metadata/catalogs, shard/partition ownership, WAL recovery, query routing, and compaction. Scaling `replicas` on a Deployment alone does not create a database cluster.

For example, if a StatefulSet mounts the same data directory into three Pods for an engine that forbids multi-writers, concurrent writes can corrupt data. Conversely, three Pods with three separate PVCs may simply create three isolated databases. Always follow the exact topology and storage contract supported by the product.

## 3. Distinguishing Products Before Choosing Kubernetes

| Product | Deployment Model | Clustering Capability | How to Evaluate Kubernetes |
|---|---|---|---|
| InfluxDB 1 OSS 1.13 | Self-managed, single-node | Clustering unsupported | Can run one StatefulSet/PVC; never treat replicas as database HA |
| InfluxDB 1 Enterprise | Self-managed, commercial | Clustered offering available | Evaluate official Enterprise clustering procedures and version support |
| InfluxDB OSS 2.x | Self-managed, single-node | Not an HA cluster | Manifests/Helm typically deploy one StatefulSet and PVC |
| InfluxDB 3 Core | Open source, single-node | Not a distributed cluster | Use for edge, dev, or workloads tolerating a single node |
| InfluxDB 3 Enterprise | Self-managed, single-node or multi-node | Cluster/HA supported | Has its own Enterprise Helm chart; current docs mark the chart beta |
| InfluxDB Clustered | Commercial, Kubernetes-managed | Clustered deployment | Kubernetes-first product managed via AppInstance/kubit and dedicated dependencies |
| InfluxDB 3 Cloud / Cloud Serverless | Managed cloud | Provider-operated | Customers do not deploy database Pods in their own Kubernetes |

**InfluxDB 3 Enterprise** and **InfluxDB Clustered** must be evaluated as two distinct product/deployment choices. InfluxDB 3 Enterprise runs single-node or multi-node and has its own Helm chart; InfluxDB Clustered is a commercial Kubernetes-deployed/managed offering using the `influxdb3-clustered` chart and `AppInstance`. Never interchange charts, licenses, or docs between the two products.

InfluxDB OSS 1.13 does not support clustering; InfluxDB OSS 2.x and InfluxDB 3 Core are positioned as single-node. Kubernetes can improve process or host recovery, but does not turn these editions into HA databases. If multi-node failover or database scale-out is required, pick an explicitly clustered product or a suitable managed service.
## 4. Two Kubernetes Cluster Models to Distinguish

### 4.1 InfluxDB Clustered: AppInstance and kubit

InfluxDB Clustered is a commercial product deployed and managed on Kubernetes. Cluster configuration is declared via the `AppInstance` custom resource. The `kubecfg kubit` controller maintained by InfluxData reads `AppInstance`, renders Jsonnet templates, and applies Kubernetes resources for InfluxDB.

This model cleanly separates database components and external dependencies:

- **Router:** accepts write requests, validates schemas, and routes data to ingesters.
- **Ingester:** accepts Line Protocol, writes WALs, and persists data as Parquet.
- **Querier:** executes SQL/InfluxQL and returns results.
- **Compactor:** merges/compacts Parquet files and updates the Catalog.
- **Garbage collector:** cleans up expired data or obsolete files.
- **Catalog service/store:** service managing metadata access; PostgreSQL-compatible database storing metadata.
- **Object storage:** stores Parquet files.
- **Kubernetes:** manages Pods, node placement, volumes, networking, and rollouts.

The Router sends data to two or more ingesters for write durability. Ingesters use WALs on local or attached storage; long-term data lives in object storage. The Catalog is a critical dependency, not an ephemeral ConfigMap you can recreate casually. If the Catalog or object store fails, the outage affects the entire cluster even while InfluxDB Pods stay `Running`.

### 4.2 InfluxDB 3 Enterprise on Kubernetes

InfluxDB 3 Enterprise also has its own Helm chart named `influxdb3-enterprise`. The chart deploys node modes as separate StatefulSets, deriving `--node-id` from Pod names so node identity persists across restarts. Modes include ingester, querier, compactor, and processing engine depending on configuration/version.

Enterprise docs currently mark this chart **beta**. Before production use, evaluate chart releases, values changes between versions, upgrade sequencing, support scope, and rollback readiness. Never confuse this chart with the `influxdb3-clustered` chart used by InfluxDB Clustered.

### 4.3 Single-Node InfluxDB Running in Kubernetes

InfluxDB OSS 2.x or InfluxDB 3 Core can run in Kubernetes for dev/test, edge, or environments accepting a single node. Use a StatefulSet and PVC so the Pod reattaches to its data after rescheduling. A stable Service provides the client endpoint.

This setup protects against certain container/host failures while the PVC and storage backend stay healthy, yet the database remains a single instance. If the PVC is lost, the storage class breaks, or the database process fails to start, no replica automatically takes over. Label this clearly as a single-node deployment with persistent storage—never advertise it as an HA cluster.

## 5. Choosing Deployment Tooling: kubectl, kubit, or Helm?

For InfluxDB Clustered, documentation recommends editing `AppInstance` directly as the primary source of truth and applying it with the right tool.

| Tool | Best Suited When | Conditions / Trade-offs |
|---|---|---|
| `kubectl apply` | Standard clusters where teams can install CRDs and manage cluster-wide resources | Simple; installing CRDs requires cluster-wide privileges and matching RBAC |
| `kubit local apply` | Air-gapped environments, restricted operator/CRD permissions, or wanting YAML previews before apply | Processes locally on admin workstation without an in-cluster operator; needs CLI and resource apply permissions |
| Helm chart `influxdb3-clustered` | Organizations standardized on Helm wanting unified releases/values/upgrades | Chart includes the kubit operator; requires preparing RBAC, image registries, and operator lifecycle |

Applying `AppInstance` with kubectl:

```bash
kubectl apply \
  --filename myinfluxdb.yml \
  --namespace influxdb
```

Installing the InfluxDB Clustered chart:

```bash
helm repo add influxdata https://helm.influxdata.com/
helm repo update

helm install influxdb influxdata/influxdb3-clustered \
  --values values.yaml \
  --namespace influxdb \
  --create-namespace
```

After updating `values.yaml`, run `helm upgrade` specifying the release, namespace, and pinned chart version. Never treat `helm upgrade` as a substitute for database upgrade procedures; you must still follow product compatibility, sequencing, and graceful shutdown rules.

For air-gapped environments, download the kubit CLI or chart on an Internet-connected machine, verify versions/checksums, transfer artifacts internally, and use a private registry. When Helm installs the operator, mirror both the operator image and the InfluxDB images; mirroring only the database image is insufficient.


## 6. Dependencies and Sizing for InfluxDB Clustered

The Kubernetes cluster is only one piece of the topology. Before installing InfluxDB Clustered, prepare and verify external dependencies:

| Dependency | Role | What to Evaluate |
|---|---|---|
| Kubernetes control plane | Schedules and manages workloads | Product-supported versions, capacity, RBAC, node pools |
| Ingress controller | Exposes API endpoints | TLS, DNS, timeouts, upload/body sizes, network policies |
| Object storage | Stores Parquet time-series data | S3/Azure/GCS/S3-compatible, latency, throughput, durability, IAM |
| PostgreSQL-compatible Catalog store | Stores schemas, partition locations, and metadata | Supported versions, dedicated instance, HA/backups, connection capacity |
| Local/attached WAL storage | Ingester Write-Ahead Log storage | Low-latency SSD/NVMe or volumes, IOPS, and persistence |
| Container registry | Distributes images | Pull credentials, private mirrors, image pinning |
| Identity and TLS | Authenticates clients/operators | IdP, certificate lifecycle, secret rotation |

Current prerequisite docs for InfluxDB Clustered require `kubectl` 1.27 or newer, an ingress controller, and object storage for Parquet. The Catalog requires PostgreSQL or compatible; docs cite PostgreSQL 13/14 with at least 4 GB memory and recommend a dedicated instance. Place the Catalog store in a separate namespace or outside Kubernetes to reduce the risk of accidental deletion alongside the InfluxDB namespace.

Ingesters require local/attached storage for WALs. Documentation suggests a starting minimum of `2Gi` high-speed SSD; actual capacity and speed must match write rates, persistence latency, outage windows, and WAL buffering. Slow WAL volumes directly raise write latency and create backlogs.

### 6.1 Initial Sizing

InfluxData documentation provides reference sizing to begin production load testing:

| Component | Initial Reference Profile |
|---|---|
| Routers and Ingesters group | 3 nodes per reference profile; e.g., 8 vCPU, 32 GB RAM per node |
| Queriers | 3 replicas; e.g., 8 vCPU, 32 GB RAM |
| Compactor | 1 replica; e.g., 8 vCPU, 32 GB RAM |
| Catalog store | 1 PostgreSQL-compatible service; e.g., 4–8 CPU, 16–32 GB RAM |
| Kubernetes control plane | e.g., 2 CPU, 8 GB RAM |

This is a starting point for load testing, not a universal allocation or HA guarantee. Sizing varies by points/s, batch sizes, query concurrency, time ranges, cardinality, retention, compaction backlogs, object-store latency, and client count. Record requests/limits, instance types, storage classes, and cloud regions so results are reproducible.

### 6.2 Storage Contracts and Failure Domains

Never lump all state onto a single volume:

- Ingester WALs require low-latency storage bound per Pod.
- Parquet data lives in the object store; verify consistency, availability, lifecycle, and permissions.
- The Catalog store is a PostgreSQL-compatible service with its own backup/restore lifecycle.
- The Catalog service is a Kubernetes workload scaled per product recommendations.
- Kubernetes PVs/PVCs preserve local state for Pods requiring persistent storage.

## 7. Write/Query Architecture and What to Monitor

High-level InfluxDB Clustered flow:

```mermaid
flowchart LR
    C[Telegraf / Applications] --> I[Ingress / Service]
    I --> R[Router replicas]
    R --> W[Ingester replicas]
    W --> L[Local WAL volumes]
    W --> O[(Object storage: Parquet)]
    Q[Querier replicas] --> W
    Q --> K[Catalog service]
    K --> P[(PostgreSQL Catalog)]
    Q --> O
    M[Compactor] --> O
    M --> P
```

Routers validate schemas against the Catalog and route writes to ingesters. Ingesters write WALs, hold recent data in memory so queries see leading-edge data, persist Parquet to object storage, and update the Catalog. Queriers combine recent data from ingesters with Parquet partitions from object storage. The Compactor optimizes/merges Parquet files and updates locations in the Catalog.
Consequently, monitoring InfluxDB Pod CPU alone is insufficient. High write latency can stem from Routers, Ingester WAL disks, Catalog latency, or object storage. Slow queries can stem from Querier CPU/memory exhaustion, object-store read/cache misses, Catalog lookups, or compaction backlogs.

### 7.1 Identifying Bottlenecks Along the Request Path

| Symptom | Component to Inspect | Metrics or Evidence |
|---|---|---|
| High write latency, high Router CPU | Router | CPU, request rate, validation latency, ingress queues |
| High write latency, high disk latency | Ingester/WAL | WAL fsync/flush latency, disk IOPS, free space, WAL backlog |
| Writes slow during schema changes | Catalog | PostgreSQL connections, CPU, lock/transaction latency, network RTT |
| Query p95/p99 increases | Querier | CPU, memory, concurrent queries, query queues, cache hits |
| Slow historical queries | Object storage | GET latency, throughput, throttling, request errors |
| Slow persistence of new data | Ingester/Compactor | WAL size/age, compaction backlog, Parquet file count |
| Slow retention/deletion | Catalog/Object store/GC | GC backlog, object delete rate, Catalog pressure |

Measure end-to-end from both clients and server metrics. A `Running` Pod or Service endpoint does not prove the write/query path is healthy. Run load tests matching your application's schema, tag cardinality, batch sizes, retention, and query mix.
## 8. StatefulSets, Node Identity, and Graceful Shutdown

In InfluxDB 3 Enterprise, node identity is part of the catalog. When a Pod restarts, InfluxDB must re-register with the exact same node ID to reuse its instance ID and existing object-store files. Therefore, use a StatefulSet for stable Pod names/ordinals and derive `--node-id` from the Pod name.

Never use a Deployment with randomized Pod names for Enterprise nodes tied to catalog identity. Each rollout creates new Pod names, registering fresh nodes while stale entries accumulate in the catalog and complicating scaling and upgrades.

### 8.1 Shutdown Time Must Cover WAL Flushes

Kubernetes sends SIGTERM first, waits `terminationGracePeriodSeconds`, and then sends SIGKILL. The Kubernetes default is 30 seconds; nodes with large WALs may need longer to flush and shut down gracefully. Measure actual shutdown time under production-like load, then set the grace period higher with a safety margin.

Example:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 300
```

Enterprise docs note the chart does not set this value by default, so Pods inherit the 30-second default. Override it in `values.yaml` and verify in logs that nodes finish shutting down before Pods are killed.

Never place `influxdb3 remove node` inside a `preStop` hook. Restarts, reschedules, host reboots, and rolling upgrades must preserve node IDs; `remove node` is a permanent decommission operation that deletes catalog entries and object-store prefixes once completed.

### 8.2 PDBs and Node Drains

Node drains from `kubectl drain`, cluster autoscalers, or managed node-pool upgrades evict Pods just like rollouts. Draining multiple ingesters/queriers simultaneously can strip cluster capacity or redundancy.

Use PDBs to bound voluntary disruptions, e.g., for ingesters:

```yaml
ingester:
  podDisruptionBudget:
    enabled: true
    maxUnavailable: 1
```

Configure PDBs per node mode in chart values. The chart creates PDBs only for modes with more than one replica; single-replica modes are not protected by a PDB. For single-replica modes—especially the compactor—ensure long grace periods and scheduled maintenance windows. PDBs do not prevent simultaneous involuntary failures like node crashes or zone outages; add failure-domain placement as well.

### 8.3 Scale-Down vs. Restart

Reducing StatefulSet replicas only stops Pods; nodes remain marked `stopped` in the catalog. To permanently decommission:

1. Scale down replicas and wait for graceful node shutdown.
2. Check node state with `influxdb3 show nodes`.
3. Confirm the node is in `stopped` state.
4. Run `influxdb3 remove node` per product procedure.
5. Wait for catalog/object-store cleanup to finish before reusing the node ID or ordinal.

Never delete PVCs/object-store prefixes or reuse a node ID while the old node is still `removing`. `helm uninstall` also deletes only Kubernetes resources; catalog and object storage may persist. Reinstalling requires matching node IDs and object-store settings to reattach existing data.
## 9. Scaling by Component, Not Uniformly

InfluxDB Clustered lets you tune replicas and resources per component via `AppInstance` or Helm `values.yaml`. Never edit controller-managed StatefulSets/Deployments directly; out-of-band edits may be reverted by controller reconciliation or leave inconsistent topologies.

| Component | When to Scale | Recommended Strategy |
|---|---|---|
| Router | High concurrent write requests, growing request queues | Scale horizontally to increase concurrent write handling; add CPU if Line Protocol parsing bottlenecks |
| Ingester | Rising write throughput, WAL pressure, or persistence backlog | Prefer vertical scaling of CPU/RAM and WAL storage; scale horizontally to spread write load while accounting for coordination overhead |
| Querier | High query concurrency or compute-intensive queries | Scale vertically for CPU/memory/cache; scale horizontally for concurrent query throughput |
| Compactor | Growing Parquet compaction backlog | Typically prefer a single replica with larger CPU/RAM; multiple compactors can raise throughput but are less efficient than vertical scaling in recommended configs |
| Garbage collector | Abnormal GC CPU/memory usage | Do not scale horizontally; scale vertically only with supporting evidence |
| Catalog service | Metadata access/availability bottlenecks | Maintain exactly 3 replicas per Clustered guidance; scale vertically if needed |
| Catalog store (PostgreSQL) | Catalog latency, connection saturation, metadata pressure | Scale per PostgreSQL provider capabilities; prioritize dedicated, HA, and ample connections/IOPS |
| Object store | GET/PUT latency, throughput, or capacity bottlenecks | Scale via object storage service, region, quotas, and network; do not scale by adding InfluxDB Pods |

The default baseline for InfluxDB Clustered is one Router, three Ingesters, one Querier, one Compactor, and one Garbage collector. This is a baseline to start testing; production sizing must reflect actual workloads. Documentation also notes 3 Ingesters provide write-path redundancy. Never reduce ingester counts solely to save resources if durability requires multiple replicas.

### 9.1 Horizontal Scaling via AppInstance

Example increasing Ingester replicas in `AppInstance`:

```yaml
apiVersion: kubecfg.dev/v1alpha1
kind: AppInstance
spec:
  package:
    spec:
      resources:
        ingester:
          requests:
            replicas: 6
```

This snippet illustrates the replica field only; complete files must retain all fields and values matching your cluster version/package. After editing `AppInstance`, apply with your deployment tool. If using Helm, update values and run `helm upgrade` with a pinned chart version.

### 9.2 Not Every Component Scales Horizontally

The Garbage collector is not built for distributed execution and should not be scaled horizontally. The Catalog store sits outside `AppInstance`; scale it through your PostgreSQL provider. Object storage also sits outside `AppInstance` and must be evaluated at the storage backend. Scaling Queriers does not fix an overloaded Catalog or slow object store. Scaling Ingesters does not solve query bottlenecks when Queriers are saturated.

A cluster can survive faults only if its dependencies share matching fault tolerance. Three ingester Pods landed on the same physical host or depending on a single zone/object-store endpoint still share one failure domain. Use node pools, zone spreads, anti-affinity, and storage topology to keep critical replicas out of shared failure domains.

## 10. Kubernetes Networking, Identity, and Security

### 10.1 Network Segmentation

Segregate traffic by function:

- Clients/Telegraf/Grafana access API endpoints only via published Ingress/Services.
- Routers communicate with Ingesters and the Catalog over product-defined internal ports.
- Queriers access Ingesters, Catalog service, and object storage.
- Compactors access object storage and the Catalog.
- InfluxDB Pods access PostgreSQL Catalog, object storage, DNS, and identity services per actual dependencies.
- Kubernetes control plane and node agents receive only required administrative access.

Never expose internal Pods, PostgreSQL, or object storage directly to the Internet. Use NetworkPolicies to restrict east-west traffic by namespace, service account, and port. Validate policies after chart installation because overly strict rules can break health checks or replication traffic.

### 10.2 TLS and Identity

InfluxDB Clustered requires an Ingress controller and TLS certificates. Integrate an identity provider to govern cluster access; enable TLS on API endpoints and internal connections per your environment's security model. Verify hostnames/SANs, certificate rotation, CA trust, and expiration.

Use Kubernetes Secrets or secret manager integrations for:

- Registry pull credentials.
- InfluxDB admin and client tokens.
- Object-store credentials or workload identity references.
- PostgreSQL Catalog credentials.
- TLS certificates/private keys.
- Product license material.

Never commit plaintext secrets to Git or values files. Scope RBAC per service account, separate operator/deployer roles from application writers, and audit Secret read access. When using cloud IAM roles/workload identities, prefer short-lived credentials over static access keys.

### 10.3 Requests, Limits, and Scheduling

Set CPU/memory requests high enough for the scheduler to place Pods onto suitable nodes. Set limits from load tests and component memory/CPU profiles; overly tight limits cause throttling or OOMKills, while overly small requests pack critical Pods onto overloaded nodes.

Use node pools or node affinity to match workloads to hardware:

- Ingester: CPU, memory, and local SSD/WAL latency.
- Querier: CPU/memory and network bandwidth to object storage.
- Compactor: CPU, memory, and compaction I/O.
- Catalog service: network throughput and latency to PostgreSQL.
- Ingress/router: network throughput and connection capacity.

Spread replicas across nodes/zones using topology spread constraints or pod anti-affinity where supported by the product/chart. Inspect scheduler events and Pod placement after every scale event; high replica counts offer little protection if every Pod lands in one failure domain.

## 11. Controlled Upgrades, Rollouts, and Decommissioning

### 11.1 Pin Chart, Image, and Product Versions

Pin InfluxDB versions, Helm chart versions, container image digests, and values. Never use `latest` tags in production. Store `AppInstance`/`values.yaml` in version control, review diffs before applying, and record pre/post-upgrade state.

With the InfluxDB 3 Enterprise Helm chart, a chart-wide image tag can cause all node modes to roll out simultaneously on a single Helm upgrade. Kubernetes does not sequence upgrades across multiple StatefulSets automatically. Use StatefulSet rolling-update partitions to hold downstream modes at the old version, then roll out sequentially in the order recommended by your version's docs. Never assume a plain `helm upgrade` performs a safe database rolling upgrade on its own.

### 11.2 Controlling Disruption During Upgrades

Before rolling out:

1. Verify cluster health with no abnormal WAL/compaction backlogs.
2. Verify object store, Catalog, and WAL volumes.
3. Confirm backups/recovery points and restore access.
4. Set termination grace periods above measured shutdown times.
5. Enable PDBs for multi-replica node modes.
6. Confirm spare cluster capacity so new Pods schedule while old Pods stop.
7. Watch logs, node state, and write/query SLOs after every step.

After each node mode, wait for nodes to return to `running` and verify the write/query path before moving to the next mode. Never drain multiple critical nodes concurrently just because a cluster autoscaler or managed node pool starts maintenance. PDBs limit voluntary disruptions, not zone outages or node crashes.

### 11.3 Host Replacement and Decommissioning

When replacing a host while preserving data, start the replacement node with the exact same node ID and object-store config per Enterprise procedures. When permanently decommissioning, stop the node gracefully, confirm `stopped` state, and only then remove it. Never use remove for restarts or reschedules.

In InfluxDB Clustered, adjust component replicas/resources in `AppInstance` and apply via kubectl/kubit/Helm per your chosen tool. Never edit controller-managed StatefulSet replica counts directly. After scaling down, verify catalog and resource cleanup rather than just counting Pods.
## 12. Validating Production Readiness with Realistic Workloads

Never pick replica counts from generic rules of thumb. Before go-live, build a representative workload with measurable acceptance criteria:

- Ingest: points/s, bytes/s, batch size, write p95/p99, and error/rejection rates.
- Query: concurrency, query p95/p99, response bytes, time ranges, and timeout rates.
- Freshness: delay from write acknowledgement until data is queryable.
- Durability: write behavior/WAL persistence and post-restart recovery.
- Storage: WAL disk latency/free space, object-store GET/PUT latency, throughput, and throttling.
- Metadata: Catalog latency, PostgreSQL connections, CPU, memory, and transaction pressure.
- Compaction: backlog, duration, Parquet file count/size, and ability to keep pace with ingest.
- Kubernetes: Pod restarts/OOMs, CPU throttling, Pending Pods, PVC attach/mount errors, node pressure, and evictions.

### 12.1 Load Testing Sequence

1. **Baseline:** measure write-only and query-only without background interference.
2. **Ramp:** step up write rates/concurrency incrementally; record offered load and achieved load.
3. **Mixed workload:** run ingest alongside dashboard queries, API reads, and background processing.
4. **Burst:** simulate mass device reconnects or large batch spikes over short intervals.
5. **Soak:** sustain production-like load long enough to observe WALs, compaction, memory, and storage growth.
6. **Failure:** restart a Pod/node, drain a worker node, or simulate zone loss or object-store throttling safely.
7. **Upgrade:** execute a rolling upgrade in staging, verifying graceful shutdown, node identity, and compatibility.
8. **Recovery:** restore from backup and measure committed RPO/RTO.

Record version, chart, values/`AppInstance`, schema, data distribution, client version, resource requests/limits, node type, storage class, region, and query mix for every test. Whenever schema or data distribution changes, rerun the baseline.

### 12.2 Autoscaling Needs the Right Signals

CPU utilization alone misses many bottlenecks. Routers may need CPU to parse Line Protocol; Ingesters may be bottlenecked by WAL disks; Queriers may stall on object-store latency; Compactors may build backlogs even with low CPU. Base scaling policies on component-specific metrics and test carefully.

With InfluxDB Clustered, scale component replicas/resources via `AppInstance` or Helm values per product docs. Kubernetes node autoscalers can provision worker nodes when Pods need capacity, yet you should not autoscale component replicas with HPA if the product controller expects management through `AppInstance`.

### 12.3 Go-Live Criteria

Promote a cluster to production only when:

- Workloads meet write/query SLOs at projected peak with remaining headroom.
- Losing one Pod or node causes no loss of committed write durability.
- Node drains/upgrades preserve redundancy above acceptable minimums.
- WAL and compaction backlogs recover after bursts.
- PostgreSQL Catalog and object storage have independent HA, backups, and monitoring.
- Restore drills and credential rotation procedures have been tested.
- Alerting detects Pod, volume, Catalog, object storage, and capacity errors early.
- Operations has runbooks for scaling, upgrading, draining, restoring, and decommissioning.
## 13. Decision Framework: Choosing Kubernetes and the Right Product

| Requirement | Option to Evaluate | Rationale and Limits |
|---|---|---|
| Want OSS, single-node, edge, or non-critical | InfluxDB 3 Core | Open source, single-node; Kubernetes manages Pods/PVCs only, does not create database HA |
| Currently using InfluxDB OSS 2.x and needing Flux | Keep OSS 2.x or plan migration | OSS v2 is single-node; StatefulSets/PVCs aid operations without clustering |
| Existing InfluxDB 1.x OSS system | Keep single node or evaluate Enterprise/migration | OSS 1.13 lacks clustering; multiplying Pods does not create HA |
| Need self-managed clustered database with commercial support | InfluxDB 3 Enterprise | Single-node/multi-node; Enterprise Helm chart is currently beta, so verify support/release before production |
| Must run InfluxDB cluster on Kubernetes and want AppInstance/kubit | InfluxDB Clustered | Commercial Kubernetes-managed product with external Catalog, object store, WAL storage, and ingress |
| Want InfluxDB 3 without operating Kubernetes/database nodes | InfluxDB 3 Cloud or Cloud Serverless | Provider-operated infrastructure; evaluate API, region, SLA, quotas, security, and cost |
| Existing InfluxDB 1 Enterprise cluster | Evaluate keeping product or planned migration | Weigh InfluxQL, Kapacitor compatibility, data migration, and existing cluster operations |

### 13.1 When Is Kubernetes a Good Fit?

Kubernetes fits when an organization already has a platform team and cluster operations; needs standardized deployment/upgrade/observability; can supply persistent storage, object storage, HA PostgreSQL, ingress/TLS, and network policies; and runs workloads large enough to benefit from independent component scaling.

Do not adopt Kubernetes just to "add replicas." For single-node products, Kubernetes reschedules Pods after host failures but does not provide database failover. If workloads are small, one instance handles the load, and the team lacks Kubernetes operational maturity, VMs/bare metal or managed services eliminate unnecessary layers of complexity.

### 13.2 Hidden Costs to Include in the Evaluation

- Cost and operational effort of Kubernetes control planes, node pools, CNI, CSI, and ingress.
- Object storage, PostgreSQL Catalog, WAL disks, backups, network egress, and request charges.
- Licensing/support for InfluxDB Enterprise or InfluxDB Clustered.
- Engineering effort for upgrades, certificates, secret rotation, node lifecycles, and incidents.
- Testing restores and DR for both the database and external dependencies.
- Observability and load-testing costs to know when to scale.

Compare total cost of ownership and recovery time rather than Pod CPU/RAM prices alone.
## 14. Common Mistakes When Deploying InfluxDB on Kubernetes

1. **Scaling OSS/Core replicas to mimic HA.** Pods become isolated databases or share volumes unsupported by multi-writers; select a clustered product first.
2. **Using a Deployment for nodes needing stable identity.** Changing Pod names creates stale catalog entries; use StatefulSets per Enterprise guidance.
3. **Leaving the 30-second default termination grace period.** Large WALs may fail to flush before Kubernetes sends SIGKILL.
4. **Calling remove node in preStop.** Normal rollouts turn into permanent decommissioning.
5. **Scaling controller-managed StatefulSets directly.** For InfluxDB Clustered, change replicas/resources in `AppInstance` or Helm values.
6. **Treating Running Pods as a healthy cluster.** Catalog, object storage, WALs, query paths, and client ingest can still be failing.
7. **Co-locating all replicas on the same node/zone.** A single infrastructure outage wipes out capacity or write redundancy.
8. **Using slow PVCs for WALs.** Write latency and backlogs spike even while CPU stays low.
9. **Overlooking PostgreSQL Catalog or object storage.** Both are critical dependencies with separate lifecycles, HA, and backups.
10. **Confusing the Enterprise chart with the Clustered chart.** Names, `AppInstance`/operators, values, licenses, and support lifecycles differ.
11. **Deploying beta charts without upgrade evaluation.** Pin versions, test in staging, read release notes, and verify support scope.
12. **Putting plaintext secrets in Git/values.** Secrets leak via repositories, CI logs, or Helm release metadata.
13. **Autoscaling solely on CPU.** Misses WAL disk, Catalog, object storage, or compaction bottlenecks.
14. **Assuming Helm uninstall deletes the whole database.** Object storage and catalogs may remain; run dedicated decommissioning steps.
15. **Skipping restore drills or failure tests.** Backups and HA are unproven until recovery within targets is demonstrated.
## 15. Reference Production Architecture Example

Suppose a system ingests metrics continuously from multiple factories while serving concurrent dashboards. Operations already runs multi-zone Kubernetes, managed PostgreSQL, object storage, and SRE practices. One candidate to evaluate is InfluxDB Clustered:

- Dedicated namespace for InfluxDB and kubit/operator.
- Ingress endpoint with TLS, DNS, and identity integration.
- Routers/Ingesters/Queriers placed on tailored node pools; replicas spread across failure domains.
- Ingesters given local/attached SSD volumes for WALs, one PVC per Pod.
- Dedicated object storage for Parquet with least-privilege IAM policies.
- Dedicated PostgreSQL-compatible Catalog store with its own HA and backups.
- Catalog service scaled per documented replica guidance.
- Compactor sized with enough CPU/memory to prevent backlogs; Garbage collector kept unscaled horizontally.
- Proper PDBs and termination grace periods across node modes.
- Telegraf and apps access APIs only through published endpoints; tokens and TLS secrets managed centrally.

Prerequisite docs include a reference sizing profile with a Router/Ingester group x3, three Queriers, and one Compactor, alongside the Catalog store and Kubernetes control plane. Use this as a load-test baseline; note it differs from the default initial cluster topology (one Router, three Ingesters, one Querier, one Compactor, one Garbage collector). Never copy replica counts without benchmarking your actual workload.

If the workload is simply a small edge gateway needing one node without database failover, InfluxDB 3 Core on a single StatefulSet/PVC is simpler. If HA is needed without running Kubernetes, evaluate InfluxDB 3 Cloud. The same time-series use case can lead to different architectures depending on availability requirements and operational maturity.
## 16. Pre-Selection and Deployment Evaluation Checklist

- [ ] Identified InfluxDB product, edition, version, and storage engine.
- [ ] Confirmed product supports clustering/HA rather than inferring from Pod counts.
- [ ] Distinguished InfluxDB 3 Clustered from the InfluxDB 3 Enterprise chart.
- [ ] Verified beta/support status and licensing of the chart/product.
- [ ] Confirmed Kubernetes version, kubectl/Helm/kubit versions, and RBAC permissions.
- [ ] Chose primary configuration source: `AppInstance` or Helm values.
- [ ] Pinned chart versions, image versions/digests, and stored configs in version control.
- [ ] Provisioned ingress, DNS, TLS, and network policies.
- [ ] Provisioned object storage and verified consistency, IAM, capacity, and latency.
- [ ] Provisioned separate PostgreSQL Catalog with HA/backup plans.
- [ ] Allocated local/attached high-speed storage for Ingester WALs.
- [ ] Tested PVCs/storage classes, attach/mount, IOPS, and failure behavior.
- [ ] Used StatefulSets/stable node IDs for Enterprise nodes needing persistent identity.
- [ ] Spread replicas across nodes/zones/failure domains.
- [ ] Set CPU/memory requests and limits from load tests.
- [ ] Set termination grace periods longer than shutdown/WAL flush times.
- [ ] Configured PDBs for multi-replica node modes.
- [ ] Scaled components via `AppInstance`/Helm values per product rules.
- [ ] Collected metrics for Router, Ingester/WAL, Querier, Catalog, object storage, and Compactor.
- [ ] Tested write-only, query-only, mixed workloads, bursts, and soak runs.
- [ ] Tested node restarts, drains, and rolling upgrades in staging.
- [ ] Verified scale-down, restart, and decommission are handled as distinct actions.
- [ ] Tested backup/restore for both the database and off-cluster dependencies.
- [ ] Secured tokens, TLS keys, registry credentials, and object-store secrets.
- [ ] Documented runbooks, on-call ownership, RPO/RTO, and alert thresholds.
- [ ] Confirmed workload meets SLOs with headroom before go-live.
## 17. Conclusion

Kubernetes is a workload orchestration platform, not an automatic clustering engine for InfluxDB. First select the right product and edition: InfluxDB OSS 1.13, OSS 2.x, and InfluxDB 3 Core are single-node; InfluxDB 1 Enterprise offers clustering; InfluxDB 3 Enterprise supports self-managed multi-node; InfluxDB Clustered is the commercial Kubernetes-managed product; and Cloud is the managed choice when you prefer not to operate clusters yourself.

When choosing InfluxDB Clustered, evaluate both Kubernetes and off-cluster dependencies: ingress/TLS, PostgreSQL Catalog, object storage for Parquet, WAL storage for Ingesters, IAM, and registries. Pick `kubectl`, `kubit`, or Helm based on permissions, air-gap constraints, and organizational standards. Scale individual components by bottleneck rather than scaling everything together or modifying replicas outside `AppInstance`/controllers.

With InfluxDB 3 Enterprise on Kubernetes, stable node IDs, StatefulSets, graceful shutdowns, PDBs, and rollout sequencing are essential to prevent stale nodes or lost unflushed writes. Because the Enterprise chart is currently marked beta in docs, verify support status and upgrade paths. Only promote to production once load tests, failure tests, restore drills, and runbooks prove your SLOs and RPO/RTO targets.

### Official References

- [Which InfluxDB 3 should I use? — Product selection](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 1 OSS — High availability and clustering](https://docs.influxdata.com/influxdb/v1/high_availability/).
- [InfluxDB OSS 2.x — Install, including Kubernetes StatefulSet example](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB 3 Enterprise — Deploy on Kubernetes with Helm](https://docs.influxdata.com/influxdb3/enterprise/install/kubernetes/).
- [InfluxDB 3 Enterprise — Node lifecycle and Kubernetes/StatefulSet guidance](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/).
- [InfluxDB Clustered — Install and deploy](https://docs.influxdata.com/influxdb3/clustered/install/).
- [InfluxDB Clustered — Prerequisites and sizing](https://docs.influxdata.com/influxdb3/clustered/install/set-up-cluster/prerequisites/).
- [InfluxDB Clustered — Choose deployment tool and configure AppInstance](https://docs.influxdata.com/influxdb3/clustered/install/set-up-cluster/configure-cluster/).
- [InfluxDB Clustered — Scale your cluster](https://docs.influxdata.com/influxdb3/clustered/admin/scale-cluster/).
- [InfluxDB Clustered — Storage engine architecture](https://docs.influxdata.com/influxdb3/clustered/reference/internals/storage-engine/).
