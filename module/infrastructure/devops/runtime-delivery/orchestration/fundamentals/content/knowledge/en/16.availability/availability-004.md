# Evaluating Correlated Failures from Shared Nodes, Zones, Networks, or Storage

Running multiple replicas of an application generally improves availability when a single Pod or node fails. However, replica count alone does not automatically produce high availability. If all Pods sit on the same node, reside in the same zone, traverse the same network path, or write to a single storage backend, a failure in that shared component can take down every replica at once.

This is a **correlated failure**: multiple seemingly independent components are affected together by the same root cause or shared failure domain. Availability design requires identifying shared dependencies, distributing workloads across appropriate failure domains, and verifying that the service continues operating when a domain is lost.

In the **DevOps Orchestration Fundamentals** module, learners study how Kubernetes handles scheduling, discovery, storage, self-healing, and workload lifecycle management on a cluster. This lesson focuses on evaluating correlated failures caused by shared nodes, zones, networks, or storage, so you can determine real redundancy levels and the limits of each approach.

## Learning Objectives

After this lesson, you will be able to:

- Explain correlated failures and distinguish them from independent single-Pod or single-node failures.
- Identify failure domains in Kubernetes architectures and underlying infrastructure.
- Analyze risks when replicas share a node, zone, network path, or storage backend.
- Use topology spread constraints and pod anti-affinity to distribute workloads.
- Evaluate the impact of storage topology, DNS, load balancers, and shared dependencies.
- Build test scenarios for losing a node or zone and verify that the service keeps serving.

## 1. What Is a Correlated Failure?

Suppose a Deployment has three replicas. If one Pod fails due to a process crash, the other two Pods can continue serving. This is an isolated failure where remaining replicas are not directly affected.

However, if all three Pods sit on the same node and that node loses power, all three replicas lose serving capability together. If they run on three different nodes yet all three nodes belong to the same zone experiencing a network outage, the service can still go down. If Pods are spread across multiple zones while sharing a single database without redundancy, a database failure can still prevent every replica from processing requests.

A correlated failure typically exhibits three traits:

- **A shared component or condition:** the same node, zone, switch, route, DNS, storage backend, control plane, credential, or configuration.
- **One root cause affects multiple replicas:** an incident can cause multiple Pods to lose connectivity, lose data, or fail to start simultaneously.
- **Nominal redundancy exceeds real redundancy:** replica count looks large, yet replicas are not independent against the failure mode under consideration.

### Failure Domains

A failure domain is the scope of resources that can be impacted together by a single failure. In a Kubernetes system, failure domains can be nested:

| Failure domain | Example root cause | Potential blast radius |
|---|---|---|
| Container/process | Bug, deadlock, OOM, broken image | One or more containers sharing the same image/config |
| Pod | Pod sandbox failure, volume mount error | One Pod |
| Node | Power loss, kernel panic, kubelet/runtime failure | Pods on the same node |
| Rack or host group | Power failure, top-of-rack switch failure | Multiple nodes in the same physical area |
| Zone | Power, network, or infrastructure outage in an availability zone | Multiple nodes and storage in that zone |
| Region | Network, control plane, or regional service outage | Multiple zones in a region |
| Network path | Shared router, firewall, NAT, DNS, or load balancer | Workloads relying on that path |
| Storage backend | Storage cluster, CSI control plane, or data pool failure | Multiple PVCs/Pods sharing the backend |
| Control plane | API server, etcd, or cluster management outage | Scheduling, reconciliation, and administrative actions |
| Config/credentials | Bad Secret, expired certificate, faulty policy | All replicas sharing that config or identity |

Actual failure domains depend on the cloud provider, virtualization platform, and cluster architecture. Two nodes with different names do not necessarily belong to two independent failure domains; they may share a rack, switch, or zone.

## 2. Why Replica Count Alone Does Not Guarantee Availability

When replicas are independent and the service only needs at least one active replica, the chance of all replicas failing simultaneously drops rapidly as replica count increases. Assuming equal replica availability and independent failures:

\[
A_{\text{replicas}} = 1 - (1-A_{\text{replica}})^n
\]

For example, if each replica has 99.9% availability, two replicas with independent application failures have a theoretical availability of:

\[
1-(1-0.999)^2 = 0.999999
\]

That corresponds to roughly 99.9999% for the replica tier alone under a simple model. However, the independence assumption often fails when replicas share underlying infrastructure.

A service also relies on networking, storage, databases, DNS, and ingress paths. When those components are required, overall availability is bounded by shared dependencies. In an illustrative model where two independent replicas have 99.9% availability yet share a database with 99.9% availability:

\[
A_{\text{service}} \approx
0.999 \times [1-(1-0.999)^2]
\]

The result is roughly 99.8999%, assuming the database and replica tier are independent. Adding a second replica does not make the shared database more available. If the database is a single point of failure, increasing application replicas does not eliminate it.

Availability formulas are only meaningful when dependency models and independence assumptions are stated clearly. Do not multiply or add percentages mechanically when correlated failures exist, failover depends on the same control plane, or multiple components share the same outage trigger.

## 3. Correlated Failures from Sharing a Node

Placing multiple replicas on the same node creates a shared point of failure. When the node loses power, suffers a kernel panic, runs out of resources, or loses kubelet/runtime operation, all Pods on that node can lose serving capability together.

### Common Scenarios

- A Deployment has three replicas, yet the scheduler places all three on one node because no spread constraints exist.
- A node hits MemoryPressure or DiskPressure, causing multiple Pods to be evicted or restarted together.
- A container runtime failure prevents containers on the node from starting or disrupts running ones.
- The node's CNI or network interface fails, disconnecting Pods on the node even while processes remain running.
- A node is drained for maintenance, yet the cluster lacks headroom to reschedule Pods onto other nodes.

### Spreading by Hostname

Pod topology spread constraints can distribute replicas across nodes using the **kubernetes.io/hostname** topology key. Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

With three eligible nodes and three replicas, this configuration promotes balanced placement by hostname. **maxSkew: 1** limits the Pod count difference across evaluated topology domains; **DoNotSchedule** keeps Pods Pending if the constraint cannot be met.

Another option is pod anti-affinity, forbidding Pods with matching labels from sharing a hostname. Required anti-affinity can prevent scheduling if fewer eligible nodes than replicas exist. Soft preference offers more flexibility, yet does not guarantee distribution in every case.

Node-level spreading tolerates single-node failures, yet does not protect against rack, switch, or zone outages if those nodes still share underlying infrastructure.

## 4. Correlated Failures from Sharing a Zone

An availability zone is typically a separate infrastructure domain within a region with its own power, networking, and compute resources. If all replicas run in the same zone, a zone outage can take out every replica even when each Pod sits on a different node.

### Spreading Across Multiple Zones

When a cluster spans nodes in multiple zones, you can use a topology spread constraint with the key **topology.kubernetes.io/zone**:

~~~yaml
spec:
  replicas: 6
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
~~~

With three eligible zones, six replicas can be placed evenly at two Pods per zone. When one zone goes down, replicas in the surviving zones can keep serving if networking, dependencies, capacity, and storage permit.

**topology.kubernetes.io/zone** must be applied accurately to nodes matching real infrastructure. Never fabricate labels to simulate multiple zones. If nodes physically sit in one zone yet carry different zone labels, the scheduler will spread by label without achieving physical independence.

### Spread Constraints and Schedulability

**DoNotSchedule** can leave Pods Pending when a zone fails or lacks nodes. This can be a safe behavior if you want to avoid piling all replicas into one surviving failure domain, yet it can also reduce capacity during an incident. **ScheduleAnyway** lets the scheduler prefer minimizing skew while still placing Pods when ideal balance is unreachable.

Choose behavior according to your goal:

- If avoiding replica concentration takes priority, accept some Pending Pods when topology is insufficient.
- If maintaining replica count takes priority, allow skewed placement when a zone is unavailable, while assessing concentration risk.
- For critical workloads, combine zone spreading with sufficient headroom in surviving zones.

### Zone Tolerance Requires More Than Pod Spread

To survive a zone loss, verify:

- Surviving zones have enough CPU and memory to run critical workloads.
- Load balancers or gateways can route traffic to active zones.
- DNS, NAT, firewalls, routes, and inter-zone connectivity do not depend on the failed zone.
- Storage and databases have replicas or data access paths in surviving zones.
- Dependencies such as brokers, caches, identity services, and secret managers are not confined to that zone.
- Failover does not require manual steps dependent on an affected control plane.

## 5. Correlated Failures from Sharing a Network

Pods may run across multiple nodes and zones yet still fail to communicate if a shared network path fails. Network failures can occur at many layers:

- Node CNI plugins or dataplanes.
- Overlay networks, routing, or tunnels between nodes.
- Shared switches, routers, firewalls, or route tables.
- NAT gateways or egress gateways shared by many workloads.
- DNS resolvers or service discovery.
- Load balancers, ingress controllers, or external gateways.
- Misconfigured network policies or security rules deployed broadly.

### Example of a Single Network Point of Failure

Suppose application Pods are distributed across three zones, yet every request to a database in a private network traverses a single firewall cluster. If that firewall loses connectivity or receives a broken rule update, all three zones lose database access. Application replicas stay Running and Ready if readiness probes do not check that dependency, yet business requests fail.

### Reducing Network Correlated Failures

- Avoid funneling an entire zone's traffic through a single NAT, firewall, or gateway when high availability is required.
- Use multiple instances or paths where the platform supports it; verify whether they are truly independent or share a control plane/backend.
- Deploy redundant DNS resolvers and test both internal and external resolution paths.
- Spread ingress/gateways across multiple nodes and zones; configure health checks to remove failing instances.
- Monitor packet loss, retransmissions, connection errors, DNS latency, conntrack usage, and network throughput.
- Test paths from clients to Services, Pod-to-Pod, and Pod-to-external dependencies.

NetworkPolicies or CNI configurations can apply across many Pods simultaneously. One bad policy change can trigger a correlated outage even when physical components remain healthy. Roll out policy changes carefully and verify connectivity before and after updates.

## 6. Correlated Failures from Sharing Storage

Multiple Pods can depend on a single storage backend. When that backend, storage controller, or storage network fails, multiple workloads lose read/write access together.

Common scenarios:

- Multiple PVCs reside on the same storage pool or appliance.
- Databases and backups write to the same backend, overloading it.
- The storage controller or CSI control plane cannot provision or attach volumes.
- The network path to NFS or a storage array is severed.
- Zone-affined volumes prevent Pods from moving to another zone.
- A firmware bug or administrative action affects multiple volumes on the same system simultaneously.

### PVC Bound Does Not Prove Storage Independence

A **Bound** PVC only indicates that the claim is bound to a PV. It does not prove the volume has an independent backend, adequate performance, cross-zone replication, or resilience when the storage system fails. Multiple PVs can simply be logical volumes carved out of the same storage pool.

Access modes do not replicate data either. **ReadWriteOnce** or **ReadWriteMany** describe how a volume can be mounted according to backend capabilities; they do not automatically provide replication, backups, or consistency groups.

### Storage Topology and Failover

With zone-scoped block storage, a volume may only attach to nodes within that zone. When the zone fails, replacement Pods in other zones may remain Pending because the volume cannot move. **WaitForFirstConsumer** helps the scheduler and provisioner coordinate topology selection when provisioning new volumes, yet does not turn an existing zone-bound volume into a multi-zone volume.

To survive storage or zone failures, identify whether the backend uses synchronous or asynchronous replication, its failover mechanism, re-attach duration, RPO/RTO, and how the application recovers once a volume attaches. Snapshots stored on the same backend do not provide independent protection against failures of that backend.

### Reducing Shared Storage Points of Failure

- Use storage classes and backends with redundancy matching data criticality.
- Separate primary data volumes, replicas, snapshots, and backups across failure domains.
- For databases, rely on tested native replication and failover rather than StatefulSets alone.
- Separate backup/analytics I/O from transactional backends if they can contend on I/O.
- Monitor latency, IOPS, throughput, queue depth, capacity, backend health, and CSI events.
- Rehearse losing a storage path or failing over a backend in a controlled environment.

## 7. Correlated Failures from Shared Configuration, Images, and Dependencies

Not all correlated failures come from hardware. A release can trigger a simultaneous outage if all replicas run the same buggy image, wrong ConfigMap, expired Secret, or incompatible policy.

Examples:

- A new image contains a bug crashing processes in every Pod.
- A production ConfigMap changes the database endpoint to an invalid address.
- A shared Secret rotates without the application reloading it.
- An expired TLS certificate causes all dependency connections to be rejected.
- An RBAC change revokes a controller's permission to update resources.
- A new NetworkPolicy blocks traffic from every replica to the broker.

Ways to reduce risk:

- Release via canary or bounded rolling updates, checking readiness and SLOs before expanding.
- Track traceable image digests and configuration versions; maintain a rollback path.
- Separate credentials by environment and workload; manage rotation and expiration.
- Validate policies and manifests in pipelines before applying them.
- Avoid leaving all replicas dependent on a single credential or endpoint without fallback.
- Use circuit breakers, retries with backoff, and timeouts to keep dependency failures from cascading.

Adding replicas does not help if every replica hits the same logic bug or bad configuration. When the root cause is a common-mode software or configuration fault, roll back or fix the shared cause.

## 8. Analyzing Dependency Graphs and Single Points of Failure

An effective way to uncover correlated failures is to map the service's dependency graph. Starting from a user request, trace every component required to complete a transaction:

~~~text
Client
  |
  v
External Load Balancer
  |
  v
Ingress / Gateway
  |
  v
Service -> EndpointSlice -> Catalog Pods
                           |       |
                           v       v
                        Database  Cache
                           |
                           v
                      Persistent Storage
~~~

Then ask for each component:

1. How many independent instances or paths exist?
2. Do instances share a node, zone, rack, network path, or backend?
3. If this component fails, what alternate path can requests take?
4. Is failover automatic, or does it require manual intervention?
5. Do detection and recovery times fit within the SLO?
6. Which configurations, credentials, or control planes could take down multiple instances at once?

A dependency is a shared point of failure when multiple branches of the graph rely on it without an available fallback path. For example, three application replicas across three zones that all depend on one database primary without failover still leave the database as a shared point of failure.

### A Simple Fault Tree

Service outage conditions can be represented with a fault tree:

~~~text
Service unavailable
  OR
  +-- All application replicas unavailable
  |     OR
  |     +-- Shared node failure
  |     +-- Zone failure removes all replicas
  |     +-- Common bad release/configuration
  |
  +-- Required database unavailable
  |     OR
  |     +-- Storage backend failure
  |     +-- Database quorum lost
  |     +-- Shared network path failure
  |
  +-- Traffic cannot reach healthy replicas
        OR
        +-- Shared load balancer failure
        +-- DNS failure
        +-- Network policy/routing error
~~~

This diagram makes it clear that availability does not depend solely on Pod count. Each branch needs its own analysis for likelihood, recovery time, and mitigation.

## 9. Designing Replica Distribution Across Multiple Failure Domains

A common design for critical services runs multiple replicas spread across multiple nodes and zones while maintaining reserve capacity in surviving zones.

Example with three zones:

| Zone | Nodes | Application replicas | Dependencies |
|---|---|---:|---|
| zone-a | node-a1, node-a2 | 2 | Part of database replicas |
| zone-b | node-b1, node-b2 | 2 | Part of database replicas |
| zone-c | node-c1, node-c2 | 2 | Part of database replicas |

This is an illustrative layout. To survive zone loss, the database must use suitable replication/quorum; the load balancer must remove failed zones; storage and networking must support failover; and surviving zones must have capacity to absorb workloads.

### Topology Spread Constraints

Topology spread constraints declare acceptable Pod count skew across domains. Two constraints can be combined—one by zone and one by hostname—to limit concentration at both zone and node levels.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: catalog
~~~

The zone constraint in this example enforces balanced spread and can hold Pods Pending when unsatisfied. The hostname constraint gives the scheduler more flexibility when node counts are tight. Depending on the cluster and version, verify node labels, eligible domains, **minDomains** if used, and behavior when a zone lacks suitable nodes.

### Pod Anti-Affinity

Pod anti-affinity can prevent placing two Pods with matching labels on the same hostname or zone. The required form imposes a hard constraint; the preferred form acts as a preference. Anti-affinity helps keep replicas apart, yet can hinder scheduling in small clusters.

Do not enable multiple hard constraints simultaneously without accounting for node/zone counts, taints, resource requests, and surviving capacity when a domain is lost. An idealized spread configuration that prevents replacement Pods from scheduling will fail recovery goals.

## 10. Testing Fault Tolerance with Concrete Scenarios

Evaluate designs by asking "what happens if...?" and defining expected outcomes.

| Scenario | Impact to observe | Recovery criteria |
|---|---|---|
| One Pod deleted | ReplicaSet/Deployment creates a new Pod | Replica and endpoint counts return to target |
| One node disconnected | Pods on the node are affected; replacements schedule | Service retains healthy endpoints and meets SLO |
| One zone unavailable | Loss of nodes, networking, and potentially zone storage | Traffic shifts to remaining zones; dependencies stay operational |
| One network path fails | Some or all clients lose connectivity | Fallback routes/instances take over and error rate normalizes |
| One storage backend fails | Multiple PVCs may lose access | Failover or restore meets RPO/RTO |
| DNS failure | Clients cannot resolve Services/dependencies | Redundant resolvers and caches perform as designed |
| Bad config or image | Multiple replicas fail together after rollout | Canary detects issue and rollback completes |

### Measure Results Rather Than Checking Pods Alone

In each test, record:

- Time to detect the outage.
- Time to begin failover or create replacement Pods.
- Time until endpoints update.
- Failed request count and latency increase.
- Number of serving replicas throughout the incident.
- RPO/RTO if data is affected.
- Time when the service returns to and sustains its SLO.

A new Pod reaching Ready does not prove the application has recovered if the database has not failed over or clients still cannot connect. Validate requests from a user perspective or representative synthetic client.

## 11. Observing Signs of Correlated Failures

The following symptoms often indicate multiple replicas are experiencing a shared cause:

- Multiple Pods on different nodes turn NotReady within the same timeframe.
- Error rates spike simultaneously across multiple replicas or services.
- Multiple PVCs report attach/mount errors or latency spikes together.
- DNS lookups, database connections, or egress fail across multiple zones.
- Multiple nodes report NetworkUnavailable, DiskPressure, or missed heartbeats together.
- A release or policy change triggers simultaneous failures.
- All replicas are Ready, yet requests fail at the same dependency.

Tag metrics, logs, and traces with labels such as zone, node, workload version, endpoint, and dependency. During incidents, compare signals by topology to isolate impact scope. Avoid looking only at cluster-wide averages, as they can mask a failing zone or node group.

Useful Kubernetes inspection commands:

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -l app=catalog -o wide
kubectl get pods -l app=catalog -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,READY:.status.containerStatuses[*].ready
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
kubectl get pvc -A
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe node <node-name>
~~~

These commands reveal resource placement and state. To verify network, storage backend, and database replication behavior, also inspect CNI, CSI, cloud provider, and application metrics and logs.

## 12. Common Misconceptions

**Three replicas mean two failures can be tolerated.** Only under specific independence models and if the service can run on one replica. If all three share a node or zone, one shared outage can take out all three.

**Three nodes mean three failure domains.** Nodes can share a rack, switch, power source, or zone. Verify real physical topology from the infrastructure layer.

**Three zones mean the application survives losing a zone.** Only when networking, storage, databases, load balancers, identity, and capacity also support that scenario.

**Pod anti-affinity solves all correlated failures.** It only controls Pod placement by topology key; it does not add redundancy to networks, storage, DNS, or dependencies.

**Separate PVCs mean independent storage.** Multiple PVs/PVCs can reside on the exact same backend or storage pool.

**Replication is backup.** Replication also propagates bad writes or deletions; backups require point-in-time recovery and independent copies.

**PDBs prevent multiple Pods from being lost simultaneously.** PDBs mainly throttle voluntary disruptions via the Eviction API; they do not stop node crashes, zone outages, or unplanned failures.

**Pod Ready means the service is fully available.** Readiness is a Pod-level signal; the service also depends on network paths, gateways, dependencies, and business logic.

## 13. Correlated Failure Evaluation Checklist

| Layer | Question to answer | Evidence |
|---|---|---|
| Pod/node | Are replicas placed on different nodes? | Pod placement, hostname labels |
| Zone/rack | Do nodes truly belong to independent failure domains? | Infrastructure zone/rack topology |
| Capacity | When a node or zone is lost, do remaining resources suffice? | Allocatable, requests, headroom |
| Network | Is there a single router, firewall, NAT, DNS, or gateway? | Network topology, routes, metrics, failover tests |
| Storage | Do PVCs share a backend/pool or zone? | StorageClass, PV topology, CSI/backend architecture |
| Database | Are quorum, replication, and failover present? | Replication lag, leader state, failover tests |
| Config/image | Can a single change break all replicas simultaneously? | Release strategy, version/digest, config history |
| Identity | Are credentials, certificates, or secrets a shared single point? | Rotation policy, expiry, identity architecture |
| Traffic entry | Do load balancers/gateways have zone-level redundancy? | Backend health, listener and failover checks |
| Recovery | Can recovery complete within SLO/RTO? | Drill results, error budget, recovery timeline |

Apply this checklist to every critical service. Not every application needs multi-region architecture; redundancy should align with business impact, SLOs, RPO/RTO, and cost.

## 14. Operational Principles

- **Identify real failure domains:** nodes, racks, zones, regions, networks, storage, and control planes can have different failure boundaries.
- **Spread replicas by topology:** use topology spread constraints or anti-affinity at appropriate node/zone levels.
- **Calculate capacity upon domain loss:** surviving zones must have enough resources for essential workloads.
- **Eliminate single dependencies:** examine DNS, gateways, firewalls, NAT, databases, storage, and identity.
- **Design storage around data needs:** distinguish volumes, replication, snapshots, and backups; verify zone affinity and RPO/RTO.
- **Control shared changes:** use canaries, bounded rollouts, versioned configs, and rollbacks.
- **Observe by topology:** analyze errors by node, zone, backend, and dependency rather than aggregate totals alone.
- **Rehearse failure domains:** test planned loss of nodes, network paths, zones, or storage and measure recovery times.

Multiple replicas only increase availability when replicas are sufficiently independent against the cause of failure. Evaluating correlated failures requires looking past Pods to nodes, zones, networks, storage, dependencies, and shared configuration. Only with proper failure-domain distribution, adequate reserve capacity, and real failover testing do operators have evidence that a cluster can keep serving when part of the infrastructure fails.
