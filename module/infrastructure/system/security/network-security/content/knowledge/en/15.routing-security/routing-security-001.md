# Static and Dynamic Routing: Routing Fundamentals and Path Security

## 1. Why Does Routing Affect Network Security?

**Routing** determines which interface and next-hop router an IP packet should use to reach its destination network. While a firewall answers the question **which flows are permitted**, routing helps answer **which components those flows traverse**. A network segmentation architecture can have very strict deny rules on the firewall and still be bypassed if a backup path, a more-specific route, or a policy route directs traffic onto another branch.

The two fundamental methods are:

- **Static routing:** routes are configured by an administrator or configuration management system rather than learned dynamically from a routing protocol.
- **Dynamic routing:** routers learn, exchange, or withdraw reachability information through protocols such as **OSPF, IS-IS, or BGP**, according to algorithms and policies.

One should not conclude that static routing is always secure or dynamic routing is always risky. Static routing is straightforward on small topologies but hard to maintain when many paths change; dynamic routing supports convergence during network changes but requires protecting the **control plane, neighbors, prefixes, and import/export policies**.

In the **SECURITY_NETWORK_SECURITY** module, routing connects directly with network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, cloud networking, and connection authentication. The actual packet path must align with the approved security architecture.

### Learning Objectives

After this lesson, learners can:

1. Distinguish static and dynamic routing by how routes are learned, convergence, scale, administration, and risk.
2. Explain prefix, next hop, RIB, FIB, longest prefix match, metric, preference, ECMP, and VRF.
3. Identify the roles of OSPF, IS-IS, and BGP, without confusing BGP policy with IGP metrics.
4. Model route injection, route hijack/leak, blackhole, routing loop, and security-policy bypass.
5. Apply control layers: neighbor authentication, route filtering, RPKI origin validation, and management-plane hardening.
6. Write positive/negative test suites before and after route changes, including failover, IPv6, and return paths.

> **Safety scope:** use private addresses and documentation IP ranges in examples. Example commands prioritize **read-only** operations; modifying static routes, OSPF/BGP, firewalls, or NAT on real devices must follow an approved change with a rollback plan and an operator overseeing it.

## 2. Core Concepts Before Route Selection

| Term | Explanation | Example |
|---|---|---|
| **Prefix** | Destination network defined by address and prefix length | 10.30.10.0/24; 2001:db8:30::/48 |
| **Next hop** | Next router to forward the packet to | 10.0.12.2 |
| **Outgoing interface** | Interface used to forward the packet | eth1, VLAN, tunnel |
| **RIB** | Routing Information Base: candidate/selected routes managed by the routing OS | Connected, static, learned |
| **FIB** | Forwarding Information Base: forwarding data used by the data plane | Prefix → next hop |
| **Longest prefix match** | Prefers the most specific prefix matching the destination address in the active table | /24 before /16 before /0 |
| **Metric** | Path selection cost/attribute as defined by the protocol | OSPF cost; RIP hop count |
| **Administrative distance/preference** | Priority among competing route sources for the same prefix, platform-dependent | Static vs OSPF |
| **Default route** | Route used when no more-specific prefix matches | 0.0.0.0/0; ::/0 |
| **ECMP** | Multiple paths considered equal-cost are used simultaneously | Two next hops to the same network |
| **VRF** | Logically separated routing tables on the same system | PROD, MGMT, GUEST |

**RIB is not synonymous with FIB.** A router may receive many routes but only installs selected and valid routes into the data plane. When BGP receives a prefix from a neighbor, one cannot conclude that the router is already forwarding packets via that prefix; you must inspect the **accepted/selected route, next-hop reachability, FIB, and policies**.

### 2.1. The Three Planes of a Network System

~~~mermaid
flowchart TD
    M["Management plane: configuration, SSH, API, IAM"] --> C["Control plane: static policy, OSPF/BGP, RIB"]
    N["Neighbor / routing updates"] --> C
    C --> F["FIB / Forwarding"]
    P["Incoming packet"] --> F
    F --> D["Next hop / interface"]
    S["ACL / Firewall / NAT / PBR / VRF"] -. "Affects path and permissions" .-> D
~~~

- The **Management plane** is where configuration operations and administrative privileges are managed.
- The **Control plane** learns, computes, and selects routes.
- The **Data plane** forwards packets according to the FIB along with active processing rules.

Privileges to modify routes on the management plane can affect traffic paths and security policies across both of the other planes. Therefore, routing security is not merely enabling authentication for OSPF or BGP.

### 2.2. Longest Prefix Match Differs from Administrative Preference

Suppose the FIB contains:

~~~text
Destination       Next hop       Meaning
10.30.0.0/16      10.0.12.2      General DATA zone
10.30.10.0/24     10.0.13.2      Dedicated database
0.0.0.0/0         10.0.1.1       Default
~~~

A packet to **10.30.10.15** selects the **/24 route**, assuming all three routes are valid and in the same table/VRF being evaluated. A static /32 or /24 can divert traffic away from the intended firewall path even though the broader /16 route still exists.

**Administrative distance/preference** is typically used to decide among route sources for the **same prefix**. It does not make a static default route /0 beat an OSPF /24 when the more-specific /24 is present in the FIB. OSPF metric, BGP local preference, and administrative distance are also **not on the same scale**.

## 3. Static Routing: Explicit Configuration, Requires Lifecycle Governance

### 3.1. How Static Routes Work

A static route declares a prefix and a next hop or interface. Pseudocode:

~~~text
Router R1:
    10.30.10.0/24 -> next hop 10.0.12.2
    0.0.0.0/0     -> next hop 10.0.1.1

Router R2:
    10.10.10.0/24 -> next hop 10.0.12.1
~~~

If APP behind R1 wants to reach DATA via R2, it needs the forward path, the **return route**, firewall rules, and the destination service. A static route **is not an access-allow rule**; USER and APP may both have a route to DATA while only APP is permitted to connect to a specific database port.

### 3.2. Variants

| Type | Purpose | Risk |
|---|---|---|
| Host route /32 or /128 | Specifies a path to a single host | More-specific route can bypass policy |
| Network route | Routes a subnet | Needs updating when topology changes |
| Default route /0 | Catch-all exit path | Can send sensitive traffic out the wrong uplink |
| Summary route | Aggregates multiple prefixes | Can blackhole nonexistent subnetworks |
| Floating static | Backup with lower priority than the primary route | Backup only surfaces when the primary route is no longer selected |
| Tracked static | Ties route state to a health/tracking mechanism | Mis-scoped or overly sensitive probes cause erroneous path switches |
| Discard/blackhole route | Intentionally drops traffic to a prefix | Misconfiguration breaks legitimate connectivity |

On many routers, a **smaller administrative distance number is preferred**; therefore, a floating static used as backup is usually assigned a **higher number** than the primary route for the same prefix. Default values, syntax, and how the primary route is withdrawn depend on the platform.

### 3.3. Advantages

- Predictable on small or stub networks.
- No need to maintain routing protocol adjacencies on unnecessary links.
- Well-suited for default routes, fixed paths, and tightly reviewed routes.
- Audit-friendly if configurations are managed under version control with clear ownership.

### 3.4. Limitations

- A directly connected link staying up while upstream fails can leave a route **pointing into a blackhole**.
- Manual updates across many routers easily create **configuration drift**.
- IP renumbering, VPNs, cloud peering, route aggregation, or firewall changes can leave stale routes behind.
- Floating/backup routes do not automatically guarantee **equivalent security** to the primary path.
- An incorrect /32, /24, or /0 static route can create a bypass around a security boundary.

## 4. Dynamic Routing: Neighbors, Updates, and Convergence

**Dynamic routing** uses protocols to exchange reachability or link-state information among authorized devices. When a link or router changes, routers update their databases/routing information and may select a new path. The process of reaching a stable routing state is called **convergence**.

~~~mermaid
flowchart LR
    R1["R1 / APP"] <-->|"Routing updates"| R2["R2 / Core"]
    R2 <-->|"Routing updates"| R3["R3 / DATA"]
    R2 <-->|"Backup routing updates"| R4["R4 / DR"]
    R1 -. "Packet per FIB" .-> R2
    R2 -. "Packet per FIB" .-> R3
~~~

**Routing updates belong to the control plane**, not the application flows moving between subnets. Accepting a router as a neighbor grants it the ability to supply information that influences paths. You must define who is allowed to become a neighbor and which prefixes are authorized to be advertised.

### 4.1. Typical Protocols

| Protocol | Model and Role | Security Concerns |
|---|---|---|
| **OSPFv2** | Link-state IGP for IPv4, area-based design | Neighbors, LSAs, interface protection, and route redistribution |
| **OSPFv3** | Link-state for IPv6 and address families depending on implementation | Neighbor scoping and corresponding protection mechanisms |
| **IS-IS** | Link-state IGP, common in core/provider networks | Adjacency authentication, interface scoping, and inter-level leaking |
| **RIP/RIPng** | Distance-vector, poorly suited for large modern networks | False updates from untrusted sources, hop-count limits |
| **BGP** | Path-vector, policy-driven, between or within ASes | Peers, prefixes, import/export, route leaks, hijacks, RPKI |

An **IGP** handles routing within a single administrative domain. **eBGP** exchanges routes between autonomous systems, while **iBGP** distributes information inside an AS. BGP selects paths using attributes and policies; it does not simply pick the "shortest" path by router hop count.

### 4.2. What Are the Stages of Convergence?

1. Detecting link/neighbor failure via link state, hello/dead timers, **BFD**, or other health/tracking mechanisms.
2. Protocol withdrawal/exchange of topology or prefix information.
3. Router computation/route selection, followed by RIB/FIB updates.
4. Packets take the new path and applications recover if the new path has the necessary routes, firewall rules, NAT, and dependencies.

**Convergence time is not application RTO.** An Established BGP session or Full OSPF neighbor can still have wrong prefixes, an unsuitable next hop, or an asymmetric return path.

## 5. Comparing Static and Dynamic Routing

| Criterion | Static | Dynamic |
|---|---|---|
| How routes are formed | Direct configuration or IaC | Protocol + routing policy |
| Small-network management | Simple, easy to audit | Can be overly complex for the need |
| Large-network management | Labor-intensive, prone to drift | Scales well when properly designed |
| During failures | May require tracking or manual action | Has automatic detection and convergence mechanisms |
| Prominent attack surface | Management plane, wrong/stale static routes | Rogue peers, route injection/leak/hijack, policy errors |
| Forwarding enforcement | Selected path installed in FIB | Selected path also installed in FIB |
| Testing | Routes, next hops, trackers, reachability | Plus neighbors, received/selected/advertised, filters |
| Operations | Change control, owner, rollback | Change control plus protocol/peer protection |

An architecture may use a **static default** at a branch with few routers, **OSPF in the core**, and **BGP at the Internet edge or cloud interconnect**. The choice must be based on topology, rate of change, RTO, ability to protect neighbors, and security requirements.

## 6. Lab Model for Learning Routing and Segmentation

| Zone | Prefix | Role |
|---|---|---|
| USER | 10.10.10.0/24 | User endpoints |
| APP | 10.20.10.0/24 | APIs and applications |
| DATA | 10.30.10.0/24 | Databases |
| MGMT | 10.40.10.0/24 | Bastion, administration |
| DR | 10.80.10.0/24 | Disaster recovery site |

~~~mermaid
flowchart LR
    U["USER"] --> F["Segmentation FW"]
    A["APP"] --> F
    F --> R1["Core R1 / primary"]
    F -. "Backup path" .-> R2["Core R2"]
    R1 --> FD["DATA firewall"]
    R2 --> FD
    FD --> DB["DATA / DB"]
    R2 --> DR["DR site"]
    M["MGMT / bastion"] --> F
~~~

**Requirements:** APP → DATA TCP/5432 is permitted; USER → DATA TCP/5432 is blocked; MGMT is only reachable via an approved bastion. When R1 fails and R2 takes over, **both permitted flows and flows that must be blocked** must remain enforced. Routes via R2 must not bypass control points.

**Static option:** declare static routes and tracked/floating backups as needed. **Dynamic option:** OSPF exchanges routes among core routers; firewalls still enforce traffic controls for each security zone. This is an illustrative diagram, not a ready-to-apply configuration.

## 7. Longest Prefix, Metrics, and ECMP: Commonly Confused Cases

### 7.1. A More-Specific Route Changes the Security Path

~~~text
Prefix            Source       Next hop
10.30.0.0/16      OSPF         10.0.12.2   (path through firewall)
10.30.10.0/24     STATIC       10.0.13.2   (new path)
0.0.0.0/0         STATIC       10.0.1.1
~~~

Traffic to **10.30.10.15** follows the /24 prefix if it is validly installed. Testing must not merely verify that a /16 route "goes through the firewall": a more-specific route can send all packets destined for the DB down a different path.

### 7.2. Administrative Distance Differs from Metric

OSPF metric, BGP local preference, MED, and administrative preference **do not share a single scoring scale**. OSPF cost governs path selection within OSPF; BGP has its own best-path policy rules; the OS administrative preference typically arbitrates routes for the same prefix from different sources. Default values depend on the vendor—do not copy a single number across all systems.

### 7.3. ECMP and Asymmetric Routing

**ECMP (Equal-Cost Multi-Path)** can distribute flows across multiple equal-cost next hops. Hashing mechanisms, weights, and next-hop counts vary by device. Therefore:

- A packet capture on only one path can miss traffic traversing the other branch.
- Both branches must have required **firewall/IPS and logging**.
- Avoid having one branch allow USER to DATA while the other blocks it.
- Forward and return paths can differ; stateful firewalls, NAT, and session tracking can be disrupted.
- After failover, verify **applications and security boundaries**, not just route state.

## 8. Threats to Routing

### 8.1. Rogue Neighbors and Route Injection

If a router forms an adjacency or accepts routes from an unauthorized source, forged or erroneous control information can redirect traffic. Causes may include misconfiguration, a new device attached to a trusted segment, compromised admin credentials, or a compromised legitimate peer.

**Defenses:** run routing protocols only on intended interfaces; authenticate and restrict peers using supported mechanisms; filter prefixes; apply ACLs/control-plane protection and monitor for unexpected neighbors. **Neighbor authentication does not prevent errors where a legitimate neighbor advertises an incorrect prefix.**

### 8.2. Route Hijack

A **route hijack** occurs when unauthorized reachability information causes other networks to choose a path toward an unintended source. On the Internet BGP ecosystem, this may involve an unauthorized AS originating a prefix or advertising a more-specific prefix.

Consequences can include loss of connectivity, path diversion, traffic reaching an untrusted next hop, or service disruption. **An unusual AS_PATH change is an indicator to investigate**, not proof by itself of an attacker.

### 8.3. Route Leak

A **route leak** is the export/import of routes across routing relationships in violation of policy—for example, an AS accidentally advertising routes learned from one upstream to another upstream/peer, causing traffic detours or turning the AS into unintended transit.

Preventing route leaks requires **import/export policies aligned with peer relationships**, prefix/AS filtering, route limits, visibility into advertised prefixes, and supported peer-role mechanisms. **RPKI origin validation does not automatically prevent all route leaks.**

### 8.4. Blackholes and Routing Loops

- **Blackhole:** traffic to a prefix is dropped or cannot reach its destination due to a broken next hop, discard route, wrong route, or failed failover. Some blackholes are applied **intentionally** to mitigate DDoS impact; distinguish these from unintended outages.
- **Routing loop:** devices continuously forward packets between one another due to inconsistent routing information. IPv4 TTL or IPv6 Hop Limit prevents packets from circulating forever, yet loops still cause packet loss and bandwidth exhaustion.

### 8.5. Mis-Scoped Route Redistribution

Redistribution transfers route information from one source/protocol into another. Accidentally advertising a **default route, management prefixes, other tenant networks, or excessive connected routes** can cause devices to pick unintended paths. Restrict redistributed prefixes, attach ownership and route policies/tags, check for redistribution loops, and reconcile all downstream effects.

### 8.6. Management-Plane Compromise and Config Drift

A single wrong /32 static route, BGP export rule, or OSPF default injection can redirect traffic on a wide scale. Administrative accounts and automation require **MFA, least privilege, logging, version control, review, an independent management path, and rollback**. Periodically diff running/effective configurations against the approved baseline.

## 9. Protecting Static Routing

### 9.1. Inventory Governance

Each route needs a documented **prefix, VRF, next hop, interface, purpose, owner, ticket, primary/backup status, and review cadence**. Confirm that the forwarding path traverses required firewalls/IPS when policy mandates it.

### 9.2. Reviewing Default and Host Routes

A **0.0.0.0/0**, **::/0**, or specific /32 or /128 host route can impact many connections or reroute traffic for a critical asset. Before making changes:

1. Compute longest prefix match and same-prefix preference.
2. Check **policy-based routing (PBR)**, VRF, ECMP, and NAT.
3. Verify the **return path** route.
4. Confirm firewall, IDS/IPS, and audit logging are enforced on the intended path.
5. Test permitted and prohibited flows from the **correct source zones**.

### 9.3. Floating and Tracked Statics

A **floating static** is a backup route usually given a worse preference than the primary route for the same prefix. If the primary route remains installed even though the remote destination is unreachable, the backup may never be selected. A **tracking** mechanism can force route withdrawal or policy change when a health check fails.

**Do not treat an ICMP ping to the next hop as proof that the end-to-end application is healthy.** The gateway may answer pings while a link behind the gateway or the database is down. Health checks must reflect the failure scope you intend to detect and include reasonable anti-flapping damping.

### 9.4. Example Route Inventory Entry

~~~yaml
route_id: STATIC-DR-LAB-001
router: core-r1
vrf: PROD
destination: 10.80.10.0/24
next_hop: 10.0.12.2
role: backup
business_purpose: reach disaster-recovery subnet
owner: network-platform-team
change_reference: CHG-LAB-001
review_due: "2027-02-28"
expected_security_path: segmentation-firewall
validation:
  allowed_flow: APP-to-DR-approved-service
  denied_flow: GUEST-to-DR
  result: pending
~~~

These values are entirely **fictional**. An inventory record aids review and auditing, but it does not replace router configuration or test results.

## 10. Protecting OSPF and IS-IS

### 10.1. Allow Only Necessary Neighbors

For link-state IGPs:

- Enable adjacencies only on authorized interfaces/routers.
- Use **passive-interface** where a network must be advertised without forming adjacencies, per platform semantics. Passive-interface **does not necessarily stop advertising the subnet itself**.
- Restrict trust boundaries at L2/VLAN/tunnel levels; avoid forming adjacencies with user networks or guest Wi-Fi.
- Configure authentication/message integrity matching the protocol version and device support. **OSPFv2 and OSPFv3 do not share the exact same protection mechanism in every implementation**.
- Control areas, summaries, default advertisements, and redistribution.
- Monitor neighbor resets, link-state database changes, SPF calculation frequency, and sudden route spikes.

### 10.2. Authentication Does Not Replace Filtering and Testing

Legitimate OSPF/IS-IS neighbors can still advertise undesired state due to misconfiguration or device compromise. Protect the router **management plane**, verify the intended topology, and test packet paths. Common reasons adjacencies fail to come up include mismatched authentication, area, router ID, timers, MTU, interfaces, and control-traffic filters.

### 10.3. Tuning Convergence Timers Carries Risk

Lowering hello/dead timers or enabling BFD can speed up failure detection in some architectures, but it can also cause **flapping** when links or CPU are unstable. Validate on a representative topology and monitor control-plane CPU and unexpected events before changing production networks.

## 11. Protecting BGP: Peers, Prefixes, and Policies

### 11.1. Peer Authentication and Control-Plane Protection

BGP typically establishes sessions over **TCP/179**. An edge router must know the exact peer IP, peer ASN, interface, and relationship type in use. Consider:

- **TCP MD5 Signature Option** or **TCP-AO** when supported by both ends with appropriate key-management policies.
- **GTSM / TTL security** when topology allows to limit certain remote spoofing sources; does not replace authentication.
- Permit BGP traffic only from legitimate peers via network ACLs/firewalls/CoPP.
- Monitor unexpected resets/connections and prefix-count changes.

**An Established BGP session only proves the session channel is up**; it does not prove advertised routes are authorized or policy-compliant.

### 11.2. Import Policy and Export Policy

**Import policy** restricts routes accepted from a peer; **export policy** restricts routes your router is allowed to advertise to a peer. Policies should define:

| Control | Question |
|---|---|
| Prefix allowlist | Which exact prefixes is the peer allowed to send/receive? |
| Prefix length | Are overly specific or anomalous out-of-design prefixes blocked? |
| ASN / AS_PATH policy | Is there an explicit peer/AS list and trusted source? |
| Max-prefix | How are excessive prefix advertisements from a peer handled? |
| Default route | Could 0.0.0.0/0 or ::/0 be accidentally leaked? |
| Internal/MGMT routes | Could internal, management, lab, or other tenant prefixes be leaked? |
| Communities / role | Are upstream, customer, and peer relationships enforced by policy? |
| Route monitoring | Are accepted/selected and advertised routes inspected per peer? |

Never assume that "a route learned from a neighbor" should automatically be re-advertised. Every eBGP relationship requires an explicit export policy to avoid turning the system into **unintended transit**.

### 11.3. RPKI Route Origin Validation (ROV)

**RPKI** is a certification infrastructure tied to IP/AS resource ownership. A **ROA (Route Origin Authorization)** states which AS is authorized to originate a prefix, along with a maximum prefix length. A router performing **ROV** can classify routes:

| Result | Meaning |
|---|---|
| **Valid** | Origin AS and prefix length match a relevant ROA |
| **Invalid** | A covering ROA exists, but origin AS or prefix length does not match |
| **NotFound** | No matching ROA exists to validate the origin |

For **Invalid** routes, networks deploying ROV typically prefer dropping or handling them per impact-assessed policy, noting that stale/incorrect ROAs or validator data can block legitimate traffic. **NotFound does not automatically mean a bad route**; Valid also does not certify that the entire AS_PATH is trustworthy.

ROV **does not** verify every AS path, stop all route leaks, authenticate application content origins, or replace prefix filtering. Monitoring validator/RPKI-to-router cache health and ROA processes is mandatory when enabling ROV.

### 11.4. BGP Roles and Route Leak Prevention

**BGP Role** and the **Only-To-Customer (OTC)** attribute help some implementations curb route leaks based on BGP peer relationships when both sides support them. However, they do not eliminate the need to design import/export policies, filter routes, and test per-peer advertisement propagation.

### 11.5. What to Measure When Changing BGP Policies

Do not check only the router's routing table: inspect **received routes**, **accepted/selected routes**, **advertised routes**, next-hop reachability, effective filters, prefix counts, and RPKI state. A route not selected into the FIB can still **be mistakenly advertised** under another system's configuration or policy.

## 12. Cloud, VPN, Wi-Fi, and Microsegmentation

### 12.1. Cloud VPC/VNet

Cloud route tables can direct traffic to **Internet gateways, NAT gateways, peering, transit, VPNs, private endpoints, or virtual security appliances**. A more-specific route can create a path that skips a security appliance. Inspect **subnet associations and effective routes** on the exact workload—do not look only at a general route table.

Security groups/NSGs/NACLs also control access, so having a route does not guarantee connectivity. Conversely, an ACL policy may be correct yet ineffective for traffic that **never passes through that enforcement point**.

### 12.2. Site-to-Site VPN and SD-WAN

Dynamic BGP over VPN/hybrid connectivity enables receiving many prefixes but introduces the risk of **a partner advertising unexpected prefixes**. Restrict import/export by prefix, check tunnel health, NAT, asymmetric return paths, MTU, and authentication requirements. Never assume every network learned from a peer should have access to internal networks.

### 12.3. Guest Wi-Fi and NAC

NAC/802.1X can assign devices to a VLAN/role; an L3 router may still know paths between user VLANs and the DATA subnet. **Route existence does not equal permitted access**. Firewalls/segmentation must prevent guest or unauthenticated devices from reaching sensitive assets.

### 12.4. Kubernetes and Overlays

In container/cloud-native environments, CNI, overlays, service routing, or eBPF can govern pod-to-pod paths. **NetworkPolicy** restricts connections when properly enforced; it is distinct from routing. A route to the DB can exist while traffic is still blocked by NetworkPolicy or host firewalls.

## 13. Fast Failover Without Bypassing Security

When a route fails over to a backup, evaluate simultaneously:

- **Control-plane convergence:** failure detected, updates processed, route selected.
- **Data-plane forwarding:** FIB programs the right next hop without loops or blackholes.
- **Security path:** both primary and backup traverse intended enforcement points.
- **Return path:** stateful firewalls and NAT observe consistent session directions.
- **Application readiness:** TLS, DNS, MTU, databases, Identity Providers, and dependencies recover.

A simplified recovery model:

\[
T_{\text{recovery}} \approx T_{\text{detection}} + T_{\text{route selection}} + T_{\text{FIB installation}} + T_{\text{application recovery}}
\]

Phases can overlap, and there is no single guaranteed upper bound for all clients. BFD can reduce **failure detection time**, but it does not fix firewall policy mistakes on the backup path.

**Trade-off:** a fail-open design may prioritize keeping connectivity up, but unapproved bypasses of IPS/firewalls degrade protection. Safe designs provide a **backup path with equivalent controls**, reserve capacity, and alerts whenever a protection layer is bypassed.

### Pre- and Post-Failover Security Matrix

| Flow | Primary Path | Backup Path | Expectation |
|---|---|---|---|
| APP → DB TCP/5432 | Via DATA firewall | Via DATA firewall | ALLOW on both |
| USER → DB TCP/5432 | Via DATA firewall | Via DATA firewall | DENY on both |
| GUEST → MGMT SSH | Blocked | Blocked | DENY on both |
| MGMT bastion → admin servers | Per allowlist | Per allowlist | ALLOW per approved role |
| APP → DNS resolver | Per service network | Per service network | No core service disruption |

If the backup route skips the firewall and lacks an equivalent substitute control, the requirement "network remains secure when R1 fails" **is not met**, even if APP can still open connections.

## 14. Tools for Reading Routes and Observing Paths

The commands below are for **observation in authorized environments**, without modifying routes, BGP peers, or OSPF configurations.

### 14.1. Linux: Route Lookup and Policy Routing

~~~bash
# View IPv4 and IPv6 routing tables
ip -4 route show
ip -6 route show

# View policy routing rules that may select another table
ip rule show

# Query route lookup to a fictional DATA address
ip route get 10.30.10.15

# When needing to inspect all tables on a lab host
ip route show table all

# View addresses/interfaces to identify traffic source
ip -br addr
~~~

**Limitation:** `ip route get` reflects the **network namespace, source IP, policy rules, and context** of the host running the command. If actual traffic originates from another container, another VRF, or undergoes policy-based routing, the outcome may differ. It also does not reveal firewall outcomes at downstream hops.

### 14.2. FRRouting (If the Lab Uses FRR)

~~~bash
# FRR show commands, assuming relevant daemons are enabled
vtysh -c "show ip route"
vtysh -c "show ipv6 route"
vtysh -c "show ip ospf neighbor"
vtysh -c "show bgp summary"
vtysh -c "show bgp ipv4 unicast"
~~~

Syntax may vary across FRR versions and active daemons. Seeing a BGP neighbor Established means you must still inspect **received, selected, and advertised prefixes and policies**; checking summary alone is insufficient to verify route security.

### 14.3. Cisco-Style Observation Commands

~~~text
show ip route
show ipv6 route
show ip ospf neighbor
show ip bgp summary
show ip bgp
show interfaces
show logging
~~~

These are **examples of Cisco-style read-only commands**, not universal syntax for all routers or OS versions. For Juniper, cloud gateways, or other gear, use their respective status-inspection commands.

### 14.4. Traceroute and Packet Capture

~~~bash
# Basic traceroute, use only toward authorized lab endpoints
traceroute -n 10.30.10.15

# Observe ICMP/ICMPv6 traffic within authorized scope
sudo tcpdump -ni any 'icmp or icmp6'
~~~

Traceroute is a diagnostic tool, **not absolute proof of every router along a path**: some devices do not send ICMP replies, and traffic may traverse tunnels, ECMP, or a different return path. Packet capture is meaningful only at the capture point; correlate with flow logs and telemetry from actual control points.

## 15. Monitoring Routing Security

| Signal | May Indicate | What to Verify |
|---|---|---|
| Increased OSPF adjacency resets | Link flap, misconfiguration, CPU/timers, rogue neighbor | Interfaces, auth, change logs, baseline |
| BGP session resets or new neighbor | Link/peer fault or unplanned change | Peer IP/ASN, change ticket, ACLs |
| New prefix appears | New route, redistribution, route injection | Prefix allowlist, owner, next hop |
| Unusual more-specific route | Traffic diverted off old policy path | /32, /24, FIB, and firewall boundary |
| Route withdrawn or next-hop changed | Convergence/failover or bad change | Both primary and backup, return path |
| BGP prefix count spike | Leak or migration/full-table change | Max-prefix limits and advertised routes |
| RPKI Invalid increase | Bad ROA/origin or suspicious route | Validator state, ROA data, policy |
| OSPF LSDB/SPF churn | Unstable topology | Failing interfaces, link state, CPU |
| Sudden drop in firewall traffic logs | Possible path shift or logging failure | Flow logs, FIB, packet captures along paths |
| Application errors after failover | NAT, MTU, ACLs, DNS, or backend | Request success, latency, dependencies |

Network and SOC teams should correlate **route changes, interface health, firewall logs, VPN events, SIEM/IDS/IPS, and applications** using UTC timestamps. A route that looks right in the BGP table but is misinstalled in the FIB or follows an uninspected path still requires remediation.

### 15.1. Sample Route-Change Event

~~~yaml
event_id: ROUTE-LAB-CHANGE-001
time_utc: "2026-11-28T08:00:00Z"
router: core-r1
vrf: PROD
prefix: 10.30.10.0/24
route_source: OSPF
old_next_hop: 10.0.12.2
new_next_hop: 10.0.13.2
reason: authorized-failover-exercise
change_reference: CHG-LAB-001
security_boundary: segmentation-fw-data
expected:
  allow_test: APP-to-DATA-TCP-5432
  deny_test: USER-to-DATA-TCP-5432
validation_result: pending
~~~

This sample uses **fictional data** and does not prove a failover occurred. Real operations must attach route evidence, firewall state, application session checks, and change approval.

## 16. Test Suite for Static/Dynamic Routing and Access Paths

| Test ID | Objective | Safe Verification Method | PASS When |
|---|---|---|---|
| **STATIC-01** | Static route to DATA is accurate | Read route table/FIB on R1/R2 | Prefix, next hop, VRF match design |
| **STATIC-02** | Eligible backup static activates | Simulate failure in authorized lab | Tracker/primary/backup work as designed |
| **DYN-01** | OSPF neighbors include only approved routers | Read neighbor and interface configs | No out-of-scope neighbors |
| **DYN-02** | BGP accepts valid prefixes | Read received, accepted, selected | Routes match peer/prefix/AS/policy |
| **DYN-03** | MGMT subnet not advertised to wrong peers | Read advertised routes per neighbor | No sensitive prefixes outside policy |
| **DYN-04** | RPKI origin validation applied | Check ROV state and sample routes in lab | Valid/Invalid/NotFound handled per policy |
| **ROUTE-01** | Longest prefix match is accurate | Route lookup to IPs in /16 and /24 | Next hop aligns with security path |
| **ECMP-01** | Branches share equivalent protection | Compare routes, flow logs/captures per branch | No branch bypasses firewall |
| **ALLOW-01** | APP → DB TCP/5432 works | Test connection from exact APP zone | TCP/app succeeds, path traverses firewall |
| **DENY-01** | USER → DB TCP/5432 blocked | Controlled connection attempt, inspect logs | Firewall denies flow, no session formed |
| **MGMT-01** | Admin access only via approved bastion | Review routes, ACLs, and role-based tests | Segmentation and permissions accurate |
| **IPV6-01** | No IPv6 bypass path | Check ::/0, IPv6 prefixes, test if dual-stack | IPv6 matches IPv4 policy |
| **HA-01** | Failover neither breaks valid flows nor opens access | Re-run allow/deny after path switch in lab | Results meet SLO and policy |
| **REG-01** | Post-deploy regression check | Compare baseline, logs, application health | No unapproved deviations |

### 16.1. PASS/FAIL/INCONCLUSIVE

- **PASS:** route decision, packet path, and policy match design with sufficient evidence—e.g., APP → DATA TCP/5432 works while USER → DATA TCP/5432 is denied by the firewall at the designated enforcement point.
- **FAIL:** evidence contradicts policy, such as a new /24 route sending USER → DATA around inspection.
- **INCONCLUSIVE:** missing evidence or invalid test—e.g., DB target is down, only timeouts occur without logs/positive controls, or testing ran from the wrong VRF.

**Blocked ping does not prove TCP/5432 is properly segmented.** To validate application flows, generate a legitimate request from an authorized source alongside a controlled negative test from an unauthorized source, backed by logs.

### 16.2. Minimum Data Recorded per Test

~~~text
Test ID:            DENY-01
Environment:        authorized lab
Source:             USER 10.10.10.21
Destination:        DATA 10.30.10.15:5432/TCP
Route expectation:  through segmentation-fw-data
Network policy:     DENY for direct USER -> DATA
Observed result:    pending
Required evidence:  source result + route lookup + firewall log
Positive control:   APP -> same DB:5432 should succeed
Owner:              network-security-team
~~~

Never treat this template as actual results without executing the test, recording timestamps, and collecting evidence.

## 17. Safe Routing Change Deployment Workflow

### Step 1 — Define Scope

Document expected **prefixes, ASN/area where applicable, peers, VRF, source/destination zones, routing policies, and next hops**. Clarify whether the change involves static routes, dynamic routing, redistribution, or cloud gateway policies.

### Step 2 — Capture Baseline

Save running/effective configs, RIB/FIB tables, neighbor states, filtered/advertised routes, firewall-traversed flows, application metrics, IPv4/IPv6 state, and return routes. Record timestamps for incident correlation.

### Step 3 — Risk Analysis

Evaluate longest prefix match, same-prefix preference, ECMP, PBR, NAT, stateful firewalls, VPN/tunnel MTU, cloud route tables, and any potential bypass around IDS/IPS. Identify critical assets and flows that must remain blocked.

### Step 4 — Prepare Policies and Rollback

Review static destinations/next hops, peer auth, prefix import/export, max-prefix, RPKI/ROA if applicable, tracked/floating routes, and out-of-band management paths. Prepare the pre-change version for restoration.

### Step 5 — Controlled Testing

In a lab or staging zone, verify **positive and negative paths**, learned/selected/advertised routes, failover convergence, and application health. Do not test neighbor disruption or inject bad routes into production sessions outside an approved exercise.

### Step 6 — Rollout and Monitoring

Apply the change within a defined window with clear ownership. Monitor prefix counts, neighbor sessions, FIB, packet drops, firewall logs, latency, application SLOs, and management access.

### Step 7 — Regression/Rollback

If a bypass, blackhole, or unapproved impact occurs, trigger the appropriate rollback plan. If objectives are met, archive test results, owner, config version, and update topology docs to prevent route drift.

~~~mermaid
flowchart TD
    A["Route request + trust boundary"] --> B["Baseline RIB/FIB, peers, ACLs"]
    B --> C["Analyze prefix, next hop, return path"]
    C --> D["Review filters, auth, rollback"]
    D --> E["Test in authorized lab / simulation"]
    E --> F{"Safe to proceed?"}
    F -- "Not yet" --> C
    F -- "Yes" --> G["Scoped deployment"]
    G --> H["Observe routes, firewall, applications"]
    H --> I{"Matches expectations?"}
    I -- "No" --> J["Rollback and investigate"]
    I -- "Yes" --> K["Save evidence, update inventory"]
~~~

## 18. Case Study: Backup Route Accidentally Bypasses Firewall

### 18.1. Fictional Scenario

An enterprise hosts APP at **10.20.10.0/24**, DATA at **10.30.10.0/24**, and USER at **10.10.10.0/24**. The primary path to DATA passes through a segmentation firewall allowing APP → DB TCP/5432 and blocking USER → DB. For high availability, the network team adds a backup path through Core-R2.

After a route change, some traffic to **10.30.10.0/24** shifts via Core-R2. Core-R2 lacks firewall-equivalent enforcement. In the lab, a USER → DB connection can complete its TCP handshake.

### 18.2. Investigation Questions

1. **Which route won?** Was it a more-specific /24 static, OSPF /24, or ECMP via R2?
2. **From which source?** Did the test actually originate from USER or from a privileged MGMT host?
3. **Which path did it take?** Do flow logs/captures on R2 and the firewall confirm it?
4. **What about the return path?** Does DATA have consistent return routing and firewall state?
5. **Is the DB up?** Does the positive control APP → DB prove the test endpoint is actually listening?
6. **Is the policy on the path?** Does the primary firewall hold a deny rule while packets never traverse that firewall?

### 18.3. Fictional Evidence Example

~~~text
Expected:
  APP -> DATA TCP/5432         ALLOW via segmentation firewall
  USER -> DATA TCP/5432        DENY at segmentation firewall

Observed in fictional lab:
  APP -> DATA                  TCP connect success
  USER -> DATA                 Unexpected TCP connect success
  FIB route DATA /24           Next hop Core-R2
  Core-R2 telemetry            USER -> DATA flow observed
  Primary firewall             No matching deny event

Conclusion:
  FAIL - backup routing path bypasses intended segmentation control.
~~~

**Note:** an absence of firewall logs alone **does not prove a bypass**, because logging could be disabled or sampled. Conclusions must rest on complete route/path evidence and connection outcomes.

### 18.4. Remediation Direction

- Ensure both primary and backup traverse **equivalent control points**, or revise the approved topology/policy.
- Review more-specific prefixes, ECMP, PBR, VRF, and return routes.
- Update the test matrix to verify **ALLOW/DENY on every path**, not only under normal topology.
- Monitor next-hop/FIB changes on sensitive DATA/MGMT prefixes.
- Re-run application and segmentation tests post-fix, saving rule IDs, logs, and results.

**Lesson:** a properly configured firewall still cannot protect flows that **never pass through it**. Routing security must be validated alongside access control.

## 19. Troubleshooting: Route Table Looks Right, Traffic Fails

| Symptom | Hypothesis | What to Observe |
|---|---|---|
| Route in BGP RIB but missing from FIB | Next hop unresolved, filtered, or another route preferred | Selected route, recursive next hop, FIB |
| Static route stays up despite remote failure | Local link still up, lacking proper tracking | Route tracker, remote next-hop health |
| OSPF neighbor won't come up | Area/auth/timer/MTU/router ID/interface mismatch | Neighbor state, interface, logs |
| BGP Established but missing prefixes | Import filter, next-hop, ROV policy, max-prefix | Received/accepted routes, route maps |
| Peer receives unintended prefixes | Export/redistribution error | Advertised routes, prefix policies |
| DATA traffic bypasses firewall | More-specific route, ECMP, PBR, or VRF leak | FIB, packet/flow logs across multiple hops |
| One-way reachability only | Return routing, NAT, stateful firewall | Captures on both ends and firewall sessions |
| Only IPv6 fails | ::/0, IPv6 prefix, or ACL differs from IPv4 | A/AAAA records, IPv6 tables, firewall logs |
| Failover succeeds but app breaks | MTU, TLS, DNS, database, stale sessions | App tracing, LB, VPN, and dependencies |
| BGP prefix count grows fast | Route leak, migration, or approved change | Change ticket, route count, policies |
| Route flaps continuously | Link flap, timers, conflicting advertisements | Timeline, CPU, interface errors |

### Investigation Sequence for a Failing Flow

1. Record **source IP, destination IP, port, protocol, VRF, and UTC timestamp**.
2. Run route lookup on the **exact host/router/namespace**, not from an admin box in another zone.
3. Identify the route installed in the FIB, next hop, interface, and additional policies.
4. Inspect forward and return paths, ECMP, NAT, tunnels, and firewall state.
5. Check firewall/IPS logs along the **actual observed path**, not just the diagrammed checkpoint.
6. For dynamic routing, inspect neighbors, received/selected/advertised routes, filters, and convergence state.
7. Check DNS, applications, and dependencies before attributing the fault to routing.

## 20. Exercises

### Exercise 1 — Longest Prefix Match

A router has a /16 to DATA via the firewall, a /24 to the database subnet via Core-R2, and a default route. Where will traffic to an IP inside the /24 go?

*Hint:* the /24 if validly installed in the active FIB. Verify whether Core-R2 maintains the security boundary.

### Exercise 2 — Static vs Dynamic

A branch has one primary uplink, one backup uplink, and very few prefixes. List benefits and limitations of tracked static routing vs dynamic routing.

*Hint:* static is simple and easy to audit, but tracking may miss remote failures; dynamic adapts at larger scale yet requires neighbor auth, filtering, and convergence monitoring.

### Exercise 3 — Route Priority

A static default route has a favorable administrative preference, while OSPF learns a /24 for APP. Is the static default guaranteed to win for packets sent to APP?

*Answer:* no. The /24 is more specific than /0 in the FIB; preference typically arbitrates routes for the **same prefix**.

### Exercise 4 — OSPF Neighbor from Guest Wi-Fi

Why shouldn't a router form an OSPF adjacency with a host on the guest VLAN? Propose three safeguards.

*Hint:* interface scoping, passive-interface as appropriate, message authentication, L2 segmentation, ACL/CoPP, and rogue-neighbor alerts.

### Exercise 5 — BGP Route Leak

A BGP peer with valid TCP MD5 still advertises routes learned from an upstream in an unauthorized direction. Why isn't authentication enough?

*Hint:* a valid peer can be misconfigured; you need import/export policies, prefix filtering, role/OTC where supported, and advertised-route monitoring.

### Exercise 6 — RPKI Origin Validation

A route is confirmed **Valid** by ROV. Can you conclude all AS_PATH/peering relationships are legitimate?

*Answer:* no. ROV only validates **origin authorization** against relevant ROA data, not the entire AS path.

### Exercise 7 — Failover Security

After switching from R1 to R2, APP still reaches DATA, yet USER can also connect to the DB. What must be verified and fixed?

*Hint:* inspect routes/FIB, test source zones, firewall path, return traffic, then restore enforcement on the backup; regression-test both ALLOW and DENY.

### Exercise 8 — Read-Only Investigation

When a Linux app host times out reaching DATA, suggest four non-destructive observation checks.

*Hint:* `ip route get`, `ip rule show`, `ip -6 route show`, interface status, scoped traceroute, authorized packet capture, and firewall/route telemetry.

### Exercise 9 — Cloud Hybrid Routing

Cloud just learned multiple subnets via BGP VPN. How do you prevent exposing the MGMT network?

*Hint:* prefix allowlists/import-export, route associations, NSGs/security groups, NAT, identity, next hops, and monitoring received/advertised routes.

## 21. Pre-Change Routing Security Checklist

- Know exact **prefix, VRF, next hop, interface, owner, and purpose**.
- Checked **longest prefix match, route source preference, protocol metric, and ECMP**.
- Management plane has **least privilege, MFA, auditing, config diffs, and config backups**.
- OSPF/IS-IS forms adjacencies only on trusted interfaces, using appropriate authentication and control-plane protection.
- BGP enforces **peer allowlists, prefix import/export policies, max-prefix, RPKI origin validation where applicable, and route-leak monitoring**.
- Route redistribution, default routes, and more-specific routes **do not bypass** firewalls/IDS/IPS.
- Verified **IPv4/IPv6, NAT, PBR, VRF, VPN, asymmetric return paths, and cloud routes**.
- Backup paths have **equivalent security controls** and monitoring.
- Prepared **positive/negative tests** from the proper zones with PASS/FAIL/INCONCLUSIVE criteria.
- Measure recovery at the **application layer**, not just neighbor state or route tables.
- Have **rollback, a secure management channel, and clear deployment ownership**.

**Conclusion:** static routing gives explicit path control in suitable topologies; dynamic routing helps networks adapt to faults and changes at greater scale. **Routing security** does not lie in choosing static over dynamic, but in protecting the control/management planes, controlling advertised routes, and proving that actual packets traverse intended security boundaries.

### References

- [RFC 2328 — OSPF Version 2](https://www.rfc-editor.org/rfc/rfc2328): link-state, areas, and SPF calculation.
- [RFC 5340 — OSPF for IPv6](https://www.rfc-editor.org/rfc/rfc5340): OSPFv3.
- [RFC 4271 — A Border Gateway Protocol 4 (BGP-4)](https://www.rfc-editor.org/rfc/rfc4271): BGP operation.
- [RFC 7454 — BGP Operations and Security](https://www.rfc-editor.org/rfc/rfc7454): secure BGP operations and controls.
- [RFC 9234 — Route Leak Prevention and Detection Using Roles in UPDATE and OPEN Messages](https://www.rfc-editor.org/rfc/rfc9234): BGP roles and Only-To-Customer.
- [RFC 6811 — BGP Prefix Origin Validation](https://www.rfc-editor.org/rfc/rfc6811): origin validation using RPKI.
- [RFC 8210 — RPKI to Router Protocol, Version 1](https://www.rfc-editor.org/rfc/rfc8210): RPKI data delivery to routers.
- [RFC 5925 — The TCP Authentication Option](https://www.rfc-editor.org/rfc/rfc5925): TCP-AO for peers.
- [RFC 5082 — The Generalized TTL Security Mechanism](https://www.rfc-editor.org/rfc/rfc5082): TTL-based protection where appropriate.
- [RFC 5880 — Bidirectional Forwarding Detection](https://www.rfc-editor.org/rfc/rfc5880): forwarding path failure detection.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall boundary design and access path controls.
