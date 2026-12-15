# Route Change Monitoring: Tracking Path Shifts to Protect the Network

An application suddenly loses database connectivity even though servers, firewalls, and services remain running. Routing logs reveal the database prefix just shifted to a different **next hop**, splitting forward and return flows away from the same stateful firewall cluster. In another scenario, a BGP session receives an announcement with an unauthorized origin, diverting traffic or breaking reachability. Both cases illustrate why **route changes** carry major operational **and security** significance.

**Route change monitoring** is the practice of observing, logging, diffing, detecting anomalies in, and verifying routing shifts: added or withdrawn prefixes, changed next hops, diverted default routes, altered metrics/preferences, dropped adjacencies, edited policies, or programmed paths diverging from intended paths. The goal is not preventing **all** changes: networks must converge during link faults or maintenance. The goal is **separating expected shifts from changes that risk outages, break segmentation, or steer traffic toward unintended destinations**.

Within **SECURITY_NETWORK_SECURITY**, this topic bridges segmentation, firewalls, VPNs, IDS/IPS, DNS, NAC, cloud, and traffic analysis. A route alert becomes actionable when it explains **which assets are affected, which route shifted, whether the edit was authorized, where real traffic flows, and how to recover safely**.

> **Learning scope:** examples use internal and documentation ranges. Commands show **read/observe** actions on authorized systems. Never edit production routing, originate BGP/OSPF routes, or alter third-party paths.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **RIB, FIB, control plane, and data plane** and why a routing-table shift does not automatically prove every packet changed paths.
2. Identify change categories: **route add/delete/replace, next hop, metric, preference, default route, ECMP, VRF, and route leaks**.
3. Describe signals across **static routing, OSPF, BGP, BFD, DHCP/RA, VPNs, and cloud route tables**.
4. Architect route-tracking pipelines combining **events, snapshots, normalized diffs, sources of truth, and traffic monitoring**.
5. Build targeted alerts for **critical prefixes, unapproved edits, route flapping, dropped routes, and firewall bypasses**.
6. Separate valid routing dynamics from misconfigurations or **route hijack/leak** indicators using correlation to cut false positives.
7. Perform non-destructive observations and author response runbooks covering path verification, change authority, and rollback.

## 2. Why Is Routing a Surface Requiring Security Monitoring?

Routing governs the **next hop** toward which each intermediate device forwards IP packets. Without touching a single firewall rule, a route shift can alter:

- **Availability:** losing routes to apps or default gateways triggers timeouts and outages.
- **Confidentiality:** traffic traverses unintended networks or carriers, increasing metadata or plaintext exposure.
- **Integrity:** certain path hijacks create tampering opportunities if upper layers lack authentication/integrity.
- **Segmentation:** flows bypass firewalls/IDS or cross VRFs/zones against design.
- **Observability:** sensors fall off the active path, dropping IDS/IPS log counts even while traffic continues.
- **Service reliability:** selected backup paths lack bandwidth or proper MTU/NAT/VPN support.

**Having a route never guarantees access permission.** Firewalls, host policies, NAC, app auth, TLS, and security groups enforce independently. Conversely, **valid Allow rules cannot make connections work** if forward or return routes are broken.

### Three Questions for Every Change

1. **What changed?** Prefix, next hop, route source, neighbor, priority, routing table, or import/export policy?
2. **Why did it change?** Approved edit, link outage, failover, normal convergence, typo, or suspicious activity?
3. **What is the real impact?** Which flows moved, do they still hit security checkpoints, and do service SLOs hold?

## 3. RIB and FIB: Observing the Right Decision Layer

A router can learn many candidates for one prefix, yet not every candidate forwards packets.

| Concept | Role | Common Data Sources |
|---|---|---|
| **Control plane** | Exchanges and processes routing info, policies, path picks | BGP/OSPF events, neighbor states, routing daemon logs |
| **RIB – Routing Information Base** | Routes selected/stored per design; may split into protocol RIBs and main RIB | Routing-table show commands, routing-stack APIs |
| **FIB – Forwarding Information Base** | Forwarding lookup data programmed for the data plane | Kernel/ASIC forwarding entries, platform FIB/CEF commands |
| **Data plane** | Actual packet forwarding using FIB, ACLs, encapsulation, features | Interface counters, flow logs, captures, active probes |
| **Routing policy** | Filters, tags, tunes attributes, or controls route distribution | Route maps, prefix lists, import/export policies, VRF leaks |

**RIB ≠ FIB ≠ observed traffic.** A BGP session might receive an update that policy drops—control-plane logs change while FIB stays untouched. Even a RIB-selected route can miss FIB programming due to unresolved next hops, hardware limits, or bugs. Meanwhile, PBR, tunnels, overlays, ECMP, and hardware caches steer real packets differently.

~~~text
   BGP / OSPF / Static / Connected routes
                     |
                     v
             Routing protocols
           + policy + best-path
                     |
                     v
              RIB / route state
                     |
            Next-hop resolution
                     |
                     v
              FIB / data plane
                     |
               Forwarded packets
                     |
           Flow / counters / captures
~~~

**Monitoring implication:** collecting BGP syslog alone never proves device forwarding changed; reading only kernel routing tables misses policy-rejected BGP updates. Capture the layer matching your detection goal.

## 4. Route Change Categories to Classify

| Change Type | Example | Potential Impact |
|---|---|---|
| **Add** | Route to 10.30.30.0/24 appears | Opens new reachability, potentially breaching segmentation |
| **Withdraw/Delete** | Route to 10.20.20.0/24 vanishes | Outage or fallback onto secondary path |
| **Next-hop replace** | 10.0.0.2 swaps to 10.0.0.3 | Traffic crosses different links/appliances |
| **Metric/administrative preference** | Lower-cost route takes over | Path shifts even without prefix change |
| **Default route change** | 0.0.0.0/0 or ::/0 swaps gateway | Affects all targets lacking specific routes |
| **More-specific route** | 10.20.20.128/25 appears alongside /24 | Half the subnet shifts via **longest prefix match** |
| **ECMP member change** | Next hop added/removed in equal-cost group | Subset of flows shifts, risking firewall state breaks |
| **VRF import/export** | Prod prefix shows up in Guest VRF unexpectedly | Route-leaking or segmentation breach risk |
| **Routing adjacency change** | OSPF neighbor Down, BGP session reset | Convergence, mass withdrawals, or backup shifts |
| **Policy change** | Route-map edits prefix filter/import | May lag in effect or shift bulk routes |
| **Overlay/tunnel path change** | VPN/SD-WAN flips tunnels | MTU, NAT, latency, or inspection points change |

**One prefix can hold multiple candidates.** Withdrawing from one protocol will not sever connectivity if backup sources exist. Always track **selected route, FIB, and service health**, not withdrawal counts alone.

### Longest Prefix Match vs Route Preference

Consider two routes:

~~~text
10.20.20.0/24   via 10.0.0.2
10.20.20.128/25 via 10.0.0.3
~~~

Traffic to **10.20.20.150** matches the more-specific **/25**, while **10.20.20.50** hits **/24**. A new subprefix diverts part of a network even while **both the default route and /24 sit unchanged**. Only among competing routes of equal prefix length do tie-breakers pick the winner.

## 5. Tracking Where Route Changes Originate

### 5.1. Static and Connected Routes

Static routes come from admins, automation, VPNs, or OS agents; connected routes shift with interface IPs or link states.

Common telemetry sources:

- Network-device config change logs.
- Kernel routing notifications, OS event logs, automation audits.
- Interface up/down, IP/prefix changes, host DHCPv4 gateways or IPv6 RAs.
- VPN clients connecting/disconnecting, injecting corporate routes and shifting metrics.

A static edit **is not automatically malicious**; it may reflect failover or an approved rollout. Yet an unexplained default-route shift on a management server warrants far higher urgency than a temporary VPN route on a user laptop.

### 5.2. OSPF and Internal Protocols

Link-state IGPs like **OSPF** maintain neighbor adjacencies and link-state databases, computing paths across topology. A single link down or cost edit can flip next hops across numerous routes after convergence.

Signal sources:

- Neighbor states, interface states, authentication errors.
- LSA/topology database updates or SPF run counts where exposed.
- Post-convergence RIB/FIB adds/deletes/replaces.
- Edits to areas, summarization, redistribution, costs, or filters.

An **"OSPF neighbor Down"** alert signals an adjacency issue—not proof of route hijacking. Correlate links, gear health, maintenance, config diffs, and live routes.

### 5.3. BGP and Edge Sessions

**BGP** exchanges reachability across peers under policy. Best-path changes stem from withdrawals, attribute updates, peering events, or policy edits.

Fields to watch where supported:

- Peer/neighbor and session state.
- Address family **IPv4 unicast / IPv6 unicast** and matching VRF/AFI/SAFI.
- Prefixes **received**, **accepted** post-policy, **selected**, and **advertised**—each set can differ.
- AS_PATH, NEXT_HOP, LOCAL_PREF, MED, communities, and **origin AS** as needed.
- Per-peer prefix counts, route churn, session resets, and policy diffs.

**Never equate one BGP UPDATE with a FIB change.** Updates often lose best-path selection or get dropped by import policy. Conversely, best paths can flip without prefixes vanishing from the RIB.

### 5.4. Cloud, SD-WAN, and Centralized Control Planes

Cloud route tables update via control-plane APIs; SD-WAN steers paths by policy, SLA metrics, and tunnel health. Monitor:

- **Control-plane change events:** who edited routes, when, via which API/console/IaC.
- **Effective routes** per NIC/subnet or workload where exposed.
- **Tunnels/VPNs/peering/Transit Gateways:** link health and route propagation.
- **Network flow logs:** confirming live traffic uses expected next hops/paths.

Never assume cloud route priorities, propagation, and security groups mirror physical routers. **Route sources and tie-breakers depend on the cloud provider**; always evaluate against that platform's exact model.

## 6. Route Hijacks and Route Leaks from a Detection Lens

A **route hijack** occurs when unauthorized routing info steers traffic astray or breaks reachability. A **route leak** happens when routes propagate past intended policy scope, such as unauthorized BGP relationships or VRFs.

Defensively watch for:

1. **Unexpected origin AS** for managed public prefixes.
2. Unexpected more-specific announcements from odd sources or paths.
3. Internal prefixes appearing inside unauthorized **VRFs/zones**.
4. Sudden jumps in peer received routes or allowlist breaches.
5. Partner routes re-advertised to other peers violating routing contracts.
6. Traffic paths shifting off protected links onto unmonitored routes.

**Never declare a route hijack solely from a new AS_PATH.** Maintenance, traffic engineering, failover, and carrier shifts change Internet paths validly every day. Confirm **prefix ownership, announcement source, peering policy, independent observers, and real impact**.

### RPKI ROAs and Route Origin Validation

For public BGP, **Resource Public Key Infrastructure (RPKI)** and **Route Origin Authorizations (ROAs)** help verify whether an AS is authorized by the IP holder to **originate** a prefix. Route Origin Validation (ROV) yields **Valid, Invalid, or NotFound** against covering ROAs and observed prefix/origin.

| Result | Meaning | Never Infer |
|---|---|---|
| **Valid** | Matching ROA exists for prefix and origin AS per validation rules | Does not prove entire AS_PATH is safe or traffic untouched |
| **Invalid** | Conflicts with active ROA rules | Could be bad ROA/typo or unupdated migration; verify before claiming attack |
| **NotFound** | No matching ROA to decide Valid/Invalid | Neither malicious nor certified valid |

**ROV validates origin authorization only**, never verifying intermediate AS_PATH relationships or blocking all route leaks. Production usage requires ROA governance, change alerts, and understanding carrier handling of Invalid routes.

### BGP Operational Guardrails

Combine **prefix filtering, per-peer max-prefix, ROV, export/import controls, BGP session monitoring, logging, and change control**. Max-prefix curbs route floods yet risks dropping sessions if mis-tuned; calibrate against contracts, baselines, and router capacity.

## 7. Multi-Context Route Monitoring: VRF, IPv4, and IPv6

A single device can hold numerous routing tables:

- **Global/default routing table**.
- **VRFs** for Guest, Employee, Production, Management, or tenants.
- Independent **IPv4 and IPv6 routing tables** for addresses, prefixes, and next hops.
- OS routing namespaces or container/host network stacks.
- Policy-based routing tables on supporting platforms.

**Identical prefixes across two VRFs are distinct objects**, and a prefix suddenly surfacing in another VRF signals potential **route leaking** or an approved edit. Monitoring must never collapse separate VRFs into one record.

### Special Considerations for IPv6

IPv6 defaults to **::/0**; next hops frequently use **link-local addresses** requiring interface or zone qualification. Hosts commonly adopt default routers via **Router Advertisements (RA)**, letting defaults change without touching DHCPv6.

~~~text
IPv4 default route:  0.0.0.0/0    via 10.10.10.1
IPv6 default route:  ::/0        via fe80::1%eth0
                     (interface name illustrative)
~~~

**Never monitor IPv4 alone on dual-stack networks.** IPv6 faults make clients try alternates, slow down, or cross unverified boundaries. Conversely, routine IPv6 updates from RAs or privacy addressing are not inherently attacks.

## 8. Defining a Source of Truth and Comparable Baselines

**Source of truth** holds planned/approved prefixes, route origins, VRFs, next hops, and policies. A point-in-time capture (**snapshot**) captures **observed state**. Meaningful change monitoring diffs the two:

~~~text
             Desired state / Source of truth
            Prefix ownership, VRF, expected peers,
            allowed next hops, maintenance windows
                             |
                             v
                     Policy comparison
                             ^
                             |
           Observed state / Route telemetry
        RIB/FIB, BGP/OSPF events, cloud routes,
        interface/tunnel state, timestamps
                             |
                             v
                 Alert + impact correlation
~~~

Baselines must never assume one rigid static snapshot. HA, ECMP, multi-peer BGP, and SD-WAN sustain **multiple valid states**. Express **approved state sets**, failover modes, and maintenance windows.

### Normalized Route Data Model

| Field | Meaning |
|---|---|
| **Device ID / site** | Immutable device identifier and location beyond mutable hostnames |
| **VRF / routing table** | Active routing domain |
| **Address family** | IPv4 or IPv6 |
| **Destination prefix** | Target prefix with explicit length |
| **Protocol / origin** | Connected, static, OSPF, BGP, RA, etc. |
| **Selected next hop(s)** | Single or multiple next hops/egress interfaces (preserve ECMP sets) |
| **Preference / metric** | Platform route-selection attributes |
| **Status / reason** | Active/inactive, withdrawn, unresolved next hop, policy shift |
| **Peer/source** | Neighbor or originator of route info |
| **Observed timestamp** | Event/snapshot time with timezone |
| **Change reference** | Ticket, config version, or cloud automation event |
| **Expected policy** | Allowed/Unexpected/Pending review per source of truth |

**Timing is critical.** Reallocated prefixes, tunnel shifts, DHCP/RA renewals, or HA failover alter valid next hops over time. Never deduce full history solely from a current snapshot.

## 9. Route Change Monitoring Pipeline

Robust pipelines pair **event-driven** streams with **periodic snapshots**:

~~~text
Network devices / Hosts / Cloud controllers
           |        |             |
           |        |             +-- Audit/API/IaC changes
           |        +-- Kernel route notifications
           +-- Routing protocol events / telemetry
                       |
                       v
                Collector / Transport
                       |
                  Normalize fields
                       |
               Deduplicate / Time align
                       |
              Route diff and correlation
                /                   \
          Source of truth        Live health
          / Change ticket       Flow/Probe/Logs
                \                   /
                       |
                       v
               Alert + investigation
                       |
                Runbook / response
~~~

### Collection Mechanisms

| Method | Benefit | Limitation |
|---|---|---|
| **Syslog/router event logs** | Fast neighbor and select route alerts | Not all gear logs every route or provides clean before/after |
| **Streaming telemetry / gNMI** | Near real-time structured updates | Path availability and support vary by vendor/OS |
| **SNMP polling/traps** | Handy for interface/neighbor metrics | Polling misses brief flaps; traps lose details or drop |
| **BGP Monitoring Protocol (BMP)** | Exposes BGP views from supporting routers | Never replaces FIB checks or live packet verification |
| **CLI/API route snapshots** | Scheduled diffs, easy on small footprints | Misses transient flaps between polls |
| **Linux netlink route events** | Kernel add/delete/replace visibility | Sees local host/namespace only |
| **Cloud audit/effective routes** | Traces user/API/IaC edits and active cloud routes | APIs, latency, and scope vary by provider |
| **Synthetic reachability/flow logs** | Measures user impact and real data-plane paths | Does not isolate why the route shifted |

**Combine complementary feeds:** events for speed, snapshots for ground-truth reconciliation, audit logs for cause, and flows/probes for impact.

### Organizing and Protecting Telemetry

- Enforce NTP sync; log event timestamps with timezones and ingest lag.
- Collect over authenticated channels under least-privilege read RBAC.
- Set retention and classify sensitive topology/management data.
- Tag exact device IDs and VRFs to avoid confusion if hostnames/IPs change.
- Handle duplicates, out-of-order arrivals, collector restarts, and drops.
- Never treat an **absence of events** as proof nothing changed.

## 10. Generating Meaningful Route Diffs

A **route diff** compares normalized before/after routing state rather than raw CLI text differences.

### Before and After Example

~~~text
BEFORE (at 09:50)
Device: core-r1
VRF: production
Prefix: 10.20.20.0/24
Selected next hop: 10.0.0.2
Protocol: OSPF
Status: installed

AFTER (at 10:02)
Device: core-r1
VRF: production
Prefix: 10.20.20.0/24
Selected next hop: 10.0.0.3
Protocol: OSPF
Status: installed
~~~

Here **the prefix stayed intact**, yet its **next hop flipped**. Detectors alerting only on vanished prefixes miss this completely.

### Controlled Diff Pseudocode

~~~text
key = (device, VRF, address_family, destination_prefix)

For each key:
    Compare normalized selected routes before and after.
    Detect:
        - prefix appeared / disappeared
        - next-hop set changed
        - protocol, metric or preference changed
        - selected route vs FIB mismatch if telemetry exists
    Correlate:
        - interface / BGP / OSPF / tunnel health
        - approved maintenance / automation change
        - application health and flow evidence
    Prioritize impact:
        - critical prefix?
        - crosses security boundary?
        - default route or broad route?
        - unexpected source / peer / next hop?
~~~

This is **educational pseudocode**, not a production router script. For ECMP, compare **next-hop sets** and attributes cleanly so display-order shuffles don't fire false diffs. Include route distinguishers, address families, or platform-specific keys where applicable.

### Separating "Route Changed" from "Path Changed"

A route can keep the same immediate next hop while paths downstream converge elsewhere. Conversely, FIB next hops can flip while ECMP keeps a sample flow on the old leg. Measure impact via **multi-hop telemetry and controlled probes**, not one snapshot on one router.

## 11. Alert Engineering: Prioritizing What Matters

Useful route alerts never just say "routing table changed." They specify **subject, scope, suspected reason, confidence, and impact to verify**.

| Use Case | Detection Condition | Suggested Priority | Additional Evidence Needed |
|---|---|---|---|
| **Abnormal default-route change** | 0.0.0.0/0 or ::/0 shifts outside allowed gateways | High on critical servers/gear | Change logs, interface state, cloud/RA events |
| **Critical prefix lost** | Route to DB/auth/mgmt vanishes from key RIB/FIB | High if services impacted | Health checks, alternate routes, failover |
| **New more-specific route** | /25 surfaces under critical /24 with odd next hop | Medium–High by scope | Route origin, policy, packet path |
| **VRF leak** | Prod prefix appears in Guest VRF outside plan | High if boundary breached | VRF import/export config, reachability check |
| **BGP origin shift** | Public prefix shows unexpected origin AS | High once anomaly verified | RPKI/ROAs, multiple vantages, carriers |
| **BGP route churn** | Updates/withdrawals exceed peer baseline | Service/impact-dependent | Peer health, maintenance, counters, stability |
| **OSPF neighbor flapping** | Repeated Up/Down within window | Topology-dependent | Link errors, BFD, CPU, change tickets |
| **FIB/RIB mismatch** | Selected route disagrees with programmed forwarding | High if path broken | Device state, platform health, counters |
| **VPN/SD-WAN failover** | Tunnel flips unexpectedly or flaps | Redundancy-dependent | Tunnel telemetry, loss/latency, policy |

### Cutting False Positives via Correlation

A route shift may be completely benign when:

- An approved maintenance ticket covers that circuit.
- A backup router takes over after a primary link fault.
- OSPF/BGP briefly converges during device upgrades.
- SD-WAN switches paths per designed SLA degradation rules.
- Cloud automation updates routes during an approved deployment.

Yet **holding a change ticket never guarantees safety**. Confirm actual routes, blast radius, and service outcomes—valid tickets can still deploy typos.

### Noise-Reduction Techniques

1. **Deduplicate** identical events per device/VRF/prefix/condition within a tuning window.
2. **Group by root cause:** one link drop withdraws hundreds of routes together.
3. **Maintenance-window awareness:** adjust severity without blind log suppression.
4. **Selective hysteresis/debounce:** skip ultra-brief normal convergence chatter without hiding real hazards.
5. **Impact-based severity:** DB, mgmt, DNS, and identity prefixes outrank quiet lab subnets.
6. **Cross-check source of truth:** escalate high severity when approved bounds break or services degrade.

Never enforce one flat "N routes/minute" threshold across full-table BGP edges, branch routers, and user laptops. Calibrate baselines by **device role and prefix set**.

## 12. Route Flapping and System Stability

**Route flapping** occurs when a route or its selection criteria oscillate repeatedly, driving up control-plane CPU, packet loss, nonstop convergence, and noisy logs.

~~~text
09:00  Route A selected
09:01  Route A withdrawn -> Route B selected
09:02  Route A returns   -> Route A selected
09:04  Route A withdrawn -> Route B selected
09:05  Route A returns   -> Route A selected
~~~

Common triggers include:

- Failing or unstable physical links/interfaces.
- Aggressive or mismatched BFD/keepalive/hello timers.
- Overloaded gear, routing daemon bugs, MTU errors, or control-plane loss.
- Competing routing policies or automation loops rewriting configs.
- Tunnel/SD-WAN quality hovering right on failover thresholds.

Detectors should measure **flip counts, total unstable duration, affected prefixes/neighbors, and service error rates**. Check whether active HA policies intended the shift before declaring an incident.

**BGP route flap dampening** exists to curb unstable announcements, yet aggressive settings delay valid route recovery. Never enable or tune it in production solely from high UPDATE rates without evaluating architecture and vendor guidance.

## 13. Asymmetric Routing and Stateful Firewalls

Stateful firewalls rely on tracking active connection state. If **forward** and **return** legs cross separate firewalls lacking state sync or asymmetric support, one firewall rejects valid replies.

~~~text
Client 10.10.10.25
       |
     FW-A  ------>  App 10.20.20.10
       ^                   |
       |                  FW-B
       |                   |
       +------ Different path --------

  FW-A saw initial handshake.
  FW-B sees reply only, lacking matching state.
~~~

During route monitoring, verify:

1. Routes toward applications and **return routes back to clients**.
2. Next hops, ECMP, NAT, and VRFs in both directions.
3. Firewall locations, HA sync health, and IDS/IPS placement.
4. Whether flow logs show traffic shifting across appliances after route edits.
5. MTU/tunnel overhead and backup-path session behavior.

**Never "fix" issues by adding broad Allow Any–Any rules.** Loosening rules during asymmetric routing or lost state weakens security without necessarily restoring sessions. Map both directions first.

## 14. Route Changes and Segmentation Boundaries

Consider three VRFs: **Guest**, **Production**, and **Management**. Policy limits Guest to Internet egress via a controlled gateway with zero direct path to Production databases.

~~~text
                   [Guest VRF]
                  10.50.0.0/16
                       |
                [Security gateway]
                       |
                   [Internet]

                 [Production VRF]
                  10.20.0.0/16
                       |
                 [DB subnet]
                  10.20.30.0/24

          [Management VRF]
            10.40.0.0/16
~~~

If an import/export change leaks **10.20.30.0/24** into Guest VRF, that constitutes a **planning deviation** requiring urgent review. Still, **route presence never proves Guest actually reached the database**: data-plane paths, ACLs/firewalls, host rules, and app auth still apply. Inspect both **routing tables and access enforcement points**.

### Boundary Matrix

| Source | Destination | Desired Route State | Desired Access Policy |
|---|---|---|---|
| Guest | Internet | Via controlled gateway | Public services per policy |
| Guest | Production DB | No unauthorized direct route | Deny |
| Employee | App HTTPS | Routed via inspected firewall | Allow TCP/443 by source & app |
| App | Database | Internal route within trust tier | Approved apps only to DB port |
| Management | Network gear | Via monitored admin path | Authenticated identities & sources only |

Whenever routes shift, compare against the **business matrix** rather than reachability alone. Opening a Guest-to-DB path violates security even if no malicious request hit the server yet.

## 15. Read-Only Route Observation Tools

### 15.1. Authorized Linux Hosts

~~~bash
ip -4 route show
ip -6 route show
ip rule show
ip -6 rule show
ip -br addr
ip -br link
~~~

These inspect routes, policy routing, and interface states. Where **network namespaces**, VRFs, or containers exist, inspect inside the exact target context; host tables don't automatically represent workload namespaces.

To watch live kernel updates where authorized:

~~~bash
ip monitor route
~~~

This **monitors kernel route changes from the moment started**—providing no past history and no actor attribution, running until stopped manually. In production, use only per approved ops procedures and collection standards.

### 15.2. Authorized Windows Hosts

~~~powershell
route print
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetIPInterface
Get-NetAdapter
~~~

**Windows PowerShell/NetTCPIP cmdlets** require suitable OS/module support. `route print` captures snapshots; tracing causes demands **event logs, VPN client logs, interface/DHCP/RA configs, and endpoint management audits**.

### 15.3. Routers and Network Devices

Syntax varies by manufacturer. Look up vendor docs for:

~~~text
Show IPv4/IPv6 routing table in selected VRF
Show selected routes vs forwarding entries
Show BGP neighbors, accepted/selected/advertised routes
Show OSPF neighbors and interface state
Show interface, BFD and tunnel health
Show running configuration and approved configuration diff
Show logs/audit trail related to routing changes
~~~

Never run one vendor's syntax blindly on another platform. Even read-only `show` commands can dump huge output on core boxes; respect access bounds, capacity, and topology security.

### 15.4. Path Verification

In authorized labs, probe **approved endpoints**:

~~~bash
ping -c 3 10.20.20.10
traceroute 10.20.20.10
~~~

On Windows, use `ping` and `tracert`. **Blocked ICMP, ECMP hashing, overlays/tunnels, and silent hops** make traceroute drop hops or take alternate paths. One traceroute **never proves the real path of all TCP/UDP sessions** nor proves an attack.

## 16. Reading Structured Route-Change Events

Logs should carry enough context to investigate:

~~~yaml
# Synthetic event; not a vendor-specific schema.
event_time: "2026-11-28T10:02:12+07:00"
device: core-r1
site: data-center-a
vrf: production
address_family: ipv4
destination: 10.20.20.0/24
change_type: next_hop_replaced
old_next_hops: [10.0.0.2]
new_next_hops: [10.0.0.3]
route_source: ospf
rib_selected: true
fib_confirmed: unknown
expected: unknown
change_ticket: none_found
business_service: internal-application
review_status: needs_investigation
~~~

This is a **synthetic event**. `fib_confirmed: unknown` highlights that a RIB change **does not** prove FIB update. `change_ticket: none_found` **does not prove unauthorized activity**: ticketing integration might lag or automatic failover kicked in.

### Event Investigation Priority

1. **Pinpoint exact device/VRF/prefix** and event source.
2. Read before/after state for shifts in next hops, metrics, sources, or more-specifics.
3. Check tickets, automation runs, and correlated link/tunnel/neighbor events.
4. Compare routes on adjacent devices, FIB if visible, and return paths.
5. Check app health and firewall/IPS counters.
6. Decide whether ops/SOC/app coordination is needed or if baselines just need updating.

## 17. Runbook for Suspicious Route Changes

### Phase 1 — Triage and Verification

- Confirm **real event vs collector duplicate/gap**.
- Record **device, VRF, AFI, prefix, old/new next hops, timestamp, and source**.
- Check prefix criticality and owner; check user errors, DNS, APIs, VPNs, and telemetry.
- Correlate change tickets, maintenance, link drops, and BFD/OSPF/BGP states.
- Classify **EXPECTED / UNEXPECTED / UNCONFIRMED** rather than immediately yelling route hijack.

### Phase 2 — Scope and Root-Cause Analysis

- Trace forward routes and **return routes** from service zones.
- Check more-specifics, defaults, VRF import/export, ECMP, and FIB.
- Verify firewall/NAT/IDS traversal; confirm sensors still see live flows.
- For public BGP, check origin authority, RPKI/ROAs, independent vantages, and carriers.
- For cloud, audit user/API/IaC logs, effective routes, and gateway/tunnel states.

### Phase 3 — Authorized Containment and Recovery

- If confirmed misconfiguration, prepare a **targeted rollback** on the exact device/VRF/prefix.
- If legitimate failover, confirm **backup path security and capacity** before shifting traffic back.
- If suspected leak/hijack, coordinate network teams, carriers, and response plans—never announce competing rogue routes.
- Avoid "quick fixes" like opening **Allow Any–Any**, disabling BGP policies, or stripping import/export filters.
- Record execution timestamps, approvers, config edits, and service impact.

### Phase 4 — End-to-End Confirmation

1. RIB/FIB reflects intended paths with no stray more-specifics.
2. Forward and return legs cross intended security boundaries.
3. Firewalls/IPS and VPNs handle active sessions cleanly.
4. DNS, apps, databases, APIs, and representative users succeed.
5. Latency, packet loss, BGP/OSPF stability, and flows recover.
6. Alerts drop legitimately—not merely because sensors went blind.

### Phase 5 — Postmortem

Archive timeline, root cause, blast radius, detection lag, user impact, mitigation rationale, rollback outcomes, and preventive actions. Update sources of truth, detection rules, and review workflows.

## 18. Case Study: Next-Hop Change Causes Sporadic API Failures

**Fictional context:** a company runs two firewalls **FW-A** and **FW-B** separating Employee and Application zones. Despite session handling, a routing change diverts part of return traffic away from the firewall that saw initial handshakes. Employees hit sporadic HTTPS errors while API servers stay healthy.

### Minimal Topology

~~~text
             Employee 10.10.10.0/24
                       |
                     FW-A
                       |
                  App 10.20.20.10
                       |
                Next hop changes
                       |
                     FW-B

    Before: request and reply shared supported path
    After:  portion of replies lack state on FW-B
~~~

### Observed Data

| Source | Fictional Evidence |
|---|---|
| Route snapshot | Prefix 10.10.10.0/24 on app-side router flipped next hop from FW-A to FW-B |
| OSPF events | Neighbor/cost change right around error onset |
| Firewall logs | FW-B sees replies with no matching session state |
| App logs | Requests processed and responses sent cleanly |
| Client | Certain HTTPS connections time out or retry |
| Change calendar | No app deploys; network maintenance needs checking |

### Hypotheses to Separate

1. **Asymmetric routing:** replies hit an appliance missing session state.
2. **State sync/HA fault:** session sync failed to keep up per design.
3. **ECMP distribution:** only certain flows hit the split next-hop set.
4. **MTU/PMTUD or tunnel:** new path carries lower MTU with required ICMP blocked.
5. **Independent app issue:** timeouts stem from slow backends unrelated to routing.

### Analysis Workflow

1. Check routes on **both ends**, not just the client router.
2. Pull timestamped route diffs showing protocol sources, metrics, and next-hop sets.
3. Cross-check OSPF neighbors, interfaces/BFD, state sync, and change tickets.
4. Capture/check flow evidence at exact checkpoints; inspect NAT and session state.
5. Once routing error is confirmed, execute approved rollback and test **both new sessions** and apps.
6. Tune monitors to alert on **critical prefix next-hop changed + firewall path asymmetry** instead of generic "route changed."

**Right interim conclusion from route diff alone:** "Next-hop shift likely correlates with disruption." Declare direct root cause only after verifying live paths, firewall state, and post-fix recovery tests.

## 19. Offline Practice: Reading Simulated Data

This exercise **never alters production routing** or sends BGP UPDATEs. Learners analyze snapshots and define monitoring decisions.

### Lab Dataset

~~~text
Device: edge-r1
VRF: production
Maintenance window: 10:00-10:30 (approved)

09:55:
  0.0.0.0/0       via 192.0.2.1       [static primary]
  10.20.20.0/24   via 10.0.0.2       [OSPF]
  10.30.30.0/24   via 10.0.0.4       [OSPF]

10:05:
  0.0.0.0/0       via 192.0.2.2       [static backup]
  10.20.20.0/24   via 10.0.0.3       [OSPF]
  10.30.30.0/24   via 10.0.0.4       [OSPF]

10:35:
  0.0.0.0/0       via 192.0.2.2       [static backup]
  10.20.20.0/24   via 10.0.0.3       [OSPF]
  10.30.30.0/24   via 10.0.0.4       [OSPF]
~~~

**192.0.2.0/24** addresses are documentation examples, not live Internet next hops. The snapshot doesn't specify FIB vs RIB or prove packets actually traversed those next hops.

### Analysis Tasks

1. Which routes shifted between 09:55 and 10:05? What categories do they fit?
2. Which route stayed unchanged?
3. Why does the 10:35 state deserve follow-up even though the maintenance window started earlier?
4. What evidence proves the default-route shift was **planned** failover?
5. Since the app route's next hop shifted, what must be checked at firewalls and return paths?
6. Why can't you declare an attack solely from a next-hop swap?
7. Propose two alerts: one for **critical prefixes** and one for **out-of-allowlist default routes**.
8. If the shift was intentional, how should the source of truth and dashboards be updated?

### Investigation Report Template

~~~text
Test/Incident ID:        ROUTE-MON-01
Timestamp/timezone:      [actual timestamp]
Device/site/VRF:         [verified]
Address family:          [IPv4 / IPv6]
Prefix:                  [target and prefix length]
Change category:         [add / withdraw / next-hop / policy / ...]
Before:                  [normalized route data]
After:                   [normalized route data]
Routing source:          [static / OSPF / BGP / RA / cloud...]
Expected allowed paths:  [source of truth]
Change ticket:           [ID or none found]
FIB status:              [confirmed / not confirmed]
Observed packet path:    [flow/capture/probe if available]
Impacted assets:         [app, subnet, user]
Security boundary:       [FW/VRF/VPN/IDS]
Assessment:              [EXPECTED / UNEXPECTED / UNCONFIRMED]
Recommended action:      [investigate / monitor / approved rollback]
Evidence and reviewer:   [log sources, owner]
Result:                  [PASS / FAIL / INCONCLUSIVE]
~~~

Mark **INCONCLUSIVE** whenever VRF/FIB/flow data is missing or change ownership remains unclear. Never treat failed pings as proof a route disappeared: host firewalls, DNS, ICMP filtering, and app faults all block pings.

## 20. Evaluating Route Monitoring Quality

| Metric | How to Measure | Pitfall to Avoid |
|---|---|---|
| **Critical-prefix coverage** | % of critical prefixes with route telemetry and owners | Never assume one edge router represents the whole path |
| **RIB/FIB observation coverage** | Devices/VRFs with data matching detection goals | Never claim FIB visibility from BGP updates alone |
| **Time to detect** | Elapsed time from real event to alert | Sync clocks and factor collector lag |
| **Time to triage** | Time to isolate cause and scope | Closing alerts doesn't equal finished investigation |
| **Unexpected-route precision** | TP / (TP + FP) on labeled datasets | Incomplete tickets and valid HA flips inflate FPs |
| **Alert duplication/noise** | Alerts fired per root cause | Avoid thousands of tickets when one link drops |
| **Change attribution** | % of events tied to peer, device, user/API/ticket | Never deduce actor solely from router IP |
| **Service impact correlation** | % of route alerts linked to flow/health/user errors | Reachability alone never proves transactions succeed |
| **Data gaps** | Missing events, collector drops, poll gaps, partial VRFs | Never assume telemetry silence means stable routing |

Good monitoring doesn't require ingesting **every** global Internet BGP UPDATE to protect internal apps. Scope **devices, VRFs, prefixes, peers, and metrics by risk**, scaling coverage alongside triage capacity, storage, and owners.

## 21. Common Misconceptions

| Misconception | Why It Is Wrong | Sound Practice |
| --- | --- | --- |
| "Route present means access allowed" | Firewalls, policies, hosts, and apps still block | Verify reachability and authorization separately |
| "BGP UPDATE means FIB changed" | Updates get filtered or lose best-path | Compare control plane, RIB, and FIB |
| "Unchanged BGP best path means unchanged data path" | Downstream hops still converge/shift | Combine flows, path telemetry, and probes |
| "Losing a route in one protocol severs network" | Backup routes from other sources may stand in | Check selected routes and FIB |
| "Prefix still present means no incident" | Next hop, preference, or subprefixes may have shifted | Track all route attributes |
| "Default monitoring means watching 0.0.0.0/0 only" | IPv6 uses ::/0 and hosts hold multiple tables/VRFs | Monitor dual-stack, VRFs, hosts/VPNs |
| "RPKI Valid means safe AS_PATH" | ROV checks origin only, not all relationships | Pair with policies, filtering, monitoring |
| "RPKI NotFound means malicious" | Missing ROAs are common | Verify ownership and context |
| "Every route flap is an attack" | Convergence, bad links, maintenance happen normally | Correlate baselines, neighbors, services |
| "Reading edge-router routes suffices" | VRF, cloud, VPN, and host leaks still happen | Cover flows and trust boundaries |
| "Having a change ticket guarantees safety" | Approved edits still deploy bugs | Compare desired vs observed and live impact |
| "Traceroute reveals full path of all flows" | ICMP policies, ECMP, overlays, and NAT skew views | Corroborate multi-source without overclaiming |
| "Post-route-change HTTPS error means widen Allow rules" | Fault often sits in return path/state/MTU | Inspect routing, FIB, firewalls, and apps |
| "No events means routes stayed static" | Collectors drop events or miss intra-poll flaps | Pair events with periodic snapshots |

## 22. Self-Check Questions

1. How do RIB, FIB, control plane, and data plane differ? Why observe multiple layers?
2. A prefix stays present while its next hop switches devices. What will a detector tracking only deleted routes miss?
3. If a /25 appears beneath a known /24 prefix, which IP addresses can shift paths?
4. Do BGP UPDATEs, received routes, accepted routes, and selected routes always match?
5. Why doesn't OSPF neighbor flapping automatically prove an attack?
6. During a suspected public hijack, what can RPKI ROA/ROV verify, and what can it never guarantee?
7. Why is a route leak between Guest VRF and Production VRF dangerous even if firewalls keep Deny rules?
8. Why monitor both **0.0.0.0/0** and **::/0** default routes on dual-stack systems?
9. Why is a VPN route shift on a user laptop often benign while the same shift on a database server demands triage?
10. Which fields does monitoring need for reliable route diffs under ECMP?
11. A WAF/IDS rule stops logging hits after maintenance. What evidence separates "zero traffic" from "traffic bypassed"?
12. If forward flows cross FW-A and return flows cross FW-B, what telemetry must you inspect before touching firewall rules?
13. A route change carries a ticket yet breaks service. Should you auto-mark it EXPECTED and close? Why not?
14. How do you prevent route-flap alerts from spamming hundreds of duplicate tickets during one link outage?
15. Why must the 10:35 snapshot in the practice exercise still be investigated despite starting inside the maintenance window?

## 23. Key Takeaways

**Route change monitoring tracks changes in routing decisions and forwarding capability—never merely counting routes or protocol packets.** Crucial signals include next-hop edits, default-route shifts, more-specific prefixes, metric/preference swaps, ECMP shifts, VRF import/export, neighbor changes, and policy edits. Always separate **BGP/OSPF control-plane events**, **RIB**, **FIB**, and **real traffic paths** before assigning root cause or impact.

Effective defense integrates **sources of truth, approved baselines, telemetry/snapshots, route diffs, BGP/OSPF/cloud audits, firewall/IDS/IPS/VPN flow logs, and application checks**. On Internet BGP, RPKI/ROV helps verify **origin authorization** without replacing filtering or leak controls. Internally, inspect **VRFs, IPv4/IPv6, segmentation, return paths, stateful firewalls, and potential bypasses**. Monitoring delivers true value when it states clearly **what was observed, confidence levels, impacted assets, approved changes, and verified recovery steps**.
