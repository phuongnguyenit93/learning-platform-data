# Placing Resources Across Failure Domains Aligned with Service Requirements

Having multiple servers or multiple replicas does not guarantee a service is fault-tolerant. If all replicas sit on the same node, share one power source, one network path, or one deployment zone, a single common fault can still take everything down. Placing resources across failure domains limits blast radius and keeps the service running when part of the infrastructure fails.

Placement decisions must start from the service's quality and recovery requirements: availability SLO, latency, throughput, RTO, RPO, data criticality, and outage cost. From there, the team determines which fault types must be tolerated, chooses suitable failure domains, distributes compute, storage, and networking, and validates through testing. No single topology fits every service; redundancy must be proportional to outage impact and actual operational capability.

## 1. What Is a Failure Domain?

A **failure domain** is a group of resources that can be affected together by a single root cause or failure event. If an incident takes down all resources in that group, any workload depending solely on that group can be disrupted simultaneously.

Common failure domains include:

- **Process/container:** a process, container, or pod can stop due to application bugs, OOM, or restarts.
- **Node/host:** a physical or virtual machine, hypervisor, kernel, local disk, or host power supply.
- **Rack or hardware cluster:** top-of-rack switch, power feed, cooling system, or shared network gear.
- **Availability Zone (AZ):** a relatively isolated infrastructure zone within a region; power, network, or operational events can affect multiple resources in the zone.
- **Region:** a geographic area with independent infrastructure and control planes; wide-area events, misconfigurations, or inter-region link loss can affect the entire region.
- **Cloud account/project/subscription:** an administrative and quota boundary; permission errors, policies, account locks, or admin actions can affect multiple workloads.
- **Network paths and platform services:** DNS, NAT gateways, load balancers, identity providers, KMS, secret managers, or control planes can become shared points of failure even when compute is distributed.

Failure domains can be nested. A pod runs on a node, a node belongs to a rack, a rack sits in a zone, and a zone belongs to a region. Spreading pods across multiple nodes within a single zone only mitigates node-level risk; it does not mitigate zone-level risk.

### Physical vs. Logical Failure Domains

Physical failure domains relate to hardware, power, networking, physical facilities, and geographic location. Logical failure domains relate to accounts, clusters, namespaces, quotas, control planes, configurations, permissions, and platform services.

Two workloads may reside in two different AZs yet still share one administrative account, one DNS zone, one KMS key, or one deployment pipeline. When a faulty change is pushed at the shared layer, both AZs can fail together. Therefore, placement evaluations must examine both physical location and broad-impact logical dependencies.

## 2. Starting from Service Requirements and Failure Scenarios

Before picking node, zone, or region counts, define what the service must continue doing when a domain fails. Guiding questions:

- What availability and latency must be maintained when losing a node or an AZ?
- Must the service keep processing transactions if an entire region becomes unavailable?
- How much committed data may be lost at most? Which business flows determine RPO?
- How quickly must the service recover? Does RTO include detection, decision, failover, and verification time?
- Are degraded functionality, reduced throughput, or rejecting some requests acceptable during recovery?
- What is peak load during a failure domain outage? Do remaining zones have sufficient capacity?
- Do shared dependencies cause redundant components to fail together?
- What cost and operational complexity are acceptable?

Translate answers into concrete scenarios, such as:

| Scenario | Desired outcome | Metrics to check |
|---|---|---|
| Single process or pod fails | Traffic shifts to healthy instances; failed requests stay within threshold | Detection time, failed request count, readiness, and restarts |
| Entire node is lost | Workloads run on other nodes; remaining capacity suffices | Reschedule time, quotas, CPU/RAM, and latency |
| An AZ loses connectivity | Remaining AZs sustain critical functions | Availability, p95/p99, failover time, post-incident capacity |
| A region is lost | Fail over to standby region per DR plan or accept outage within RTO | RTO/RPO, consistency, DNS/traffic switch, and in-flight data |
| A shared platform service fails | Service runs in designed degraded mode or recovers under control | Blast radius, alerts, fallbacks, emergency access, and runbooks |

Never design around a vague assumption like "infrastructure must have HA." Specify HA at what layer, against which failure modes, for which service scope, and at what service level.

## 3. Choosing Resource Distribution Levels

### Redundancy Within One Node or Host

Multiple processes or containers on one node isolate process faults, but offer no protection against node, kernel, host, or power failures. This can fit low-criticality workloads or stateless components that restart fast, but should not count as independent redundancy for services needing infrastructure fault tolerance.

### Distribution Across Multiple Nodes

Running instances on different nodes tolerates single-host failures. Verify whether the scheduler genuinely spreads replicas, whether the node pool has common failure modes, and whether instances share local storage or a single network path.

In Kubernetes, pod anti-affinity, topology spread constraints, node labels, and taints/tolerations control placement. Configurations must fit node counts, topology labels, scheduling rules, and resource supply. An overly strict policy can leave pods unscheduled when the cluster lacks eligible nodes.

### Distribution Across Multiple Availability Zones

Multi-AZ reduces the impact of faults contained within a single zone. Workloads, load balancers, and storage must be configured so they do not cluster in one AZ. Teams must verify cross-zone connectivity, replication latency, network costs, quotas, and capacity to handle load when a zone fails.

Multi-AZ generally suits services needing regional availability. However, it does not protect against region-wide outages, control plane failures, or configuration changes rolled out across all zones simultaneously.

### Distribution Across Multiple Regions

Multi-region supports recovery from broad outages or serving geographically distributed users. Common patterns include backup/restore, pilot light, warm standby, hot standby/active-passive, and active-active.

Higher redundancy brings greater cost and complexity in data, operations, security, and testing. Evaluate cross-region latency, consistency, split-brain, routing, DNS TTLs, KMS, identity, secrets, quotas, and whether the standby region can carry full traffic.

### Reference Selection Matrix

| Fault scope to tolerate | Reference placement | Conditions to verify |
|---|---|---|
| Process/container | Multiple processes or replicas | Restarts, health checks, graceful shutdown, and in-flight request handling |
| Node/host | Replicas on independent nodes | Anti-affinity, node failures, rescheduling, and capacity |
| Rack/hardware group | Nodes spread across racks or fault groups | Actual topology, independent power and switches |
| AZ | Replicas and data across multiple AZs | Zone failures, cross-zone routing, storage replication, and remaining quotas |
| Region | Primary and standby regions or active-active | DR exercises, RTO/RPO, consistency, traffic management, and access rights |
| Account/admin | Separated admin boundaries and protected backups | Independent permissions, break-glass, audits, quotas, and change blast radius |

This matrix is directional. Actual capabilities depend on the platform, provider, storage type, and application architecture.

## 4. Placing Compute and Workloads

Compute placement determines which workloads share nodes, zones, or clusters. The aim is to prevent critical replicas from clustering in the same failure domain while keeping enough resources for normal and failure states.

### Replicas and Anti-Affinity

For multi-replica services, define minimum replica counts, distribution rules, and surviving replicas after losing a failure domain. Common mechanisms:

- **Pod anti-affinity:** avoids placing matching pods on the same node or topology domain.
- **Topology spread constraints:** balances pods across topology domains like zones or hostnames within allowed skew.
- **Node affinity:** prefers or requires workloads to run on nodes with matching attributes, such as GPUs, local storage, or data zones.
- **Taints and tolerations:** control which workloads may schedule onto dedicated nodes.
- **PodDisruptionBudget (PDB):** limits voluntary evictions of available pods during supported operations; PDBs do not protect against sudden node or zone failures.

Anti-affinity and topology spread behave differently under resource scarcity. Strict `DoNotSchedule` rules can leave new pods Pending after a zone loss. `ScheduleAnyway` allows the scheduler to accept skew to keep workloads running. Teams must pick behaviors matching availability priorities and test capacity-shortage cases.

### Separating Workloads by Criticality

Do not let batch jobs, experimental tasks, or bursty workloads starve critical services of resources. Options include:

- Dedicated node pools or clusters for workloads requiring high isolation.
- Resource requests/limits and quotas per namespace or tenant.
- Controlled PriorityClasses and preemption for critical workloads.
- Concurrency limits, queues, and admission controls for batch processing.
- Bounded autoscaling with alerts when nearing quotas.

Separation reduces noisy neighbors but increases cost and the number of platforms to manage. Balance isolation against blast radius and operational bandwidth.

### Checking Capacity After Losing a Failure Domain

Surviving replicas must have enough CPU, memory, connections, workers, and networking to absorb shifted load. Do not infer this from pods showing `Running`. Load test both normal and degraded states, measuring latency, error rates, saturation, and autoscaling duration.

## 5. Placing Storage and Data

Storage placement must match durability, consistency, RPO, and RTO targets. Where data copies live determines whether a node, zone, or region outage breaks read/write availability.

### Local, Zonal, and Regional Storage

- **Local storage:** attached to a node or host. Offers high performance, but data can be lost or unreachable on node failure; requires application-level rebuild or replication for critical data.
- **Zonal storage:** data stored within a single zone. Understand how the provider handles hardware faults and limitations during zone outages.
- **Multi-zone storage:** data replicated or served across multiple zones. Verify consistency, write acknowledgment timing, zone-loss behavior, and failover conditions.
- **Cross-region replication:** supports DR, though often asynchronous with lag and non-zero RPO. Measure replication lag and handle in-flight data during cutover.
- **Isolated backups:** require retention, access permissions, encryption, and independent storage locations to recover from accidental deletion or replicated logical corruption.

Replication does not replace backups. Accidental deletions or bad writes propagate to replicas. Protect backups from the same deletion permissions or administrative failure domain when risk scenarios require it.

### Quorum and Replication

Some distributed systems require quorum for writes or leader election. Under majority quorum, an N-member cluster typically needs at least \(\lfloor N/2 \rfloor + 1\) reachable members to maintain quorum. For instance, a three-member cluster needs two; placing one member in each of three AZs lets two surviving members hold majority if one AZ fails, provided networking and quorum settings are correct.

Quorum does not automatically allow all operations to proceed. Systems may reject writes upon losing quorum to prevent split-brain; some topologies require a witness or voting member in a third failure domain. Placing two of three members in the same AZ means losing that AZ loses quorum even with machines up elsewhere. Place voting members and data replicas according to supported topologies.

Synchronous replication reduces loss of acknowledged data but increases latency and can fail writes if replicas are unreachable. Asynchronous replication lowers latency but can lose un-replicated writes if the primary fails. Base choices on RPO, latency, and data semantics.

### Checking Data Paths

For databases, queues, and object storage, record locations of primaries, replicas, backups, encryption keys, and restore permissions. Check whether restore operations depend on a control plane or identity provider inside the assumed failed domain. Test restoration in an isolated environment and verify consistency before returning data to service.

## 6. Placing Networking and Platform Services

Even well-distributed compute and storage can fail together if networking or platform services form a shared point of failure.

Inspect:

- **DNS:** resolvers, authoritative DNS, TTLs, health-based routing, and ability to update records if the control plane fails.
- **Load balancers/ingress:** deployment scope, backend health, quotas, certificates, and routing when an AZ or region fails.
- **NAT gateways and egress:** gateway count, port exhaustion, routes, and external reachability.
- **Firewalls, routing, and peering:** redundant paths, bandwidth limits, network policies, and wide-blast-radius config changes.
- **Service mesh:** control plane, certificate rotation, sidecar resources, and data plane behavior when the control plane is temporarily unreachable.
- **Identity, KMS, and secret managers:** placement, emergency access, caching, rotation, and auditing in DR scenarios.
- **Observability and alerting:** whether ingest endpoints, message routing, and notification channels share the same zone or account.

Pay special attention to zonal shared services. A single NAT gateway, single DNS forwarder, or centralized logging cluster can create a large blast radius. Validate network redundancy by disconnecting individual paths or shifting traffic under control, rather than relying on diagrams.

## 7. Capacity Headroom and N+1 Upon Failure Domain Loss

A topology tolerates faults only if what remains has enough capacity. **Capacity headroom** is unused reserve capacity available to absorb load spikes or traffic shifted from failed domains. **N+1** commonly describes the ability to meet demand after losing one unit of redundant capacity, though the unit—node, AZ, replica, or component—must be defined explicitly.

For example, a service spans three AZs with an expected peak load of 900 requests/second. If each AZ is provisioned for 540 requests/second, total capacity is 1,620 requests/second. Losing one AZ leaves two AZs with 1,080 requests/second capacity, exceeding the 900 requests/second peak. If traffic splits evenly, each surviving AZ handles roughly 450 requests/second, or 83.3% of its capacity, leaving 180 requests/second overall reserve (20% of peak load).

Illustrative calculation:

\[
Capacity_{remaining} = 2 \times 540 = 1.080\; req/s
\]

\[
Utilization_{remaining} = \frac{900}{1.080} \approx 83{,}3\%
\]

This is theoretical capacity. In practice, deduct overhead, quota limits, uneven traffic distribution, connection pools, autoscaling delays, and downstream capacity. If the database handles only 700 requests/second or a surviving AZ cannot receive enough traffic, compute math alone does not prove the service can maintain its SLO.

Capacity planning should verify:

- Normal, peak, burst, and projected growth load.
- Load after losing a node, AZ, or region.
- Capacity of databases, brokers, networks, NAT, load balancers, and dependencies.
- Scaling duration, maximum quotas, and provisioning ability during incidents.
- Resources needed for recovery, backups, replays, and operational tasks.
- Impact when multiple services shift traffic into the same standby domain simultaneously.

## 8. Avoiding Correlated Failures and Large Blast Radius

Multiple replicas provide no independence if they share a common dependency. Examples of correlated failures:

- Multiple pods on different nodes that sit in the same zone.
- Multiple database replicas sharing one storage backend or control plane.
- Two regions sharing one account, identity provider, or KMS key with shared admin permissions.
- Services with separate node pools sharing one NAT gateway, DNS resolver, or cluster ingress.
- Backups stored in another account where the same admin role can delete both.
- Two redundant systems deployed by the same pipeline, letting a bad config propagate to both.

To limit blast radius:

- Distribute replicas across independent failure domains matching target fault tolerance.
- Separate quotas, pools, node groups, or accounts for critical workloads when needed.
- Restrict multi-zone/multi-region change permissions; use phased rollouts and verification gates.
- Protect backups with appropriate permissions, retention, and account boundaries.
- Independently verify networking, identity, key management, and observability paths.
- Define degraded modes to preserve core functionality when a dependency is unavailable.

Not everything should be split everywhere. Over-isolation inflates cost, complexity, control plane count, and on-call burden. Focus on failure domains capable of breaching SLOs, RTO/RPO, or causing major user impact.

## 9. Reference Diagram: Distributing Workloads Across Three AZs

The diagram below illustrates a stateless service with replicas across three AZs using an appropriately replicated data layer and isolated backups. This is a conceptual model; actual data topology must match the database engine's capabilities and consistency requirements.

```mermaid
flowchart TB
    U[Users] --> GLB[Global / Regional Load Balancer]
    GLB --> AZA[AZ A]
    GLB --> AZB[AZ B]
    GLB --> AZC[AZ C]
    subgraph A[Failure domain A]
        AZA --> A1[Service replica A]
        A1 --> DA[(Data replica A)]
    end
    subgraph B[Failure domain B]
        AZB --> B1[Service replica B]
        B1 --> DB[(Data replica B)]
    end
    subgraph C[Failure domain C]
        AZC --> C1[Service replica C]
        C1 --> DC[(Data replica C)]
    end
    DA <--> DB
    DB <--> DC
    DA --> BK[Isolated backup]
    DB --> BK
    DC --> BK
```

During review, verify that the load balancer truly drains the failed AZ, the two remaining AZs hold enough capacity, data retains quorum or can fail over, and backups do not share the same failure domain. If the load balancer, DNS, or identity is single-zone, a three-AZ application diagram still falls short of the goal.

## 10. Process for Designing Requirements-Driven Placement

Use this sequence for a new service or topology change:

1. **Determine criticality:** classify service, critical transactions, data, user impact, and SLA/SLO commitments.
2. **Select failure scenarios:** node, rack, AZ, region, account, network, or platform; define which must be tolerated seamlessly and which require recovery.
3. **Set RTO/RPO and degraded service levels:** align with business owners and data owners.
4. **Map dependencies and failure domains:** cover compute, storage, networking, control planes, identity, KMS, secrets, and observability.
5. **Select topology:** replica counts, placement, quorum, replication mode, backup location, routing, and failover mechanisms.
6. **Calculate post-failure capacity:** compute surviving load, headroom, quotas, scaling lag, and downstream limits.
7. **Define operational controls:** dashboards, alerts, runbooks, owners, access permissions, and escalations.
8. **Test:** simulate failures in appropriate environments, measure SLI impact and recovery time.
9. **Document trade-offs:** cost, complexity, remaining limits, owners, and authorized risk acceptances.
10. **Update upon change:** revisit placement when load grows, regions or providers change, SLOs shift, or new incidents occur.

## 11. Evidence Required for Operational Readiness Reviews

In ORR, the team must present evidence that placement reflects actual topology and performs under agreed failure scenarios.

| Evidence group | Items to inspect | What to confirm |
|---|---|---|
| Topology diagram | Nodes, racks, AZs, regions, accounts, networks, and platform services | Which failure domains hold replicas? Are there shared points of failure? |
| Placement config | Anti-affinity, topology spread, node affinity, taints, PDBs, and replica counts | Does the scheduler place workloads as designed when resources are tight? |
| Storage/data | Replication mode, quorum, backups, retention, keys, and restores | Can data be read/written and recovered within RPO? |
| Network | DNS, load balancers, NAT, routes, firewalls, service mesh | Do redundant paths work when a component or zone fails? |
| Capacity | Load tests, quotas, headroom, autoscaling, and downstream limits | Can surviving resources carry post-failure load? |
| Failover/DR | Node/AZ/region failure results, cutover times, and rollbacks | Do availability, RTO/RPO, and consistency meet targets? |
| Operations | Alerts, runbooks, on-call schedules, emergency permissions, and escalation | Can on-call detect, decide, and recover? |

Each piece of evidence should note environment, timestamp, config version, test scenario, outcome, and verifier. One-off dashboard screenshots or YAML configs do not prove failure behavior. Results must show test conditions and untested limitations.

### Review Questions

- At what level must the service tolerate faults: node, AZ, or region?
- Are replicas genuinely distributed across independent domains?
- Do shared dependencies cause replicas to fail together?
- When one domain fails, does what remains have enough CPU, memory, connections, storage, networking, and quota?
- Do quorum and replication preserve data semantics when losing a domain?
- Are backups outside the failure domain with protected admin permissions?
- Do load balancers, DNS, identity, KMS, and observability have suitable redundancy?
- Has failover been rehearsed; do detection, cutover, and recovery meet RTO/SLOs?
- Do on-call responders have runbooks, access permissions, and escalation paths?
- Do residual risks have owners and authorized sign-off?

## 12. Example: Critical API Service Running Across Three AZs

An ordering API has a 99.9% availability SLO, a 30-minute RTO for region outages, and a 5-minute RPO for committed order data. The team selects three AZs within one region to survive a single-AZ failure, plus a standby region for DR.

Service replicas spread across three AZs via topology spread constraints. Each AZ has 540 requests/second capacity while service-wide peak load is 900 requests/second. Losing one AZ leaves two AZs with 1,080 requests/second theoretical capacity. The team also inspects database limits, connection pools, NAT, and broker capacity to ensure no downstream bottlenecks.

The database replicates across AZs with quorum configured to tolerate one member failure. The team checks voting member locations, quorum-loss conditions, and behavior under network partitions. Backups reside in a separate account with isolated delete permissions and undergo periodic restore tests to verify data.

During an exercise, the team simulates losing an AZ. The load balancer drops unhealthy backends and shifts traffic to the two remaining AZs, yet p99 latency spikes due to database connection pool limits. The team tunes pool sizes and rate limits, re-tests, and confirms SLIs stay within agreed bounds. They then rehearse DR to the standby region, measuring recovery time, data loss, manual steps, and access permissions.

ORR records topology diagrams, placement configurations, post-failure capacity, failover results, restores, RTO/RPO, alerts, and runbooks. If the standby region is not yet proven to have enough capacity or RPO exceeds targets, that is a gap to resolve or submit for authorized acceptance per policy before go-live.

## 13. Common Mistakes

- **Having multiple replicas equals HA:** replicas may share the same node, zone, or common dependency.
- **Multi-AZ automatically protects every component:** databases, load balancers, NAT, DNS, identity, and control planes can have different failure scopes.
- **PDBs prevent all outages:** PDBs do not stop sudden node or AZ failures and do not replace spare capacity.
- **Anti-affinity is always good:** overly strict mandatory policies can leave pods Pending when nodes are scarce; balance spreading against schedulability.
- **Data replicas equal backups:** accidental deletions or logical bugs can replicate everywhere.
- **Having quorum means writes always succeed:** systems intentionally reject writes upon losing majority to protect consistency.
- **Standby regions are always ready for full load:** quotas, capacity, secrets, networking, and access permissions may remain unprepared.
- **Calculating capacity by CPU alone suffices:** databases, connections, IOPS, NAT ports, networking, and downstreams can become bottlenecks.
- **Topology diagrams prove failover:** only drills confirm actual timings and behavior.
- **Splitting everything maximizes safety:** too many clusters, accounts, or regions drive up cost and complexity; choose based on real risk.

## 14. Pre-Go-Live Resource Placement Checklist

1. Have criticality, SLO, RTO, RPO, and target failure scenarios been agreed upon?
2. Are physical and logical failure domains identified for compute, storage, networking, and control planes?
3. Are replicas distributed across nodes/AZs/regions as required?
4. Have anti-affinity, topology spread, PDBs, and scheduler behavior been tested under capacity scarcity?
5. Do storage, quorum, replication, backups, and restores meet durability/consistency/RPO targets?
6. Do DNS, load balancers, NAT, identity, KMS, secrets, and observability have any single points of failure?
7. Is capacity after losing a node/AZ/region sufficient for expected load and downstreams?
8. Are quotas, headroom, and incident autoscaling/provisioning plans in place?
9. Have failover, restore, and DR been rehearsed with measured SLIs, RTO, and RPO?
10. Are runbooks, owners, on-call rotations, emergency permissions, and escalations confirmed?
11. Do trade-offs, limits, and residual risks have owners, due dates, and appropriate sign-off?
12. Does evidence remain valid for the planned production topology and configuration?

Placing resources across failure domains is a decision tied to service objectives and operability. When teams define which faults to tolerate, distribute components across independent domains, calculate post-failure capacity, and rehearse recovery, ORR packages can demonstrate redundancy with real evidence rather than relying solely on replica counts or architectural buzzwords.
