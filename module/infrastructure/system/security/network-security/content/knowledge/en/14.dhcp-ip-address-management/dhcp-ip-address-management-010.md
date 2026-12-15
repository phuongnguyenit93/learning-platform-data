# IPv6 Address Management: Managing Addresses, Prefixes, and Device Identity

**IPv6 address management** is the process of planning, allocating, recording, monitoring, and reclaiming IPv6 addresses and **network prefixes** across a system's lifecycle. Compared to IPv4, IPv6 is not merely a longer address: a single interface can simultaneously hold a **link-local address, global unicast addresses, ULA addresses, and temporary addresses**, and those addresses can be generated through several distinct mechanisms.

Consequently, when an administrator asks "which device is using this address?", the answer does not necessarily reside in a **DHCP lease table**. Devices can self-configure addresses using **Stateless Address Autoconfiguration (SLAAC)**; operating systems can rotate multiple source addresses over time; or a router can receive an entire delegated prefix via **DHCPv6 Prefix Delegation** to distribute downstream to subnetworks.

Within the **SECURITY_NETWORK_SECURITY** module, IPv6 address management ties directly into network segmentation, firewalls, NAC, VPNs, DNS protection, IDS/IPS, and cloud networking. A sound design must satisfy three goals concurrently: **sufficient addresses and stable routing; zone-accurate access policies; and the ability to correlate addresses with assets, users, and security events when needed**.

> **Scope:** This lesson uses documentation prefixes and hypothetical internal networks, not details of any live production system. Inspection commands apply solely to devices/labs you are authorized to administer. IPv6 offers multiple deployment choices; never force a single DHCPv6/SLAAC formula onto every OS, device, and cloud platform.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **link-local, global unicast, unique local, multicast, and temporary IPv6 addresses** by scope of use.
2. Design a **/48 → /56 → /64** allocation tree for an enterprise, branches, and VLANs without violating prefix boundaries.
3. Explain **Router Solicitation (RS), Router Advertisement (RA), SLAAC, Duplicate Address Detection (DAD)**, and address lifecycle states.
4. Compare **SLAAC, stateful DHCPv6, stateless DHCPv6, DHCPv6 Prefix Delegation (PD)**, and static configuration.
5. Build an **IP Address Management (IPAM)** model integrating DNS, DHCPv6, switches, NAC, routers, and endpoint telemetry.
6. Identify threats from **rogue RA, rogue DHCPv6, Neighbor Discovery spoofing, prefix changes, and overlooked IPv6 policies**.
7. Test from client, gateway, and monitoring perspectives to verify **connectivity, DNS resolution, allocation, and attribution**.

## 2. IPv6 Address Types You Must Know

IPv6 uses **128-bit** addresses, typically written as eight 16-bit hexadecimal groups separated by colons. Leading zeros and contiguous zero groups may be compressed per standard rules, without arbitrarily altering prefix boundaries.

| Address Type | Prefix or Identification | Role and Notes |
|---|---|---|
| **Link-local unicast** | Within **`fe80::/10`**; commonly uses **`fe80::/64`** on interfaces | On-link communication, used for Neighbor Discovery and next-hops; never routed across routers |
| **Global Unicast Address (GUA)** | Most current Internet allocations lie in **`2000::/3`** | Routable per policy; holding a GUA does not mean firewalls allow Internet access |
| **Unique Local Address (ULA)** | **`fc00::/7`**; deployments typically use **`fd00::/8`** with self-generated Global ID per rules | For internal networks; not intended for public Internet routing |
| **Multicast** | **`ff00::/8`** | One-to-many delivery, including groups used by ND and DHCPv6; IPv6 has no IPv4-style broadcast |
| **Loopback** | **`::1/128`** | Communication with the host itself |
| **Unspecified** | **`::/128`** | Indicates absence of an assigned address in specific contexts; never assigned to a device |
| **Documentation** | **`2001:db8::/32`** | Reserved for examples, diagrams, and docs; never used on operational Internet |

**Never treat "public address" as synonymous with "reachable from the Internet."** GUAs may be routable inside a system, yet **firewalls, security groups, ACLs, routes, NAT64/proxies, or application policies** still govern actual reachability.

### An Interface Can Hold Multiple Addresses

~~~text
Laptop (single Wi-Fi interface)
    |
    +-- fe80::...                   Link-local
    |
    +-- 2001:db8:1200:100a::...    Stable GUA in lab prefix
    |
    +-- 2001:db8:1200:100a::...    Separate temporary GUA
    |
    +-- fd12:3456:789a:10::...     ULA if network advertises a ULA prefix
~~~

Addresses coexist with distinct **preferred lifetimes** and **valid lifetimes**. An address may remain valid for existing sessions while no longer preferred for new outbound connections. Therefore, IPAM must model a **one asset – many addresses – many timestamps** relationship instead of pinning one host to one permanent IPv6 address.

## 3. Prefix Planning: Managing Networks Instead of Counting Single Addresses

In IPv6, the primary unit of governance is normally the **prefix** rather than individual host addresses. This simplifies zone separation, routing permissions, firewall tables, branch allocations, and automation.

A common hierarchical model:

~~~text
Organization:  2001:db8:1200::/48
                   |
         +---------+---------+
         |                   |
Site A:  2001:db8:1200:1000::/56
Site B:  2001:db8:1200:2000::/56
         |
         +-- 2001:db8:1200:100a::/64   Employee VLAN
         +-- 2001:db8:1200:1014::/64   Server VLAN
         +-- 2001:db8:1200:1032::/64   Guest VLAN
~~~

**The `2001:db8` addresses above are strictly examples.** In live networks, GUA prefixes must come from legitimate allocations (ISP, RIR under policy, cloud provider, etc.) and be routed accordingly.

### Why Is /64 Typically the Host Network Unit?

Traditional SLAAC for unicast addresses relies on a **/64** prefix so hosts form a 64-bit Interface Identifier (IID). Arbitrarily shrinking subnets to **/80, /112, or /120** while expecting every OS to run SLAAC normally is a frequent design mistake.

Certain specialized cases have their own conventions—for instance, **/127 on router-to-router links** per relevant technical guidance. That is **not a default template** for LANs hosting SLAAC endpoints.

### Checking Bit Boundaries: /48, /56, /64

| Level | Sample Prefix | Which Bits Are Fixed? | Illustrative Use |
|---|---|---|---|
| Organization | **`2001:db8:1200::/48`** | First three hextets | Allocates entire site space |
| Site A | **`2001:db8:1200:1000::/56`** | First three hextets + high 8 bits of fourth hextet | Site A holds `/64`s with fourth hextet **`1000` to `10ff`** |
| Employee VLAN | **`2001:db8:1200:100a::/64`** | First four hextets | Host network prefix |
| Server VLAN | **`2001:db8:1200:1014::/64`** | First four hextets | Separate host network prefix |
| Site B | **`2001:db8:1200:2000::/56`** | First three hextets + different high 8 bits of fourth hextet | Site B does not overlap Site A |

Mathematically, one **/48** holds **65,536 `/64` prefixes**; each **/56** holds **256 `/64` prefixes**. That is theoretical segmentation capacity, not a mandate to consume them all. Real allocations must leave headroom for **sites, dev/test/prod, guest networks, IoT, DMZ, management, and growth**.

**Never infer prefixes blindly from VLAN IDs:** you may choose mnemonic mappings, yet VLAN is Layer 2 while IPv6 prefix is Layer 3. Your planning table must serve as the **source of truth** for routes, RAs, firewalls, and DNS.

## 4. Address Configuration and Prefix Distribution Mechanisms

| Mechanism | Who Assigns or Generates Address? | Role of RA | When Used? |
|---|---|---|---|
| **SLAAC** | Host self-generates from on-link advertised prefix | Requires RA with suitable Prefix Information Option allowing autoconfig | User LANs, SLAAC-capable device networks |
| **Stateful DHCPv6** | DHCPv6 server assigns addresses on request with lease state | RA still normally supplies default router / on-link info | Networks seeking server-managed allocations where clients support it |
| **Stateless DHCPv6** | Address usually from SLAAC; DHCPv6 supplies supplemental info (e.g., DNS) | RA and control flags signal host to query supplemental service | SLAAC networks needing extra options |
| **Static / managed config** | Administrator or automation sets address/prefix | May learn default route from RA or configure explicitly | Gateways, appliances, infrastructure services needing stable IDs |
| **DHCPv6 Prefix Delegation** | Server delegates a **prefix** to a requesting router/client | Receiving router can advertise `/64`s downstream onto its own LANs | CPEs, branch offices, downstream distribution routers |

**Not all operating systems support stateful DHCPv6 equally.** For example, certain mobile platforms favor SLAAC and will not acquire addresses via stateful DHCPv6. When designing Wi-Fi/BYOD, test actual device fleets rather than assuming setting the RA `M` flag forces every host into DHCPv6.

### Commonly Confused Concepts

- **DHCPv6 does not deliver a default gateway like DHCPv4 Option 3.** Default router info normally arrives via **IPv6 Router Advertisements (RAs)** or static config.
- **SLAAC does not mean "no DNS."** Hosts can learn resolvers via **RA RDNSS (RFC 8106)** or another mechanism depending on OS.
- **Stateless DHCPv6 does not mean "no DHCP traffic."** It still runs the DHCPv6 protocol, merely without maintaining server-side address leases.
- **Stateful DHCPv6 also does not authenticate users.** Leases and DUIDs are operational data, never substitutes for NAC/802.1X, IAM, or device certificates.

## 5. How Do SLAAC and Router Advertisements Work?

IPv6 Neighbor Discovery (ND) uses **ICMPv6** messages. Hosts can listen for periodic RAs or proactively transmit a **Router Solicitation (RS)** to fetch parameters sooner.

~~~text
Host                         Router in VLAN
 |                                  |
 | --- Router Solicitation (133) -->|
 |                                  |
 |<-- Router Advertisement (134) ---|
 |    Prefix 2001:db8:1200:100a::/64
 |    Default router lifetime
 |    A/L, M/O flags per design
 |    DNS RDNSS/DNSSL if supported
 |                                  |
 | Generate suitable IID address    |
 |                                  |
 | -- Neighbor Solicitation (135) ->|  DAD/ND within link scope
 |<-- Neighbor Advertisement (136) -|  Occurs if address already taken
 |                                  |
 | Complete address verification    |
 | Select source address & route    |
~~~

This diagram shows conceptual flow; during DAD, a host transmits a Neighbor Solicitation for its tentative address to check uniqueness and **expects no Neighbor Advertisement reply** if free. If no conflict reply arrives within the protocol window, the address enters normal use.

### RA Fields to Inspect

| Component | Meaning |
|---|---|
| **Router Lifetime** | How long the advertising router may serve as default router |
| **Prefix Information Option (PIO)** | Advertised prefix and attributes for hosts |
| **A flag in PIO** | Indicates prefix may be used for SLAAC per supported rules |
| **L flag in PIO** | Indicates prefix is on-link; does not imply firewall access |
| **M flag in RA** | Signals to use DHCPv6 for stateful addresses when supported |
| **O flag in RA** | Signals to use DHCPv6 for other configuration parameters |
| **RDNSS/DNSSL** | DNS resolver and search domain options via RA if supported |
| **Preferred/Valid Lifetime** | Governs address preference window and overall validity window |

**M and O flags are not universal hard mandates for every OS.** Selection among SLAAC, DHCPv6, DNS, and address retention depends on platform and client settings. A single host can also accumulate addresses from multiple mechanisms simultaneously.

### Default Route Is Not a DNS Server

A machine can hold a **valid IPv6 GUA without a default route** if RAs are dropped or router lifetime is zero/stale. Conversely, it can hold a default route yet **fail name resolution** if RDNSS/DHCPv6 DNS is wrong or resolvers are unreachable. These are two distinct faults requiring separate checks.

## 6. DAD, Neighbor Discovery, and Address Lifecycles

**Duplicate Address Detection (DAD)** helps hosts spot collisions before activating a unicast address in the relevant scope. ND also resolves neighbors' Layer-2 addresses, performs Neighbor Unreachability Detection, and handles core IPv6 link mechanics.

### Tentative, Preferred, and Deprecated Addresses

| State / Concept | Practical Meaning |
|---|---|
| **Tentative** | Address undergoing DAD and not yet usable for normal communication |
| **Preferred** | Address eligible to be chosen for new outbound connections per source-selection rules |
| **Deprecated** | Address no longer preferred for new connections, yet still valid for established sessions |
| **Valid lifetime** | Duration the address remains valid; once expired, it must stop being used per rules |
| **Temporary address** | Privacy-generated address with its own shorter lifecycle alongside stable addresses |

Changing **Preferred Lifetime** or **Valid Lifetime** in RAs affects all hosts on the link. Specifically during **renumbering**, never assume dropping valid lifetime in an RA immediately purges old addresses on every host: SLAAC standards enforce lifetime rules preventing spoofed RAs from abruptly invalidating active addresses. Test target operating systems and plan transition windows.

### What ND Does Not Guarantee

- ND/RA alone provides **no proof of trusted source authenticity** without added defenses.
- Neighbor caches reflect **transient observations**, not a complete asset catalog.
- A GUA can vanish from an interface or rotate over time without any DHCP lease event.
- DAD never replaces **device identification, NAC, or anti-spoofing protections**.

## 7. Stateful DHCPv6: Addresses, Leases, and DUID

**DHCPv6** assigns addresses and parameters to supporting clients. It typically uses **UDP port 546 on clients** and **UDP port 547 on servers/relays**. Unlike DHCPv4, it relies on **appropriate multicast addresses** rather than IPv4 broadcast.

A common stateful DHCPv6 exchange:

~~~text
DHCPv6 Client               Relay (if present)              DHCPv6 Server
      |                            |                           |
      |  SOLICIT ----------------->|-------------------------->|
      |<--------------------------|<----------------- ADVERTISE|
      |  REQUEST ---------------->|-------------------------->|
      |<--------------------------|<-------------------- REPLY|
      |                            |                           |
      |  RENEW / REBIND per lifetimes and conditions           |
      |                            |                           |
~~~

**Rapid Commit** can shorten exchanges to two messages when both client and server support and enable it. Never claim every DHCPv6 exchange always uses four messages.

### Key Identifiers

- **DUID (DHCP Unique Identifier):** protocol-level client/server identifier. DUID does not necessarily equal MAC and can change on OS reinstall or config reset.
- **`IA_NA`:** Identity Association for Non-temporary Addresses, typically used for stateful DHCPv6 host addresses.
- **`IA_PD`:** Identity Association for Prefix Delegation, used when routers/clients request delegated prefixes.
- **Lease lifetimes:** preferred/valid lifetimes and renewal milestones; distinguish these from RA lifetimes.
- **Relay metadata:** forwards requests across networks and can bind interface/link context when configured.

**A DUID is not cryptographic proof that a user owns an address.** IPAM must join timestamps, switch ports, VLANs, NAC/RADIUS, asset inventory, and endpoint logs for accurate investigations.

### DHCPv6 Relay When the Server Sits Outside the VLAN

Link-local multicast DHCPv6 messages do not cross routers like arbitrary unicast packets. In centralized-server designs, configure a **DHCPv6 relay** on routers/gateways or supporting devices with matching routes and firewall rules. If the relay fails, clients may still receive RA/SLAAC normally while **failing to get DHCPv6 parameters**, easily mistaken for general routing failure.

## 8. DHCPv6 Prefix Delegation (PD): Allocating to Routers, Not Just Hosts

DHCPv6 PD is used when a router needs a **delegated prefix** to serve networks behind it—commonly branch routers, CPEs, or gateways distributing `/64`s across internal LANs.

~~~text
            [Upstream / DHCPv6 PD Server]
                         |
                  Delegates /56
                  2001:db8:1200:1000::/56
                         |
                 [Branch Router]
                         |
          +--------------+---------------+
          |                              |
      Employee LAN                  IoT LAN
  2001:db8:1200:100a::/64    2001:db8:1200:101e::/64
          |                              |
         RA                             RA
          |                              |
       IPv6 hosts                    IPv6 devices
~~~

**Prefix Delegation grants usage rights over an address block to a router; it does not create firewall rules or segmentation policies.** When a router receives a new prefix due to ISP change, lease expiry, or infrastructure renumbering, downstream LANs must **renumber**, updating RAs, routes, DNS, and network policies. Avoid hardcoding all access rules to a dynamic prefix without synchronization.

### Distinguish WAN Prefix from Delegated Prefix

A router can hold an IPv6 address on its WAN uplink alongside a separate PD prefix for internal LANs; they are **two distinct objects**. Holding a WAN address does not guarantee PD succeeded, and holding PD does not guarantee every LAN received RAs or routes properly.

**IPAM must track "delegated prefix → owning router → downstream subnets → delegation lifetime → deployment state."**

## 9. Stable Addresses, Privacy Extensions, and Attribution

In IPv6, interfaces generate IIDs in multiple ways. Never assume **IIDs always embed MACs via EUI-64**. Modern operating systems generate stable opaque addresses that hide MACs while also generating temporary addresses.

| Mechanism | Purpose | Implication for IPAM |
|---|---|---|
| **Static configuration** | Predictable names and endpoints for servers/infrastructure | Manage duplicates, routes, DNS, and manual/automated edits |
| **DHCPv6 address lease** | Server logs allocations when client supports it | Lease exists, yet still correlate DUID with asset, time, and identity |
| **Stable SLAAC IID (e.g., RFC 7217)** | Stable within a prefix/interface context without exposing MAC | No DHCP lease required; prefix changes alter the address |
| **Temporary/privacy address (e.g., RFC 8981)** | Reduces cross-session network tracking | One device holds multiple changing addresses; requires session telemetry |

### What Should Be Recorded?

In user networks, anchor on **asset identity and connection context**, then attach observed IPv6 addresses:

~~~text
Asset ID / Owner / Device identity
             |
    NAC session / 802.1X / Wi-Fi AP / switch port
             |
         VLAN / prefix
             |
   Observed IPv6 address(es)
             |
   First seen / last seen / flow session
~~~

**Never build device identification solely from a single IPv6 address.** Privacy addresses, DHCPv6 DUIDs, VM/container lifecycles, and VPNs cause rapid address turnover. Tracing an incident requires knowing **which asset held that address at that exact time**, not merely who owns the prefix today.

## 10. IPAM: Source of Truth for Prefixes and Assets

**IP Address Management (IPAM)** governs address space, allocation permissions, live utilization, and DNS/DHCP linkages. For IPv6, IPAM cannot be a static spreadsheet of server IPs.

### Recommended Data Model

| Entity | Useful Fields |
|---|---|
| **Address block / prefix** | IPv6 prefix, prefix length, parent, status, allocation source, owner, region |
| **Site / security zone** | Site, VLAN/VRF, subnet, purpose, trust tier, and policy |
| **Gateway / RA config** | Interface, advertised prefix, A/L/M/O, router lifetime, RDNSS, and change source |
| **DHCPv6 scope / pool** | Pool, server/relay, DUID/`IA_NA`, PD delegations, leases, and history |
| **Address observation** | IPv6, hostname/asset, interface, evidence source, first/last seen |
| **DNS association** | AAAA/PTR names, zone admin, approver, TTL |
| **Routing/security policy** | Routes, VRF, firewall zone, ACLs, owner, and change ID |
| **Lifecycle** | Reserved, assigned, deprecated, released, quarantined, pending validation |

IPAM commonly blends **planned (desired state)** and **observed (runtime state)** data. They do not always match:

- Desired: "Employee VLAN at Site A uses `2001:db8:1200:100a::/64`."
- Observed: "A host still holds an address in the old prefix after an RA change."
- Desired: "Static server receives AAAA from internal DNS."
- Observed: "A host changed addresses while DNS still points to the old one."

Reconcile discrepancies via change management; **never auto-purge unfamiliar addresses** before verifying whether they are privacy addresses, legitimate hosts, or valid routing paths.

### Prefix Approval Workflow

1. Identify site and demand group: employee, server, IoT, guest, management, DMZ, VPN.
2. Select a parent prefix with clear ownership.
3. Carve child prefixes **without overlapping bit boundaries**, reserving growth space.
4. Bind prefix to VRF/VLAN, gateway, RA/DHCPv6, and DNS using managed templates.
5. Review firewall policies for both **IPv6 and IPv4** in dual-stack environments.
6. Test clients and gateways before production rollout.
7. Record change version, timestamp, owner, and rollback plan.

## 11. Integrating IPAM with DNS and DHCPv6: DDI

**DDI** groups **DNS, DHCP, and IPAM** functions. These systems interlock closely yet remain distinct.

| Component | Primary Data | Why Reconcile? |
|---|---|---|
| **IPAM** | Prefixes, assets, allocation ranges, owners, states | Prevents overlaps, enforces segmentation, retains history |
| **DHCPv6** | Address/PD leases and options for DHCPv6 clients | Misses SLAAC-only hosts |
| **DNS AAAA** | Name → IPv6 address | Goes stale when host addresses rotate |
| **Reverse DNS PTR** | IPv6 address → name under **`ip6.arpa`** | Not proof of ownership or secure identity |
| **RA/RDNSS** | Prefixes, default router, on-link DNS options | Supplies settings to non-DHCPv6 hosts |

### AAAA and PTR Are Not Authoritative Identity Sources

Example lab server:

~~~text
app01.lab.example.test.     AAAA     2001:db8:1200:1014::10

Reverse DNS:
  PTR under matching ip6.arpa branch
  may point back to app01.lab.example.test.
~~~

**AAAA** and **PTR** support resolution and operations, yet records can be misconfigured, stale, or missing. PTR never proves the host holding an IP matches the hostname returned. Security investigations require **NAC, asset inventory, OS logs, connections, and timestamps**.

### Dynamic DNS and Update Permissions

When using **Dynamic DNS updates**, restrict who can create/edit records, use authenticated channels, and scavenge stale entries. Never let arbitrary clients overwrite AAAA/PTR records of other assets. SLAAC temporary addresses should generally not be registered into DNS; registering every privacy address bloats zones and erodes privacy.

### RA RDNSS and DHCPv6 DNS

Networks can advertise DNS resolvers via **RA RDNSS**, **DHCPv6**, or endpoint config. Clients prioritize sources differently across OSes. When diagnosing "has IPv6 yet cannot browse," isolate:

1. Does the host have a valid IPv6 address with zero DAD failures?
2. Is a default route present?
3. Is an IPv6 DNS resolver (or reachable IPv4 resolver) configured?
4. **Where** did the DNS configuration come from?
5. Is a firewall blocking DNS, ICMPv6, or the IPv6 path to the target?

## 12. Securing RA and Neighbor Discovery

IPv6 RA and ND operate at link scope, meaning untrusted devices on the same VLAN pose risks if switches/endpoints accept spoofed or misconfigured messages.

### 12.1. Rogue Router Advertisements

A device emitting **unauthorized RAs** can push unintended default routes or prefixes to hosts, causing outages, suboptimal routing, or traffic interception via an untrusted device. Blast radius depends on VLAN, switch features, host OS, and deployed protections.

**Defenses:**

- **RA Guard** on supporting switches, permitting RAs only from trusted router ports.
- Separate user/guest/IoT VLANs to shrink blast radius and lateral movement paths.
- Define trusted interfaces/trunks and audit uplinks and redundant links.
- Monitor RA sources, unexpected router lifetimes, prefixes, and RDNSS options.
- Test RA Guard handling of **IPv6 extension headers/fragmentation** and hardware revisions; never assume legacy implementations block all evasion variants.

### 12.2. Rogue DHCPv6 and Untrusted DNS Settings

An unauthorized DHCPv6 server can inject unapproved addresses or rogue DNS resolvers if accepted by clients. **DHCPv6 Guard/Snooping** on supporting switches restricts which ports may transmit DHCPv6 server replies. Remember DHCPv6 **is not the standard default-gateway source**, so DHCPv6 defenses never replace RA Guard.

### 12.3. ND Spoofing and Neighbor Caches

Neighbor Solicitation/Advertisement messages resolve on-link neighbors. Abuse or misconfiguration can poison neighbor tables. Mitigate via appropriate switch protections, segmentation, anomaly monitoring, and NAC/endpoint controls. Standards like **SEND (Secure Neighbor Discovery)** exist yet lack uniform real-world deployment; verify actual support before relying on them.

### 12.4. Do Not Block All ICMPv6

ICMPv6 is **essential** to IPv6: RA/RS, NS/NA, Packet Too Big for Path MTU Discovery, and critical error messages. A firewall dropping all ICMPv6 breaks IPv6 even when TCP/UDP rules allow traffic.

**Proper policy filters by message type, scope, interface, and trusted source**, permitting essential ICMPv6 flows per design. Link-local RA/ND messages do not follow the same cross-router forwarding model as end-to-end ICMPv6 error messages.

## 13. IPv6 Firewalls, Segmentation, and NAC

An organization with a tightly secured IPv4 network can inadvertently leave IPv6 open if routers, clients, or cloud services run dual-stack without equivalent IPv6 rulesets.

| Risk | Example | Mitigation |
|---|---|---|
| **IPv6 policy gap** | IPv4 blocks guest → server, while IPv6 routes directly | Maintain independent IPv6 access matrix; test dual-stack |
| **IP unlinked from role** | Firewall sees only GUA, lacking user/device context | Correlate NAC/RADIUS/802.1X, VLAN, EDR, and IPAM |
| **Rotating source addresses** | Privacy address changes while rule pins a `/128` | Prefer zone/role/identity policies; evaluate prefix rules carefully |
| **East–west flows** | Same-VLAN hosts talk without hitting perimeter firewall | Host firewalls, microsegmentation, or internal controls |
| **Guest/IoT networks** | Devices self-configure IPv6 and reach internal assets | Separate zones, enforce RA, DNS, and connectivity controls |
| **Dual-stack VPN** | VPN restricts IPv4 while IPv6 leaks directly outside tunnel | Verify routes, DNS, split-tunnel, and host firewalls |

**IPv6 does not need NAT to be secure.** Stateful firewalls enforce **deny unsolicited inbound**, allowing only required new connections and stateful return traffic. Lacking NAT does not mean hosts must accept arbitrary inbound connections—and NAT never replaces authentication or application authorization.

## 14. IPv6 in Cloud, Containers, and Virtual Infrastructure

Cloud providers support attaching IPv6 prefixes/addresses to VPCs/VNets, subnets, NICs, load balancers, and workloads; SLAAC/DHCPv6 behavior, route distribution, and DNS **do not necessarily mirror physical Ethernet LANs**.

### Items to Manage

- **Prefix source:** provider-assigned, BYOIP via supported mechanism, or organizationally managed?
- **Subnet boundaries:** platform-specific prefix sizes and limits; do not blindly apply campus LAN templates.
- **Route tables:** IPv6 default routes, peering/transit, VPNs, and internal links can diverge from IPv4.
- **Security groups/NSGs/NACLs:** write explicit IPv6 rules; IPv4 rules never apply automatically to IPv6.
- **DNS AAAA and service discovery:** decide which services advertise IPv6; test TLS/certificates and apps.
- **Egress:** govern outbound connections and flow-log visibility for GUA-bearing workloads.
- **Lifecycle:** IP/address attachments shift upon VM/pod recreation or autoscaling.

### Containers / Kubernetes

Kubernetes supports IPv4-only, IPv6-only, or dual-stack depending on version and CNI. **Pod CIDRs, Service CIDRs, node addressing, DNS, and NetworkPolicies** must align. Never assume switching a cluster to dual-stack means legacy IPv4 NetworkPolicies cover IPv6.

Cluster IPAM typically belongs to the **CNI or platform** rather than a traditional DHCPv6 lease table. Attribution requires joining pod/namespace/node/service account with IP and **time window**, since IPs recycle quickly.

## 15. Monitoring and Attributing IPv6 Addresses

During an incident, SOC analysts may see a log entry:

~~~text
timestamp: 2026-11-28T10:15:00+07:00
src_ipv6:  2001:db8:1200:100a:abcd::25
dst_ipv6:  2001:db8:1200:1014::10
protocol:  tcp
dst_port:  443
action:    allow
zone:      employee-to-application
~~~

This is a **hypothetical lab log**. The source IPv6 address alone is **insufficient** to identify a person or process. Verification steps:

1. **IPAM:** which site, VLAN/VRF, and policy own that prefix?
2. **NAC/Wi-Fi/switch:** which endpoint was attached during that window, on which port/AP and session?
3. **DHCPv6:** is there a matching lease? If not, the host may use SLAAC or static config.
4. **Neighbor caches and router logs:** was an IPv6–link-layer mapping observed in that timeframe? Caches may have expired.
5. **EDR/host:** which interface and process owned/used that address when opening the session?
6. **Flows/NAT/proxies/VPNs:** did any intermediary translate source or network context?
7. **Application/IAM:** which account sent the request? An IP never proves application-layer user authentication.

### Correlation Data Template

| Field | Role |
|---|---|
| Timestamp + timezone | Prevents misattributing addresses reused at other times |
| Prefix, VRF, VLAN, interface | Establishes policy boundaries and enforcement points |
| Observed `/128` IPv6 | Exact address in the event |
| Source of observation | EDR, flow log, DHCPv6, ND cache, Wi-Fi AP, or router |
| Asset/device ID | Managed device identifier |
| NAC/RADIUS session | Network access and entitlement proof at event time |
| Application identity | Verified user account, service account, or token |
| First/last seen | Bounds attribution window for temporary addresses |
| Confidence / reviewer | Certainty tier and analyst review |

**Privacy note:** avoid storing all temporary IPv6 addresses indefinitely. Logs must follow RBAC, retention limits, investigative necessity, and data-protection policies. IP addresses can constitute personal data in certain legal jurisdictions.

## 16. A Verifiable IPv6 Address Management Design

**Hypothetical scenario:** an enterprise operates Site A with employees, servers, guests, and IoT devices. The organization holds a sizable IPv6 block, illustrated here as **`2001:db8:1200::/48`**. Laptops use SLAAC, servers use managed addresses, and a firewall enforces boundaries between zones.

### 16.1. Allocation Table

| Component | Lab IPv6 Prefix | Mechanism | Security Requirements |
|---|---|---|---|
| Site A | **`2001:db8:1200:1000::/56`** | Allocated from IPAM for site | No overlap with Site B |
| Employee VLAN 10 | **`2001:db8:1200:100a::/64`** | SLAAC + RA DNS or matching config | NAC/802.1X, host firewall, access approved apps only |
| Server VLAN 20 | **`2001:db8:1200:1014::/64`** | Static or automation/IPAM | Stable DNS AAAA, strictly needed flows only |
| Guest VLAN 50 | **`2001:db8:1200:1032::/64`** | SLAAC | Block access to internal assets; Internet per policy |
| IoT VLAN 30 | **`2001:db8:1200:101e::/64`** | Matched to device capabilities | Connect solely to approved management services |
| Site B | **`2001:db8:1200:2000::/56`** | Separate block from Site A | Independent routing and IPAM |

Hex values **`100a`, `1014`, `101e`, `1032`** all lie within `/64` slices of **`2001:db8:1200:1000::/56`**. Mapping VLAN IDs to hex nibbles aids memorability, strictly as an **illustrative convention**.

### 16.2. Intended Access Flows

~~~text
         [Employee VLAN 10 /64]
                    |
               [L3 gateway]
                    |
           [Stateful Firewall]
           /        |        \
      [Server]   [Guest]    [IoT]
       VLAN 20   VLAN 50   VLAN 30

 Employee -> App HTTPS/443:           ALLOW per policy
 Employee -> DB directly:             DENY
 Guest -> internal zones:             DENY
 IoT -> approved management system:   Restricted ALLOW
 Other flows:                         DENY per policy
~~~

**Critical note:** if direct routing on an L3 switch forwards inter-VLAN traffic without traversing the firewall, firewall rules will never apply to those flows. Confirm the **actual enforcement point** via routes, interfaces, and live tests.

### 16.3. Allocation and Access Matrix

| Test | Source | Target / Action | Expectation |
|---|---|---|---|
| IP6-01 | Employee laptop | Receives RA and forms GUA in `100a::/64` | Valid address with zero conflicts |
| IP6-02 | Employee laptop | Acquires default route and valid DNS resolver | Connectivity and name lookup succeed |
| IP6-03 | Guest host | Accesses internal app over IPv6 | Blocked at expected policy |
| IP6-04 | Employee host | Connects HTTPS to approved app | Allowed; logs show IPv6 and accurate zone |
| IP6-05 | Server VLAN 20 | DNS AAAA/PTR matches managed IP | DNS and inventory align |
| IP6-06 | Lab DHCPv6 PD router | Receives child prefix and advertises `/64` to LAN | No overlap, accurate routing |
| IP6-07 | Non-router device | Attempts RA transmission in authorized lab | Enforced at port/zone per policy |
| IP6-08 | Laptop with temporary IPv6 | Opens connection to app | SOC can correlate with asset and timestamp |

Perform **IP6-07** solely inside an authorized lab with admin-approved tools/events; never inject rogue RAs onto shared operational networks.

## 17. Safe Endpoint Observation Practice

The objective is **reading IPv6 configuration**, not altering allocations or transmitting out-of-policy advertisements.

### On Administered Linux Hosts

~~~bash
ip -6 addr show
ip -6 route show
ip -6 neigh show
ip -br link
~~~

These commands read interface, route, and neighbor cache states. Pay attention to **`scope`**, **`temporary`**, **`dynamic`**, **`tentative`**, **`deprecated`**, and **`valid_lft`/`preferred_lft`** where displayed. Absence of RA/DHCPv6 details in output does not prove the host is not using them.

### On Administered Windows Hosts

~~~powershell
ipconfig /all
route print -6
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress -AddressFamily IPv6
~~~

PowerShell cmdlets require the corresponding modules. Remember an IPv4 DNS resolver can still serve AAAA queries, so **having no IPv6 DNS server listed does not prove the host cannot resolve IPv6 names**.

### Observing Packets in Authorized PCAPs

Reference Wireshark display filters:

~~~text
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
udp.port == 546 || udp.port == 547
ipv6
~~~

Corresponding ICMPv6 types:

- **133:** Router Solicitation.
- **134:** Router Advertisement.
- **135:** Neighbor Solicitation.
- **136:** Neighbor Advertisement.

Analyze only lawfully collected PCAPs from authorized interfaces/sensors. Depending on switches, SPAN, Wi-Fi, and OS behavior, a sensor may miss multicast or peer-to-peer frames; **absence of RAs in a PCAP does not prove the router isn't sending RAs**.

### Per-VLAN Verification Sheet

~~~text
Test ID:                 IPV6-IPAM-01
Timestamp/timezone:      [verified]
Site/VLAN/VRF:           [actual location]
Expected prefix:         [IPAM-assigned prefix]
Observed IPv6:           [address and scope]
Source of address:       [SLAAC / DHCPv6 / static / unknown]
RA source and options:   [router, PIO, M/O, DNS if present]
Default route:           [next hop + interface]
DNS resolver:            [config source + test result]
DAD/lifetimes:           [observed values]
Security policy:         [rules, zone, allow/deny]
Evidence:                [client state, router logs, captures]
Owner:                   [responsible party]
Result:                  [PASS / FAIL / INCONCLUSIVE]
~~~

## 18. Troubleshooting IPv6 Address Management

### 18.1. Host Has IPv6 Yet Cannot Reach the Internet

Possible causes:

1. Holds only **link-local**, missing needed GUA/ULA.
2. Holds GUA yet **lacks a default route** because RAs are missing or blocked.
3. Default route exists, yet upstream lacks a return route or firewall blocks traffic.
4. DNS resolver is broken or returns unusable answers.
5. ICMPv6 Packet Too Big is blocked, breaking **Path MTU Discovery** on certain paths.
6. IPv6 VPN/split-tunnel or cloud security group diverges from IPv4 policy.

Sequence: inspect addresses → routes → RA/DNS → firewall/flows → application. Do not reconfigure DHCPv6 servers before pinpointing which stage failed.

### 18.2. Host Does Not Receive a DHCPv6 Address

Check sequentially:

- Does the host OS support **stateful DHCPv6**?
- Is the router sending RAs with expected flags, and does the client receive them?
- Are DHCPv6 relay, server, scope, and policy functioning?
- Are UDP 546/547 permitted at all required choke points?
- Are DUID/`IA_NA`, pools, or lifetimes misconfigured or exhausted?
- Can the host still obtain a **SLAAC GUA** and operate normally without a DHCPv6 lease?

Do not force every host onto stateful DHCPv6 if your client ecosystem does not support it. Hybrid SLAAC + RA DNS or stateless DHCPv6 may fit better depending on platforms.

### 18.3. Host Sees Two Default Routers or Unfamiliar Prefixes

This could be intentional redundancy, leftover config, or a **rogue RA**. Inspect router sources, interfaces, router lifetimes, prefixes, RA Guard policies, and change logs. **Never declare an attack solely because multiple RAs appear**; multi-router designs legitimately emit multiple RAs.

If an unauthorized RA is confirmed, contain at the appropriate port/zone per runbook, monitor host impact, and confirm recovery. Avoid dropping all ICMPv6.

### 18.4. Renumbering After a Prefix Change

When an ISP or PD prefix changes:

1. Register the new prefix in IPAM; verify zero overlap and valid routing.
2. Update downstream RA/PD, default routes, and firewall prefix objects.
3. Sync AAAA/PTR, service discovery, and verify apps/TLS endpoints as needed.
4. Account for **preferred/valid lifetimes** of the old prefix; an overlap window with both prefixes may be required.
5. Check VPN/cloud peering, ACLs, DNS, and monitoring.
6. Retire the old prefix safely after confirming active connections and sessions migrated.

**Never assume announcing a new RA makes hosts immediately drop all old addresses.** Operating systems retain addresses per lifetimes and anti-spoofing safeguards. Plan transition windows and validate on real clients.

## 19. Mistakes to Avoid

| Misconception | Consequence | Accurate Understanding |
|---|---|---|
| "IPv6 is just longer IPv4" | Ignores SLAAC, RA/ND, multiple addresses, privacy extensions | Manage prefixes, lifecycles, and identity |
| "DHCPv6 assigns the default gateway" | Host gets lease yet lacks forwarding path | Verify RA/default routes separately |
| "Every host supports stateful DHCPv6" | Wi-Fi/BYOD and some OSes get no addresses | Test real devices; choose SLAAC/DHCPv6 accordingly |
| "Having a DHCP lease proves the user" | DUID/IPv6 does not prove user identity | Combine NAC, EDR, Wi-Fi/sessions, and timestamps |
| "No lease means unauthorized host" | SLAAC builds addresses without DHCPv6 leases | Check RAs, assets, and telemetry |
| "IPv6 IID always embeds the MAC" | Stable/privacy addresses avoid EUI-64 | Never derive MACs from IIDs |
| "One interface holds one IPv6" | Misses temporary, ULA, link-local, multi-prefix | IPAM must support many addresses per asset |
| "Use `/120` on all VLANs for control" | SLAAC hosts fail to autoconfigure | Use standard `/64` on host LANs |
| "Blocking all ICMPv6 is safer" | Breaks ND, RA, and Path MTU Discovery | Filter by type/zone/source; allow essentials |
| "RA Guard alone is full defense" | Coverage varies by hardware and config | Pair port trust, ND/DHCPv6 guard, and monitoring |
| "IPv4 firewall protects IPv6 too" | Dual-stack opens unmonitored bypass paths | Design and test dedicated IPv6 policies |
| "NAT is mandatory for security" | Neglects stateful firewalls and least privilege | Enforce stateful access policies directly on IPv6 |
| "PTR records prove machine ownership" | DNS can be stale or misconfigured | Corroborate across multiple evidence sources |
| "Allocated prefixes never change" | ISPs/PD and clouds can renumber | Plan lifecycle, automation, DNS, and rollback |

## 20. Self-Check Questions

1. Why can a single interface hold link-local, GUA, and temporary IPv6 addresses simultaneously?
2. How many **`/64`** networks fit inside **`2001:db8:1200:1000::/56`**? List two valid `/64`s within it.
3. Why is **`/64`** normally used for SLAAC-enabled LANs? Must every IPv6 link use `/64`?
4. Distinguish **SLAAC**, **stateful DHCPv6**, **stateless DHCPv6**, and **DHCPv6 PD**.
5. Does DHCPv6 natively provide a default router like DHCPv4 Option 3? If not, where do hosts usually learn it?
6. What information does an RA carry regarding prefixes, routing, and DNS?
7. How do **A/L in PIO** differ from **M/O in RA**? Why don't M/O force all OSes to use DHCPv6?
8. What does **DAD** do, and why can't a Neighbor cache act as a complete asset inventory?
9. How does a DUID differ from a MAC, and why is DUID insufficient to prove user identity?
10. Why might a router holding an IPv6 WAN address still lack a delegated prefix for its LANs?
11. When investigating a temporary address in firewall logs, which sources must be correlated?
12. How do RA Guard and DHCPv6 Guard differ in purpose?
13. Why can dropping all ICMPv6 break connectivity even when TCP/443 is permitted?
14. On a cloud dual-stack IPv4/IPv6 deployment, which rules and paths require separate testing?
15. After an ISP prefix changes, in what order should RA, DNS, firewalls, and IPAM be updated to avoid outages?

## 21. Key Takeaways

**IPv6 address management governs prefixes, allocation mechanisms, address states, and asset identities over time.** SLAAC relies on **RA**, DHCPv6 supplies addresses or supplemental options, and **DHCPv6 PD** delegates prefixes to routers; **default routers are normally learned via RA**, not a DHCPv4-style gateway option. A single machine can simultaneously use GUA, ULA, link-local, stable addresses, and temporary addresses, meaning **a DHCPv6 lease table can never be the sole identity source**.

Sound design starts with **controlled `/48–/56–/64` planning** recorded in **IPAM/DDI**, followed by synchronized gateways, RA/DHCPv6, DNS, routing, and firewalls across both IPv4 and IPv6 in dual-stack networks. Combine **NAC, RA Guard, DHCPv6 Guard, ND monitoring, EDR, flow logs, and least privilege**, while keeping essential ICMPv6 operational. Declare success only after verifying **addresses, default routes, DNS, segmentation, permitted flows, denied flows, and time-bounded device attribution**.
