# High Availability Firewall: design, failover, and security verification

## 1. What is a High Availability Firewall?

A **High Availability (HA) firewall** is a deployment and operational model using two or more firewalls to **maintain network service continuity when one component fails**. HA typically combines redundant hardware/instances, fault detection, role or path failover, configuration synchronization, and—in many architectures—**session/state synchronization**.

For example, an enterprise runs a production payment application behind a firewall. If it relies on a single firewall and that unit loses power, Internet-to-application connectivity can go down completely. With a properly engineered HA cluster, a peer firewall takes over traffic forwarding and policy enforcement, minimizing downtime.

In the **SECURITY_NETWORK_SECURITY** module, HA firewalls intersect multiple defensive layers: network segmentation, firewall policies, VPNs, IDS/IPS, connection authentication, intrusion monitoring, DNS, cloud environments, and secure network architecture. A sound design must preserve **exact ALLOW/DENY verdicts and trust boundaries** after failover—not merely keep packets moving through some device.

An HA cluster **does not automatically** protect against shared misconfigurations, overly broad allow rules, leaked admin keys, full data center outages, application-layer attacks, or shared upstream outages.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **active/passive** and **active/active** HA from link redundancy and load balancing.
2. Explain the roles of heartbeats, health checks, leader election, configuration sync, and session sync.
3. Predict failover impacts on TCP, NAT, VPNs, routing, and security policies.
4. Identify **split-brain**, shared single points of failure, and asymmetric routing risks.
5. Design HA topologies across zones, ISPs, LANs, cloud, and service requirements.
6. Build an HA test matrix and safe operational procedures.

## 2. Distinguishing HA, redundancy, load balancing, and DR

| Concept | Primary objective | Example | Limitations |
|---|---|---|---|
| **High Availability** | Maintain service when a component fails | Two firewalls clustered with failover | Does not prevent all outages or guarantee zero interruption |
| **Redundancy** | Spare components/paths exist | Dual power feeds, dual switches, dual WAN links | Having spares does not ensure fast or clean cutover |
| **Load balancing** | Distribute traffic across multiple nodes | Balancer spreading flows across firewalls | Does not automatically preserve consistent state, policy, or return paths |
| **Fault tolerance** | Continue operating seamlessly through bounded faults | Multi-layer cluster preserving active sessions | Fault tolerance depends on architecture and sync limits |
| **Disaster Recovery (DR)** | Recover after large-scale outages | Failing services over to another site/region | Typically carries longer RTO/RPO than intra-site HA |
| **Business Continuity** | Sustain critical business processes | People, operations, network, app, and data plans | Broader than firewalls or a single infrastructure layer |

HA can improve **availability**, yet must be measured by end-to-end outcomes: users calling APIs successfully, VPNs reconnecting within targets, transactions recording cleanly, and access policies remaining unrelaxed.

### 2.1. What do RTO and RPO mean for firewalls?

- **Recovery Time Objective (RTO):** maximum acceptable service interruption duration. For firewalls, distinguish **appliance failover time** from **application recovery time**; the two can differ widely.
- **Recovery Point Objective (RPO):** acceptable loss of state/data. For data services this usually concerns app/DB data; for firewalls it analogously applies to **session state**, NAT mappings, counters, or unsynced config changes—though firewall HA is never a substitute for application backups.
- **SLO/SLI:** service targets and observed metrics such as request success rate, percentage of sessions dropped on failover, or user-visible outage duration.

Example internal target: "When one firewall node fails, at least 99% of test HTTPS requests succeed within the measurement window; admin connections from unauthorized networks remain denied." Numbers here are **illustrative**; real thresholds come from business requirements and live testing.

## 3. Two common models: Active/Passive and Active/Active

### 3.1. Active/Passive (A/P)

In a typical A/P design, the **active node** forwards traffic for assigned paths/zones, while the **passive/standby node** stands ready to take over upon fault detection or planned administrative switchover.

~~~mermaid
flowchart TB
    I["Internet / WAN"] --> U["Upstream switches / routers"]
    U --> A["FW-A: ACTIVE"]
    U -. "Standby path" .-> B["FW-B: PASSIVE"]
    A <-->|"Heartbeat + config + state (per design)"| B
    A --> D["DMZ / Application / LAN"]
    B -. "Takes over on failover" .-> D
~~~

**Advantages:** simpler to reason about; one unit handles normal sessions, lowering multi-node state skew and simplifying traffic analysis.

**Limitations:** standby capacity sits idle during normal operation; post-failover load must fit within **the surviving node's real capacity**. On some platforms, the passive unit still handles monitoring, sync checks, or limited control traffic.

### 3.2. Active/Active (A/A)

In A/A, multiple nodes **simultaneously process traffic**, e.g., partitioned by virtual firewall, policy domain, flow owner, or vendor-specific orchestration. Not every firewall pair supports A/A, and load-sharing mechanics vary sharply across products.

~~~mermaid
flowchart TB
    I["WAN / LAN traffic"] --> L["Routing / load distribution"]
    L --> A["FW-A: handles a subset of sessions"]
    L --> B["FW-B: handles a subset of sessions"]
    A <-->|"State/ownership sync if supported"| B
    A --> S["Protected services"]
    B --> S
~~~

**Advantages:** utilizes multiple nodes, distributes load, and scales on platforms engineered for it.

**Challenges:** you must understand **session ownership**, symmetric routing, NAT/security state sync, load balancing, and load spikes on surviving nodes after losing a member. Two nodes "running" never proves every flow is protected or balanced properly.

### 3.3. Comparison table

| Criterion | Active/Passive | Active/Active |
|---|---|---|
| Everyday forwarding node | Usually one active per service group | Two or more nodes forward traffic subsets |
| Failover mechanics | Standby assumes resources/paths | Redistributes sessions/routes and may transfer ownership |
| State synchronization | Usually needed to keep sessions, with limits | More complex depending on ownership and clustering |
| Spare capacity | Standby must handle full active load on failure | Remaining capacity must absorb full load post-loss |
| Operations | Usually simpler | Requires tight control of asymmetry, routing, and balancing |
| When to consider | Clear availability targets, unified policy layout | Product truly supports it and justified multi-zone/load need |

**Do not confuse A/A with HA having two ISPs.** Two uplinks can both be active while only one firewall is active; conversely, two active firewalls may share one router or ISP, causing an outage if that upstream fails.

## 4. Technical building blocks of an HA cluster

### 4.1. Heartbeat and health detection

Nodes need a way to tell whether their peer is healthy. **Heartbeat** carries liveness signals between cluster members; **health monitoring** can also inspect interfaces, gateways, processes, routes, dataplanes, power supplies, or remote probes.

| Signal | What it detects | What it does not prove alone |
|---|---|---|
| Inter-node heartbeat | Reachability between cluster peers | That the Internet actually reaches the app |
| Interface link status | Physical link UP/DOWN | That upstream paths beyond the link work |
| Gateway/route tracking | Reachability of next hop or critical prefix | That a specific application works |
| Dataplane/process health | Packet-processing daemons respond | That every policy or IPS engine is right |
| Synthetic transaction | Connection/HTTP probe to test target | That paths outside the probe are healthy |

An **UP link** can still fail to pass traffic due to routing, ACL, MTU, or upstream bugs. Conversely, triggering failover solely on one external probe can cause **flapping** if the target drops replies transiently.

### 4.2. Election, roles, and priority

A cluster needs rules to pick active ownership at boot, maintenance, and failure. Some use **priority/preemption**, others use **quorum** or proprietary coordinators.

- **Preemption** lets a higher-priority node reclaim the active role after recovery, if enabled.
- **Non-preempt** avoids an extra switchover disruption when the repaired unit returns.
- **Hold-down timers / dampening** curb rapid back-and-forth failovers.

"Always enable preempt" is not universally right: weigh session disruption risks, link stability, and maintenance practices.

### 4.3. Configuration synchronization

Clusters must synchronize applicable settings such as **firewall rules, objects, NAT, routing/zone mappings, VPN settings, and security profiles**, within product limits. Per-node values such as management IPs, serial numbers, interface IDs, or priorities may differ intentionally.

**Successful config sync does not guarantee safety:** if a production rule is mistakenly widened and auto-synced, both active and standby enforce the mistake. HA must pair with **change management, policy reviews, RBAC, config backups, and testing**.

### 4.4. Session/state synchronization

Stateful firewalls track session state to validate return packets. To preserve sessions across failover, the standby node may need:

- Connection table, source–destination IPs/ports, protocol, timeouts.
- NAT/PAT translations and public IP/port bindings.
- Session ownership and TCP sequence/window metadata (product dependent).
- Certain VPN, content inspection, authentication, or IPsec Security Association states **if supported by the appliance**.

**This never guarantees every session survives intact.** Stateful failover reduces reconnects, yet TCP/UDP, NAT, TLS decryption, proxies, IPS, SIP/ALG, VPNs, clientless SSL VPNs, and stateful apps vary widely in survivability. Check exact product version docs and **measure empirically**.

### 4.5. Management plane

Management paths inspect cluster status, push configs, ship logs, patch software, and recover devices. Separate **admin permissions**, management networks, and admin accounts from regular data-plane paths. Any central orchestrator is itself a **trust boundary** requiring hardening and monitoring.

## 5. HA links: heartbeats, sync, and split-brain risk

### 5.1. Never depend on a single HA path

Designs may use **dedicated heartbeat links** and **dedicated state/config sync links**, or multiplexed HA links depending on platform. The goal is reliable, properly sized peer communication so one routine link glitch never tricks both nodes into thinking the other died.

Design checks:

- Direct connections or dedicated HA switches per vendor guidance.
- Redundant HA links where supported; avoid two cables sharing an unrecognized single point of failure.
- Protect HA sync traffic (isolated VLAN/subnet, ACLs, authentication/encryption if supported), since state and config data are sensitive.
- Monitor packet loss, latency, session-sync backlogs, and link status.
- Size bandwidth for peak daily session rates plus extra sync features.

### 5.2. What is split-brain?

**Split-brain** occurs when multiple nodes **simultaneously believe they own the active role for the same resource**, typically when peer communication fails while other links remain up.

~~~text
Normal state:
  FW-A: ACTIVE     <--- heartbeat --->     FW-B: STANDBY
                     sync state/config

HA link loss (e.g., single link fault):
  FW-A: ACTIVE     -X- heartbeat -X-      FW-B: cannot see FW-A
                                               |
                             If election/fencing fails:
                             FW-B also becomes ACTIVE

Potential consequences:
  Duplicate VIP/VMAC ownership, ARP/MAC flapping, inconsistent routing,
  dropped sessions, diverging policy/state, and misrouted traffic.
~~~

**Prevention:** use product-appropriate **quorum/witness/fencing/peer isolation**, multi-path detection, and verified election logic. In two-node clusters, some platforms define deterministic tie-breaking when heartbeats drop. Never assume every platform uses "majority vote" or supports an external witness.

**Operational hazard:** never yank HA links on a live production firewall just to test "split-brain" without an approved procedure, scope, recovery plan, and change window.

## 6. How failover actually happens

Illustrative A/P sequence:

~~~mermaid
sequenceDiagram
    participant A as FW-A Active
    participant B as FW-B Standby
    participant R as Routers/Switches
    participant C as Client
    A->>B: Heartbeat + state/config sync
    C->>A: Normal application connections
    A--xB: Heartbeats stop due to A failure
    B->>B: Run health/election checks
    B->>R: Assume active role and update paths
    Note over B,R: GARP/ND, route updates, VIP/VMAC, or other mechanism
    C->>B: Next packets/sessions (once routing converges)
    B->>B: Match synced state or establish new session
~~~

For failover to succeed, **every** stage must work:

1. **Fault detection** within target time.
2. **Clean takeover selection** without simultaneous duplicate actives.
3. **Traffic redirection:** VIP, ARP/ND, MAC, or routing convergence.
4. **Consistent policy enforcement:** zones, rules, NAT, threat profiles, and logging without accidental openings.
5. **State recovery or clean re-establishment** per protocol traits.
6. **Client/app recovery:** retransmissions, reconnects, retries/idempotency where needed.

Even if role election takes only seconds, slow routing convergence or VPN re-authentication can prolong user-facing outage far beyond the role-switch timestamp.

### 6.1. Distinguishing failure types

| Failure | What might the active node observe? | Conditions for HA to protect |
|---|---|---|
| Power loss or active crash | Heartbeat/processes vanish | Healthy standby, accurate detection, clear path to standby |
| Active loses one uplink | Interface down; heartbeat may stay UP | Uplink/route tracking and alternate WAN path |
| Upstream ISP fails beyond gateway | Interface stays UP; remote probes fail | Alternate ISP/route; accurate health probes |
| Shared switch for both firewalls fails | Both lose forwarding paths | Redundant switches/links eliminating shared SPOFs |
| HA/sync link fails while dataplane lives | Peers lose sight of each other | Election/quorum/fencing preventing split-brain |
| Bad policy synced to both nodes | Both enforce wrong ALLOW/DENY | HA cannot save this; requires rollback and policy review |
| Unsyncable IPS/TLS proxy sessions | Datapath recovers yet specific sessions reset | Client reconnects and supportive app/protocol design |
| Whole site/region outage | Entire local cluster impacted | Requires separate DR or multi-site/multi-region design |

## 7. Routing, NAT, and IP addressing during failover

### 7.1. Layer 2: floating IPs, virtual MACs, and ARP/ND

Some A/P clusters use **virtual IPs (VIPs)** or **virtual MACs (VMACs)** so the active unit owns gateway/service addresses. After failover, the new active unit sends **gratuitous ARP (GARP)** on IPv4, **Neighbor Advertisement** on IPv6, or equivalent updates to refresh neighbor tables.

Checkpoints:

- Both nodes connect to the **exact same VLANs/zones**, with trunk ports permitting all required VLANs.
- Upstream switches/hosts accept MAC moves and refresh ARP/ND promptly.
- Anti-spoofing MAC/ARP guards do not block legitimate HA frames—without disabling LAN protections broadly.
- MTU, VLAN tagging, and redundant paths match on both nodes.
- Have a fallback if GARP/ND is ignored, stale neighbor entries linger, or upstream rejects virtual MACs.

**VRRP** provides L3 default-gateway redundancy via virtual IPs; it can be part of a design, yet **VRRP alone does not sync firewall sessions, NAT, or policies**. Never call two VRRP routers "stateful firewall HA" without those capabilities.

### 7.2. Layer 3: dynamic routing and route convergence

Where designs avoid floating VIPs on one VLAN, clusters or independent firewalls advertise prefixes via **BGP/OSPF** or use tracked static routes, ECMP, or load balancers.

- **Routing convergence:** time for routers/senders to update paths after a fault.
- **Route advertisement/withdrawal:** a crippled node must stop advertising healthy routes.
- **BFD:** accelerates failure detection in suitable routing designs, balancing timer aggressiveness against CPU/stability.
- **ECMP and hashing:** ensure bidirectional packets of a session hit the stateful owner or share state cleanly.
- **VRF/zone/routing domain:** rules may evaluate differently if failover moves traffic onto another interface or zone.

L3 HA must be verified in **both forward and return directions**. If outbound packets cross FW-A and replies return via FW-B lacking state, a stateful firewall may drop legitimate packets. Some platforms offer limited asymmetry handling; never assume it is enabled by default or as safe as symmetric design.

### 7.3. NAT/PAT and public egress IPs

NAT rewrites internal addresses to public IPs and ports. If **public egress IPs change** after failover, external TCP sessions typically break and apps must reconnect. Even with the same egress IP, missing **NAT mapping sync** can reset sessions.

Example:

~~~text
Before failover:
  Client 10.20.0.10:50500  -> FW-A NAT 198.51.100.10:40001
                            -> Internet service 203.0.113.20:443

Desired post-failover:
  FW-B assumes the exact egress IP, path, and mapping
  to continue the session (if state/protocol is supported).

If FW-B uses 198.51.100.11 or a different port mapping:
  Old connections typically cannot continue seamlessly;
  clients must open new connections per app capability.
~~~

Addresses `198.51.100.0/24` and `203.0.113.0/24` are TEST-NET documentation ranges, not real production endpoints.

## 8. VPN, IDS/IPS, TLS, and security services under HA

Modern firewalls do more than filter IPs/ports—they act as **VPN gateways, IPS engines, TLS inspection proxies, DNS security gateways, or user-auth enforcers**. Each function carries distinct HA requirements:

| Function | Stateful/dependent state | What to verify on failover |
|---|---|---|
| **Site-to-site IPsec** | IKE SA, CHILD SA, keys, anti-replay windows, peer IPs, routes | Does tunnel survive or renegotiate? Are selectors and return paths right? |
| **Remote-access / SSL VPN** | Client sessions, certs, MFA, IP pools, user identities | Must clients reconnect/reauth? Are assigned IPs and rights intact? |
| **Inline IDS/IPS** | Signature versions, policies, engines, stream reassembly | Does the new engine enforce identical profiles? Do inspected flows reset? |
| **TLS inspection/proxy** | TLS keys, handshakes, certificates, proxy sessions | Do connections survive or re-handshake? Are private keys protected? |
| **User/group identity policy** | User-to-IP mappings, identity sources, session TTLs | Are identity-based permissions preserved post-failover? |
| **DNS security/resolver** | Caches, policies, upstream DNS, logging | Do DNS queries fail or shift policy? Are bypass paths opened? |
| **App control / URL filter** | Dynamic signatures, cloud lookups, caches, licenses | Do new sessions enforce matching profiles, policies, and feeds? |
| **Logging/telemetry** | Node identity, timestamps, correlation IDs, log queues | Are there log gaps, duplicates, or lost session attribution? |

**Security reminder:** never "solve HA" by putting IPS in bypass mode, disabling VPN auth, turning on allow-any-any, or defaulting to **fail-open** into sensitive zones. If fail-open is ever justified for a critical path, document conditions, risks, duration, monitoring, and formal sign-off.

### 8.1. Fail-open vs. fail-closed

- **Fail-closed:** when policy cannot be evaluated, traffic is denied. Protects boundaries at the risk of service interruption.
- **Fail-open:** traffic continues passing even when a control layer fails. Preserves availability in certain designs while creating an **uninspected window**.

Interpret both terms by **exact layer and mechanism**. Physical bypass relays, IPS fail-open engines, and HA firewall clusters behave differently. For sensitive data environments, prioritize **policy integrity** and clear isolation of operational risks.

## 9. Designing HA with no single point of failure

Having **two firewalls** is pointless if both share one power feed, one switch, one router, one ISP, or one sync cable.

### 9.1. Reference diagram

~~~mermaid
flowchart TB
    I1["ISP/Edge 1"] --> U1["Upstream switch/router 1"]
    I2["ISP/Edge 2"] --> U2["Upstream switch/router 2"]
    U1 --> A["Firewall A"]
    U1 --> B["Firewall B"]
    U2 --> A
    U2 --> B
    A <-->|"HA heartbeat/state (redundant where supported)"| B
    A --> D1["Inside switch 1"]
    A --> D2["Inside switch 2"]
    B --> D1
    B --> D2
    D1 --> P["Production services"]
    D2 --> P
~~~

This is a **conceptual diagram**. In production, link types, port counts, LAG/MLAG, peer routing, VLANs, STP, cluster modes, and switch cabling must follow vendor-supported designs. Not every HA pair supports arbitrary dual-switch topologies.

### 9.2. Auditing failure domains

| Failure domain | Risk if shared | Design mitigation |
|---|---|---|
| Power/PDU | Loss of one feed kills whole cluster | Independent power feeds, UPS/PDUs, and circuits |
| Upstream/inside switches | Switch loss blocks both firewalls | Paired switches, redundant links, verified topology |
| WAN/ISP | Entire cluster loses Internet despite healthy firewalls | Redundant circuits/ISPs, route failover |
| HA link | Split-brain or lost state sync | Redundant HA links / proper quorum/fencing |
| Management/control plane | Unable to manage or recover during faults | Out-of-band management, config backups, dedicated auth |
| Software platform | Identical bug crashes both units on same version | Supported upgrade workflows, rollback, testing |
| Policy/IaC | Bad rule pushed to all nodes | Reviews, simulation, DENY/ALLOW tests, version control |
| Data center / AZ / region | Wide outage downs entire cluster | Multi-AZ / multi-region DR where required |

## 10. HA firewalls in cloud and hybrid environments

In the cloud, providers manage much of the underlying fabric. HA may rely on **multiple firewall instances**, **Gateway Load Balancers**, **route-table failover**, **transit gateways**, **load balancers/target groups**, or managed cloud firewall services. Implementation depends on architecture and provider; you cannot copy LAN floating-MAC/GARP patterns directly into every VPC/VNet.

### 10.1. Multi-AZ design

~~~mermaid
flowchart LR
    SRC["Workloads / Edge"] --> R["Route/load distribution"]
    R --> A["Firewall node / endpoint AZ-A"]
    R --> B["Firewall node / endpoint AZ-B"]
    A --> DST["Protected workload"]
    B --> DST
~~~

When an Availability Zone or node fails, the system must **steer new flows to healthy capacity** and handle existing flows within the solution's state/flow-affinity capabilities.

Verify:

- Route tables on **every subnet/AZ**; routes do not automatically update when a VM dies.
- **Flow affinity/symmetry** in network load balancers: both directions of a session must reach the stateful firewall holding its entry.
- Health checks test **real inspection and forwarding health**, not merely whether the VM is powered on.
- NAT/public IPs, DNS, VPN endpoints, identity, and logging after node replacement.
- Supporting pieces: gateways, endpoints, service insertion, security groups, and route-mutation permissions.
- IAM permissions for failover automation, change guardrails, and audit trails.

### 10.2. Multi-region is a broader challenge

A two-node cluster inside one AZ/site does not survive regional outages. Multi-region designs may require:

- DNS / Global Load Balancing with application-level health checks.
- Alternate BGP/VPN/routing paths and equivalent policies in the backup region.
- Synchronized configurations, secrets, and access controls.
- Application and data DR, including DB replication, backups/restores, and RTO/RPO drills.

**A firewall failing over a network path does not mean databases and apps are ready at the backup site.**

### 10.3. Hybrid networks

When linking on-prem ↔ cloud via **IPsec VPN, leased circuits, or SD-WAN**, inspect **tunnels, tunnel endpoint IPs, BGP neighbors, MTU, route priorities, and firewall policies on both ends**. Losing one firewall can force VPN renegotiation or site failover, still briefly disrupting applications.

## 11. Security invariants to preserve across failover

Threat modeling reveals how an HA design can be **available yet insecure**.

| Threat scenario | Precondition | Impact | Recommended control |
|---|---|---|---|
| **Split-brain / duplicate active** | Heartbeat loss, weak election/fencing | IP/MAC flapping, state skew, dropped or misrouted traffic | Redundant HA links, quorum/fencing, lab-tested election logic |
| **Policy drift between nodes** | Unsynced edits, mismatched objects/firmware | Failover opens or blocks wrong services | Versioned config, sync health alerts, policy verdict testing |
| **Bad config synced everywhere** | Broad rule pushed from central manager | Both nodes share the exposure | Approvals, linting/policy-as-code, peer review, rollback |
| **Unauthorized HA link access** | Sync/management exposed to untrusted nets | Config/state leaks or cluster tampering | Isolation, auth, encryption, ACLs, monitoring |
| **Standby node left unpatched** | Only active inspected regularly | Failover runs stale firmware/signatures or missing licenses | Patch/signature parity, licensing, health checks on both nodes |
| **Asymmetric routing** | ECMP or NAT steers replies to peer | Sessions drop for missing state | Flow affinity, controlled routes, session sync if supported |
| **Unintended fail-open** | IPS/proxy/bypass skips checks on fault | Malicious traffic passes unchecked | Approved and tested fail modes |
| **Abuse of HA failover** | Actor manipulates nodes/health probes | Repeated role flips, outages, or policy bypass | Admin RBAC, MFA, auditing, automation limits |
| **Log loss during switchover** | Unsynced buffers/collectors/clocks | Lost forensic evidence | Time sync, external collector shipping, correlation |

### 11.1. The boundary between availability and security

HA must uphold these invariants:

1. Only flows **permitted before the fault** continue to be permitted, absent approved changes.
2. Prohibited flows—especially **Dev → Prod DB**, **Internet → Management**, and **unauthorized VPN users → sensitive subnets**—stay denied post-failover.
3. Admin auth, mTLS, VPN certificates, IPS signatures, and security profiles remain active on the takeover node.
4. Failover events, policy sync status, and operator actions are logged with trustworthy timestamps.

## 12. Conceptual configuration: defining HA needs before vendor selection

Requirements documents should specify needed behavior rather than starting from one vendor's CLI.

~~~yaml
# DESIGN description example, not runnable config for any product.
environment: production
service: internet-egress-and-api-ingress
topology:
  model: active-passive
  nodes:
    - fw-a
    - fw-b
  failure_domains:
    power: independent
    upstream_switch: redundant
    downstream_switch: redundant
    wan: two-approved-paths
health:
  signals:
    - peer-heartbeat
    - critical-interface
    - supported-route-or-gateway-check
  anti_flap: required
state:
  configuration_sync: required
  session_sync: required-where-supported
  nat_mapping_sync: required-where-supported
traffic:
  routing_convergence: verify-in-lab
  deny_rules_must_remain_effective: true
security:
  management_access: restricted
  ha_link_protection: required
  logging_to_external_collector: required
operations:
  backup_and_rollback: documented
  failover_runbook: documented
  expected_disruption: measured-not-assumed
~~~

To turn this into live configuration, map every field against **supported features**, licenses, hardware, firmware versions, routing/NAT mechanics, and state-sync limits of your chosen platform.

## 13. Safe deployment workflow

### Step 1. Gather requirements and failure domains

Inventory applications, data classifications, concurrent connections, real throughput with IPS/TLS inspection active, VPN tunnels, acceptable interruption, and WAN/LAN circuits. Map **failure domains**: power, switches, ISPs, sites, cloud accounts, routes, controllers, and management paths.

### Step 2. Choose HA model and verify compatibility

Verify appliances/VMs, versions, licenses, port mappings, HA features, state sync, NAT, VPN, IPS, HA-over-WAN, and topology constraints. Never assume two appliances from the same vendor on different software versions can cluster cleanly.

### Step 3. Design routing, zones, and identity

Trace **forward and return traffic paths** across Internet/DMZ/App/DB/Management/VPN zones, including how VIPs, routes, and NAT migrate. Diagram both Node A active and Node B active.

### Step 4. Harden HA and control planes

Configure HA links and management networks, accounts, MFA, RBAC, logging, time sync, and config backups. Prevent newly joined nodes from seizing active ownership or altering configs before election validation.

### Step 5. Synchronize policies and run static checks

Audit zones, ACLs, NAT, service objects, VPN selectors, certificates, identity mappings, IPS profiles, signatures, and licenses. Check for **rule ordering/shadowing** or overly broad allows; verify policy parity across nodes.

### Step 6. Run functional tests in lab/staging

Execute Section 14 tests with simulated faults in an authorized environment. Measure **fault detection, role switchover, path convergence, and application recovery times**.

### Step 7. Deploy under change control with rollback

Back up configs and approved firmware versions, assign owners/monitors, schedule a change window, and stage rollback steps. During initial operation, watch **dropped sessions, VPN reconnects, NAT errors, latency, and security policy hits**.

### Step 8. Conduct periodic drills and rolling upgrades

Where vendor-supported, upgrade nodes sequentially per **recommended order**, switch roles, and verify. **Rolling upgrades are not automatically zero-downtime**; changes to session formats, firmware, signatures, routing, and state sync can still drop some connections.

## 14. HA firewall testing matrix

**Principle:** every power-cut, link-pull, or forced-failover test belongs in a **lab/staging environment or approved change window**. Never disrupt live production links casually.

| Test ID | Scenario | Expected outcome | Evidence to record |
|---|---|---|---|
| HA-01 | Normal operation | Only designated node/partition forwards; peer is healthy | Role, heartbeat, config/state sync |
| HA-02 | Planned manual failover | New node assumes role cleanly; datapath recovers | Role timestamps, ARP/ND/routes, request success |
| HA-03 | Active node loss (lab) | Surviving node takes over within target window | Health/election logs, traffic gap duration |
| HA-04 | Single active uplink loss | Failover or reroute per health policy | Link/route status, next hop, flow test |
| HA-05 | Upstream ISP fails while physical link stays UP | Reroutes over backup ISP if designed | Probe status, route withdrawal, public reachability |
| HA-06 | HA heartbeat link fault (lab) | Two nodes never falsely claim duplicate ownership | Role/quorum/fencing logs, VIP/MAC ownership |
| HA-07 | Continuous TCP/HTTPS load during failover | Request error rate / reconnect behavior meets SLO | Client success rate, reconnect count, p95 latency |
| HA-08 | Active NAT/PAT flows | State/egress IP/mappings match device capability | Flow/NAT tables, public IP, app traces |
| HA-09 | Connected IPsec/remote VPN | Tunnels/sessions recover per target; authz stays intact | IKE/VPN state, client reconnect/reauth |
| HA-10 | **Permitted** multi-zone flow | Continues matching policy on new node | Rule ID, allow logs, app health |
| HA-11 | **Denied** flow to management/DB | Remains **DENY** before and after failover | Deny logs/rule hits, zero successful sessions |
| HA-12 | IPS/TLS inspection active | Profiles stay enforced with no unexpected bypass | Security engine state, allowed sample tests/logs |
| HA-13 | Failed node recovers | Does not cause flapping or unplanned preemption | Role history, session loss, timers |
| HA-14 | Config sync interrupted | Alerts raised; stale policy not enforced on switchover | Config checksums/diffs, sync health |
| HA-15 | Log collector/NTP disrupted | System detects missing telemetry and recovers cleanly | Collector backlog, clock drift, audit gaps |

Never rely solely on **ping**. ICMP can pass while DNS, TCP, TLS, HTTP, VPN, or DB sessions fail. Conversely, policy-blocked ping does not prove HA failed.

### 14.1. Measuring end-to-end disruption

Record at least four timestamps:

~~~text
t0 = fault onset
t1 = HA detects fault and elects takeover node
t2 = routing/ARP/ND converges, packets can forward
t3 = first application transaction succeeds again

Detection time   = t1 - t0
Convergence time = t2 - t1
App recovery     = t3 - t0
~~~

**t3 - t0 is what users actually experience**, though you must document how successful transactions, probe frequency, timeouts, and retries are defined. When some requests succeed before full stability returns, also measure **packet/session loss, HTTP errors, latency, and time to steady state**.

### 14.2. Observation tools

Depending on platform, use **read-only** UI/CLI views to check:

- Cluster role, peer connectivity, HA election reason, last failover timestamp.
- Config sync status and policy version drift.
- Session count, sync queue/backlog, NAT mappings, VPN SAs.
- Interface/route/BGP/OSPF/BFD status, ARP/ND, and MAC tables.
- Firewall rule hits, denied flows, IPS events, TLS/VPN errors.
- Synthetic monitors observing from **outside** and **inside** protected zones.

For live CLI syntax, consult vendor and firmware docs; no generic `show ha` command works across every firewall.

## 15. Local practice: analyzing simulated failover logs

The Python snippet below **processes synthetic events only**—it does not touch firewalls, generate packets, or trigger failovers. It demonstrates measuring elapsed time from fault onset to API recovery.

~~~python
from datetime import datetime, timezone

# Simulated timestamps: UTC, ISO 8601 format.
events = [
    {"time": "2026-01-10T09:00:00.000Z", "event": "failure_started"},
    {"time": "2026-01-10T09:00:01.100Z", "event": "standby_elected"},
    {"time": "2026-01-10T09:00:02.400Z", "event": "path_converged"},
    {"time": "2026-01-10T09:00:03.000Z", "event": "api_healthy"},
]


def parse_utc(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return result.astimezone(timezone.utc)


times = {row["event"]: parse_utc(row["time"]) for row in events}
detect = times["standby_elected"] - times["failure_started"]
converge = times["path_converged"] - times["standby_elected"]
recover = times["api_healthy"] - times["failure_started"]

assert times["failure_started"] <= times["standby_elected"]
assert times["standby_elected"] <= times["path_converged"]
assert times["path_converged"] <= times["api_healthy"]

print(f"Detection/election: {detect.total_seconds():.1f}s")
print(f"Path convergence:  {converge.total_seconds():.1f}s")
print(f"App recovery:      {recover.total_seconds():.1f}s")
~~~

Expected output:

~~~text
Detection/election: 1.1s
Path convergence:  1.3s
App recovery:      3.0s
~~~

**Limitations:** timings here are preset for illustration. In real tests, collect data from **clients or synthetic monitors** and devices with synchronized clocks; two nodes' logs can skew. Measure failover across multiple runs, traffic types, and loads, recording percentiles and dropped sessions rather than cherry-picking one "clean" run.

### Extension exercises

1. Add a **`vpn_reconnected`** event after **`api_healthy`**; compute VPN-specific recovery time.
2. Add a fault where **`path_converged`** is fast yet **`api_healthy`** lags; discuss client, NAT, TLS, DB, or application causes.
3. Simulate three failovers; compute median and maximum application recovery times.
4. Define two test groups—**valid ALLOW** and **mandatory DENY**—and explain why both must run after failover.

## 16. Case study: HA still drops connections due to asymmetric routing

**Hypothetical scenario:** An enterprise runs two firewalls FW-A and FW-B in separate racks/locations of a data center. Internet connectivity passes through two ECMP routers. Web apps sit behind the firewalls with supported session sync enabled. When FW-A fails, FW-B takes new flows, yet a subset of TCP connections repeatedly resets.

~~~text
                    Router 1 ---- FW-A ----+
Internet client ----                       +---- App server
                    Router 2 ---- FW-B ----+

Suspected causes:
  Post-failover outbound traffic selects FW-B.
  Return traffic sometimes still routes toward FW-A's path,
  or mappings/sessions on FW-B are insufficient for existing flows.
~~~

### 16.1. Layered analysis

| Layer | Question | Evidence |
|---|---|---|
| **Health/election** | Did FW-B cleanly assume flow ownership? | Role/election logs |
| **Routing** | Did routes/ECMP hashes update in both directions? | BGP/OSPF/route tables, flow paths |
| **NAT** | Were public session IPs/ports preserved or changed? | NAT translation state |
| **Session** | Does FW-B hold active session state? | Session table, sync metrics |
| **Policy** | Which rules and profiles run on FW-B? | Policy logs / config sync |
| **Application** | Do clients reconnect or retry safely? | HTTP/TCP errors, app traces |

### 16.2. Remediation direction

1. Audit **return-path** design and ECMP hashing; enforce vendor-supported symmetry/flow ownership mechanisms.
2. Tune routing and health tracking so failed paths withdraw promptly instead of steering traffic toward unhealthy nodes.
3. Verify NAT and session sync for the exact traffic types; flag **unsyncable** sessions so apps reconnect cleanly.
4. Test failover with live HTTP/TLS transactions in lab rather than relying solely on ping.
5. Alert on session drops, route convergence, IPsec renegotiations, and HTTP error rates during failover windows.

**Lesson:** two healthy firewalls with working heartbeats can still fail HA goals if **routing, NAT, session ownership, and applications** fall out of alignment during takeover.

## 17. Long-term monitoring and maintenance

### 17.1. Key signals

| Signal | Why monitor it |
|---|---|
| Role/election history, failover count | Detect flapping or unscheduled role switches |
| HA heartbeat loss/latency, state sync backlog | Warn before standby becomes unready to take over |
| Config checksums, firmware/signature versions | Catch policy drift and node mismatches |
| CPU, memory, session table, throughput, SSL/IPS load | Ensure surviving node has sufficient post-failover headroom |
| Uplink status, BGP/OSPF/BFD peers, route health | Spot path faults outside heartbeat scope |
| GARP/ND, MAC flapping, or VIP ownership | Detect L2 convergence bugs or split-brain |
| NAT allocation/translation errors | Spot session setup/preservation failures post-switchover |
| VPN SA/tunnel availability, reconnect rate | Measure impact on remote users and tunnels |
| Synthetic transaction success, p95/p99 latency | Measure end-to-end experience, not just appliance health |
| Allow/deny logs and IPS events pre-/post-failover | Verify security policy parity |
| Admin audit and config change logs | Trace causes and actors behind changes |

### 17.2. Planning N+1 capacity and reliability

If two active nodes each run at **75% capacity measured with IPS enabled**, losing one node overloads the survivor trying to carry all traffic. Never sum raw datasheet throughput figures and assume one unit can absorb everything on failure.

Verify **throughput with security profiles enabled, concurrent connections, new sessions per second, VPN tunnels, and burst headroom** in degraded mode, leaving room for growth.

Sample SLO phrasing:

~~~text
During an approved failover drill:
- The surviving node stays within verified capacity limits.
- Access privileges never expand beyond the approved ALLOW matrix.
- Each service tier meets its measured interruption and recovery targets.
- Sessions lacking stateful failover support recover via planned reconnect.
- Logging and forensic visibility remain within acceptable loss bounds.
~~~

### 17.3. Minimum runbook

An operational runbook must answer: who is authorized to trigger switchover, what healthy state looks like, how to check peers and sync, when **not** to fail back, signs of split-brain, how to inspect routing/NAT/VPN/IPS, rollback criteria, and how to escalate to app owners. Any disruptive test must follow approved change and contingency procedures.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Two firewalls equal complete HA." | Power, switches, WAN links, routing, HA links, and management also need redundancy. |
| "A few-second failover means only a few-second app outage." | Routers, NAT, VPNs, clients, and apps can take longer to recover. |
| "Active/Active is always faster and safer." | Requires ownership, state, and symmetry controls; operations can be trickier. |
| "VRRP automatically syncs firewall sessions." | VRRP backs up gateways; stateful firewall sync is separate. |
| "Config sync proves all rules are right." | Bad rules happily replicate across every node. |
| "Heartbeat UP means Internet access is healthy." | Uplinks, routes, and apps can fail while peer links stay up. |
| "Session sync preserves every TCP/VPN/TLS session." | Depends on session type, product version, and sync capabilities. |
| "A backup ISP protects against a full site power outage." | Site-wide faults require DR and separate failure domains. |
| "Fail-open is always better because service stays up." | Can bypass security checks; risks must be explicitly evaluated. |
| "Failover tests don't need DENY checks." | Standby nodes can drift or alter paths; DENY must be verified. |
| "Running two cloud firewall VMs automatically gives HA." | Routes, health checks, state, traffic symmetry, and automation permissions must be designed. |
| "Zero packet loss means HA works." | Also measure app transactions, IPS/VPN, security parity, and telemetry. |

## 19. Self-check questions and design exercise

1. **How does firewall HA differ from dual power supplies?** Dual power mitigates one physical fault; HA detects faults, shifts traffic, and preserves policy intent on the survivor.
2. **When is Active/Passive preferable to Active/Active?** When simplicity is desired, the standby handles full load, and complex flow-splitting is unnecessary or unsupported.
3. **Does a heartbeat link fault always require failover?** No. Rely on election/quorum/fencing and dataplane checks; forcing both active causes split-brain.
4. **Why can TCP sessions drop on failover even when the VIP stays unchanged?** Session/NAT/inspection state may be unsynced, or routes/neighbor caches have not converged.
5. **Can VRRP replace session synchronization?** No. They solve different layers.
6. **How do you guarantee DENY policies stay intact?** Verify policy/zone sync, active enforcement, and test prohibited flows pre- and post-failover.
7. **Why check return paths with dual firewalls or ECMP?** Stateful firewalls may drop packets hitting a node without session state.
8. **What risk arises if an HA cluster shares one switch?** That switch becomes a single point of failure blocking both units.
9. **Do IPsec VPNs always stay connected after failover?** No. State transfer or SA renegotiation depends on product and tunnel design.
10. **What distinguishes `t2` from `t3` in failover measurement?** `t2` marks datapath convergence; `t3` marks restored application transaction success.

### Case study exercise

A company has two firewalls, two ISPs, one internal switch, one HA link, and a production API behind the cluster. Operations claims "HA works" because shutting down FW-A in the lab switches FW-B to active. Yet customers still suffer prolonged HTTPS outages, and an internal switch fault kills the whole system.

Design an improved plan:

1. Map **failure domains** and identify at least **three single points of failure or untested gaps**.
2. Propose cabling and management changes reducing switch, HA-link, and ISP dependencies.
3. Identify state needing observation for **TLS/HTTPS, NAT, VPN, and IPS**.
4. Build **at least eight tests** covering ALLOW, DENY, failover, split-brain prevention, return paths, and app convergence.
5. Propose three SLIs measuring app experience and rollback criteria during flapping failovers.
6. Explain why single-site HA does not replace multi-site DR.

## 20. HA firewall review checklist

- [ ] Clearly separated HA goals, SLOs, application RTO, and DR requirements?
- [ ] Selected a vendor-supported active/passive or active/active model?
- [ ] Verified surviving-node capacity to handle full load after node loss?
- [ ] Audited power, uplinks, inside switches, ISPs, HA links, and sites as failure domains?
- [ ] Verified heartbeats, health probes, and election/quorum/fencing mechanics?
- [ ] Monitored config sync and session/NAT state sync for errors, lag, and limits?
- [ ] Tested ALLOW **and** DENY policies on the surviving node?
- [ ] Verified VIP/VMAC/GARP/ND or routing/BGP/ECMP/VRF per architecture?
- [ ] Assessed forward and return flows, symmetry, NAT/egress IPs, and session state?
- [ ] Checked IPsec VPN, remote VPN, IPS, TLS inspection, DNS, and authentication?
- [ ] Isolated, authorized, and monitored HA and management networks?
- [ ] Scoped cloud/hybrid routing and failover automation with least privilege and auditing?
- [ ] Documented test matrices, end-to-end metrics, and drill outcomes?
- [ ] Prepared runbooks, config backups, upgrade steps, and rollback plans?
- [ ] Monitored config drift, split-brain, link flapping, and session drops?

**Conclusion:** HA firewalls are **an architecture ensuring datapaths and security policies keep operating when components fail**, not merely adding spare hardware. Achieving real reliability requires coordinating **heartbeats, elections, state sync, routing/NAT, security policies, capacity headroom, applications, and end-to-end tests**. Design quality shows in both outcomes: **valid services recover within targets** and **unauthorized flows remain blocked after failover**.
