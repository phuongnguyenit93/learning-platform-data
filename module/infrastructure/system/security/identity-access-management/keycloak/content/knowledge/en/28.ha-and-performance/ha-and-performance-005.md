# Single-Zone, Multi-Zone, and Multi-Cluster Deployments

A Keycloak topology can survive losing a single process yet still go completely down when losing an availability zone or an orchestration layer. To choose the right architecture, you need to state clearly which failure domains you want to tolerate, which state must be preserved, and what recovery time is acceptable.

Multiple instances, multiple availability zones, and multiple clusters are distinct choices. They do not automatically deliver the same level of protection, nor do they replace strategies for databases, caches, DNS, keys, and incident recovery.

This lesson is part of the **HA and Performance** chapter, helping compare Keycloak deployment models by failure scope and operational requirements. The content applies to shared identity platforms serving OIDC/SAML, independent of the language or framework of integrated applications.

## 1. Align on Terminology Before Designing

The word "region" or "zone" can sometimes be used loosely. In this lesson:

| Term | Meaning |
|---|---|
| Region (geographic region) | A geographic infrastructure area per the provider's model |
| Availability zone (AZ) | An infrastructure domain designed to have a degree of fault independence within a region |
| Instance/node | A process/machine/container running Keycloak |
| Keycloak/cache cluster | Group of members coordinating state per a product-supported topology |
| Orchestration cluster | For example, a container platform cluster with its own control plane and resources |
| Deployment/site | A deployment/operational unit, which may encompass multiple components |

One orchestration cluster can host multiple Keycloak instances. Two orchestration clusters do not automatically become one Keycloak cluster, and two Keycloak clusters do not automatically have consistent data just because they share a hostname.

AZ independence must also be checked against actual infrastructure. Splitting nodes onto two differently named labels does not prove they sit in two physically independent failure domains.

## 2. Choose Based on Failure Domains and Service Targets

Before picking a cluster count, determine:

- Do you need to tolerate losing one node, one host, one AZ, or an entire region?
- Do new logins, refreshes, client credentials, and administration share the same targets?
- How much data loss in time is acceptable, and for which data types?
- Must active sessions continue seamlessly, or is requiring re-login acceptable?
- Is staffing sufficient to operate a complex topology during an incident?
- Do dependencies outside Keycloak meet the same targets?

**RTO** is the target time to recover service within the defined scope. **RPO** is the acceptable level of data loss measured in time.

For an identity system, RPO is not just losing a few newly created users. It can also include:

- Losing permission revocations or account lockouts.
- Restoring client secrets or keys that had been retired.
- Losing credential/MFA updates.
- Losing session state or related audit records.

Specify the security meaning of data loss rather than just writing "15-minute RPO" on a diagram.

## 3. Main Topologies

| Model | Can Protect Against | Notable Limitations |
|---|---|---|
| Single instance in one AZ | Some faults handled via restart/restore | No process/node redundancy at the time of failure |
| Multiple instances in one AZ | Process/host loss if placement and capacity are right | Loss of the AZ or shared dependencies can still stop the system |
| Single cluster across multiple AZs in one region | Loss of one AZ domain per designed topology and dependencies | Depends on control plane, database/cache, and inter-AZ networking |
| Multiple clusters in the same region | Isolates some orchestration/deployment cluster faults | Requires cross-cluster data, cache, routing, and operational coordination |
| Multi-region active/passive | Recovery when primary region is unavailable | RPO/RTO, replication lag, and authority transition procedures |
| Multi-region active/active | Can serve from multiple locations if full topology is supported | Very high consistency, latency, partition, and operational demands |

The word "can" matters: multiple copies only have value when they do not fail together and the remainder is eligible to serve.

## 4. Multiple Instances in One AZ

This model is usually the first improvement over a single instance:

```mermaid
flowchart TB
    U[Client] --> LB[Load balancer]
    subgraph AZ1[Single AZ]
        LB --> A[Keycloak A]
        LB --> B[Keycloak B]
        A --> DB[(Database)]
        B --> DB
    end
```

It can help when a process or host stops, but only if:

- Instances do not sit on the same single failing host.
- The load balancer detects unhealthy backends.
- Cluster/state are coordinated properly.
- Remaining instances have enough capacity at target load.
- Database and network paths stay operational.

This model should not be described as AZ-fault-tolerant if all components reside in that AZ. Off-site backups help recovery, not turn the current serving path into instant standby.

## 5. Single Cluster Across Multiple AZs in the Same Region

A cluster can distribute instances across multiple AZs according to a supported model and suitable network conditions.

```mermaid
flowchart TB
    CLIENT[Client] --> EDGE[Redundant entry point]
    EDGE --> A[Keycloak in AZ A]
    EDGE --> B[Keycloak in AZ B]
    EDGE --> C[Keycloak in AZ C]
    A <--> STATE[Cluster/cache per supported topology]
    B <--> STATE
    C <--> STATE
    A --> DATA[(Data layer with multi-AZ plan)]
    B --> DATA
    C --> DATA
```

### Placement Must Cover Data as Well

Spreading pods is insufficient if the primary database, volumes, caches, or critical proxies still depend on a single AZ. Audit every component and connection path.

For data with copies/owners in cache, understand how replicas are placed across failure domains. Having two copies on two nodes does not guarantee they sit in two different AZs.

Topology labels, anti-affinity, and cache/database settings take effect only when the corresponding components actually use them. Verify actual placement and rehearse AZ loss.

### Inter-AZ Latency

State exchanges and database transactions can traverse inter-AZ links. Measure latency, bandwidth, transfer costs, and impact on p95/p99 of critical flows.

Do not conclude from ping alone that a topology is suitable. A single login can generate multiple sequential interactions and amplify latency impact.

### Control Plane Can Still Be a Shared Dependency

A platform cluster spanning multiple AZs can provide good fault tolerance, yet a misconfiguration or outage in the control plane/deployment policy can still impact the entire workload. Understand the boundaries created by using a single orchestration cluster.

## 6. Multiple Clusters in the Same Region

Multiple orchestration clusters can help isolate faults such as a platform upgrade, bad policy, or one cluster's control plane. However, Keycloak requires a supported data/cache architecture for clusters to serve the same authority together.

Distinguish two goals:

1. **Multiple deployments serving the same authority:** data, keys, state, and issuer must be coordinated under an appropriate topology.
2. **Multiple independent authorities:** each deployment has its own data and trust boundaries; relationships between them are federation/brokering or purpose-built integrations.

Do not take two independent databases, give them the same realm name, and place them behind a shared load balancer to achieve the first goal.

### Things That May Require Dedicated Design

Depending on version and supported multi-cluster model, the architecture may require external cache components, replication mechanisms, latency bounds, and specific database models. Do not assume any single-cluster embedded cache config scales to multi-cluster simply by adding peer addresses.

Check guidance for the exact version and verify the entire topology. A capability supported within the same region over a low-latency network is not automatically supported between two distant regions.

### Remaining Shared Dependencies

Even with two independent orchestration clusters, they may still share:

- Database and connection endpoints.
- Global/regional load balancers.
- DNS and certificates.
- Secret manager or key store.
- Cloud accounts, policy systems, or deployment pipelines.

A topology with two clusters where every shared dependency shares a single failure path must be evaluated accordingly.

## 7. Multi-Region Active/Passive

In active/passive, one site serves primarily while the other is prepared to take over when conditions are met. Passive can be cold, warm, or hotter depending on RTO and cost.

```mermaid
flowchart LR
    USER[Client] --> ROUTE[Site-based routing]
    ROUTE --> PRIMARY[Primary site]
    ROUTE -. On failover .-> DR[Standby site]
    PRIMARY --> DB1[(Primary data)]
    DB1 -. Replication/backup per design .-> DB2[(Recovery data)]
    DR --> DB2
```

Clearly define conditions for opening the standby site:

- Confirmed that the old site is no longer permitted to write/serve outside design.
- Data has been restored/promoted to an acceptable point.
- Image, providers, configuration, and key/secret providers match.
- Issuer/hostname and TLS are accurate.
- Necessary security revocation changes have been applied.
- Standby site has enough capacity and network paths to required dependencies.

### Fencing

Fencing is the mechanism that prevents the old side from continuing writes/serving contrary to the failover decision. Implementation depends on infrastructure and topology: data access permissions, routing, credential sources, or supported coordination mechanisms.

A DNS change does not automatically ensure every client has stopped calling the old site. DNS caches, existing connections, and internal paths can keep sending traffic there.

Do not let two sites simultaneously think they are the sole authority allowed to write when the topology does not support that.

## 8. Active/Active Requires More Than Global Routing

Active/active for the same authority can require both sites to simultaneously accept operations involving users, clients, credentials, and sessions. The difficulty does not lie solely in routing requests to the nearest site.

Scenarios that must have answers:

- A user changes their password at site A and logs in at B immediately afterward.
- An account or client is disabled at A, while B has not yet received the change.
- A privileged role is revoked during a network partition.
- Refresh tokens are used from two sites under rotation policies.
- A multi-step login flow traverses different sites.
- Signing keys or identity provider configurations are changed.

Asynchronous replication can create a window of stale data. Synchronous replication can raise latency and force explicit choices during network splits. There is no single "active/active" pattern that automatically solves all trade-offs.

Deploy only under topologies supported by the Keycloak version and data/cache layers, with explicit network bounds. If requirements cannot be justified, active/passive may be easier to operate and verify.

## 9. Issuer and Keys Form Part of the Authority

If sites represent the same authority, the public issuer must remain consistent by design. Shifting traffic from primary to standby should not accidentally change:

```text
https://sso.example.com/realms/learning
```

into an unplanned site-specific issuer.

Manage:

- Hostname, scheme, port, path prefix, and realm.
- Discovery/JWKS and published endpoints.
- Active signing keys and the set of public keys trusted by relying parties.
- Usability of external key providers at the serving site.
- Keys retired due to compromise or policy.

An older database/realm copy can restore revoked keys or secrets. The standby site must apply mandatory changes before taking traffic.

If the goal is two independent authorities, use distinct issuers and explicit trust relationships. Do not share the same private key/issuer merely to keep APIs from noticing data differences.

## 10. Sessions and Tokens Have Different Continuity Levels

Do not lump these targets into a single phrase "zero session loss":

| State/Behavior | Question to Verify |
|---|---|
| Access tokens validated locally by APIs | Are tokens still accepted per signature/claims/policy? |
| Refresh tokens | Does the new site have enough state and policy to process them properly? |
| SSO sessions | Are they persisted/replicated in the chosen model? |
| In-flight authentication flows | Can they continue, or must some steps be redone? |
| Offline sessions/tokens | Up to which point are data and revocations recovered? |
| Application-owned sessions | How do applications handle site failover and logout? |

Old JWT tokens still accepted by APIs do not prove Keycloak has recovered new issuance capability. Conversely, users logging in again successfully does not prove all offline sessions recovered properly.

Do not extend access tokens or grant offline access unconditionally to mask an architecture that has not achieved HA. Doing so alters access windows and revocation risk.

## 11. Calculate RTO Across the Entire Recovery Chain

Realistic RTO can consist of many parts:

```text
T_detection
+ T_decision_and_fencing
+ T_data_recovery
+ T_startup_and_verification
+ T_routing_shift
+ T_client_convergence
```

Some parts may overlap, but none should be omitted when planning.

Short DNS TTLs do not guarantee all clients switch immediately. Resolvers, connection pools, and proxy layers can retain state in their own ways. Measure from the client side under realistic conditions, not just when the record update finishes.

RPO must be based on data that actually reached the destination or recoverable backup/log points, not just a configured "replicate every minute" schedule. Monitor actual lag and recoverability.

Even when design aims for zero data loss via synchronous mechanisms, in-flight requests can still fail or responses be lost. RPO and uninterrupted experience are two different metrics.

## 12. Capacity After Losing an AZ or a Site

A redundant topology only helps if the remainder has enough capacity. Size for peak load during an incident, not just even distribution in normal state.

For example, three AZs share load evenly. When one AZ is lost, the remaining two AZs must absorb the extra share plus cache/data recovery overhead and client retries.

Evaluate:

- Remaining Keycloak capacity under real login/token profiles.
- Total connection pools to the database when nodes scale up.
- Database, cache, key store, and external provider quotas.
- Inter-AZ or inter-site bandwidth/latency.
- Time to provision new nodes and ability to pull images/secrets when the control plane is degraded.
- Operational components needed during that exact incident.

Do not run every site near maximum utilization and expect a single surviving site to absorb the entire load without degradation.

## 13. Failover and Failback Procedures

### Failover

A runbook must specify:

1. Which signals suffice to trigger site switchover and who/what mechanism decides.
2. How to prevent the old site from continuing outside allowed topology.
3. Which data point and level of data loss are acceptable.
4. How to prepare configuration, keys, secrets, and revocation changes at the new site.
5. Which tests must pass before opening traffic.
6. How to shift routing and monitor client convergence.
7. Stop conditions or rollback steps if verification fails.

Automation can reduce time, but only when decision criteria are sound. A weak health check causing ping-pong failover can worsen an outage.

### Failback

Returning to the old site should not be just flipping DNS back. That site may lack data generated while standby served, or still hold old credentials/permissions.

Identify the authoritative data source again, synchronize/restore per supported topology, verify fencing, and perform a controlled cutover. If data conflicts exist, do not manually merge Keycloak tables with ad-hoc scripts.

Upon completion, verify no temporary routes, emergency credentials, or broadened permissions remain behind.

## 14. Testing Matrix by Failure Domain

| Incident | What Must Be Proven |
|---|---|
| Loss of one process | Routing removes node and remaining flows meet targets |
| Loss of one host | Placement prevents losing all replicas at once |
| Loss of one AZ | Database/cache/edge and remaining capacity meet topology |
| Loss of one cluster's control plane | Workloads and operability behave as designed |
| Loss of database primary | Failover, pools, and data meet RPO/RTO |
| Loss of inter-site connectivity | No writes/serving violating consistency policy |
| Loss of primary region | Standby site recovers full dependencies and authority |
| Loss of secret/key service | Related functions behave clearly without bypassing security checks |
| Site failover then failback | No new data lost, no revoked credentials restored |
| Incident during rollout | No mixing of versions/topologies outside supported paths |

In each scenario, test new logins, new token requests, refreshes, and critical flows. Evaluate requests started before the fault separately from requests started after the transition.

Exercises require appropriate scope, data, and permissions. Do not treat a single successful restart as proof of surviving AZ or region loss.

## 15. Common Design Mistakes

### Counting Replicas Instead of Failure Domains

Three pods on the same host or same AZ can fail together. Redundancy must tie to actual placement of both data and network paths.

### Duplicating Only the Keycloak Layer

Database, external cache, DNS, edge, or key store may still be a single shared dependency. Look at the entire identity path.

### Two Clusters Using Two Independent Databases Under the Same Issuer

Without a supported consistency mechanism, this is not a properly functioning single authority. Users, permissions, and keys can differ per request.

### Treating WAN Like an Intra-Region Network

A topology designed for low latency does not automatically fit across large geographic distances. Verify support limits and real load.

### Using DNS as the Only Fencing Mechanism

Clients can continue calling the old site. Mechanisms are needed to block serving/write authority inconsistent with the failover decision.

### Restoring Old Data While Forgetting Security Changes

Secret revocations, account locks, and permission changes can be lost within the RPO window. Maintain an authoritative reference source and re-apply steps before opening the site.

### Claiming "Zero Disruption" From Token Caches Alone

APIs still accepting old tokens do not prove logins and new token issuance work. Measure the paths that actually depend on Keycloak.

## 16. Selection Example Based on Learning Platform Needs

A learning platform needs to survive losing an AZ during class hours, yet can accept a controlled recovery procedure if an entire region fails.

Design selected after testing:

- Primary serving deployment is distributed across AZs per a version-supported topology.
- Database, cache/cluster, and edge have matching fault-tolerance plans.
- Remaining capacity is tested under peak load with one AZ lost.
- Standby region has artifacts/configuration and a data strategy matching finalized RPO/RTO.
- Public issuer stays stable; site switchover includes fencing and key/revocation verification.
- Failback runbook is rehearsed rather than just having a DNS switch step.

This model must not be described as global active/active if the standby region does not regularly accept writes/traffic under that topology. Accurate terminology helps operations teams and users understand what can be guaranteed.

If requirements later shift to serving simultaneously across regions, that is a new architectural decision around data, caching, and consistency, not merely adding a backend to a global load balancer.

## 17. Topology Decision Completion Criteria

A chosen topology has solid grounding when:

- Region, AZ, orchestration cluster, and Keycloak cluster are clearly distinguished.
- Failure domains, RPO/RTO, and flows to sustain are finalized.
- Database/cache/key providers match a version-supported topology.
- Issuer, keys, and revocation policies hold true during transitions.
- The remainder has enough capacity when losing the target failure domain.
- Failover has fencing and failback has an explicit data plan.
- Shared dependencies are identified, not masked by cluster count.
- Rehearsal evidence and limits are documented per incident type.

The right architecture is one that survives the exact faults committed to, with a procedure the operations team can actually execute. Multiple AZs or multiple clusters only carry value when state, trust, and serving authority remain under control when infrastructure changes.