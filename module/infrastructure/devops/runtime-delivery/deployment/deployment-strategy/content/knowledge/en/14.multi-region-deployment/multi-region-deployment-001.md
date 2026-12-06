# Distinguishing Deployment Scopes by Instance, Availability Zone, Geographic Region, and Cluster

When designing where an application version runs, it is necessary to clearly define the deployment scope: a single instance, multiple instances within the same Availability Zone (AZ), multiple geographic regions, or multiple Kubernetes clusters. These scopes represent different operational boundaries and failure domains. Choosing the wrong scope can cause the system to still lose service when an AZ fails, or make the architecture more complex and expensive than necessary.

This lesson belongs to the **Multi-Region Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module that helps learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. The content focuses on distinguishing instances, AZs, regions, and clusters; identifying failure domains; understanding how to place workloads, data, and traffic at each scope; and selecting a deployment model suited to availability and recovery requirements on Kubernetes or cloud platforms.

## 1. Four Deployment Scopes to Distinguish

An application can run across multiple instances, instances can reside in one or more AZs, AZs belong to a region, and each region can contain one or more clusters. These are related concepts, but they are not synonymous.

| Scope | Meaning | Example | Failures this scope helps mitigate |
| --- | --- | --- | --- |
| **Instance** | A unit running the application, such as a VM, container, Pod, or process depending on context | Three `checkout-api` Pods serving requests together | Process/instance crash or replacement |
| **Availability Zone (AZ)** | A relatively independent infrastructure zone within a cloud region, with its own failure domain | Workloads running in AZ-a, AZ-b, and AZ-c | Failures affecting a single AZ such as power, networking, or local infrastructure |
| **Geographic region** | A geographic area of a cloud provider, typically consisting of multiple AZs | Singapore region and Jakarta region | Widespread outage of a region or requirements to serve close to users in multiple geographies |
| **Cluster** | A Kubernetes management domain consisting of a control plane and the nodes/workloads belonging to that cluster | `prod-ap-southeast-1` and `prod-ap-southeast-2` | Failures or changes affecting a cluster, control plane, or cluster configuration |

These concepts do not form an absolute hierarchy tree. A Kubernetes cluster can span multiple AZs within the same region. A region can contain multiple clusters. An instance/Pod resides on only one node at a time, but that node can be placed in an AZ. A cluster is an administrative and orchestration boundary; an AZ/region is an infrastructure and geographic boundary.

```text
Cloud provider
|
+-- Region A
|   |
|   +-- AZ A1 ---- Nodes ---- Pods / Instances
|   +-- AZ A2 ---- Nodes ---- Pods / Instances
|   +-- AZ A3 ---- Nodes ---- Pods / Instances
|        \________ Kubernetes Cluster A ________/
|
+-- Region B
    |
    +-- AZ B1 ---- Nodes ---- Pods / Instances
    +-- AZ B2 ---- Nodes ---- Pods / Instances
         \________ Kubernetes Cluster B ________/
```

The diagram only illustrates one layout. A cluster can reside in a single AZ, multiple AZs, or across different infrastructure depending on the platform. You should not infer geographic location solely from a cluster name.

## 2. Instance-Level Deployment

An instance is the smallest scope among the four scopes under consideration. In cloud environments, an instance may be a virtual machine; in Kubernetes, operators typically observe a Pod as an instance of an application, even though a Pod may contain multiple containers.

Instance-level deployment focuses on the number of running copies and how each copy is replaced:

- A single instance is suitable for development environments, internal tools, or services that can tolerate downtime when the instance fails.
- Multiple instances behind a load balancer help maintain service when an instance crashes or undergoes maintenance.
- Replicas must be distributed across appropriate nodes and AZs if you want to avoid sharing the same failure domain.
- Health checks, readiness, graceful shutdown, and capacity determine the ability to shift requests away from a failed instance.

Example of a Deployment with three replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
```

Three replicas do not automatically mean three independent failure domains. If all three Pods are scheduled on the same node or in the same AZ, a failure in that domain can still make all three unavailable. You must check node placement and topology when evaluating availability.

## 3. Multi-Availability Zone Deployment

An AZ is an infrastructure zone with a separate failure domain within the same region. Running an application across multiple AZs reduces the risk of a localized failure taking down the entire service. AZs within the same region typically have lower-latency connectivity compared to cross-region links, though details and degree of independence depend on the provider.

A multi-AZ architecture typically includes:

- Multiple nodes/instances or Pods distributed across different AZs.
- A load balancer capable of sending traffic to healthy backends across AZs.
- Databases or storage supporting multi-AZ deployment/replication as required.
- Reserve capacity so remaining AZs can handle the load when one AZ is lost.
- Health checking and mechanisms to remove endpoints in the failed AZ.

```text
Clients
   |
   v
Regional Load Balancer
   |
   +-------------------+-------------------+
   |                   |                   |
   v                   v                   v
AZ A1               AZ A2               AZ A3
node pool           node pool           node pool
   |                   |                   |
   v                   v                   v
checkout-api        checkout-api        checkout-api
replicas            replicas            replicas
```

The load balancer distributes requests to healthy backends across AZs. Health checks, capacity, and the policy for removing endpoints when an AZ is unhealthy must be verified.

### Multi-AZ Does Not Automatically Guarantee Fault Tolerance

If each AZ has only one replica and total capacity is barely enough for normal load, when one AZ is lost, the remaining AZs can become overloaded. If the database has only one primary in a single AZ without tested failover, multiple application Pods in other AZs still cannot serve operations that require the database.

Check the following:

1. **Replica placement:** Are Pods/VMs actually distributed across multiple AZs?
2. **Capacity after failure:** Do the remaining AZs have enough CPU, RAM, connections, and network to absorb the load?
3. **Load balancer:** Do health checks detect and remove failed backends?
4. **Database:** Where are primary/standby, quorum, replication, and failover placed?
5. **Storage:** Can volumes attach from another AZ, or are they restricted to the source AZ?
6. **Dependencies:** Do caches, queues, DNS, secret managers, and service discovery still function?
7. **Operations:** Can the operations team identify an AZ outage and recover according to the runbook?

Multi-AZ is usually a reasonable first step to increase availability within a region without needing to operate multiple independent control planes.

## 4. Multi-Geographic Region Deployment

A region is a larger geographic scope than an AZ. Regions typically have separate infrastructure, networking, services, and failure domains. Multi-region can serve requirements to reduce latency for users in multiple countries, maintain service when a region goes down, or meet data residency requirements.

Common models:

| Model | How it works | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Single-region, multi-AZ** | One region, workloads and data distributed across multiple AZs | Simpler, low intra-region latency, easier to operate | Does not fully protect against a region-wide outage |
| **Multi-region active-passive** | One primary region serves traffic; a backup region is maintained in standby or lower capacity | Data write path and operations are usually simpler than active-active | Failover may take time; standby must be tested and have capacity |
| **Multi-region active-active** | Multiple regions receive traffic and serve requests concurrently | Can reduce geographic latency and continue serving when one region fails | Complex regarding data writes, conflicts, routing, consistency, and operations |
| **Multi-region read replica** | One region handles primary writes; other regions serve some reads from replicas | Reduces read latency and load on primary | Replica lag; write operations still depend on the primary region |

Multi-region is not just running extra Pods in another area. You must define how traffic is routed, how data is replicated, where write authority resides, how failover works, and how to prevent two regions from unexpectedly assuming the primary role at the same time.

### Active-Passive

In active-passive, the primary region handles production traffic. The backup region may run full workloads without receiving normal requests, or keep only partial capacity and scale up during failover.

The advantage is that there is usually only one primary data write location, reducing conflicts and simplifying business logic. In return, recovery time depends on detecting the failure, shifting traffic, increasing capacity, promoting the database, and verifying the service.

### Active-Active

In active-active, multiple regions receive traffic concurrently. This approach can reduce latency for users across geographies and avoids waiting to bring up a standby region. However, the application must handle concurrent data updates, event ordering, conflicts, idempotency, and routing policies when a region goes down.

If the database does not support multi-region writes with appropriate semantics, you can partition data by tenant/region or maintain a single writer authority per partition. You should not enable active-active writes simply because two clusters are running.

## 5. Kubernetes Cluster-Level Deployment

A cluster is a Kubernetes management domain: it has a control plane, nodes, API resources, scheduler, controllers, and configuration policies. A cluster can span multiple AZs in a region, whereas separate clusters are often used to isolate environments, regions, tenants, or operational domains.

| Cluster scope | Layout | Suitable use cases |
| --- | --- | --- |
| One cluster, one AZ | Control plane and nodes/workloads in one AZ | Dev/test or services that accept AZ risk |
| One cluster, multi-AZ | Node pools across multiple AZs in the same region | Production requiring AZ fault tolerance with a single shared management control plane |
| Multiple clusters in one region | Independent clusters in the same region, optionally splitting workloads or separating administrative domains | Separating teams/tenants, independent cluster upgrades, or limiting control plane blast radius |
| Multiple clusters, multiple regions | Each region has its own cluster; traffic and data are coordinated across regions | Disaster recovery, geographic latency, or multi-region operational requirements |

### One Cluster Spanning Multiple AZs

This model typically has one logical control plane managing nodes across multiple AZs. The scheduler must be provided topology information; workloads can use topology spread constraints or anti-affinity to avoid packing all replicas into the same AZ.

The advantage is relatively unified Service discovery and workload management. However, you must understand the limits of storage, networking, the control plane, and the managed Kubernetes service in use. Some cloud services provide a managed control plane and multi-AZ node pools; exact configuration depends on the provider.

### Multiple Independent Clusters

Two independent clusters have separate API servers, nodes, namespaces, Services, and resources. Deploying a release to cluster A does not automatically update cluster B. A pipeline, GitOps, or release orchestrator is needed to manage image digests, manifests, configurations, and rollout ordering in each cluster.

Multiple clusters help isolate failure domains and administrative permissions, but add operational work: managing credentials, policies, observability, certificates, service discovery, network connectivity, version skew, and control plane upgrades. If multi-region is required, multiple independent clusters are generally easier to bound by region than a single cluster stretched across large geographic distances.

You should not stretch a single Kubernetes cluster across multiple geographic regions by default. Network latency and cross-region outages can affect the control plane, etcd quorum, node heartbeats, and orchestration behavior. Multi-region designs typically use separate clusters per region with a routing/management layer on top.

## 6. Distinguishing AZ, Region, and Cluster Through Examples

Suppose a company runs `checkout-api` on the cloud:

- Three Pods on one node: multiple instances, but not necessarily node redundancy.
- Three Pods on three nodes in AZ-a: tolerates some instance/node failures, but still shares the AZ failure domain.
- Pods on nodes in AZ-a, AZ-b, and AZ-c: multi-AZ within a single region.
- Clusters `checkout-prod-sg` and `checkout-prod-jp`: multi-cluster, which can be multi-region if the two clusters are located in different geographic regions.
- A database primary in Singapore and a read replica in another region: multi-region compute, but write data still depends on the primary region.

| Design | Actual scope | Failures that can still cause a service outage |
| --- | --- | --- |
| 3 Pods on the same node | Multi-instance | Node, AZ, or region failure |
| 3 nodes in the same AZ | Multi-instance, single-AZ | AZ or region failure |
| 3 AZs in one region | Multi-AZ | Region, shared control plane/service, or data failure |
| 2 clusters in the same region | Multi-cluster, single-region | Region or shared dependency failure |
| 2 clusters in two regions | Multi-cluster, multi-region | Global outage, shared management control plane, DNS/global routing, or shared data failure |

The "multi-region" label must be verified against actual cloud region locations, not inferred solely from the number of clusters. Two clusters in the same region are still multi-cluster, not multi-region.

## 7. Distributing Pods Across AZs Using Topology Spread Constraints

In Kubernetes, topology spread constraints help the scheduler distribute Pods across topology domains such as zones or hostnames. The example below requests that three replicas be distributed relatively evenly across zones with eligible nodes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
```

This example assumes nodes have the correct `topology.kubernetes.io/zone` label and have capacity in the required zones. `maxSkew: 1` limits the difference in Pod count across eligible topology domains according to scheduler semantics. `DoNotSchedule` can leave Pods Pending if the constraint cannot be satisfied; that is behavior to weigh when an AZ is lost or lacks capacity.

To observe Pod placement:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n checkout
```

Do not just check the desired replica count. Verify which zones the Pods are actually running in and inspect events if the scheduler cannot distribute them. You can combine pod anti-affinity, node affinity, taints/tolerations, and multiple node pools; the choice depends on topology and capacity requirements.

### When an AZ Is Unavailable

If `DoNotSchedule` requires balancing across three zones but one zone goes down, the scheduler may not be able to place new Pods under the current conditions. The operations team needs a plan for this scenario: relaxing constraints in a controlled manner, allowing Pods to pack into remaining AZs, or using a different configuration based on availability priorities. Ensure the remaining AZs have enough capacity and do not end up packing all replicas into a single failure domain.

## 8. Load Balancing and Routing Across Scopes

When an application runs across multiple AZs or regions, there must be a mechanism to select backends. The routing layer can live inside the cluster, at a regional load balancer, or at a global traffic manager.

| Routing layer | Scope typically controlled | Example functions |
| --- | --- | --- |
| Kubernetes Service | Pod endpoints within a cluster | Selects Ready Pods by selector |
| Ingress/Gateway | Routes to Services or backends within a cluster/edge | Host/path/header routing, TLS termination |
| Regional load balancer | Backends within one region or across multiple AZs | Health checks, zone balancing, and connection draining |
| Global load balancer / traffic manager | Selects geographic regions or endpoints | Latency-based, weighted, geolocation, or failover routing |
| DNS | Returns endpoint addresses per record and policy | Weighted/latency/failover DNS depending on provider |

Global routing can be based on health checks, latency, geography, or weights. However, health checks must verify actual serving capability; a `/healthz` endpoint returning 200 while the database has lost connectivity can cause traffic to keep flowing into a region unable to process business operations.

DNS-based failover is affected by TTL, resolver caches, and open connections. If fast region switching is required, understand actual convergence time and consider a global load balancer with health-aware routing. Regardless of the mechanism used, verify that traffic has actually shifted and connections to the old region have drained.

## 9. Data and State in Multi-AZ / Multi-Region

An application may be stateless, but the system typically depends on databases, caches, object storage, queues, or sessions. Compute resilience means nothing if data cannot be accessed.

### Multi-AZ Data Layer

Within a single region, managed databases may provide standby or synchronous replication across AZs depending on the service type. Check clearly:

- Whether replication is synchronous or asynchronous.
- Whether failover is automatic or requires manual intervention.
- Whether the database endpoint remains unchanged after failover.
- How the application handles reconnects and in-flight transactions.
- Whether committed transactions can be lost in certain failover modes.

Do not infer that the database is multi-AZ simply because application Pods are spread across multiple AZs. Inspect the database topology separately.

### Multi-Region Data Layer

Cross-region replication typically incurs latency and may be asynchronous. If the source region fails before replicas receive all logs, some committed transactions in the source region may be lost. Active-active also requires conflict resolution rules when two locations write the same data concurrently.

Before choosing a data model, define:

- **RPO:** maximum acceptable data loss.
- **RTO:** target time to restore service.
- **Consistency:** do reads after writes need to immediately see the newest data across all regions?
- **Write authority:** which region has authority to write a given record/tenant/partition?
- **Conflict resolution:** how to handle two regions updating the same data?
- **Failback:** after the old region recovers, how is it resynchronized and returned to serving duty?

### Stateless and Stateful Workloads

| Workload type | Portability | Preparation required |
| --- | --- | --- |
| Stateless API | Can run multiple replicas/regions if dependencies are ready | Identity, routing, config, secrets, and dependency access |
| Stateless worker | Can run across multiple regions if queue coordination is correct | Consumer groups, idempotency, ownership, and avoiding duplicate processing |
| Database | Cannot simply clone Pods like an API | Replication, backups, failover, consistency, and fencing |
| StatefulSet/Persistent Volume | Depends on storage topology and replication mechanism | Volume attachment, snapshots, restore, and data synchronization |
| Cache | Can be rebuilt or replicated depending on data | Cache warm-up, consistency, and stampede prevention |
| Scheduler/cron | Can run multiple copies but needs one logical owner | Leader election, distributed lock, or schedule partitioning |

Do not place a StatefulSet with local volumes across multiple regions and assume data synchronizes automatically. You need a storage/database solution designed for the corresponding replication and recovery.

## 10. Choosing a Deployment Strategy by Scope

Infrastructure scope and application update strategy are two related but distinct decisions. A multi-AZ system can still use Rolling Update. A multi-region system can use Blue-Green independently inside each region and Canary when opening global traffic.

| Scope | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Single instance | Can cause whole-instance downtime | Meaningless with only one replica, unless another backend exists | May require two instances | Can split requests if a router and another backend exist |
| Multiple instances in same AZ | Can stop the entire group during replacement | Replaces replicas one by one, but the AZ remains a shared failure domain | Requires extra capacity for the Green environment | Splits traffic to a subset of new instances |
| Multi-AZ in one region | Can still cause disruption if all replicas are stopped | Can maintain service if placement/capacity/probes are correct | Can switch between two workload groups distributed across AZs | Can gradually open by request or cohort within the region |
| Multi-region, multi-cluster | Needs coordination per region; avoid stopping all simultaneously | Can roll out sequentially per cluster/region | Can switch traffic per region to Green | Can open Canary by region/cohort/weight |

No deployment strategy provides disaster recovery on its own. Rolling Update reduces Pod replacement risk but cannot save a lost region. Blue-Green has a standby backend, but if both share a failed database, switching traffic will not restore the service. Canary limits release scope but does not protect against region-wide infrastructure failure.

## 11. Rollout Sequence Across Multiple Clusters or Regions

When operating multiple clusters/regions, choose a release order to reduce the risk of a common bug spreading across the entire system.

A reference sequence:

1. Verify artifacts, manifests, configurations, migrations, and compatibility.
2. Deploy to an internal or staging cluster/region with production-like topology.
3. Deploy to one production cluster or region with limited scope.
4. Observe SLOs, data, replication lag, traffic, and dependencies.
5. If passing, deploy to the next region/cluster in the defined order.
6. Expand globally only after each domain passes its promotion gate.
7. Post-release, verify traffic and data across all regions; update the release record.

Avoid deploying to all regions simultaneously if the goal is to limit blast radius. However, the ordering must account for shared schemas. If a migration is incompatible between versions, upgrading one region first can break the remaining regions. Use expand–migrate–contract and test compatibility before multi-region rollout.

### Example Rollout Schedule

| Stage | Scope | Condition to proceed |
| --- | --- | --- |
| 0 | Staging multi-AZ | Smoke tests, migrations, and failover tests pass |
| 1 | Region A, one cluster | Health, latency, data correctness, and rollback pass |
| 2 | Remainder of Region A | SLOs stable at higher load |
| 3 | Region B, one cluster | Replication, routing, and dependencies pass |
| 4 | Remaining clusters/regions | No cross-region errors; capacity and data lag within thresholds |

This is an example; a system may choose a low-traffic region first or the most representative region depending on the goal. Do not pick the first region solely because it has few users if it does not represent the primary topology or dependencies.

## 12. Testing Failures Across Each Failure Domain

To know whether a deployment scope actually provides redundancy, you must rehearse failures in each domain. Looking at architecture diagrams or replica status alone is not enough to prove resilience.

| Scenario | Test question | Evidence |
| --- | --- | --- |
| One Pod/instance crashes | Does the Service remove the endpoint and maintain requests? | Error rate, restarts, endpoints, and recovery time |
| One node is lost | Does the scheduler recreate Pods on other nodes? | Pod placement, events, and capacity |
| One AZ is lost | Do remaining AZs have enough capacity and does the database keep serving? | Failover time, SLOs, load, and DB topology |
| One cluster fails | Does another cluster receive traffic and have all dependencies? | Global routing, health checks, access, and workload state |
| One region is lost | Do traffic/data shift to another region within RTO/RPO? | Detection time, failover, data loss/lag, and smoke tests |
| Cross-region link is partitioned | How does the system avoid split-brain and conflicting writes? | Quorum, write fencing, conflict handling, and audit |
| Control plane/global service fails | Do running services continue serving? | Data plane behavior, DNS, identity, secrets, and pipelines |

Exercises must have a clear scope and stop conditions. For production, execute according to an approved plan with a facilitator. You can start in staging or with limited fault injection before broad failure drills.

## 13. Common Multi-AZ and Multi-Region Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Calling multiple replicas multi-AZ when all are in one AZ | A single AZ outage takes out all replicas | Verify node/Pod placement by topology labels |
| Running multi-AZ without reserve capacity | Remaining AZs overload when one AZ is lost | Load test single-AZ-loss scenarios and keep adequate headroom |
| Replicating only the application, forgetting the database | API still fails when DB or storage is lost | Map and test every stateful dependency |
| Calling two clusters in the same region multi-region | Cannot withstand a region-wide outage | Verify actual cloud regions of clusters and data plane |
| Stretching a single cluster across multiple regions | Latency/partitions affect control plane and quorum | Use separate clusters per region when geographic multi-region is needed |
| Active-active without a conflict policy | Concurrent writes are lost or overwritten | Define write authority, partitioning, and conflict resolution |
| Failover by changing DNS only | Clients still cache old endpoints | Measure TTL/caching, use appropriate global routing, and verify actual traffic |
| No failback drills | Old region returning causes split-brain or data skew | Have runbooks for resync, fencing, and verification before accepting writes |
| Rolling out all regions simultaneously | Release bugs spread widely, root cause hard to isolate | Roll out sequentially by ring/region with promotion gates |

## 14. Practice: Designing Deployment Scopes for Checkout API

**Context:** `checkout-api` serves customers in Southeast Asia. The team currently runs three replicas in a single Kubernetes cluster and wants to increase fault tolerance. There is a requirement to continue serving when one AZ fails; in the future, a recovery plan is needed if a region becomes unavailable.

### Part A — Identify Current Scope

1. List the cluster's Pods, nodes, node pools, AZs, and region.
2. Check where the database, cache, queue, object storage, ingress, and secret manager reside.
3. Draw the request path from client through global/regional load balancer to Service and Pod.
4. Clearly distinguish which parts are multi-instance, multi-AZ, multi-cluster, or multi-region.

### Part B — Multi-AZ Design

1. Select node pools in at least two AZs as supported by the platform.
2. Configure topology spread constraints or anti-affinity to distribute replicas.
3. Confirm the load balancer and database support AZ fault tolerance.
4. Calculate capacity when one AZ is lost; verify Pods can be scheduled in remaining AZs.
5. Rehearse stopping a node or simulating an unavailable AZ in an appropriate environment.

### Part C — Multi-Region Design

1. Choose active-passive or active-active based on RTO, RPO, and latency requirements.
2. Provision a separate cluster in the backup region; pin the same release/artifact and corresponding config.
3. Define database replication, write authority, queues, and storage.
4. Configure global traffic routing and health checks that verify business serving capability.
5. Rehearse failover and failback, measuring traffic shift time and data skew.

### Part D — Multi-Region Rollout Plan

1. Choose the first region/cluster with an appropriate scope.
2. Deploy the new version, check SLOs and data.
3. Open the next region only when the promotion gate passes.
4. Test rolling back one cluster and evaluate the impact of shared schemas.
5. Update topology diagrams, runbooks, and release records.

### Record Sheet

| Item | Evidence to retain |
| --- | --- |
| Instance scope | Replicas, Pods/VMs, node placement, and health |
| AZ scope | AZ ID/zone labels, replicas per AZ, and capacity after losing one AZ |
| Region scope | Regions of compute, database, storage, and routing |
| Cluster scope | Cluster ID, control plane, node pools, and release deployment method |
| Data topology | Primary/replica, replication mode/lag, write authority, and RPO |
| Traffic | Regional/global routing, health checks, DNS TTL, and convergence time |
| Failover | Scenario, detection/switch time, errors, and affected data |
| Failback | Resynchronization method, consistency verification, and time traffic resumed |
| Rollout | Region/cluster order, promotion gates, and per-stage results |

## 15. Practice Completion Criteria

Learners complete the lesson when they can:

1. Distinguish instances, AZs, geographic regions, and Kubernetes clusters.
2. Explain why multiple replicas do not automatically create multi-AZ or multi-region.
3. Identify a multi-AZ cluster, multiple clusters in one region, and multiple clusters across multiple regions.
4. Select single-region, multi-AZ, active-passive, or active-active based on RTO/RPO and user requirements.
5. Distribute Pods with topology spread constraints and verify actual placement.
6. Design routing and health checks at the Service, regional load balancer, and global traffic manager layers.
7. Evaluate databases, storage, queues, sessions, and workers by failure domain.
8. Plan sequential rollouts by cluster/region and test failover/failback.
9. Explain remaining limitations and the evidence needed to substantiate resilience.

A deployment scope must be described by the failure domains it actually covers. Multiple instances help tolerate process failures; multiple AZs help tolerate an infrastructure zone outage within a region; multiple regions prepare for broader geographic outages; multiple clusters create independent Kubernetes administrative domains. Only when compute, traffic, data, and operational procedures are all designed for that scope does the system achieve the corresponding resilience.
