# Planning Responses for Cluster Capacity Shortages, Node Loss, or Network Disruption

## 1. Why Is a Cluster-Level Response Plan Needed?

A Kubernetes cluster can encounter multiple incidents simultaneously or in sequence: traffic surging past capacity, a node losing power, an entire node pool in one zone becoming unreachable, the control plane losing connectivity to workers, or networking between Pods partitioning. Each scenario impacts a different layer of the system and demands a tailored response.

When a cluster runs short of capacity, Pods can sit in Pending even though Deployments still request full replicas. When a node is lost, workloads on that node can stop serving or be marked unready. When the network partitions, some components keep running while the control plane can no longer observe or control them. Reacting blindly by deleting Pods, scaling replicas, or launching new writers without understanding the old state can escalate the incident into data loss, split-brain, or cascading overload.

A response plan must answer four questions:

1. Which component is failing, and is the blast radius a node, zone, network path, or the whole cluster?
2. Which critical workloads must be protected first, and how much safe capacity remains?
3. Are data, quorum, and write authorities still consistent across a node loss or network partition?
4. In what order should recovery proceed, and what verification gates must pass before returning the cluster to normal operation?

The operational objective is to sustain essential services, contain blast radius, protect data, and verify recovery. Kubernetes provides scheduling, self-healing, eviction, autoscaling, and service discovery; those mechanisms do not replace capacity planning, fencing, backups, quorum design, or incident response workflows.

## 2. Classifying Failure Domains and Blast Radius

Before picking an action, identify the failure domain. An incident can impact a process, a Pod, a node, a zone, a network path, or the control plane.

| Failure Domain | Typical Symptoms | Potential Impact |
|---|---|---|
| Container/process | Container restarts, probe failures, application errors | Single container or Pod unavailable |
| Pod | Pod Pending, CrashLoopBackOff, NotReady | Single replica or single workload |
| Node | Node NotReady, lost kubelet heartbeat, pressure conditions | Multiple Pods on the same node |
| Node pool | Multiple nodes short of capacity or provisioning failures | A group of workloads or compute tier |
| Zone/failure domain | Multiple nodes, storage, or network endpoints lost together | Replicas concentrated in the affected zone |
| Pod-to-Pod network | DNS, routing, CNI, or policy failures | Internal service communication |
| Node-to-control-plane | Nodes stop sending heartbeats or API becomes unreachable | Control plane loses observability/control over nodes |
| Control plane/quorum | API server or control plane datastore unavailable | Management operations, scheduling, and reconciliation disrupted |
| External dependencies | Cloud API, registry, DNS, storage, or provider failure | Provisioning, startup, or requests depending on external services |

Do not conclude the entire cluster has crashed merely because the API server is unreachable. Existing workloads can keep running and serving traffic for a period even while the control plane loses control. Conversely, a healthy API server does not prove the data plane or application network is healthy.

### 2.1. Separating Control Plane and Data Plane

- **Control plane:** API server, scheduler, controller manager, and cluster datastore. It stores desired state, receives operations, and coordinates changes.
- **Data plane:** nodes, kubelet, container runtime, CNI, service routing, and application processes. This is where workloads actually run and serve traffic.

A node can lose connectivity to the API server while containers on the node keep running. Other nodes can keep serving traffic while the scheduler cannot update Pods. Once the network returns, observed state can shift rapidly as nodes resume heartbeats and controllers reconcile.

During control plane or network disruptions, distinguish:
- Can API requests execute?
- Are existing Pods still handling requests?
- Are nodes still sending heartbeats?
- Can replicas still talk to each other and to storage?
- Does stateful software still maintain a single valid leader/writer?

## 3. Pre-Incident Preparation: Knowing Capacity Limits

Capacity is not just total CPU and RAM. The scheduler needs resources matching requests, topology, taints, volumes, devices, and per-node limits.

### 3.1. Available Capacity Differs From Current Usage

Concepts to distinguish:

- **Capacity:** total hardware resources or limits provided by a node.
- **Allocatable:** portion of node resources available to Pods after reserving resources for the OS and Kubernetes components.
- **Requests:** resources requested by a Pod that the scheduler uses to place Pods and track allocation.
- **Limits:** runtime cap on CPU/memory or corresponding resources.
- **Usage:** actual observed consumption at measurement time.

The scheduler primarily evaluates requests and allocatable resources to place Pods. A node with low CPU usage can still reject additional Pods because requests already fill most of allocatable capacity. Conversely, setting requests far below real usage makes nodes prone to overload during traffic spikes.

Beyond CPU and memory, track:

- Maximum Pods per node and Pod density limits.
- Available IP addresses in subnets/CNI.
- Ephemeral storage and inodes.
- Maximum volumes attachable to a node.
- Storage IOPS/throughput limits.
- GPUs or specialized devices.
- Network bandwidth and connection tracking tables.
- Cloud quotas, instance quotas, and provisioning API rate limits.

### 3.2. Reserving Headroom

Never plan for a cluster to run continually near 100% allocatable. Retain headroom to absorb traffic bursts, replace failed nodes, perform rollouts, and host system Pods.

Illustrative example: a cluster has 6 identical nodes, each with 8 allocatable vCPUs. Total allocatable is 48 vCPUs. If workload requests occupy 32 vCPUs, 16 vCPUs of request headroom remain. If the goal is surviving the loss of one node, check whether the remaining 40 vCPUs after losing 8 vCPUs suffice for essential workloads plus load spikes. This aggregate math is only a starting point; topology, Pod slots, IPs, affinity, and storage can render scattered capacity unusable.

Headroom should be sized for:
- Traffic burst magnitude and ramp speed.
- Time needed for node pools to provision new nodes.
- Capacity that must remain when losing a node or zone.
- Minimum replicas required to satisfy SLOs.
- Overhead of `kube-system`, DaemonSets, and node-level agents.
- Cloud provider quotas and subnet IP limits.

### 3.3. Inspecting Capacity With Kubernetes

```bash
kubectl get nodes -o wide
kubectl describe nodes
kubectl top nodes
kubectl get pods -A -o wide
kubectl get pods -A --field-selector=status.phase=Pending
```

`kubectl top` displays current usage and typically requires Metrics Server. It does not replace calculating requests/allocatable or checking scheduling constraints. When Pods stay Pending, inspect exact events via `kubectl describe pod` to see whether the scheduler lacks CPU, memory, Pod slots, volumes, taint tolerations, or topology.

## 4. Designing Workload Priorities During Capacity Degradation

When a cluster loses nodes or runs short of resources, not all workloads carry equal importance. Define retention ordering and load-shedding rules ahead of time.

Sample classification matrix:

| Tier | Examples | Action Under Capacity Shortage |
|---|---|---|
| Tier 0: essential platform | DNS, CNI, CSI, control-plane agents | Protect capacity and scheduling eligibility; monitor separately |
| Tier 1: core services | Transactional APIs, identity, critical services | Preserve minimum replicas and SLOs; prioritize recovery |
| Tier 2: important background | Queue consumers, business schedulers | Reduce concurrency safely; keep backlog bounded |
| Tier 3: non-urgent | Batch jobs, reports, analytics, staging | Pause, scale down replicas, or defer schedules |
| Tier 4: expendable tasks | Experimental jobs, temporary workloads | Stop or delete per owner policy |

Classification must reflect business impact, dependencies, and consequences of stopping. Do not assume every Pod in `kube-system` holds identical priority or every production workload is equally critical.

### 4.1. PriorityClass and Preemption

Kubernetes `PriorityClass` allows the scheduler to prioritize higher-priority Pods. When no suitable node has room, the scheduler can preempt lower-priority Pods to make space for higher-priority Pods.

Example:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: business-critical
value: 100000
globalDefault: false
description: "Reserved for approved core business workloads"
```

Pod referencing the class:

```yaml
spec:
  priorityClassName: business-critical
```

`PriorityClass` does not create extra capacity and does not guarantee scheduling if matching nodes, quotas, IPs, or storage are missing. Preemption also disrupts victim workloads. Do not assign high priority to every team—if everything has high priority, ordering collapses.

Before enabling preemption, clarify:
- Which workloads are allowed to be preempted.
- Which Pods have PDBs and replacement replicas.
- Whether stateful workloads can tolerate disruption.
- Whether high-priority Pods truly require the specified CPU/memory/placement.
- Whether quotas and admission controls prevent teams from inflating their own priority.

PDBs can influence the scheduler's victim selection, yet should never be assumed to guarantee zero disruption under preemption. Test behavior on your actual cluster version.

### 4.2. Shed Load Before Scaling

If downstream dependencies are already saturated, scaling every Pod up can make things worse. Load-shedding measures:

- Lower concurrency in APIs or consumers.
- Apply rate limiting and backpressure to cap new requests/messages.
- Pause non-urgent batch or background workloads.
- Reduce fan-out or disable non-essential features via feature flags.
- Serve cached or bounded-stale data where business rules permit.
- Bound retries to prevent retry storms.
- Keep queue backlogs within limits drainable post-incident.

Never delete Jobs or scale down replicas arbitrarily without checking side effects, data integrity, and recovery paths.

## 5. Responding to Cluster Capacity Shortages

Capacity shortages surface in many forms: Pending Pods, CPU throttling, memory pressure, OOMKilled, DiskPressure, growing queue backlogs, high request latency, or node autoscalers failing to add nodes.

### 5.1. Identifying the Shortage Type

| Symptom | Likely Cause | Investigation Focus |
|---|---|---|
| Pod Pending, Insufficient CPU | CPU requests exceed remaining allocatable | Node allocatable, requests, quotas, non-essential workloads |
| Pod Pending, Insufficient memory | Insufficient memory for requests | Requests, node pools, memory reservations |
| OOMKilled | Container exceeded memory limit or node under memory pressure | Container memory, limits, node pressure, leaks |
| High CPU throttling | CPU limit too low or traffic surge | CPU usage, throttling metrics, requests/limits |
| DiskPressure | Node disk space or inodes low | Image caches, container logs, ephemeral storage, volumes |
| Pod fails to get IP | CNI/subnet out of addresses or IPAM error | Pod IP usage, free subnet IPs, CNI events |
| Volume attach fails | Node attach limit reached or CSI/storage error | Volume attachments, node limits, CSI controller |
| Autoscaler does not add nodes | Cloud quota, node pool max, subnet, or scheduling constraints | Autoscaler logs/events, provider quotas, node pools |
| Latency rises while CPU stays low | Dependency/network/lock/pool bottleneck | Traces, databases, queues, and external services |

Read events and metrics using aligned timestamps. Do not conclude CPU shortage solely because an API slows down; the API might be waiting on a database or network.

### 5.2. Restoring Capacity in Order

A common remediation sequence:

1. **Stabilize load:** curb retries, apply rate limits/backpressure, and stop non-essential batches.
2. **Protect the platform:** confirm DNS, CNI, CSI, node agents, and control plane have adequate resources.
3. **Free capacity safely:** scale down or pause Tier 3/4 workloads per owners/runbooks.
4. **Restore node capacity:** fix broken nodes or provision new nodes.
5. **Verify placement constraints:** affinity, taints, topology spread, Pod slots, IPs, and volumes.
6. **Restore critical replicas:** scale core workloads within dependency limits.
7. **Observe stabilization:** latency, error rates, queue age, resource pressure, and restarts.
8. **Re-enable deferred workloads:** incrementally by group while watching impact.

Do not scale APIs and consumers simultaneously to max if databases, providers, or connection pools lack headroom. Cluster capacity and dependency capacity must be evaluated together.

### 5.3. Autoscalers May Not Help Immediately

Cluster Autoscaler or node provisioning controllers add nodes only when configuration and infrastructure permit. Common reasons new nodes fail to appear:

- The node pool reached max size.
- The cloud account exhausted instance or CPU quotas.
- Subnets ran out of IP addresses.
- No matching instance type is available.
- The zone is experiencing an outage or provider stockout.
- Pods require node labels, taints, GPUs, or volume topologies absent in the node pool.
- The autoscaler does not recognize Pending Pods as schedulable on new nodes.
- Node provisioning or bootstrapping takes considerable time.

When the autoscaler fails to scale up, inspect autoscaler events/logs and provider limits. Do not repeatedly issue manual scale requests if the bottleneck is quotas or subnets; address that underlying limit directly.

## 6. Responding to Loss of a Node or Group of Nodes

Nodes can be lost due to power failure, kernel panic, disk failure, kubelet/runtime crashes, network isolation, or cloud instance termination.

### 6.1. Detecting Node Loss

```bash
kubectl get nodes -o wide
kubectl describe node worker-07
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-07
kubectl get events -A --sort-by=.lastTimestamp
```

Conditions to watch:

- `Ready=False`: the node reported an unready condition.
- `Ready=Unknown`: the control plane has not received heartbeats or status updates within the monitoring window.
- `MemoryPressure`, `DiskPressure`, `PIDPressure`: the node is experiencing corresponding resource pressure.
- `NetworkUnavailable`: node networking is unconfigured or reported down by network components.

The node controller may add taints such as `node.kubernetes.io/not-ready` or `node.kubernetes.io/unreachable`. Detection and eviction timings depend on controller settings, Pod tolerations, and cluster version. Never rely on a hardcoded timing without verifying configuration.

### 6.2. Distinguishing a Dead Node From a Network-Isolated Node

This is the single most critical distinction before handling stateful workloads:

- **Truly dead node:** the machine is powered off or runtime/processes cannot keep running.
- **Network-isolated node:** the machine keeps running yet cannot talk to the control plane or other nodes.
- **Flapping node:** heartbeats and traffic drop intermittently; Pods may restart or network sessions break.
- **Control plane lost path to node:** the API cannot observe real state, even while processes on the node keep running.

When a node is isolated, the API server may mark Pods on it unready and controllers may spawn replacement Pods elsewhere. However, the old Pods may still be running. For stateless apps, risks can be contained by removing traffic routes to old replicas. For stateful apps, two concurrent writers can cause split-brain or data corruption.

Never force-delete a stateful Pod or attach its volume to another node merely because the old Pod shows Unknown. First verify the old node has been fenced or stripped of write authority.

### 6.3. Handling Stateless Workloads

For stateless Deployments:

1. Check Ready replicas across remaining nodes.
2. Confirm Services/EndpointSlices route only to ready endpoints.
3. Confirm replacement Pods can schedule.
4. If capacity is short, shed non-essential workloads or add nodes.
5. Check error rates and latency once traffic shifts onto remaining replicas.

Readiness probes must accurately reflect traffic-serving readiness. Liveness probes should not be so aggressive that slow dependencies trigger cascading restarts.

### 6.4. Handling Stateful Workloads

For StatefulSets/databases/message brokers:

- Check leader, followers, quorum, and replication lag.
- Determine whether the old node still runs processes or holds volumes.
- Check fencing at the compute/storage/database layers.
- Fail over only when the system confirms the old writer's write authority is revoked.
- Verify volume attachments and fencing tokens if supported by storage/database.
- Recover from replicas or backups per defined RPO/RTO.
- Verify data consistency once the system comes back up.

Never assume a StatefulSet guarantees data safety simply because Pods have ordinals and PVCs. StatefulSets provide ordered identity and lifecycles; consistency and failover depend on the application/database/storage.

## 7. Quorum, Fencing, and Split-Brain Risk

Distributed systems typically require quorum to elect leaders or commit writes. Under simple majority voting, a group of $N$ voters needs at least $\lfloor N/2 \rfloor + 1$ voters for a majority.

Examples:

| Voters | Majority Needed |
|---:|---:|
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |

A three-voter group survives losing one voter while retaining majority. With only one voter remaining, the system must halt writes to prevent two sides from both claiming validity. Exact details depend on the consensus protocol and product.

### 7.1. What Is Fencing?

Fencing ensures a node/process loses access to shared resources before another node takes over. Mechanisms can include:

- Powering off or terminating the instance via cloud/hypervisor APIs.
- STONITH or power fencing on supporting infrastructure.
- Revoking leases/locks and enforcing monotonically increasing fencing tokens.
- Storage accepting writes only from the latest token/epoch.
- Database consensus protocols establishing a new leader term.
- Revoking volume attachments via mechanisms guaranteeing exclusive access.

Deleting a Pod object from the API server is not fencing. A delete command does not prove processes on an unreachable node have stopped.

### 7.2. When Quorum Is Lost

If quorum is gone:

1. Halt actions that could introduce new writers or alter topology.
2. Preserve remaining data and state intact.
3. Identify which voters are alive and which are isolated.
4. Restore connectivity or recover nodes per system documentation.
5. If recovering from backups, clearly confirm acceptable data loss per RPO.
6. Re-establish quorum strictly via official product procedures.
7. Verify consistency and replication before reopening write traffic.

Never arbitrarily edit membership or force an old node into the cluster just to hit headcount. Doing so can lose data or break consensus.

## 8. Responding to Network Disruptions or Partitions

Network partitions occur when components cannot communicate across certain network paths. Not all partitions behave the same.

### 8.1. Partition Types

| Disruption Type | Symptoms | Impact |
|---|---|---|
| Pod-to-Pod | Services fail to call each other | Request errors, retries, timeouts |
| Pod-to-Service/DNS | DNS lookups or ClusterIP routing fail | Service discovery and internal connectivity fail |
| Node-to-control-plane | Node heartbeats/API requests drop | Nodes may be marked Unknown/Unreachable |
| Node-to-node | Overlay routing, MTU, or firewall errors | Cross-node Pod communication fails |
| Node-to-storage | Volume timeouts, I/O errors | Stateful workloads hang or error |
| Zone-to-zone | Routing, peering, or backbone errors | Loss of communication across failure domains |
| Control-plane endpoint | API server unreachable | Deploys, scheduling, and administration disrupted |

### 8.2. Distinguishing Control-Plane Partitions From Data-Plane Partitions

If nodes lose connectivity to the API server while Pods still communicate with each other and clients, workloads can keep serving during the control plane disruption. However, node and Pod states stop updating fully; rollouts, autoscaling, and self-healing stall.

If the data plane partitions, the API server may remain healthy while traffic between services or to dependencies fails. Investigate CNI, routes, DNS, firewalls, security groups, NetworkPolicies, service proxy/eBPF, and MTU.

### 8.3. Isolating Network Faults

Check layer by layer:

1. **DNS:** can Pods resolve internal service names and external names?
2. **Service discovery:** do EndpointSlices contain accurate Ready endpoints?
3. **Routing:** are Pod CIDRs, node CIDRs, route tables, and overlay tunnels correct?
4. **CNI:** are node agents Ready, and do logs show IPAM/tunnel errors?
5. **NetworkPolicy:** are ingress/egress policies blocking legitimate flows?
6. **Firewalls/security groups:** are required ports between nodes, control plane, and storage permitted?
7. **MTU:** is packet fragmentation/dropping happening on overlays or VPNs?
8. **External network:** are NAT, egress gateways, load balancers, and DNS resolvers healthy?

Diagnostic commands:

```bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get services,endpointslices -A
kubectl get networkpolicies -A
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
```

Use ephemeral debug Pods or approved network diagnostic tools to test DNS, TCP connections, routes, and MTU. Do not install ad hoc tools onto production nodes during an incident without assessing impact.

### 8.4. Mitigating Impact Before the Network Recovers

- Cap retries and apply exponential backoff with jitter.
- Set timeouts/deadlines within latency budgets.
- Use circuit breakers to fail fast when dependencies are unreachable.
- Buffer traffic in queues temporarily if business logic allows.
- Lower concurrency to reduce pressure on flapping links.
- Keep readiness accurately reflecting serving capability.
- Avoid mass Pod restarts if the fault lies in a shared network path.
- Avoid sweeping NetworkPolicy changes before identifying exact blocked flows.

If a service mesh or CNI runs its own control plane, verify both agent and control plane health for that component. Some traffic may keep flowing on cached config while new policies/configs fail to propagate.

## 9. Recovery Planning by RTO, RPO, and Dependency Order

A response plan needs clear recovery objectives:

- **RTO (Recovery Time Objective):** maximum acceptable time to restore service.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, expressed in time or checkpoints.
- **SLO:** target service quality level over a measurement window.

Recovery sequence should follow dependencies. For instance, an API may depend on DNS, CNI, storage, a database, and an identity service. Starting the API before the database or identity service is ready triggers retry storms and slows recovery.

Sample sequence:

```mermaid
flowchart TD
    A[Detect and classify incident] --> B[Stabilize load, halt risky changes]
    B --> C[Restore control plane and foundational networking]
    C --> D[Restore node and storage capacity]
    D --> E[Restore quorum / stateful dependencies]
    E --> F[Restore platform services and identity]
    F --> G[Restore core workloads]
    G --> H[Restore queue consumers and batch]
    H --> I[Verify SLOs, data, and backlogs]
    I --> J[Reopen traffic and deferred tasks]
```

Actual ordering varies by architecture. DNS and CNI are generally needed for other services to talk; databases often must recover before APIs; queue consumers may need to open only once databases have headroom.

## 10. Cluster-Level Incident Response Procedure

### Step 1: Confirm and Classify

- Identify start time, symptoms, and affected services.
- Distinguish capacity shortage, node loss, network partition, and control plane outage.
- Check recent changes to deploys, node pools, routes, CNI, policies, or cloud infrastructure.
- Record the failure domain and impact severity.

### Step 2: Stabilize the System

- Pause rollouts or infrastructure changes that could amplify risk.
- Limit retries, incoming traffic, or consumer concurrency.
- Pause non-essential batch/analytics workloads.
- Protect DNS, CNI, CSI, and control-plane components.
- Never delete stateful Pods or alter quorum while uncertain whether old nodes are still running.

### Step 3: Assess Remaining Capacity

- Check Node Ready status and node pressure.
- Calculate requests/allocatable across surviving nodes.
- Check Pending Pods, IPs, storage attachments, and quotas.
- Identify which workloads need priority and which can pause.
- Check autoscalers and provider quotas.

### Step 4: Recover the Failure Domain

- Failed node: repair or replace the node, verifying fencing if stateful workloads exist.
- Lost zone: verify replicas in other zones, capacity, and storage topology.
- Network partition: restore routes/CNI/DNS/firewalls within the affected scope.
- Control plane outage: execute the platform's control plane/etcd recovery workflow.
- External dependency outage: apply fallbacks, caches, or queuing if business rules allow.

### Step 5: Restore Workloads in Order

- Restore quorum and storage before write-heavy workloads.
- Bring core replicas to Ready.
- Verify service endpoints and traffic routing.
- Ramp up consumers gradually by concurrency.
- Reopen batch and non-urgent workloads last.

### Step 6: Verify Stability

- Error rates, latency, and throughput return within target thresholds.
- Nodes clear pressure conditions.
- Pending/CrashLoopBackOff Pods drop back to normal.
- Queue backlogs trend downward and oldest message age meets SLO.
- Database quorum, replication, and consistency remain stable.
- No abnormal packet drops or timeouts remain.

### Step 7: Close Incident and Learn

- Document timeline, decisions, and evidence.
- Identify root causes and amplifying factors.
- Create remediation action items with owners and due dates.
- Update capacity plans, runbooks, alerts, and game days.
- Test backups/restores and fencing through regular drills.

## 11. Quick Diagnostic Commands by Scenario

### 11.1. Cluster Short on Capacity

```bash
kubectl get nodes
kubectl top nodes
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
```

Read events to distinguish CPU/memory shortages, taints, affinity, volumes, or admission rejections. Also check node pool max sizes, provider quotas, and subnet IPs.

### 11.2. Node Lost or NotReady

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
```

If node console/SSH access is available per procedure, inspect kubelet, container runtime, disks, memory, kernel, and networking. When a node is unreachable, never assume deleting a Pod object means the old process stopped.

### 11.3. Network Partition

```bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get services,endpointslices -A
kubectl get networkpolicies -A
kubectl describe pod <pod-name> -n <namespace>
```

Verify DNS, endpoints, CNI, routes, firewalls, and paths to storage/control plane across the affected scope. If only one namespace is affected, inspect NetworkPolicies and selectors before changing cluster-wide networking.

## 12. Example: Losing One Node in a Three-Node Cluster

A cluster has three equivalent worker nodes. Key workloads include:
- API: three replicas, needing two Ready replicas to meet SLO.
- Database: three voters, needing quorum of two.
- Queue consumer: four replicas, concurrency reducible during incidents.
- Batch analytics: pauseable.

One worker abruptly loses heartbeats.

Initial analysis:

1. Check Node Ready/Unknown and events; determine whether the node lost power or just networking.
2. Check how many API replicas remain Ready and whether traffic routes properly.
3. Check remaining database voters, leader, and quorum.
4. Calculate capacity on the two surviving nodes by requests, Pod slots, and storage.
5. Check whether replacement Pods stay Pending due to CPU/memory or topology shortages.

Response plan:

1. Pause batch analytics and reduce consumer concurrency.
2. If the node is genuinely dead, verify fencing/storage safety before failing over the database.
3. If the node is merely network-isolated, retain the old writer until fencing proof or consensus revokes authority.
4. Restore database quorum and verify replication.
5. Scale the API within remaining capacity limits; do not exceed the database budget.
6. Provision a replacement node if quotas and subnets permit.
7. Once the new node is Ready, restore consumers gradually and then reopen batch jobs.
8. Monitor API p95/p99, DB replication, queue age, and node pressure.

If the database only has one voter left, never force a new voter or spin up another writer for a quick fix. Preserving data and following database recovery procedures takes precedence.

## 13. Example: Network Partition Between Two Zones

A cluster spans two zones, each holding a portion of API replicas and database voters. A routing error prevents zone A from talking to zone B, while each zone can still reach certain clients or dependencies independently.

Risks:

- Both sides observe different service states.
- Nodes in zone A may lose heartbeats to a control plane placed in zone B.
- Database consensus may permit writes only on the majority side.
- APIs on the side lacking the database leader may see rising timeouts/retries.
- The control plane may create replacement Pods without knowing old processes still run.

How to handle:

1. Identify the broken route/peering scope and which components can still communicate.
2. Identify which zone holds database quorum under the actual protocol.
3. Never start an independent writer on the minority side.
4. Curb traffic to unservable endpoints and lower retries.
5. Restore the network path or shift traffic per a tested failover design.
6. Verify database term/leader, replication, and data consistency.
7. Once networking recovers, check node heartbeats, duplicate Pods, and stale endpoints before reopening full traffic.

Two zones do not guarantee fault tolerance if quorum or dependencies are concentrated improperly. With majority quorum, voter distribution must be designed so expected failure domains still preserve a majority.

## 14. Preparing Runbooks and Drills

Runbooks must be specific enough for on-call responders to act under pressure:

- Diagrams of node pools, zones, subnets, control plane, and dependencies.
- Lists of Tier 0/Tier 1 workloads and owners.
- Minimum capacity remaining after losing a node/zone.
- RTO/RPO and failover criteria for databases/storage.
- Fencing procedures and verification that old writers stopped.
- Pre-tested diagnostic commands.
- Stop criteria, rollbacks, and escalation paths.
- Personnel authorized to modify routes, node pools, quorum, or policies.
- Incident status communication channels per organization policy.

Drills should include:
- Draining or losing a node in staging.
- Simulating a node dropping heartbeats.
- Temporarily blocking a network path in a test environment.
- Ramping load until the node autoscaler must add capacity.
- Building a queue backlog and verifying backpressure.
- Testing database backup restoration and fencing procedures.

Never simulate network partitions or node terminations in production without an approved blast radius plan, authorization, and rollback path.

## 15. Incident Readiness Checklist

Before an incident occurs, confirm:

- Capacity headroom exists to survive losing at least the committed failure domain.
- Requests/limits approximate actual needs.
- Node pools, cloud quotas, subnet IPs, and volume attach limits have been verified.
- Workloads are spread across nodes/zones with suitable topology spread or anti-affinity.
- `PriorityClass` and preemption rules have owners, scope, and tests.
- PDBs match replica counts and availability goals.
- Databases have tested quorum, backups, restores, and fencing.
- Network paths, DNS, CNI, firewalls, and control-plane connectivity are monitored.
- Queues have backpressure, retry budgets, and DLQs.
- Alerts distinguish capacity shortages, node loss, network partitions, and dependency failures.
- Runbooks include stop conditions and owners.
- Game days validate RTO/RPO and recovery order.

## 16. Self-Check

1. Why does an unreachable API server not mean existing workloads have stopped?
2. How do capacity, allocatable, requests, limits, and usage differ?
3. Why does low CPU usage not guarantee the scheduler can place more Pods?
4. When a node is network-isolated, why can force-deleting a stateful Pod cause split-brain?
5. Do PDBs protect against node crashes or network partitions?
6. How does `PriorityClass` help when a cluster is short on capacity? Which limits does it not solve?
7. Why might Cluster Autoscaler fail to create new nodes even with Pending Pods?
8. How many voters does majority quorum need in groups of three and five voters?
9. How does fencing differ from deleting a Pod object?
10. How do control-plane partitions and data-plane partitions exhibit different symptoms?
11. Why should retries and consumer concurrency be lowered during flapping networks?
12. What do RTO and RPO govern?
13. Why should database quorum be restored before reopening all consumers?
14. What conditions must be verified before failing over a writer?
15. Which scenarios should be rehearsed to validate cluster-level response plans?

**Answer Key:**

1. The API server belongs to the control plane. Kubelet/container runtime on nodes can keep running processes and serving traffic despite receiving no new commands.
2. Capacity is total resources; allocatable is the portion available to Pods; requests are what the scheduler uses to place Pods; limits are runtime caps; usage is actual consumption.
3. The scheduler evaluates requests, allocatable resources, and placement constraints. Low usage does not reduce declared requests.
4. The old node may still be running and holding write authority. If a new writer starts before the old one is fenced, two writers can mutate data concurrently.
5. No. PDBs primarily control voluntary evictions via the Eviction API; node crashes and partitions are involuntary disruptions.
6. `PriorityClass` lets the scheduler prioritize and potentially preempt lower-priority workloads. It does not create new capacity, IPs, storage, or quotas.
7. The node pool may be at max size, cloud quotas exhausted, subnets out of IPs, or Pods incompatible with provisionable node types.
8. Three voters require two; five voters require three under majority voting.
9. Deleting a Pod object updates API state; fencing guarantees the old process/node truly loses access to resources or write privileges.
10. Control-plane partitions break observability/control; data-plane partitions break Pod/service communication even while the API stays healthy.
11. Concurrent retries amplify traffic over weak networks/dependencies; reducing concurrency prevents overload and allows recovery time.
12. RTO sets the target recovery time; RPO sets acceptable data loss.
13. Consumers generate write load and retries. Reopening consumers before database quorum/consistency is healthy can corrupt data or prolong the incident.
14. Verify leader/quorum, fencing of the old writer, volume ownership, replication state, and recovery point.
15. Node loss, zone loss, network partitions, capacity exhaustion, autoscaler/provider quota failures, database quorum loss, queue backlogs, and backup restores.
