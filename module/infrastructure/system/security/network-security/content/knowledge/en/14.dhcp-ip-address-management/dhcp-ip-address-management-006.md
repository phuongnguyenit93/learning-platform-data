# IP Conflict

> **Chapter:** DHCP and IP management  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Scope:** Identifying, analyzing, and resolving IP address conflicts in IPv4/IPv6 networks, integrating DHCP, IPAM, ARP/NDP, VLAN/subnet segmentation, firewalls, VPNs, network access authentication, monitoring, and cloud infrastructure.

## 1. What Is an IP Conflict?

An **IP conflict** is a condition in which **two or more interfaces/devices simultaneously use the same IP address within a network scope where that address must be unique**, creating ambiguity when forwarding packets to the right host. In an IPv4 LAN, the classic case is two hosts on the same broadcast domain or Layer-2 subnet both configured with **10.24.30.120**.

An IP address is not a globally unique identifier for every host at all times. The same **RFC 1918** address can be used validly on two completely separate networks with no routing or interconnection between them. Conflicts arise only when **usage scope and routing requirements** compel devices or networks to distinguish two entities using the same address.

In an IPv4 LAN, a conflict commonly manifests as inconsistent **ARP**: host A thinks 10.24.30.120 maps to MAC #1, while host B or another device advertises that same address at MAC #2. Depending on timing, traffic may reach one device, the other, or drop intermittently. In IPv6, **Neighbor Discovery (NDP)** and **Duplicate Address Detection (DAD)** perform analogous roles without ARP.

**Important note:** not every case of one IP appearing alongside multiple MACs indicates a broken configuration. **VRRP/HA virtual IPs, proxy ARP, failover MAC changes, VM live migrations, and specific architectures** can emit similar signals. Before remediating, distinguish **unintended duplicate IPs** from **intentionally shared virtual addresses**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain why duplicate IPs disrupt ARP/NDP, DHCP, routing, and services.
2. Distinguish **duplicate host IP**, **overlapping subnets**, **stale ARP/neighbor cache**, **VIP/HA**, and DNS errors.
3. Identify root causes from DHCP pools, static addresses, reservations, rogue DHCP, VM/container configs, VPNs, or cloud.
4. Use **non-intrusive, read-only** inspection tools to gather evidence on Linux, Windows, and network devices.
5. Follow a workflow to isolate, resolve conflicts, restore connectivity, and prevent recurrence via DHCP/IPAM/NAC.
6. Treat IP conflicts as both an **availability and address-mapping integrity** issue potentially tied to security incidents.

## 2. Foundations: IP Addresses, Subnets, and Layer-2 Identification

In a typical IPv4 network, an **IP** identifies an interface at Layer 3; a **MAC** is normally used to deliver frames within a Layer-2 domain. A host sending an IPv4 packet to a destination on the same subnet uses **ARP** to resolve the corresponding MAC address.

~~~mermaid
flowchart LR
    C[Client 10.24.30.10] -->|ARP: Who has 10.24.30.120?| L[LAN / VLAN 30]
    L --> H1[Host A: 10.24.30.120 / MAC A]
    L --> H2[Host B: 10.24.30.120 / MAC B]
    H1 -. ARP reply .-> C
    H2 -. ARP reply .-> C
    C --> X[IP -> MAC mapping becomes unstable]
~~~

If hosts A and B both use 10.24.30.120 on VLAN 30, clients can receive conflicting mappings. Traffic does not necessarily alternate evenly: **OS ARP handling, caches, switches, timing, proxy/HA, and Layer-2 defenses** dictate exact symptoms.

### 2.1. Distinguishing Identifier Types

| Concept | Example | Purpose | Notes |
|---|---|---|---|
| **IPv4 address** | 10.24.30.120 | Layer-3 address | Must be consistent within network design and connected domains |
| **IPv6 address** | 2001:db8:30::120 | Layer-3 IPv6 address | Multiple addresses may coexist on one interface; DAD checks per address |
| **MAC address** | 02:00:00:30:00:12 | Layer-2 identifier | Can change via MAC randomization, VMs, or HA |
| **DHCP client identifier** | Client-configured Client-ID | DHCP server identifies client for lease management | Does not default to MAC in all cases |
| **DHCPv6 DUID/IAID** | DHCPv6 identifiers | Binds client/association per protocol | Not an IP address and does not replace DAD |
| **Hostname/DNS name** | printer.office.example | Name resolved to an IP | Wrong/stale DNS does not equate to a duplicate IP |
| **Interface/VLAN/VRF** | VLAN 30, VRF USERS | Clarifies connectivity and routing scope | Same IP in two separate VRFs can be valid |
| **Virtual IP (VIP)** | 10.24.30.1 | Service/HA gateway address | Has designed ownership/failover mechanics |

**A MAC address is not absolute proof of device identity.** A device can alter its MAC, and a rogue device can spoof a MAC it does not own. Determining an IP's owner requires correlating **switch port, DHCP lease, inventory, ARP/NDP, NAC, and device owner**.

## 3. How IP Conflict Differs from Subnet Overlap and Routing Ambiguity

### 3.1. Two Hosts with the Same IP on the Same VLAN

For example, two laptops in VLAN 30 are both configured with 10.24.30.120/24. They collide directly because peers on the same link domain must resolve one MAC for that IP.

### 3.2. Two Sites Using the Same CIDR

Site A and Site B both use **10.24.30.0/24** as isolated, unconnected networks: this **does not cause an IP conflict on the LAN**. However, once connected via VPN, peering, or SD-WAN, routers cannot determine which site owns 10.24.30.0/24. This is **overlapping address space / route ambiguity**; remedies include renumbering, controlled NAT, or separate VRFs/routes.

### 3.3. Stale ARP Cache Errors

A machine changing VLANs, swapping NICs, or failing over HA can leave clients holding outdated IP–MAC mappings. This is a **stale ARP/neighbor cache** and mimics IP-conflict symptoms even when two hosts do not simultaneously own the IP.

### 3.4. DNS Returning an Old IP

DNS A/AAAA still points to an IP reassigned to another device, directing users to the wrong endpoint. This is primarily a **DNS/IPAM lifecycle mismatch**, not proof that two hosts share one IP. Cross-check DNS, leases, ARP/neighbors, and live host states.

| Symptom | Two Hosts Sharing IP on Same Link? | First Places to Verify |
|---|---|---|
| Real duplicate IP on VLAN | Yes, or very likely | Host configs, ARP/NDP, switch ports, DHCP |
| Two sites share subnet before VPN connection | Not necessarily | Cross-site IPAM, route tables, VRF/NAT |
| New MAC after HA failover | Not necessarily | VIP config, HA state, failover logs |
| Stale ARP entry after VM migration | Not necessarily | ARP/neighbor age, hypervisor, switch |
| Stale DNS record | Not necessarily | Authoritative DNS, DNS caches, IPAM |

## 4. How DHCP Assigns Addresses and Where Duplication Can Occur

In IPv4 DHCP, the process is normally described as **DORA**:

1. **Discover:** client searches for DHCP servers.
2. **Offer:** server proposes an address and lease parameters.
3. **Request:** client requests a specific offer.
4. **ACK:** server confirms lease issuance and network options.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as DHCP client
    participant R as DHCP relay / LAN
    participant S as DHCP server
    C->>R: DHCPDISCOVER
    R->>S: Forward if relayed
    S-->>R: DHCPOFFER: 10.24.30.120
    R-->>C: Offer
    C->>R: DHCPREQUEST
    R->>S: Forward request
    S-->>R: DHCPACK
    R-->>C: Lease + subnet/gateway/DNS
    C->>C: Check address usability per OS
~~~

This diagram is **simplified**. Not every new allocation or renewal repeats DORA identically: clients can renew directly with the DHCP server; relays may rewrite source addresses and insert link metadata depending on config; operating systems vary in IP conflict checks.

### 4.1. DHCP Does Not Automatically Eliminate All Conflicts

A DHCP server tracks addresses **it knows it allocated**, but may **not know** about statically configured hosts, IPs issued by another server, or stale clients ignoring expired leases. If a scope overlaps static ranges or uncoordinated DHCP servers serve overlapping pools, conflicts occur.

Some servers offer **conflict detection** before issuing leases; some clients probe an address before using it and send **DHCPDECLINE** if already taken. While useful, these checks **do not catch every case**: hosts may drop probes, firewall/OS behavior varies, devices may be temporarily offline, or probe traffic may be filtered.

### 4.2. Terms to Distinguish

| Term | Meaning | Risk If Mismanaged |
|---|---|---|
| **Scope/pool** | IP range DHCP is permitted to allocate | Overlaps static IPs or another pool |
| **Lease** | Time-limited right to use an address | IP reassigned while old device continues using it |
| **Reservation** | Expected address bound to a client identifier on server | Reservation and static host config out of sync |
| **Exclusion** | Addresses blocked from dynamic pool distribution | Forgetting to exclude gateways, servers, static devices |
| **DHCP relay** | Forwards DHCP messages across L3 per design | Wrong VLAN/`giaddr`/link selection mapping |
| **DHCP failover/HA** | Coordinates multiple DHCP servers | Lease/state/split-pool desynchronization |
| **DHCP snooping** | Switch distinguishes DHCP messages from trusted vs. untrusted ports | Lack of rogue DHCP protection or outages from wrong trust |

**A reservation is not an excuse to let devices configure arbitrary static IPs manually.** Maintain one unified IPAM source of truth clearly separating static, dynamic, and HA/VIP ranges.

## 5. Common Causes of IP Conflicts

| Cause Category | Illustrative Scenario | Supporting Indicators |
|---|---|---|
| **Static IP inside DHCP pool** | Printer statically set to .120; DHCP leases .120 to laptop | IPAM/static config conflicts with DHCP lease |
| **Two uncoordinated DHCP servers** | Secondary router or Wi-Fi AP unintentionally runs DHCP | Multiple server identifiers/offers on same VLAN |
| **Broken DHCP scope/reservation** | Overlapping lease ranges or exclusions | Scope audit, client IDs, and lease history |
| **Cloned VM/device** | VM image with hardcoded static IP cloned repeatedly | Multiple VMs sharing IP, booting concurrently |
| **VLAN/subnet migration** | Device retains old network's static IP or wrong mask | Interface config, switch port VLAN, routes |
| **Address reused after lease** | Legacy client keeps IP unmanaged; server reassigns to new client | Lease transition and host offline/online timeline |
| **IoT/printer/OT device** | Manual IP assigned without IPAM registration | No official owner/reservation |
| **HA/VIP misconfiguration** | Two nodes simultaneously claim active ownership of VIP | HA split-brain, abnormal gratuitous ARP/NA |
| **VPN/overlapping network** | Remote network shares LAN CIDR when tunnel connects | Route ambiguity, difficult site disambiguation |
| **IPv6 DAD failed/bypassed** | Two interfaces pick identical IPv6 on same link | DAD/NS/NA logs, duplicate/tentative status |
| **Rogue ARP/NDP spoofing** | Unauthorized host claims gateway IP | NAC/DAI/ND inspection, anomalous source and behavior |

Do not assume **every IP conflict is an attack**. Poor IPAM/DHCP hygiene causes most identical symptoms; conversely, deliberate IP/MAC spoofing can trigger conflicts or **on-path interception**. Rely on evidence and your threat model.

## 6. Symptoms and Impact Scope

### 6.1. On Endpoints

- OS displays a **duplicate IP address** warning or refuses to bring the IP online.
- Ping or TCP to an IP succeeds intermittently; the same IP may answer from different hosts over time.
- Remote Desktop/SSH/API connects to the wrong host or triggers certificate/hostname mismatches.
- Applications glitch right after DHCP renewals, Wi-Fi/LAN switches, or VM migrations.
- Packet retransmissions, flipping ARP entries, and reset TCP sessions occur.
- Both conflicting hosts report "network looks fine" toward the gateway while failing to communicate properly.

### 6.2. On the Network and Services

- Switches log MAC moves or trigger port security; note that a MAC move **does not equal** an IP conflict.
- Firewalls/NAC see the same IP paired with multiple MACs or different user identities.
- DHCP servers log spikes in **DHCPDECLINE** or conflict alerts; distinguish clients/leases and timestamps.
- A conflict on a gateway, DNS, VPN, or database IP causes widespread outages.
- IP-indexed logging systems misattribute events to the wrong asset, corrupting investigations and data integrity.

### 6.3. Why Symptoms Fluctuate

ARP/neighbor caches and host reply timing govern packet delivery. When a mapping flips, **new connections** may hit a different host while **existing sessions** drop. DHCP lease timing and sleep/wake cycles can also make conflicts appear only during certain windows.

**Never treat a single ping result as conclusive proof.** A host may drop ICMP or be firewalled while actively occupying that IP.

## 7. ARP and IPv4 Duplicate Address Detection

**Address Resolution Protocol (ARP)** maps a destination IPv4 address on the same link to a MAC address. Clients cache mappings in a neighbor/ARP table to avoid constant lookups.

### 7.1. ARP Probes and Address Conflict Detection

RFC 5227 specifies **IPv4 Address Conflict Detection (ACD)** using ARP Probes and Announcements:

- **ARP Probe:** host checks whether a candidate IPv4 address is already in use on the link before claiming it.
- **ARP Announcement:** host announces the address it is using so neighbors update caches.
- **Conflict detection:** upon detecting evidence another device uses the same IP, the implementation may decline, pick another IP, or act per policy.

In DHCP, **DHCPDECLINE** can appear when a client discovers an offered IP is already in use. Whether DHCPDECLINE occurs depends on **whether the client actually probes and reports back**.

### 7.2. Example Observation Data

~~~text
VLAN:       30
IP under investigation: 10.24.30.120
Neighbor on client A:
    10.24.30.120  -> 02:00:00:30:00:12
Neighbor on client B:
    10.24.30.120  -> 02:00:00:30:00:99

DHCP lease:
    10.24.30.120  -> client laptop-12
Static inventory:
    10.24.30.120  -> printer-03
~~~

This is **hypothetical data** suggesting two entities might hold the same IP. Verify record timestamps, host states, switch ports, and VLANs; neighbor caches on different hosts could be **stale**, or the IP could be a VIP validly failed over.

### 7.3. Why ARP Spoofing Can Be Mistaken for an IP Conflict

ARP spoofing/poisoning emits ARP replies convincing hosts of a **false IP–MAC mapping**. A device does not even need that IP configured on its interface to send forged ARP replies.

Therefore, when a gateway IP appears with multiple MACs, do not immediately reassign host IPs as if two machines statically duplicated an address. Inspect **ARP message characteristics, switch source ports, NAC, DAI, IP ownership, and gateway/HA state**. If malicious intent is suspected, follow security incident response and preserve evidence.

## 8. IPv6: Neighbor Discovery and Duplicate Address Detection

IPv6 does not use ARP. **Neighbor Discovery (ND/NDP)** uses **ICMPv6 Neighbor Solicitation (NS)** and **Neighbor Advertisement (NA)** messages to resolve neighbors and support **Duplicate Address Detection (DAD)**.

Before an interface uses an IPv6 unicast address, DAD verifies **the address is not already used by another node on the link**. The address enters a **tentative** state before becoming usable; if a conflict is detected, the host must not use the address as unique.

~~~mermaid
flowchart TD
    A[Host has candidate IPv6] --> B[Address enters tentative state]
    B --> C[DAD via appropriate Neighbor Solicitation]
    C --> D{Evidence address already in use?}
    D -- Yes --> E[Duplicate: do not put candidate into normal use]
    D -- No within DAD window --> F[Address becomes usable]
    E --> G[Log/alert and select another address per implementation]
~~~

### 8.1. Differences from IPv4

| Characteristic | IPv4 | IPv6 |
|---|---|---|
| Resolve neighbor MAC | ARP | NDP (ICMPv6 NS/NA) |
| Duplicate detection | IPv4 ACD per RFC 5227 and DHCP/OS behavior | DAD per RFC 4862 and updates |
| Address assignment | Static, DHCPv4, IPv4 link-local | Static, SLAAC, DHCPv6, IPv6 link-local |
| Multiple addresses per interface? | Possible | Very common: link-local, global/ULA, temporary |
| Layer-2 protection | DHCP snooping, Dynamic ARP Inspection (platform-dependent) | RA Guard, IPv6 snooping/ND inspection where supported |

**DHCPv6 does not render DAD unnecessary.** Clients still verify uniqueness of the IPv6 address on-link per deployment rules.

### 8.2. Is Having the Same IPv6 Link-Local on Two Different Links a Problem?

Addresses in **fe80::/10** are link-scoped. Identical link-local values can exist on **two separate links** without causing a conflict. However, if two interfaces on the **same link** select the same address where uniqueness is required, DAD detects the collision.

### 8.3. Do Not Block All ICMPv6

NDP/DAD relies on ICMPv6; filtering all ICMPv6 breaks stable IPv6 operation. Secure design requires **RA Guard/ND inspection per device capabilities, source validation, and appropriate link policies**, not unconditional blocking of all NS/NA packets.

## 9. Intentional Cases: Virtual IP, HA, and MAC Moves

**Virtual IPs (VIPs)** provide high-availability gateways or services. For instance, two routers run **VRRP** to offer default gateway 10.24.30.1. During role transitions, the virtual IP shifts ownership per protocol while signaling neighbors to refresh caches.

The following events **are signals to verify**, not automatically errors:

- **Gratuitous ARP or Neighbor Advertisement** when a VIP moves active nodes.
- MAC/port changes from **vMotion/live migration**, failover, or valid LACP/bonding.
- Service addresses advertised via designed load balancing/Anycast across appropriate routing domains.
- **Proxy ARP** answering ARP for an IP not directly configured on the responding host.

### 9.1. When Does HA Become a Real Incident?

If coordination fails and **two nodes simultaneously claim sole ownership of the VIP on the same network**, **split-brain** occurs with conflicting ARP/NDP replies and service disruption. Check:

1. HA state logs and heartbeat/quorum health.
2. Election/priority rules and configuration versions.
3. Whether the VIP is configured in the exact right VLAN/VRF.
4. Whether one or two nodes receive VIP traffic and at what times.
5. Whether switch port/MAC move events align with a planned failover.

**Never shut down an HA node or delete a VIP** merely because two MACs appeared in logs; doing so can drop the gateway or service for the entire network.

## 10. Designing IPAM and DHCP to Prevent Duplicate IPs

**IP Address Management (IPAM)** serves as the central registry for **subnets, IPs, owners, allocation types, lifecycles, and device/service links**. IPAM can integrate with DHCP/DNS or sync via configuration management.

### 10.1. Example IPv4 Plan

Suppose an illustrative LAN uses private subnets:

| Zone | CIDR | Purpose | Notes |
|---|---|---|---|
| Users / VLAN 30 | 10.24.30.0/24 | Laptops, desktops | Gateway 10.24.30.1 |
| Guest / VLAN 40 | 10.24.40.0/24 | Guest Wi-Fi | No implicit access to internal LAN |
| Management / VLAN 50 | 10.24.50.0/27 | Switch, firewall, jump host admin | Tightly controlled static/reservation IPs |
| Application / VLAN 60 | 10.24.60.0/24 | APIs and backends | Firewall rules restrict access paths |

Within **Users / VLAN 30**, a concrete layout:

| Range / Address | Purpose | Allocation Policy |
|---|---|---|
| 10.24.30.0 | Network address | Do not assign to normal hosts |
| 10.24.30.1 | Default gateway (VIP if HA) | Assigned owner; HA mechanism documented |
| 10.24.30.10–10.24.30.49 | Approved static infrastructure/devices | Excluded from dynamic pool |
| 10.24.30.50–10.24.30.99 | Policy reservations and headroom | Must stay synced with DHCP server/IPAM |
| 10.24.30.100–10.24.30.199 | Dynamic DHCP pool | Single authoritative system or coordinated HA |
| 10.24.30.200–10.24.30.254 | Growth reserve / controlled allocation | Do not assign without registration |
| 10.24.30.255 | IPv4 broadcast address | Do not assign to normal hosts |

These ranges are **design examples only**, not prescriptions for every organization. Account for host counts, real lease times, roaming, static gear, DNS, VRFs, cloud/VPN, and provider policies.

### 10.2. IP Lifecycle Workflow

1. **Request:** device/app owner requests address, zone, and duration.
2. **Allocate:** IPAM confirms subnet and IP are free; creates reservation/static record per standard.
3. **Deploy:** configures DHCP/reservation/host from the authoritative management source.
4. **Validate:** checks live address, VLAN, gateway, DNS, and DHCP logs.
5. **Monitor:** detects conflicts, orphaned devices, and IPAM drift.
6. **Release/retire:** decommissions device, updates DHCP/DNS/IPAM, respecting related cache/lease times.

**Never create "temporary for a few days" static IPs outside IPAM.** That is a classic cause of DHCP later reassigning an IP quietly still used by an old host.

### 10.3. Illustrative IPAM Record

~~~yaml
# Illustrative record, not a specific IPAM product schema.
subnet: "10.24.30.0/24"
vlan: 30
vrf: "USERS"
gateway: "10.24.30.1"
allocation_policy:
  dynamic_pool: "10.24.30.100-10.24.30.199"
  static_range: "10.24.30.10-10.24.30.49"
  reservations: "10.24.30.50-10.24.30.99"
  enforce_non_overlap: true
records:
  - ip: "10.24.30.25"
    device: "printer-03"
    allocation: "static"
    owner: "Workplace IT"
    state: "active"
  - ip: "10.24.30.120"
    device: "laptop-12"
    allocation: "dhcp"
    owner: "Endpoint Management"
    state: "active"
controls:
  review_dhcp_scope_against_ipam: true
  monitor_duplicate_ip_events: true
  audit_changes: true
~~~

In real environments, **a lease table is not a full inventory**: static hosts never appear in leases, addresses allocated before logging began lack traces, and MACs can change under privacy policies.

## 11. DHCP Snooping, Dynamic ARP Inspection, and IP Source Guard

Layer-2 switch protections can curb IP conflicts caused by rogue configurations and certain spoofing attacks. However, they do not replace IPAM or cover every environment.

| Control | How It Helps | Limitations and Risks |
|---|---|---|
| **DHCP snooping** | Permits DHCP server messages only on trusted ports; builds lease bindings where supported | Wrong uplink/relay trust can break DHCP |
| **Dynamic ARP Inspection (DAI)** | Validates ARP against trusted bindings/policies | Static-IP hosts get dropped unless bindings/ACLs are set |
| **IP Source Guard** | Filters source frames/packets violating IP/MAC/port bindings | Requires managing ports, leases, and exceptions for special setups |
| **802.1X/NAC** | Authenticates device/user; assigns network/VLAN/policy | Requires onboarding, controlled fallback, and IoT handling |
| **Port security** | Limits MACs or alerts on anomalous MACs per switch port | Does not verify IP directly; suitability varies by design |
| **IPv6 RA Guard/ND inspection** | Curbs rogue RAs or certain anomalous ND messages | Requires switch support and thorough testing; does not replace DAD |
| **Firewalls/segmentation** | Limits network reach and lateral movement | Same-VLAN traffic normally does not cross inter-subnet firewalls |

**Operational note:** DAI relies on DHCP snooping bindings in many designs. For static-IP devices, vendor-appropriate **static bindings/ARP ACLs** are needed; enabling DAI unprepared will knock static printers, network gear, or servers offline.

### 11.1. Rogue DHCP and VLAN Segmentation

A Wi-Fi router mistakenly plugged into an access switch with DHCP enabled can issue unintended IPs/gateways/DNS to clients. This may cause an **IP conflict**, or cause **wrong subnet/gateway/DNS** without address duplication. Investigating rogue DHCP requires checking:

- DHCP server identifier and source switch port.
- Which **DHCPOFFER/DHCPACK** messages the client received.
- DHCP relay and actual port/SSID VLAN.
- Whether assigned IP range, gateway, and DNS comply with policy.
- Switch DHCP snooping and NAC logs if deployed.

Do not label an issue "IP conflict" solely because a host got the wrong gateway; prove duplicate IP usage before attributing that cause.

## 12. Detection and Evidence-Collection Workflow

**Rule of thumb:** observe first, change later. On live systems, do not run DHCP release, flush ARP, change IPs, or shut down ports without a plan; those actions can sever remote admin sessions or break services.

### Step 1 — Record Symptoms Precisely

Collect:

- **Suspected duplicate IP**, subnet mask/prefix, gateway, VLAN, VRF, and interface.
- **Start time** (UTC or explicit timezone), frequency, and application impact.
- Hostname, serial/inventory ID, DHCP client identifier/MAC where authorized.
- Network path: Wi-Fi SSID, switch port, VLAN, VPN, cloud/VM host.
- OS alerts, DHCPDECLINE, DAD failures, ARP churn, and switch logs.

### Step 2 — Verify All Involved Parties

Compare **DHCP leases**, DHCP reservations, IPAM/static allocations, live host configurations, and ARP/neighbor tables on relevant devices.

### Step 3 — Check Layer-2 Scope and Routing

Determine whether both entities actually share the **same VLAN/link**. If they sit in two VRFs/sites, it may be **route overlap** rather than an ARP conflict. If on the same VLAN and one IP is a VIP/HA address, check active ownership.

### Step 4 — Determine Root Cause and Priority

Conflicts involving **gateways, DNS, VPN concentrators, domain controllers, databases, or management IPs** take higher priority than a single endpoint due to blast radius. If intentional IP/MAC spoofing is suspected, engage SOC/IR rather than merely "changing the IP to clear the error."

### Step 5 — Edit Only with a Rollback Plan

Record pre-change configs, owner approval, maintenance window, and recovery checks. Keep an **out-of-band management channel** when modifying network-device IPs or gateways.

## 13. Diagnostic Commands on Linux

The commands below are primarily **read-only** and intended for hosts/networks you are authorized to administer. Do not assume all distributions run the same DHCP/network manager services.

~~~bash
# Brief view of all IPv4/IPv6 addresses and interfaces
ip -br address

# Details for a specific interface (replace eth0 with actual name)
ip address show dev eth0

# Routes and default gateway
ip route
ip -6 route

# IPv4/IPv6 neighbor cache
ip neigh show
ip neigh show dev eth0

# Info managed by systemd-networkd, if deployed
networkctl status eth0

# systemd-networkd logs from current boot if present
journalctl -b -u systemd-networkd --no-pager
~~~

**Analysis tip:** if the same IP shows changing neighbor MACs, correlate **timestamps, device logs, and HA state**. Neighbor tables are local caches that can go stale; one observation of another MAC is not enough to prove a conflict.

### 13.1. Scoped ARP Observation

If the investigator has authorized packet-capture access on the interface:

~~~bash
# Capture at most 40 ARP frames passively, no active probing
sudo tcpdump -ni eth0 -c 40 'arp'

# To observe IPv6 NDP/DAD, filter ICMPv6 within authorized scope
sudo tcpdump -ni eth0 -c 40 'icmp6'
~~~

Packet captures can contain sensitive network metadata. Capture only when and where authorized, bound duration/packet counts, and store evidence securely.

**Avoid running aggressive ARP sweeps or subnet-wide scans to check one duplicate IP**; probing can disrupt OT/IoT networks, trigger alerts, or alter caches. Any active verification requires separate design and approval.

## 14. Diagnostic Commands on Windows

On Windows, use PowerShell or Command Prompt to inspect configuration and neighbor tables without changing IPs during observation.

~~~powershell
# View IP, interface, gateway, and DNS
Get-NetIPConfiguration

# List IPv4/IPv6 addresses on host
Get-NetIPAddress

# View ARP/NDP neighbor cache
Get-NetNeighbor

# View routes and interfaces
Get-NetRoute

# Interface DHCP configuration
Get-NetIPInterface
~~~

~~~text
REM Command Prompt
ipconfig /all
arp -a
route print
~~~

**Interpreting results:** distinguish **DHCP** addresses, manually configured addresses, IPv4 Automatic Private IP Addressing (**169.254.0.0/16**) when valid config is not obtained, and IPv6 link-local addresses. A **169.254.x.x** address does not prove a conflict: it can also signal an unreachable DHCP server or link issue.

On Windows DHCP Servers with management tools installed, authorized operators can run **read-only** DHCP PowerShell cmdlets to inspect leases/scopes; syntax varies by deployed version. Never delete leases or reservations before confirming IP ownership.

## 15. Correlating DHCP, Switch, NAC, and IPAM Logs

Reliable investigations require **multi-source correlation**, not relying on a single OS popup.

| Source | What to Collect | Questions to Answer |
|---|---|---|
| **DHCP server** | Leases, client IDs, server identifier, new/renew/DECLINE, scopes | Did the server lease this IP, to whom, and when? |
| **IPAM/CMDB** | IP owner, allocation type, reservations/static, change log | Who is authorized to use this address? |
| **Switch** | MAC address table, VLAN/port, DHCP snooping, DAI events | Where does the associated MAC appear? |
| **NAC/802.1X** | Auth sessions, device/user, VLAN assignment | Which device authenticated on that port/SSID? |
| **Endpoint/OS** | Interface config, ARP/NDP cache, duplicate alerts | What IP is the host actually configuring and using? |
| **Firewall/NDR/IDS** | Observed IP–MAC/flow pairings, ARP spoof alerts | Are there signs of misrouted traffic or spoofing? |
| **Hypervisor/cloud** | vNICs, VM migrations, ENI/interface ownership, IP assignments | Which VM/workload is the platform-recognized owner? |
| **DNS** | A/AAAA records, hostnames, record lifecycle | Are records stale or pointing names to wrong IPs? |

### 15.1. Illustrative Timeline Example

~~~text
09:01:02  DHCP server leases 10.24.30.120 to laptop-12
09:01:14  Client A records ARP 10.24.30.120 -> MAC-LAPTOP
09:01:20  Switch observes MAC-PRINTER on VLAN 30, port 17
09:01:25  Client A records ARP 10.24.30.120 -> MAC-PRINTER
09:01:30  IPAM shows printer-03 statically assigned 10.24.30.120

Hypothesis: printer's static IP sits inside the dynamic DHCP pool.
Not yet conclusive: confirm printer-03 is actively using that IP
and this is not a VIP/proxy ARP or stale cache entry.
~~~

Example timestamps are synthetic. In live systems, standardize timezones, account for delayed log ingestion, and distinguish **event time** from **ingest time**.

## 16. Controlled Conflict-Resolution Plan

### 16.1. Establish One Legitimate Owner

For each conflicting IP, identify **which device/service must retain the address** based on IPAM, service role, owner, and policy. Never arbitrarily change a gateway/HA IP. For a printer wrongly statically assigned inside a DHCP pool, move it to an **approved static range** or a managed reservation.

### 16.2. Prioritize Fixing Allocation Root Cause

| Confirmed Root Cause | Remediation Approach | What to Avoid |
|---|---|---|
| Static IP inside dynamic pool | Move static IP outside pool or exclude IP per design; sync IPAM/DNS | Just renewing the laptop while leaving the pool misconfigured |
| Two DHCP servers serving same range | Remove rogue server or fix failover/split scopes; check relays | Shutting down the primary DHCP server and breaking the whole VLAN |
| Wrong reservation/client ID | Fix IPAM/reservation; manage lease lifecycle | Deleting active client leases without a plan |
| Cloned VMs sharing static IP | Assign unique IPs per VM; fix templates and provisioning | Using one static-IP template across instances |
| HA/VIP split-brain | Restore election/quorum and VIP ownership | Powering off both nodes or changing VIP arbitrarily |
| IPv6 DAD failure | Check address generation, link scope, DHCPv6/SLAAC/static configs | Disabling DAD to "make the error go away" |
| Rogue ARP/NDP | Follow IR: preserve evidence, verify device, enforce NAC/inspection | Just clearing ARP cache without stopping spoof source |
| CIDR overlap across VPN/cloud | Renumber or design controlled NAT/VRF/routing | Picking one random IP and assuming route ambiguity is solved |

### 16.3. Practical Execution Order

1. **Verify owner and blast radius**; separate stale records from live devices.
2. **Preserve evidence:** leases, IPAM records, switch ports, DAD/ARP logs, change events.
3. **Stop erroneous re-allocation:** fix DHCP scopes/exclusions or rogue DHCP once paths are clear.
4. **Fix the unauthorized host:** assign a valid address, subnet/gateway/DNS, and update IPAM.
5. **Refresh caches/neighbors as needed and approved:** allow caches to expire, update mappings via standard protocol messages, or clear at authorized points.
6. **Test bidirectional paths:** routes, DNS, host firewalls, HTTPS/TLS, applications, switch/NAC, and affected flows.
7. **Monitor for recurrence:** lease renewals, sleep/wake, roaming, HA failovers, or restarts of the offending host.

**Avoid modifying production before collecting evidence.** Commands like **`ipconfig /release`**, **`ipconfig /renew`**, flushing ARP/neighbors, altering gateways, or shutting switch ports **mutate network state** and can cut off your own remote management session. Execute only under a plan with an owner, impact assessment, and rollback.

## 17. IPv4 and IPv6 in Cloud, VPN, Wi-Fi, and Containers

### 17.1. Cloud VPC/VNet

Cloud providers strictly govern private IP ownership on **virtual network interfaces**, so classic Ethernet ARP conflicts rarely appear—or virtual fabrics do not expose ARP like physical LANs. Risks still remain:

- IPs misregistered in **IPAM, DNS, service discovery, or app configs**.
- Two sites/VPCs with **overlapping CIDRs** connected via peering/VPN/transit.
- Swapped private IPs/ENIs, restored VM images, or faulty provisioning leaving services pointing to reassigned IPs.
- Two workloads claiming the same IP inside an overlay, container network, or tunnel outside platform allocation controls.

When troubleshooting, prioritize **provider APIs/control plane, interface ownership, subnet/route tables, and audit logs**. Do not assume you can sniff ARP across a VPC or use L2 VM commands to prove conflicts.

### 17.2. VPN and Partner Networks

If a home laptop uses **192.168.1.0/24** and the corporate network uses the same subnet, the client may route traffic onto the home LAN instead of the VPN tunnel or vice versa. This is primarily an **overlapping CIDR/routing issue**, not two hosts colliding at Layer 2.

Solutions include renumbering internal ranges, proper split tunneling/split DNS, more-specific routes, controlled NAT, or service-level proxies rather than full-subnet access. Assess application and partner impact before changing ranges.

### 17.3. Wi-Fi, DHCP, and Roaming

Corporate/guest/IoT Wi-Fi needs explicit **SSID–VLAN mappings**. Clients roaming across SSIDs/VLANs while keeping old IPs, or guest APs/routers inadvertently serving DHCP, can break connectivity or trigger conflicts.

**MAC randomization** on mobile devices alters the DHCP client identity seen by servers. This is not an IP conflict; correlate leases, timestamps, and NAC identification mechanisms.

### 17.4. Containers and Kubernetes

In Kubernetes, CNI/IPAM assigns pod IPs according to the cluster network model. Pod IPs change as workloads replace; Service IPs and node addresses serve distinct roles. Misassigned IPs, stale CNI state, or broken overlays can cause inconsistent routes/endpoints. **Do not declare a LAN IP conflict merely because two application logs share an IP**: it may be a NAT/proxy IP, another cluster, or an isolated network namespace.

Investigate by **cluster, namespace, node, CNI allocation, workload UID, and timestamp**; never manually purge cluster IPAM state outside platform procedures.

## 18. Is an IP Conflict a Security Issue or an Operational Issue?

IP conflicts are usually discovered as **availability** incidents, yet they carry clear security implications:

| Pillar | Risk |
|---|---|
| **Availability** | Connectivity drops, DNS/SSH/API failures, gateway or server outages |
| **Integrity** | Packets reach the wrong device; systems misidentify IP ownership |
| **Confidentiality** | If traffic diverts to an untrusted host and the app fails to authenticate the target, data exposure can occur |
| **Accountability** | IP-based logs blame the wrong user/device, corrupting investigations and policies |

A host intentionally spoofing ARP can create an **on-path** position; a rogue DHCP server can push third-party gateways/DNS. Thus beyond clearing duplicate IPs, security teams should check for indicators of **intentional address hijacking, traffic redirection, or segmentation/NAC bypass**.

### 18.1. Do Not Rely on IP as Sole User Identity

IPs change via reallocation, NAT, proxying, VIPs, or misconfiguration. IP-based firewall rules remain helpful for segmentation, but application authorization requires **authentication, certificates, IAM, VPN/ZTNA, and device context**. Investigation logs should preserve IP, lease window, MAC/port, and authenticated identity where authorized.

### 18.2. Combining Defense Layers

- **Network segmentation:** shrinks blast radius across VLANs/subnets; same-VLAN conflicts can still occur.
- **Firewalls:** block unauthorized inter-zone flows, though gateway firewalls may not see intra-VLAN ARP.
- **IDS/IPS/NDR:** detects abnormal ARP/unknown hosts where sensors have visibility.
- **802.1X/NAC, DHCP snooping, DAI, IP Source Guard:** restrict unauthorized allocations and L2 frames per switch capability.
- **VPN and cloud IPAM:** prevent CIDR overlaps and track IP ownership across remote links.
- **DNS security:** prevents bogus/stale DNS data from compounding IP ownership confusion.
- **Wi-Fi security:** authenticates SSIDs/devices and enforces accurate VLAN and DHCP assignments.

## 19. Practical Scenario: Static Printer Colliding with DHCP Lease

### 19.1. Context

Users VLAN **10.24.30.0/24** has DHCP pool **10.24.30.100–10.24.30.199**. A printer is manually configured with **10.24.30.120** without updating IPAM. A new laptop receives a DHCP lease for **10.24.30.120**, then loses connectivity while printing and displays a duplicate-IP warning.

### 19.2. Sequence of Events

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Printer (static .120)
    participant S as DHCP server
    participant L as Laptop
    participant N as LAN Clients/Neighbors
    P->>N: Printer uses IP .120
    L->>S: Requests IP via DHCP
    S-->>L: Leases .120 because IPAM lacked static entry
    L->>N: Laptop starts using or probing .120
    P->>N: ARP/traffic for .120
    L->>N: ARP/traffic for .120
    N-->>L: Erratic flows or conflict warning
~~~

**Limitation of the example:** a client with proper conflict detection may spot the in-use address and send DHCPDECLINE before activating the IP. This scenario illustrates the root cause, not mandatory behavior on every OS.

### 19.3. Investigation Steps

1. Confirm **subnet/VLAN**, verify both devices share the link and are currently active.
2. Check DHCP server lease, client ID/MAC, issuance time, and gateway/DNS options.
3. Check the static IP on the printer, owner, and IPAM record.
4. Inspect ARP/neighbor mappings and switch ports to rule out VRRP/HA/proxy ARP.
5. Determine blast radius (only laptop/printer or broader clients).

### 19.4. Remediation

Move the printer to an **officially allocated address outside the pool**, or switch to a managed reservation, updating DNS/IPAM. Then manage the laptop's lease lifecycle and verify connectivity. Never delete the lease from the server while the laptop still uses that IP without a plan; address **both ends using the IP**.

### 19.5. Preventing Recurrence

Require static devices to register in IPAM, audit scopes/exclusions regularly, standardize printer/IoT onboarding, and monitor DHCP conflicts. Whenever expanding a subnet or adjusting DHCP ranges, run overlap checks against all static/reserved entries before deployment.

## 20. Additional Scenarios to Distinguish

### Scenario A — Two DHCP Servers Sending Offers on the Same VLAN

Users get different gateways/DNS and occasional duplicate IPs. Investigate via server identifiers, DHCP snooping logs, switch ports, and relay configuration. **Never shut down the second server before knowing whether it is rogue or an authorized failover partner.**

### Scenario B — IPv6 Conflict After Static Configuration

Two hosts on the same link are assigned the same IPv6 unicast address. Operating systems log DAD failures / unusable tentative addresses. Inspect NS/NA, interfaces, prefixes, and static/DHCPv6/SLAAC configs, then fix the duplicate assignment; never disable DAD.

### Scenario C — VPN Network Overlaps 192.168.1.0/24

Home LAN and corporate LAN share the same subnet; internal apps fail despite healthy DHCP. Inspect client and tunnel routes, split DNS, and both network ranges. This is primarily **routing overlap**, not an office ARP conflict.

### Scenario D — Gateway VIP Changes MAC

After VRRP failover, gateway neighbor entries flip MACs and switches log MAC moves. If HA election succeeded cleanly, this may be **normal operation**. Investigate an actual conflict only if two nodes hold the VIP simultaneously, packets misroute, or apps drop.

### Scenario E — Cloned VMs Share Static IP

A VM template with a hardcoded static IPv4 is deployed multiple times into the same subnet. Two VMs boot together and collide. Fix the template/provisioning, assign unique IPs via IPAM/DHCP/reservations, and check static IPv6 settings too if present.

### Scenario F — IP Recently Freed Yet Services Still Misroute

IPAM/DHCP shows a single owner, yet users still hit the wrong endpoint. Check **stale ARP, stale DNS A/AAAA, load balancer pools, application caches, and TTLs** before assuming the IP conflict persists.

## 21. Post-Remediation Verification and Test Matrix

Conduct checks on **authorized networks/devices**, prioritizing read-only inspection and small approved probes. Declare completion only when both business connectivity and address-management sources align.

| Test | Scenario | Expected Result | Evidence |
|---|---|---|---|
| T-01 | DHCP client on Users VLAN gets IP | Inside valid pool; no overlap with static/reservations | Lease, IPAM, interface config |
| T-02 | Statically configured printer/IoT | IP in designated range, never re-leased by DHCP | IPAM, DHCP exclusions, device |
| T-03 | Two legitimate HA DHCP servers | Coordinated leases and scopes | Failover status, lease logs |
| T-04 | Rogue DHCP safely simulated in lab | Untrusted ports cannot issue unauthorized leases | DHCP snooping logs |
| T-05 | ARP mapping for remediated IP | Matches true owner, no unexpected churn | Neighbor tables, switch port |
| T-06 | Planned gateway HA failover | VIP stays healthy, no split-brain | HA events, routes, ARP/NA |
| T-07 | IPv6 DAD in lab with valid config | Address becomes usable, zero duplicate errors | IPv6 interface/DAD logs |
| T-08 | Static-IP device under DAI/IP Source Guard | Functions via accurate binding/policy | Binding table, permit/deny logs |
| T-09 | VPN connecting partner/cloud network | Non-overlapping CIDRs or approved route/NAT design | Global IPAM, route tests |
| T-10 | Corporate vs. guest Wi-Fi | Accurate VLAN, DHCP scope, and access rights | SSID/VLAN, DHCP options, firewall |
| T-11 | DNS A/AAAA after IP change | Points to right owner per TTL/policy | Authoritative DNS, client cache |
| T-12 | Application access to remediated IP | Connects and authenticates right target, beyond ping | TLS/SSH fingerprint per procedure, app logs |
| T-13 | After planned renew/reboot/roaming | Conflict does not recur | DHCP/OS logs, monitoring |
| T-14 | IP conflict alerting system | Assigned owner, distinguishes HA/VIP from real faults | Alert/ticket and correlated logs |

## 22. Common Mistakes

| Misconception or Mistake | Consequence | Correct Practice |
|---|---|---|
| "Two devices in different VLANs with the same IP are definitely conflicting." | Investigates wrong scope | Check link/VRF/routing; separate overlap from duplicate host IP |
| "ARP MAC change means an attacker is present." | False alarms on HA or VM migrations | Check VIP, failover, switch, and owner |
| "With DHCP enabled, duplicate IPs are impossible." | Misses static IPs, rogue servers, and broken leases | IPAM, scope exclusions, snooping, audits |
| "Ping succeeds, so the IP is not duplicated." | One of the competing hosts answered | Correlate MAC/port/lease and symptoms over time |
| "Ping timeout means IP conflict." | Could be firewall, routing, or host offline | Verify config, neighbors, and logs |
| "Clearing ARP cache fixes the root cause." | Bad mapping returns | Fix IP source, host, ARP spoofing, or HA |
| "Just change the laptop's address." | Static printer stays in DHCP pool; conflict recurs | Fix allocation policy and IPAM |
| "Enabling DAI on all VLANs is instantly safe." | Static devices lose connectivity | Prepare bindings/ACLs and test |
| "An IP is a stable user identity." | Audits and access controls fail on lease change/NAT | Combine identity, lease window, and device |
| "IPv6 cannot have duplicate addresses." | DAD/ND faults go unnoticed | Inspect SLAAC/DHCPv6/static and ND |
| "Cloud has no ARP, so no address faults exist." | Misses overlaps, IPAM/control-plane, and overlay bugs | Check virtual interfaces, routes, IPAM, and DNS |
| "Changing a gateway IP remotely is minor." | Risks total management lockout or outage | Maintenance window, out-of-band access, and rollback |

## 23. DHCP and IP Management Operations Checklist

- [ ] Maintain IPAM as the central source for all subnets, VRFs, sites, VPCs/VNets, VPNs, and owners.
- [ ] Document static IPs, reservations, dynamic pools, gateways/VIPs, exclusions, and reserve ranges.
- [ ] Ensure DHCP scopes never overlap static/reserved IPs or uncoordinated DHCP servers.
- [ ] Verify DHCP failover/HA, relays, server identifiers, and VLAN mappings during config changes.
- [ ] Require formal owner and IP registration for IoT/printers/OT and static servers.
- [ ] Monitor DHCPDECLINE, OS duplicate warnings, IPv6 DAD failures, and ARP/ND anomalies.
- [ ] Deploy DHCP snooping, DAI, IP Source Guard, and NAC where suitable, testing static-IP devices.
- [ ] Distinguish ARP spoofing, stale ARP, VIP/HA, VM migration, and genuine IP conflicts.
- [ ] Cover both IPv4 and IPv6; never block all ICMPv6 and break NDP/DAD.
- [ ] Correlate IP–MAC–switch port–VLAN–lease time logs with identity and access rights where appropriate.
- [ ] Account for Wi-Fi/mobile MAC randomization so identification policies stay accurate.
- [ ] Audit IPAM across on-prem, cloud, VPN/SD-WAN, and partners to avoid overlapping CIDRs.
- [ ] Update DNS A/AAAA and service discovery when addresses or owners change.
- [ ] Maintain runbooks for preserving evidence, isolating root cause, fixing config, verifying, and rolling back.
- [ ] Never change production leases/IPs/ARP or shut ports without an owner and impact assessment.
- [ ] Test DHCP renewals, host reboots, Wi-Fi roaming, HA failovers, and VM deployments.
- [ ] Tune duplicate alerts to curb false positives without missing real incidents.

## 24. Self-Check Questions

**1. What defines a true IP conflict?**  
Two or more entities simultaneously using the same address within a scope where that address must be unique, causing forwarding ambiguity. Identical IPs in completely isolated networks are not inherently a conflict.

**2. Why is a static IP inside a DHCP pool a major risk?**  
Because the DHCP server may be unaware of the manually configured host and lease that exact IP to another client.

**3. What does DHCPDECLINE mean?**  
The client reports an offered/assigned address is unusable, such as after detecting a conflict. Not every OS or every collision generates DHCPDECLINE.

**4. Why aren't two MACs answering for one IP enough to prove two hosts have duplicate IP configs?**  
It could be HA/VIP, proxy ARP, stale neighbor cache, failover, or ARP spoofing. Inspect switch ports, ownership, state, and timestamps.

**5. What is DAD's role in IPv6?**  
To check that a candidate IPv6 address is not already used by another node on the same link before putting it into normal operation per deployment rules.

**6. Why does a home network and corporate network sharing 192.168.1.0/24 break VPNs without necessarily being an ARP conflict?**  
Because the two LANs are separate; the issue arises when routes to the shared prefix become ambiguous or pick the wrong next hop across the VPN.

**7. How do DHCP snooping and DAI differ?**  
DHCP snooping controls DHCP message sources and builds bindings; DAI validates ARP against bindings/policies. DAI must be planned for static-IP hosts.

**8. Why shouldn't you run `ipconfig /release` on a remote admin host immediately when suspecting a conflict?**  
It can drop the host's IP/connectivity, locking out the administrator without fixing the root cause.

**9. After changing a printer's IP, why must DNS and IPAM still be checked?**  
Because hostnames may still point to the old IP and DHCP might keep misallocating if pools/reservations remain uncorrected; changes must synchronize across the lifecycle.

**10. Can an IP conflict be a security indicator?**  
Yes. ARP/NDP spoofing or rogue DHCP can misdirect traffic to unauthorized devices. Evidence is still needed to separate this from ordinary operational errors.

## 25. References

- [RFC 2131 — Dynamic Host Configuration Protocol](https://www.rfc-editor.org/rfc/rfc2131): IPv4 DHCP lease issuance and messages such as DHCPDECLINE.
- [RFC 5227 — IPv4 Address Conflict Detection](https://www.rfc-editor.org/rfc/rfc5227): ARP Probe/Announcement and IPv4 conflict detection mechanisms.
- [RFC 826 — An Ethernet Address Resolution Protocol](https://www.rfc-editor.org/rfc/rfc826): ARP mechanism mapping IPv4 to Ethernet MAC.
- [RFC 4861 — Neighbor Discovery for IP version 6 (IPv6)](https://www.rfc-editor.org/rfc/rfc4861): IPv6 NS/NA and neighbor caches.
- [RFC 4862 — IPv6 Stateless Address Autoconfiguration](https://www.rfc-editor.org/rfc/rfc4862): SLAAC and Duplicate Address Detection.
- [RFC 8415 — Dynamic Host Configuration Protocol for IPv6 (DHCPv6)](https://www.rfc-editor.org/rfc/rfc8415): DHCPv6 model, DUID/IAID, and address allocation.
- [RFC 5798 — Virtual Router Redundancy Protocol (VRRP) Version 3](https://www.rfc-editor.org/rfc/rfc5798): virtual routers/HA gateways to distinguish from unauthorized IP conflicts.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 ranges reusable across separate networks.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policies and segmentation tied to address management.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): limits of trusting identity solely from network location/IP.

**Takeaway:** An IP conflict is not merely "two machines having the same address" on paper: verify **same link/routing scope, same timeframe, and rightful authorized owner**. Effective prevention requires **coordinated DHCP, IPAM with clear owners, ARP/NDP and L2 controls, VIP/HA governance, and safe change workflows**. When investigating, preserve evidence, separate conflicts from route overlaps or stale caches, **fix the faulty allocation source**, then verify connectivity and monitor against recurrence.
