# Asymmetric Routing: Asymmetric Paths and Network Flow Security

## 1. What Is Asymmetric Routing?

**Asymmetric routing** occurs when **traffic from A to B follows a different path than return traffic from B to A**. The two paths may cross different routers, ISPs, network zones, or security appliances. This behavior can appear completely naturally in large IP networks; **asymmetry itself does not automatically mean an attack or misconfiguration**.

For example, a branch client sends a request to a datacenter app over WAN 1, while return packets route back over WAN 2. If both paths work and no device depends on session state, connectivity may succeed seamlessly. However, if outbound packets cross **stateful firewall A** while return packets cross **stateful firewall B**, device B may lack the session state needed to accept the reply.

Within **SECURITY_NETWORK_SECURITY**, mastering asymmetric routing is essential when designing **network segmentation, firewalls, VPNs, IDS/IPS, source IP controls, intrusion monitoring, DNS security, and cloud/hybrid architectures**. It connects routing-table mechanics to **trust boundaries**: a path may satisfy routing protocols while violating where security policies must be enforced.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **forward** and **return** paths and explain why IP routing does not require both directions to match.
2. Recognize asymmetry caused by **BGP, OSPF, ECMP, PBR, VRFs, NAT, VPNs, HA, and cloud routing**.
3. Analyze impacts on **stateful firewalls, connection tracking, IPS, IDS, and NAT**.
4. Understand **uRPF** source validation and why strict uRPF can drop legitimate traffic.
5. Read technical indicators and run evidence-based diagnostics without mistaking ping/traceroute for absolute truth.
6. Select fixes preserving **least privilege** instead of disabling security inspection just to make traffic pass.
7. Design test matrices and path monitoring across pre- and post-failover states.

## 2. Understanding Forward and Return Paths

Consider a TCP connection from client to server:

~~~mermaid
flowchart LR
    C["Client 10.10.10.10"] -->|"Forward: TCP SYN/HTTP request"| FA["Firewall A"]
    FA --> S["Server 192.0.2.20"]
    S -->|"Return: SYN-ACK/HTTP response"| FB["Firewall B"]
    FB --> C
~~~

Here, forward flows **Client → Firewall A → Server**, while return flows **Server → Firewall B → Client**. If A and B are independent stateful firewalls, B receives **SYN-ACK** without having seen the **SYN** that crossed A; the outcome is typically **drop/invalid session** depending on platform and policy.

A TCP session is commonly identified by its **5-tuple**:

~~~text
Source IP        10.10.10.10
Source port      51324
Destination IP   192.0.2.20
Destination port 443
Protocol         TCP

The return direction swaps source/destination IPs and ports,
yet belongs to the exact same connection for state tracking.
~~~

**Key point:** Asymmetric routing normally refers to **path differences between the two directions**, not that every packet stays pinned forever. ECMP, topology shifts, congestion policies, or failover can change packet or flow paths over time.

### 2.1. Symmetric vs Asymmetric Routing

| Criterion | Symmetric Path | Asymmetric Path |
| --- | --- | --- |
| Trajectory | Both directions traverse corresponding checkpoints | At least one hop/device differs between directions |
| Standard IP routers | Can forward cleanly | Can forward cleanly |
| Independent stateful firewalls | Normally maintain full state easily | Risks dropping one-way packets as invalid |
| Stateful NAT/PAT | Mapping naturally covers both directions | Return traffic risks missing the translation owner |
| Out-of-band NIDS | Sees both sides if placed properly | May see only one side, losing context |
| Operations | Simpler to trace in small topologies | Requires watching both directions and multiple checkpoints |

**Do not equate path symmetry with guaranteed session continuity.** Both directions crossing one firewall can still fail due to ACLs, NAT, MTU, timeouts, TLS, or app errors. Conversely, intentional asymmetric designs can still work when devices support state properly.

## 3. Why Do the Internet and Internal Networks Route Asymmetrically?

IP routers select **paths toward a destination address** using their own routing table/FIB and policies. Routers near A and near B do not necessarily hold identical metrics, advertised routes, or routing policies.

### 3.1. Common Causes of Path Divergence

| Cause | Mechanism | Example |
| --- | --- | --- |
| **BGP policy** | LOCAL_PREF, AS_PATH, MED, communities, inbound/outbound policies, next-hop choices | Datacenter prefers ISP 1 outbound; partner returns via ISP 2 |
| **IGP metric (OSPF/IS-IS)** | Differing path costs and topologies | Forward prefers router A; return prefers router B |
| **ECMP** | Multiple equal-cost paths; per-platform flow hashing | Some connections hit firewall A, others hit B |
| **Policy-Based Routing (PBR)** | Picks next hop by source/port/DSCP/app/policy rather than dest IP alone | Dev-subnet traffic steered through dedicated inspection gateway |
| **VRF / route leaking** | Multiple routing tables and cross-domain boundaries | Forward enters app VRF; return exits via shared VRF |
| **NAT / proxy / load balancer** | Rewrites source/dest IPs or shifts routing anchor | Reply routes by SNAT IP along a path different from the request |
| **BGP/OSPF convergence & HA** | Routes shift on link/node loss while peers converge asynchronously | Active firewall switches before return path updates |
| **Dual ISP/multi-homing** | External networks make independent ingress/egress picks | Request exits WAN-A while response returns via WAN-B |
| **Cloud route tables/service insertion** | Per-subnet, per-AZ, transit-hub, or appliance policies | Egress hits AZ-A firewall; ingress returns through AZ-B |
| **SD-WAN / VPN** | Tunnel choice by policy, link quality, or failover | Request uses primary tunnel; reply returns on backup tunnel |

**BGP does not enforce bidirectional path symmetry**: each AS runs independent selection and faces external networks' choices. Raising LOCAL_PREF in Organization A primarily guides **outbound exits inside AS A** without forcing external networks to return traffic the same way.

### 3.2. Do Not Confuse With Longest-Prefix Match

**Longest Prefix Match (LPM)** picks the most specific prefix matching the destination in a forwarding table. It **never forces** return traffic through the same device.

~~~text
Router X:
  192.0.2.0/24  -> next-hop via FW-A
  0.0.0.0/0     -> ISP-1

Router Y:
  10.10.10.0/24 -> next-hop via FW-B
  0.0.0.0/0     -> ISP-2

Outcome:
  X reaching server uses FW-A.
  Y reaching client uses FW-B.
~~~

LPM is only one piece of forwarding; production networks add **policy routing, VRFs, administrative distances, ECMP, and tunnel encapsulation**. Inspect the **effective forwarding path** rather than guessing from one table on one router.

## 4. When Is Asymmetry Normal vs an Incident?

A stateless IP network forwards packets cleanly across differing forward/return paths so long as packets reach their targets. Much of the Internet routes asymmetrically across ASes by nature.

**Asymmetry becomes a security/operational problem when**:

- A device in one direction must see prior packets to make **stateful allow/deny** decisions.
- NAT/PAT or proxies store mappings on a different device unreachable by the return path.
- IPS/IDS requires bidirectional traffic or stream reassembly to parse protocols/sessions.
- Anti-spoofing checks **reverse paths** against interfaces mismatching valid routes.
- One path lets flows bypass **mandatory checkpoints** (firewalls, inspection, logging, DLP).
- Return traffic shifts to a VPN/site/region lacking permissions or return routes.
- Troubleshooting relies on tools watching only one direction and draws false conclusions.

**Asymmetry is not a vulnerability by itself.** Networks can use multiple paths intentionally if mandatory boundaries hold, session state is handled cleanly, and paths remain verifiable.

## 5. Stateful Firewalls and Connection Tracking

### 5.1. Why Does Session State Matter?

A stateful firewall creates a session entry when an initial packet passes, enabling return packets to match that active flow.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant FA as Firewall A
    participant FB as Firewall B
    participant S as Server
    C->>FA: TCP SYN
    FA->>S: SYN (state created on A)
    S->>FB: TCP SYN-ACK (returns via B)
    Note over FB: B never saw SYN and holds no matching state
    FB--xC: May DROP as invalid/no session
    Note over C,S: TCP handshake fails or retransmits
~~~

Behavior depends on platform and config: some firewalls support asymmetric handling via **state sharing, asymmetric session modes, or flow redirection**. Never disable state checks simply to let traffic pass when bad routing is the root cause.

### 5.2. Stateless ACLs vs Stateful Inspection

**Stateless ACLs** evaluate individual packets against source, destination, protocol, port, and rules without full TCP state tracking. Allowing return traffic requires explicitly permitting the **reverse direction**, which if made too broad widens attack surface.

**Stateful firewalls** track session context rather than reading headers in isolation. Asymmetry deprives the receiving appliance of required session history.

| Model | Return Traverses Another Device | Must Ensure |
| --- | --- | --- |
| Bidirectional stateless ACL | Can work validly | Tightly scoped rules on both ends plus anti-spoofing |
| Active/Passive stateful FW cluster | Depends on roles/sync | Receiving node holds synced state or vendor-supported handling |
| Two independent stateful FWs | High risk of return drops | Symmetric traffic steering or proper state/flow ownership |
| Active/Active firewalls | Cluster and policy-engine dependent | Session owner, symmetry/affinity, syncing right state types |
| Proxy / application firewall | Often splits into two independent connections | Each leg authenticated, inspected, and routed properly |

### 5.3. Common Symptoms

- TCP SYN crosses Firewall A, while SYN-ACK hits Firewall B and gets dropped.
- Firewall/conntrack logs show **invalid state**, **no matching session**, **out-of-state packet**, or equivalents.
- Rising TCP retransmissions, handshake timeouts, intermittent drops.
- Some source/destination pairs work while others fail based on ECMP hash picks.
- Post-failover or route edit, new connections work while existing sessions reset (or vice versa).

**Warning:** these symptoms are not exclusive to asymmetric routing. Deny rules, NAT bugs, packet loss, TLS, MTU, or overloaded gear look similar. Verify both **paths and session state** before concluding.

## 6. NAT/PAT: Asymmetry Can Break Mappings

NAT rewrites addresses/ports per flow and tracks translations per session. If an outbound request is NATed on Firewall A while the reply returns through Firewall B lacking that translation, B cannot determine the **internal destination**.

~~~text
Pre-NAT on FW-A:
  Client: 10.10.10.10:51324
  Server: 203.0.113.20:443

FW-A creates PAT:
  10.10.10.10:51324 -> 198.51.100.10:40201
  Forwards to 203.0.113.20:443

Server replies:
  203.0.113.20:443 -> 198.51.100.10:40201

If reply reaches only FW-B:
  FW-B lacks mapping port 40201 -> 10.10.10.10:51324,
  unless mappings/state synced or traffic steers back
  to FW-A via supported mechanisms.
~~~

**198.51.100.0/24** and **203.0.113.0/24** are TEST-NET documentation blocks; this example demonstrates logic only, not live routable configs.

### 6.1. Is Using SNAT to Force Return Symmetry a Good Idea?

In certain proxy, load-balancer, or internal-service designs, **SNAT** is deliberately applied to pull replies back through the middlebox. It controls paths at the expense of trade-offs:

- Apps see only the **gateway's translated IP**, losing true client source visibility.
- Logging, rate limiting, intrusion detection, and identity require preserving external metadata safely.
- NAT state adds dependencies and risks port/connection exhaustion.
- Protocols or auth rules bound to source IP can fail when addresses change.

SNAT does not replace fixing routing and should not be the default answer everywhere. Understand **both directions, mapping ownership, HA state, and access-control prerequisites** first.

### 6.2. Static NAT or No-NAT Cases

Lacking dynamic PAT does not make asymmetry harmless: firewalls still enforce TCP state, and static NAT must sit where both forward and return traffic traverse it. Where tunnels use **NAT exemption/no-NAT**, verify rules apply cleanly to exact prefixes/traffic selectors and remain intact post-failover.

## 7. ECMP, Hashing, and Flow Distribution

**Equal-Cost Multi-Path (ECMP)** spreads traffic across equal-cost next hops. Most platforms pick next hops by **hashing packet header fields** (source/dest IP, protocol, ports) to keep packets of a given flow on one branch at that router.

~~~text
                  +---- FW-A ----+
Client --- R1 ----|              |---- R2 --- Server
                  +---- FW-B ----+

R1 hashes Client -> Server onto FW-A.
R2 does not necessarily hash Server -> Client onto the same
next hop; return traffic can pick FW-B.
~~~

**Per-flow hashing never guarantees bidirectional symmetry.** Source and destination fields flip, upstream/downstream routers can hold different next-hop sets, hash seeds, or algorithms. Adding/removing an ECMP path can **re-hash** active flows, dropping state if traffic shifts onto a device lacking the session.

| Mechanism | What to Verify |
| --- | --- |
| Per-flow ECMP | Flow keys, hash algorithm/seed, next-hop list, stability on edits |
| Per-packet load balancing | Reordering risk hurts performance/reassembly; often unsuitable for stateful inspection |
| Flow affinity / stickiness | Pins both directions to the state owner or suitable steering mechanism |
| Stateful cluster | Whether state sync/ownership supports needed TCP, NAT, IPS, and VPN state |
| LAG/port-channel | Link-layer hashing; never confuse LAG with firewall state sharing |
| Route convergence | Whether ECMP next-hop shifts abruptly divert active flows |

Active/active firewalls work cleanly only when **firewalls and routers/load balancers coordinate** forward/return traffic, state, and routing. Never treat two standalone firewalls sitting across ECMP links as an auto-synced cluster.

## 8. BGP, Multi-Homing, and Internet Paths

At dual-ISP edges, outbound paths to the Internet and inbound return paths are chosen by **different autonomous networks**.

~~~mermaid
flowchart TD
    C["Corporate AS"] -->|"Preferred outbound"| ISP1["ISP 1"]
    C -. "Alternate path" .-> ISP2["ISP 2"]
    ISP1 --> I["Internet peers"]
    ISP2 --> I
    I -->|"Inbound chosen by external ASes"| ISP2
    ISP2 --> C
~~~

For instance, Corporate AS picks ISP 1 via higher **LOCAL_PREF** outbound, yet an external Internet peer routes replies back via ISP 2 under its own policies, prefix views, and path selection.

### 8.1. Relevant BGP Attributes

| Concept | Primary Effect |
| --- | --- |
| **LOCAL_PREF** | Outbound preference within the policy-enforcing AS |
| **AS_PATH** | Influences inter-AS selection; AS-path prepending can nudge external choices yet **guarantees nothing** |
| **MED** | Hints preferred entry point to a neighboring AS under specific conditions; not universally honored |
| **Communities/provider policy** | Signals carrier route handling per contract/support |
| **More-specific route advertisement** | Steers inbound paths yet faces prefix filtering, authorization checks, and global table impact |
| **BGP failover/convergence** | Inbound and outbound paths can shift at different times |

**Never treat production BGP tweaks as ad-hoc experiments.** Bad prefix announcements, leaks, or unverified attribute edits can trigger wide outages. Check route filtering, prefix authority, RPKI/ROV, BGP monitoring, and rollback first.

### 8.2. Origin Security Does Not Solve All Asymmetry

**RPKI Route Origin Validation (ROV)** checks whether an AS is authorized to originate a prefix per ROAs, yet **does not verify the full AS_PATH**, stop all hijacks, or ensure path symmetry. It operates at a distinct routing layer from firewall session integrity.

**BGPsec**, where supported and deployed, targets AS-path integrity; adoption, limits, and compatibility depend on live infrastructure. Never assume an RPKI "Valid" route guarantees a symmetric or safe bidirectional path.

## 9. Asymmetry During HA/Failover

Firewall HA and router redundancy flip active roles, updating **VRRP, VIP/VMACs, ARP/ND, or dynamic routes**. One node taking over swiftly never guarantees every surrounding router/host updates paths and state simultaneously.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as FW-A (pre-failure)
    participant B as FW-B (post-failure)
    participant R as Router/Upstream
    participant S as Server
    C->>A: New connection via A
    A->>S: Forward, state created
    Note over A,B: Outage occurs / election
    B->>R: Assumes role and updates paths
    S->>R: Response on return path
    R->>B: Forwards to B per new route
    Note over B: May require synced session/NAT state
    B-->>C: Accept or drop/re-establish per capability
~~~

### 9.1. Layers to Verify

1. **Election/ownership:** only valid nodes assume active roles without split-brain.
2. **Symmetry/flow steering:** routers on both sides steer matching flows to the active owner.
3. **State sync:** TCP/UDP, NAT, VPN, and app inspection state actually transfers per product support.
4. **Route/GARP/ND convergence:** paths update promptly without loops or stale MAC/neighbor caches.
5. **Security profile/policy sync:** ALLOW/DENY rules, IPS, TLS, and user identity never drift.
6. **Application recovery:** clients may still need to reconnect after the data plane recovers.

Never verify **active role** and **ping** alone and declare HA healthy. Test **HTTP, DNS, VPN, session resets, routing, and DENY-policy enforcement** across both sides pre- and post-failover.

## 10. Reverse Path Forwarding (uRPF) and Anti-Spoofing

**Unicast Reverse Path Forwarding (uRPF)** validates source addresses by checking reverse routing back toward the **source IP** against policy. It curbs **source-address spoofing**, yet misconfiguration drops legitimate traffic on asymmetric topologies.

### 10.1. Strict vs Loose uRPF

| Mode | General Interpretation | Risks / Limitations |
| --- | --- | --- |
| **Strict uRPF** | Best reverse path to source IP must exit the exact ingress interface per platform model | Can drop legitimate traffic when ingress and reverse best paths diverge |
| **Loose uRPF** | Any usable route to source IP passes per device criteria, regardless of ingress interface | Resilient to asymmetry yet weaker against spoofing; affected by default routes |
| **Feasible-path / vendor variants** | Accepts any feasible reverse path rather than best path alone where supported | Depends on FIB/RIB, platform, and exact definitions |
| **Explicit source ACL / anti-spoofing** | Permits only assigned source prefixes per peer/tenant link | Requires updates whenever topology or allocations shift |

### 10.2. Example False Drop with Strict uRPF

~~~text
Dual-ISP border router:

Legitimate packet arrives from source 203.0.113.20 on interface ISP-B.

Reverse route lookup to 203.0.113.20:
  Current FIB best path exits interface ISP-A.

Strict uRPF on interface ISP-B:
  May DROP because reverse best path is not ISP-B.

Loose uRPF:
  May PASS if source has a valid route, per policy.
~~~

**Crucial distinction:** a packet dropped by strict uRPF **is not proof of spoofing**; it can stem from benign asymmetry. Loose uRPF **is insufficient** against spoofing when routing tables hold default routes or broad prefixes; pair with per-interface source ACLs, ingress validation, and monitoring.

**BCP 38/84** guides anti-spoofing deployment. Pick strict/loose/ACLs based on interface role (access, transit, peering, customer), topology, and ISP policy. Never disable all anti-spoofing just to silence a suspected fault.

## 11. IDS/IPS, NDR, and Single-Direction Blind Spots

**Network IDS (NIDS)** inspects traffic via TAP/SPAN, mirroring, or inline sensors. If requests cross sensor A while replies take another branch, sensor A observes **only half the session**.

Consequences include:

- Inability to reconstruct full **TCP handshakes, HTTP request/response pairs, and protocol state**.
- Signatures requiring **established flows** or client/server roles fail to match.
- False positives as replies look **out-of-state** or lack context.
- **False negatives** when malicious signatures live in responses or multi-packet sequences missed by the sensor.
- Flow logs report one-way byte counts, skewing exfiltration or throughput stats.
- Session duration, retry, and reset metrics turn unreliable during path shifts.

### 11.1. Intentional Sensor Placement

~~~mermaid
flowchart TB
    C["Client"] --> R1["Router/Path A"]
    R1 --> S["Server"]
    S --> R2["Router/Path B"]
    R2 --> C
    R1 -. "Mirror forward" .-> N1["Sensor A"]
    R2 -. "Mirror return" .-> N2["Sensor B"]
    N1 --> CEN["Flow correlation / SIEM"]
    N2 --> CEN
~~~

Architectures can place sensors at **converged chokepoints seeing both directions** or gather telemetry from **both branches** for correlation. Still, **two NetFlow records do not rebuild a full TCP stream**; visibility depends on packet capture, clock sync, flow keys, and NAT correlation.

### 11.2. NIDS vs Inline IPS

- **Passive NIDS:** does not drop packets in normal capture paths, yet blind spots cripple detection.
- **Inline IPS:** when inspection relies on stream state, asymmetry can **drop valid traffic** or degrade blocking/detection.
- **Integrated NGFW IPS:** firewall rules and inspection engines share session context; L3-valid paths still fail if IPS/NGFW lacks flow state.

If a deployment must handle asymmetric flows, verify **how the engine processes TCP streams, NAT, rule actions, flow ownership, decrypted TLS, and logging**. Never widen stream-bypass flags blindly to "get the network running" without assessing security risk.

## 12. VPN, IPsec, SD-WAN, and Tunnel Routing

Tunnels introduce two routing layers: **outer IP headers** crossing ISP/WAN links and **inner IP packets** carrying application sources/destinations. Asymmetry can happen on the outer path, inner path, or both.

~~~text
Client site A                         Service site B
  10.10.10.10                            10.20.20.20
       |                                        |
     VPN-A ====== Internet / WAN-1 ======== VPN-B
       \                                        /
        ======== Internet / WAN-2 ============

Forward request selects tunnel/WAN-1.
Return reply can select tunnel/WAN-2 via differing route/policy.
~~~

### 12.1. Conditions That Must Align

| Component | What to Verify |
| --- | --- |
| **Routes to remote subnets** | Forward and return point to right tunnels/next hops/VRFs |
| **IPsec / traffic selectors** | Inner source/destination permitted and mirrored on both ends |
| **IKE/CHILD SA and anti-replay** | Tunnels/SAs fit traffic, state, and multi-path design |
| **NAT exemption / translation** | Tunneled subnets follow planned no-NAT or NAT rules |
| **SD-WAN policy** | App steering, SLA probes, brownout/failover behavior |
| **Stateful firewalls** | Both directions hit state owner or properly synced cluster |
| **Tunnel monitoring** | Link UP actually carries app traffic, beyond IKE liveness |

**Never assume two active tunnels can split request/reply arbitrarily.** SD-WAN platforms may enforce path steering and flow affinity by design, yet standalone IPsec/firewalls often require deterministic paths for traffic selectors, session state, and anti-replay windows.

### 12.2. Symptoms After SD-WAN Path Shift

For instance, WAN-1 degrades so Site A steers requests onto WAN-2 while Site B still routes replies back via WAN-1. HTTP may time out even though every VPN tunnel shows **UP**. Measure **request flows, reply flows, SA counters, routes/VRFs, and firewall policy hits** on both sides. Never claim ping to a tunnel endpoint proves app paths align.

## 13. Cloud/Hybrid Routing and Policy Enforcement Points

In cloud, traffic crosses **route tables, peering/transit attachments, load balancers, gateway endpoints, and virtual firewalls**. Two subnets in one VPC/VNet need not share route tables or policies. When inserting firewall appliances, return traffic must hit **a stateful appliance holding session context**.

### 13.1. Multi-Zone Service Insertion Diagram

~~~mermaid
flowchart LR
    WA["Workload AZ-A"] --> RTA["Route table A"]
    RTA --> FWA["FW AZ-A"]
    FWA --> HUB["Transit / shared services"]
    HUB --> FWB["FW AZ-B"]
    FWB --> RTB["Route table B"]
    RTB --> WA
~~~

This diagram illustrates an **intentional asymmetry hazard for risk analysis**, not a recommended design. If AZ-A workload exits via **FW AZ-A** while replies return via an independent **FW AZ-B**, session/NAT mappings break. Certain network-appliance load balancers support **flow stickiness/symmetry** or stateful clustering; verify exact service and deployment limits.

### 13.2. Cloud Checklist

1. **Per-subnet/AZ route tables**, target routes, and precedence rules.
2. **Inbound/outbound paths** via Internet gateways, NAT gateways, transit hubs, peering, and firewall endpoints.
3. **Security Groups/NSGs/Network ACLs**: allow/deny models, statefulness, and directional semantics vary by cloud.
4. NAT layers and **flow/session ownership** across managed services or virtual appliances.
5. **Route propagation/attachments** accidentally bridging Dev, Staging, and Prod.
6. Whether **autoscaling, failover, or zone outages** shift flows across appliances.
7. Whether **IPv4 and IPv6** share enforcement points or one opens a bypass.
8. Flow logs captured **pre- and post-NAT** with synced timestamps and account metadata.

### 13.3. Kubernetes and CNI

Pod IPs, Service IPs, Node IPs, egress gateways, overlays, and NAT can make **physical paths differ from logical service paths**. A Pod A → Service B call may hit a backend Pod via CNI/kube-proxy/load balancers while return traffic exits via another node or gateway per routing rules.

Standard **NetworkPolicy** defines L3/L4 Pod/namespace/IPBlock rules enforced by the CNI. Never assume namespaces enforce path symmetry or that a Service VIP guarantees firewall traversal. During triage, distinguish **inner Pod IP, node IP, overlay tunnel IP, Service VIP, and SNAT**.

### 13.4. Hybrid Networks: Cloud ↔ On-Premises

Organizations running a private circuit plus backup IPsec VPN may observe:

~~~text
On-premises -> Cloud: prefers private circuit
Cloud -> On-premises: prefers IPsec VPN due to different route preference
~~~

At L3, packets may still arrive, yet a **firewall/NAT appliance** on one leg lacking return visibility drops state. Inspect **BGP advertisements**, effective routes at both ends, traffic selectors, NAT exemptions, and cloud account/VRF bounds.

**What to avoid:** editing a production VPC default route or route propagation mid-incident just to test without approval. Route changes can silently divert other services, management channels, and security links.

## 14. Evidence-Based Asymmetric Routing Diagnostic Process

Follow this sequence when apps report **TCP handshake timeouts, intermittent drops, unexpected RSTs, or invalid sessions**. Touch only authorized systems, prioritizing read-only commands and logs first.

### Step 1. Pinpoint the Exact Flow

Record at least:

~~~text
Incident / time UTC:        INC-EXAMPLE / 2026-01-10T09:30:00Z
Client IP:port:             10.10.10.10:51324
Server IP:port:             192.0.2.20:443
Protocol:                   TCP
Environment / VRF:          branch-users / vrf-users
Observed source before NAT: 10.10.10.10
Observed source after NAT:  [if any, verify via logs]
Symptoms:                   SYN retransmit / no HTTP response
Last network change:        BGP policy/HA/routing revision
Owner / scope:              application + network + security
~~~

Logs carrying only IPs without **ports, protocol, timestamps, VRF, and NAT context** fail to separate distinct connections.

### Step 2. Separate Application Faults from Network Faults

- Verify DNS returns the right IP/AAAA; with load balancers, identify the actual backend node.
- Confirm app listening port, TLS/cert health, and DB/dependency status.
- Using authorized flow logs or packet captures, trace SYN, SYN-ACK, ACK/RST, or timeouts across checkpoints.
- Check recent firewall, NAT, VPN, peering, routing, or HA edits around symptom onset.

**Never diagnose asymmetric routing solely because TCP fails.** Prove forward and return paths diverge **at a relevant point** and explain why that divergence creates the symptom.

### Step 3. Gather Bidirectional Path Evidence

Map each control point:

| Location | Forward Observed | Return Observed | State/Policy/Action |
| --- | --- | --- | --- |
| Client interface | SYN departs | SYN-ACK arrives or missing? | App/session |
| Client-side router | Which next hop? | Which ingress interface returns? | Routing/PBR/uRPF |
| Firewall A | Initial flow seen? | Reply seen? | Session/NAT/deny logs |
| Firewall B | Initial packet seen? | Reply arrives? | No session/invalid/allow |
| Server-side router | Packet reaches server? | Which route back to source? | FIB/VRF |
| Server | Receives SYN and emits SYN-ACK? | N/A | Host firewall/TCP logs |

Inspect **both ends** wherever possible. Capturing at Firewall A proves only what A saw on one leg—**never proving packets failed to reach the server** or that the server stayed silent.

### Step 4. Compare Intended vs Active Routing

On each key router/firewall, check:

- **RIB/FIB** and longest-prefix match in both directions.
- **Policy-based routing**, VRFs, route leaking, interfaces, and next hops.
- ECMP next hops and flow distribution; post-failover route shifts.
- Pre/post-policy NAT and where mappings reside.
- BGP/IGP updates, neighbor states, and convergence timers.
- Strict/loose uRPF/source ACLs; which packets drop on which interfaces.
- Alternate paths like VPNs, private endpoints, proxies, cloud routing, and IPv6.

**RIB does not reveal full data-plane behavior**: PBR, hardware FIBs, offloads, session pinning, or software bugs can diverge from RIB assumptions. Verify platform counters, logs, and captures.

### Step 5. Inspect Firewall/NAT/IPS State

Inspect session lookups, rule IDs, NAT translations, and drop/invalid counters on **both appliances**. A sound evidence-backed conclusion reads:

> "SYN traversed FW-A creating session/NAT state on A; server SYN-ACK returned through FW-B, which lacked matching state and logged an out-of-state drop. Return routing to the client currently prefers FW-B following a recent routing edit."

This is a **structured evidence-based scenario**, not guesswork from one log line.

### Step 6. Evaluate Remediation and Rollback

Pick the smallest edit restoring **intended paths and security policies**; identify approvers, config/route diffs, impacted services, ALLOW/DENY test cases, and rollback mechanics. Avoid flipping multiple routing policies simultaneously when staged validation is possible.

### Step 7. Post-Fix Verification

Test **new connections, long-lived flows, TCP/UDP, DNS, VPNs, IPv4/IPv6**, pre/post-HA sessions, and monitoring. Archive **evidence that valid flows succeed while unauthorized flows stay blocked**. If keeping intentional asymmetry, document rationale and residual risk.

## 15. Observation Tools and Inference Limits

No single command proves complete bidirectional paths. Tools below are **authorized observation suggestions**, never instructions to probe external assets.

| Tool / Data | Reveals | Limitation |
| --- | --- | --- |
| **Route table/FIB** | Intended next hop for destination | Does not prove real packet branch under PBR/ECMP/offload |
| **PBR/VRF policy** | Route selection by source, interface, or policy | Requires exact rule order/priority on target gear |
| **Traceroute / tracepath / mtr** | Hops replying to probes outbound | ICMP/UDP/TCP probes may differ from app paths; hops may stay silent |
| **Ping** | Basic ICMP reachability | Never proves TCP/UDP, TLS, or stateful sessions work |
| **Packet capture/tcpdump/Wireshark** | Exact packets seen at one capture point | Sees only traffic crossing that point; requires authorization |
| **Firewall session/NAT logs** | Session owner, translations, drop reasons | Naming varies by vendor; subject to sampling/timeouts |
| **VPC/NSG/flow logs** | Cloud flow metadata | Normally lacks payload; sampling and scope limits apply |
| **BGP/OSPF telemetry** | Neighbors, route shifts, next hops | Control-plane state misses data-plane policies |
| **Application traces** | Request/response health, latency, backend errors | May not pinpoint where packets dropped |
| **IDS/IPS metrics** | Stream reassembly, invalid sessions, drops | Alerts depend on placement/coverage, not ground truth |

### 15.1. Linux Route Observation Examples

Strictly for **learning to interpret outputs** on authorized hosts:

~~~sh
# Local interfaces and IP addresses
ip -br addr

# Routes in active main routing table
ip route show

# Policy routing rules and all tables
ip rule show
ip route show table all

# Local route query to a documentation IP from valid host source
ip route get 192.0.2.20

# View TCP sockets on host
ss -tn
~~~

**Never mistake a Linux host's output for the remote firewall's routes.** `ip route get` simulates local host forwarding only; check downstream routers/cloud tables for PBR or external forwarding. Captures like `tcpdump` can expose sensitive data—scope strictly to authorized interfaces, filters, windows, and retention rules.

### 15.2. Why Can Traceroute Mislead?

- Probes and app traffic often differ in **source/destination ports, protocol, or DSCP**, altering ECMP hashes or PBR.
- Intermediate routers rate-limit or suppress ICMP TTL-exceeded replies.
- NAT, tunnels, MPLS, overlays, and load balancers conceal hops.
- Measured path A → B reveals nothing about **B → A**.
- Paths can shift mid-trace, especially during link flapping.

Compare using **probes matching app traits** from **both directions** where authorized. Corroborate traceroute with **FIB/PBR, firewall state, packet/flow logs, and timestamps**.

## 16. Offline Python Modeling: Flagging Flows Needing Review

This script uses **simulated data**, transmits no packets, alters no routes, and touches no devices. It identifies flows crossing **two independent stateful firewalls** and flags whether state sharing has been verified.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class ObservedFlow:
    name: str
    forward_fw: str
    return_fw: str
    stateful: bool
    shared_state_verified: bool
    nat_on_forward: bool
    nat_mapping_verified: bool


def assess(flow: ObservedFlow) -> dict:
    """Does not decide ALLOW/DENY; flags review requirements only."""
    split_device = flow.forward_fw != flow.return_fw
    session_risk = (
        split_device and flow.stateful
        and not flow.shared_state_verified
    )
    nat_risk = (
        split_device and flow.nat_on_forward
        and not flow.nat_mapping_verified
    )
    return {
        "flow": flow.name,
        "path_asymmetric_at_firewall": split_device,
        "needs_session_review": session_risk,
        "needs_nat_review": nat_risk,
    }


cases = [
    ObservedFlow("same-firewall", "fw-a", "fw-a", True, False,
                 True, False),
    ObservedFlow("split-unsynced", "fw-a", "fw-b", True, False,
                 True, False),
    ObservedFlow("split-synced", "fw-a", "fw-b", True, True,
                 True, True),
    ObservedFlow("stateless-paths", "acl-a", "acl-b", False, False,
                 False, False),
]

for flow in cases:
    result = assess(flow)
    print(
        result["flow"],
        "asym=", result["path_asymmetric_at_firewall"],
        "session_review=", result["needs_session_review"],
        "nat_review=", result["needs_nat_review"],
    )

assert assess(cases[1])["needs_session_review"] is True
assert assess(cases[2])["needs_nat_review"] is False
~~~

Expected output:

~~~text
same-firewall asym= False session_review= False nat_review= False
split-unsynced asym= True session_review= True nat_review= True
split-synced asym= True session_review= False nat_review= False
stateless-paths asym= True session_review= False nat_review= False
~~~

**Important limitations:**

- **shared_state_verified=True** and **nat_mapping_verified=True** are strictly **lab input assumptions**, never proving a vendor preserves all TCP/VPN/TLS/IPS sessions.
- Asymmetry can exist **between routers or sensors** even when both directions cross the same firewall; this snippet models only firewall checkpoints.
- Non-NAT flows can still be blocked by routing/uRPF/firewall policies; **False** means *no risk triggered under these rules*, never absolute safety.
- Stateless ACLs still require **explicit rules in both directions** rather than assuming stateless means permitted.
- Never use this snippet to auto-modify production configs; combine architecture review, testing, and live logs.

### Extension Exercises

1. Add `route_change_timestamp` and flag flows shifting paths after failover.
2. Add `rpf_mode` and `reverse_egress_interface` to model why strict uRPF drops valid sources.
3. Split **session sync** and **VPN SA sync** into separate fields rather than merging protocols into one boolean.
4. Add per-branch sensors and report which sensor lacks return telemetry.
5. Output only structured **triage tickets** (flow ID, timestamp, reason) without touching firewall/routing configs.

## 17. Threat Modeling and Trust Boundaries

Asymmetric routing is a **structural signal**: whenever packets diverge from expected paths, mandatory firewall/IPS/logging checkpoints risk being skipped or starved of context.

| Threat / Failure Scenario | Condition | Risk | Controls |
| --- | --- | --- | --- |
| **Return path bypasses firewall** | Return route skips mandatory firewall | One direction avoids intended security policy/inspection | Enforce security chokepoints on every path; test both directions |
| **Stateful session drop** | Reply hits different firewall lacking state | Lost TCP/UDP sessions, service outage | Symmetric routing/flow steering or supported HA sync |
| **NAT state unavailable** | Reply hits node lacking translation | Broken NAT/PAT lookup, timeouts | Verified mapping sync or steer replies to NAT owner |
| **Strict uRPF false drop** | Reverse best path differs from ingress interface | Legitimate traffic dropped as spoofed | Match anti-spoofing to topology: source ACLs, feasible/loose where suitable |
| **Source spoofing accepted** | Over-relaxing uRPF/ACLs to fix errors | Spoofed packets enter network | Per-peer/customer ingress source validation, logs, reviews |
| **NIDS sees forward only** | Sensor placed on outbound leg alone | False negatives, broken stream context | Capture both legs or correlate multi-point feeds |
| **IPS state bypass/fail-open** | Emergency bypass disables inspection | Traffic escapes inspection | Change governance, monitoring, rollback, DENY checks |
| **Inter-VRF route leak** | Transit/peering opens unintended path | Dev/guest reaches Prod/management | VRF isolation, route filtering, firewall zones, IAM |
| **Failover split-brain** | Multiple active nodes, routing diverges | Wrong-node delivery, duplicate VIP/MAC, split state | Platform election/fencing, HA health checks, drills |
| **Cloud AZ appliance bypass** | Route table attached to wrong subnet/AZ | Traffic skips firewall inspection | IaC validation, effective-route audits, flow logs, canaries |

### 17.1. Separating Availability from Security

A network engineer might focus on "getting TCP handshakes working." A security engineer must also ensure:

- Both requests and replies still cross **mandatory enforcement points**.
- No **allow-any**, **fail-open**, or indefinite "accept invalid state" workarounds are left enabled.
- Prod/Dev, management, VPN, and sensitive data segmentation retains **least privilege**.
- Logs, NAT mappings, and session records remain sufficient for forensics.
- Fixing a return path never opens **unauthorized forward reachability** on another leg.

A fix succeeds only when **both availability and security intent** hold.

## 18. Case Study 1: ECMP Across Two Firewalls Breaks TCP Handshakes

**Fictional lab context:** an organization places router R1 on the client side and R2 on the server side, bridged by two standalone stateful firewalls **FW-A** and **FW-B** via two ECMP next hops with no clustering or session sync between them.

~~~mermaid
flowchart LR
    C["Client 10.10.10.10"] --> R1["Router R1"]
    R1 -->|"SYN picks A"| A["FW-A"]
    R1 -. "Other branch" .-> B["FW-B"]
    A --> R2["Router R2"]
    B --> R2
    R2 --> S["Server 192.0.2.20"]
    S -->|"SYN-ACK"| R2
    R2 -->|"Return picks B"| B
    B --> R1
~~~

### 18.1. Symptoms and Observations

| Evidence | Fictional Observation | Interpretation |
| --- | --- | --- |
| Client capture | SYN retransmissions, no valid SYN-ACK | TCP handshake stalls |
| FW-A session log | Shows SYN and new session state | Forward flow crossed FW-A |
| FW-B drop log | SYN-ACK arrives, logged "no session" | Return flow crossed FW-B |
| Router R1/FIB | Flow hashes to FW-A | Forward ECMP pick |
| Router R2/FIB | Return flow hashes to FW-B | Return ECMP pick |
| App server log | Sees TCP SYN, emits SYN-ACK | Server responded; fault sits on return leg |

**Diagnosis:** **asymmetry across standalone stateful firewalls**, not merely differing intermediate routers. FW-B lacks state and drops replies per policy—mechanistically explaining the symptom.

### 18.2. Remediation Options

**Option A — Enforce path symmetry:** apply approved route/ECMP/flow-steering edits so both directions hit one firewall; verify prefixes, failover behavior, and capacity.

**Option B — Deploy truly supported HA/clustering:** only where vendor supports state/NAT ownership sync or flow redirection for target protocols, verified in testing. Never flip a "sync" toggle and assume all sessions survive automatically.

**Option C — Re-architect around explicit zone chokepoints:** enforce clear firewall choke points, removing uncontrolled parallel routes. Adds structure at the cost of flexibility, easing audits.

**Not recommended:** permitting all out-of-state packets on FW-B, disabling stateful inspection, or opening ALLOW any-any as a "quick fix." That guts core firewall protection.

### 18.3. Minimum Regression Tests

- Permitted **TCP/443** works across varied source ports and after route recalculations.
- Prohibited **TCP/22** stays blocked on both FW-A and FW-B.
- NAT mappings (if used) never migrate onto nodes lacking state.
- Existing and new connections tested separately during failover.
- NIDS/IPS maintains designed flow visibility.
- No **route loops, ECMP oscillation, or abnormal firewall invalid-session spikes**.

## 19. Case Study 2: Dual ISP and Strict uRPF Drop Valid Traffic

**Fictional lab context:** an organization uses ISP-A and ISP-B with strict uRPF on both uplinks. Due to external inbound BGP policies, a partner at **203.0.113.20** arrives on ISP-B while the org's best return route exits ISP-A.

~~~text
Partner 203.0.113.20
            |
Internet BGP domain
          /   \
      ISP-A   ISP-B
       ^        |
       |        v
 Reverse best   Incoming legitimate packet
 path -> A      through B
          \    /
       Border router
        strict uRPF
~~~

### 19.1. Why Isn't This Proof of Spoofing?

The source IP can be completely authentic while external networks choose a different ingress ISP than your outbound ISP. **Strict uRPF** drops the packet on an interface mismatch, not proof of forged source IPs.

### 19.2. Investigation and Mitigation

1. Confirm **partner origin and app flows** via trusted logs rather than a single packet header.
2. Inspect **route/FIB to the source IP** and ingress interface on the exact device.
3. Check **uRPF drop counters** and ISP-B ingress source validation.
4. Confirm whether multi-homing intentionally causes asymmetry or reflects route drift.
5. To accommodate valid multi-homing, evaluate **per-peer/prefix source ACLs**, feasible-path, or loose uRPF per device support and risk policy while retaining anti-spoofing safeguards.
6. Test both valid traffic across ISP-A/B and out-of-scope source IPs inside an **authorized lab or test harness**—never craft spoofed packets on the Internet.
7. Document changes, owners, pre/post counters, and review dates.

**Lesson:** never equate "uRPF drop equals attack," nor strip all source validation solely because multi-homing exhibits asymmetry.

## 20. Selecting Design and Remediation Approaches

### 20.1. Decision Matrix

| Approach | When Suitable | Trade-Offs & Prerequisites |
| --- | --- | --- |
| **Symmetric routing via same stateful firewall** | Both legs need shared session/NAT/inspection | Verify failover routes, headroom, redundancy |
| **Flow affinity/stickiness** | Load balancer/ECMP offers coordination | Hash stability, flow ownership, health checks |
| **Vendor-supported stateful HA/cluster** | Multi-node capacity requiring session survival | Session/NAT/VPN sync limits; lab-verify |
| **Tightly scoped stateless ACLs** | Stateless protocols/boundaries permit it | Bidirectional rules risk overly wide return permits |
| **SNAT at proxy/load balancer** | Need return via middlebox and accept IP rewrite | Hides client IP from apps, NAT capacity, audit needs |
| **Tune uRPF/source validation** | Multi-homing triggers strict uRPF false drops | Preserve anti-spoofing; verify prefixes/sources |
| **Adjust PBR/VRF/route leaks** | Traffic leaks across zones or default overrides path | Broad impact; test full prefix set |
| **Expand packet/flow visibility** | Intentional asymmetry leaves NIDS one-sided | Sensor/correlation cost and telemetry security |
| **Insert controlled proxy/security gateway** | Must enforce auth/inspection at chokepoint | Added latency, capacity, HA, and dependency |
| **Private service access over L3 mesh** | Need tight Prod/Dev/cloud isolation | Identity, DNS, and API governance overhead |

### 20.2. Safe Change Process

~~~mermaid
flowchart TB
    A["Confirm 5-tuple, timestamp, owner"] --> B["Map forward and return paths"]
    B --> C["Check state/NAT/uRPF/inspection"]
    C --> D{"Intentional asymmetry?"}
    D -- "No" --> E["Fix route/PBR/VRF at root source"]
    D -- "Yes" --> F["Design flow ownership / security parity"]
    E --> G["Review policy, blast radius, rollback"]
    F --> G
    G --> H["Lab/canary + ALLOW/DENY regression"]
    H --> I["Approved deployment"]
    I --> J["Readback/flow logs/application SLIs"]
~~~

**Never "get pings working" by slapping in broad tunnels or routes.** Before editing, review **trust boundaries, address families, IPAM, VPN selectors, NAT rule order, firewall policies, and backup link capacity**.

### 20.3. Specific Rollback Requirements

Change records should specify:

~~~text
CHANGE ID:          CHG-EXAMPLE
OWNER / APPROVER:   Network + Security
SYMPTOM:            SYN-ACK dropped on FW-B, no corresponding session
EVIDENCE:           Flow 5-tuple, route snapshots and firewall logs
DESIRED PATH:       Both directions traverse state owner as designed
CHANGE SCOPE:       Specific route/PBR/ECMP group and affected prefixes
PRE-CHANGE:         Effective route, NAT policy, security posture
VALIDATION:         Approved ALLOW and DENY test matrix
ROLLBACK TRIGGER:   New drops, route leak, application impact or bypass
ROLLBACK METHOD:    Restore approved prior route/policy and verify
READBACK:           Both directions, session/NAT and application health
~~~

**Avoid changing routes, NAT, and firewall rules simultaneously** when root causes can be isolated and verified incrementally. If multi-component edits are unavoidable, document ordering and dependencies to prevent unsafe intermediate states.

## 21. Asymmetric Routing Test Matrix

Cases below target **labs, staging, or authorized change windows**; never spoof sources, cut links, or alter public BGP without authority.

| Test ID | Scenario | Expectation / Evidence |
| --- | --- | --- |
| AR-01 | TCP/443 forward & return via same stateful FW | App succeeds; session/NAT accurate |
| AR-02 | TCP/443 forward FW-A, return independent FW-B | Out-of-state risk detected and verified via logs, not guessed |
| AR-03 | TCP/443 across supported state-synced HA pair | Sessions behave per vendor limits; reconnects measured |
| AR-04 | TCP/22 from unauthorized zone | **DENY** on every path and post-failover |
| AR-05 | Approved UDP service | Return path honored within product state/timeouts |
| AR-06 | NAT/PAT mapped on one node, reply hits another | Mapping mismatch detected or verified sync handles it |
| AR-07 | ECMP across varied source/dest ports | No random drops from hash/path mismatch |
| AR-08 | ECMP next hop removed in lab | Flows shift per policy; session loss measured |
| AR-09 | BGP path shifts under simulated failover | Bidirectional convergence without loops/blackholes |
| AR-10 | Strict uRPF in multi-homed network | No false drops for approved multi-homed sources |
| AR-11 | Out-of-scope ingress source IP in lab | Anti-spoofing policy blocks per design |
| AR-12 | SD-WAN switches to backup tunnel | VPN selectors, routes, state, and apps hold |
| AR-13 | Cloud subnet/AZ route table edit | Return traverses right firewall/endpoint without zone bypass |
| AR-14 | Kubernetes/CNI Pod/Service egress via gateway | Outer/inner/NAT observed cleanly and policy enforced |
| AR-15 | IPv6 traffic between sites | No IPv6 path bypassing IPv4-designed controls |
| AR-16 | NIDS seeing forward only, then add return sensor | Improved coverage/correlation without broken stream state |
| AR-17 | DNS request/reply take separate paths | Resolver succeeds; flow/log telemetry reconciles |
| AR-18 | DDoS scrubbing alters inbound route | Return path, MTU, VPN, and inspection remain intact |
| AR-19 | App finishes TCP handshake yet fails TLS/HTTP | Telemetry separates routing from app faults |
| AR-20 | Rollback bad route/PBR edit | Restores prior path/policy leaving no broad exceptions |

### 21.1. What to Record per Test

A test record should capture:

~~~text
Test ID:
Service / environment / VRF:
Timestamp UTC:
Source IP:port / destination IP:port / protocol:
Forward path observations:
Return path observations:
NAT and session owner:
Expected ALLOW/DENY:
Actual decision + device/rule ID:
Application outcome:
Monitoring/IDS visibility:
Owner / approval:
Rollback or next action:
~~~

**Proving "the app works" and "the security path is right" are separate checks.** A flow may succeed precisely because it bypassed a firewall, so both must pass.

## 22. Continuous Monitoring and Detecting Asymmetric Shifts

| Observation Group | Signals | Meaning |
| --- | --- | --- |
| **Firewall state** | Invalid/no-session drops by zone, interface, 5-tuple | Possible asymmetry, timeouts, or policy errors |
| **NAT/PAT** | Translation misses, stale mappings, port allocation errors | Replies hitting wrong node or expired state |
| **Routing** | BGP/OSPF edits, ECMP membership, next-hop flaps | Path shifted before apps recovered |
| **HA** | Role flips, state-sync backlog, peer health | Replies hitting unsynced nodes |
| **uRPF** | Drops by ingress interface and source prefix | Spoofing attempts or multi-homed false drops |
| **VPN/SD-WAN** | Tunnel states, SAs, path quality, failover counters | Directions steered differently |
| **NIDS/IPS** | One-sided flows, stream-reassembly gaps, drops | Sensors missing one direction/data |
| **Cloud** | Effective routes, route-table edits, gateway attachments | Risk of inspection bypass or AZ mismatch |
| **Application SLIs** | TCP handshake failures, 5xx, latency, reconnects | End-user impact |
| **Governance** | Route/PBR/VRF/NAT audit logs and owners | Tracking drift and change approvals |

Even valid route changes warrant monitoring whenever **adding ISPs, sites, peerings, tenants, transit hubs, VPNs, or IPv6**. Re-run **ALLOW/DENY regressions** after major edits, as new routes quietly open inspection bypasses.

### 22.1. Baseline-Driven Thresholds

Never apply a universal static threshold like "10 invalid packets/sec means attack" across all firewalls. Account for:

- Workloads dominated by short-lived flows vs long-lived TCP.
- Post-failover windows vs steady state.
- Stateless/pseudo-stateful ICMP/UDP vs TCP.
- Sensor packet drops, link loss, or short session timeouts.
- Whether events cluster on one source/route vs globally.

Good detection pairs **invalid-to-total session ratios**, recent route shifts, SYN/SYN-ACK parity across sensors, NAT ownership, and app impact.

## 23. Common Misconceptions

| Mistake | Accurate Understanding |
| --- | --- |
| "Asymmetric routing means the network is under attack." | Divergent bidirectional IP paths can be completely normal. |
| "Having a route to destination guarantees TCP works." | Firewall state, NAT, return routes, DNS, TLS, and apps still govern success. |
| "One traceroute proves both directions' paths." | Probes show outbound only and may diverge from app flows. |
| "Per-flow ECMP always keeps request and reply on one firewall." | Hashes/paths differ on opposite ends; enforce explicit symmetry/ownership. |
| "Two same-vendor firewalls share session state automatically." | Requires supported, properly configured, and tested HA/clustering. |
| "State sync preserves every TCP/VPN/IPS session seamlessly." | Depends on state type, OS version, ownership, and sync timing. |
| "NAT fixes any asymmetry cleanly." | Adds mapping state, hides true source IPs, and risks port limits. |
| "Allowing invalid packets fixes the problem." | Undermines stateful defense; fix routing or use approved mechanisms. |
| "Strict uRPF drops prove spoofed traffic." | Multi-homing creates valid paths diverging from reverse best paths. |
| "Loose uRPF stops all source spoofing." | Default routes and broad tables weaken checks. |
| "If IDS stays silent, no malicious traffic passed." | Sensors may see one leg only, drop packets, or see encrypted flows. |
| "Disabling IPS to avoid drops optimizes security." | Removes mandatory inspection; assess risk/policy properly. |
| "Firewall HA active means traffic converged." | Routers, ARP/ND, NAT, VPNs, and apps may still be converging. |
| "Cloud route tables are identical across subnets." | Every subnet/AZ/attachment can differ in routes and policies. |
| "Fixing the outbound route eliminates checking return routes." | Return paths frequently cause drops or bypasses themselves. |

## 24. Self-Check Questions and Architecture Exercise

1. **What is asymmetric routing?** Forward and return traffic of a communication follow different paths/devices.
2. **Is it always an error?** No. It becomes an issue when violating state, NAT, enforcement, or performance requirements.
3. **Why might FW-B drop SYN-ACK when SYN crossed FW-A?** FW-B lacks matching session state and treats the reply as invalid/out-of-state.
4. **Does per-flow ECMP guarantee both directions hit one firewall?** No; opposite routers can compute different hashes/next hops.
5. **Why does PAT break easily if replies hit the wrong node?** The public-to-private IP/port mapping may reside solely on the node that built the translation.
6. **When can strict uRPF drop legitimate traffic?** When packets enter an interface other than the one the FIB picks to route back to the source.
7. **Is loose uRPF complete anti-spoofing protection?** No; it checks only whether a route to the source exists per mode, proving weaker than strict and vulnerable to default routes.
8. **Can BGP LOCAL_PREF force external peers to return traffic via the same ISP?** No; it primarily governs outbound path selection inside the local AS.
9. **If NIDS A sees HTTP requests without responses, can you conclude the server never replied?** No; responses may cross another branch or the sensor dropped packets.
10. **Why test after HA failover?** Routes and session/NAT ownership can shift, causing drops or policy bypasses.
11. **Does cloud SG/NSG/ACL config guarantee traffic traverses a firewall?** No; verify effective routes and insertion points.
12. **How do you prove a fix succeeded?** Bidirectional path evidence, restored valid connectivity, preserved DENY enforcement, and intact monitoring coverage.

### Scenario Exercise

A hybrid architecture links a datacenter and cloud via two paths: a private circuit and an IPsec VPN. At the datacenter, cloud-bound traffic goes through **FW-A** via PBR; in the cloud, replies prefer the VPN and hit an independent **FW-B**. Apps report TCP handshake timeouts while NIDS on FW-A sees zero responses.

Tasks:

1. Diagram **forward/return** flows and pinpoint exactly where paths diverge.
2. Build a table of **5-tuple, VRF, route/PBR, NAT, and session owner** across both checkpoints.
3. Propose three alternative hypotheses for timeouts besides asymmetric routing, with distinguishing evidence.
4. Pick two fixes (e.g., route symmetry or product-supported clustering/flow ownership) and compare risks.
5. Evaluate strict uRPF on both WAN links and how valid sources risk false drops.
6. Design **at least 10 regression tests**, covering TCP/443 ALLOW, SSH DENY, VPN failover, route convergence, and NIDS coverage.
7. Outline change approval, rollback, SLI checks, and incident-closure criteria.

## 25. Asymmetric Routing Review Checklist

- [ ] Identified flow **source/destination IP:port, protocol, timestamp, VRF, and NAT context**?
- [ ] Collected evidence for **both** forward and return paths across key checkpoints?
- [ ] Checked FIB, policy-based routing, routing domains, and ECMP at both ends?
- [ ] Reviewed recent BGP/OSPF updates, route preferences, and HA events?
- [ ] Stateful firewalls receiving traffic hold session state or supported ownership handling?
- [ ] NAT/PAT mappings remain valid on the device processing replies?
- [ ] Separated stateless ACLs from stateful inspection when analyzing return flows?
- [ ] IPS/TLS/VPN/user-identity profiles stay enforced on backup nodes/paths?
- [ ] Strict/loose uRPF and source ACLs match multi-homing while preserving anti-spoofing?
- [ ] NIDS/flow monitors see full traffic or have documented blind spots?
- [ ] Verified cloud AZs, transit gateways, VPCs/VNets, private endpoints, and IPv6?
- [ ] Audited tunnel selectors, NAT exemptions, and bidirectional SD-WAN steering?
- [ ] Confirmed no route leaks or firewall bypasses across Dev/Prod/Management?
- [ ] Corroborated traceroute/ping against logs/captures/routes at exact points?
- [ ] Remediation approved, tightly scoped, owned, and rollback-ready?
- [ ] Verified both **valid ALLOW and mandatory DENY** flows pre/post-change?
- [ ] Tracked metrics for invalid sessions, NAT failures, route edits, and app SLIs?
- [ ] Updated runbooks, network topologies, change histories, and monitoring post-fix?

**Conclusion:** asymmetric routing is not inherently a fault; it is an everyday reality across networks with multiple routers, ISPs, ECMP, tunnels, and cloud connectivity. Security risks emerge when **paths misalign with session-state holders, NAT mappings, anti-spoofing rules, or mandatory checkpoints**. Handle it cleanly by **observing both directions, verifying active forwarding and session state, picking sound architectural controls**, and proving via tests that **authorized services work while unauthorized access stays blocked**.
