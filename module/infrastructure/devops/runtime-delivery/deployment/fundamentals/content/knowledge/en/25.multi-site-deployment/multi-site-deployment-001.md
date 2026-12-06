# Multi-Site Deployment

## Roles of Hosts, Failure Domains, Availability Zones, and Geographic Regions

An application with multiple replicas is not necessarily resilient to infrastructure failures. If all replicas run on the same physical machine, rack, or data center zone, a failure at that location can still take down the entire service. Multi-site deployment distributes application components across more independent failure domains to reduce the likelihood that a single failure disrupts the entire system.

The concepts to distinguish are **host**, **failure domain**, **availability zone**, and **region**. A host provides compute resources for workloads. A failure domain describes the scope of resources that can be affected together by a single failure. An availability zone is typically an independent set of infrastructure within a geographic region. A region is a larger geographic area, usually with its own infrastructure, networking, and control plane services.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding these layers properly helps choose where to place replicas, design redundancy, steer traffic, and plan recovery. Having multiple sites only creates fault tolerance when the application, data, network, identity, and operational procedures are all designed to operate when one site is no longer available.

### 1. A host is where workloads actually run

A host is a machine that provides CPU, memory, storage, and network interfaces for one or more workloads. Depending on the platform, a host can be:

- A physical server in a data center.
- A virtual machine (VM) provisioned by a hypervisor.
- A worker node in Kubernetes or another cluster orchestrator.
- An instance or compute node from a cloud provider.
- A machine running containers or application processes in a self-managed environment.

A single host can run multiple containers, Pods, or processes. Those workloads share a portion of resources and depend on the host's kernel, hypervisor, power supply, NIC, disks, and network connectivity. If the host fails, every workload depending on it can be affected simultaneously.

For example, a service has three Pods, but the scheduler places all three Pods on the same worker node. When that node loses connectivity or experiences a kernel panic, all three Pods can simultaneously stop serving. The replica count is three, yet host-level fault tolerance is still equivalent to a single host.

Therefore, when evaluating redundancy, do not just count replicas. You need to know which hosts they run on, which storage they use, which network paths they connect through, and which infrastructure components they share.

### 2. A failure domain is the scope that can be affected together

A failure domain is a boundary used to group components that can fail together due to a common cause. The goal of multi-site design is to place critical copies across sufficiently independent failure domains.

Common layers:

| Layer | Failure example | Scope potentially affected |
|---|---|---|
| Process/container | Crash, deadlock, runtime error | A single process or container |
| Host/VM | Kernel panic, VM failure, disk/NIC failure | Workloads on the host/VM |
| Rack/power domain | PDU, ToR switch, or cooling failure | Multiple hosts in the rack or cluster |
| Cluster | Cluster control plane, storage, or network failure | Workloads in the cluster |
| Availability zone | Power, network, or infrastructure outage in a zone | Multiple clusters/hosts in the zone |
| Region | Widespread outage, regional service failure, or network backbone failure | Multiple zones in the region |
| Provider/control plane | Shared identity, registry, DNS, or management service failure | Can affect multiple regions |

These layers can be nested, yet they are not always strictly independent. Two AZs may share certain management services or network backbones. Two regions may depend on the same identity provider, DNS domain, CI/CD system, or secret manager. The design must identify both direct failure domains and shared dependencies.

### 3. Why multiple replicas on the same host do not provide infrastructure-level HA

Replicas help handle more requests and can replace failed processes. However, replicas only provide redundancy against failures they do not share.

For example:

- Two processes on the same host can both be lost when the host reboots.
- Two VMs on the same hypervisor can both be affected when the hypervisor fails.
- Multiple Pods on the same node can all be lost when the node or network interface fails.
- Multiple nodes in the same rack can all be lost when rack power or the rack switch fails.
- Multiple AZs can still lose connectivity if the application depends on a single DNS or control plane.

A good design distributes replicas according to the failure domain the system needs to tolerate. If the requirement is to tolerate losing a host, replicas must be placed across multiple hosts. If the requirement is to tolerate losing an AZ, replicas and dependencies must be distributed across multiple AZs. If the system must tolerate losing an entire region, capacity and data must exist in another region.

### 4. Availability zones and regions

An **availability zone (AZ)** is typically one or more data centers whose power, networking, and physical infrastructure are designed to reduce failure correlation with other AZs in the same region. AZs usually have low enough network latency to deploy workloads that need frequent communication.

A **region** is a distinct geographic area consisting of one or more AZs. Regions are typically farther apart and may be located in different cities or countries. Distance helps reduce the chance of sharing a physical or regional outage, but increases latency and data synchronization complexity.

| Characteristic | Availability zone | Region |
|---|---|---|
| Scope | An infrastructure domain within a region | A larger geographic area |
| Distance | Usually close together | Can be significantly far apart |
| Interconnect latency | Usually lower | Usually higher and more variable |
| Goal | Tolerate data center/zone failure | Tolerate widespread or regional failure |
| Replication | Can be near-real-time synchronous depending on the system | Usually requires dedicated design for WAN latency |
| Cost and operations | Usually lower than multi-region | Higher due to distributed data, networking, and operations |

AZ naming and degrees of independence vary across providers. Do not assume an AZ corresponds to exactly one building or that two AZs share zero infrastructure. Rely on the failure domain descriptions and commitments of the platform you operate.

### 5. Distinguishing multi-host, multi-zone, and multi-region

Different deployment levels address different types of failures:

| Model | Distribution | Failures tolerated | What is not automatically guaranteed |
|---|---|---|---|
| Multi-process | Multiple processes on one host | Single process failure | Host failure |
| Multi-host | Replicas across multiple hosts | One host/VM failure | Rack, zone, or region failure |
| Multi-rack | Hosts across multiple racks/power domains | One rack or power domain | Zone/region failure |
| Multi-zone | Replicas across multiple AZs | One AZ outage | Region-wide or shared dependency failure |
| Multi-region | Workloads across multiple regions | One region losing serviceability | Data consistency, global dependencies, and failover correctness |

Not every application needs multi-region. For many systems, multi-zone combined with independent backups and a disaster recovery plan can achieve the objectives at a more reasonable cost. Choose the redundancy level based on availability, RTO, RPO, latency, data, and cost requirements.

### 6. Role of hosts in multi-site architecture

Hosts provide compute capacity at each location. When designing multi-site deployments, you need to manage:

- **Capacity:** CPU, memory, disk, network bandwidth, and instance limits.
- **Placement:** which workloads are allowed to run on which hosts, racks, zones, or regions.
- **Isolation:** whether critical workloads need separation from other workloads to reduce noisy neighbors.
- **Health:** whether a host has sufficient resources and healthy status to accept workloads.
- **Lifecycle:** how hosts are drained, patched, rebooted, replaced, and decommissioned.
- **Identity:** how hosts/workloads receive identities and credentials appropriate to their location.
- **Storage:** local data, persistent volumes, and attach/replication capability when a host is lost.
- **Network:** paths to gateways, databases, services, and other sites.

A host marked healthy does not guarantee that the application on it is healthy. Conversely, an application may temporarily continue serving even if a host metric degrades. Both infrastructure and application behavior must be monitored.

### 7. Placement, anti-affinity, and topology spread

The orchestrator needs to know how workloads should be distributed. You can use:

- **Node selector/affinity:** select hosts with matching labels or attributes.
- **Pod anti-affinity:** avoid placing replicas of the same service on the same node or specified domain.
- **Topology spread constraints:** distribute replicas relatively evenly across nodes, zones, or topology keys.
- **Taints/tolerations:** restrict which workloads are allowed to run on a group of nodes.
- **Dedicated node pools:** reserve resources for critical workloads or those with special requirements.

Conceptual example with Kubernetes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      containers:
        - name: app
          image: registry.example.internal/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

This is an illustrative example, not a complete production manifest. Topology labels, scheduler policies, AZ counts, and actual capacity must be verified on the cluster. If one zone lacks resources, a `DoNotSchedule` policy can leave Pods in `Pending` rather than concentrating extra replicas in another zone. That is a trade-off between failure domain distribution and schedulability.

Hard anti-affinity can prevent the scheduler from placing workloads when there are not enough nodes/zones. Soft preferences improve schedulability but do not guarantee distribution. Choose based on the service's criticality and redundancy capability.

### 8. Capacity planning when losing a failure domain

Multi-AZ deployment is only meaningful if the remaining AZs have sufficient capacity when one AZ is lost. If each AZ only has enough capacity to handle its exact share of normal load, losing a zone can overload the remaining zones.

For example, a service needs 12 units of capacity at peak load. If split evenly across three AZs, each AZ provides 4 units. When one AZ is lost, the remaining two AZs only have 8 units, which is insufficient for peak load. To tolerate losing one AZ while still handling full load, the remaining two AZs must have a combined capacity of at least 12 units, plus appropriate headroom.

Capacity planning must consider:

- Normal load and peak load.
- Remaining capacity after losing a host, rack, AZ, or region.
- Time the autoscaler needs to add capacity.
- Quotas and resource limits in each zone.
- Capacity of databases, caches, brokers, and networks.
- Behavior when traffic shifts to the remaining sites.
- Headroom for rollouts, drains, and restarts.

Do not calculate only application CPU/memory. If all traffic shifts to one region, but database connection limits, NAT gateways, or message brokers are insufficient, the service can still fail.

### 9. Application redundancy must go together with dependency redundancy

A multi-zone application may still depend on a single database in one zone, a cache without replicas, or a gateway that exists in only one region. That single component becomes a single point of failure.

Map dependencies along each flow:

- Client to DNS/global traffic manager.
- Traffic manager to edge, CDN, WAF, or load balancer.
- Load balancer to ingress/gateway and application replicas.
- Application to database, cache, broker, object storage, and external APIs.
- Workload to identity provider, secret manager, registry, and telemetry backend.
- Control plane and CI/CD to clusters/sites.

For each dependency, identify its location, failure domain, redundancy mechanism, and behavior upon disconnect. It may be acceptable for certain dependencies not to be active-active if the application has a fallback or an appropriate RTO, but those limitations must be documented explicitly.

### 10. Data replication across sites

Data is the most complex part of multi-site deployment. Application replicas can be spun up quickly, but data must be synchronized and kept consistent according to system semantics.

Two common replication modes:

**Synchronous replication:** write operations are acknowledged only after data has been durably written across multiple nodes/sites according to configured conditions. It can reduce RPO, but increases latency and depends on inter-site connectivity. If connectivity is lost, the system may have to reject writes to preserve consistency.

**Asynchronous replication:** the primary site acknowledges the write first, then propagates changes to other sites. It usually reduces write latency and allows the site to keep operating when the link is disrupted, but replicas can lag behind and some recent writes may be lost if the primary site fails before syncing.

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Write acknowledgment | Waits for replication conditions | Does not wait for remote replicas |
| Latency | Usually higher | Usually lower |
| RPO | Can be near 0 within the guaranteed quorum/commit scope | Can lose unreplicated writes |
| Network partition | Can block writes or reduce availability | Can continue accepting writes but increases divergence risk |
| Best suited for | Data requiring strong consistency and a supporting topology | Workloads tolerating replication lag or having reconciliation |

Exact behavior depends on the database, topology, and commit policy. Do not infer an RPO of 0 merely from enabling synchronous replication; you need to understand the number of acknowledged replicas, quorum, failure modes, and geographic locations.

### 11. RPO, RTO, and recovery objectives

Two metrics commonly used to design DR:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, typically expressed as a time interval.
- **RTO (Recovery Time Objective):** the target time to restore service after an outage.

For example, an RPO of 5 minutes means the organization accepts potentially losing up to about 5 minutes of data as defined by the system; an RTO of 30 minutes means the target is to restore service within 30 minutes. These are targets that must be verified through replication, backups, failover, and runbooks.

RPO/RTO can differ by data type or service. An analytics system can tolerate a longer RPO than a payment system. A read API can recover faster than a primary write database.

To meet the objectives, you must account for detection time, decision time, traffic shifting, replica promotion, log replay, cache warming, data verification, and business checks. Do not measure only the time from clicking the failover button to when the load balancer switches routes.

### 12. Active-active and active-passive

**Active-active:** multiple sites serve normal traffic simultaneously. Traffic is distributed by latency, geography, capacity, or policy. Concurrent writes, sessions, caches, conflicts, and cross-site consistency must be handled.

**Active-passive:** a primary site serves traffic, while a standby site maintains data and capacity to take over when the primary fails. The passive site can run as hot standby, warm standby, or be provisioned only during an incident. Failover requires promoting data, verifying state, and shifting traffic.

| Criterion | Active-active | Active-passive |
|---|---|---|
| Normal traffic | Multiple sites serve simultaneously | One primary site, others wait |
| Capacity utilization | Can utilize multiple sites | Standby capacity may sit idle |
| Data complexity | Higher if multiple sites write concurrently | Usually simpler, though replication is still required |
| Failover | Shift traffic away from failed site, handle affected data | Promote standby site, then shift traffic |
| Cost | Usually higher due to synchronization and operations | Depends on warm/cold standby level |
| Risks | Conflicts, split-brain, routing, and consistency | Standby drift, insufficient capacity, or untested promotion procedures |

Active-active does not automatically yield higher availability if two sites share a common dependency. Active-passive also does not guarantee fast failover if the standby is not kept up to date, lacks capacity, or requires many manual steps.

### 13. Quorum, split-brain, and fencing

In a distributed system, when sites lose communication, each side may not know whether the other is still operating. If both claim to be primary and allow writes, the system can create **split-brain**: two data branches both accept changes and diverge.

Some systems use quorum to require enough votes from nodes/replicas before electing a leader or confirming writes. Quorum helps prevent both sides from being considered valid, but requires proper topology and voter counts. Placing two voters across two sites without a witness can prevent both from reaching quorum when the link partitions.

**Fencing** prevents an old primary from continuing to write after ownership has transferred to a new primary. Mechanisms can use a lease/generation token, a monotonically increasing epoch, or locks at the storage/database layer. Changing DNS or traffic routes alone is not enough to prevent the old site from continuing to write data.

During failover, you must determine who has write authority, which site has been fenced, and how to prevent the old primary from returning and overwriting newer data.

### 14. Traffic steering across sites

Traffic steering decides which site a request goes to. Common mechanisms:

- **Latency-based routing:** choose the site with lower measured latency.
- **Geographic routing:** choose the site based on the client's location or region.
- **Weighted routing:** distribute according to configured percentages.
- **Failover routing:** switch to the standby site when the primary fails its health policy.
- **Anycast/edge routing:** direct clients to a nearby or policy-appropriate network point.

The traffic manager can sit at DNS, global load balancer, CDN, edge network, or service mesh layers. Each layer has its own caching, propagation delay, and health evaluation behavior.

Do not rely solely on ping or an open TCP port to conclude a site can serve traffic. Health checks should reflect the health of the protected flow, yet should not depend on every optional service such that a minor error removes a site from traffic.

### 15. DNS failover latency and limitations

DNS-based failover usually updates records or responses so clients connect to a different site. However, changes do not propagate instantaneously to every client:

- Resolvers and clients may cache records according to TTL.
- Some applications hold connection pools open longer than the TTL.
- Mobile clients or proxies may cache differently than expected.
- DNS health checks can be slow to detect failures or misjudge health.
- Clients may continue using the old IP address until connections expire.

Therefore, DNS failover cannot always meet a short RTO. For rapid switching requirements, you may need a global load balancer or edge routing capable of updating traffic directly. Regardless of the tool used, inspect connection draining, keep-alive, and session affinity.

### 16. Sessions and user state

If sessions are stored only in the memory of a single host or site, shifting traffic to another site can log users out or cause them to lose in-progress work.

Approaches to handle this:

- Store sessions in a shared, fault-tolerant store.
- Use stateless tokens with expiration and proper revocation controls.
- Replicate session state across sites according to defined semantics.
- Accept re-authentication or session loss if service objectives allow.
- Use sticky sessions only with clear justification and an understanding of the impact when a site/host is lost.

Sticky sessions can reduce state movement between requests, but reduce flexible load distribution and do not protect sessions when the hosting site is lost. For critical business state, do not rely solely on in-memory sessions.

### 17. Data residency and data storage location

Multi-region can help reduce latency and improve resilience, but data is not always legally permitted to be replicated freely across borders.

Before replicating or failing over, determine:

- Which data is allowed to be stored in which regions/countries.
- Whether personal or sensitive data has special handling requirements.
- Whether backups, logs, traces, and telemetry contain data subject to residency rules.
- Whether secrets, encryption keys, and key management must reside in the same jurisdiction.
- Whether the standby site is permitted to receive data and serve users of the primary site.
- Whether the failover procedure requires legal approval or specific conditions.

Data residency does not apply only to the primary database. Logs, backups, object storage, search indexes, analytics pipelines, and support copies may also contain regulated data.

### 18. Deploying and promoting by region

When there are multiple regions, rolling out everywhere at once increases the blast radius. A safe strategy usually promotes by group:

1. Build an immutable artifact and test that exact digest.
2. Deploy to a test environment or low-risk region.
3. Verify configuration, schema, dependencies, and health in the first region.
4. Shift a portion of traffic and observe metrics per region.
5. Promote to the next region after gates pass.
6. Maintain the ability to halt the rollout without forcing other regions to proceed.
7. After completion, verify version distribution and configuration across all regions.

Do not build separate artifacts per region if the goal is the same release. Use the same digest and versioned per-environment configuration. If one region requires an intentional difference, document and test that difference explicitly.

Data and schema migrations require their own plan. If region A already runs new code while region B still runs old code, schemas and APIs must remain compatible during the transition period.

### 19. Failover and failback

**Failover** transfers the serving role from a failed site to an operational site. **Failback** returns the system to its original site or topology after the root cause of the incident has been resolved.

Failover typically includes:

1. Detecting and confirming that a site no longer meets the health policy.
2. Preventing two sites from both accepting writes if the architecture does not support multi-writer.
3. Fencing or isolating the old primary when necessary.
4. Identifying the most up-to-date data replica and its replication lag.
5. Promoting the standby database/cluster according to procedure.
6. Verifying schemas, data, and dependencies.
7. Shifting traffic and monitoring.

Failback is not as simple as turning the old site back on. The old site may be stale relative to the currently serving site. You must synchronize data, verify consistency, establish the new primary role, and shift traffic in a planned manner. Do not let the old site automatically become primary merely because it restarted.

### 20. How disaster recovery differs from high availability

High Availability (HA) focuses on maintaining service when a common component or failure domain fails. Disaster Recovery (DR) prepares for major outages that render the primary site or region unusable.

| Criterion | High Availability | Disaster Recovery |
|---|---|---|
| Target failures | Single host, node, rack, AZ, or component | Loss of site/region, widespread data corruption, or prolonged outage |
| Recovery approach | Automatic rescheduling, failover, or traffic shifting | May require promoting replicas, restoring backups, and coordinated procedures |
| RPO/RTO | Usually lower depending on architecture | According to agreed DR objectives |
| Testing | Health/failover and resilience tests | DR exercises, restore tests, and failover rehearsals |
| Components | Replicas, quorum, routing, dependency redundancy | Independent backups, runbooks, emergency permissions, and standby capacity |

HA does not replace backups. Replication can propagate accidental deletions or data encrypted by ransomware. Backups require protected copies and tested recovery capabilities.

### 21. Backups independent of replication

Replication keeps data at the standby site near-current, but it is not an independent backup. If a data deletion or corruption is replicated, both primary and replica can be affected together.

A data protection strategy should consider:

- Scheduled backups and point-in-time recovery.
- Backup copies stored in a separate failure domain or account.
- Immutability/object lock or mechanisms preventing unauthorized modification/deletion.
- Encryption and independent key management.
- Backup integrity verification.
- Restore drills in an isolated environment.
- RPO/RTO per data classification.
- Emergency restore permissions and auditing.

Do not declare DR ready just because a dashboard reports backup jobs succeeded. You need evidence that data can be restored and that the application can use the restored data.

### 22. Per-site observability

System-wide aggregated metrics can hide a failing site. Attach telemetry to region, AZ, cluster, host, release, and workload version as appropriate.

Signals to monitor:

- Request success/error rates and latency by site/route.
- Traffic share and healthy endpoint count at each site.
- Replica readiness, restarts, capacity, and scheduling failures.
- Database replication lag, quorum, and leader/primary state.
- Queue lag, consumer health, and message age.
- Network latency, packet loss, and inter-site connectivity.
- DNS/global routing health and propagation.
- Secret/identity provider availability.
- Backup freshness and restore readiness.
- Business success rates and data divergence by region.

Dashboards should answer: which site is receiving traffic, which site is primary, how far data is synchronized, how much capacity remains, and when the last failover occurred.

Avoid using overly high-cardinality labels like every request ID as metric labels. Use traces/logs for request-level details and metrics for aggregations along operational dimensions.

### 23. Failure domain testing and failover drills

A multi-site architecture is only trustworthy after testing its response to failures. Drills can include:

- Draining or shutting down a worker node.
- Removing a rack/zone from receiving traffic in a test environment.
- Simulating connectivity loss between AZs or regions.
- Testing database leader failover and fencing.
- Making the secret provider or registry temporarily unreachable.
- Testing the global traffic manager when a site fails its health check.
- Restoring backups and verifying data.
- Testing failback after the old site recovers.

Conduct drills within a controlled scope, with an owner, blast-radius limits, stop conditions, and observation. Do not start by inducing failures directly in production without an approved procedure and scope.

After each drill, measure actual RTO/RPO, detection time, decision time, traffic switch time, and manual steps. Update runbooks based on what was observed, not just the design on paper.

### 24. Common multi-site design mistakes

**Multiple replicas on the same host.** Host failure can take out all replicas. Use anti-affinity or topology spread aligned with the failure domain to protect.

**Multiple hosts in the same rack/power domain.** Rack failure can bring down all hosts. Distribute across more independent power and network domains.

**Multi-zone application with a single unredundant database primary.** The application stays up but cannot serve operations requiring the database. Design HA/replication for critical dependencies.

**Multi-region without write rules.** Two sites can write concurrently and cause conflicts or split-brain. Define primary, quorum, ownership, and fencing.

**Expecting DNS failover to be instantaneous.** Resolvers and client caches can retain old IPs. Measure propagation and handle long-lived connections.

**Failing over without checking capacity.** The standby site can overload when taking all traffic. Calculate capacity for failure scenarios and headroom.

**Replicating without backups.** Corruption or deletion can propagate to replicas. Maintain independent backups and test restores.

**Ignoring data residency.** Replicas or backups may be placed where they are not permitted. Check policies before replicating and failing over.

**Rolling out all regions simultaneously.** One release bug can impact every geography. Promote by group and enforce per-region gates.

**Not rehearsing failback.** The old site may lack recent data or have configuration drift. Prepare controlled synchronization and role switching.

### 25. Example: deploying orders-api across three AZs

Suppose a region has three AZs and the `orders-api` service needs to keep serving when one AZ is lost.

**Placement:** run at least three replicas, configured with zone topology spread and node anti-affinity. Each AZ has sufficient node capacity to run its workloads.

**Capacity:** calculate so that the remaining two AZs can absorb the required load when the third AZ is lost. Database, cache, broker, ingress, and NAT/network capacities must also support that load.

**Data:** the database uses a replication/quorum mechanism matching RPO/RTO. The application does not assume every database replica can accept writes. Sessions and caches are shared or have clear fallback mechanisms.

**Routing:** the load balancer sends traffic only to Ready endpoints. When one AZ is lost, traffic shifts to the remaining two AZs; old connections drain or reconnect.

**Verification:** after a simulated outage, check replica distribution, error rate, p95 latency, database pool, queue lag, and order success. Measure the time from detection until the service stabilizes.

This design protects against a single AZ outage within the assumed scope. It does not automatically protect against losing an entire region, global DNS failure, identity provider failure, or data corruption.

### 26. Example: active-passive multi-region for billing

A billing system needs to maintain consistent transaction data with a low RPO. The team chooses region A as primary and region B as warm standby.

**Normal state:** region A accepts writes and serves primary traffic. Region B runs minimal workloads, receives replication, and monitors lag. The global traffic manager routes users to region A.

**During an outage:** the system detects region A is no longer serving. The coordinator confirms the scope, prevents the old primary from continuing writes if split-brain is a risk, checks replication position, and promotes the database in region B.

**Before opening traffic:** verify schemas, data, identity, secrets, capacity, queues, and dependencies. Run safe smoke/synthetic transactions, then shift traffic proportionally and monitor business metrics.

**After recovery:** region B becomes primary. When A comes back up, do not automatically switch roles. The team synchronizes data from B to A, verifies consistency, rehearses failback, and picks a time to shift traffic if needed.

The warm standby model reduces infrastructure provisioning time, yet still requires testing scale-up capability. Replication lag, promotion time, DNS/traffic propagation, and business checks determine the actual RPO/RTO.

### 27. Multi-site deployment design checklist

Before choosing multi-host, multi-zone, or multi-region, the team should confirm:

- [ ] Protected services and target failure types are identified.
- [ ] Host, rack, cluster, AZ, and region are distinguished in the topology.
- [ ] Replicas are distributed across appropriate failure domains.
- [ ] Anti-affinity/topology spread does not create unintended concentration points.
- [ ] Remaining capacity is sufficient when losing a host, AZ, or site per required scenarios.
- [ ] Databases, caches, brokers, storage, networking, and identity have no unintended single points of failure.
- [ ] Replication, consistency, quorum, and writer ownership rules are defined.
- [ ] Fencing or split-brain prevention mechanisms exist for failover.
- [ ] RPO/RTO are defined and measured via drills.
- [ ] Active-active or active-passive is selected based on data semantics and cost.
- [ ] Traffic steering, health checks, DNS TTL, and connection draining are verified.
- [ ] Sessions and user state have a strategy for site switches.
- [ ] Data residency and backup/log/telemetry locations have been reviewed.
- [ ] Per-region rollouts have gates, pause capability, and identical artifact digests.
- [ ] Backups are independent of replication and restores have been tested.
- [ ] Dashboards/alerts are segmented by region, AZ, cluster, and release.
- [ ] Failover, failback, and inter-site disconnect have been rehearsed.
- [ ] Runbooks state owners, emergency permissions, fencing, promotion, routing, and verification.

### 28. Checklist during failover or site recovery

- [ ] Confirm the failed site/zone and blast radius.
- [ ] Identify the current primary/writer and prevent split-brain.
- [ ] Check replication lag, quorum, and recoverable data point.
- [ ] Confirm the standby site has the required capacity and dependencies.
- [ ] Promote workloads/databases according to the runbook.
- [ ] Verify artifacts, configs, secrets, identity, and schemas.
- [ ] Check endpoints, traffic steering, and long-lived connections.
- [ ] Run controlled smoke tests and synthetic transactions.
- [ ] Monitor technical and business metrics by site.
- [ ] Record actual RPO/RTO, data lost, or data needing reconciliation.
- [ ] Fail back only once data and the primary role have been synchronized and verified.
- [ ] Save evidence and update runbooks after the incident.

### Conclusion

Multi-site deployment begins with understanding hosts and the failure domains workloads share. Multi-host protects against machine failures; multi-zone improves resilience within a region; multi-region supports recovery during widespread outages while increasing latency, cost, and data complexity. You must distribute replicas according to the proper topology, plan capacity for site-loss scenarios, design replication/quorum/fencing, control traffic and data residency, and maintain independent backups. Only when failover, failback, and post-failure verification are rehearsed does a multi-site architecture have evidence that it meets availability, RPO, and RTO targets.
