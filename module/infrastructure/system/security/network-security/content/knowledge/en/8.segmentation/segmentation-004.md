# VLANs: Layer 2 Network Segmentation and Inter-Zone Flow Control

An office has networks for employees, guests, IP cameras, printers, and servers. If all of them sit in a single Ethernet broadcast domain, broadcast traffic spreads widely, devices in different groups can easily reach one another at Layer 2, and incidents can impact multiple departments. A **Virtual LAN (VLAN)** allows a physical switching infrastructure to be divided into multiple logical Layer 2 domains, helping organize traffic and establish an initial boundary for security policies.

VLANs are part of the **Segmentation** topic in the **SECURITY_NETWORK_SECURITY** module. Understanding VLANs helps you design segmentation between users and workloads alongside firewalls/ACLs, VPNs, network port authentication, intrusion monitoring, DNS security, wireless networks, and virtualization/cloud infrastructure. However, **a VLAN by itself does not replace a firewall, authentication, or encryption**: once a device routes between VLANs, access permissions must be controlled separately.

After this lesson, you will be able to:

- Explain VLAN IDs, broadcast domains, access ports, trunk ports, and Ethernet frames with 802.1Q tags.
- Distinguish between VLANs, IP subnets, security zones, VRFs, and inter-VLAN routing mechanisms.
- Design VLAN groups by trust level and describe flows that must be allowed or denied.
- Identify VLAN, trunk, native VLAN/PVID misconfigurations and Layer 2 risks.
- Inspect configurations, packets, and access outcomes without drawing false conclusions from a single indicator.

## 1. What Problem Do VLANs Solve?

**A VLAN is a logical broadcast domain at the data link layer**, typically implemented on Ethernet switches under IEEE 802.1Q. Ports belonging to the same VLAN can exchange Layer 2 frames according to switching policy; normal broadcast frames remain confined to that VLAN rather than flooding automatically into other VLANs.

Example:

```text
                     A Physical Switch
        +--------------------------------------+
        | VLAN 10: Employees   ports 1, 2, 3   |
        | VLAN 20: Guests      ports 4, 5      |
        | VLAN 30: Cameras     ports 6, 7, 8   |
        +--------------------------------------+

VLAN 10: PC-A --- PC-B         (separate broadcast)
VLAN 20: Guest-A --- Guest-B   (separate broadcast)
VLAN 30: Cam-A --- Cam-B       (separate broadcast)
```

In the design above, an ARP Request emitted by PC-A in VLAN 10 is normally not bridged to access ports in VLAN 20 or VLAN 30. However, if a router, Layer 3 switch, or firewall is configured to forward between VLANs, **IP traffic can still flow from PC-A to Guest-A**. VLANs limit the switching domain, while Layer 3–7 policies decide whether cross-boundary communication is permitted.

### 1.1. Why Not Just Use Two Different IP Ranges?

Suppose two groups of machines use `10.10.10.0/24` and `10.10.20.0/24`, yet both plug into the same VLAN. Having different subnets **does not split the broadcast domain**: Ethernet broadcasts still reach both groups, and hosts can reconfigure their IP addresses to communicate directly if network conditions allow.

Conversely, if the same IP range is placed in two VLANs that are not Layer-2 bridged together, hosts in those two VLANs may fail to resolve ARP to talk directly, even though they appear to share a subnet. Standard design maps **each user/workload VLAN to a distinct IP subnet** to keep routing and troubleshooting clean. This is a best-practice convention, not a rigid requirement of every technology.

### 1.2. VLANs Are Not Absolute Physical Boundaries

Multiple VLANs can share the same switch, uplink cables, and management plane. A single trunk or switch misconfiguration can affect multiple VLANs. Where extremely strict isolation is required, dedicated hardware, VRFs, firewalls, or additional isolation controls may be needed depending on the threat model.

## 2. Ethernet and IEEE 802.1Q VLAN Tags

In standard Ethernet, a frame contains Destination MAC, Source MAC, EtherType/Length, payload, and FCS. On **tagged** links, IEEE 802.1Q inserts a **4-byte** tag between Source MAC and the original EtherType/Length.

```text
Untagged Ethernet:
  Destination MAC | Source MAC | EtherType | Payload | FCS

802.1Q Tagged Ethernet:
  Destination MAC | Source MAC | TPID 0x8100 | TCI | EtherType | Payload | FCS
                                    2 bytes   2 bytes
```

The FCS is recalculated whenever a frame is modified along the forwarding path. Devices must handle the larger frame size caused by the 4-byte tag; frame limits and MTU depend on hardware/configuration. Some environments also use **802.1ad (Q-in-Q)** to stack multiple tags in a single frame for service-provider scenarios.

### 2.1. Fields Inside the TCI

| Field | Bits | Meaning |
|---|---:|---|
| PCP (Priority Code Point) | 3 | Classifies traffic priority at Ethernet/802.1p; can support QoS mechanisms. |
| DEI (Drop Eligible Indicator) | 1 | Flag marking frames eligible to be dropped first during congestion. |
| VID (VLAN Identifier) | 12 | Numeric identifier of the VLAN carried in the tag. |

VID has 12 bits, giving representable values `0–4095`, however:

- **VID 0** indicates a frame carrying priority information (*priority-tagged*) without specifying a VLAN via VID; VLAN assignment depends on port/device rules.
- **VID 4095** is reserved and not used as a regular VLAN.
- **VID 1–4094** are standard VLAN identifier values; some switches reserve additional VLAN IDs for internal features or enforce platform-specific limits. VLAN 1 often serves a default role on many switches, though exact behavior varies.

**A VLAN ID has meaning only within the configured Layer 2/trunk domain**, not as a "global address." Two independent networks can both use VLAN 20 without belonging to the same broadcast domain.

### 2.2. Tagged and Untagged Describe How Frames Traverse a Port

A **tagged** frame carries an 802.1Q tag; an **untagged** frame does not. On typical user ports, computers send and receive untagged frames. The switch assigns incoming frames to a VLAN based on port configuration upon receipt, and can attach a tag when forwarding across a trunk uplink.

```text
Employee PC                 SW-A                     SW-B                 Server
untagged                   VLAN 10                  VLAN 10              untagged
    |                         |                         |                    |
    +--- access VLAN 10 ------+--- trunk tagged 10 -----+--- access VLAN 10 -+
```

At the PC, a capture on an access port typically shows no VLAN tag because the tag does not exist on that link segment. Concluding "the network does not use VLANs" from such a capture is incorrect.

## 3. Access Ports, Trunk Ports, Native VLAN, and PVID

### 3.1. Access Ports

An **access port** typically belongs to a single VLAN for user data. Untagged frames entering the port are classified into the access VLAN; frames sent toward the endpoint are normally untagged.

Example: `Gi1/0/10` is an access port in VLAN 10. A laptop on that port does not need to tag its own frames to join VLAN 10. If the port is accidentally assigned to VLAN 20, the machine may receive DHCP from the guest network or fail to reach the employee gateway.

Certain features such as **voice VLAN** allow a single port connecting an IP phone and a PC to use different tagging schemes for voice and data. That is an intentional configuration; do not assume from the word "access" that every frame on every device is completely untagged.

### 3.2. Trunk Ports

A **trunk** carries traffic for multiple VLANs over a single link, commonly between switches, switch–router, switch–firewall, switch–hypervisor, or switch–access point supporting multiple SSIDs/VLANs.

```text
Floor 1 Switch                                 Core Switch
 VLAN 10 -----\                            /--- VLAN 10
 VLAN 20 ------+=== trunk: VLAN 10,20,30 ==+--- VLAN 20
 VLAN 30 -----/                            \--- VLAN 30
```

A trunk must be configured consistently on both ends regarding allowed VLANs, tagging/untagging, native VLAN/PVID, MTU, and feature compatibility. **Do not leave a trunk carrying all VLANs by default** when only a few are needed. The set of allowed VLANs on a trunk is part of the attack surface.

### 3.3. Native VLAN and PVID

In common Cisco-style terminology, the **native VLAN** is the VLAN assigned to untagged frames received on an 802.1Q trunk; when transmitted out of the trunk, traffic belonging to the native VLAN may be sent untagged depending on configuration. On other platforms, **PVID (Port VLAN ID)** typically refers to the VLAN assigned to untagged or priority-tagged frames entering a port.

Both ends of a trunk should agree on how untagged and tagged frames are handled; a native VLAN/PVID mismatch can cause frames to be classified into the wrong VLAN.

Mismatch example:

```text
Switch A trunk: native VLAN 99   -------  Switch B trunk: native VLAN 10

Untagged frame from A  -----------------> B classifies into VLAN 10
```

Depending on the vendor, devices may emit native VLAN mismatch warnings or drop frames, but **never assume every switch blocks this mismatch automatically**. Where strict control is required, use an unused non-user native VLAN, restrict allowed VLANs, and configure tagged-only trunks if hardware/OS supports it.

### 3.4. Comparing Port Modes

| Criterion | Access | Trunk |
|---|---|---|
| Common use | Connect PCs, cameras, printers | Connect switches, firewalls/routers, hypervisors, multi-SSID APs |
| Normal data VLANs | One access VLAN | Multiple allowed VLANs |
| Frames on the wire | Usually untagged | Usually tagged by VID; may carry untagged native |
| Common errors | Wrong VLAN assignment, disabled port | Missing allowed VLAN, native mismatch, wrong tagging |
| Risks to consider | Rogue endpoints, DHCP/ARP spoofing, MAC flooding | Overly broad config, bad trunk negotiation, frames injected into wrong zone |

## 4. How Do VLANs, Subnets, VRFs, and Firewalls Differ?

| Concept | Primary Scope | Function |
|---|---|---|
| **VLAN** | Layer 2 | Splits switching/broadcast domains on Ethernet. |
| **IP subnet** | Layer 3 | Organizes IP addressing and how hosts distinguish local vs. gateway-routed targets. |
| **SVI (Switch Virtual Interface)** | Layer 3 interface of a VLAN on an L3-capable switch | Serves as gateway IP or management/routing interface for the VLAN. |
| **Inter-VLAN routing** | Layer 3 | Forwards IP packets between subnets associated with VLANs. |
| **VRF** | Layer 3 | Separates routing tables/domains within one device; can combine with VLANs. |
| **ACL / firewall policy** | Layers 3–7 depending on solution | Permits or denies flows between zones and services. |
| **Microsegmentation** | By workload/identity and policy | Tightens access more granularly than subnets/VLANs; implementation depends on platform. |

VLAN 10 and VLAN 20 can be **Layer-2 isolated** yet still routed to each other by a Layer 3 switch. Many devices with IP routing enabled and SVIs configured for both VLANs permit IP communication via default routing unless additional ACLs/firewalls are applied. **Do not equate "two VLANs" with "cross-access is blocked."**

### 4.1. When a Host Sends a Packet to Another VLAN

Suppose:

- PC-A: `10.10.10.50/24`, gateway `10.10.10.1`, in VLAN 10.
- Server-B: `10.10.20.80/24`, gateway `10.10.20.1`, in VLAN 20.
- A firewall/router has Layer 3 interfaces in both VLANs and a policy permitting the required service.

Flow:

1. PC-A sees `10.10.20.80` is **outside its local network** (`10.10.10.0/24`), so it picks next hop `10.10.10.1`.
2. PC-A uses ARP to find the MAC of the **gateway in VLAN 10**, not Server-B's MAC.
3. The frame reaches the gateway for Layer 3 processing; the router/firewall checks routes and policy for VLAN 10 → VLAN 20.
4. If policy allows, the router builds a new frame sent into VLAN 20 with the appropriate next-hop/Server-B MAC.
5. Return traffic must have a valid reverse route and satisfy stateful or return-direction network rules.

```mermaid
flowchart LR
    A["PC-A 10.10.10.50<br/>VLAN 10"] -->|"Frame to gateway MAC"| G["Router / Firewall<br/>Inter-VLAN policy"]
    G -->|"New frame in VLAN 20"| B["Server-B 10.10.20.80<br/>VLAN 20"]
```

Routing **rewrites Layer 2 headers hop-by-hop**, while source/destination IP addresses typically remain intact unless NAT is present. Each VLAN retains its own ARP/broadcast domain; routers do not bridge ordinary ARP broadcasts between VLANs.

## 5. Designing VLANs by Trust Level

Do not create VLANs solely by department count or org chart if that does not reflect actual access flows. Start from assets, trust levels, data sensitivity, and required connectivity.

Example office plus application infrastructure model:

| VLAN | Suggested Name | Illustrative Subnet | Devices / Workloads | Goal |
|---:|---|---|---|---|
| 10 | `CORP` | `10.10.10.0/24` | Employee laptops | Access corporate services per permissions. |
| 20 | `GUEST` | `10.10.20.0/24` | Guest Wi-Fi | Only permitted Internet and essential infrastructure services. |
| 30 | `IOT` | `10.10.30.0/24` | Cameras, printers, smart devices | Reduce reachability to user machines and sensitive systems. |
| 40 | `SERVER` | `10.10.40.0/24` | APIs and internal servers | Accept only required service connections. |
| 50 | `MGMT` | `10.10.50.0/24` | Switch/firewall/AP management IPs | Only from authorized admin stations or VPN. |

The `10.10.x.0/24` subnets are design examples only. In production networks, avoid address overlaps with WAN/VPN, other sites, or connected cloud subnets.

### 5.1. Traffic Flow Matrix (Security Policy)

| Source → Destination | Example Policy | Notes |
|---|---|---|
| `GUEST → Internet` | Allow needed services via controlled egress | Can filter DNS and restrict services per org policy. |
| `GUEST → CORP/SERVER/MGMT` | Default deny | Exceptions require explicit business need and risk review. |
| `CORP → SERVER` | Allow HTTPS/TCP `443` or designated apps | Do not open all ports merely for being on the corporate network. |
| `CORP → IOT` | Allow only printing/needed device services | Some discovery protocols need a controlled relay/proxy. |
| `IOT → SERVER` | Allow only collection, management, telemetry targets | IoT devices must not freely reach databases/management infrastructure. |
| `MGMT → Switch/Firewall/AP` | Allow SSH/HTTPS/secure SNMP from authorized admin stations | Strong authentication, logging, and auditing. |
| `Any VLAN → DNS/DHCP/NTP` | Allow exact needed baseline services | DHCP relay, DNS resolver, NTP, and baseline services must be explicitly designed. |

**A matrix is an intended policy, not enforced automatically by VLANs.** It must be translated into ACLs, firewall rules, controlled VRF route leaking, host firewalls, or suitable policies. Devices within the same VLAN can typically talk directly at Layer 2 **without crossing an inter-VLAN firewall**; if per-device isolation is needed, consider private VLANs, port isolation, switch/wireless policies, or microsegmentation.

### 5.2. Operational Segmentation Principles

1. Create VLANs around groups with similar trust levels and communication needs.
2. List flows as **source → destination → protocol/port → purpose** before writing rules.
3. Route inter-zone traffic through devices capable of policy enforcement and logging.
4. Restrict both inbound and outbound inter-zone traffic as needed; account for DNS, DHCP relay, NTP, updates, and monitoring.
5. Maintain documentation, diagrams, and VLAN–subnet–gateway–trunk mappings to support changes and investigations.
6. Periodically verify both **permitted** and **prohibited** flows.

## 6. Illustrative Configuration on a Cisco IOS-Style Switch

The examples below are for conceptual learning; syntax varies by vendor, hardware series, OS version, and L2/L3 capabilities. Review actual configs and rollback plans before applying changes.

### 6.1. Creating VLANs and Configuring an Access Port

```text
configure terminal
vlan 10
 name CORP
vlan 20
 name GUEST
vlan 30
 name IOT
vlan 40
 name SERVER
vlan 50
 name MGMT
vlan 999
 name UNUSED_NATIVE

interface GigabitEthernet1/0/10
 description Employee laptop - VLAN 10
 switchport mode access
 switchport access vlan 10
 spanning-tree portfast
 spanning-tree bpduguard enable
 no shutdown
end
```

`portfast` and `bpduguard` here apply to **controlled endpoint access ports**, not indiscriminately to switch uplinks. Depending on technology, ports with voice VLANs or specialized devices require different configurations.

### 6.2. Configuring a Trunk with a Minimal Allowed VLAN List

```text
configure terminal
interface GigabitEthernet1/0/48
 description Uplink to distribution switch
 switchport mode trunk
 switchport trunk native vlan 999
 switchport trunk allowed vlan 10,20,30,40,50
 no shutdown
end
```

Ensure **both ends match**: the list of allowed VLANs, tagging behavior, and native VLAN. The example picks VLAN 999 as a non-user native VLAN; the allowed VLAN list excludes VLAN 999 to prevent carrying user traffic untagged on the native VLAN across the uplink. Exact behavior must be verified on real switch hardware. Some platforms support forcing tagging even for the native VLAN, but syntax and compatibility must be checked.

For ports connecting only PCs, switching them to trunk mode is usually **unnecessary** and can increase risk when endpoints are uncontrolled.

### 6.3. Observation Commands

```text
show vlan brief
show interfaces trunk
show interfaces GigabitEthernet1/0/10 switchport
show interfaces GigabitEthernet1/0/48 switchport
show mac address-table vlan 10
show spanning-tree vlan 10
show interfaces status
```

These commands show whether VLANs exist, port access/trunk state, allowed VLANs, native VLAN, MAC table, and STP state. Command names and output fields vary by vendor and version. When the device acts as a Layer 3 gateway, also inspect SVI/interface IPs, route tables, ACLs, and firewall policies; **seeing a VLAN exist does not mean routing or policy is correct**.

## 7. Inter-VLAN Routing: Passing Through Gateways and Policy

For two VLANs on different subnets to communicate over IP, a **router or Layer 3 switch** (or firewall) is needed. Two common models exist:

- **Router-on-a-stick:** one physical link between switch and router uses an 802.1Q trunk; the router has subinterfaces like `Gi0/0.10`, `Gi0/0.20`, each holding the gateway IP for its VLAN.
- **SVIs on a Layer 3 switch:** the switch defines `interface vlan 10`, `interface vlan 20` with gateway addresses; IP packets are routed between VLANs using switch routing.

```text
 VLAN 10 (10.10.10.0/24)    ──┐
                              ├── L3 gateway / firewall ── other networks
 VLAN 20 (10.10.20.0/24)    ──┘
```

Once both VLAN interfaces exist on the same device with routing enabled, traffic can flow between them based on routes. To enforce the matrix in Section 5, attach ACLs/firewall rules in the right direction and at the right control point. If VLANs are routed on an L3 switch before traffic reaches a firewall, an external firewall **cannot see** that inter-VLAN flow.

### 7.1. DHCP Across Multiple VLANs

DHCPv4 clients normally use local broadcasts. A DHCP broadcast from VLAN 20 **does not automatically bridge** into VLAN 10 or reach a DHCP server in VLAN 40. If the DHCP server sits on another network, the gateway usually requires a properly configured **DHCP relay**; the relay forwards the necessary data at Layer 3.

Example: a client in VLAN 20 sends DHCP Discover; the VLAN 20 gateway relays it to the DHCP server for scope `10.10.20.0/24`, then returns the reply to VLAN 20. The DHCP server must have the matching scope, and firewall policy must permit the required relay flow. IPv6 DHCPv6, SLAAC, and Router Advertisements work differently from DHCPv4; do not mechanically apply IPv4 broadcast assumptions.

### 7.2. Some Traffic Does Not Cross VLANs Automatically

ARP, Ethernet broadcasts, and many link-local broadcast/multicast discovery mechanisms are not forwarded across VLANs by routers under normal operation. For example, printing via mDNS discovery or IoT ecosystems may require a managed discovery gateway/proxy/relay, followed by policies to the target service.

**Do not solve this by bridging all VLANs together.** Instead, identify the discovery protocol, deploy a managed proxy/relay, and allow only the exact required connections.

## 8. Security Risks Related to VLANs

VLANs help segment networks, yet they rely on hardware, firmware, and configurations that can contain flaws. Common issues include:

| Risk | Condition / Impact | Defense Direction |
|---|---|---|
| **Uncontrolled trunk negotiation** | Endpoint ports can transition/negotiate into trunks on some platforms | Force `access mode` on user ports; disable automatic trunk negotiation where supported. |
| **Native VLAN mismatch** | Untagged frames are misclassified into the wrong VLAN across a trunk | Synchronize native VLAN/PVID, audit tagging, and restrict allowed VLANs. |
| **VLAN hopping via misconfiguration** | Traffic lands in an unintended VLAN due to bad trunk/tag configs or special handling | Restrict trunks, avoid user VLANs as uplink native VLANs, update firmware, test tagged/untagged behavior. |
| **Double tagging** | Under certain native VLAN and stacked-tag conditions, frames may be classified into another VLAN | Use an unused native VLAN, enforce consistent tagging, restrict trunk VLANs; do not assume every network is equally exploitable. |
| **ARP spoofing** | Hosts in the same Layer 2 domain attempt to poison IP–MAC mappings | Dynamic ARP Inspection (where supported), DHCP binding controls, endpoint security, and encryption. |
| **Rogue DHCP server** | Untrusted device hands out false IPs/gateways/DNS within a VLAN | DHCP snooping, proper trusted/untrusted port placement, NAC, and monitoring. |
| **MAC flooding or broadcast storm** | Exhausts switch/VLAN resources or affects forwarding behavior | Port security, storm control, monitoring, device limits, appropriately sized segments. |
| **STP manipulation** | Device plugged into an uncontrolled port disrupts Layer 2 topology | BPDU Guard on edge ports, Root Guard at appropriate locations, switch link controls. |
| **Overly broad inter-VLAN access** | L3 routing lets guest traffic reach server/mgmt zones | Default-deny ACLs/firewalls, open only required services, and monitor flows. |

**VLAN hopping is not a default property of every VLAN.** Exploitability depends on tagging, native VLAN, trunk negotiation, and switch implementation. The right assessment approach is to audit configurations and verify protections within authorized scope, rather than assuming any trunk allows VLAN bypass.

### 8.1. Layer 2 Protections Must Be Placed Properly

- **802.1X/NAC:** authenticates devices/users before granting network access; can dynamically assign VLANs via RADIUS attributes. Maintain policies for non-802.1X devices and RADIUS unavailability.
- **DHCP snooping:** distinguishes which ports may send DHCP server responses and maintains bindings (on supported platforms); misconfiguring trusted ports can break DHCP.
- **Dynamic ARP Inspection:** validates ARP against binding tables or trusted sources; static-IP devices may need alternate verification mechanisms.
- **IP Source Guard / port security:** limits IP/MAC sources or MAC count per port; account for IP phones, VMs, and multi-MAC devices.
- **BPDU Guard, Root Guard, storm control:** reduce topology/storm risks, but enabling them incorrectly on uplinks or special ports can cause outages.
- **Switch administration:** isolate management traffic, disable unused services, restrict to SSH/HTTPS/SNMPv3, and log configuration changes.

These features supplement VLANs; they are not absolute guarantees against every Layer 2 attack.

## 9. VLANs in Wi-Fi, Virtualization, and Cloud

### 9.1. Wi-Fi SSIDs and VLANs

An access point can map `CORP-WIFI` to VLAN 10 and `GUEST-WIFI` to VLAN 20. The uplink between AP and switch is usually a trunk carrying the relevant VLANs. An SSID can also assign VLANs dynamically via 802.1X/RADIUS per user/device, depending on the WLAN system.

```text
Laptop -- SSID CORP-WIFI --\
                           AP === trunk VLAN 10,20 === Switch
Phone  -- SSID GUEST-WIFI -/
```

Separating VLANs for two SSIDs divides Layer 2 domains, but **guest isolation** also requires policies blocking guest → corp, potentially client isolation within the same SSID/VLAN, DNS policies, and appropriate Internet egress. Wireless protections such as WPA2-Enterprise/WPA3-Enterprise and 802.1X address a different layer than VLAN assignment.

### 9.2. Hypervisors and Containers

On a hypervisor, a virtual switch can bind a port group to a specific VLAN ID or carry tagged traffic across physical uplinks. If a server's port group uses VLAN 40 while the upstream switch trunk omits VLAN 40, the VM cannot communicate even with correct guest IP settings.

In container networks, workloads may use bridges, overlays, or CNIs with distinct network policies. Do not assume a pod or container always maps to an 802.1Q VLAN; verify the actual network datapath.

### 9.3. Cloud VPCs and Overlays

AWS VPC, Azure VNet, and Google Cloud VPC provide logical network segmentation and routing/security policies via platform-specific constructs. **A cloud subnet is not an 802.1Q VLAN you can inspect on a trunk.** Large data centers may use overlays (such as VXLAN with VNIs) or SDN/virtualization to scale beyond traditional VLAN limits.

When linking on-premises to cloud via VPN/Direct Connect/ExpressRoute/Interconnect, distinguish **VLAN tags on the physical Ethernet interconnect** from **segmentation, routes, and firewall policies inside the cloud network**. Using the same VLAN ID in two places does not join two network domains on its own.

## 10. Observing VLANs with Network Tools

### 10.1. On Switches

Depending on the switch OS, common inspection commands include:

```text
show vlan brief
show interfaces trunk
show interfaces GigabitEthernet1/0/10 switchport
show mac address-table vlan 20
show spanning-tree vlan 20
show interfaces status
```

Check in order: Does the VLAN exist and is it active? Is the port correctly set to access/trunk? Does the trunk allow the VID? Is that VID STP-blocked on a branch? Which VLAN did the switch learn the endpoint's MAC on? Are there port/security errors or broadcast storms?

### 10.2. On Linux and in Packet Captures

The following commands are observation examples; output depends on NIC, driver, namespace, and link design:

```bash
# View interfaces, IP addresses, and VLAN sub-interfaces if present
ip -br link
ip -br addr
ip -d link show

# View routing and ARP/neighbor tables
ip route
ip neigh show

# On a VLAN-filtering Linux bridge, inspect VLAN membership
bridge vlan show

# When capturing on a tagged link, show MAC addresses and VLAN info
sudo tcpdump -eni eth0

# Capture VLAN 20 frames if tags are visible at the capture point
sudo tcpdump -eni eth0 'vlan 20'

# Check certain NIC offload features
ethtool -k eth0
```

**Not seeing tags in tcpdump does not prove frames are untagged everywhere.** On an access port, tags are normally stripped before reaching the host; NIC VLAN offloading can also move tag data into metadata rather than raw captured bytes. To verify trunks, capture at the right location—such as mirroring a trunk port or using a device that preserves tags—and cross-check switch configurations.

In Wireshark, useful display filters include:

| Goal | Display Filter |
|---|---|
| Frames with recognized 802.1Q tag | `vlan` |
| Frames containing VLAN ID 20 | `vlan.id == 20` |
| ARP in observed frames | `arp` |
| DHCPv4 (dissected under BOOTP in some Wireshark builds) | `bootp` or corresponding DHCP field by version |
| ICMPv4 | `icmp` |
| IPv6 Neighbor Discovery | `icmpv6` |

Filters **only inspect captured data already parsed by dissectors**. Stacked tags, encapsulation, or offloads require careful correlation. Record MAC, IP, VLAN ID, and timestamps together when tracing.

## 11. Diagnosing VLAN Issues by Symptom

### 11.1. Host Receives an IP from the Wrong Network

**Symptom:** Employee laptop gets IP `10.10.20.45`, gateway `10.10.20.1`, when it should be in VLAN 10 (`10.10.10.0/24`).

**Hypotheses:** Access port/port group/SSID mapped to wrong VLAN; misconfigured DHCP relay/scope, or a rogue DHCP server. **Check:** physical port, `show interfaces ... switchport`, VLAN membership, DHCP transactions and scopes; verify MAC in switch table. Reassign the port only after confirming the exact system and connected device.

### 11.2. Host Has Correct IP but Cannot Ping Gateway

**Symptom:** PC in VLAN 20 has `10.10.20.50/24`, gateway `10.10.20.1`, but cannot reach gateway.

**Hypotheses:** VLAN missing on trunk, gateway/SVI down, STP blocking, tagging/PVID mismatch, or host firewall/ICMP policy. **Check:** ARP for gateway, SVI status, MAC table, trunk allowed VLANs, native mismatch, and captures at both ends. Never conclude a missing trunk solely from a failed ping.

### 11.3. Two Hosts in Same VLAN Communicate, Cross-VLAN Fails

**Symptom:** Two devices in VLAN 10 work, yet accessing a server in VLAN 40 times out.

**Hypotheses:** Missing inter-VLAN routing, gateway down, ACL/firewall deny, missing return route, or destination service not listening. **Check:** each host's default gateway, route tables, SYN/reply packets, L3 policies, and server logs. Layer 2 connectivity within a VLAN does not prove Layer 3 paths exist.

### 11.4. A VLAN Works on One Floor but Fails on Another

**Symptom:** VLAN 30 works on switch A, yet cameras behind switch B cannot get DHCP or stream to the server.

**Hypotheses:** VLAN 30 missing from allowed list on an intermediate trunk, VLAN not created/active on one switch, native/PVID mismatch, or uplink/STP issues. **Check:** trunk path end-to-end, allowed lists, MAC forwarding, DHCP relay, and uplink state; find the **first hop** where VLAN 30 frames stop passing.

### 11.5. Guest Network Can Still Reach Employee Machines

**Symptom:** A device in VLAN 20 (GUEST) reaches an employee IP in VLAN 10 (CORP).

**Observation:** Two distinct VLANs can still be routed to each other. **Check:** correct VLAN membership, gateway location, inter-VLAN routing and permissive ACLs/firewalls, whether flows cross the firewall or route early on an L3 switch. **Inter-zone deny policies** are needed, plus host firewalls/microsegmentation if required. Separate VLANs do not block connectivity on their own.

### 11.6. Packet Capture Shows No VLAN Tag

**Symptom:** On the client, `tcpdump` shows no `802.1Q` header even though the switch reports the port is in VLAN 10.

**Explanation:** Access ports normally send untagged frames; NIC capture may be affected by VLAN offloading or tools hiding metadata. **Check:** switch port mode, mirror the trunk uplink if needed, NIC capabilities, and offload settings before assuming VLANs are missing.

### 11.7. Sudden Surge in Broadcast Traffic

**Symptom:** Hosts in VLAN 10 experience high latency, heavy broadcast on uplinks, MAC flapping, or frequent STP topology changes.

**Hypotheses:** Layer 2 loop, rogue device, broadcast storm, or overly large VLAN. **Check:** STP state/root changes, MAC tables, counters, loop detection, and per-VLAN traffic rates. Identify the loop path and offending source; do not assume every broadcast spike is an attack.

### 11.8. Quick Triage Table

| Symptom | Layer to Check First | Evidence to Look For |
|---|---|---|
| No link | 1 | NIC/switch/AP link and error counters. |
| Wrong IP/gateway received | 2 and DHCP | Access VLAN, SSID mapping, DHCP scope/relay/rogue DHCP. |
| Cannot ARP gateway | 2–3 | VLAN membership, trunks, SVI, ARP/NDP, and MAC table. |
| Only one VLAN fails across uplink | 2 | Allowed VLANs, tagging, native/PVID, and STP. |
| Same-VLAN works, cross-VLAN fails | 3–4 | Routes, gateway, ACL/firewall, return path, listener. |
| Guest reaches Corp unexpectedly | 3 and policy | Inter-VLAN routing and deny policy at the right enforcement point. |
| Pcap lacks tags | Capture point | Access/trunk mode, NIC offload, mirror, and dissector. |

## 12. Pre-Production Segmentation Verification Process

A network can be called "safely segmented" only after proving both **permitted flows** and **denied flows** match policy. Perform checks within authorized scope using test devices and approved change windows.

1. **Define policy matrix:** source VLAN/subnet, destination VLAN/subnet, port, protocol, expected outcome.
2. **Check L2:** correct port membership; trunks carry only needed VLANs; consistent native/PVID; stable STP; accurate MAC tables.
3. **Check baseline services:** DHCP, DNS, NTP, management, and needed discovery mechanisms work properly from each VLAN.
4. **Check L3/policy:** test allowed connections and prohibited connections; observe at firewall/ACL and endpoints.
5. **Check off-path traffic:** watch out for inter-VLAN routing directly on L3 switches or tunnels/overlays.
6. **Correlate logs:** firewall/IDS/IPS, switch events, DHCP/802.1X, DNS, and application logs; avoid over-inferring from `ping`.
7. **Document results:** VLAN ID, subnet, gateway, test source/destination, timestamps, rules hit, status, and exceptions.

Sample test record:

| Item | Illustrative Result |
|---|---|
| Test | Guest VLAN 20 → Server VLAN 40 TCP/443 |
| Expected | Deny because Guests have no business need to reach Server |
| Path | Guest AP → access switch → L3 firewall → Server |
| L2 | AP maps VLAN 20 properly, trunk permits VLAN 20 and VLAN 40 on appropriate legs |
| L3/policy | Firewall log records deny for Guest → Server flow |
| Verification | Client cannot establish connection; server receives no corresponding request |
| Note | Do not rely on timeout alone; verify logs/policies and capture points |

## 13. Scenario Review Questions

**Question 1.** VLAN 10 and VLAN 20 use different subnets. Why can a laptop in VLAN 10 still access a database in VLAN 20?

**Hint:** A router/L3 switch/firewall is routing between the two subnets, and policy permits or fails to restrict it. VLANs separate Layer 2 but do not block IP traffic by default.

**Question 2.** A laptop plugs into access VLAN 10. Wireshark on the laptop sees no 802.1Q tag. Is the switch misconfigured?

**Hint:** Not necessarily. Access ports typically send untagged frames to laptops, and NICs may strip tags before capture. Check port mode and capture on a trunk if needed.

**Question 3.** A client in VLAN 30 has a valid static IP but cannot ARP its gateway. Name at least three things to check.

**Hint:** Access port/SSID/VLAN membership; allowed VLANs on trunk; gateway/SVI status; STP; native VLAN/PVID; client IP/mask; interface errors.

**Question 4.** Why should allowed VLANs on a trunk be restricted?

**Hint:** Reduces unnecessary VLAN exposure over uplinks and limits the impact of misconfigurations or Layer 2 attacks. Ensure business-critical VLANs are not accidentally pruned.

**Question 5.** Guest and employee networks are assigned two SSIDs/VLANs. Guest devices can still call an internal API through the gateway. What is missing?

**Hint:** Inter-zone ACLs/firewalls placed where inter-VLAN routing actually happens; consider client isolation and application authentication. Different VLANs are not an authorization check.

**Question 6.** Enabling DHCP snooping and DAI broke connectivity for a static-IP printer. What likely happened?

**Hint:** DAI lacks a dynamic binding for the static-IP device; verify an appropriate IP–MAC validation method (such as a static entry/ARP ACL depending on platform) and carefully configured trusted ports.

## 14. Secure VLAN Design and Operations Checklist

- [ ] A mapping table exists for VLAN ID, name, subnet, gateway, owner, and trust level.
- [ ] Every access port/SSID/port group is assigned to the right VLAN; unused ports are shut down or placed in an isolated state.
- [ ] Trunks permit only required VLANs; both ends agree on tagging, native VLAN/PVID, and MTU.
- [ ] User ports cannot negotiate trunk mode unexpectedly; apply device-appropriate Layer 2 controls.
- [ ] DHCP, DNS, NTP, IPv6 NDP, and baseline services are designed per VLAN.
- [ ] Inter-VLAN routing points are clearly identified; ACLs/firewalls sit on **the actual traffic path**.
- [ ] Cross-zone flows without a business need are denied by default; only approved protocols/ports and pairs are opened.
- [ ] Wi-Fi, hypervisors, containers, and cloud overlays are reconciled with actual VLAN/segment mappings.
- [ ] Logs and metrics exist for switches, STP, DHCP, firewalls, and IDS/IPS to detect faults/attacks.
- [ ] Both permitted and prohibited flows are tested and recorded for auditability.

**Remember:** VLANs are a Layer 2 segmentation tool that organizes broadcast domains and logical network zones. **A complete security boundary** requires policies at routing points, application authentication and authorization, Layer 2 protections, monitoring, and consistent configuration governance across switches, Wi-Fi, virtual networks, and cloud.
