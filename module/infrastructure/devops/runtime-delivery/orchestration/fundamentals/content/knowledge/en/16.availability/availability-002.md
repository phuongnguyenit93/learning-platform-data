# Distributing Replicas Across Independent Failure Domains

Increasing the replica count only improves availability when replicas do not share a single point that can fail simultaneously. If all three Pods of an application run on the same node, a single node disconnection can take down all three Pods. If the Pods run on different nodes within the same availability zone, a zone-wide outage can still eliminate every replica. Therefore, workloads must be distributed across **independent failure domains** suited to the types of failures the system must tolerate.

In Kubernetes, the scheduler can distribute Pods by node, zone, region, or platform-provided topology labels. Two commonly used mechanisms are **topology spread constraints** to balance Pod counts across domains and **pod anti-affinity** to avoid placing matching Pods in the same domain. These mechanisms control workload placement; they do not replicate data, create additional capacity, or guarantee that dependencies are independent.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to choose failure domains, set scheduling constraints, calculate remaining capacity when a domain is lost, and verify that replicas are actually distributed as designed.

## 1. What Is a Failure Domain?

A failure domain is a group of resources that can be affected together by a single root cause or event. The goal of replica distribution is to reduce the likelihood that one failure removes all replicas at once.

Common failure domains:

| Failure domain | Failure example | Distribution goal |
|---|---|---|
| Container | Process crash, runtime error | Multiple Pod/container instances |
| Node | Host, kernel, kubelet, or NIC failure | Pods placed on different nodes |
| Rack or hardware group | Power loss, switch, or rack network outage | Nodes across different racks |
| Availability zone | Power, network, or storage outage in one zone | Replicas across multiple zones |
| Region | Broad outage, inter-region connectivity loss | Replicas or standby systems across multiple regions |
| Provider/dependent service | Cloud API, DNS, database, or control plane outage | Independent dependencies or separate failover mechanisms |

The Kubernetes scheduler can only use topology information exposed by the cluster. It cannot automatically tell that two nodes share the same rack, UPS, or switch unless that information is represented via labels or policies. Common standard labels:

- **topology.kubernetes.io/region:** the node's region.
- **topology.kubernetes.io/zone:** the node's zone.
- **kubernetes.io/hostname:** the node's hostname identifier.
- Custom labels such as **topology.example.com/rack:** a rack or platform-defined failure domain.

Labels must be assigned consistently. If a node is missing a zone label, or two physically separate zones are assigned the same value, the scheduler may make placement decisions different from the intended design.

~~~mermaid
flowchart TD
    R["Region"] --> Z1["Zone A"]
    R --> Z2["Zone B"]
    R --> Z3["Zone C"]
    Z1 --> N1["Node A1"]
    Z1 --> N2["Node A2"]
    Z2 --> N3["Node B1"]
    Z2 --> N4["Node B2"]
    Z3 --> N5["Node C1"]
    Z3 --> N6["Node C2"]
    N1 --> P1["Replica 1"]
    N3 --> P2["Replica 2"]
    N5 --> P3["Replica 3"]
~~~

The diagram shows three replicas across three different zones. If one node fails, the remaining two replicas can still serve. If all of Zone B is lost, the replicas in Zone A and Zone C remain, provided the surviving components have enough capacity and are independent of that outage.

## 2. Why Placing Replicas on Multiple Nodes Is Not Enough

Spreading by hostname prevents all replicas from landing on a single node. However, multiple nodes can still belong to the same zone, rack, or power domain, meaning they can be affected together by a larger outage.

For example, consider a cluster with six nodes, two per zone. Three replicas are scheduled onto three different nodes, but all three nodes are in Zone A. Node-level spread is achieved, yet zone-level resilience is not.

| Placement of three replicas | Node failure | Zone outage |
|---|---|---|
| Same node | May lose all three | May lose all three |
| Three nodes in the same zone | May lose one or more Pods depending on the node | May lose all three |
| Three nodes across two zones | Reduces node risk; could still lose two replicas if their shared zone fails | At least one replica may survive if the other zone stays healthy |
| Three nodes across three independent zones | Reduces node risk | Two replicas can survive when one zone fails |

Three zones are not always available or necessary. Design decisions must weigh availability targets, cross-zone costs, latency, and capacity. For low-criticality internal services, node-level spread may suffice. For critical APIs, databases, or multi-user control workloads, zone-level spread is often worth considering.

## 3. Topology Spread Constraints: Balancing Pods Across Domains

Topology spread constraints tell the scheduler to balance Pods across topology domains. Each constraint specifies:

- **maxSkew:** the maximum allowed difference in Pod count between the domain with the most matching Pods and the domain with the fewest.
- **topologyKey:** the node label used to partition domains, such as zone or hostname.
- **whenUnsatisfiable:** behavior when the spread target cannot be met.
- **labelSelector:** the group of Pods counted when calculating skew.

Two key values for **whenUnsatisfiable**:

- **DoNotSchedule:** hard constraint. If placing a new Pod causes skew to exceed maxSkew, the scheduler will not place the Pod on that node; the Pod may remain Pending.
- **ScheduleAnyway:** soft constraint. The scheduler may still place the Pod, but prefers nodes that improve distribution.

### 3.1. Example: Spreading Across Zones and Nodes

The Deployment below runs three replicas and sets two constraints: balance across zones and balance across hostnames.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: orders-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: orders-api
      containers:
        - name: api
          image: example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
~~~

With the zone constraint, the scheduler attempts to keep the difference in Pod count across eligible zones to at most 1. The hostname constraint is soft: if suitable nodes are available, the scheduler prefers not to pack Pods onto the same node, yet it can still place Pods when perfect balance is impossible.

Suppose there are three zones (A, B, C) and three replicas. The ideal result is one Pod per zone. When scaling up to four replicas, a valid distribution can be 2/1/1. The purpose of maxSkew is relative balance across domains, not forcing every domain to always hold the exact same number of Pods.

### 3.2. labelSelector Must Match the Workload

The scheduler counts Pods using the selector. If the selector does not match the labels in the Pod template, the constraint will not accurately count the workload's replicas. If the selector is too broad, Pods from another application may be counted in the same group and skew placement decisions.

In the example, the Pod template has the label **app: orders-api**, and both constraints use that same selector. Whenever application labels change or multiple versions run side by side, verify whether the selector counts the exact group of Pods meant to be spread.

### 3.3. minDomains When a Minimum Number of Failure Domains Is Required

On supported Kubernetes versions, the **minDomains** field can require the scheduler to consider distribution satisfied only when a minimum number of topology domains exist. This field is used only with **DoNotSchedule**. If fewer than minDomains eligible domains exist, the global minimum is treated as 0 when evaluating maxSkew.

For example, if the goal is to spread across at least three zones, you can combine minDomains: 3 with DoNotSchedule. When the cluster only has two eligible zones left, the scheduler may keep new Pods Pending instead of concentrating extra replicas into the two remaining zones. This is a policy choice: enforcing minimum spread can reduce Pod schedulability during an outage.

Use minDomains only when your cluster version supports it and operations teams understand the behavior when a zone is lost or nodes are marked unschedulable. If maintaining replica count during degraded conditions takes priority, omit minDomains to allow rescheduling onto surviving domains.

## 4. Pod Anti-Affinity: Avoiding Co-Locating Pods

Pod anti-affinity expresses rules discouraging or forbidding Pods with matching labels from sharing the same topology domain.

There are two levels:

- **requiredDuringSchedulingIgnoredDuringExecution:** hard scheduling rule. A Pod cannot be placed into a domain that already runs a Pod matching the selector.
- **preferredDuringSchedulingIgnoredDuringExecution:** soft rule. The scheduler prefers non-violating placements, yet can still schedule the Pod if no better option exists.

Example of hard anti-affinity by hostname:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: orders-api
        topologyKey: kubernetes.io/hostname
~~~

With this rule, two Pods matching **app: orders-api** cannot be placed on the same hostname. If the workload has five replicas but only four eligible nodes exist, at least one Pod will stay Pending until another node becomes available or conditions change.

If topologyKey is **topology.kubernetes.io/zone**, Pods matching the selector cannot share the same zone. With three replicas and only two zones, the third replica has no valid domain. This is a strict constraint that can leave a workload short on replicas during cluster degradation.

### 4.1. How Anti-Affinity Differs from Topology Spread

| Criterion | Topology spread constraints | Pod anti-affinity |
|---|---|---|
| Goal | Balance Pod counts across domains. | Avoid placing matching Pods in the same domain. |
| Expression | Allows multiple Pods per domain while bounding skew. | Can strictly forbid co-location in a domain when required is used. |
| When replicas exceed domains | Can continue placing Pods according to maxSkew. | Domain-level required anti-affinity can leave extra Pods Pending. |
| Hard/soft levels | DoNotSchedule or ScheduleAnyway. | Required or preferred. |
| Best suited for | Balancing across zones, nodes, or racks. | Isolating replicas or strictly preventing co-location on a node/zone. |

For most workloads requiring balance, topology spread constraints express intent more clearly. Anti-affinity is suited for cases where two replicas must strictly never share a domain, such as a workload requiring at most one member per node.

The two mechanisms can be combined, but avoid overlapping hard constraints that leave Pods with no valid placement.

## 5. Choosing Failure Domains Based on Availability Targets

Not every workload needs distribution to the same level. Choose failure domains based on the outages the system needs to survive.

| Goal | Typical constraints to consider | Question to answer |
|---|---|---|
| Tolerate a container failure | Restart policy, probes, and multiple Pod replicas | Can the application recover when one process fails? |
| Tolerate a node failure | Spread/anti-affinity by hostname | If a node is lost, do remaining replicas have enough capacity? |
| Tolerate a zone failure | Spread by topology.kubernetes.io/zone | Do enough replicas, storage, and networking survive when a zone fails? |
| Tolerate a rack failure | Platform-provided rack label | Are nodes genuinely independent in power and networking? |
| Tolerate a region failure | Multi-region architecture and separate replication | Can DNS, traffic routing, databases, and control planes fail over? |

A standard scheduler schedules Pods within a single cluster. Distributing across multiple regions typically requires multiple clusters, fleet management systems, global load balancers, or multi-cluster architectures. Do not assume adding a topology spread constraint alone deploys a workload across regions.

Some services spread application replicas across multiple zones while still depending on a single database in one zone. When that zone goes down, surviving API Pods stay running but cannot process business requests. Availability must be evaluated across the entire dependency chain, not just Pod placement.

## 6. Calculating Capacity When a Failure Domain Is Lost

Replica distribution only helps if surviving domains have enough resources to continue serving. Capacity planning must verify both normal and degraded states.

For example, consider a cluster with three zones, two nodes per zone, and each node having 8 allocatable CPUs and 32Gi allocatable memory. Nominal capacity is:

| Scope | Allocatable CPU | Allocatable Memory |
|---|---:|---:|
| Per zone (2 nodes) | 16 CPU | 64Gi |
| Three zones | 48 CPU | 192Gi |
| Remaining after losing one zone | 32 CPU | 128Gi |

If total cluster workload requests are 30 CPU and 110Gi memory, workloads fit when all three zones are active, but cannot be fully rescheduled if one zone is lost—because remaining capacity is only 32 CPU and 128Gi before accounting for background workloads, DaemonSets, and headroom.

Account for:

- Total workload requests at maximum replica count.
- DaemonSets and system components running on every node.
- maxSurge during rollouts.
- HPA maxReplicas.
- Other workloads that may be rescheduled after node/zone failure.
- CPU, memory, ephemeral storage, and extended resources.
- Namespace quotas and node pool limits.
- Headroom needed to handle traffic bursts and recovery.

### 6.1. N+1 and Zone-Loss Tolerance

N+1 means the system has enough capacity to keep operating after losing a defined component or domain. In a three-zone cluster, recalculate capacity over the two surviving zones rather than using initial total capacity as the baseline.

For example, suppose three API replicas are placed one Pod per zone. When one zone is lost, the remaining two Pods can keep serving. However, if each Pod can only handle one-third of normal traffic, the system will overload despite having Ready replicas. Size requests, limits, autoscaling, and replica counts so remaining capacity can handle critical load after a failure.

An autoscaler can add nodes to surviving zones if node pools and quotas allow. However, provisioning new nodes takes time and cannot resolve every constraint. Workloads need enough reserve capacity to bridge the autoscaler's reaction window.

## 7. Availability Depends on More Than Replica Count

A service typically spans multiple layers:

- Application replicas.
- Services and the network dataplane.
- DNS and ingress/load balancers.
- Databases or storage.
- Message brokers and caches.
- Identity providers and secret managers.
- Nodes, zones, regions, and the control plane.

If a shared component is a single point of failure, multiple application replicas do not remove that risk. For instance, five API Pods across three zones can still go down if all of them write to a single database primary with no failover.

A simple probability model illustrates the benefit of fault independence. If each domain has failure probability p over a period and failures are truly independent, the probability of all three domains failing together in that period is p³. In practice, however, failures can be correlated via a shared control plane, network backbone, storage backend, configuration, or provider. Do not use this formula as an availability forecast without verifying the independence assumption.

To reduce correlated failures:

- Spread replicas across independent zones and node pools whenever possible.
- Avoid relying on a single node pool constrained to one hardware type.
- Verify that dependencies genuinely support multi-zone operation or failover.
- Place monitoring and alerting outside the failure domain being monitored when possible.
- Test node and zone failures in appropriate environments.
- Maintain runbooks and operational permissions to shift traffic or recover dependencies.

## 8. Readiness, Services, and Traffic Distribution

Topology spread determines Pod placement during scheduling. Readiness determines whether a Pod is eligible to receive traffic. Services and the dataplane distribute connections to eligible endpoints according to their implementation.

A workload may be placed cleanly with one Pod per zone, yet only one Pod is Ready. In that case, live traffic is not balanced across three zones. Conversely, three Ready Pods might all end up in one zone if constraints are missing or did not apply as intended.

Verify both aspects:

1. Are Pods placed in the intended domains?
2. Are Ready endpoints distributed accordingly and serving traffic?

A ClusterIP Service typically balances at the connection/flow level depending on the dataplane and does not guarantee equal per-request distribution by zone. If you need topology-aware traffic routing or to prefer endpoints close to clients, review the traffic distribution or topology-aware routing mechanisms supported by your cluster version and network implementation. Never assume topology spread automatically configures Service traffic routing.

## 9. PodDisruptionBudget Protects Against Voluntary Disruptions

A PodDisruptionBudget (PDB) limits how many Pods may be disrupted concurrently via voluntary eviction operations. Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

With three replicas, minAvailable: 2 requires at least two matching Pods to remain available during PDB-protected disruptions. During node drain, the Eviction API can reject or delay an eviction if it would drop available Pods below the threshold.

A PDB does not:

- Place Pods in different zones.
- Create additional replicas or nodes.
- Prevent sudden node crashes or zone power outages.
- Prevent liveness probes from restarting containers.
- Protect against every direct Pod deletion using DELETE.
- Replace a Deployment's rolling update strategy.

Deployment rollouts are governed by rolling update maxSurge and maxUnavailable. Deployment and StatefulSet controllers do not use PDBs to throttle Pods replaced during their own rollouts; PDBs mainly govern voluntary evictions via the Eviction API, such as node drains. Consequently, PDBs do not replace rollout parameters. Design topology spread, replica counts, PDBs, and rollout strategies together so maintenance does not remove too much serving capacity.

## 10. Stateful Workloads: Pods Across Zones Do Not Guarantee Storage Availability

For stateless workloads, new Pods can be created on other nodes and reload state from external services. For StatefulSets, each Pod may attach its own PVC, and storage backends can be scoped to a zone or node.

For example, a PVC provisioned in Zone A produces a PV with node affinity to Zone A. If Zone A fails, the corresponding StatefulSet Pod may be unable to mount its volume in Zone B. Topology spread cannot move a block volume to another zone if the storage backend does not support it.

Evaluate:

- Which zone(s) does the StorageClass provision volumes in?
- Does volumeBindingMode use WaitForFirstConsumer?
- What topology/node affinity does the PV carry?
- Does the CSI driver support multi-zone attach or volume replication?
- Does the database replicate data to other zones?
- Can failover promote a member that holds complete data?
- Are snapshots/backups stored outside the failure domain?

A database cluster with three Pods across three zones and separate PVCs achieves good workload placement, but data is only protected if database replication or storage replication is configured and verified. Kubernetes does not replicate data between PVCs simply because Pods sit in different zones.

For primary/replica databases, combine topology placement with quorum, replication lag, fencing, and failover. Do not place all leader-eligible voters in the same zone if zone tolerance is the goal, and ensure quorum survives when a zone goes down.

## 11. Rollouts, Scaling, and Incidents Can Alter Distribution

Pod distribution is not static. Replica counts, node capacity, and topology domains change when:

- A Deployment rollout creates new Pods.
- HPA scales replicas up or down.
- A node is drained or cordoned.
- A node or zone loses schedulability.
- Cluster Autoscaler adds or removes nodes.
- Pods are evicted due to node pressure.
- Node labels or taints change.

Topology spread constraints apply when Pods are scheduled. They do not automatically migrate running Pods simply because the current distribution becomes skewed. If a new node is added or labels change, existing Pods are not automatically rescheduled just to rebalance. Rebalancing may require a controlled rollout or manual action; assess disruption impact before proceeding.

With DoNotSchedule, new Pods may stay Pending when no eligible domain exists. With ScheduleAnyway, the scheduler favors improving balance yet may choose a node that increases skew if other constraints and scoring lead to that choice. During cluster degradation, inspect events instead of assuming the scheduler will create capacity on its own.

## 12. Verifying Actual Distribution on the Cluster

After deployment, inspect Pods and node labels to verify whether placement matches the target design.

~~~bash
# View running Pods and nodes
kubectl get pods -n production -l app=orders-api -o wide

# View nodes with zone and region labels
kubectl get nodes \
  -L topology.kubernetes.io/region,topology.kubernetes.io/zone

# Inspect constraints in the Pod template
kubectl get deployment orders-api -n production -o yaml

# Check why a Pod has not been scheduled
kubectl describe pod <pending-pod> -n production

# View recent scheduling events
kubectl get events -n production --sort-by=.lastTimestamp

# Check Ready Pods and rollout status
kubectl get deployment orders-api -n production
kubectl rollout status deployment/orders-api -n production

# Inspect the PDB
kubectl get pdb -n production
kubectl describe pdb orders-api-pdb -n production
~~~

When reading the output:

- Obtain each Pod's nodeName from **kubectl get pods -o wide**.
- Cross-reference nodeName with zone/region labels from **kubectl get nodes**.
- Count Pods per domain; do not rely solely on Pod names or display order.
- Check Pod Ready status, not only the Running Pod phase.
- Read events if Pods are Pending due to topology spread, anti-affinity, taints, or insufficient resources.
- Inspect EndpointSlices to confirm which backends the Service actually uses.

A Pod can stay Pending due to overly strict topology constraints even when the cluster has free CPU and memory. FailedScheduling messages typically report which domains or how many nodes failed to match. During investigation, verify both node labels and Pod selectors.

## 13. Practical Scenario: Losing a Zone

An API has six replicas evenly spread across three zones, two Pods per zone. The Deployment defines readiness probes, the Service selects Ready Pods, and a PDB sets minAvailable: 4.

When Zone B goes down:

1. The two Pods in Zone B stop serving.
2. EndpointSlice updates endpoint status based on Pod readiness and node conditions.
3. The four Pods in Zones A and C continue receiving traffic if they remain Ready.
4. The PDB does not prevent the zone outage; it only governs voluntary evictions.
5. The Deployment/ReplicaSet still attempts to maintain six replicas, meaning replacement Pods must be scheduled in surviving zones.
6. If hard topology constraints or minDomains require all three zones, new Pods may remain Pending.
7. If Zones A and C have sufficient capacity and constraints allow placing Pods in remaining domains, new Pods can be scheduled to restore replica count.
8. If the database or storage only exists in Zone B, the API may still be non-functional even though Pods in the other two zones are Ready.

After an outage, operations teams must confirm their priority: strictly preserve three-zone spread or maintain full replica count across the two surviving zones. These two goals can conflict. Constraints, minDomains, anti-affinity, and capacity must reflect the policy agreed upon before an incident occurs.

## 14. Design and Operations Checklist

Before deploying a critical workload, check:

- [ ] Identify the failures to tolerate: node, rack, zone, or region.
- [ ] Verify that node labels accurately reflect physical failure domains.
- [ ] Choose a replica count appropriate for the number of domains and availability target.
- [ ] Use topology spread constraints to balance across zones and hostnames.
- [ ] Use required anti-affinity only when strictly forbidding domain co-location.
- [ ] Choose DoNotSchedule or ScheduleAnyway based on whether placement or schedulability takes priority.
- [ ] Evaluate minDomains and expected behavior when a zone is lost.
- [ ] Calculate remaining capacity after losing a domain, including HPA maxReplicas and rollout maxSurge.
- [ ] Review PDB, maxUnavailable, and maxSurge as complementary mechanisms.
- [ ] Verify database, PVC, CSI, and storage topology independently of Pod placement.
- [ ] Confirm readiness and EndpointSlices reflect active serving endpoints.
- [ ] Test node/zone failures in a controlled environment.
- [ ] Document recovery runbooks and criteria for confirming service restoration.

## 15. Common Misconceptions

- **"Three replicas tolerate any failure."** If all three sit on the same node or zone, a shared failure can take out every replica.
- **"Placing across three nodes is enough."** Three nodes can still share the same rack or zone.
- **"Topology spread automatically migrates old Pods when balance drifts."** Constraints affect scheduling decisions; running Pods are not automatically moved just to rebalance.
- **"DoNotSchedule is always better than ScheduleAnyway."** Hard constraints protect placement but can leave Pods Pending during cluster degradation.
- **"Anti-affinity and topology spread are the same."** Spread balances counts; anti-affinity can forbid Pods with matching selectors from sharing a domain.
- **"PDB prevents Pod loss during a zone outage."** PDBs govern certain voluntary disruptions and do not prevent sudden infrastructure failures.
- **"Spreading Pods across zones means data is multi-zone too."** Storage and database replication must be designed separately.
- **"Services automatically balance traffic evenly by zone."** Placement and traffic routing are separate layers; verify the dataplane and traffic policies.
- **"When a zone is lost, the scheduler can always reschedule Pods."** Capacity, topology constraints, quotas, storage affinity, and node pools can leave Pods Pending.
- **"Three zones mean three completely independent failure domains."** Zones can still share a control plane, network, identity service, DNS, or platform services.

## 16. Self-Check Questions

1. What is a failure domain, and why can three Pods on three nodes in the same zone still fail simultaneously?
2. Which topology labels are commonly used to spread by region, zone, and hostname?
3. How do maxSkew and whenUnsatisfiable control scheduling decisions?
4. When should DoNotSchedule be used, and when is ScheduleAnyway more suitable?
5. How do topology spread constraints differ from pod anti-affinity in purpose and behavior when replicas outnumber domains?
6. How does minDomains affect scheduling when a zone is no longer eligible?
7. Why must capacity be calculated across surviving zones before claiming zone-loss tolerance?
8. Which types of disruptions does a PDB protect against, and which does it not?
9. Why can a zone-bound PVC prevent a StatefulSet Pod from starting in another zone?
10. What evidence should be checked to prove Pods are actually distributed properly and endpoints are serving traffic?

Distributing replicas across independent failure domains is a decision about workload placement, capacity, and the failure scope a system can endure. Topology spread balances replicas, anti-affinity prevents co-location in the same domain, and PDBs along with rollout policies support controlled maintenance. For availability to truly improve, domains must be sufficiently independent, remaining capacity must carry the load, and databases, storage, networking, and other dependencies must have matching recovery strategies.
