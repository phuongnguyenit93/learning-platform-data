# Backup-Path Testing in Routing Security

**Backup-path / failover testing** is the process of verifying that when a primary network path fails, degrades, or undergoes maintenance, the system **shifts traffic onto an approved alternate path**, sustains target service levels, and recovers cleanly in a controlled manner once the primary returns. Verification requires proving not just "a backup route sits in the routing table," but that **the path actually works, preserves security policies, and produces measurable disruption metrics**.

In the **Routing security** chapter of **SECURITY_NETWORK_SECURITY**, backup paths intersect directly with network segmentation, stateful firewalls, VPNs, IDS/IPS, DNS, cloud networking, and control-plane security. Dual ISPs or dual routers can still suffer outages if they share single points of failure, hit unreachable next hops, advertise bad routes, trigger asymmetric return paths, alter NAT, or hit backup firewalls missing primary policies.

This lesson covers redundancy models, route convergence mechanics, failure types, controlled test procedures, timing measurement, path-security verification, lab scenarios, and operational checklists. Examples use private/documentation ranges rather than live infrastructure. **Any action capable of disrupting live traffic must run strictly in labs or approved change windows.**

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **primary path**, **backup path**, **failover**, **failback**, **convergence**, and **high availability (HA)**.
2. Explain differences among **RIB/FIB**, route preferences, next-hop reachability, and application connectivity.
3. Enumerate redundancy mechanisms using static routes, dynamic routing, VRRP/HSRP, ECMP, BFD, SD-WAN, VPNs, and cloud networking.
4. Classify physical faults, next-hop failures, upstream blackholes, policy bugs, control-plane faults, and app-layer errors.
5. Design test matrices checking **forward paths**, **return paths**, **allow/deny policies**, **IPv4/IPv6**, and **VPN/cloud** under failover.
6. Measure fault detection time, convergence, packet loss, session drops, p95/p99 latency, and transaction completion.
7. Identify routing-security threats such as route injection, rogue adjacencies, route leaks, misconfigurations, or backup paths bypassing firewalls.
8. Write test reports containing baselines, evidence, pass/fail criteria, rollback plans, and clear ownership.

## 2. What Are Primary and Backup Paths?

Consider an enterprise with two Internet circuits:

- **Primary path:** traverses ISP-A, preferred during steady state.
- **Backup path:** traverses ISP-B, used once failover conditions trigger.
- **Internal gateway/firewall:** selects egress and enforces policies.
- **Critical applications:** must sustain HTTPS, VPN, or cloud service access.

~~~mermaid
flowchart LR
    U[User / LAN] --> FW[Firewall or Edge Router]
    FW -->|Primary| A[ISP-A]
    FW -->|Backup| B[ISP-B]
    A --> NET[Internet / Cloud Service]
    B --> NET
    FW -.Telemetry.-> OBS[Routing, firewall & SLO monitoring]
~~~

**Drawing two lines never proves two independent paths.** ISP-A and ISP-B may share conduits, access gear, power feeds, border routers, or metro rings—a shared fault takes both down. Redundancy testing must assess **shared fate / shared risk**.

### 2.1. Key Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Primary route** | Route preferred by policy in steady state | Default route via ISP-A |
| **Backup route** | Route selected/usable only when trigger conditions hold | Default route via ISP-B at lower preference |
| **Failover** | Shifting traffic away from a failed path | WAN-A loses reachability; traffic moves to WAN-B |
| **Failback** | Returning to preferred path post-recovery | ISP-A route resumes once health stabilizes |
| **Convergence** | Devices update routing and forwarding cleanly onto new path | BGP/OSPF updates RIB/FIB |
| **ECMP** | Equal-cost next hops used concurrently per forwarding rules | Splitting flows across both links |
| **Control plane** | Learning, selecting, advertising routes, holding adjacencies | OSPF, BGP, routing policy |
| **Data plane** | Packet forwarding per active state | FIB, neighbor resolution, ASIC/OS forwarding |
| **Blackhole** | Traffic enters a path failing to deliver to target | Default stays up while upstream stops forwarding |
| **Asymmetric routing** | Forward and return directions cross different paths | Requests hit firewall A; replies cross firewall B |

Core takeaway: **route exists ≠ target reachable ≠ application works**. Test all three layers.

### 2.2. RIB and FIB

- **RIB (Routing Information Base):** route repository and protocol/policy picks.
- **FIB (Forwarding Information Base):** active forwarding tables choosing packet next hops.
- **Neighbor/adjacency state:** L2/L3 resolution required to reach next hops (ARP or IPv6 Neighbor Discovery).

A route may appear in the RIB yet miss FIB programming, lack next-hop resolution, sit on a down interface, or hit an ACL block. Inspect forwarding tables and test live path traffic.

## 3. What Must Hold for Redundancy to Actually Work?

Visualize backup paths as stacked dependencies:

~~~text
Service / user transactions succeed?
             ^
             |
Backends, DNS, TLS, auth, VPNs working?
             ^
             |
Firewalls, NAT, ACLs, return routes valid?
             ^
             |
Routers pick right next hop, FIB updated?
             ^
             |
Routing adjacencies, gateway health, links up?
             ^
             |
Cables, power, devices, upstreams independent?
~~~

Design and verify redundancy at **every potential failure layer**.

### 3.1. Minimum Prerequisites

1. **Routes accurately configured/advertised:** destination prefixes, next hops, VRFs, metrics/preferences, policy routes.
2. **Next hops truly reachable:** intact neighbors and L2/L3 links.
3. **Bidirectional paths exist:** especially across separate ISPs, VPNs, or firewalls.
4. **Equivalent security policies:** zones, subnets, sources/destinations/ports, IPS, and egress rules stay tight.
5. **Aligned NAT/tunnels/identities:** avoid missing SNAT/port maps, IPsec/IKE states, or VPN auth.
6. **Working dependencies:** DNS, PKI, NTP, cloud/private endpoints, health probes, and monitoring work over backup.
7. **Sufficient capacity:** backup handles critical loads or applies policy-driven QoS/shedding.
8. **Operational playbooks:** detection, verification, rollback, failback, owners, and logs.

### 3.2. Backups Often Carry Less Capacity Than Primary

Backup WANs need not match primary bandwidth. Document clearly:

- **Mandatory** services to preserve.
- Services allowed controlled **degradation**.
- Caps on bandwidth, connections, and concurrent VPN users.
- QoS/traffic-shaping prioritization rules.
- Adjusted SLOs and accountability during partial capacity.

**Never mark PASS just because a tiny ping cleared the backup** if critical app flows stall or backup capacity collapses under real load.

## 4. Fault Types Failover Must Handle

Strong tests span varied fault modes instead of merely "unplugging WAN cables."

| Fault Type | What Can Happen | What Tests Must Verify |
|---|---|---|
| **Physical link down** | Interface loses carrier; router drops direct route | Backup activates and apps recover? |
| **Next-hop router lost** | Local link stays up while gateway stops forwarding | Health tracking/BFD/dynamic routing detects it? |
| **Upstream blackhole** | Gateway responds while upstream drops downstream traffic | Multi-point probes and end-to-end SLIs catch it? |
| **Routing adjacency down** | OSPF/BGP neighbor lost; routes withdrawn/shifted | How do RIB/FIB and peers converge? |
| **Bad route advertisement/policy** | Invalid route or wrong egress path | Prefix filters, priorities, route maps, alerts |
| **Asymmetric return path** | Forward and return hit separate firewalls | Stateful sessions, NAT, return ACLs work? |
| **Firewall/cluster failover** | Active security appliance fails | Session/state sync and policy parity hold? |
| **VPN tunnel down** | Overlay drops despite intact underlay | Backup tunnels, route advertisements, auth |
| **DNS/service discovery fault** | Routes fine yet hostnames fail resolution | Backup resolvers, split DNS, caches, TLS |
| **Cloud zone/service failure** | Gateway/NAT/LB or AZ fails | Alternate AZ routes/endpoints/instances ready? |
| **Capacity failure** | Backup activates then saturates | Loss, throughput, latency, business completion |
| **Flapping/intermittent loss** | Path oscillates back and forth | Hold-down, damping/hysteresis, alerts |

**Non-carrier (partial) failures** are critical. Links often stay "up" while suffering heavy packet loss, DNS timeouts, or unreachable subsets of prefixes. Carrier-only failover misses all of them.

## 5. Redundancy Mechanisms in Routing

### 5.1. Static Routes and Secondary Priorities

Small setups pair a WAN-A default with a lower-priority **floating static route** via WAN-B, activating only when primary becomes ineligible.

~~~text
Logical model (not vendor syntax):

Destination: 0.0.0.0/0
Primary next-hop: ISP-A gateway, high priority
Backup next-hop: ISP-B gateway, low priority

When primary becomes ineligible:
  -> route via ISP-B becomes selected path
~~~

**Limitation:** if WAN-A stays up and its local gateway responds while upstream blackholes traffic, the primary static lingers. Deploy platform **route tracking or health monitoring** rather than preference alone.

Never equate "metric" names across systems: **administrative distance, route preference, metric, priority** carry different meanings and tie-breaking orders per OS/vendor.

### 5.2. OSPF/IS-IS and Internal Convergence

IGPs like OSPF or IS-IS share topology updates and recompute routes when links or adjacencies shift. Availability relies on:

- Neighbor/adjacency fault detection.
- Timers and topology scale.
- SPF computation and RIB/FIB updates.
- Fast-reroute or platform optimizations.
- Summarization, filtering, and security policies.
- Data-plane headroom and target service health.

**Backup OSPF routes never guarantee uninterrupted apps.** TCP sessions, NAT, and firewall state can break during convergence windows.

### 5.3. BGP and Internet/Multi-Homed Links

BGP relies on **policies and path attributes** to pick/advertise routes—never simplify to "shortest path." Dual-ISP designs must address:

- **Authorized prefixes** announced and accepted.
- Local preference, AS path, and outbound/inbound design.
- eBGP/iBGP session health and optional BFD.
- Default route vs full routing table.
- Return paths and public source IPs when swapping ISPs.
- Route limits, filtering, and leak prevention.
- Convergence delays across **external carriers/peers**, not only local routers.

If an org holds NAT public IPs tied to one ISP, failing outbound to the second ISP flips public source IPs—**open TCP sessions drop**, and inbound traffic to ISP-A's IPs will not auto-shift to ISP-B.

### 5.4. ECMP: Concurrent Active Paths

**Equal-Cost Multi-Path (ECMP)** balances flows across equal-cost next hops using 5-tuple hashing or similar rules. When one next hop drops:

- Flows re-hash onto surviving next hops.
- Surviving links risk saturation.
- Apps break if NAT or stateful boxes change mid-flow.
- **One flow's path** need not match another's even between identical endpoints.

Never extrapolate one traceroute to all ECMP traffic.

### 5.5. FHRP: VRRP and HSRP

**First-Hop Redundancy Protocols (FHRP)** like **VRRP** or HSRP (ecosystem-specific) supply a virtual gateway so hosts keep one default gateway when the active router fails.

~~~text
Client --> Virtual Gateway IP/MAC
                    |
         Router A (active)
         Router B (standby)

When A leaves active state:
  B assumes virtual gateway per FHRP rules
~~~

**VRRP/HSRP solves first-hop gateway redundancy only—it never replaces end-to-end routing, firewall cluster state sync, or ISP protection.** The standby router still needs valid downstream routes and policies; test both failover detection and return paths.

### 5.6. BFD and Fast Detection

**Bidirectional Forwarding Detection (BFD)** quickly detects forwarding drops between endpoints, commonly integrated with OSPF/BGP or route tracking per platform.

BFD cuts detection lag compared to default timers, yet:

- BFD verifies only the monitored link/session, never **target app health**.
- Overly tight timers on jittery links trigger **false failovers or flapping**.
- BFD needs proper neighbor scoping and authentication where supported and required.
- **Fast detection does not mean fast end-to-end recovery** if RIB/FIB, NAT, firewalls, or DNS lag behind.

### 5.7. SD-WAN and Path Health

SD-WAN monitors packet loss, latency, jitter, and probes to steer apps onto overlay tunnels across multiple WAN links.

Verify exact **probe targets, intervals, thresholds, hysteresis, SLAs, and app matching**. A tunnel showing up never proves APIs inside complete requests—pair with synthetic transactions and app telemetry.

## 6. Routing Security During Failover

Failover must preserve **secure paths**, not just working connectivity.

### 6.1. Route Policies and Trust Points

Risk categories:

- **Route injection:** unauthorized neighbor/source feeds bad routes.
- **Route leak:** prefixes propagate out of scope via policy flaws.
- **Route hijack:** external network attracts/diverts traffic.
- **Misconfiguration:** bad default, prefix, or next hop causes blackholes or firewall bypasses.
- **Unauthorized adjacency:** rogue device joins routing domain.
- **Control-plane exhaustion:** update/session floods or bugs overload routing daemons.

A bad/unapproved route can win backup selection simply by looking "better" under policy. Tests must verify **selected routes stay inside authorized sets**, beyond checking basic reachability.

### 6.2. Controls to Evaluate

| Control | Objective | Limitation |
|---|---|---|
| Protocol-supported neighbor auth | Curbs unauthorized routing adjacencies | Never replaces route filtering after trusting neighbor |
| Prefix/route filtering | Accept/advertise authorized prefixes only | Bad policies still pass out-of-scope routes |
| Maximum-prefix / route limits | Curbs sudden route-table explosions | Needs tuned thresholds and breach handling |
| BGP communities / policy review | Expresses controlled routing intent | Relies on peers honoring semantics |
| RPKI Route Origin Validation | Verifies origin AS for BGP prefixes with ROAs | Neither validates full AS_PATH nor stops all leaks |
| Route-change monitoring | Flags unexpected default/prefix/next-hop edits | Requires baselines and contextual triage |
| ACLs/control-plane protection | Limits traffic hitting management/routing planes | Must avoid dropping valid neighbors/protocols |
| IAM/RBAC/change control | Protects router, cloud route, firewall, and SD-WAN edits | Excessive rights bypass all technical controls |

**RPKI ROAs and ROV address only part of BGP security.** A valid origin never guarantees clean AS paths or transit policy—filtering, monitoring, and partner governance remain vital.

### 6.3. Backup Paths Must Never Bypass Firewalls

Suppose steady-state Staff → Database traffic hits an inter-zone firewall and gets denied. If a backup route pushes packets straight from Staff to Data through another router lacking ACLs, failover **opens unauthorized access absent on the primary path**.

~~~mermaid
flowchart LR
    STAFF[Staff subnet] --> FW[Inter-zone firewall]
    FW -->|Controlled flow| DATA[Data subnet]
    STAFF -.Bad backup route.-> BYPASS[Policy-less router]
    BYPASS -.Unintended access.-> DATA
~~~

Failover drills must run both **positive cases** (valid business flows hold) and **negative cases** (prohibited flows stay blocked)—especially across Management, Data, Backup, and Guest zones.

## 7. Threat Model of a Redundant Architecture

Fictional context:

- Two edge routers connect ISP-A and ISP-B.
- App servers reach DB via an internal firewall.
- Admin VPN accesses a jump host.
- Internal DNS and monitoring exist.
- Unauthorized actors might alter routes/cloud policies or spoof routing traffic on a segment.

Key questions:

1. **Where** is the adversary: Internet, LAN, VPN, cloud IAM, router mgmt, or ISP gear?
2. **What** do they control: route announcements, BGP neighbors, config APIs, DNS, NAT, or just app packets?
3. What remains a **single point of failure** despite multiple drawn links?
4. During failover, does traffic leave intended zones/firewalls/IPS?
5. Does the backup interface accept only authorized prefixes?
6. Do return flows still traverse matching stateful appliances?
7. Who holds authority to **trigger, approve, roll back**, and view logs?
8. Which alert catches off-baseline route picks or unscheduled shifts?
9. When backup capacity shrinks, which critical services take precedence?

**Never treat route failover as user trust.** Traffic arriving over WAN-B gains zero extra privileges—identity, VPN authz, app auth, and firewall policies still enforce strictly.

## 8. Defining Success Criteria Before Testing

Writing "unplug cable and confirm ping works" is hopelessly vague. Plans should state:

| Dimension | Metric | Question |
|---|---|---|
| **Detection time** | Fault onset to health-mechanism recognition | When do link tracking, BFD, or probes react? |
| **Routing convergence** | Time until FIBs and next hops match new path | Have all relevant routers converged? |
| **Packet loss** | Lost packets/transactions in test window | Any microloops, blackholes, or MTU drops? |
| **Application recovery** | Fault onset to steady valid transactions | How long do users lose service? |
| **Session continuity** | Do open TCP/TLS/VPN sessions survive? | Is reconnect/re-auth required? |
| **Latency/jitter** | p50/p95/p99 and variance on backup | Can backup sustain real-time apps? |
| **Throughput/capacity** | Sustainable safe load | Does backup saturate when traffic shifts? |
| **Policy parity** | Allow/deny matches baseline | Any skipped firewalls or altered NAT/ACLs? |
| **Failback behavior** | Duration and stability returning to primary | Any flapping or secondary session drops? |
| **Observability** | Events captured in logs/routers/SIEM/APM | Enough evidence to rebuild timeline? |

### 8.1. Separating Timing Phases

Conceptual model:

\[
T_{\text{app recovery}} \approx
T_{\text{detection}} +
T_{\text{route update}} +
T_{\text{session/application recovery}}
\]

Phases **overlap**, so never treat this as an exact additive formula everywhere. Routers can flip FIBs in milliseconds while apps take seconds to time out, retry, or rebuild TLS sessions.

### 8.2. SLIs/SLOs and RTO

- **SLI:** live measurement such as request success ratio or failover p99 latency.
- **SLO:** target threshold for valid requests over a monitoring window.
- **RTO (Recovery Time Objective):** target recovery duration post-fault, requiring clear start/end markers.
- **RPO (Recovery Point Objective):** acceptable data-loss window in recovery—**not directly equivalent to route convergence time**.

A routing test can pass "FIB converged under target" while **failing app SLOs** if DB TCP sessions reset or DNS breaks. Judge against pre-agreed thresholds rather than moving goalposts after results arrive.

## 9. Scope Boundaries and Pre-Test Safety

**Shutting interfaces or pulling cables in production impacts real users.** Failover testing is a risky change requiring:

1. Confirmed **system owners and test authorization**.
2. Exact routers, interfaces, peers, VRFs, prefixes, services, and backup paths.
3. **Lab/staging** or approved maintenance windows.
4. Confirming backup health before breaking primary.
5. Tested abort procedures and **out-of-band** management access.
6. Active staffing across app, NOC/SOC, and required ISP/cloud contacts.
7. Abort thresholds if error budgets, packet loss, or users suffer excessively.
8. Secured logs, timestamps, and captures within access rules.
9. Stakeholder notifications and restoration plans ready.
10. Triggering **fault injection** only after all guardrails pass.

In study environments, build test scenarios and matrices **without shutting down live links or altering real routes**. Reading live states and small lab traffic tests suffice to master mechanics first.

## 10. Pre-Failover Baselines to Capture

Snapshot **routing control plane**, **data plane**, **security path**, and **applications** beforehand.

### 10.1. Control-Plane Baseline

- Running routing configs and approved change/version IDs.
- Up BGP/OSPF/IS-IS neighbors and received/advertised prefixes.
- RIB/FIB tables for critical prefixes, default routes, and VRFs.
- Metrics/preferences, policies, communities, route maps, and filters.
- BFD session health, FHRP roles, SD-WAN SLAs.
- Interface status, counters, next-hop/neighbor tables.
- Cloud route tables, transit/peering/VPN attachments where applicable.

### 10.2. Data-Plane and Policy Baseline

- Permitted flows: **Staff → Web HTTPS**, **App → DB**, **VPN → Jump host**.
- Blocked flows: **Guest → DB**, **Internet → Management**.
- Firewall/NAT checkpoints, rule IDs, security groups/NACLs, logging.
- TCP session/firewall HA sync status where observable.
- Public/source NAT IPs and reverse routes.
- MTU/PMTUD, IPv4/IPv6 paths, active overlay tunnels.

### 10.3. Application Baseline

- Synthetic HTTPS/API transactions from authorized client locations.
- Public and private DNS queries across primary and backup resolvers.
- VPN auth/tunnel/route health.
- p95/p99 latency, error rates, packet loss, per-path throughput.
- DB connectivity, TLS verification, business transactions.
- Log shipping to SIEM, APM, and monitors.

**Document pre-existing app faults before starting**, preventing old bugs from being blamed on failover.

## 11. Standard Failover Test Matrix

Example across two WANs and an App–DB tier. Every row needs **test ID, scope, simulated fault, expected path, app result, and evidence**.

| Test | Condition | Expected Behavior | Primary Verification |
|---|---|---|---|
| F01 | Steady state | Primary chosen per policy | Route/FIB, traffic path, app success |
| F02 | Primary link fails in lab | Backup activates; service recovers within target | Health logs, convergence, HTTPS transaction |
| F03 | Primary gateway stops forwarding while link up | Health tracking catches it and avoids blackhole | Probe/route shift, data-plane test |
| F04 | Primary routing neighbor lost | Valid route withdrawal/switch | BGP/OSPF state, RIB/FIB, apps |
| F05 | Backup path has high loss/latency | Alerts/degrades per policy | SLA monitor, p95/p99, loss |
| F06 | Primary WAN returns | Stable failback without loops/flapping | Hold-down, FIB, app SLO |
| F07 | Traffic moves to WAN-B | Accurate NAT/public source and return path | NAT logs, firewall state, public endpoint |
| F08 | Guest tries DB during backup | Still denied | Firewall deny along backup path |
| F09 | Valid app hits DB via backup | Still allowed | TCP connect + DB/app auth |
| F10 | Primary VPN tunnel fails | Backup tunnel/route takes over cleanly | IKE/IPsec state, user transaction |
| F11 | Primary IPv6 fails independently | Backup IPv6 behaves per policy | IPv6 RIB/FIB, traceroute6, apps |
| F12 | Primary DNS resolver/path fails | Authorized backup resolver resolves | DNS logs, split DNS, TLS, TTL |
| F13 | One cloud AZ/attachment fails in lab | Traffic shifts cleanly to alternate AZ | Cloud routes, SG/NACL, app success |
| F14 | ECMP member dropped in lab | Remaining capacity sustains re-hashed flows | FIB/flows, loss, hash behavior |
| F15 | Sensor/collector disconnects | Telemetry loss triggers alert; never false PASS | Health alert, log pipeline |
| F16 | Unauthorized route/prefix appears | Policy rejects or alerts per design | Route filters, audit, policy evidence |

**An unexecuted test must never be marked PASS.** Label outcomes "NOT_RUN", "BLOCKED", "FAILED", or "PASSED" with justification and evidence.

### 11.1. Positive and Negative Testing

**Positive:** valid business paths succeed while primary is down—e.g., App → DB TCP/5432, client → API HTTPS/443, admin VPN → jump host per role.

**Negative:** forbidden paths **stay blocked** in backup state—e.g., Guest → DB or unprivileged workloads → Management. This is essential for Routing security: failover must never open lateral-movement bypasses.

### 11.2. Checking Forward and Return Directions

For TCP/UDP, connections hold a **5-tuple** (source IP/port, dest IP/port, protocol) with replies reversing those pairs. Under stateful firewalls, NAT, ECMP, or dual WANs, divergent return paths break state.

Verify across:
- Client/source and outbound firewall.
- Destination ingress path.
- Return-leg firewall/NAT.
- Reverse route back to source, including policy routes and VRFs.
- Listeners, TLS/DB auth, and app responses.

## 12. Practice: Non-Destructive Routing Observation

Commands below are **read-only status checks** on authorized hosts—not disruptive failover triggers.

### 12.1. Linux

~~~bash
# View IPv4 and IPv6 routing tables
ip -4 route show
ip -6 route show

# View path Linux intends to take to a private target
ip route get 10.20.30.15

# View policy routing rules
ip rule show

# View addresses/interfaces/neighbors
ip -br addr
ip neigh show

# Watch live route-change events; stop with Ctrl+C
ip monitor route
~~~

**Note:** `ip route get` reports the host's decision at query time; it never proves packets clear intermediate firewalls or reach healthy apps. If apps use another source IP, namespace, or routing table, outcomes differ.

### 12.2. Windows PowerShell

~~~powershell
# View routes and interfaces
Get-NetRoute |
  Select-Object DestinationPrefix, NextHop, RouteMetric, InterfaceIndex

Get-NetAdapter |
  Select-Object Name, Status, InterfaceDescription

Get-NetIPConfiguration

# Small active connectivity test: run only against authorized targets
Test-NetConnection -ComputerName 10.20.30.15 -Port 5432
~~~

`Test-NetConnection` checks TCP reachability to a port; it **does not prove** DB auth or completed transactions. Never aim active tests at unauthorized endpoints.

### 12.3. Read Commands on Routers/Firewalls

Some platforms offer commands along these lines:

~~~text
show ip route
show ipv6 route
show bgp summary
show ip ospf neighbor
show interfaces
show logging
show redundancy
~~~

These are **illustrative vendor-style names**, not universal across all gear. Run read-only commands matching your platform's RBAC; inspect FIB/forwarding and VRF views separately where exposed.

### 12.4. How Traceroute and Ping Mislead

- **ping:** proves ICMP replies per policy, never HTTPS or DB success.
- **traceroute/tracepath:** observes replying hops; hops hide, rate-limit, or suppress ICMP time-exceeded.
- **ECMP:** probes with varied 5-tuples take different branches.
- **MPLS/tunnels:** underlay hops stay invisible.
- **Firewalls:** often drop ICMP/traceroute while passing app flows cleanly.

Never declare a path broken solely from missing traceroute hops. Correlate routes/FIB, interface counters, flow logs, and app checks.

## 13. Monitoring Convergence Across a Timeline

Tests need synchronized timestamps to measure every phase cleanly.

~~~mermaid
flowchart LR
    T0["T0: fault starts"] --> T1["T1: health detects"]
    T1 --> T2["T2: route/FIB updates"]
    T2 --> T3["T3: packets hit backup"]
    T3 --> T4["T4: app transactions recover"]
    T4 --> T5["T5: failback verified"]
~~~

### 13.1. Illustrative Timeline Table

Numbers below are **fictional exercise data**, not live production measurements.

| Marker | Illustrative Time | Interpretation |
|---|---|---|
| T0 | 10:00:00.000 | Lab test harness injects fault |
| T1 | 10:00:00.650 | Health tracking flags primary unavailable |
| T2 | 10:00:01.200 | Router records backup route selected |
| T3 | 10:00:01.350 | New flows observed on WAN-B |
| T4 | 10:00:02.100 | Consecutive synthetic HTTPS transactions pass |
| T5 | Post-primary stability | Planned failback completes; logged separately |

From this fictional data:
- Detection interval T0 to T1: 0.650 seconds.
- Route selection T1 to T2: 0.550 seconds.
- App recovery T0 to T4: 2.100 seconds.

Intervals stay meaningful only with **synchronized clocks and consistent event definitions**. Log ingest lag, clock resolution, and probe cadence skew figures otherwise.

### 13.2. Measure Both Existing Sessions and New Transactions

Existing TCP/VPN sessions often reset during failover while new connections recover swiftly. Track both:

- **Long-lived sessions:** WebSockets, DB pools, authorized SSH sessions, VPN tunnels.
- **New transactions:** standalone HTTP API calls, DNS lookups, fresh DB connects, health probes.

Reports must explicitly state **whether session continuity held**, beyond quoting one "downtime" number.

## 14. Stateful Firewalls and NAT During Path Shifts

This is a leading cause of "routes look fine yet apps still break" during failover.

### 14.1. Firewall State Tracking

Stateful firewalls track active connections. If initial packets cross FW-A while replies cross FW-B:

~~~text
Client --> FW-A --> App
Client <-- FW-B <-- App
~~~

FW-B lacks state and drops replies per policy unless session sync exists. Even within an HA cluster, verify **session/state sync**, NAT, zones, and failover behavior—never assume every session survives automatically.

### 14.2. SNAT/DNAT and Public IPs When Switching WANs

~~~text
Before fault:
Client 10.20.20.42:52000
   -> NAT via WAN-A -> Public IP A -> SaaS

After fault:
Client 10.20.20.42:52000
   -> NAT via WAN-B -> Public IP B -> SaaS
~~~

When public source IP changes, open TCP connections **cannot preserve their end-to-end 5-tuple**. SaaS allowlists may block IP B, forcing re-auth or fresh sessions. For inbound traffic, ISP-A endpoints never automatically fail over to ISP-B—requiring DNS/service failover, conditional BGP multihoming, or front-door solutions.

**Never require "all TCP sessions stay alive" when physical NAT precludes it**; target rapid app recovery and clean reconnects instead.

### 14.3. Per-Interface and Per-Zone ACLs

Moving traffic onto WAN-B alters **interfaces and zones**. Allow rules on WAN-A won't protect or permit WAN-B automatically. Check:

- Post-NAT sources/destinations per interface.
- Zone mappings and policy directions.
- Product-specific NAT vs ACL evaluation order.
- Stateful/stateless rules and ephemeral return ports.
- IPv4 and IPv6 policies.
- IPS/IDS logging and SSL/VPN termination.
- Egress filtering, split tunneling, and anti-spoofing.

**Security parity testing** preserves identical access intent without demanding identical line-by-line syntax across paths.

## 15. VPN and Overlay Path Failover

VPNs run across dual ISP underlays or redundant gateways/tunnels. A live WAN **never guarantees backup tunnels are ready**.

### 15.1. Layers to Evaluate

1. **Underlay path:** WANs, routes to VPN peers, NAT, gateway availability.
2. **IKE/IPsec or tunnel layer:** auth, certs/PSKs, SAs, keepalives/DPD per design.
3. **Overlay routing:** prefixes advertised across primary/backup tunnels via BGP or statics.
4. **Security policy:** VPN zones, ACLs, identity/roles, segmentation.
5. **In-tunnel apps:** internal DNS, HTTPS, DBs, valid admin access.
6. **Session behavior:** gateway/source IP changes or tunnel renegotiation needs.

### 15.2. DPD Does Not Replace End-to-End Health

Dead Peer Detection and keepalives track tunnel/peer liveness, yet an up tunnel never proves downstream subnets are reachable. Run **authorized probes to target subnets** and business flows, especially with dynamic route-based VPNs.

### 15.3. Bidirectional Flows Over VPN

In site-to-site VPNs, adding a backup route on one side creates **asymmetric paths** or steers traffic into the wrong tunnel. Both ends require matching routes/policies, mirrored traffic selectors for policy-based VPNs, ACLs, NAT exemptions, and internal DNS.

**Never disable IKE/IPsec authentication just to "get the backup working."** Restore encrypted, properly authenticated tunnels.

## 16. Redundancy in Cloud, Multi-AZ, and Multi-Region

Clouds manage lower-layer networking, yet HA scopes and automation vary sharply by service and provider.

### 16.1. Key Objects to Audit

| Object | Risks / Questions to Verify |
|---|---|
| Cloud route tables | Do routes to NAT/VPN/transit/private endpoints hold right next hops? |
| VPC/VNet peering | Are bidirectional routes and security policies configured? |
| Transit hubs/gateways | Which attachments are primary/backup with right propagation/association? |
| NAT gateways | Placed per AZ with resilient routing if one AZ fails? |
| Load balancers | Backend health checks, cross-zone behavior, target readiness |
| Site-to-site VPNs | Dual tunnels, BGP/static routing, failover, prefix advertisements |
| Direct/private interconnects | Physical/provider diversity, VLAN/BGP sessions/routes |
| Security groups / NACLs | Do backup flows stay allowed/blocked as designed? |
| DNS / private DNS | Do endpoints resolve accurately during failover? |
| IAM / auditing | Who can modify routes, prefixes, tunnels, and firewall rules? |

**Never assume cloud static routes auto-switch next hops on AZ failure.** Managed gateways handle HA differently from static routes requiring orchestration or custom health monitors; check exact provider docs.

### 16.2. Multi-AZ Is Not Multi-Region

- **Multi-AZ** mitigates intra-region risks when apps/data/networks span zones cleanly.
- **Multi-region** adds geographic/admin resilience yet complicates replication, DNS, data consistency, and routing.
- **Route failover** never replaces data replication or app recovery; RPO/RTO often hinges on data layers.
- **Security policies and IAM** in standby regions must be pre-provisioned, never improvised mid-outage.

### 16.3. Cloud Primary/Backup Example

~~~mermaid
flowchart LR
    OFFICE[On-prem] --> VPN1[VPN tunnel A]
    OFFICE --> VPN2[VPN tunnel B]
    VPN1 --> TG[Cloud transit / VPN gateway]
    VPN2 --> TG
    TG --> APP1[App AZ-1]
    TG --> APP2[App AZ-2]
    APP1 --> DATA[(Data service)]
    APP2 --> DATA
    TG -.Flow & route events.-> MON[Monitoring + audit]
~~~

Verify not just Tunnel B connecting, but **route propagation, SGs/NACLs, apps across surviving AZs, DBs, DNS, and return paths**. An up VPN tunnel with cloud policies blocking TCP/443 or DB ports still leaves the service dead.

## 17. Is DNS Failover the Same as Routing Failover?

**No.** Routing failover shifts packet forwarding across networks. **DNS failover** changes resolved hostnames or target endpoints, governed by TTLs, caches, resolver/client behavior, and open sessions.

Suppose an API runs in two regions. When Region A drops, DNS shifts new queries to Region B. Yet:

- Resolvers or clients keep caching old records past expectations.
- Open TLS/TCP sessions never migrate seamlessly to new backends.
- Region B needs synced data, certs, IAM, security groups, and capacity.
- Split DNS/VPNs may serve answers differing from public DNS.
- DNSSEC or DoH/DoT never accelerate TTL/route convergence.
- Successful DNS lookups never prove HTTPS transactions succeed.

Test **DNS resolution and business transactions** from at least two representative client types with timestamps and cache state, rather than reading authoritative TTLs and assuming fast failover.

## 18. IPv4, IPv6, VRFs, and Policy Routing

### 18.1. Dual-Stack Needs Independent Tests

A dual-stack network can hold redundant IPv4 paths while IPv6 relies on a single default gateway—or vice versa.

Verify separately:
- IPv4 RIB/FIB and DNS A records.
- IPv6 RIB/FIB and DNS AAAA records.
- Valid Neighbor Discovery / Router Advertisements.
- IPv6-specific firewalls/NAT or controls.
- MTU and required ICMPv6.
- Client connection selection preferring IPv6 in many stacks.

**Never declare full recovery after testing IPv4 ping alone.**

### 18.2. VRFs and Routing Domains

**VRFs** maintain separate logical tables where identical subnets across VRFs represent distinct systems. When testing, record:

- Source and destination VRFs/tables.
- Interface bindings and approved route leaking.
- Inter-VRF NAT/firewall policies if used.
- Whether next hops and health probes run inside the exact target VRF.
- Whether monitoring tags VRF and address family on events.

A probe in the default VRF **never** validates routes inside VPN or Management VRFs.

### 18.3. Policy-Based Routing (PBR)

PBR steers packets by source, destination, port, DSCP, or policy rather than destination prefix alone. Under failover:

- Specific user/app groups may stay pinned to a broken path.
- Untracked PBR rules keep pointing at dead next hops.
- Return traffic may miss the PBR-steered path.
- Security/monitoring must cover PBR-chosen paths.

Test matrices must include **diverse source/app tiers**, not a single test host.

## 19. ECMP, MTU, and Backup-Path Quality

### 19.1. ECMP Measurement

ECMP hashes flows to avoid per-packet reordering. When testing:

- Generate multiple authorized representative **flows** within capacity limits.
- Log exact source/destination ports and protocols.
- Inspect per-next-hop counters and session state where available.
- Confirm remaining links absorb redistributed load cleanly when a member drops.

One healthy flow never proves all ECMP flows work or all branches carry traffic.

### 19.2. MTU and Path MTU Discovery

Backup paths via VPNs/overlays often shrink **effective MTU**, causing:

- Small pings to succeed.
- TCP handshakes to complete.
- Large requests or payloads to stall/time out.
- Certain TLS handshakes or transfers to hang.

Verify MTU, tunnel overhead, MSS clamping (if used), ICMP Packet Too Big/fragmentation-needed per address family, and PMTUD. **Never blanket-drop all ICMP/ICMPv6**, which hides MTU blackholes.

### 19.3. Path Quality and Hysteresis

Higher-latency or slightly lossy backups beat total outages, yet failover logic must avoid flapping on single brief probe glitches.

Use platform **hold-down, recovery thresholds, hysteresis, dampening, or cooldowns**. Never set ultra-aggressive timers without testing control-plane stability and flapping risk.

## 20. Observing and Correlating Telemetry During Tests

Failover verification pulls from multiple checkpoints:

| Source | Evidence | Limitation |
|---|---|---|
| Interface counters/physical logs | Link errors, drops, link status | Link up never proves upstream reachability |
| BFD/IGP/BGP logs | Neighbor events, reasons, withdrawals | Control plane never proves app success |
| RIB/FIB/forwarding | Chosen next hops/prefixes | Can diverge from live traffic via PBR/VRF/ECMP |
| Firewall traffic/deny logs | Rules, zones, NAT, session actions | Sees only traffic hitting that firewall |
| VPN/IKE/IPsec logs | Tunnels, SAs, rekeys, peer state | Tunnel up never proves internal routes |
| Flow/NetFlow/IPFIX/VPC logs | 5-tuples, bytes/packets, path context | Sampling, drops, usually payload-less |
| DNS logs | Resolvers, records/RCODEs, latency | DNS query never proves HTTP connects |
| APM/synthetic tests | Transaction success, status codes, p95/p99 | Needs agents at right sources/locations |
| Cloud audits | Route, SG, attachment, IAM edits | Control-plane audit never replaces data-plane checks |
| NIDS/IPS | Alerts/behavior along observed path | Goes blind if failover moves traffic off-sensor |

### 20.1. Time Synchronization

Track **event time, ingest time, timezone, device, and clock skew**. A BGP log arriving at SIEM after an HTTP alert does not mean BGP changed post-recovery. Normalize to UTC when correlating and note skew.

### 20.2. Sensor Coverage Shifts During Failover

A NIDS on WAN-A goes quiet once traffic moves to WAN-B—**never** interpret silence as attackers stopping. Place equivalent sensors/logs on backups or log coverage gaps and compensate with alternate telemetry.

### 20.3. Detecting Unauthorized Route Changes

Diff steady-state routes/prefixes/best paths against post-failover states. Any unscheduled route shift or unknown neighbor requires review even when apps keep working, as paths may have crossed unintended security zones.

## 21. Controlled Test Execution Workflow

### Phase A — Preparation

1. Pick **one concrete scenario**, e.g., primary link outage in lab.
2. Confirm backup holds needed routes, firewalls, NAT, VPNs, and capacity.
3. Capture current baselines across routers/FIB/firewalls/monitors/apps.
4. Approve timing, scope, and fault method; assign owners and rollback.
5. Open dashboards, sync clocks, start low-rate synthetic transactions.
6. Predefine **abort** criteria and verify out-of-band management.

### Phase B — Authorized Fault Injection

In isolated labs, simulate faults via **topology/emulator controls** or admin-approved methods. This lesson **never requires shutting down live interfaces, dropping production neighbors, or breaking live routes**.

Mark T0 on fault onset, tracking detection, route shifts, and flow moves. Change one variable at a time to isolate cause cleanly.

### Phase C — Verify Backup State

- RIB/FIB picks right next hop.
- Requests and replies cross approved paths.
- Synthetic HTTPS/API/DNS/VPN transactions recover.
- Firewall/ACL/IPS allow/deny rules match baseline.
- Document whether existing sessions survived or reconnected.
- MTU, latency, loss, and throughput meet targets.
- Critical logs still arrive at SIEM/monitors.

### Phase D — Restore, Failback, and Rollback

- Restore primary per approved plan.
- Wait for stable health before failback to prevent flapping.
- Re-check RIB/FIB, NAT, sessions, and app SLOs post-return.
- Trigger rollback and abort tests if breach criteria fire.
- Archive all logs, results, deviations, tickets, and owners.

**Ultimate success:** services run on primary or backup per design **without inadvertently relaxing security policies**.

## 22. Test Report Template

Store structured test records inside organizational change management.

~~~yaml
test_id: "ROUTE-FAILOVER-LAB-01"
title: "Primary WAN unavailable -> backup WAN"
environment: "isolated-lab"
owner_team: "network-operations"
approved_scope:
  source_segments: ["app-vlan-20", "staff-vlan-10"]
  destinations: ["internal-api", "database", "dns"]
  address_families: ["ipv4", "ipv6"]
  test_window: "approved-change-window"
baseline:
  primary_path: "WAN-A"
  backup_path: "WAN-B"
  route_selection: "primary-preferred"
  security_policy_version: "approved-baseline"
hypothesis:
  expected_path: "WAN-B after primary unavailable"
  expected_security: "allow/deny decisions unchanged"
acceptance_criteria:
  application_recovery: "meet-service-specific-SLO"
  packet_loss: "within-approved-threshold"
  no_unauthorized_route: true
  negative_policy_tests_pass: true
observations:
  failure_start: null
  route_change: null
  application_recovered: null
  session_continuity: "not-measured"
  routing_evidence: []
  firewall_evidence: []
  application_evidence: []
  issues: []
result: "NOT_RUN"
rollback:
  procedure_reference: "approved-change-runbook"
  abort_conditions: "service-SLO-or-security-policy-violated"
review:
  verified_by: null
  next_action_owner: null
~~~

This is a **documentation YAML template**, not live router, firewall, or cloud syntax. Replace acceptance criteria with concrete pre-approved thresholds before testing; never record "PASSED" without measured data.

### 22.1. Evidence-Backed Conclusion

A solid report summary reads:

> "In lab testing, following simulated primary route loss, the router shifted next hop to WAN-B per policy. Synthetic HTTPS recovered within measured bounds, though open TCP sessions required reconnect. Negative test Guest → DB stayed denied. Attached logs include route events, firewall rule hits, and app transactions."

Never claim "100% HA" from one drill or claim **every failure mode** is covered after testing only a link-down event.

## 23. Analysis Scenarios and Suggested Answers

### Scenario A — WAN-A Link Drops, WAN-B Pings Yet API Fails

Router flipped default to WAN-B. External ping passes, yet clients fail HTTPS API calls.

**Question:** is the backup path proven fully operational?

**Hint:** no. Inspect DNS, TLS, origin IP allowlists, SNAT public IPs, firewall zones, MTU, reverse routes, and app logs. Ping tests only one sliver of the data plane.

### Scenario B — Primary Gateway Replies Yet Upstream Blackholes

WAN-A link stays up, ARP resolves gateway, static default stays installed; Internet traffic drops.

**Question:** why didn't failover trigger?

**Hint:** the route persists because local/next-hop checks pass without end-to-end health tracking. Check probe targets/logic, route tracking, and partial-failure design—carrier state alone fails here.

### Scenario C — Ping Works Yet Guest Reaches DB Post-Failover

Backup WAN traverses a second router skipping the original inter-zone firewall.

**Question:** does failover pass?

**Hint:** **no** for Routing security. Availability passed while a **negative security test** failed. Fix topology/policies so all approved paths enforce equivalent segmentation, then retest.

### Scenario D — ECMP Loses One Link, Some Sessions Reset

An ECMP next hop drops; re-hashed flows keep sending packets yet some TCP sessions hang.

**Hint:** inspect flow hashing, firewall state, NAT consistency, asymmetry, capacity, and reconnect handling. ECMP never guarantees live sessions survive path shifts seamlessly.

### Scenario E — BGP Converges Yet Users Lose SaaS Access

After failing over from ISP-A to ISP-B, a SaaS app rejects internal client requests.

**Hint:** check the new SNAT public IP, SaaS IP allowlists, VPN/identity, geo/reputation policies, and open TLS/TCP sessions. Clean BGP never forces external apps to trust a new source IP.

### Scenario F — VRRP Flips Active Yet Database Connectivity Fails

Router B assumes the virtual gateway; users reach some servers yet App → DB breaks.

**Hint:** check routes/ACLs to DB, interfaces/VLANs, ARP/ND, firewall/NAT state, Router B's routing table, and DB rules. VRRP covers first-hop only, never end-to-end paths.

### Scenario G — Backup Works Yet p99 Latency Spikes

Backup WAN has smaller bandwidth; under real load APIs slow and time out.

**Hint:** failover passed route selection yet **failed application SLOs**. Check loss/jitter/congestion, tune traffic prioritization, or expand capacity—clearly separating critical services from sheddable load.

### Scenario H — DNS Failover Leaves Clients Hitting Old Region

Authoritative DNS switched to Region B, yet clients keep connecting to Region A's IP.

**Hint:** DNS caches, TTLs, and client session reuse differ from routing convergence. Inspect resolver/client caches, transactions, retries, and Region B health before blaming network routing.

### Scenario I — IPv4 Works, IPv6 Fails

Post-primary loss, IPv4 recovers while IPv6-preferring clients time out reaching the site.

**Hint:** check IPv6 RIB/FIB, next hops, RA/ND, ICMPv6/PMTUD, and IPv6 firewalls. Never treat IPv4 results as proof for dual-stack.

### Scenario J — Out-of-Allowlist Route Selected When Primary Drops

A prefix from a backup BGP neighbor carries attributes winning selection and steers traffic through an unauthorized network.

**Hint:** this is a **route security** issue even while apps seem to work. Audit route policies, prefix filters, neighbor trust, RPKI ROV where appropriate, change logs, and announcements—never just tweak metrics to hide an anomalous route.

## 24. Common Mistakes

1. **Having two ISPs means full HA.** Shared ducts, gear, power, or gateways still cause simultaneous outages.
2. **Testing only link-down.** Misses upstream blackholes, partial loss, and route misconfigurations.
3. **Route in RIB guarantees forwarding.** FIB, neighbors, ACLs, and PBR can still break paths.
4. **Ping works means apps work.** TLS, DNS, DBs, NAT, and policies still fail independently.
5. **BGP/OSPF convergence preserves TCP sessions.** NAT/source IPs and firewall state often reset.
6. **VRRP/HSRP replaces firewall HA.** FHRP handles first-hop gateways only.
7. **BFD catches all end-to-end faults.** It tests monitored links/peers only, not app transactions.
8. **Ultra-low timers give better failover.** Triggers flapping and control-plane overload.
9. **Allow Any → Any on backup for reliability.** Breaks segmentation and opens bypasses.
10. **Testing only permitted flows.** Negative tests are mandatory to preserve east–west isolation.
11. **Skipping return-path checks.** Stateful firewalls/NAT drop asymmetric replies.
12. **Forgetting public source IP flips across ISPs.** Breaks SaaS allowlists and open sessions.
13. **Ignoring VPN overlays.** Up underlays never prove backup tunnels/routes work.
14. **Cloud route tables auto-failover.** Managed HA varies sharply per provider/service.
15. **Equating DNS TTL with downtime.** Caches, app state, and replication alter recovery windows.
16. **IPv4 PASS implies IPv6 PASS.** Dual-stack requires independent routes and policies.
17. **Using one traceroute for ECMP paths.** 5-tuple hashes and ICMP policies skew views.
18. **Ignoring MTU.** Small pings clear while large packets fail PMTUD.
19. **Ignoring user SLOs.** Saturated backends/DBs fail availability despite working routes.
20. **Ignoring backup sensor coverage.** Traffic shifts leave IDS blind silently.
21. **Neglecting control-plane hardening.** Route leaks/injections and weak admin RBAC hijack paths.
22. **Testing without rollback and out-of-band mgmt.** Can lock admins out mid-test.
23. **Changing multiple configs at once.** Makes pass/fail attribution impossible.
24. **Skipping failback tests.** Returning to primary often triggers second outages or flaps.
25. **Marking PASS without evidence.** Missing timelines, route/log snapshots, and app transactions fail review.

## 25. Backup-Path Testing Checklist

- [ ] Mapped primary, backup, prefixes/VRFs, and forward/return paths clearly.
- [ ] Assessed shared risks: conduits, power, upstreams, gateways, cloud zones.
- [ ] Clarified exactly what links, next hops, BFD, dynamic routes, and end-to-end probes test.
- [ ] Documented route preferences/policies, control-plane auth, and prefix filtering.
- [ ] Verified BGP route security, origin validation, and route-change monitoring where applicable.
- [ ] Captured baseline RIB/FIB, neighbors, interfaces, FHRP, and VPN state.
- [ ] Captured baseline firewalls/NAT, security groups, ACLs, IDS/IPS, and app permissions.
- [ ] Tested **primary healthy**, **primary unavailable**, **backup active**, **primary recovered**, and **failback**.
- [ ] Covered link-down, upstream blackhole, and partial degradation in scope.
- [ ] Executed positive app transactions and negative security policy tests.
- [ ] Verified TCP/UDP, return paths, stateful sessions, and NAT source IPs as needed.
- [ ] Tested VPNs, DNS/private DNS, TLS/certs, MTU/PMTUD, and cloud attachments where relevant.
- [ ] Verified IPv4 and IPv6 independently on dual-stack systems.
- [ ] Assessed ECMP/SD-WAN quality, capacity, and flapping resilience.
- [ ] Defined SLIs/SLOs, detection, convergence, recovery, loss, and session continuity targets.
- [ ] Ran realistic synthetic load tests measuring business outcomes.
- [ ] Synchronized timestamps, tracked event/ingest times, and preserved logs for timelines.
- [ ] Confirmed sensor/log coverage survives path shifts.
- [ ] Secured test approvals, change windows, staffing, and out-of-band management.
- [ ] Prepared abort triggers, rollback, and recovery steps if backups fail.
- [ ] Recorded PASSED/FAILED/NOT_RUN/INCONCLUSIVE per test case.
- [ ] Attached evidence from routes/FIB, firewalls, VPN/cloud, and applications.
- [ ] Assigned owners for deviations and scheduled re-tests after major changes.
- [ ] Never claimed "complete HA" from one failure mode or single vantage point.

## 26. Conclusion

**Backup-path testing** addresses both **availability** and **routing security**. Success requires more than watching a default route flip next hops—it demands proving **packets reach destinations, replies return, applications meet recovery targets, and segmentation/firewall/VPN/IDS policies remain intact**. Components like BFD, BGP/OSPF, VRRP, ECMP, NAT, DNS, and cloud routing must all be verified within their exact scope and vantage points.

In **SECURITY_NETWORK_SECURITY**, a trustworthy backup path is engineered with **control-plane protection, route filtering, least privilege, full observability, capacity, and runbooks**, then verified empirically across diverse fault scenarios. Measuring both **convergence and legitimate user outcomes** removes single points of failure without turning backup links into bypasses around system security boundaries.
