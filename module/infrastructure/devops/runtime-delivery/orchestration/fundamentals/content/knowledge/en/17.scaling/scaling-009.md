# Scaling Limits for Stateful Applications and Specialized Resources

## Why Does Adding Replicas Not Always Increase Processing Capacity?

Horizontal scaling is commonly understood as adding Pods to handle more requests. For stateless APIs, this is fairly straightforward: spin up more replicas, register them behind a Service, and distribute traffic. For stateful applications or workloads tied to specialized hardware, Pod count is only one piece of the puzzle.

A database may require data synchronization across replicas, primary election, sharding, and maintaining quorum. A message-processing system may be capped by partition counts or parallel consumer limits. An AI workload may require specific GPU models and device memory; adding Pods cannot create GPUs if the node pool has none left. An application relying on local NVMe or zonal volumes may only run on nodes where compatible storage resides.

A **scaling limit** is a practical boundary past which adding replicas or resources no longer increases capacity proportionally—and may even slow down or destabilize the system. Limits can arise from data architecture, synchronization, storage, networking, hardware devices, quotas, node provisioning capacity, or cost.

In container orchestration, distinguish three questions:

- Can the workload create additional Pods?
- Can the scheduler place those new Pods onto nodes meeting every requirement?
- Once new Pods run, can the data layer and dependencies actually handle more load?

HPA can raise Pod counts, but it does not shard databases, add message broker partitions, manufacture GPUs, or migrate data between nodes. Successful scaling requires alignment across the autoscaler, scheduler, storage, application, and data systems.

## Distinguishing Scale Up and Scale Out

The two primary scaling directions carry distinct characteristics:

| Direction | Mechanism | Strengths | Common limits |
|---|---|---|---|
| Scale up (vertical) | Increase CPU, memory, IOPS, or machine spec of one instance | Minimal topology change; avoids part of cross-replica synchronization overhead | Bounded by machine/instance sizes, quotas, and resize time; may require restarts or downtime |
| Scale out (horizontal) | Add instances, Pods, nodes, shards, or consumers | Increases parallelism and can improve fault tolerance | Requires data partitioning, membership coordination, synchronization, networking, and matching capacity |

Scale up works well for monolithic databases or single processes needing large memory. Scale out fits workloads that can safely shard load or data. Many architectures combine both: scale instances up to a practical size, then add nodes or replicas.

Do not judge scaling effectiveness by CPU utilization alone. A database running at just 40% CPU may already be pinned on connection limits, IOPS, lock contention, or replication lag. A GPU workload may show high GPU utilization while actually bottlenecked by CPU preprocessing or data-read speed. Measure the true constraining resource.

## Why Are Stateful Applications Difficult to Scale Out?

### State Is Not Automatically Shared Across Pods

If critical state resides only in one Pod's memory, a new replica does not automatically know about sessions, transactions, or data held by older Pods. Adding replicas sends requests to Pods lacking the required state. Applications must externalize state to shared systems, deliberately use sticky sessions, or implement state replication.

For databases, adding database Pods does not automatically scale writes. Many databases follow a primary-replica model: the primary handles writes while replicas serve reads or failover. Adding read replicas expands read capacity, not write throughput, if every write still hits a single primary. Scaling writes generally demands partitioning/sharding or a controlled multi-writer architecture.

### Synchronization and Replication Add Overhead

With more replicas, data must travel over the network to stay synchronized. Synchronous replication raises write latency because multiple members must acknowledge writes; asynchronous replication introduces replication lag and potential data loss on failover. More members also increase network traffic, connections, and membership management overhead.

If every request locks a record or updates a shared resource, multiple Pods contend for locks. Throughput stops scaling linearly with replica count because lock waits and transaction retries escalate. Measure lock waits, deadlocks, transaction aborts, and replication lag before scaling further.

### Quorum and Member Counts

Distributed systems often use quorum to agree on valid state. Under majority quorum, a cluster of `N` members requires at least `floor(N/2) + 1` members to form a majority. Therefore, adding members does not always improve fault tolerance linearly; topology and failure-domain placement determine whether the cluster survives node or zone outages.

For example, a 3-member cluster tolerates losing one member; a 4-member cluster still requires three members for majority. Adding members may increase capacity or distribution per product design, yet also raises replication overhead and network demands. Follow your specific database/broker guidelines instead of letting HPA vary member counts arbitrarily.

## StatefulSets Do Not Automatically Scale Data Systems

A StatefulSet provides stable identities, ordinal ordering, and dedicated PVCs per Pod via `volumeClaimTemplates`. It suits workloads requiring fixed member identity such as databases, brokers, or distributed storage systems.

However, raising `replicas` on a StatefulSet only creates extra Pods and matching PVCs. It does not automatically:

- Enroll the new node into database or broker cluster membership.
- Re-partition shards, partitions, or existing data.
- Rebalance data across members.
- Promote or reassign primaries/leaders per application policy.
- Update replication factors, quorum, or data cluster topology.
- Verify the new Pod is synced and ready before receiving load.

Example three-member StatefulSet with dedicated PVCs:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: database
          image: registry.example.com/ledger-db:1.0.0
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: fast-zonal
        resources:
          requests:
            storage: 100Gi
```

When increasing `replicas` from 3 to 4, the StatefulSet creates Pod `ledger-3` and a new PVC. The application must run member join, data sync, and health verification before serving. Without an Operator or membership automation, the new Pod may run without properly joining the data cluster.

For stateful workloads, scale-down requires equal care. Lowering replicas deletes the highest-ordinal Pod, yet does not automatically delete its PVC. Retaining PVCs protects data if Pods are recreated, though old data still consumes storage until explicitly cleaned up. Before removing a member, applications typically must decommission it, migrate shards/partitions, confirm remaining replicas hold quorum, and only then decrease Pod count.

## Common Bottlenecks When Scaling Stateful Applications

| Bottleneck | Symptoms | Why adding Pods fails to solve it |
|---|---|---|
| Single-primary writes | Primary CPU/connections high; read replicas idle | All writes still funnel through one node |
| Lock contention | Lock waits, deadlocks, and transaction retries rise | Concurrent replicas compete on the same data |
| Replication lag | Replicas serve stale data or lag climbs | Sync cannot keep up with write rate |
| Connection limits | Connection rejections or long pool waits | Each new Pod opens more connections against a capped database |
| Storage IOPS/throughput | I/O latency climbs despite low CPU | Volumes or backend storage hit hardware ceilings |
| Data locality | Pods Pending due to volume node affinity/topology | New nodes cannot attach existing zonal/local volumes |
| Insufficient partitions/shards | Some shards hot while others sit idle | Uneven data placement; more replicas do not re-shard data |
| Quorum/membership | Members fail consensus or elections drag on | More Pods spawned without updating topology/quorum correctly |
| Network | High latency, retransmissions, or saturated inter-node bandwidth | Replication and peer traffic bottlenecked by network |
| Hot keys/hot partitions | One key or partition absorbs most traffic | Load concentrates on one un-parallelizable unit |

Before scaling, isolate whether the bottleneck sits in compute, storage, network, database semantics, or business logic. Adding Pods helps only when it expands capacity in the constrained layer.

## Autoscaling Stateful Workloads Needs the Right Signals

HorizontalPodAutoscaler (HPA) adjusts workload replicas from metrics. HPA shines when extra Pods directly handle extra load. For stateful workloads, CPU metrics rarely reflect true serving capacity.

Useful signals depend on workload type:

- **APIs/workers:** request rate, pending requests, queue depth, processing time, and CPU/memory.
- **Message consumers:** per-partition lag, unprocessed message counts, and consumption rate; useful consumers remain capped by partition count and consumer group limits.
- **Databases:** connection saturation, query latency, IOPS, replication lag, lock waits, and capacity. These metrics may justify vertical scaling, adding read replicas, or sharding—not blindly adding Pods via HPA.
- **Stream processors:** partition lag, throughput, checkpoint duration, and parallelizable task counts.
- **GPU inference:** request queue, batch wait, GPU utilization, GPU memory, model load times, and batch latency.

HPA computes desired replicas from the gap between current and target metrics, bounded by `minReplicas`, `maxReplicas`, and behavior policies. For percentage CPU utilization, containers must declare CPU requests; without proper requests, HPA cannot compute utilization for those containers.

Example HPA for a stateless worker consuming jobs from a queue:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
```

This example uses CPU to scale independently runnable workers. `maxReplicas` and behavior must align with queue, database, and cluster capacity; never copy sample numbers to production without load testing.

### HPA Does Not Replace Database Scaling Workflows

Do not attach HPA directly to a database StatefulSet simply because CPU climbs. Adding database members may involve bootstrapping, cluster join, data replication, partition rebalancing, and updating client routing. Scaling down may require decommissioning and quorum checks. Without safe automation, HPA can mutate membership faster than the cluster can converge.

Databases typically rely on controlled layered scaling:

1. Vertically scale primary or database node compute/storage when supported and within limits.
2. Add read replicas when read traffic is distributable and consistency semantics allow.
3. Add shards/partitions when a partitioning and rebalancing strategy is in place.
4. Automate these steps only through a database Operator or control plane supporting safe thresholds, cooldowns, and rollback.

## Queues and Consumer Parallelism Limits

High queue depth can signal a need for more workers. Yet useful worker counts may be bounded by partition counts, message ordering, downstream rate limits, or database connection capacity.

For example, a topic with 8 partitions in a consumer group typically feeds at most 8 active parallel consumers at once. Scaling to 20 Pods adds no useful parallelism because 12 Pods receive no partition assignments. When per-customer message ordering is enforced, partition keys can create a single hot partition while others sit nearly idle.

KEDA can scale workloads on event sources such as queue length or consumer lag when KEDA and matching scalers are installed. Scale-to-zero can fit intermittent workers, provided you account for startup times, message pickup latency, and connection persistence. KEDA does not add partitions or fix hot partitions; changing queue topology requires a separate workflow.

## Scaling Limits From Specialized Hardware Resources

Some workloads cannot run on arbitrary nodes because they require dedicated hardware or host configuration:

- GPUs for training or inference.
- FPGAs or specialized accelerators.
- SR-IOV virtual functions, RDMA, or specialized NIC features.
- HugePages for applications needing large memory page allocations.
- CPU pinning, NUMA locality, or devices attached to a specific NUMA node.
- Local NVMe or storage hardware tied to specific node topologies.

The scheduler only places Pods onto nodes advertising matching resources and constraints. Raising replicas when a node pool has no free devices leaves Pods Pending without adding processing capacity.

### Extended Resources and Device Plugins

Devices like GPUs are advertised by nodes as extended resources registered by device plugins. Pods request them under `resources.limits` or matching requests. Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-inference
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-inference
  template:
    metadata:
      labels:
        app: image-inference
    spec:
      nodeSelector:
        accelerator: nvidia-gpu
      containers:
        - name: inference
          image: registry.example.com/image-inference:3.1.0
          resources:
            requests:
              cpu: "2"
              memory: 8Gi
            limits:
              cpu: "4"
              memory: 12Gi
              nvidia.com/gpu: 1
```

`nvidia.com/gpu` is an illustrative resource name; actual names depend on the device plugin and node configuration. GPUs are extended resources and are not overcommitted like standard Kubernetes compute resources. Under standard GPU configurations, a Pod requesting one GPU requires one free physical device visible to the scheduler.

Some platforms support GPU sharing via MIG or time-slicing configured in the device plugin/runtime. That capability belongs to the hardware and plugin—Kubernetes does not arbitrarily split GPUs via fractional numbers on its own. Verify isolation, memory limits, performance, and sharing policies for your specific setup.

### Dedicated Node Pools, Taints, and Tolerations

Nodes with GPUs or specialized hardware are typically isolated into dedicated node pools so ordinary workloads do not consume them. Use labels, taints, and tolerations:

```bash
# Label a GPU node pool (example on a specific node)
kubectl label node gpu-worker-01 accelerator=nvidia-gpu

# Taint the node so only Pods with matching tolerations schedule there
kubectl taint node gpu-worker-01 dedicated=gpu:NoSchedule
```

Pods must declare matching node selectors/affinity and tolerations. A toleration only permits a Pod to be considered for tainted nodes; it does not force placement onto those nodes. Labels or node affinity select nodes with the needed hardware. In production, labels/taints are usually managed via node pools, provisioning systems, or automation rather than manually per node.

When clusters mix GPU models or VRAM capacities, a generic `accelerator=nvidia-gpu` label is insufficient. Distinguish GPU models, memory classes, MIG profiles, or capabilities so Pods do not land on incompatible devices.

### CPU, NUMA, and HugePages

Latency-sensitive or network-intensive workloads may need CPU pinning and memory aligned on the same NUMA node as their attached devices. Kubernetes CPU Manager with the `static` policy can grant exclusive CPUs to qualifying containers—typically Guaranteed QoS Pods with integer CPU requests/limits. Topology Manager aligns CPU and device allocations per node policy.

HugePages must be pre-allocated on nodes; Pods request available HugePage sizes and quantities. Example:

```yaml
resources:
  requests:
    memory: 2Gi
    hugepages-2Mi: 512Mi
  limits:
    memory: 2Gi
    hugepages-2Mi: 512Mi
```

This requests 512 MiB of 2 MiB HugePages; the node must already have that much 2 MiB HugePages pre-allocated. HugePages cannot substitute for standard memory across all allocations; the application must explicitly support using HugePages memory.

## Cluster Autoscaler Cannot Provision Devices Instantly

When Pods sit Pending due to insufficient CPU, memory, or extended resources, Cluster Autoscaler can request adding nodes in a node group if that group matches and the autoscaler determines Pods can run on new nodes. However, provisioning takes time across cloud quotas, stock capacity, booting, device plugins, image pulls, and model warm-up.

For GPUs, you need dedicated node pools, GPU quotas, drivers, device plugins, and cached images. If the node pool hits its quota or the cloud region runs out of GPU capacity, Pods remain Pending even if HPA keeps raising replicas. Cluster Autoscaler cannot invent a GPU type that the node group is not configured to supply.

Ways to reduce wait times:

- Maintain standby nodes or warm pools for latency-sensitive workloads.
- Use separate node pools per accelerator type.
- Check regional quotas and capacity before committing to scale-out SLOs.
- Pre-stage drivers, device plugins, and images before admitting nodes to traffic.
- Cap HPA/KEDA max replicas to actual hardware capacity.
- Use queues or admission control to shed or pace requests when devices are busy.

## Combining HPA, VPA, and Cluster Autoscaler

The three mechanisms manage different layers:

| Mechanism | Changes | Does not solve automatically |
|---|---|---|
| HPA | Workload replica counts | Does not provision nodes or shard data; does not ensure dependencies hold load |
| VPA | CPU/memory requests and optionally limits per mode/config | Does not replace HPA for replica scaling; updates may require Pod restarts depending on mode |
| Cluster Autoscaler | Node counts in node groups | Does not invent quotas/devices absent from node groups; does not manage stateful cluster logic |

CPU-utilization HPA and VPA modifying CPU requests can interfere because utilization depends on requests. Pick a clear strategy: use VPA on workloads without CPU-based HPA, run VPA in recommendation-only mode, or drive HPA via custom/external metrics where appropriate. Never let multiple controllers mutate the same fields or targets without understanding the feedback loop.

For specialized workloads, VPA can recommend container CPU/memory, yet cannot scale GPU counts or switch GPU models. GPU requests are discrete extended resources; changing device types requires updating Pod templates, node selectors/affinity, and node pools.

## Scale-Down Can Be Riskier Than Scale-Up

Scale-down removes replicas or reclaims nodes, yet stateful and accelerator workloads need safe shutdown paths:

- Stop accepting new work before terminating workers.
- Complete, checkpoint, or requeue in-progress tasks.
- Decommission database/broker members and migrate shards/partitions prior to deleting Pods.
- Verify quorum and replication factors remain satisfied.
- Allow Pods to stop cleanly via `terminationGracePeriodSeconds`, `SIGTERM`, and `preStop` hooks.
- Check PVCs, local data, and retention policies before cleanup.
- Avoid scaling down concurrently with node drains or rollouts if both remove capacity simultaneously.

HPA provides `behavior.scaleDown.stabilizationWindowSeconds` and policies to slow replica drops when metrics fluctuate. This reduces flapping; it does not replace database decommission or consumer drain logic. With StatefulSets, ordinal-based scale-down removes the highest-ordinal member; understand how your application handles losing that specific member.

PodDisruptionBudgets constrain voluntary evictions through the Eviction API within their scope, but do not prevent every Pod deletion or node failure. PDBs are also unaware of database quorum; `minAvailable` must align with application membership and decommission workflows.

## Controlling Load on Shared Dependencies

A classic failure occurs when application Pods scale faster than the database. If each Pod opens up to 30 connections and HPA scales to 40 replicas, theoretical connections reach 1,200—before counting workers, migrations, and admin tasks. The database can run out of connections long before CPU peaks.

Control measures:

1. Cap connection pool sizes per Pod from max replicas and the DB connection budget.
2. Deploy connection proxies/poolers where compatible with database protocol and semantics.
3. Cap HPA `maxReplicas` from dependency capacity, not merely cluster compute capacity.
4. Use queues to buffer bursts and process at sustainable backend rates.
5. Separate read/write paths or use read replicas if application consistency permits.
6. Monitor connection waits, query latency, lock contention, and replication lag.

Application scale-out needs bounded ingress. If all replicas simultaneously retry an overloaded dependency, traffic escalates exponentially. Timeouts, backoff, jitter, circuit breakers, and admission control protect dependencies during scale events.

## Measuring Efficiency and Finding Real Limits

Before increasing replicas, measure baseline performance and per-instance throughput. Increase load incrementally and watch when throughput stops rising proportionally.

Key metrics to monitor:

| Layer | Suggested metrics |
|---|---|
| Application | Request rate, throughput, p95/p99 latency, in-flight requests, error rate |
| Database | Active connections, pool wait, query latency, lock waits, deadlocks, IOPS, replication lag |
| Queue/stream | Queue depth, consumer lag, partition utilization, processing rate, retry/dead-letter counts |
| Kubernetes | Desired/ready replicas, Pending Pods, HPA conditions, scheduling events, node allocatable |
| Storage | IOPS, throughput, latency, volume queue depth, attach/mount failures |
| Accelerator | GPU utilization, memory, temperature, device errors, batch size, model load time |
| Network | Throughput, packet loss, retransmissions, peer latency, and inter-node bandwidth |
| Cost | Node-hours, GPU-hours, storage, network egress, and idle capacity costs |

A practical metric is marginal efficiency: compare throughput with `N` replicas versus `N + k` replicas under identical load conditions. If replicas increase by 50% yet throughput grows only 5%, investigate contention or dependency limits before scaling further.

## Diagnosing Pending Pods Lacking Specialized Resources

When Pods request GPUs, HugePages, or other extended resources, the scheduler may report no eligible nodes. Inspect Pod requests, advertised node resources, taints, labels, quotas, and node pools.

```bash
# View Pods and Pending reasons
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production

# View node capacity/allocatable and labels
kubectl describe node <node-name>
kubectl get nodes --show-labels

# View HPA and metrics status
kubectl get hpa -n production
kubectl describe hpa image-inference -n production

# View scheduling and node provisioning events
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# View StatefulSet, PVCs, and volume status
kubectl get statefulset,pvc -n production
kubectl get pods -n production -o wide
```

Common causes:

- `Insufficient nvidia.com/gpu`: no remaining matching GPUs advertised by the device plugin.
- `Insufficient hugepages-2Mi`: nodes have not pre-allocated enough HugePages or other Pods consumed them.
- `node(s) had untolerated taint`: Pod lacks a toleration for the dedicated node pool.
- Node selector/affinity mismatch: Pod requires a GPU model or zone without matching nodes.
- Volume node affinity conflict: PVC/PV is restricted to a different topology than candidate nodes.
- Node pool fails to scale: Cluster Autoscaler lacks a matching group, quotas are exhausted, or the cloud lacks capacity.
- Pod requests too large: CPU/memory/GPU requests cannot fit onto any single node even if total cluster free capacity looks sufficient.

Do not remove GPU requests or drop node affinity just to push Pods into `Running`; that risks scheduling workloads onto incompatible devices or breaking performance. Determine actual workload requirements and add the right capacity.

## Workflow for Designing Scaling on Stateful and Specialized Workloads

1. **Map the state model:** does state live in memory, databases, PVCs, queues, or object storage; who owns write authority?
2. **Identify parallelism limits:** how do shards, partitions, consumer groups, quorum, locks, and hot keys cap useful replicas?
3. **Locate the bottleneck:** is it CPU, memory, IOPS, connections, network, GPUs, HugePages, or quotas?
4. **Select the scaling path:** vertical scale-up, read replicas, sharding, adding consumers, adding GPU nodes, or upgrading storage capacity.
5. **Design member lifecycle:** bootstrap, join, replication, rebalance, decommission, failover, and recovery.
6. **Configure bounded autoscaling:** choose matching metrics, min/max replicas, stabilization windows, scaling policies, and cooldowns.
7. **Align with node provisioning:** node pools, taints/labels, device plugins, quotas, warm pools, and provisioning delays.
8. **Protect dependencies:** connection budgets, queues, rate limits, timeouts, retries, and circuit breakers.
9. **Test scale-up and scale-down:** measure latency, throughput, data consistency, quorum, Pending Pods, and cost.
10. **Define stop conditions:** halt scaling when replication lag, error rates, connection saturation, or costs breach thresholds.

## End-to-End Scenario: Scaling a GPU-Backed Inference System

An image-inference API runs on Kubernetes. Each Pod needs one GPU, and the model consumes substantial device memory. As load climbs, HPA increases replicas, yet the cluster has only two GPU nodes and both GPUs are already allocated. New Pods sit Pending; API latency rises even though desired replicas increased.

To scale properly, coordinate:

- HPA or KEDA driven by queue depth and latency, with `maxReplicas` aligned with expected GPU counts.
- Cluster Autoscaler configured with matching GPU node groups, regional quotas, and capacity.
- Device plugins advertising GPUs once drivers and runtimes are ready.
- Node labels/taints and Pod affinity/tolerations targeting the exact GPU class.
- Pre-cached images and models to shrink warm-up times.
- Readiness probes succeeding only after the model finishes loading and endpoints can serve.
- Request queuing or controlled load shedding when no GPUs remain, avoiding unbounded Pod creation.
- Scale-down occurring only after active requests finish or drain safely.

```mermaid
flowchart TD
    A[Request rate / queue depth rises] --> B[HPA or KEDA raises desired replicas]
    B --> C[Scheduler searches for node with matching GPU]
    C --> D{Allocatable GPU available?}
    D -->|Yes| E[Pod scheduled]
    D -->|No| F[Pod Pending]
    F --> G[Cluster Autoscaler requests GPU node pool]
    G --> H[Node boots, driver and device plugin ready]
    H --> C
    E --> I[Model warm-up and readiness]
    I --> J[Service adds endpoint to serve traffic]
    J --> K[Monitor latency, GPU memory, and queue]
```

If the node pool cannot expand due to quotas or stockout, the autoscaler cannot conjure hardware. The system must cap queues, enforce admission control, or shed overload gracefully. Increasing `desiredReplicas` in HPA is not proof that inference capacity increased.

## Final Selection Principles

For stateless applications, adding replicas is usually the simplest way to grow capacity while nodes and dependencies have headroom. For stateful applications, understand ownership, replication, quorum, sharding, and member lifecycle workflows before automating replica changes. For workloads using GPUs, HugePages, RDMA, or specialized hardware, account for device types, topology, device plugins, quotas, and node provisioning times.

Scale against measured bottlenecks, set bounds from dependency limits, and test both scale-up and scale-down. StatefulSets, HPA, and Cluster Autoscaler orchestrate different layers of the platform; they deliver reliable outcomes only when paired with matching data and hardware architectures. The goal is not maximizing Pod counts, but expanding serving capacity while preserving data consistency, bounded latency, and controlled costs.
