# ARP and Neighbor Discovery: Address Resolution and Protecting the Local Network

## 1. Why Do These Two Protocols Matter?

In an Ethernet network, a device may know the **destination IP address** yet still need the **MAC address of the next hop** to encapsulate an Ethernet frame and transmit it on the same link. Two mechanisms handle this job:

- **ARP (Address Resolution Protocol)** for IPv4: finds the MAC address corresponding to an IPv4 address on the local network.
- **Neighbor Discovery (ND or NDP)** for IPv6: uses ICMPv6 messages to resolve link-layer addresses, discover routers, determine network prefixes, check for duplicate addresses, and monitor neighbor reachability.

Both directly affect the **traffic path at the first hop**. If a workstation trusts a false IP–MAC mapping or trusts a forged router advertisement, traffic can be diverted to an unintended device, disrupted, or observed without authorization.

After this lesson, learners will be able to:

1. Explain when a workstation resolves the destination's MAC versus when it resolves the default gateway's MAC.
2. Read an ARP Request/Reply exchange and the primary ND messages.
3. Distinguish neighbor resolution, router discovery, DAD, and reachability detection in IPv6.
4. Recognize signs of ARP spoofing, spoofed Neighbor Advertisements, and rogue Router Advertisements.
5. Select appropriate protections for IPv4, IPv6, and dual-stack networks.
6. Use OS utilities and packet analyzers to inspect and isolate faults.

## 2. Resolving IP to MAC: Understanding the Right Scope

IP addresses are used for routing at the network layer; MAC addresses are used for delivering frames over an Ethernet link. First, an endpoint consults its **routing table** to determine the *next hop* IP address:

- If the destination belongs to an **on-link** network (same link per routing table), the next hop is the destination IP itself.
- If the destination is on another network, the next hop is typically the **gateway's IP address**. The workstation resolves the gateway's MAC, not the MAC of a remote destination host on the Internet.
- IP–MAC mappings are cached temporarily in the **neighbor cache** (IPv6) or **ARP cache** (IPv4). Entries can expire, change state, or be updated.

Example inside a VLAN:

| Device | IPv4 | Illustrative MAC |
|---|---|---|
| Host A | `192.0.2.10/24` | `02:00:00:00:00:10` |
| Host B | `192.0.2.20/24` | `02:00:00:00:00:20` |
| Gateway | `192.0.2.1/24` | `02:00:00:00:00:01` |

When A sends to `192.0.2.20`, A resolves the MAC of **B**. When A sends to `198.51.100.50` via its default route, A resolves the MAC of **gateway `192.0.2.1`**. The source/destination IPs inside the IP packet remain the addresses of the two endpoints; the source/destination MACs in the Ethernet frame correspond to the **current Ethernet hop**.

> Examples use documentation ranges IPv4 `192.0.2.0/24`, `198.51.100.0/24`, and IPv6 `2001:db8::/32`, not real addresses to configure in production networks.

## 3. ARP in IPv4

### 3.1. Operating Sequence

When Host A does not yet know B's MAC:

1. A checks its routing table and concludes `192.0.2.20` is on the same network.
2. A checks its ARP cache. If no usable mapping exists, A sends an **ARP Request** as an Ethernet broadcast frame to `ff:ff:ff:ff:ff:ff`, asking who has IP `192.0.2.20`.
3. B receives the request, recognizes the target IPv4 address as its own, and typically returns a unicast **ARP Reply** to A containing B's MAC.
4. A stores the mapping `192.0.2.20 → 02:00:00:00:00:20` in its cache, then sends the data frame.
5. When the cache entry is no longer valid, the OS may re-resolve it; exact behavior and cache lifetimes depend on the implementation.

~~~mermaid
sequenceDiagram
    participant A as Host A
    participant LAN as VLAN / Ethernet
    participant B as Host B
    A->>LAN: ARP Request (broadcast): Who has 192.0.2.20?
    LAN->>B: Deliver ARP Request
    B-->>A: ARP Reply: 192.0.2.20 is at MAC ...:20
    A->>B: Send Ethernet frame to MAC ...:20
~~~

On Ethernet/IPv4, ARP uses EtherType **`0x0806`**. A typical ARP message contains:

| Field | Common Value | Role |
|---|---|---|
| Hardware type | `1` | Ethernet network |
| Protocol type | `0x0800` | IPv4 protocol address |
| Hardware address length | `6` | 6-byte MAC |
| Protocol address length | `4` | 4-byte IPv4 |
| Opcode | `1` or `2` | Request or Reply |
| Sender MAC/IP | Sender's MAC/IP | Information the receiver may learn |
| Target MAC/IP | Queried party's MAC/IP | Request typically leaves target MAC unknown |

ARP operates directly on the link; it is **not** a TCP or UDP message and does not use TCP/UDP ports. Routers normally do not forward ARP broadcasts across other subnets.

### 3.2. Cases to Distinguish

**Gratuitous ARP (GARP):** A host proactively broadcasts its own address mapping, commonly when receiving an IP, failing over a virtual IP, or changing redundant paths. GARP may be an ARP Request or Reply depending on the device. It is useful in failover, yet because it lacks authentication it also requires monitoring when appearing unexpectedly.

**ARP Probe/Announcement:** During IPv4 address conflict detection per RFC 5227, a host may send an ARP Probe with sender protocol address `0.0.0.0` to check the intended address, followed by an announcement. This is a conflict-detection mechanism, not cryptographic proof of address ownership.

**Proxy ARP:** A router or other device answers ARP on behalf of an IP not located directly on the replying host. This can be useful in certain legacy setups, though it can mask subnet/mask errors and increase security complexity. Do not conclude every ARP Reply bearing a router's sender MAC is an attack before checking Proxy ARP or virtual IPs.

**ARP cache:** The cache can contain dynamic entries and statically configured entries. Static entries are used in special situations but increase operational overhead, especially when replacing NICs or changing gateways.

### 3.3. Security Limitations of ARP

ARP **has no built-in origin authentication**. A host in the same Layer 2 domain can try sending false ARP messages so other devices update their IP–MAC mappings as it desires. To understand the risk, consider a hypothetical scenario:

- Real gateway: `192.0.2.1 → 02:00:00:00:00:01`.
- An untrusted host advertises false information claiming `192.0.2.1` corresponds to a different MAC.
- If Host A accepts the false info, some of A's frames may go to the wrong MAC: causing **connectivity loss**, **intermediary forwarding**, or **eavesdropping** depending on that device's capabilities.

This is **ARP spoofing / ARP cache poisoning**. Suspicious ARP info is not necessarily an attack: legitimate MAC changes from failover, hardware replacement, or network reconfiguration can produce similar symptoms. Always cross-check against switch, gateway, and DHCP configs and event logs.

## 4. Neighbor Discovery in IPv6

IPv6 **does not use ARP**. It uses **Neighbor Discovery Protocol (NDP)** built on **ICMPv6**, following RFC 4861 and related extensions. ND handles more tasks than just finding MAC addresses.

### 4.1. Five Core Message Types

| ICMPv6 Type | Type | Primary Task |
|---|---:|---|
| Router Solicitation (RS) | 133 | Host asks routers to promptly send network configuration info |
| Router Advertisement (RA) | 134 | Router announces itself, prefixes, and link parameters |
| Neighbor Solicitation (NS) | 135 | Resolves MAC, checks neighbor reachability, or checks duplicate addresses |
| Neighbor Advertisement (NA) | 136 | Replies to NS or proactively announces neighbor info |
| Redirect | 137 | Router suggests a better next hop in certain situations |

NS/NA perform work analogous to ARP Request/Reply, yet the two pairs are **not strictly equivalent**: NS/NA also participate in Duplicate Address Detection (DAD) and Neighbor Unreachability Detection (NUD). RS/RA/Redirect are capabilities unique to ND.

ND messages must be validated strictly, including **IPv6 Hop Limit equal to 255**. Checking Hop Limit rejects messages that traversed a router (no longer 255), but **does not** stop a spoofing host on the same link. A valid RA must carry the router's link-local source IPv6 address; other validation rules depend on message type.

### 4.2. Resolving MAC via Multicast

Suppose A has `2001:db8:10::10/64` and wants to communicate with B at `2001:db8:10::20/64` on the same link:

1. A checks its routing table and neighbor cache.
2. If B's mapping is missing, A sends an NS with **Target Address** `2001:db8:10::20`.
3. Typically the NS goes to the **solicited-node multicast** IPv6 address derived from the last 24 bits of the target IP: `ff02::1:ff00:20`.
4. The corresponding Ethernet frame uses multicast MAC `33:33:ff:00:00:20`. Nodes subscribed to this address process the NS.
5. B sends an NA, usually unicast to A, providing its MAC via the Target Link-Layer Address option.
6. A updates its neighbor cache and proceeds with communication.

~~~mermaid
sequenceDiagram
    participant A as Host A (IPv6)
    participant Group as Solicited-node group
    participant B as Host B
    A->>Group: NS: who has 2001:db8:10::20?
    Group->>B: Multicast ND to matching group
    B-->>A: NA: address belongs to MAC ...:20
    A->>B: Transmit data via MAC ...:20
~~~

**Benefit over ARP broadcast:** NS normally uses multicast to a narrower group instead of Ethernet broadcast to every node in the VLAN. This does not mean multicast is completely immune to overload; actual behavior depends on switching features and multicast management on devices.

IPv6 addresses in **`fe80::/10`** are link-local scope; every IPv6 interface normally has a link-local address. Hosts also commonly use a **router's link-local address** as the next hop for the default route.

### 4.3. Router Discovery and Address Configuration

When joining an IPv6 network, a host can send an RS to the **`ff02::2`** (all-routers) group. Routers send RAs periodically or in response to RS, typically from a link-local source address. RAs may provide:

- **Router Lifetime:** indicates how long the router may be selected as a default router; a lifetime of 0 means that RA does not advertise the router as a default router.
- **Prefix Information Option (PIO):** advertises prefixes and flags. Flag **L** states the prefix can be treated as on-link; flag **A** allows using the prefix for SLAAC address autoconfiguration where appropriate.
- **Managed (M) / Other (O) flags:** hint to the host to obtain addresses and/or other config via DHCPv6; behavior depends on OS support and policy.
- **MTU, DNS info via RDNSS** if supported by router and client.

**SLAAC (Stateless Address Autoconfiguration)** normally uses prefix information from RAs to form IPv6 addresses. On modern systems, the interface identifier can be a stable per-prefix address or a periodically changing privacy address, **not necessarily derived directly from the MAC**.

Be sure to distinguish: **DHCPv6 is not the standard default-gateway provider in common IPv6 mechanisms**; default router information normally comes from RAs. Disabling SLAAC because DHCPv6 is used does not automatically mean RAs are ignored.

### 4.4. Duplicate Address Detection (DAD)

Before putting a new IPv6 address into normal use, a host typically performs DAD:

1. The tentative address is marked *tentative*.
2. The host sends an NS to probe for duplicates, with **IPv6 source address `::`** (unspecified) and Target Address set to the address under test; the NS is normally sent to the target's solicited-node multicast address.
3. If an indication arrives that another node already owns that address, the host should not use the duplicate address; the OS may log an error.

DAD helps detect **address collisions**, yet **does not prove owner identity**. A malicious device on the same link can interfere with this process. DAD applies to IPv6 addresses created via multiple mechanisms, not only SLAAC.

### 4.5. Neighbor Unreachability Detection (NUD)

ND tracks whether a neighbor is still responsive. Common states in the neighbor cache:

| State | Practical Meaning |
|---|---|
| `INCOMPLETE` | Attempting to resolve link-layer address |
| `REACHABLE` | Relatively recent evidence that the neighbor is reachable |
| `STALE` | MAC is known but needs reconfirmation when used |
| `DELAY` | Waiting briefly before actively probing |
| `PROBE` | Sending NS to verify reachability |
| `FAILED` | Neighbor resolution/verification failed |

Names and display formats vary by OS. **`STALE` does not automatically mean an attack or network outage**; it can be the normal state for an entry not recently used.

### 4.6. ICMPv6 Is Essential

ND uses ICMPv6. Beyond types 133–137, an IPv6 network also requires other ICMPv6 messages such as **Packet Too Big** for Path MTU Discovery. Blocking all ICMPv6 on a firewall can break neighbor resolution, break default router discovery, cause intermittent connectivity errors, or cause connections to work only for small packets.

The proper security policy is to **filter by role and message type**, restrict RA sources on access ports when needed, and preserve legitimate operational messages within required scope.

## 5. Comparing ARP and IPv6 Neighbor Discovery

| Criterion | ARP (IPv4) | ND (IPv6) |
|---|---|---|
| L3 → L2 resolution | ARP Request/Reply | ICMPv6 NS/NA |
| Basic request delivery | Ethernet broadcast | Solicited-node multicast |
| On-link protocol | ARP, EtherType `0x0806` | IPv6 + ICMPv6, IPv6 EtherType `0x86dd` |
| Router discovery | Usually via static config/DHCPv4 and other protocols | Integrated RS/RA |
| Duplicate address detection | ARP Probe/Announcement can assist | DAD using NS/NA |
| Neighbor liveness check | Primarily OS/cache mechanisms | NUD is a standard component |
| Default message authentication | None | None |
| Typical attacks | ARP cache poisoning | Spoofed NA, rogue RA, ND DoS |
| Switch-specific protections | DHCP snooping + Dynamic ARP Inspection | RA Guard, ND inspection/IPv6 first-hop security |

Both **solve the local hop**. They do not replace IP routing, TLS, VPNs, or application authentication. An attack altering first-hop mappings cannot automatically decrypt end-to-end encrypted content, even though it can cause connectivity loss, metadata collection, or traffic redirection.

## 6. Security Risks from Unauthenticated Messages

A shared weakness is that hosts often must trust certain information appearing on the link in order to send and receive data. Key scenarios:

### 6.1. ARP Spoofing / Cache Poisoning

**Mechanism:** a device in the same Layer 2 domain sends inaccurate IPv4–MAC mappings. Depending on ARP cache update logic and target device configuration, part of the traffic may be sent to the wrong MAC.

**Impact:** connectivity loss, forwarding through an intermediary, metadata collection, or service disruption. If an application connection is protected by TLS with proper certificate validation, controlling the Ethernet hop alone is still insufficient to read encrypted content.

**Monitoring indicators:** gateway IP suddenly changes MAC; one IP appears with multiple MACs within a short window; sharp spike in ARP Replies or gratuitous ARPs; switch ports learning unexpected MACs. Some changes are legitimate during HA/VRRP, hardware swaps, or maintenance; correlate before concluding.

### 6.2. Spoofed Neighbor Advertisements

**Mechanism:** a node sends false NAs, causing other devices to update neighbor info or misjudge reachability of an IPv6 address.

**Impact:** similar to ARP poisoning at link scope. Certain NA options/flags (such as Solicited, Override, Router) affect how hosts process them; do not assume all NAs are accepted identically.

**Indicators:** an IPv6 address shows unusual MAC changes; ND inspection logs; address conflicts or excessive NS/NA traffic.

### 6.3. Rogue Router Advertisements

**Mechanism:** an unauthorized device sends RAs inside a VLAN; hosts may update default routers, prefixes, DNS, or link parameters based on that RA.

**Impact:** wrong default route, misdirected DNS (when hosts apply DNS info from RAs), connectivity failures, or traffic redirection. This risk exists even in networks where administrators mainly use IPv4: many OSes enable IPv6 by default.

**Indicators:** RAs originating from access ports or MACs not on the router inventory; unexpected new IPv6 default routes; unfamiliar prefixes, abnormal router lifetimes, or unplanned DNS changes.

### 6.4. Resource Exhaustion and DAD Disruption

Large volumes of address resolution requests, incomplete neighbor entries, or anomalous DAD signals can stress memory, CPU, or neighbor tables on hosts/routers. Hardware or config faults can produce similar symptoms. Inspect load, control-plane counters, INCOMPLETE/FAILED counts, and latency before determining root cause.

## 7. Defense-in-Depth Architecture

### 7.1. Protecting IPv4 Networks

**DHCP snooping** on managed switches can build an **IP–MAC–VLAN–port** binding database for clients receiving addresses via DHCPv4. **Dynamic ARP Inspection (DAI)** uses valid bindings and validation policies to drop invalid ARPs on untrusted ports.

Deploy in a controlled manner:

- Distinguish **trusted ports** (e.g., verified uplinks) from **untrusted ports** (typically user ports); misconfiguring trusted on access ports reduces effectiveness.
- Hosts with static IPs may require appropriate **ARP ACLs / static bindings**; enabling DAI without accounting for them can break legitimate connectivity.
- Monitor violation logs and switch rate limiting; never rely on a single ARP indicator to automatically quarantine a device.
- Separate VLANs/broadcast domains by trust level; use switch port access controls such as 802.1X/NAC, port security, and MAC tracking to reduce sources capable of sending forged messages.

DAI does not replace user authentication, inter-VLAN ACL policies, or application protection. It also **does not protect IPv6 ND**.

### 7.2. Protecting IPv6 Networks

**RA Guard** restricts which ports are allowed to send Router Advertisements. Typical design: only ports connected to legitimate routers may send RAs; workstation access ports may not. On capable managed devices, **IPv6 ND inspection/first-hop security** can be combined with address bindings, source-guard policies, DHCPv6 Guard, and control-plane rate limits.

Deployment points to watch:

- RA Guard addresses only one layer of the problem; by itself it does not block all spoofed NAs, replace ND inspection, or authenticate all IPv6.
- Choose switches/firmware versions that handle IPv6 extension headers and fragmentation correctly. Some older implementations can be bypassed if RA inspection is incomplete.
- Allow **valid NS/NA/RS/RA per port role**. Indiscriminately blocking all ICMPv6 breaks basic IPv6 operation.
- Cross-check RAs against expected routers, allocated prefixes, DNS info, and addressing policies.
- Monitor both IPv4 and IPv6 on dual-stack networks; disabling a protocol out of guesswork can mask design issues instead of addressing the source of forged messages.

**SEND (Secure Neighbor Discovery, RFC 3971)** adds cryptographic protection to ND, but real-world deployment requires multi-component support and is not widely supported across all OSes/devices. Do not assume SEND is a default feature of IPv6 networks.

### 7.3. Shared Defense Layers

| Defense Layer | Objective | Practical Examples |
|---|---|---|
| L2 access management | Limit sources of unauthorized messages | 802.1X/NAC, access port control, proper VLANs |
| First-hop message validation | Verify announcements against bindings/policies | DAI for ARP; RA Guard, ND inspection for IPv6 |
| Configuration & change management | Distinguish legitimate changes from spoofing | Router MAC/IP inventory, HA configs, prefix inventory |
| Monitoring | Detect anomalies before major disruption | Switch logs, packet captures, neighbor tables, control-plane stats |
| Higher-layer security | Limit damage if first hop is redirected | TLS with valid certs, SSH, service auth, privilege separation |

In multi-tenant, VM, or container networks, evaluate the **actual Layer 2 boundary**: hosts may share a VLAN even across different physical servers; conversely, different VLANs generally do not exchange ARP/ND directly through routers.

## 8. Observing and Diagnosing on the OS

Run examples only on devices and networks you are authorized to inspect. Interface names like `eth0`, IP addresses, and sample outputs are illustrative only.

### 8.1. Linux

~~~bash
# Check IP and routes before concluding an address resolution issue
ip -4 addr show
ip -4 route show
ip -6 addr show
ip -6 route show

# View neighbor tables for both address families
ip -4 neigh show
ip -6 neigh show

# Check which route the kernel will use to a destination
ip -4 route get 198.51.100.50
ip -6 route get 2001:db8:20::50

# Observe ARP/ICMPv6 on an interface in a lab
sudo tcpdump -ni eth0 -e -vv 'arp or icmp6'
~~~

Example neighbor cache (hypothetical values):

~~~text
192.0.2.1 dev eth0 lladdr 02:00:00:00:00:01 REACHABLE
2001:db8:10::20 dev eth0 lladdr 02:00:00:00:00:20 STALE
fe80::1 dev eth0 lladdr 02:00:00:00:00:01 REACHABLE
~~~

For an IPv6 destination not yet in the cache, check whether the kernel routes via a gateway or considers it on-link before expecting an NS for that address. A `STALE` entry is still usable; a persistent `INCOMPLETE` entry with repeated NS packets typically points to resolution issues or no response.

### 8.2. Windows

~~~powershell
# Routes and interface addresses
ipconfig /all
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# Neighbor tables
arp -a
Get-NetNeighbor -AddressFamily IPv4
Get-NetNeighbor -AddressFamily IPv6
netsh interface ipv6 show neighbors
~~~

Column/state names may vary across Windows versions. When seeing an unfamiliar MAC, check the exact **InterfaceIndex**, VLAN, route, and actual gateway; on machines with Wi-Fi, VPNs, or multiple NICs, the same destination can traverse different interfaces.

### 8.3. Wireshark Filters

~~~text
arp
icmpv6.type == 133 || icmpv6.type == 134
icmpv6.type == 135 || icmpv6.type == 136
icmpv6.type == 137
~~~

In Ethernet captures, inspect **source/destination MAC**, IPv4/IPv6 addresses, opcode or ICMPv6 type, and relevant flags/options. For ARP, check Sender MAC/IP and Target IP. For ND, check Target Address, Source/Target Link-Layer Address options, RA prefixes, router lifetime, and hop limit.

> When evaluating "missing packets," remember a workstation capture only sees traffic reaching that NIC. Analyzing an entire VLAN may require a SPAN/mirror port or capturing at the appropriate network point with admin authorization.

## 9. Safe Lab: Distinguishing Normal Flows from Anomalies

The objective is to **observe legitimate behavior**, not send forged messages or disrupt networks. Recommended environment: two VMs on the same lab VLAN and one virtual router (if testing off-subnet paths). Addresses must match your actual lab configuration.

### Exercise A — ARP on Same Subnet and via Gateway

1. Record IP, subnet mask, default gateway, and MAC on each machine; check routing tables.
2. Use an authorized capture tool to observe `arp` on the lab interface.
3. From A, send a ping to B on the same subnet, then to an off-subnet destination routed through the gateway.
4. Compare the resulting ARP Requests: reaching B queries B's IP; reaching the off-subnet destination queries the next-hop/gateway IP (if not already cached).
5. Re-read the cache and note learned IP–MAC mappings; do not assume every ping triggers a new ARP, as mappings may already be cached.

**Expected result:** A uses B's MAC for same-network communication and the gateway's MAC to forward packets to other networks. Watching packet captures on A alone may show no new ARP if the mapping is still valid.

### Exercise B — ND in IPv6

1. Properly enable IPv6 on the lab VMs; record link-local, global/unicast (if any), and default routes.
2. Observe `icmpv6.type == 135 || icmpv6.type == 136` when A connects to B's on-link IPv6 address.
3. Identify the NS Target Address and solicited-node multicast; verify the returned NA.
4. Read `ip -6 neigh show` or `Get-NetNeighbor -AddressFamily IPv6` and compare with B's actual MAC.
5. If an IPv6 router exists in the lab, observe RS/RA using type 133/134 filters and verify prefixes, router lifetime, and default route against expected config.

**Expected result:** MAC resolution uses NS/NA; router/prefix info appears in RAs. NS can be sent unicast during NUD checks, so do not claim all NS packets are multicast.

### Exercise C — Analyzing a Hypothetical Alert

Monitoring reports an RA in an access VLAN coming from a MAC not belonging to registered routers, while several hosts acquire a new IPv6 default route.

**Defensive analysis steps:** verify timestamp and the switch port emitting the RA; check whether it is a standby router or approved test; compare prefix, lifetime, and DNS against expected config; assess client impact; then apply RA Guard on access ports if infrastructure supports it and it has been tested. Preserve captures, logs, and config changes for root-cause review.

## 10. ARP/ND Troubleshooting Workflow

When Host A cannot reach a destination, troubleshoot along the causal chain:

1. **Verify IP and network:** are IP/mask or IPv6 prefix correct? Are there duplicate addresses or DAD failures?
2. **Verify next hop:** which interface/gateway IP does the routing table select? Is the destination on-link or off-link?
3. **Inspect neighbor mapping:** is there a valid entry for the next-hop IP? Is it REACHABLE, STALE, INCOMPLETE, or FAILED?
4. **Observe actual messages:** do Requests/NS go out the right interface? Do Replies/NA return? Are MAC and Target Address sensible?
5. **Inspect switch/L2:** are VLAN, port isolation, MAC learning, DHCP snooping/DAI, RA Guard, or ND inspection blocking legitimate packets?
6. **Inspect L3/L4 routing and policies:** if resolution succeeds yet the application still fails, continue checking ACLs/firewalls, routing, MTU/ICMPv6, TCP/TLS, and the target service.

| Symptom | Possibilities to Check | Useful Evidence |
|---|---|---|
| IPv4 same-subnet ping fails, ARP cache empty | Wrong VLAN, ARP Reply not returning, target host down, DAI policy | Dual-side ARP captures, switch MAC table, DAI logs |
| IPv4 outage after gateway swap | GARP not updated, HA MAC changed, stale cache or spoofing | Before/after ARP cache, VRRP/HA logs, expected gateway info |
| IPv6 has address but no default route | No RA received, router lifetime 0, client policy or RA Guard | ICMPv6 RA capture, routing table, switch logs |
| IPv6 neighbor in INCOMPLETE/FAILED | NS not leaving/NA not returning, wrong link, policy filter | ICMPv6 NS/NA capture and neighbor state |
| IPv6 fails only on large packets | Path MTU Discovery/Packet Too Big blocked | ICMPv6 capture, interface MTU, firewall counters |
| IPv6 shows unfamiliar prefix or DNS | New router, misconfiguration, or rogue RA | RA capture, source MAC/switch port, allowed router list |

Before flushing caches in bulk, changing trusted port states, or disabling protocols on production networks, assess blast radius and prepare a rollback plan. Such actions can disrupt services and erase diagnostic evidence.

## 11. Common Pitfalls

- **"Knowing the destination IP means you ARP/NDP that IP."** False for remote destinations: the host resolves the **next hop's** MAC per the routing table.
- **"IPv6 uses ARP like IPv4."** False: IPv6 uses **ICMPv6 Neighbor Discovery**.
- **"Multicast means it cannot be spoofed."** False: multicast changes message distribution; source authentication remains a separate issue.
- **"Blocking ICMPv6 always makes networks safer."** False: core IPv6 operations depend on ICMPv6.
- **"DAD proves a device owns the IP."** False: DAD detects collisions and provides no ownership authentication.
- **"Using DHCPv6 means RA isn't needed."** Incorrect for how IPv6 default routers are normally established.
- **"Any gateway MAC change is an attack."** May result from failover, Proxy ARP, or maintenance; validate against infrastructure diagrams.
- **"DAI alone protects dual-stack."** DAI protects IPv4 ARP; IPv6 requires separate first-hop policies.

## 12. Knowledge Self-Check

1. If `192.0.2.10/24` sends a packet to `198.51.100.20` via `192.0.2.1`, whose IPv4 address's MAC does it need on the first Ethernet hop?
2. Why are standard ARP Requests sent as broadcasts while IPv6 address-resolution NS messages normally use solicited-node multicast?
3. How does a DAD NS primarily differ from a normal address-resolution NS?
4. When an IPv6 host sees an RA emitted from a workstation port, what evidence should be checked before applying RA Guard?
5. What is the difference between `STALE` and `FAILED` in the neighbor cache?
6. Why can disabling all ICMPv6 cause websites to behave erratically even when DNS and TCP are allowed?

**Quick answers:** (1) MAC of `192.0.2.1`; (2) multicast targets interested nodes rather than broadcasting to the entire VLAN; (3) DAD NS uses source `::` while probing a tentative address; (4) source MAC/port, authorized routers, prefix, logs, and infrastructure changes; (5) STALE has a known mapping needing reverification, FAILED means resolution/verification failed; (6) ND and Packet Too Big are required mechanisms for IPv6 connectivity.

## 13. Standard References for Further Study

- **RFC 826:** Ethernet Address Resolution Protocol — ARP foundation.
- **RFC 5227:** IPv4 Address Conflict Detection — ARP Probe/Announcement.
- **RFC 4861:** Neighbor Discovery for IP version 6 — RS, RA, NS, NA, Redirect, NUD.
- **RFC 4862:** IPv6 Stateless Address Autoconfiguration — SLAAC and DAD.
- **RFC 3971:** Secure Neighbor Discovery — SEND mechanism.
- **RFC 6105 / RFC 7113:** RA Guard and implementation considerations to prevent evasion.
- **RFC 8106:** DNS Configuration in Router Advertisements.
- **RFC 8981:** Temporary Address Extensions for SLAAC.

RFCs define protocol standards; when deploying, consult documentation for your exact OS, switch, and router versions to confirm supported behavior.

**Key takeaway for secure network design:** ARP and ND form the foundation deciding whom a workstation talks to on the first Ethernet hop. Evaluate next-hop routing, link message integrity, port access policies, and monitoring evidence across both IPv4 and IPv6 simultaneously.
