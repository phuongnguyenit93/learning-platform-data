# Designing for High Availability

**High availability (HA)** is the ability of a system to continue delivering essential functions when one or more components fail, undergo maintenance, or switch roles. In network security architecture, this goal extends beyond keeping packets moving: firewalls, VPNs, DNS, IDS/IPS, authentication, monitoring, and management systems must preserve **appropriate protective policies** throughout degradation and recovery.

Having two firewalls does not guarantee HA if both share a single switch, power feed, Internet circuit, authentication path, or receive the same flawed configuration. Similarly, a failover path that stays up while bypassing inspection keeps traffic flowing at the cost of elevated security risk. Therefore, HA design in the **SECURITY_NETWORK_SECURITY** module must unify **availability**, **security**, and **operability** within the same architectural decision.

This lesson belongs to the **Network Security Architecture Decisions** chapter and covers selecting HA models, failure domains, traffic paths, state synchronization, defensive layers, load balancing, monitoring, testing, and design acceptance evidence.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish availability, reliability, resiliency, disaster recovery, and redundancy; translate business goals into SLOs, RTO, and RPO.
2. Identify **single points of failure (SPOFs)** and **common-cause failures** across data paths, management paths, and security dependencies.
3. Compare active–passive, active–active, N+1, and multi-zone/multi-region redundancy based on device statefulness.
4. Design failover for firewalls, VPNs, IDS/IPS, DNS, identity services, Wi-Fi, and cloud networks without policy drift.
5. Select health-check mechanisms, quorum/fencing, config/state sync, routing, and capacity headroom.
6. Build test scenarios, measure failover impact, and document architectural decisions as an ADR.

## 2. What Does High Availability Actually Measure?

### 2.1. Core Concepts

| Concept | Meaning in network security | Example |
|---|---|---|
| Availability | Proportion of time a function is delivered per measured criteria | Users access apps over VPN during the measured period |
| Reliability | Probability a system performs correctly over a given period | Firewall operates without faults throughout the period |
| Resilience | Ability to withstand faults, degrade gracefully, and recover | One ISP fails while traffic reroutes over the alternate ISP |
| Redundancy | Adding spare components or paths | Dual firewalls, dual switches, dual power feeds |
| HA/failover | Mechanism keeping service up when one component fails | Standby firewall assumes traffic processing role |
| Disaster recovery (DR) | Recovering from major outages exceeding normal HA scope | Failing over services to another region after a full-site loss |
| RTO | Maximum acceptable time to restore function after disruption | Restoring VPN path within a few minutes per internal target |
| RPO | Maximum acceptable data/state loss during recovery | Losing at most recent config/log changes per policy |
| SLI | Actual measured metric reflecting service health | VPN handshake success rate, DNS query success rate |
| SLO | Target threshold for a service indicator | Approved access success percentage within the measurement window |

**RTO and RPO do not replace each other.** RTO measures tolerable downtime; RPO matters especially for configs, logs, keys, policies, and preserved state. A switching network storing no application data may lack a traditional RPO, yet still requires preserving ACL changes and forensic evidence.

SLAs are typically formal agreements between parties, whereas SLOs are internal technical targets or agreed metrics for tracking service health. Designs must define precisely **which service** counts as available: reaching a URL, TCP connectivity, VPN authentication, or a complete business transaction.

### 2.2. Availability and Outage Duration

Using a simple calculation over the same window:

~~~text
Availability = time service meets criteria / total measurement time

Downtime budget = total measurement time × (1 − target availability)
~~~

Example over a 30-day period (43,200 minutes), *without excluding maintenance from the denominator*:

| Target | Equivalent max downtime in 30 days |
|---|---|
| 99.0% | 432 minutes (7 hours 12 minutes) |
| 99.9% | 43.2 minutes |
| 99.95% | 21.6 minutes |
| 99.99% | 4.32 minutes |

These numbers are budgeted limits, not actual results or guarantees that any HA topology will achieve them. Calculations depend on measurement windows, outage definitions, and SLO/SLA exclusions.

A classic estimate for systems with steady repair cycles is:

~~~text
Availability ≈ MTBF / (MTBF + MTTR)
~~~

MTBF is mean time between failures; MTTR is mean time to repair/recover. The formula ignores correlated dependency failures, simultaneous software bugs, risky maintenance, inter-site disconnects, and session drops during role switches; never use it as sufficient proof for multi-layer designs.

### 2.3. Measure Experience Instead of Checking Device Liveness Alone

A firewall replying to pings does not mean protected applications are working. Likewise, a healthy cluster status does not mean VPN authentication succeeds. Each critical function should have **real-user-path SLIs**, such as:

- VPN: connection setup success rate, authentication time, sessions dropped on failover.
- DNS: valid query responses, response latency, resolution across all access zones.
- Firewall: new session setup capability, preservation of key sessions, policy deny/allow accuracy.
- Wi-Fi: client connectivity/roaming continuity, working 802.1X/RADIUS authentication.
- IDS/IPS: traffic continues forwarding **and** inspection/detection keeps operating per policy.
- Cloud: service access across zones/VPCs and uninterrupted egress.

## 3. Start from Business Requirements and Trust Boundaries

Do not start by picking two appliances and a heartbeat protocol. First map the **service journey**:

1. Which source zone holds users or workloads? Do they connect via LAN, WAN, VPN, Wi-Fi, or Internet?
2. Where do trust flows start and end? Which firewalls, proxies, DNS, authentication, and inspection layers do they cross?
3. Which flows must always be permitted, and which must always be denied even during an outage?
4. What disruption can the business tolerate? Must established sessions survive failover or simply reconnect quickly?
5. Are there compliance, logging, data-classification, geographic storage, or cryptographic constraints?
6. How are budget, operational skill, licensing, vendors, and periodic testing constrained?

A **security invariant** is a security property that must never change during a failover. Examples:

- Guest networks cannot connect directly to management VLANs.
- Firewall admin interfaces are reachable only via authenticated VPN/bastions.
- Traffic from user zones to sensitive data zones always passes through mandatory control layers.
- Critical logs are never disabled simply because one collector is under maintenance.
- Backup paths never automatically relax ACLs or widen NAT.

Write invariants as positive/negative test criteria before selecting the architecture.

## 4. Analyzing Single Points of Failure and Common-Cause Failures

A **SPOF** is any component whose failure disables an essential function. A **common-cause failure** occurs when multiple replicas fail from the same root cause despite each replica being individually healthy beforehand.

| Layer | Commonly missed SPOF or common cause | Mitigation |
|---|---|---|
| Power and physical | Two firewalls on the same PDU, rack, room, or cable path | Independent power feeds, cable ducts, racks/zones as needed |
| Connectivity | Two firewalls plugged into one switch or same ISP last-mile | Dual switches, dual uplinks, verify carrier physical diversity |
| Control | Single config orchestrator or certificate service | Redundancy, caching/bounded dependencies, recovery procedures |
| Identity | VPN relying on a single RADIUS/IdP or DNS resolver | Multiple auth/DNS endpoints and paths |
| Software | Both nodes running the same buggy release or flawed config | Staged rollouts, config backups, supported rollbacks |
| Data plane | Redundant appliances, yet return routes still hit the failed node | Verify bidirectional routing and session symmetry |
| Cluster | Heartbeats sharing traffic links with no split-brain protection | Dedicated links, platform-supported health/quorum/fencing |
| Monitoring | Losing collectors and alerting systems together | Independent monitoring, multi-vantage observation, telemetry-loss alerts |
| Cloud | Two instances in one availability zone or one NAT gateway/quota | Multi-AZ placement, check quotas and zone-level dependencies |

**Two identical copies do not eliminate common-cause failures.** Interdependent elements must appear on diagrams. Multi-AZ does not protect against full-region outages; multi-region raises operational, routing, authorization, and data-sync complexity.

Assess every failure domain: interfaces, NICs, servers, switches, racks, power domains, AZs, sites, ISPs, DNS, IdPs, control planes, and administrative privileges. You do not need to duplicate everything: match dispersion to business loss impact and security demands.

## 5. Selecting an HA Model

### 5.1. Active–Passive (A/P)

One device processes traffic while the peer stands ready to take over upon failover triggers.

**Best suited for:** stateful firewall pairs, VPN gateways, network appliances with vendor-supported HA and state sync where predictable paths matter.

**Pros:** session and routing management is usually simpler than active–active; fewer asymmetric paths. **Trade-offs:** standby hardware sits largely idle, failover can still cause brief disruption, and state/policy sync must be exact.

### 5.2. Active–Active (A/A)

Multiple nodes process traffic concurrently, using load balancers, ECMP, routing, or cluster flow distribution.

**Best suited for:** stateless services, scale-out proxy architectures, and firewall/inspection platforms supporting true A/A clustering.

**Pros:** spreads load across nodes and can shrink blast radius on single-node loss. **Trade-offs:** asymmetric routing, session sync, state distribution, long-lived connections, and sudden overload on remaining nodes are harder to handle.

**Do not infer safe active–active HA from “multiple running instances.”** Confirm whether the platform supports stateful load sharing, session persistence, flow symmetry, and consistent policies.

### 5.3. N+1 and Multi-Zone / Multi-Site

- **N+1:** at least one spare capacity unit able to absorb the load if any single unit within design scope fails.
- **N+2:** adds spare units or tolerates multiple faults, effective only if failure domains are genuinely independent and the control plane is not a single point.
- **Multi-AZ:** distributes instances/network paths across availability zones; check which cloud services are actually AZ-scoped versus regional.
- **Multi-site/multi-region:** targets geographic fault tolerance; must solve data replication, DNS/routing, split-brain, and regional priority at higher cost.

| Criterion | Active–passive | Active–active | Multi-site |
|---|---|---|---|
| Session preservation | Depends on state sync and vendor support | Depends on flow ownership/symmetry, persistence | Typically hard to preserve sessions cross-site |
| Standby capacity | Idle standby capacity | Shared load, must reserve headroom | Regional/site capacity planning |
| Operational complexity | Moderate | Higher for stateful services | High across routing, consistency, and DR |
| Primary fault tolerance | Node/link within one failure domain | Node and distributed load | Full site or large region outage |
| Prominent risks | Split-brain, slow failover | Asymmetric routing, state divergence | Shared dependencies, latency, data/keys |
| Decision trigger | Need stable session state | Platform supports true load sharing | Business requires site-level fault tolerance |

## 6. Reference Enterprise Network HA Architecture

An illustrative logical diagram of functional domains:

~~~mermaid
flowchart TB
    U["Users / branches / VPN"]
    I1["ISP-A"]
    I2["ISP-B"]
    ER1["Edge router A"]
    ER2["Edge router B"]
    FW1["Firewall A"]
    FW2["Firewall B"]
    SW1["Core switch A"]
    SW2["Core switch B"]
    APPS["Application & identity services"]
    OOB["OOB / management network"]
    SIEM["Log & monitoring"]

    U --> I1
    U --> I2
    I1 --> ER1
    I2 --> ER2
    ER1 --> FW1
    ER1 --> FW2
    ER2 --> FW1
    ER2 --> FW2
    FW1 <-->|"Health / config / state, protected links"| FW2
    FW1 --> SW1
    FW1 --> SW2
    FW2 --> SW1
    FW2 --> SW2
    SW1 --> APPS
    SW2 --> APPS
    OOB -.-> FW1
    OOB -.-> FW2
    FW1 -.-> SIEM
    FW2 -.-> SIEM
~~~

This diagram is **logical** and does not claim every port/cabling combination or product supports this exact topology. Implementation designs must confirm physical paths, WAN/LAN routing, IPs/VLANs, HA cabling, MLAG/stacking, and vendor limits.

Questions detailed blueprints must answer:

- Are there two physically independent ISP circuits, or two contracts sharing one conduit into the building?
- Can each firewall reach both upstream and downstream peers? Does one switch failure isolate both firewalls?
- Does the logical gateway use virtual IP/VRRP, cluster-specific virtual MAC, dynamic routing, or load balancers? What happens to ARP/ND tables?
- Does the active session-handling node see **both directions** of traffic after node/route failover?
- Does out-of-band management work when the data plane breaks? Is it independently secured and logged?
- If internal authentication and DNS fail, can new VPN logins and minimal service resolution still occur?
- Do deny rules and mandatory inspections remain active on every backup branch?

## 7. Designing HA for Stateful Firewalls

### 7.1. Which State Types Synchronize?

Never confuse **configuration sync** with **session state sync**:

| State type | Example content | Impact if missing |
|---|---|---|
| Config/policy | ACLs, objects, NAT, zones, cert profiles | New node enforces different rules or lacks access paths |
| Session/connection state | TCP connections, UDP flows, timeouts, session owners | Active sessions drop even though new connections work |
| NAT mappings | Translated addresses/ports and timers | Return packets fail to match prior mappings |
| VPN/IKE/IPsec | Security associations, keys, session parameters per vendor | Tunnels must renegotiate; disruption |
| ARP/ND and routes | Neighbor cache, virtual IP/MAC, FIB | Convergence delays or wrong next-hop forwarding |
| Logs/audit | Events from both nodes and timestamps | Forensic blind spots during failover |

How much state replicates **depends on product, firmware version, and HA mode**. Never write “all sessions survive failover” when a vendor supports partial sync or excludes certain protocols.

### 7.2. Implementation Elements

- Maintain a canonical config source; enforce change control and compare policy hashes/versions across nodes.
- Dedicate HA/heartbeat and state-sync links per vendor guidance, restricting access and protecting synced data.
- Configure health monitors covering interfaces, next hops, upstream/downstream reachability, processes, and critical services—not just chassis power.
- Transition virtual IP/MAC or update routing cleanly so traffic shifts to the new node; check ARP/ND and convergence times.
- Define failback behavior explicitly: manual or automatic with hold-down/preemption policies to prevent flapping.
- Monitor state-sync health: lag, dropped updates, checksum/policy mismatches, CPU/memory, and cluster membership.

### 7.3. Path Symmetry

A stateful firewall needs full flow context to permit packets. When ECMP or parallel branches send outbound packets through node A and return packets through node B, sessions can be dropped.

Valid strategies depending on product:

1. Pin/steer both directions of a flow to the same firewall.
2. Use a cluster architecture with vendor-supported state sharing and test asymmetric scenarios.
3. Adjust routing, source NAT, or load balancing to prevent flow splitting.
4. Test routing failover, NAT, IPsec tunnels, and east–west flows.

**Never disable stateful inspection just to let traffic pass.** Dropped connections after failover indicate broken state sync or routing; solve it in flow design rather than stripping controls.

## 8. Heartbeat, Split-Brain, Quorum, and Fencing

### 8.1. Why Two “Active” Nodes Are Dangerous

If heartbeat links fail while both firewalls stay alive, each node may assume the peer died and claim active traffic duty. **Split-brain** can cause:

- Both gateways advertising the same virtual IP/MAC; constant ARP/ND thrashing.
- Inconsistent NAT/session states; erratic packet loss.
- Divergent policies between nodes; paths bypassing inspection.
- Correlated logs and control events becoming irreconcilable.

Heartbeat loss **does not necessarily mean the peer is dead**. Check vendor-supported mechanisms: redundant heartbeat paths, tie-breakers, node priorities, witness/quorum, or fencing/STONITH where appropriate. Quorum alone does not resolve all network faults; designs must ensure an unprivileged node **stops claiming shared resources**.

### 8.2. Selection and Testing

Some 2-node HA appliances use proprietary split-brain logic and do not support witnesses. Never force a generic cluster pattern onto an unsupported product. Verify vendor guidance for your exact firmware and test at least:

- Loss of one heartbeat link while data paths remain healthy.
- Loss of all heartbeat links while both nodes remain powered.
- Peer stops responding while virtual IP remains active.
- Node rebooting while the peer is already active.
- Link restoration after a split: who keeps the role, which config/state wins?

Set appropriate **hold-down, hysteresis, and failback policies** to avoid rapid role flapping on flaky links. Immediate auto-failback when an old node recovers can inflict unnecessary extra disruption.

## 9. HA for VPN and Remote Access

VPNs typically depend on far more than two tunnel gateways:

| Component | HA requirement | Common failure |
|---|---|---|
| VPN gateway | Redundant endpoints and matching session policy | New endpoint comes up while tunnels fail to renegotiate |
| Identity provider/RADIUS | Multiple reachable endpoints, defined timeouts/fallbacks | Nobody can open new logins when primary auth fails |
| DNS | Redundant resolvers and endpoint update capability | Clients keep connecting to stale gateway IPs |
| Routing and split/full tunnel | App routes advertised properly post-failover | VPN shows connected yet apps are unreachable |
| Certificates/PKI | Governed certs, trust chains, keys, and lifecycles | Backup endpoint lacks certs or has mismatched SANs |
| User/device policy | Equivalent MFA, posture, and authorization | Backup path relaxes identity checks |

For site-to-site IPsec, check IKE/IPsec renegotiation times, outer IP changes, DPD, parallel tunnel support, and route preference. For remote-access VPN, measure **time until users can access applications again**, not merely until the tunnel icon turns green.

Platform-supported BGP/BFD or dynamic routing can speed detection/convergence, though overly aggressive timers trigger flaps. Test load, jitter, packet loss, and client behavior before finalizing timers. In SaaS/ZTNA solutions, map provider failure domains and access behavior if the IdP drops.

## 10. HA for DNS, DHCP, PKI, and Identity

Network security services can grind to a halt even with healthy firewalls if these dependencies fail.

### DNS

- Provision multiple resolvers enforcing identical DNS filtering, forwarders, and zones.
- Test resolution from **multiple source networks**, including guest, VPN, app, and management.
- For authoritative DNS, consider multi-provider, multi-region setups and record-update capability during failover.
- DNS TTL caps cache lifetimes under normal operations, yet never guarantees all clients switch immediately upon TTL expiry; resolver caching, negative caching, and connection reuse still apply.
- With anycast or health-based DNS, verify policy parity, route convergence impact, health assessments, and misrouting risks.

### DHCP

- Split scopes, failover, or DHCP clustering suited to the platform to avoid duplicate IP leases.
- Check lease states, VLAN relay agents, renewal timers, and DNS/NTP options.
- Never consider redundant DHCP servers sufficient if the first-hop relay/router remains a SPOF.

### PKI, AAA, IdP, and Secrets

- Multiple nodes/services for RADIUS/TACACS+, LDAP/IdP, certificate issuance, KMS, or secret managers proportional to criticality.
- Govern private keys, revocation capability, cert expirations, and failover privileges; HA does not mean unrestricted key replication.
- Specify **behavior when identity services fail**: keep valid existing sessions, limit emergency access via controlled break-glass, or halt new authentications; never auto-bypass MFA.
- Maintain controlled emergency admin paths so operators can remediate incidents without fully relying on the broken service.

## 11. HA for IDS/IPS, WAF, and Inspection Layers

An **inline IPS** sits on the traffic path; its failure can simultaneously break availability and alter protection. An **out-of-band IDS** stays off the data path yet can lose visibility.

### 11.1. Fail-Open and Fail-Closed

| Failure policy | Behavior when inspection fails | Benefit | Risk to accept |
|---|---|---|---|
| Fail-closed | Block flows when required inspection is unavailable | Preserves inspection/segmentation invariants | Can disrupt applications |
| Fail-open / bypass | Forward traffic despite lost inspection | Reduces service outage risk | Uninspected traffic passes, raising intrusion risk |
| Fail over to spare inspection node | Maintain inspection via alternate node | Balances security and service continuity | Complexity in capacity, sessions, routing, and sync |

No single option fits everywhere. Sensitive data flows or mandatory perimeter inspections may demand fail-closed; certain industrial environments prioritize continuity differently. Decisions must be **approved via risk analysis**, paired with explicit alerts when inspection drops and compensating controls. Never flip on bypass just to “hit SLOs” without revising the architecture decision.

### 11.2. Items to Verify

- Hardware bypass, heartbeats, and recovery mechanisms of inline appliances per exact vendor specs.
- IPS/WAF policy parity: matching rule versions, allowlists, certificates, signature feeds, and approved exceptions.
- Throughput under peak load with TLS inspection enabled, elevated logging, or degraded to a single node.
- IDS traffic mirroring/TAP/SPAN: a broken switch mirror or oversubscribed SPAN creates **detection blind spots** even while apps stay healthy.
- Signature update status, staged rollout procedures, and rule rollback on false positives.

## 12. HA for Wi-Fi and Network Segmentation

Enterprise wireless networks may boast dozens of APs while still depending on controllers, RADIUS, DHCP, and DNS.

- Overlap AP coverage appropriately so losing one AP leaves no critical dead zones.
- Establish controller or cloud-management redundancy per product features; verify whether APs keep forwarding traffic during temporary controller loss.
- Test roaming, 802.1X/RADIUS, VLAN assignment, and guest access policies during failover.
- With active–standby controllers, check AP rejoin times, client reconnects, and roaming stability.
- Verify ACLs/segmentation on backup paths so guest traffic never spills into corporate networks.
- At sites with dual switches, APs may still terminate on a single uplink or PoE switch; account for power, cabling, and LAN failure domains.

Note: a Wi-Fi control-plane disruption does not always immediately interrupt the data plane. Behavior depends on product, forwarding mode, and current client state.

## 13. HA in Cloud and Hybrid Architectures

Cloud platforms offer many managed services, yet **do not automatically confer HA to application architectures or security chains**. Determine the exact scope and limits of each service: zone-level, regional, global, or endpoint-specific.

| Component | Example HA decisions to verify |
|---|---|
| Virtual firewall/NVA | Multi-AZ instances, route propagation, and ability to preserve traffic symmetry |
| Cloud load balancer | End-to-end health checks, zone coverage, target draining, and TLS/WAF policies |
| NAT/egress | Per-AZ endpoints/NAT gateways or provider-supported topologies; avoid routing all AZs through one egress SPOF |
| Private connectivity | Direct Connect/ExpressRoute or equivalent with independent paths/locations, backup VPN |
| DNS and service discovery | Redundant resolvers/zones, endpoint health, and cache behavior |
| IAM/KMS/secrets | Regional availability, backup access rights, and key-replication bounds |
| Logging and SIEM | Multiple ingest paths, bounded buffers, log-loss detection |
| Region failover | Routing/DNS, data, certificates, policy parity, egress IPs, and data-residency zones |

In multi-region setups, **data residency**, encryption keys, routing, latency, and replication costs can drive the design. Active–active across two regions demands consistent application and data handling; firewall HA alone cannot resolve distributed data conflicts.

**Hybrid VPN/SD-WAN** must test site, ISP, or private-link outages: do routes shift properly, are there loops, do tunnels traverse unapproved zones, do DNS/IdP remain reachable over backup paths, and is visibility preserved?

## 14. Capacity Planning and the N+1 Model

Redundancy only helps when surviving resources have **enough capacity to serve** after a failure. A firewall pair running at 75% per node normally will overload when a single node absorbs all traffic, even though both nodes were healthy before the fault.

Hypothetical example:

~~~text
Measured peak traffic: 6 Gbps
Required post-failure headroom on 1 node: 25% of load
Minimum usable throughput for surviving node = 6 / (1 − 0.25) = 8 Gbps
~~~

This models raw throughput only. You must also check:

- **Concurrent connections**, new connections/second, session setup rate.
- VPN tunnel counts, IPsec throughput, cryptographic CPU load.
- TLS inspection, IPS signatures, logging/telemetry, and concurrent security features.
- Packet sizes, packets/sec, traffic bursts, east–west, and asymmetric traffic.
- NICs, uplinks, switch fabrics, backplanes, and service quotas.
- Warm-up/cold-start times for new nodes or cloud instances.

Vendor datasheet throughput figures are often measured under conditions unlike real traffic. Designs must use **effective capacity** with all required security features enabled, drawn from appropriate benchmarks and tested under realistic load profiles.

### Spare Capacity and Fault Targets

With N active nodes balanced evenly, ensure after losing one node:

~~~text
Total usable capacity of (N − 1) nodes
    >= projected peak load + agreed headroom
~~~

This assumes equal node capacity and redistributable load. Adjust for actual bottlenecks, zone loss, session affinity, routing convergence, and failover retry storms. N+1 by **node count** does not guarantee N+1 by **throughput**.

## 15. Health Checks and Failure Detection

Good health checks reflect the actual function to keep alive, combining **liveness**, **readiness**, and end-to-end observation:

| Check layer | Example | Limitation |
|---|---|---|
| Liveness | Node powered on, process running | May still fail to forward traffic |
| Interface/link | NIC/uplink up, physical link state | Far upstream may still be broken |
| Reachability | Next-hop ping, BFD/routing session | Does not confirm applications or DNS work |
| Data plane | Test app connection through firewall/proxy | Must rate-limit and control to avoid check-induced load |
| Security correctness | Valid flows allowed, forbidden flows blocked | Requires both positive and negative checks |
| User experience | DNS/VPN/login/transactions from multiple zones | Depends on downstream systems; must isolate root cause |

**False positives** trigger failover when systems are healthy; **false negatives** keep traffic hitting dead nodes. Tune retry counts, timeouts, hysteresis, and alert priorities using measured data rather than blind defaults.

Never rely on one single health-check endpoint to represent all routes, zones, or services. Avoid letting monitoring tools and monitored targets share the same power feed or control network.

## 16. Calculating Dependency Chains and Shared-Fault Risk

A service path chains multiple components in **series**: DNS, IdP, VPN, firewall, routing, application. If one link fails with no alternate path, end-to-end service fails.

Assuming independence over the same window, this illustrates the effect:

~~~text
Availability_path ≈ A_DNS × A_VPN × A_Firewall × A_App
~~~

If four serial components each have 99.9% availability, overall path estimate:

~~~text
0.999 ^ 4 ≈ 0.996006 ≈ 99.60%
~~~

This illustration holds only under strict independence and matching availability definitions; real-world correlated outages and partial degradation make modeling more complex.

For two **independently redundant** components where either alone suffices, the idealized estimate is:

~~~text
Availability_parallel ≈ 1 − (1 − A1) × (1 − A2)
~~~

Never multiply/sum these formulas to claim SLO compliance if both nodes share power, software bugs, or one heartbeat network. **Common-cause failures** sharply erode redundancy gains.

## 17. Role Switching, Routing Convergence, and Session Continuity

A typical failover sequence:

~~~text
Fault occurs
    ↓
Failure meets failover criteria
    ↓
Select valid takeover node/path
    ↓
Shift addresses/routes/tunnels or redistribute flows
    ↓
Initialize or recover required state
    ↓
Verify end-to-end policies and applications
    ↓
Confirm service restored, alert and audit
~~~

**Observed outage duration** can include detection + election + routing/ARP/ND convergence + tunnel/session re-establishment + application retries. Steps may overlap; additive breakdowns only identify contributing phases.

During design and acceptance, distinguish:

- **Cold sessions:** users opening new connections post-failover.
- **Warm/existing sessions:** do active TCP, UDP, TLS, and VPN sessions survive failover?
- **Long-lived flows:** voice calls, transactions, file transfers, streaming, or replication.
- **Stateful NAT:** are translated addresses/ports preserved or cleanly remapped?
- **Route symmetry:** do both requests and responses hit the state-holding node?
- **Stability:** once the failed node recovers, do failback or flapping occur?

Test suites that merely ping a gateway miss dropped TCP sessions, broken NAT, severed VPNs, and security policy drift.

## 18. HA Monitoring and Incident Governance

HA is not just physical architecture; it requires **operational evidence**.

Metrics to track:

- Cluster roles, peer states, interface health, heartbeat/state-sync links.
- Failover/failback counts, causes, detection times, and recovery times.
- Success rates for applications, DNS, VPN, and Wi-Fi post-failover.
- Throughput, CPU/memory, session tables, connection rates, and tunnel counts on surviving nodes.
- Policy/config/cert/signature mismatches across nodes.
- Loss/latency/jitter, packet drops, routing changes, and ISP/cloud service health.
- Log drop rates, log queues, SIEM lag, IDS/IPS/WAF alerts.
- Split-brain events, flapping, fail-open/bypass states, and control-plane modifications.

Observe from **at least two appropriate vantage points**: device health and end-to-end synthetic probes from user/application zones. Alerts must distinguish “successfully failed over” from “lost redundancy”: with one node left, service still runs yet risk has spiked and redundancy must be restored.

Standardize time (NTP), store config revisions, preserve pre/post-failover records, and prevent logs from failing simultaneously with the broken appliance.

## 19. Maintenance and Upgrades Without Outages

An HA cluster can still suffer a full outage from out-of-order maintenance. Recommended sequence, subject to vendor features:

1. Verify cluster health, config sync, state-sync, and adequate headroom for one node to carry traffic.
2. Back up configs, firmware/images, and confirm vendor-supported rollback steps.
3. Check the compatibility matrix: allowed temporary version skew, schema migrations, bootloaders, certificates, IPS signatures.
4. Drain or place the first node into maintenance mode per approved runbook; watch end-to-end services.
5. Upgrade the first node, verify health, policies, and traffic; never upgrade both nodes simultaneously if continuous HA is required.
6. Switch roles if the procedure dictates; upgrade the second node; confirm sessions and restored redundancy.
7. Run post-deployment checks: allow/deny tests, DNS/VPN/inspection, logging, performance, and alerts.
8. Close the change once criteria pass and monitor through the defined observation window.

**Rolling upgrades apply only if the platform genuinely supports mixed temporary versions.** Incompatible schema upgrades may require maintenance windows and explicit DR plans. Never force failovers by yanking cables or pulling power before confirming operational safety and test scope.

## 20. HA and Security Invariant Test Matrix

Build tests using **approved failure injection** or lab/staging simulation before production rollout. Every scenario must measure **continuity** and **security policy**.

| Scenario | Availability expectation | Security expectation | Evidence |
|---|---|---|---|
| Active firewall node lost | Standby serves within RTO | ACL/NAT/inspection unchanged | HA events, flow tests, rule hits, logs |
| One upstream ISP lost | Routes shift to valid path | No firewall bypass or exposed admin on Internet | BGP/route history, appropriate traceroutes, allow/deny |
| One core switch lost | Flows use remaining path | VLAN/zone segmentation intact | Interface/MLAG logs, app and deny tests |
| Heartbeat link lost | Cluster handles safely per vendor | No split-brain or dual VIP ownership | Peer/role events, ARP/ND, routes, policies |
| Primary IdP/RADIUS lost | Existing flows follow policy; auth fails over if designed | No auto-MFA bypass or overly broad grants | Authentication logs, session tests |
| Primary DNS resolver lost | Queries shift to backup resolver | DNS filtering and logging preserved | DNS query results, policy logs |
| Inline IPS node lost | Shifts inspection cleanly or follows risk decision | No unapproved policy bypass | IPS status, path probes, detection evidence |
| Log collector lost | Network services protected per design | Telemetry-loss alerts and buffering active | SIEM ingest gaps, queue metrics |
| Node returns post-outage | Stable, no flapping | No revert to stale policy, no split-brain | Role history, config diffs, app checks |
| Cloud AZ/NVA lost | Paths operate per AZ design | Equivalent security groups, routes, WAF/inspection | Cloud health, flow logs, multi-AZ tests |

### 20.1. Positive and Negative Test Suite

Example checks from authorized sources:

| Flow | Expected pre-fault | Expected post-failover |
|---|---|---|
| App client → App HTTPS | ALLOW | ALLOW, recovery within RTO |
| MFA VPN user → app | ALLOW | ALLOW after re-establishment if needed |
| Guest VLAN → management subnet | DENY | DENY |
| Internet → firewall admin UI | DENY | DENY |
| App → backup DNS resolver | ALLOW | ALLOW with proper filtering |
| Sensitive-zone host → non-allowlisted egress | DENY | DENY |

If permitted flows work while forbidden flows suddenly connect, the test **fails the security invariant** even if connectivity SLOs passed.

### 20.2. Acceptance Criteria

- Actual recovery meets RTO/SLO targets under agreed measurement methods.
- Session loss, packet loss, and re-authentication times stay within user-acceptable limits.
- No unauthorized flows open; no mandatory inspection drops outside approved incident modes.
- Logs, alerts, timelines, and failover triggers remain traceable.
- Surviving node resources stay within designed capacity limits.
- Once repaired, full redundancy, policies, and versions return to parity.
- Scenarios with ambiguous evidence must be marked **INCONCLUSIVE** instead of PASS.

## 21. Sample Architecture Decision Problem

### Hypothetical Context

An enterprise has 500 employees accessing internal apps via VPN and the Internet. The network includes edge firewalls, dual ISPs, internal DNS, an IdP, a SIEM, and centrally managed Wi-Fi. Requirements defined for this example:

- Losing one firewall node must not halt app access for over 60 seconds; this is a **test target**, not a guaranteed figure.
- Paths to finance and management VLANs must always traverse mandatory control policies.
- No firewall management UI may be directly reachable from the Internet.
- Config data and change logs need tested backup and restore plans.
- Losing one ISP must not drop all VPN access; client reconnection time is measured separately.

### Option A — Single Large Firewall and One ISP

Simple and low-cost, but rife with SPOFs. Fails single-node or single-ISP fault tolerance; fits only environments tolerating major downtime.

### Option B — Active–Passive Firewall Pair and Dual ISPs

Better suited for stateful security gateways when the vendor supports HA, state sync, and independent uplinks/downlinks. Must verify route symmetry, convergence, VPN re-establishment, licensing, and single-node capacity. Does not automatically survive full-site loss.

### Option C — Dual-Site Active–Active

Offers greater fault tolerance and multi-source serving, yet demands complex WAN, DNS/GSLB, identity, data, session-steering, and policy-parity designs. If current goals only require single-node/link resilience at one facility, this may exceed needs and heighten operational risk.

**Illustrative choice:** Option B with independent ISP circuits and switches, manual/automatic failover per vendor capabilities, redundant VPN and DNS, backups/OOB, and scheduled drills. This illustrates a choice within hypothetical context and does not replace real-world site surveys. If full-site resilience is needed, evaluate Option C or dedicated DR.

## 22. Documenting Decisions with an Architecture Decision Record

An **ADR** clarifies why an architecture was chosen and which trade-offs must be guarded as systems evolve.

~~~markdown
# ADR-NET-HA-005: HA for Edge Firewalls and VPN Access

Status: Proposed (pending approval)

Context:
- Internet/VPN access is business-critical.
- A single firewall or ISP failure must not cause extended outages.
- Management/segmentation policies must hold across backup paths.

Requirements:
- RTO for critical app flows: max 60 seconds (target).
- Admin access permitted only via VPN/bastion.
- Must test routing, NAT, sessions, DNS, and IdP during failover.

Options:
A. Single firewall/ISP
B. Active-passive firewalls + dual ISPs/switches
C. Multi-site active-active

Proposed Decision:
- B, with config/state sync and end-to-end health checks
  per selected product capabilities.
- Guest→management and Internet→admin flows remain DENY.

Consequences:
- Added cost for hardware, power, circuits, and monitoring.
- Single node must handle full throughput during peer failure.
- VPN/TCP sessions may reconnect; measure prior to sign-off.

Verification:
- Lab failover measuring RTO and surviving session ratio.
- Test both ALLOW and DENY flows in both states.
- Check split-brain, upgrade paths, and recovery capability.

Owner: Network & Security Architecture
Review date: per organizational change cadence
~~~

ADRs require **status, owner, test evidence, residual risks, and review triggers**. Never mark “Accepted” without architecture and operations sign-off.

## 23. Common Design Mistakes

| Mistake | Why it is risky | How to avoid |
|---|---|---|
| Buying two boxes and calling it HA | May share switches, power, ISPs, or flawed configs | Analyze failure domains and test single-node loss |
| Checking only ping and cluster status | Data plane, VPN, DNS, or apps may be broken | Measure end-to-end synthetic transactions and security invariants |
| Assuming VRRP syncs sessions | VRRP mainly provides virtual gateway failover | Evaluate product state/NAT/session sync |
| Active–active firewalls with asymmetric routing | Return packets hit a node lacking session state | Flow pinning or supported clustering, tested bidirectionally |
| Upgrading both nodes simultaneously | Loses backup path; simultaneous bug outage | Staged rollout and compatibility checks |
| Fail-open IPS without a risk decision | Keeps traffic flowing yet drops mandatory inspection | Approved failure policy, alerts, and compensating controls |
| Redundant gateways with SPOF IdP/DNS | VPN or apps still become unusable | Map dependencies across the full service journey |
| No capacity headroom | Surviving node saturates immediately on failover | Size capacity for N−1 at peak load |
| Overly sensitive auto-failback | Flapping causes repeated disruptions | Hold-down/hysteresis and explicit failback policy |
| Skipping IPv6 or backup WAN tests | Secondary paths may bypass ACLs | Test matrix covering every source and path |
| Testing only ALLOW conditions | Unauthorized flows can open after failover | Test DENY rules and verify policy parity |
| Placing monitoring inside the failure domain | Evidence disappears along with the outage | Out-of-band monitoring and log buffering |

## 24. Design and Operations Checklist

### Before Architecture Approval

- [ ] Identified critical services, applicable SLIs/SLOs, RTO, and RPO.
- [ ] Mapped data paths, management paths, and all security dependencies.
- [ ] Analyzed SPOFs, common-cause failures, and required failure domains.
- [ ] Chosen A/P, A/A, N+1, or multi-site with documented trade-offs.
- [ ] Verified HA/state-sync/session support for the exact product version.
- [ ] Ensured capacity survives node/ISP/AZ loss within design scope.
- [ ] Documented heartbeat loss, split-brain, failback, and fencing handling.
- [ ] Locked down security invariants across primary and backup paths.
- [ ] Defined fail-open/fail-closed behavior for inspection appliances.
- [ ] Prepared runbooks, backups, OOB access, owners, and escalation timelines.

### During Deployment and Testing

- [ ] Verified TCP/UDP flows, stateful NAT, VPN, and bidirectional paths.
- [ ] Measured DNS, IdP, Wi-Fi, logging, and controller dependencies.
- [ ] Tested failure points per matrix within authorized scope and approval.
- [ ] Verified both permitted connections and denied connections.
- [ ] Measured time-to-detect, failover time, recovery time, and session impact.
- [ ] Confirmed capacity/headroom, logs/alerts, policy parity, and certificates.
- [ ] Recorded PASS/FAIL/INCONCLUSIVE with evidence, issue owners, and retests.

### In Operations

- [ ] Monitored node/cluster roles and redundancy-loss alerts.
- [ ] Scheduled phased updates for firmware, certificates, and IPS signatures.
- [ ] Audited ACL exceptions, rule drift, and cloud/ISP changes.
- [ ] Re-tested failovers on schedule or after major changes.
- [ ] Updated ADRs and runbooks for new assumptions and past incidents.

## 25. Scenarios and Self-Check Questions

**Scenario 1 — Redundant firewalls, total connectivity loss:** two firewalls share one core switch. When the switch fails, both firewalls stay up yet applications are unreachable. Identify the missed failure domain and how to adjust topology.

**Scenario 2 — VPN shows reconnected, apps fail to open:** ISP fails over, tunnels come up, yet internal DNS fails to resolve. Which SLIs should be measured and what dependency belongs in the runbook?

**Scenario 3 — Active–active and dropped sessions:** outbound flows cross firewall A, return paths cross firewall B. The nodes lack proper state sharing. Why do connections drop and how should flow steering change?

**Scenario 4 — IPS passes traffic during failure:** an inline IPS auto-bypasses; apps stay up while malware inspection vanishes. What criteria and approvals must govern fail-open/fail-closed choices?

**Scenario 5 — Dual-zone redundancy with one bad rule:** an IaC config deploys ACLs across both zones, accidentally permitting the guest VLAN into the management subnet. Why didn't multi-AZ stop this fault? What change controls and negative tests are required?

Additional review questions:

1. Why can't VPN RTO be measured purely by “gateway up” status?
2. Why don't two 99.9% nodes automatically yield a 99.9999% system?
3. Distinguish firewall configuration synchronization from session synchronization.
4. Why doesn't a low DNS TTL guarantee immediate application failover?
5. If a system meets SLOs yet drops traffic-inspection logs during failover, how must the test result be recorded?
6. When should you pick active–passive over active–active for stateful security gateways?
7. How do you prove a backup path still blocks out-of-policy traffic?
8. What changes can break HA effectiveness even without modifying the topology?

**Takeaway:** designing high availability for network security means designing **service continuity within defined security boundaries**. Redundancy is only one piece; you must control common-cause faults, bidirectional paths, state sync, N−1 capacity, DNS/VPN/IdP dependencies, inspection behavior, failure detection, and tested failover procedures. A design passes acceptance when **valid flows recover on target, forbidden flows stay blocked, and operations has the visibility to explain incidents**.
