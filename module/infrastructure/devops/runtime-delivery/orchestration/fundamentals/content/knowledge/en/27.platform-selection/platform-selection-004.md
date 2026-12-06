# Evaluating Required Networking, Storage, Scheduling, and Scaling Capabilities

## Why Evaluate a Platform by Workload?

An orchestration platform may support the Kubernetes API yet still fail to meet an application's operational requirements. Workloads may require cross-network connectivity, low-latency volumes, GPU scheduling, or rapid autoscaling when traffic spikes. Comparing only feature counts in product documentation makes it easy for deployment teams to pick a feature-rich platform that lacks the exact capabilities their applications require.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, platform selection must start from workload characteristics and service objectives. Four capability areas directly govern whether workloads can run reliably:

- **Networking:** how Pods communicate with each other, Services, users, and external systems.
- **Storage:** how data persists across Pod lifecycles, and what performance and durability are required.
- **Scheduling:** how the scheduler places Pods onto suitable nodes based on resources, topology, and policies.
- **Scaling:** how the system responds when load increases or decreases at both the Pod and node layers.

Evaluation should combine quantitative requirements, technical limits, operational capability, and testing with representative workloads. A suitable platform meets mandatory requirements at manageable cost and complexity across the cluster lifecycle.

## 1. Starting from Workload Profiles and Service Objectives

Before comparing platforms, profile each workload group. A stateless application handling HTTP requests has different traits from a stateful database, a queue worker, or a GPU batch job.

| Workload group | Networking needs | Storage needs | Scheduling and scaling needs |
|---|---|---|---|
| Stateless Web/API | Ingress, service discovery, egress to dependencies | Usually minimal or no persistent volumes | Multiple replicas, HPA on CPU or request metrics |
| Stateful/database | Stable connectivity, access control, low latency | Persistent volumes, IOPS/throughput, snapshots, and backups | Zone/node-aware placement, controlled scaling |
| Queue worker | Connectivity to brokers and dependencies | May need checkpoints or scratch storage | Scaling by queue depth/age and concurrency limits |
| Batch job | Egress to data sources/destinations, potentially long-running | Large scratch capacity or shared datasets | Resource-based scheduling, deadlines, and schedules |
| GPU/AI workload | High-throughput or inter-node networking | Large datasets, local NVMe, or shared storage | GPU resources, node labels/taints, quotas, and node scaling |
| Monitoring/logging | Collecting telemetry across namespaces/nodes | High retention and write throughput | DaemonSets, gateways, and capacity scaled to ingest rate |

For each workload, record:

- Peak and steady request rates, concurrency, and payload sizes.
- Target latency, error budget, availability, and recovery time.
- Minimum/maximum replicas, startup time, and scaling time.
- CPU, memory, GPU, ephemeral storage, and specialized resources.
- Data capacity, read/write speeds, IOPS, throughput, and growth.
- Required availability zones, recovery requirements, and node/zone fault tolerance.
- Ingress/egress flows, protocols, ports, DNS, and external dependencies.
- Security requirements, tenant isolation, encryption, and administrative privileges.

### Distinguishing Mandatory vs. Desired Requirements

Not every criterion carries equal weight. You can divide them into:

- **Must-have:** if unmet, the workload cannot run or violates service requirements.
- **Should-have:** significantly impacts performance, operations, or cost, though workarounds exist.
- **Nice-to-have:** improves convenience without determining feasibility.

For example, a database workload may require multi-zone persistent volumes and consistent snapshots. A polished dashboard UI is convenient, yet cannot compensate for missing mandatory storage capabilities.

## 2. Overall Evaluation Framework

Evaluate the four core capabilities using the same structure:

1. Identify usage scenarios and representative load levels.
2. Identify required Kubernetes features or platform interfaces.
3. Set measurable acceptance thresholds.
4. Check limits, dependencies, and licensing conditions.
5. Test on a cluster configured close to production.
6. Document evidence, risks, and the operating model.

~~~mermaid
flowchart TD
    W[Workload profile and SLO] --> R[Required capabilities]
    R --> N[Network evaluation]
    R --> S[Storage evaluation]
    R --> P[Scheduling evaluation]
    R --> A[Scaling evaluation]
    N --> T[Representative proof of concept]
    S --> T
    P --> T
    A --> T
    T --> E[Measure and record evidence]
    E --> D[Decision, risks and operating model]
~~~

Do not evaluate each feature as a simple yes/no checkbox. For instance, two platforms may both advertise NetworkPolicy, yet one may fail to enforce policy on certain traffic paths or impose limits on `hostNetwork`. Evaluate semantics, support scope, performance, and verification methods.

## 3. Evaluating Networking Capabilities

Networking determines whether workloads can discover and communicate properly with dependencies. Capabilities to verify include Pod networking, Service networking, ingress, egress, network isolation, IP addressing, and flow observability.

### Pod Networking and Service Networking

Verify:

- Whether each Pod receives an IP address able to communicate per the platform's documented network model.
- Whether same-node and cross-node Pod traffic behaves consistently.
- Whether ClusterIP Services distribute connections to Ready endpoints as expected.
- Whether DNS resolves Service names, namespaces, and external domains.
- Whether the system supports IPv4, IPv6, or dual-stack as needed.
- Whether there are limits on Pods per node, subnet IP counts, or CIDR expansion.
- Whether endpoints and addresses update properly when Pods reschedule.

If the cluster uses VPC-native networking or assigns Pod IPs directly from cloud subnets, check IP address limits and subnet expansion options. If the CNI uses an overlay, measure overhead, MTU, encapsulation, and behavior when traffic traverses nodes or external networks.

### CNI and NetworkPolicy Enforcement

The CNI does more than assign Pod IPs; depending on implementation, it may handle routing, policy enforcement, encryption, observability, or replace part of the Service dataplane.

| Criterion | Evaluation questions |
|---|---|
| NetworkPolicy | Are standard ingress/egress policies supported and enforced on every node? |
| Extended policy | Are FQDN policies, L7 policies, or identity-based policies required? |
| Pod-to-Pod encryption | Is inter-node or inter-zone traffic encrypted? |
| IPAM | Does it manage IP pools, expand CIDRs, and prevent address exhaustion? |
| MTU | Is it compatible with overlays, VPNs, service meshes, and actual network paths? |
| Observability | Are flow logs, policy traces, drop reasons, and metrics available? |
| Upgrades | Do CNI upgrades require node drains or disrupt existing connections? |
| Scale | Can the dataplane handle the projected number of Pods, Services, endpoints, and rules? |

Standard NetworkPolicy primarily controls L3/L4 traffic. If requirements demand HTTP path filtering, workload authentication, or mTLS encryption, also evaluate a service mesh, gateway, or CNI-specific features. Do not treat the mere existence of the NetworkPolicy API as proof that all network security needs are met.

### Ingress, Gateway, and Load Balancing

Inspect the traffic path from clients to workloads:

- Are Ingress or Gateway API supported in a way that fits the deployment model?
- Are load balancers provisioned automatically or configured externally?
- Are internal/external load balancers, static IPs, and health checks supported?
- How are TLS certificates issued, stored, rotated, and renewed?
- Are host/path routing, TCP/UDP routing, or gRPC supported as required?
- Can multiple ingress controllers or gateway classes be deployed for tenants?
- Are there limits on listeners, routes, targets, or load balancers?

Measure the time from creating an Ingress/Gateway until the endpoint serves traffic. Also test configuration changes and failures of controllers, certificates, or load balancers.

### Egress and External System Connectivity

Workloads may need to reach partner APIs, managed databases, object storage, or on-premises systems. Check:

- Whether NAT gateways, egress gateways, proxies, and firewalls meet throughput needs.
- Whether stable source IPs can be maintained when partners require allowlists.
- Whether DNS and routing to private endpoints work.
- Whether private connectivity, VPNs, peering, or dedicated links are supported.
- Whether egress can be controlled by namespace, Pod, FQDN, or identity.
- Whether logs/metrics exist to trace dropped connections.

For endpoints with changing IPs, manual CIDR allowlists create operational overhead. Identify who owns updating DNS, firewalls, and policies when endpoints change.

### Representative Network Testing

Test at least:

1. Pod-to-Pod on the same node and across different nodes.
2. Service discovery via DNS and connections via ClusterIP.
3. NetworkPolicy allowing and blocking intended flows.
4. Ingress via load balancer/Gateway with TLS.
5. Egress to private endpoints and external services.
6. Connectivity during Pod rescheduling or node drains.
7. Throughput, latency, packet loss, and concurrent connections at target load.

Measure p50/p95/p99 latency, throughput, connection errors, retransmits, and node/CNI resource usage. Run tests long enough to surface connection-tracking limits, IP exhaustion, or degradation as endpoint counts grow.

## 4. Evaluating Storage Capabilities

Storage must be evaluated by data semantics and performance, not just volume capacity. One workload may require low-latency block storage; another may require a shared filesystem or object storage for large datasets.

### CSI and Volume Models

Kubernetes uses the Container Storage Interface (CSI) to integrate storage backends with PersistentVolumes and PersistentVolumeClaims. Check:

- Whether the CSI driver is compatible with the Kubernetes version and node OS/architecture.
- Whether StorageClasses dynamically provision volumes on demand.
- Whether block volumes, filesystem volumes, and required volume modes are supported.
- Whether expansion, snapshots, cloning, and topology-aware provisioning are supported.
- Whether attach/detach is automatic and recovers properly after node failures.
- Whether the driver provides clear metrics, logs, alerts, and upgrade procedures.

Understand access modes accurately:

| Access mode | Meaning at the Kubernetes level |
|---|---|
| ReadWriteOnce (RWO) | Volume can be mounted read-write by a single node at a time; multiple Pods on that same node may still use it depending on driver and setup |
| ReadOnlyMany (ROX) | Volume can be mounted read-only by multiple nodes if supported by the driver |
| ReadWriteMany (RWX) | Volume can be mounted read-write by multiple nodes if supported by the driver |
| ReadWriteOncePod (RWOP) | Restricts the volume to read-write mount by a single Pod; requires CSI driver and Kubernetes version support |

Do not infer that RWO means only a single Pod can access it. If a single-Pod guarantee is required, check RWOP and driver support. Access modes describe mount capabilities; they do not replace application-level concurrency locks or consistency mechanisms.

### Choosing Block, File, or Object Storage

| Storage type | Typical fit | Points to evaluate |
|---|---|---|
| Block volume | Databases, single-node volumes, or low-latency I/O workloads | IOPS, throughput, latency, attach time, snapshots, and zones |
| Shared file system | Multiple Pods/nodes needing the same filesystem | RWX, metadata performance, locking, throughput, and mount recovery |
| Object storage | Artifacts, backups, large files, analytics data | API compatibility, throughput, consistency semantics, lifecycle, and IAM |
| Local ephemeral storage | Caches, scratch data, temporary processing | Local speed, capacity, eviction, and data loss when Pods/nodes change |

Object storage usually cannot be mounted like a standard POSIX filesystem without a gateway layer or CSI adapter. Check application semantics before choosing.

### Storage Performance

Do not judge storage solely by advertised maximum IOPS figures. Measure across block sizes, queue depths, read/write mixes, and realistic patterns.

Key metrics:

- IOPS: read/write operations per second.
- Throughput: volume of data read/written per second.
- Latency: time to complete an operation, checking p95/p99 as well.
- Queue depth: number of I/O requests waiting or in flight.
- Availability/error rate: read/write error rate and outage duration.
- Attach/mount time: time until a volume is ready after Pod scheduling.

Test workloads with production-like patterns: random/sequential access, read/write ratios, file sizes, concurrency, and working set size. Measure both in isolation and when multiple workloads share the backend to understand contention and noisy neighbors.

### Durability, Availability, and Recovery

Ask explicitly:

- Is data replicated within one zone or across multiple zones?
- Are snapshots crash-consistent or application-consistent?
- Can volumes be restored to another zone or another cluster?
- Is the reclaim policy Delete or Retain?
- When a PVC is deleted, is the PV/backend volume retained or deleted?
- Are off-cluster backups and restore testing procedures in place?
- What are the actual RPO and RTO?

A PersistentVolume does not automatically equate to a backup. Likewise, snapshots do not replace independent backups if snapshots and source data share the same failure domain or deletion permissions.

### Volume Topology and Scheduling

Some storage backends bind volumes to a zone or node topology. If a Pod is scheduled onto an incompatible node, the volume may fail to attach/mount.

Check:

- Whether the StorageClass uses an appropriate `volumeBindingMode`, such as `WaitForFirstConsumer` when the scheduler must pick topology before provisioning.
- Whether the CSI driver sets accurate topology keys and node affinity.
- Whether Pods can reschedule to another zone if a node/zone fails.
- Whether multi-zone replication meets consistency and latency requirements.
- Whether StatefulSet rollouts or node drains can detach/attach volumes within acceptable timeframes.

Example PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: commerce
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: balanced-rwo
  resources:
    requests:
      storage: 100Gi
~~~

This manifest merely illustrates a PVC request. The `balanced-rwo` StorageClass, topology, encryption, snapshots, and reclaim behavior must be provided and validated by the platform before production use.

## 5. Evaluating Scheduling Capabilities

The scheduler decides which nodes Pods can run on. Scheduling capabilities directly affect resource utilization, availability, replica spreading, and the ability to run specialized workloads.

### Resource Requests and Limits

The scheduler primarily uses resource requests to evaluate whether a node has enough capacity for a Pod. Limits are enforced by kubelet/runtime per resource mechanism; they do not replace requests in standard placement decisions.

Check:

- Whether node allocatable values accurately reflect resources available to Pods.
- Whether requests/limits are set according to workload profiles.
- Whether extended resources such as GPUs or specialized devices are supported.
- Whether ResourceQuotas and LimitRanges are available to control tenant consumption.
- Whether large-memory/CPU Pods or large ephemeral storage Pods can be handled.
- Whether mechanisms exist to detect overcommit and resource pressure.

If requests are set far below actual demand, the scheduler may pack too many Pods onto one node, causing contention and throttling. If requests are too high, the cluster wastes capacity or leaves Pods Pending even when undeclared physical resources remain idle.

### Node Selectors, Affinity, and Taints/Tolerations

The platform should support standard scheduling primitives:

- `nodeSelector` and node affinity to require node types or topology attributes.
- Pod affinity/anti-affinity to place Pods near or away from other Pods.
- Taints/tolerations to dedicate nodes to appropriate workload groups.
- PriorityClass and preemption to handle workloads with different priorities.
- Topology spread constraints to distribute replicas across nodes, zones, or topology domains.
- PodDisruptionBudget to limit certain voluntary disruptions.

Test these features against actual node pool labels, taints, and topology. Do not merely confirm the API server accepts the manifest; observe that Pods land in the intended places and remain schedulable when a node or zone is lost.

### Replica Spreading and Failure Domains

For multi-replica applications, specify whether they must spread across:

- Nodes to reduce the blast radius of a single machine failure.
- Zones to reduce impact when an availability zone suffers an outage.
- Regions or clusters when broader disaster recovery is required.

Pod topology spread constraints help bound replica skew across topology domains. Anti-affinity can also prevent Pods from sharing nodes or zones, though overly strict rules can leave Pods Pending when capacity runs short.

Example:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout
~~~

This example requires spreading Pods labeled `app=checkout` across zones with a maximum skew of 1. It works as intended only when nodes carry valid topology labels and the cluster has sufficient domains/capacity. `DoNotSchedule` can leave Pods Pending if the constraint cannot be satisfied; consider `ScheduleAnyway` when flexible placement takes precedence.

### Scheduling Specialized Workloads

For GPU, high-memory, low-latency, or batch workloads, verify:

- Whether device plugins or drivers advertise extended resources accurately.
- Whether node labels/taints reflect hardware and licensing.
- Whether the scheduler places Pods on nodes of the right type and topology.
- Whether quotas or fair sharing across tenants exist.
- Whether gang scheduling/co-scheduling is supported if distributed workloads need multiple Pods to start together.
- Whether queueing, priority, preemption, or admission mechanisms are suitable.

Gang scheduling is not default Kubernetes scheduler behavior for general workloads; if mandatory, inspect additional scheduler plugins or workload schedulers and their operations.

### Multi-Tenancy and Fairness

In shared clusters, evaluate:

- Namespace isolation, ResourceQuota, and LimitRange.
- PriorityClass and permissions to create/use priorities.
- Mechanisms preventing a tenant from monopolizing all nodes or GPUs.
- Ability to separate noisy workloads from latency-sensitive workloads.
- Processes for granting quotas, tracking usage, and handling quota overages.

A platform with a strong scheduler can still suffer unfairness if tenant quotas, priorities, and policies are poorly designed.

## 6. Evaluating Scaling Capabilities

Scaling has two layers:

1. **Pod scaling:** increasing/decreasing replicas or changing workload resources.
2. **Node scaling:** expanding or shrinking cluster capacity to provide room for Pods.

These two layers coordinate but do not replace one another. HPA adding replicas does not create new machines; a node autoscaler does not know exact business demand unless Pods fail to schedule or receive proper signals.

### Horizontal Pod Autoscaler

HPA adjusts replica counts based on metrics such as CPU, memory, or custom/external metrics. Evaluate:

- Whether the Metrics API is available and reliable.
- Whether custom/external metrics adapters support required data sources.
- Whether metrics are timely and carry the right labels/targets.
- Whether min/max replicas and scale-up/scale-down behavior can be configured.
- Whether HPA interacts cleanly with rollouts, readiness, and Pod disruptions.

Example CPU-based HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

HPA CPU utilization is calculated relative to the CPU requests of the relevant containers. Without proper CPU requests, utilization metrics may not calculate as expected. The 65% value is illustrative; run load tests to determine targets, min/max bounds, and scaling behavior.

### Vertical Pod Autoscaler

VPA can analyze usage and recommend or adjust CPU/memory requests/limits depending on mode and configuration. Evaluate:

- Whether the Kubernetes version and workload controllers in use are supported.
- How VPA behaves in recommendation, initial, or auto modes.
- Whether updating requests triggers Pod evictions/restarts.
- Whether conflicts arise with HPA if both target CPU/memory simultaneously.
- Whether per-container policies and min/max bounds can be applied.

Avoid having HPA and VPA control the same metric in ways that cause oscillation. For instance, HPA scaling on CPU utilization while VPA continuously adjusts CPU requests alters the denominator and scaling behavior. Depending on design, use HPA on custom metrics or separate control roles.

### Cluster Autoscaler and Node Provisioning

Node autoscalers add or remove nodes based on scheduling needs and node group configuration. Questions:

- Are required node types, zones, and instance families supported?
- How long does it take to create a node, bootstrap it, install CNI, and reach Ready?
- Are min/max node bounds and cloud quotas adequate?
- Can nodes scale down safely when Pods have PDBs or local storage?
- Are separate node pools supported for GPUs, memory-optimized, or specialized workloads?
- Can node pools scale from zero, and under what conditions?

A node provisioning controller can pick machine types matching Pod requirements rather than merely expanding a fixed node group. Regardless of solution, measure the time from a Pod entering Pending until the new node is Ready and the Pod begins serving.

### Scale-to-Zero and Event-Driven Workloads

Some background workloads may want to scale to zero when idle. Standard HPA has limitations and its own semantics; scale-to-zero may require an event-driven autoscaler or another mechanism. Check:

- Whether an event/queue metric source exists to trigger scaling from zero.
- Whether an always-on component watches the queue.
- Whether cold start times meet deadlines.
- Whether fluctuating queues risk continuous scale-up/scale-down flapping.
- Whether scaling to zero loses necessary state or connections.

Do not assume every Kubernetes platform supports scale-to-zero identically or that any HPA can scale to zero simply by setting `minReplicas` to 0.

## 7. Measuring Scaling Speed and Stability

Do not measure only the final replica count. Measure the full chain:

1. Load increases or queue backlog builds up.
2. Metrics are collected and the autoscaler detects demand.
3. HPA updates desired replicas.
4. Scheduler searches for suitable nodes.
5. Node autoscaler provisions capacity if needed.
6. Pod pulls its image, mounts volumes, and starts.
7. Readiness passes and the Pod begins receiving traffic.

Metrics to record:

- Detection delay: from load increase until the autoscaler reacts.
- Scheduling delay: from Pod creation until node assignment.
- Node provisioning time: time to create and bootstrap a node.
- Startup/readiness time: from container start until Pod Ready.
- Time-to-capacity: total time until the workload has enough capacity to serve.
- Scale oscillation: frequency of repeated replica scale-up/scale-down cycles.
- Scale-down disruption: failed requests, interrupted jobs, or volume detaches during contraction.

A platform may scale quickly yet oscillate heavily, driving up cost and disruption. Test ramping load up and down across multiple profiles and tune hysteresis, stabilization windows, cooldowns, or scaling behaviors appropriately.

## 8. Testing Interactions Across the Four Capabilities

Networking, storage, scheduling, and scaling do not operate in isolation:

| Scenario | Interactions to test |
|---|---|
| HPA scales up replicas | Scheduler needs node capacity; CNI must allocate IPs; Services/EndpointSlices must update |
| Node autoscaler adds a new node | Node bootstrap must install CNI/CSI; node labels/taints must match scheduling rules |
| Stateful Pod reschedules | Scheduler must pick a node matching volume topology; CSI must detach/attach |
| Node scale-down | PDBs, local storage, Pod disruptions, and volume detaches affect drain capability |
| Multi-zone workloads | Network latency, storage replication, and topology spread interact simultaneously |
| Default-deny network | DNS, metrics adapters, queue brokers, and telemetry collectors may get blocked |
| Scale-to-zero worker | Queue/event sources and identities must work even when workers are at zero |

A POC that tests each feature independently can miss integration failures. For example, a CSI driver works on existing nodes, yet newly autoscaled nodes lack permissions to attach volumes; or Pods scale out, yet the CNI runs out of IPs.

## 9. Criteria Matrix and Weighting

A scorecard helps compare multiple platforms. Weights must reflect workload priorities rather than copying a fixed weight set for every organization.

Example:

| Category | Criterion | Illustrative weight |
|---|---|---:|
| Network | Pod/Service networking, CNI scale, IPAM | 10 |
| Network | NetworkPolicy, egress control, observability | 8 |
| Network | Ingress/Gateway, load balancers, private connectivity | 7 |
| Storage | CSI compatibility, dynamic provisioning, topology | 9 |
| Storage | Performance, durability, snapshot/restore | 10 |
| Scheduling | Resource fit, affinity, topology spread, taints | 8 |
| Scheduling | GPU/extended resources, quotas, and multi-tenancy | 6 |
| Scaling | HPA/custom metrics and behavior | 8 |
| Scaling | Node autoscaling, provisioning time, and quotas | 9 |
| Scaling | Stability, scale-down safety, and cost | 7 |
| Operations | Upgrades, observability, support, and recovery | 8 |

Score each criterion on a 0–5 scale:

| Score | Interpretation |
|---:|---|
| 0 | Not supported or no viable way to meet requirement |
| 1 | Possible only via off-platform workarounds, high risk |
| 2 | Limited support or requires heavy workarounds |
| 3 | Meets basic requirements with known limitations |
| 4 | Meets well, backed by test evidence and operational procedures |
| 5 | Fully meets, tested at target load with stable operations |

Weighted score can be calculated as:

\[
\text{Score} = \frac{\sum_i w_i s_i}{5\sum_i w_i}\times 100
\]

Where \(w_i\) is the criterion weight and \(s_i\) is the score from 0 to 5. Total scores aid comparison, yet must never offset a failed mandatory requirement. If a platform fails a must-have such as NetworkPolicy enforcement or storage recovery, disqualify it or document supplemental solutions before deciding.

### Example Evaluation Table

| Criterion | Platform A | Platform B | Required evidence |
|---|---:|---:|---|
| NetworkPolicy enforcement | 4 | 3 | Allow/deny tests across multiple nodes |
| Dual-stack | 5 | 2 | Pod, Service, and external IPv4/IPv6 routes |
| CSI snapshot/restore | 4 | 4 | Volume restore and data verification |
| RWX workload | 3 | 5 | Concurrent read/write test |
| Topology spread | 4 | 4 | Pod placement when one zone lacks capacity |
| GPU scheduling | 2 | 5 | Device plugin and real GPU workload |
| Node scale-up time | 4 | 3 | Measure Pending-to-Ready under load |
| Custom metric HPA | 5 | 4 | Scale by queue depth |

Scores in the table only illustrate how to record results, not any specific product or provider.

## 10. Designing Comparable Proofs of Concept

A POC should run the same workload suite, application versions, datasets, and load profiles on each platform. If environments differ too widely, results become hard to compare.

### Minimum Workload Suite

1. Stateless API with ingress, Service, readiness, and HPA.
2. Queue worker with custom metrics and scale-down.
3. Stateful workload using PVC, snapshots, and restores.
4. High-CPU/memory batch job, or GPU job if required.
5. Monitoring/logging to measure resource usage and reaction times.

### Test Scenarios

| Scenario | Action | Results to record |
|---|---|---|
| Network baseline | Call Pod-to-Pod and Service on same/different nodes | Latency, throughput, packet loss |
| Network isolation | Enable default-deny then open exact policies | Allow/deny flows and observability |
| Ingress failover | Drain a node hosting backends or restart gateway | Request errors and recovery time |
| Storage performance | Run representative I/O patterns | IOPS, throughput, p95/p99 latency |
| Storage recovery | Delete Pod, reschedule, and restore snapshot | Data integrity, attach time, RPO/RTO |
| Scheduling pressure | Create Pods exceeding capacity or with affinity/taints | Pending reasons and placement accuracy |
| Zone failure | Make one topology domain unavailable in test environment | Pod rescheduling, volume behavior, and availability |
| Pod scale-up | Increase request rate or queue depth | Detection delay and time-to-capacity |
| Node scale-up | Create Pods unschedulable due to insufficient nodes | Node provisioning time and quota behavior |
| Scale-down | Reduce load and shrink replicas/nodes | Disruption, job completion, and resource release |
| Upgrades | Upgrade CNI/CSI or node pools per plan | Downtime, compatibility, and rollback |

Do not run fault injection in production without approval, defined scope, and a recovery plan. A POC can use a dedicated cluster with an equivalent configuration to test failure scenarios.

## 11. Collecting Evidence During the POC

For every test run, save:

- Cluster/provider version, node type, zone, and CNI/CSI versions.
- Manifests, resource requests/limits, labels, taints, and policies.
- StorageClass, volume type, size, and topology.
- Autoscaler configuration, metric source, and min/max bounds.
- Load generator profile, concurrency, duration, and dataset.
- p50/p95/p99 metrics, throughput, errors, resource usage, and scaling times.
- Kubernetes Events, controller logs, application logs, and traces.
- Recovery times, lost or corrupted data, and required manual actions.

Store raw results alongside measurement methods and run conditions. A latency number without payload size, concurrency, region, and run duration is insufficient for decision-making.

### Defining Pass/Fail Criteria Before Running

Examples:

- Pod-to-Pod p99 latency remains below the workload's acceptable threshold at target load.
- NetworkPolicy blocks disallowed traffic and permits required traffic across all nodes.
- PVCs attach/mount within target time after Pod rescheduling.
- Snapshot restores meet RPO/RTO and data passes integrity checks.
- Pods are placed in the right zones/nodes per topology and resource constraints.
- HPA reaches target replicas within scaling time targets without sustained oscillation.
- Node autoscaler adds capacity before queue age or request latency breaches SLOs.

Thresholds must come from workload SLOs and operational requirements. Do not treat these examples as universal defaults for every cluster.

## 12. Risks and Costs to Factor into the Decision

Platform cost is more than node pricing:

- Network egress, NAT, load balancers, IP addresses, and cross-zone traffic.
- Storage capacity, IOPS tiers, snapshots, replication, and backups.
- Idle node capacity reserved for fast scale-up.
- Telemetry ingest, retention, and flow logging.
- Licenses or support for additional CNI, scheduler, storage, or autoscaler components.
- Staffing for upgrades, incident handling, testing, and managing multiple control planes.

An option with low infrastructure cost that demands heavy workarounds can produce a high total cost of ownership. Conversely, managed features can reduce operations while limiting customization or increasing provider dependency.

Also evaluate:

- Costs at steady state and peak load.
- Costs during scale-up and when workloads sit idle.
- Backup/restore and long-term data retention costs.
- Costs of migrating data or moving workloads to another platform.
- Ability to keep standard Kubernetes manifests and limit lock-in.
- Support, SLAs, escalation, and incident resolution times.

## 13. Choosing Managed vs. Self-Managed

Managed Kubernetes generally reduces control-plane operations and simplifies cloud integration, yet still requires managing workloads, policies, node capacity, CNI/CSI behavior, and applications. Some provider-managed components may restrict customization or require supported add-ons.

Self-managed Kubernetes grants deeper control, yet the operations team owns the control plane, etcd, certificates, upgrades, backups, HA, CNI, CSI, and recovery. Assess on-call capacity, automation, and incident processes before choosing.

| Criterion | Managed Kubernetes | Self-managed Kubernetes |
|---|---|---|
| Control plane | Typically operated by provider | Operated by organization |
| Control-plane customization | May be restricted | More flexible |
| Upgrades | Provider workflows/support available | Planned and executed by organization |
| CNI/CSI | Supported integrated options usually available | Selected, installed, and maintained by organization |
| Control-plane backup | Depends on provider and service | Designed and tested by organization |
| Operational burden | Lower for control plane, remains for workloads/nodes | Higher across the full stack |
| Lock-in | May be higher in network, identity, storage integrations | More controllable, yet tied to technical choices |

There is no default best option. Weigh team skills, compliance requirements, existing infrastructure, specialized workloads, and lifecycle costs.

## 14. Decision Examples by Workload

### Platform for Stateless APIs

Requirements:

- Ingress via load balancer, TLS, and hostname routing.
- Reliable service discovery.
- NetworkPolicy isolating frontend/API/database.
- HPA on CPU or request rate.
- Node autoscaler adding capacity when needed.

Prioritize testing ingress failover, network policies, IP capacity, p99 latency, and time-to-capacity. Without local state, storage may not be a decisive factor.

### Platform for Stateful Databases

Requirements:

- Reliable CSI driver and suitable volume topology.
- IOPS and latency meeting workload needs.
- Verified snapshots, backups, and restores.
- Pod rescheduling after node/zone failures.
- Scheduling keeping workloads in compatible topologies.

Prioritize testing data integrity, recovery times, volume attach/detach, multi-zone behavior, and independent backups. Never pick storage solely by capacity or access mode.

### Platform for Queue-Based Workers

Requirements:

- Reliable connectivity to brokers.
- Custom/external metrics for queue depth or message age.
- HPA or event-driven scaling.
- Node autoscaler and scale-down without dropping messages.
- Graceful shutdown, lease/visibility timeouts, and idempotency.

Prioritize measuring queue age, time-to-capacity, cold starts, retry rates, duplicate processing, and scale-to-zero behavior.

## 15. Platform Selection Process

A decision process may include:

1. Collect workload profiles and SLOs from application teams.
2. Classify must-have, should-have, and nice-to-have items.
3. Identify required Kubernetes interfaces and mandatory extension features.
4. Shortlist candidate platforms and verify compatibility/versions/support.
5. Score an initial scorecard using documentation and existing evidence.
6. Design POCs targeting high-risk criteria and must-haves.
7. Run identical workload suites, load profiles, and fault scenarios on each candidate.
8. Summarize performance, reliability, operational burden, and costs.
9. Document limitations, workarounds, owners, and risk mitigation plans.
10. Select the platform, define the reference architecture, and plan phased rollouts.

Do not let an average score mask a critical failure. Mandatory criteria must be evaluated pass/fail first, then compare scores and costs among compliant options.

## 16. Common Evaluation Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Choosing by feature count | Unclear whether features meet real workloads | Use workload profiles and measured tests |
| Testing only same-node Pods | Misses overlay, routing, and cross-zone issues | Test same-node, cross-node, and cross-zone |
| Treating RWO as single-Pod | Chooses wrong storage semantics | Distinguish RWO from RWOP and verify CSI |
| Measuring only max IOPS | Fails to reflect latency and real patterns | Measure p95/p99, queue depth, and read/write mix |
| Testing only HPA | Ignores node capacity and provisioning delays | Measure from metric to Pod Ready |
| Setting overly strict topology spread | Pods stay Pending when zone/node capacity runs short | Test domain loss and evaluate policies |
| Treating snapshots as backups | Data can be lost with the same failure domain | Keep independent backups and run restore drills |
| Not testing scale-down | Jobs get interrupted, volumes detach, or requests fail | Test load reduction and controlled drains |
| Ignoring cross-zone/egress costs | Actual costs exceed estimates | Model traffic patterns and billing |
| Neglecting upgrade/operational burden | Platform becomes hard to maintain after selection | Evaluate lifecycle, support, and team skills |

## 17. Self-Check Questions

1. Why start from workload profiles? **Because APIs, databases, workers, and GPU workloads have different networking, storage, scheduling, and scaling needs.**
2. Does the presence of the NetworkPolicy API prove the CNI enforces policies? **No. Verify the implementation and test actual allow/deny flows.**
3. Does RWO mean only one Pod can mount the volume? **No. RWO restricts read-write mounts to one node; multiple Pods on that same node may still use it depending on the driver.**
4. Why do storage snapshots not replace backups? **Snapshots may share the same failure domain or deletion permissions as the source data and may not ensure application consistency.**
5. Does the scheduler use requests or limits to place Pods? **Typically, the scheduler uses resource requests to evaluate capacity; limits are enforced at the runtime/kubelet per resource type.**
6. Does HPA create new nodes? **No. HPA adjusts replicas; the scheduler and node autoscaler/provisioner handle node capacity.**
7. What should be measured when evaluating scaling? **Detection delay, scheduling delay, node provisioning, startup/readiness, and time-to-capacity.**
8. Why test interactions between CNI, CSI, and autoscalers? **New nodes or rescheduled Pods can expose IPAM, driver, topology, permission, or volume-attach failures.**
9. Can a high total scorecard score override a failed must-have? **No. Must-haves must pass before comparing total scores.**

Orchestration platform selection must rest on the ability to run real workloads. Evaluate networking by traffic paths and policy enforcement; storage by semantics, performance, and recoverability; scheduling by resources, topology, and fairness; scaling by end-to-end time from load signal to ready capacity. Use a scorecard to structure comparisons, yet verify must-haves with a measured POC and fault scenarios. The final decision should factor in operational capability, lifecycle costs, and cross-capability integration risks.
