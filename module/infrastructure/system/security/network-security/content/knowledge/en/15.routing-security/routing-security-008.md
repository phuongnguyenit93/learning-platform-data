# Default Routes in Routing Security: Default Paths, Failover, and Risk Control

In the **Routing security** chapter of **SECURITY_NETWORK_SECURITY**, a **default route** is the route a host or router uses when no more-specific destination route exists in the active routing table. It enables internal networks to reach the Internet, link sites, traverse VPNs, or forward through security appliances. However, a faulty default route can send traffic to the wrong gateway, bypass firewalls, fall into a blackhole, or leak into unintended network zones.

Because the default route covers the broadest possible address space, a tiny shift in next hop or priority can impact vast numbers of destinations. Protecting the default route goes beyond adding one config line; you must treat **routing, policy enforcement points, NAT, device authentication, trust boundaries, logging, and resilience** as one integrated system.

After this lesson, you can:

- Explain **0.0.0.0/0**, **::/0**, default gateways, next hops, and *longest-prefix match*.
- Distinguish prefix-length selection from tie-breaking among multiple routes for the same prefix via priority/metric, and understand policy routing, VRFs, and ECMP.
- Design default routes for hosts, LANs, dual-ISP edges, VPNs, and cloud subnets without creating control bypasses.
- Recognize **rogue gateway, route injection, route leak, blackhole, and egress hijack** scenarios alongside fitting preventive, detective, and response controls.
- Verify paths using route tables, policies, packet/flow logs, next-hop adjacencies, NAT, and authorized pre/post-change tests.

## 1. What Is a Default Route?

### 1.1. IPv4 and IPv6 Notation

| Address Family | Default Prefix | Meaning |
| --- | --- | --- |
| **IPv4** | **0.0.0.0/0** | Matches every IPv4 address, selected only if no more-specific matching prefix exists in the active routing table |
| **IPv6** | **::/0** | Matches every IPv6 address under the same lookup principle in the IPv6 routing table |

**/0** means **zero fixed prefix bits**. It does not mean devices send packets to **0.0.0.0** or **::** as a host destination; both notations here represent **network prefixes**, not gateway IP addresses.

Example IPv4 routing table on a router:

~~~text
Prefix            Next hop / Interface        Purpose
10.60.10.0/24     directly connected / LAN    Directly attached network
10.60.20.0/24     10.60.10.2 / LAN             Path to application zone
10.0.0.0/8        10.60.10.3 / LAN             Remaining internal networks
0.0.0.0/0         198.51.100.1 / WAN1          All other IPv4 destinations
~~~

For **10.60.20.25**, **10.60.20.0/24** wins over **10.0.0.0/8** and **0.0.0.0/0**. For **203.0.113.80**, absent a more-specific entry, the device follows the default route via **198.51.100.1**.

**198.51.100.0/24**, **203.0.113.0/24**, and **192.0.2.0/24** are documentation ranges; never treat them as live gateways or public Internet targets in your environment.

### 1.2. Longest-Prefix Match Rule

In standard lookups, a device selects the route with the **longest matching prefix** in the applicable routing table/VRF and active policy.

~~~text
Destination: 10.60.20.25

10.60.20.0/24   MATCH  -> most specific
10.0.0.0/8      MATCH
0.0.0.0/0       MATCH

Result: select 10.60.20.0/24
~~~

This explains why **adding a default route does not automatically alter internal network paths** while valid more-specific routes remain installed.

Understand the converse too: a faulty **more-specific** route can override a legitimate default route. Route-hijacking investigations must never stop at checking **0.0.0.0/0** alone.

### 1.3. When No Default Route Exists

If the table holds neither a matching specific route nor a default route, the host/router **has no forwarding path** in that table. Operating systems may report *Network unreachable* or generate ICMP messages depending on context.

Lacking a default route **is not automatically a security flaw**: a database tier intentionally barred from Internet access may be designed with no default route, paired with firewalls and explicit routes to needed services. Conversely, user endpoints needing Internet access require paths beyond their subnet via a default route or sufficiently specific routes.

## 2. How Default Gateway, Next Hop, and Forwarding Differ

**Default gateway** usually refers to the device or next-hop address a **host** uses to reach networks outside its subnet. **Default route** is the **routing entry** (e.g., 0.0.0.0/0 via 10.60.10.1). **Next hop** is the next forwarding node—which may be a physical router, HA virtual IP, or platform-managed forwarding target.

~~~mermaid
flowchart LR
    C["Client 10.60.10.25/24"] -->|LAN / next hop 10.60.10.1| R["Firewall / router"]
    R -->|Default route WAN1| I["ISP / WAN"]
    R -->|Specific internal route| A["Application subnet 10.60.20.0/24"]
    I --> E["External destination"]
~~~

On the client you might see:

~~~text
10.60.10.0/24 dev eth0 src 10.60.10.25
default via 10.60.10.1 dev eth0
~~~

Sending to **10.60.10.53** on the same subnet goes directly at L2 via ARP. Sending to **203.0.113.80** resolves the MAC of **10.60.10.1**, encapsulating the Ethernet frame for the gateway while **keeping the final destination IP 203.0.113.80** (barring downstream NAT).

### 2.1. Every Router Decides Its Own Next Hop

A client's default route decides only the **first hop**. Router 10.60.10.1 consults its own routing table and policies; ISPs and remote routers make their own subsequent choices. Thus, "client has the right default gateway" **never proves** packets reach the Internet or return cleanly.

### 2.2. IPv6 Paths and Link-Local Next Hops

In IPv6, the default route is **::/0**. Hosts normally learn default routers via **ICMPv6 Router Advertisements (RA)**, often using the router's **link-local address fe80::/10** as next hop.

~~~text
default via fe80::1 dev eth0
~~~

With link-local next hops, **interface/zone** matters to identify the exact neighbor. **DHCPv6 does not offer a direct default-router option equivalent to DHCPv4 Option 3** in normal IPv6 designs; dual-stack networks must audit RA/ND policies separately.

## 3. Where Do Default Routes Come From?

Hosts and routers can learn default routes from multiple sources. The source affects not only convenience, but also **who can alter the path**.

| Source | Example | Risks and Control Points |
| --- | --- | --- |
| **Static route** | Admin sets 0.0.0.0/0 via WAN next hop | Wrong IP/metric or unapproved edits can divert all egress |
| **DHCPv4** | Client receives default router via **Option 3** | Rogue DHCP servers can push unauthorized gateways |
| **IPv6 RA** | LAN router advertises default-router lifetime | Rogue RAs can steer clients to strange routers |
| **Internal routing protocol** | OSPF configured to originate default into an area | Misconfigured router can flood default to many devices |
| **BGP / upstream** | Edge router receives 0.0.0.0/0 or ::/0 from carrier | Unconstrained session/route policy can ingest unwanted defaults |
| **VPN / SD-WAN** | VPN client adds full-tunnel default, or SD-WAN steers path | Can shift egress/DNS elsewhere or accidentally bypass controls |
| **Cloud route table** | Subnet points 0.0.0.0/0 to Internet gateway, NAT gateway, or security appliance | Wrong next hop opens uninspected egress or breaks workload access |

**Static routes are not inherently safer than dynamic routes**: compromised admin accounts, buggy automation, or config drift can modify them. Dynamic protocols have their own protections like neighbor authentication, import/export filters, and validation, provided they are deployed properly.

### 3.1. Default Routes on Windows/Linux Hosts

DHCPv4 clients receive parameters including IP, mask, router, DNS, and lease time. **Option 3** is merely server-supplied info; hosts may also gain routes from VPNs, other NICs, automatic metrics, or local policies, so actual choices must be read from the **effective routing table**.

For example, a laptop with Wi-Fi, Ethernet, and VPN simultaneously:

~~~text
Wi-Fi       -> default via 10.60.10.1
Ethernet    -> default via 10.70.10.1
VPN         -> default via 10.90.0.1 (when full tunnel active)
~~~

Seeing three default gateways tells you nothing alone. Evaluate priorities/metrics, reachability, routing policies, active tables, and prefix lengths for **specific destinations**.

### 3.2. Default Routes on Edge Routers

At a single-ISP small site, the edge router may carry a static default toward the ISP. In larger networks, routers receive default via BGP or originate default into internal routing domains.

**Never blindly inject default routes into every VRF/VLAN/site.** Only zones intentionally architected for egress through proper checkpoints should learn and use default routes.

## 4. How a Route Is Selected and Programmed for Forwarding

### 4.1. Route Table, FIB, and Adjacency

- **RIB (Routing Information Base):** stores known routes along with sources, attributes, and priorities.
- **FIB (Forwarding Information Base):** active forwarding structures used in the data plane, built from selected routes.
- **Next-hop adjacency:** L2/L3 resolution needed to transmit to the next hop, such as ARP for IPv4 or Neighbor Discovery for IPv6.

A configured route **missing from the FIB**, marked invalid, lacking a reachable next hop, or overridden by policy will not forward traffic as expected.

~~~text
Application sends packet
       |
Policy routing / table selection (if present)
       |
Longest-prefix match in selected table
       |
Pick next hop / interface and verify forwardability
       |
ARP/ND, encapsulation, NAT/firewall at appropriate points
       |
Transmit packet out interface
~~~

Actual ordering of NAT, firewalls, policy routing, and forwarding **varies by OS/device**; this flow shows functional reasoning, not a universal vendor pipeline.

### 4.2. Longest Prefix vs Administrative Distance/Metric

Two separate questions apply:

1. **Which route matches the destination most specifically?** Prefix length dominates during route lookup.
2. **If multiple candidates exist for the exact same prefix, which wins/installs?** Systems use administrative distance/preference, route metrics, protocol attributes, or ECMP per platform rules.

Example of two defaults for the same prefix:

~~~text
0.0.0.0/0 via 198.51.100.1  preference 10  (primary)
0.0.0.0/0 via 192.0.2.1     preference 50  (backup)
~~~

Assuming **lower preference wins** and both sit in the same routing domain, 198.51.100.1 takes precedence. However, metric/administrative distance semantics and tie-breakers differ across Linux, Windows, routers, and cloud. Never copy numeric preferences blindly across platforms.

A more-specific **10.60.20.0/24** route still wins even if a default route holds a lower metric; metric does not let /0 beat /24 in standard lookups.

### 4.3. ECMP and Multiple Default Routes

**ECMP (Equal-Cost Multi-Path)** lets multiple equal-cost next hops install concurrently, splitting flows by hash depending on hardware. To protect stateful traffic:

- Outbound via WAN1 and return via WAN2 risks **asymmetric routing** and missing connection state.
- SNAT and public source IPs can flip by egress path, breaking partner allowlists.
- Firewalls, NAT, VPNs, and IDS/IPS must provide **full enforcement on every path**, never monitoring just one link.
- Sensitive flows may require **session affinity** policies rather than arbitrary multi-next-hop hashing.

## 5. Default Routes Can Shift Due to PBR, VRF, or VPN

### 5.1. Policy-Based Routing

**PBR (Policy-Based Routing)** or routing policies select routes/tables/next hops using fields beyond destination IP—such as **source IP, ingress interface, DSCP, marks, tenant**, or traffic type. Inspecting only the main routing table can miss actual forwarding paths.

Example:

~~~text
Device A in USER VLAN:
  destination Internet -> uses default WAN1

Device B in MANAGEMENT VLAN:
  source 10.60.99.0/24 -> policy-routed to security inspection gateway

Same destination 203.0.113.80 yet different next hops.
~~~

Locate where **policy selection** occurs. On Linux, `ip rule` and `ip route show table ...` prove essential; on firewalls/routers/cloud, check route policies or traffic-steering configs.

### 5.2. VRFs and Tenant Boundaries

**VRF (Virtual Routing and Forwarding)** isolates routing tables on a single router/platform. Separate VRFs can hold **distinct default routes** or overlapping address blocks without exchanging reachability automatically.

~~~text
VRF USER        : 0.0.0.0/0 -> Internet firewall
VRF MANAGEMENT  : 0.0.0.0/0 -> Bastion / centralized administration
VRF DATA        : specific routes only; no Internet default
~~~

Overly broad VRF import/export or route leaking can **spread default routes from untrusted zones into sensitive zones**. Cross-zone traffic should pass through approved enforcement gateways rather than blindly leaking `/0` across VRFs.

### 5.3. VPN Full Tunnel vs Split Tunnel

- **Full tunnel:** clients receive a default route (or equivalent covering routes) sending matching traffic through the VPN, commonly chosen for centralized egress inspection.
- **Split tunnel:** only specific corporate prefixes traverse the VPN while other traffic exits locally. Some setups use `/1` pairs or PBR for steering, so never search for `/0` alone.

In both modes, inspect **IPv4 and IPv6**, DNS resolvers, the route to the VPN endpoint itself, kill-switches if mandated, and fallback on VPN failure. Pushing an IPv4 default while neglecting IPv6 lets IPv6 traffic bypass controls.

## 6. Dual WAN, Floating Default Routes, and Failover

Dual-ISP sites normally prefer **WAN1 primary, WAN2 backup**, using differently weighted defaults (*floating static routes*), route tracking, dynamic routing, or SD-WAN.

~~~mermaid
flowchart LR
    L["LAN / applications"] --> F["Edge firewall / router"]
    F -->|Primary default| W1["ISP 1 / WAN1"]
    F -. "Backup default" .-> W2["ISP 2 / WAN2"]
    F -. "Path health monitoring" .-> M["Route/SLA monitor"]
    W1 --> I["Internet / partners"]
    W2 --> I
~~~

### 6.1. Link Up Does Not Mean Internet Reachable

If WAN1 retains physical link while upstream stops routing toward the Internet, a static default via WAN1's next hop can **stay installed**. Interface-only failover misses upstream blackholes.

Mitigations include:

- Tracking **next-hop reachability** plus multiple representative targets rather than relying on one external IP.
- Using platform route tracking or SLA/health probes to withdraw the primary route on path degradation.
- Tracking **latency, packet loss, route shifts, and stateful sessions** during failover.
- Applying **hysteresis/hold-down** or thresholds to avoid rapid route flapping on flaky links.
- Defining **failback** rules, as snapping back to WAN1 prematurely can break active WAN2 sessions.

### 6.2. Routing Failover Alone Is Not Enough

When WAN2 replaces WAN1:

1. **SNAT source IP** changes, dropping open sessions or failing partner IP allowlists.
2. **Stateful firewalls** may need fresh sessions; HA state sync carries product limits.
3. **VPN tunnels** may renegotiate or move to alternates; DNS and return paths must align.
4. **Inbound traffic** targeting WAN1's public IP does not automatically shift to WAN2 without DNS, BGP, edge services, or dedicated failover.
5. **Telemetry** must record which link carried sessions to catch misblocks and bypasses.

A system that "pings the Internet again" post-failover can still fail HTTPS, DNS, inbound services, partner links, or private networks. Validate full business flows.

## 7. Threat Model: Why Is the Default Route an Attack Surface?

Given its wide reach, modifying the default route or **next-hop resolution** carries high impact. Incidents need not be malicious; misconfiguration produces similar damage.

| Threat / Scenario | Attack Vector | Risk | Preventive & Detective Controls |
| --- | --- | --- | --- |
| **Rogue DHCPv4** serving bad Option 3 | New clients adopt unauthorized default gateway | Outages, DNS/egress diversion, interception/blocking | Access DHCP snooping, trusted ports, IPAM baselines, OFFER/ACK logs |
| **Rogue IPv6 RA** | Hosts learn default IPv6 router from unauthorized source | IPv6 traffic diverted, policy bypass | RA Guard/ND inspection, 802.1X/NAC, RA monitoring |
| **Unauthorized router route edit** | Compromised admin or automation edits /0 next hop | Blackhole, unapproved egress diversion | MFA, least privilege, AAA/auditing, IaC/config reviews, route-diff alerts |
| **Dynamic route injection** | Untrusted neighbor or device advertises default | Bad default spreads across networks | Neighbor auth where supported, prefix filters, route policies, limit default-originate |
| **VRF/VPN/tenant route leak** | Misconfigured import/export or PBR | Traffic escapes isolation, skips inspection | VRF isolation, import allowlists, route-target/policy audits, negative tests |
| **BGP route leak/hijack** | Bad advertisements or loose BGP policy | Inter-domain traffic diversion | Route/prefix/AS-path filtering, BGP monitoring, RPKI ROV where supported |
| **Next-hop spoofing / L2 attack** | ARP/ND poisoned despite accurate route entry | Packets steered to wrong MAC or dropped | DAI/IP source guard, RA Guard/ND security, segmentation, access-port hardening |
| **Uncontrolled failover** | Route withdrawn or backup chosen outside policy | Dropped sessions, NAT shift, or firewall bypass | Health checks, approved backup paths, route-change monitoring, failover drills |
| **Missing default route** | Workloads lack paths to required services | Outages, slow recovery, telemetry gaps | Route inventories, dependency maps, synthetic checks, staged rollouts |

### 7.1. Route Hijack vs DNS Spoofing

In **DNS spoofing**, clients receive the wrong destination IP. When a **default route changes**, the packet's destination IP can **remain accurate** while its next hop/path changes. Both can strike together, especially when rogue DHCP alters both Option 3 (router) and Option 6 (DNS).

An unauthorized gateway **cannot automatically read HTTPS contents** if TLS and certificate validation work properly. Still, it can inspect metadata, drop, throttle, or redirect traffic within its position, making it a serious risk.

### 7.2. Route Injection in Routing Protocols

If internal routers originate default into OSPF/BGP without restricting **who may originate**, a misconfigured device or session can inject a competing default across the network.

Tie controls to **trusted route sources and import/export policies**:

- Authorize **default originate** strictly on designated edge routers.
- Bound adjacencies/peers and authenticate control planes per protocol/platform; never assume neighbor auth makes route policies safe.
- Apply **prefix filters** accepting default routes only by design from specific peers and domains.
- Log **next hops, route sources, policy IDs, preferences, and install timestamps** on changes.
- Audit **route redistribution**: moving static/BGP routes into OSPF or other VRFs must not accidentally pull `/0`.

In BGP, **RPKI origin validation** checks **origin AS validity for announced prefixes** against covering ROAs, yet **never authenticates full AS-paths, blocks all route leaks, or replaces filtering `/0` from neighbors**. Never assume "RPKI enabled" justifies learning arbitrary `/0` routes.

## 8. Default Routes and Other Defense Layers

### 8.1. Routing Does Not Replace Firewalls

**Routes decide forwarding hops**, while **firewalls/ACLs decide permitted traffic** at enforcement points. A default route to an Internet gateway does not allow all services; a default route toward a firewall **never guarantees** the firewall holds proper rules.

Conversely, accurate firewall deny rules fail if traffic takes **another next hop skipping that firewall**. Combine **route design + enforcement placement + tests** to prevent bypasses.

### 8.2. NAT and Egress Identity

NAT usually occurs on gateways/firewalls translating private IPs toward the Internet. If egress routing shifts:

- Traffic may exit an interface **lacking matching SNAT**, breaking return paths.
- Public source IPs can change, hitting rejections at partner IP allowlists.
- App and firewall logs record differing pre/post-NAT IPs; correlate using session/NAT mappings.

**NAT is not authentication.** It never proves user or workload access rights. Protecting data and identities requires TLS, authentication, authorization, and monitoring alongside routing.

### 8.3. IDS/IPS and Observability

A default-route change can steer traffic **around IDS/IPS sensors** sitting on the old path. Map all **ingress, east–west, egress, and backup paths** in threat models; ensure logging surfaces route shifts, interface shifts, and traffic shifts across paths.

### 8.4. DNS vs Routing Faults

If users report "can't reach website" after a route edit, isolate:

1. Does DNS return the right IP, or is the client querying the wrong resolver?
2. Do routes exist to both the **resolver IP** and **destination IP**?
3. Does ARP/ND resolve the next hop?
4. Do firewalls/NAT permit both session and reply?
5. Do TLS/apps respond cleanly once transport connects?

DNS errors alone never prove a bad default route, just as a valid default route never guarantees working DNS.

## 9. Default Routes in Cloud and Hybrid Networks

In cloud, **route tables attach to subnets or virtual network resources**; next hops include Internet gateways, NAT gateways, VPN gateways, transit hubs, virtual appliances, or managed endpoints. Precedence between provider-created and user-created routes **varies across cloud providers**.

Conceptual model:

~~~mermaid
flowchart TB
    I["Internet"] --> IGW["Internet gateway / Edge"]
    IGW --> P["Public subnet: reverse proxy"]
    P --> A["Private application subnet"]
    A --> D["Private database subnet"]
    A --> NAT["NAT gateway / egress firewall"]
    NAT --> IGW
    M["On-premises management"] --> VPN["VPN / Transit / Private connection"]
    VPN --> A
~~~

### 9.1. Separating Route Tables by Purpose

| Zone | Conceptual Routes | Effect and Limits |
| --- | --- | --- |
| **Public edge subnet** | Local CIDR; **0.0.0.0/0 → Internet gateway** if needed | Enables Internet paths; inbound access still governed by public IPs, SGs, NACLs, and services |
| **Private application subnet** | Local routes; **0.0.0.0/0 → NAT/egress inspection** per design | Permits controlled outbound via checkpoints; grants no direct inbound from Internet |
| **Private database subnet** | Local routes plus minimal routes to support services; often **no Internet default route** | Shrinks Internet exposure; check backups, monitoring, and valid dependencies |
| **Hybrid subnet / VPN** | Specific routes for on-prem prefixes via VPN/transit; default via designated egress | Prevent VPN-learned 0/0 from hijacking all egress unexpectedly |

In AWS-style setups, IPv4 private subnets commonly route through NAT gateways in public subnets, while public subnets point to Internet gateways. Yet **this is not the sole valid design across all clouds** and proves little by itself. Verify exact route-table semantics, SGs/NSGs, NACLs, gateways, public IPs, and cloud service policies.

### 9.2. IPv6 Egress Differs from IPv4 NAT

Many clouds assign globally routable IPv6 addresses to workloads without traditional IPv4 NAT. Some platforms route **::/0** to an Internet gateway or an **egress-only Internet gateway** blocking externally initiated connections; behavior depends on product and security policies.

**Never assume an IPv4 private subnet behind NAT implies IPv6 enjoys equivalent protection.** Design and test IPv6 routes, inbound/outbound rules, DNS AAAA, and monitoring separately.

### 9.3. Route Leaks Across Peering, Transit, or VPN

Specific prefixes toward partner VPCs/VNets are far safer and easier to audit than accidentally importing **0.0.0.0/0** from another network. If a default leaks across transit:

- Subnet Internet traffic detours through hybrid links or partners unexpectedly.
- Egress bypasses intended firewalls or hits gateways lacking NAT.
- Asymmetric paths break stateful firewalls.
- Egress costs spike or data crosses restricted jurisdictions/policies.

Route propagation/import/export requires explicit **prefix allowlists, owners, VRF/route-table scope, and testing**. A VPN showing "tunnel up" never proves all routes installed and behave properly.

## 10. Inspecting Default Routes on Real Systems

**Run read-only observation commands only on authorized systems.** Example IPs are documentation ranges, never live Internet targets. During triage, inspect configs, state, and logs before touching routes; never delete the default route on a remotely accessed machine, as doing so can sever management connectivity.

### 10.1. Linux: Route Tables, Policies, and Next Hops

~~~bash
# Display IPv4 and IPv6 default routes.
ip -4 route show default
ip -6 route show default

# Display entire main routing table per address family.
ip -4 route show
ip -6 route show

# Query which path the kernel picks to an illustrative IPv4 target.
ip -4 route get 203.0.113.80

# Query path to a documentation IPv6 address.
ip -6 route get 2001:db8::80

# Inspect routing policy rules and all configured tables.
ip rule show
ip route show table all

# View next-hop neighbors and ARP/ND state.
ip neigh show

# View interface IPv4 addresses/networks.
ip -4 address show
~~~

Sample hypothetical output:

~~~text
default via 10.60.10.1 dev eth0 proto dhcp metric 100
10.60.10.0/24 dev eth0 proto kernel scope link src 10.60.10.25 metric 100

203.0.113.80 via 10.60.10.1 dev eth0 src 10.60.10.25 uid 1000
    cache
~~~

Interpretation: the kernel **intends** to send traffic for 203.0.113.80 via gateway 10.60.10.1 under active lookup rules. It **does not prove packets cleared the gateway**, passed firewalls, or reached a responsive endpoint. Under PBR or traffic from another source/mark/interface, lookups can differ; simulate the exact flow context.

### 10.2. Windows: Active Routes and Interfaces

~~~powershell
# View IP addresses, gateways, and DNS per adapter.
Get-NetIPConfiguration

# View full Windows routing table.
route print

# View only IPv4 default route.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'

# View only IPv6 default route.
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix '::/0'

# View IP, DNS, and DHCP server details per adapter.
ipconfig /all

# Trace path to a documentation target with standard probes if authorized.
tracert -d 203.0.113.80
~~~

On Windows, **route metrics and interface metrics** combine in route selection. VPN clients and endpoint management policies also add/modify routes upon connect; compare before and after enabling VPN.

### 10.3. Packet/Flow Evidence to Correlate

| Source | Useful Evidence | Limitations |
| --- | --- | --- |
| **Route table/FIB** | Prefix, next hop, source protocol, preference, install state, VRF | Route presence never proves packets may forward |
| **Routing policy/PBR** | Rules by source/dest/mark/interface, selected table | Wrong lookup context causes false conclusions |
| **ARP/Neighbor table** | Next-hop IP ↔ MAC, interface, reachability state | MACs can be spoofed; stale entries linger in cache |
| **Firewall/session/NAT logs** | Original/translated tuples, zones, policy IDs, egress interfaces | Logs may record only session start/end or sample |
| **VPN/SD-WAN logs** | Tunnel ID, pushed/learned routes, health/selected paths | Tunnel UP never guarantees every route is right |
| **BGP/OSPF route logs** | Neighbors, advertised/received prefixes, origins, route edits | Must compare against import policies and FIB |
| **DHCP/IPv6 RA captures** | Option 3 or RA router lifetime, source, interface | Shows only capture segment; sources can be spoofed |
| **Cloud route tables/audits** | Subnet associations, next-hop resources, config edits | Valid control plane never proves SGs/NAT are valid |

When authorized to capture packets, inspect **before and after enforcement points**, correlating 5-tuples, NAT, routes, and timestamps. Timeouts can stem from routing, firewalls, DNS, MTU, targets, or return paths—**never blame the default route reflexively**.

### 10.4. Symptoms and How to Read Them

| Symptom | Possibilities to Check | Verification Steps |
| --- | --- | --- |
| No default entry, off-subnet targets return unreachable | Missing route or policy selecting another table | Check routing tables/VRFs, source, interface |
| Default route looks right yet no Internet | ARP/ND, upstream, NAT, firewall, DNS, path health | Check neighbors, gateway routes, session/NAT logs |
| Enabling VPN shifts Internet egress IP | Full-tunnel default or PBR shifted | Compare pre/post routes/rules and VPN config |
| Some subnets exit WAN2 while WAN1 is up | PBR/ECMP, specific route, VRF, path tracking | Lookup exact source/dest, ECMP hash, and policies |
| Post-failover only HTTPS/partners fail | NAT/allowlist/TLS/session path shifted | Correlate SNAT IP, flows, and app logs |
| IPv4 clients clean, IPv6 bypasses VPN | Missing ::/0 policy or IPv6 routed via stray gateway | Check RAs, IPv6 routes, VPN, and IPv6 firewalls |
| Firewall allows yet no session seen | Route bypass, wrong capture point, higher-priority rule | Check path, ingress/egress zones, NAT, routing policy |

**Traceroute/tracert** relies on TTL/hop-limit ICMP replies to infer partial paths; silent hops are not necessarily faults, and ECMP, NAT, and firewalls skew probe paths differently from app flows. Never treat traceroute as sole proof of application traffic paths.

## 11. Case Study: Default Gateway Changed by Rogue DHCP

### 11.1. Context

An office uses **10.60.10.0/24** with approved default gateway **10.60.10.1**; Internet traffic must pass through an **edge firewall with NAT and IDS/IPS**. After a new device is plugged into a switch, a group of laptops loses internal services or takes strange Internet paths.

The SOC suspects a **rogue DHCP server** handing out an unauthorized default router. That remains a hypothesis requiring evidence before concluding.

### 11.2. Fictional Evidence

| ID | Source | Observation |
| --- | --- | --- |
| **E1** | Client A / route table | Default route points via **10.60.10.254** instead of 10.60.10.1 |
| **E2** | DHCP client log | Recent DHCPACK contains Option 3 = **10.60.10.254** and an unknown server ID |
| **E3** | Access VLAN packet capture | Unauthorized OFFER/ACK seen for the same client transaction |
| **E4** | Switch/port mapping | Source MAC learned on an access port with a newly attached device |
| **E5** | Edge firewall | Drop in sessions from affected clients; insufficient alone to prove bypass |
| **E6** | Controlled test post-containment | Client gets DHCPACK from valid server, default route 10.60.10.1, traffic hits expected firewall |

### 11.3. Safe Handling Procedure

1. **Snapshot state before modifying:** timestamp, interface, DHCP server identifier, router option, route table, active IP/gateway/DNS, MAC, and VLAN; retain logs per policy.
2. **Verify DHCP source:** match packets, switch ports, inventory, and physical gear; never accuse solely from self-reported IPs or MACs.
3. **Contain the bad source:** enable DHCP snooping on target VLANs/ports or isolate the verified port per change/incident procedure; never shut down shared trunks/APs/uplinks blindly.
4. **Restore leases cleanly:** renew representative clients, confirm default route 10.60.10.1, valid DNS resolvers, and working specific internal routes.
5. **Verify forwarding and policies:** check firewall flow/NAT logs, confirm egress traverses IDS/IPS, and test service access.
6. **Check blast radius:** scan for clients holding unrenewed leases, adjacent VLANs, IPv6 RAs, and unlisted DNS/gateways.
7. **Close incident:** archive evidence IDs, confidence-graded conclusions, approved changes, owners, and recurrence alerts.

**Residual risk:** rogue DHCP is only one way to alter default routes; user VPNs, IPv6 RAs, router admin accounts, or bad cloud policies can also divert paths. Control all route sources matching your architecture.

## 12. Case Study: WAN Failover Works Yet Partner API Fails

### 12.1. Context

A branch has WAN1 and WAN2; normal traffic exits through a firewall using WAN1's SNAT public IP. After WAN1 drops, the default route fails over to WAN2. Users browse the web fine, yet a partner API times out or refuses connections.

### 12.2. Layered Analysis

- **Route:** does lookup for the partner IP use WAN2 per policy, or does a specific route still pin WAN1?
- **NAT:** what is the WAN2 public source IP, and is it on the partner's allowlist?
- **Firewall/session:** do new connections match an allow rule, and are stale WAN1 states lingering?
- **Return path:** do the partner and upstreams hold routes back to the new public IP?
- **VPN/TLS:** if the API crosses a VPN tunnel or mTLS, does the new path satisfy tunnel/auth constraints?
- **DNS:** does hostname resolution point to the right target via approved resolvers?

### 12.3. Architecture Improvements

Document **approved primary/backup egress**, source IPs, partner notification plans, path health SLAs, failback policies, session re-establishment, and business test suites. Failover succeeds only when routes, NAT, firewalls, and critical apps meet defined SLOs.

## 13. Checklist for Default-Route Changes and Testing

### 13.1. Sample Control Specification

~~~yaml
# Review specification only, not router/cloud configuration syntax.
control_id: ROUTE-DEFAULT-008
objective: "Internet egress of user network must traverse approved firewall"
address_families: ["IPv4", "IPv6"]
scope:
  routing_domain: "USER-VRF"
  sources: ["User VLANs"]
allowed_default_next_hops:
  primary: "Approved edge firewall path"
  backup: "Approved secondary inspection path"
denied_conditions:
  - "Unapproved DHCP/RA default gateway"
  - "Default route imported from untrusted routing peer"
  - "Direct Internet egress bypassing inspection"
preventive_controls:
  - "DHCP snooping and RA Guard where supported"
  - "Route advertisement/import filtering"
  - "Change control and least-privilege administration"
detective_controls:
  - "RIB/FIB and next-hop change alert"
  - "Firewall egress/session telemetry"
  - "IPAM and routing policy comparison"
tests:
  - "Approved user traffic egresses through inspection"
  - "Internal route retains more-specific prefix"
  - "Unapproved route advertisement is rejected"
  - "Failover uses approved backup without cross-VRF leak"
owner: "Network Platform / Security Operations"
review_trigger: "ISP, VPN, topology, IPv6, cloud or firewall policy change"
~~~

### 13.2. Positive and Negative Tests

| Test | Scenario | Expected Outcome / Evidence |
| --- | --- | --- |
| **P1 – Normal Internet** | Authorized client accesses external target | Default route and firewall/NAT work, session logged |
| **P2 – Specific internal network** | Client accesses app subnet with dedicated route | Specific route beats /0; traffic never sent to WAN |
| **P3 – Stateful firewall return** | Server replies to permitted session | No path asymmetry dropping valid sessions |
| **P4 – Policy-aligned VPN** | Client enables full/split tunnel | IPv4/IPv6 and DNS follow intended paths without losing VPN endpoint |
| **N1 – Rogue gateway** | Isolated lab injects unapproved DHCPv4 Option 3 / IPv6 RA | Access control blocks or alerts; valid route stays intact |
| **N2 – Untrusted default route** | Simulate /0 import/advertisement from unapproved peer | Route rejected from FIB per policy |
| **N3 – Inspection bypass** | User flow tries reaching Internet via unlisted next hop | No egress allowed outside inspection checkpoint |
| **F1 – Failover** | Cut WAN1 in authorized environment | Backup route activates per thresholds; NAT/required apps work |
| **F2 – Failback** | Restore WAN1 | Returns cleanly without flapping or exceeding SLO |
| **O1 – Observability** | Introduce route edit in staging | Alert records prefix, source, old/new next hop, VRF, interface, time |

Tests can impact connectivity and management. Require **staging or maintenance windows, out-of-band mgmt, rollback, owners, and authorized scope**. Never inject rogue routes or alter prod defaults just to see what happens.

### 13.3. Verification When Live Faults Cannot Be Triggered

When cutting WANs or simulating rogue DHCP is prohibited, you can still:

- Audit **running configs**, backup routes, and active health checks.
- Diff **RIB/FIB, policies, and diagrams** against approved baselines.
- Run platform **route lookup/policy simulation** tools.
- Review historical route changes, past failover logs, and session/NAT traces.
- Test on isolated labs/VRFs or digital twins when available.

Config and simulator evidence reduces uncertainty yet **is not full empirical proof** for every failure mode; reports must state verification depth clearly.

## 14. Monitoring and Incident Response for Routing Security

### 14.1. Key Signals

| Signal / Metric | Why It Matters | Required Alert Context |
| --- | --- | --- |
| **0.0.0.0/0** or **::/0** added, deleted, or next hop changed | Catches wide-reaching path shifts | VRF/table, source protocol, metric, interface, owner |
| Primary → backup or ECMP membership shift | Flags failover/flapping | Health-check state, link state, duration |
| Next-hop ARP/ND entry changes unexpectedly | Signals potential spoofing or unscheduled swap | VLAN/port, MAC, IP, change ticket |
| Default route from unknown BGP/OSPF peer | Flags route injection/leak | Neighbor, prefix filters, route policy, AS/area |
| Egress interface/public source IP changes | Catches NAT/route drift | Workload, VPN/site, source–dest, app impact |
| Sharp shift in IDS/IPS or firewall session counts | Suggests traffic detoured off inspection | Log coverage, backup paths, traffic baseline |
| Cloud or VPN route table modified | Flags control-plane drift | Resource ID, subnet association, actor, audit ID |
| IPv4 fine while IPv6 traffic shifts path | Flags dual-stack gap | ::/0, RA, IPv6 firewall, endpoint state |

### 14.2. Structured Evidence Collection

A default-route incident record should capture:

~~~text
Case ID:
Time window + timezone:
Affected users / network / VRF:
Destination prefix and expected path:
Observed route prefix + next hop + preference:
Source of route (static/DHCP/RA/BGP/VPN/cloud):
Routing policy and route table:
Ingress/egress interface, NAT and firewall policy:
RIB/FIB snapshot + ARP/ND or neighbor state:
Flow / session / route-change logs:
Positive/negative tests with timestamps:
Business impact and residual risk:
Owner / change ticket / rollback:
~~~

Save **before/after snapshots** whenever feasible, documenting active routes and timestamps. Logs suffer clock skew or sampling; never deduce root cause from one syslog line saying "route changed." During security investigations, preserve evidence securely, redact secrets, and track custody.

### 14.3. Distinguishing Network Events from Security Incidents

A default route shifting because an ISP lost signal can be **valid failover**. The exact same change made by an unfamiliar admin account or an unauthorized DHCP server may be a **security incident**. Check policies, change windows, route sources, approved baselines, and real impact before concluding.

## 15. Common Misconceptions

1. **"0.0.0.0/0 points only to address 0.0.0.0."** It is a /0 prefix matching all IPv4; the next hop is separate.
2. **"Having a default route means having Internet."** Routes do not guarantee ARP, NAT, firewalls, DNS, or upstream health.
3. **"Default route beats any route if its metric is lower."** Standard lookups favor longer prefixes before comparing tie-breakers for the same prefix.
4. **"The host's default gateway is the org's entire Internet path."** It only sets the host's first hop; downstream routers apply their own policies.
5. **"Turning on VPN puts all traffic in the tunnel."** Split tunnels, PBR, /1 routes, and IPv6 can bypass it.
6. **"DHCPv6 hands out default gateways like DHCPv4."** IPv6 default routers normally arrive via RA.
7. **"Having a firewall rule means all traffic crosses that firewall."** Route bypasses or backup WAN links can skip sensors/policies.
8. **"WAN interface UP means the default route works."** Upstream may be blackholed; verify end-to-end path health.
9. **"Route failover succeeded means all apps succeeded."** SNAT IPs, firewall state, VPNs, DNS, and inbound paths can break.
10. **"Two default routes are always an error."** Intentional backups or ECMP use them; evaluate preference, policy, and topology.
11. **"/0 shifts don't hurt security if TLS is on."** Route changes can still drop traffic, leak metadata, cause DoS, or bypass monitoring.
12. **"RPKI stops all route leaks and authenticates the full BGP path."** RPKI origin validation checks prefix origin against ROAs only and never replaces route filters.
13. **"Routes in the table always forward as expected."** PBR, VRFs, FIBs, adjacencies, NAT, firewalls, and session state still intervene.
14. **"::/0 needs no checks if IPv4 is locked down."** Dual-stack endpoints can exit via IPv6 outside expected IPv4 checkpoints.
15. **"Traceroute hiding a hop means that hop drops everything."** ICMP/TTL filtering and asymmetric return paths hide hops while app packets pass freely.

## 16. Practice Exercises and Suggested Answers

### Exercise 1 — Prefix-Based Route Selection

A router holds:

~~~text
10.0.0.0/8       via 10.60.10.3
10.60.20.0/24    via 10.60.10.2
0.0.0.0/0        via 198.51.100.1
~~~

**Question:** which route handles traffic to **10.60.20.15** and **203.0.113.80**? If the default route has a lower metric than /24, does it win?

**Hint:** 10.60.20.15 uses **10.60.20.0/24**, and 203.0.113.80 uses **0.0.0.0/0** absent a better match. Metric does not let /0 beat /24 in standard lookups.

### Exercise 2 — Laptop With Full-Tunnel VPN

A laptop holds an IPv4 default via Wi-Fi and another via VPN. Security wants all app Internet traffic to egress through the VPN. Is checking **ip -4 route show default** enough?

**Hint:** no. Inspect actual routes to targets, policy routing, /1 or specific routes, DNS, IPv6 **::/0**, the VPN endpoint route, and egress logs. Also verify return paths and app behavior.

### Exercise 3 — Spoofed Default Route on LAN

A client uses unapproved gateway **10.60.10.254**, yet HTTPS apps still work smoothly. Can you ignore the alert?

**Hint:** no. Check DHCPACK/Option 3, IPv6 RAs if relevant, route tables, ARP/ND, and switch ports. Working HTTPS never proves policy compliance; rogue gateways expose metadata, enable monitoring, or threaten future availability.

### Exercise 4 — Default Route in a Private Cloud Subnet

An app in a private subnet needs external update servers. **0.0.0.0/0** currently points straight to an Internet gateway, yet the workload lacks a public IP and policy mandates egress through NAT/inspection.

**Hint:** inspect cloud semantics, route-table/subnet associations, NAT gateways or private endpoints, security policies, egress logs, and IPv6 needs. Never assume pointing /0 at an Internet gateway ensures either connectivity or security.

### Exercise 5 — Misrouted WAN Failover

WAN1 fails, WAN2 takes traffic, and a partner API breaks. Network ops wants to flip all firewall rules to Allow Any–Any to test. What is a lower-risk analysis path?

**Hint:** check effective default/specific routes, SNAT public IP, partner source allowlists, session/NAT logs, VPNs, and return paths. Use authorized tests and narrow reversible edits rather than opening broad rules blindly.

### Exercise 6 — Building a Threat → Control → Evidence Matrix

Design a setup with **USER VRF**, **DATA VRF**, **two ISPs**, **remote VPN**, and **cloud workloads**. For each zone, specify:

- Should **0.0.0.0/0** or **::/0** exist, and which next hops are approved?
- Is the default learned from static, DHCP/RA, BGP, VPN, or cloud route tables?
- Which routes **must never import/leak** into other VRFs?
- Which firewalls/NAT/IDS/IPS must sit along **primary and backup paths**?
- Which positive/negative/failover tests and logs prove correctness?

**Hint:** begin with **trust boundaries and business-flow diagrams**, place specific needed routes first, assign default routes only to zones needing them, and add monitoring, owners, and rollback steps.

## 17. Summary

The **default route** acts as routing's fallback path: **0.0.0.0/0** in IPv4 and **::/0** in IPv6. It triggers only when no more-specific match exists in the active table and policy. Actual forwarding still depends on **next hops, route preferences, PBR/VRFs, ARP/ND, NAT, firewalls, and link health**.

In network security, govern **who can alter or advertise default routes**, where they install in the FIB, and which enforcement points primary and backup paths cross. DHCP snooping, RA Guard, route filtering, least-privilege admin, BGP/OSPF policies, segmentation, IDS/IPS monitoring, and failover verification curb **route hijacks, route leaks, blackholes, and inspection bypasses**. A path is sound only once verified to **reach the right target, traverse required controls, preserve return routing, and support legitimate business flows**.
