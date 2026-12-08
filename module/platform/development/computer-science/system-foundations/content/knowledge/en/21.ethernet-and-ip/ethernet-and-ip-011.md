# VLANs, Broadcast Domains, and Network Segmentation

In an Ethernet network, switches forward frames based on MAC addresses. When a device transmits a broadcast frame, the switch must distribute that frame to ports belonging to the same broadcast domain. If every device in a large LAN sits in a single broadcast domain, messages such as ARP and certain service-discovery traffic reach a vast number of devices, while disparate user groups share a single Layer 2 domain.

**VLANs (Virtual LANs)** allow a physical switched infrastructure to be partitioned into multiple logical LANs at the Data Link layer. Each VLAN creates its own broadcast domain. Devices in the same VLAN can exchange Layer 2 frames across switches, even when connected to different physical switches. Frames from one VLAN are not forwarded by switches to another VLAN unless a Layer 3 device performs routing.

VLANs are an essential tool for organizing and segmenting networks. However, creating VLANs establishes only Layer 2 boundaries. Controlling which devices can communicate across those boundaries still requires inter-VLAN routing, ACLs, firewalls, and appropriate security policies.

## 1. Broadcast Domains in Ethernet

A **broadcast domain** is the set of Layer 2 devices that can receive broadcast frames transmitted within that domain. In Ethernet, broadcast frames use destination MAC address **FF:FF:FF:FF:FF:FF**. Switches forward broadcast frames out eligible ports in the same Layer 2 domain, excluding the ingress port.

Traffic types commonly scoped to a broadcast domain include:

- **ARP in IPv4:** hosts send ARP Requests to find the MAC address matching an IPv4 address on the same local network. Requests are typically broadcast.
- **Initial DHCP:** a device without an IP address can send a broadcast DHCP Discover to locate a DHCP server.
- **Certain Layer 2 discovery or control protocols:** may use link-scoped broadcast or multicast.

Layer 2 switches do not by default forward Ethernet broadcasts to unrelated networks. Routers or Layer 3 devices form boundaries between IP networks and typically do not forward Layer 2 broadcasts. Certain services such as DHCP can cross this boundary via a DHCP relay, where the Layer 3 device receives requests in one network and forwards them to a DHCP server in another.

In addition to broadcasts, switches can also flood unknown-unicast frames or certain multicast frames depending on configuration. This flooding is likewise generally constrained to the corresponding VLAN. Thus, VLANs define the Layer 2 forwarding scope that switches apply to frames.

### 1.1. VLANs create separate broadcast domains

When switch ports are assigned to different VLANs, switches maintain separate forwarding state per VLAN. You can think of a switch's MAC table as keyed by both VLAN and MAC address, since the same MAC address can appear in independent Layer 2 domains.

For example, a switch has three VLANs:

| VLAN | Device group | Broadcast domain |
|---|---|---|
| VLAN 10 | Employee workstations | Isolated to VLAN 10 |
| VLAN 20 | Internal servers | Isolated to VLAN 20 |
| VLAN 30 | Guest devices | Isolated to VLAN 30 |

If a workstation in VLAN 10 sends an ARP Request, the switch floods the frame only within VLAN 10. Ports in VLAN 20 and VLAN 30 do not receive that broadcast. A device in another VLAN wishing to communicate with the workstation must send IP packets to a gateway and be routed under Layer 3 policy.

A VLAN is a logical partition. Multiple VLANs can coexist on a single physical switch, and one VLAN can span multiple switches if links between them carry that VLAN's traffic.

### 1.2. Distinguishing VLANs, subnets, and physical networks

These three concepts are related but not synonymous:

| Concept | Operating layer | Role |
|---|---|---|
| Physical network | Connectivity infrastructure | Cables, ports, switches, routers, and physical devices |
| VLAN | Layer 2 | Divides Ethernet forwarding domains into logical LANs |
| IP subnet | Layer 3 | Divides IP address space and defines routing scope |

In enterprise designs, one user VLAN is commonly mapped to one IP subnet and a corresponding Layer 3 gateway. This organization keeps administration clean, yet VLAN and subnet remain distinct concepts: a VLAN defines a Layer 2 domain, while a subnet defines IP addressing and routing scope.

For instance, two machines can sit in the same VLAN yet have misconfigured IP addresses that prevent normal IP communication. Conversely, two machines in different VLANs can use different subnets and communicate via a router or Layer 3 switch when routes and policies permit.

## 2. How VLANs Work with IEEE 802.1Q Tags

A switch must know which VLAN a frame traversing a link belongs to. On a link carrying only one VLAN, the switch can infer the VLAN from port configuration. On a link carrying multiple VLANs, frames must carry VLAN identification. The standard mechanism is VLAN tagging per **IEEE 802.1Q**.

An 802.1Q tag is 4 bytes long, inserted into the Ethernet frame after the source MAC address and before the EtherType/Length field. The tag consists of two 16-bit parts:

- **TPID (Tag Protocol Identifier):** typically **0x8100** to identify an 802.1Q tag.
- **TCI (Tag Control Information):** holds control fields and the VLAN ID.

Inside TCI are:

- **PCP (Priority Code Point), 3 bits:** represents Layer 2 priority, usable for QoS.
- **DEI (Drop Eligible Indicator), 1 bit:** indicates drop eligibility under congestion.
- **VID (VLAN Identifier), 12 bits:** identifies the VLAN the frame belongs to.

The 12-bit VID represents 4,096 values. VID 0 is reserved for priority-tagged frames and does not designate a normal VLAN; VID 4095 is reserved. Thus, the normal configurable VID range is 1 to 4094, though specific devices and platforms may reserve certain IDs for internal system use.

When a switch receives a tagged frame, it reads the VID to identify the VLAN. When a frame leaves a trunk port, the switch normally keeps the tag so the next switch classifies the VLAN properly. When a frame leaves an access port, the switch normally strips the tag so the endpoint receives a standard Ethernet frame.

### 2.1. Access ports and trunk ports

Two port modes are common in VLAN networks: access and trunk.

An **access port** typically connects PCs, printers, or endpoints participating in a single data VLAN. The switch assigns the port to a specific VLAN. Endpoints normally send and receive untagged frames; the switch classifies incoming frames into the port's VLAN and transmits outgoing frames untagged.

A **trunk port** typically connects switches to other switches, routers, access points, or virtualization hosts that need to carry traffic for multiple VLANs. On a trunk, frames are usually 802.1Q-tagged so the receiver can identify the VLAN. The list of VLANs allowed across a trunk should be configured explicitly.

| Characteristic | Access port | Trunk port |
|---|---|---|
| VLANs carried | Usually one data VLAN | Multiple VLANs |
| Frames from endpoint | Usually untagged | Usually VLAN-tagged |
| Common connected devices | PCs, printers, endpoints | Switches, routers, APs, hypervisors |
| How VLAN is determined | Port VLAN configuration | VID in tag, plus rules for untagged frames |

Some devices support a voice VLAN or multiple traffic types on a single access port. In that setup, the port classifies tagged and untagged frames per device settings. Check the device's actual capabilities rather than assuming every access port handles only one frame type.

### 2.2. Native VLAN and untagged frames on trunks

On many systems, a trunk has a designated **native VLAN** or default VLAN for untagged frames. Untagged frames entering a trunk are assigned to this VLAN; in some common configurations, frames belonging to the native VLAN are also sent untagged when leaving the trunk. Exact behavior depends on standard, platform, and configuration.

Both ends of a trunk must agree on untagged-frame handling and the native VLAN. If the two ends are configured differently, frames can be misclassified into the wrong VLAN, causing hard-to-diagnose connectivity bugs or security vulnerabilities.

In enterprise networks, it is good practice to assign an unused non-user VLAN as the native VLAN, avoid using the default VLAN for user traffic, and allow only required VLANs on the trunk. Some devices support tagging even the native VLAN; if used, configure it consistently on both ends.

### 2.3. Example of a frame crossing two switches

Suppose Host A in VLAN 10 connects to Switch 1, and Host B in VLAN 10 connects to Switch 2. The two switches are linked via a trunk allowing VLAN 10 and VLAN 20.

1. Host A sends a broadcast or unicast frame to Host B through Switch 1's access port.
2. Switch 1 classifies the frame into VLAN 10.
3. When forwarding over the trunk, Switch 1 inserts a VLAN 10 tag.
4. Switch 2 reads VID 10 and processes the frame within VLAN 10.
5. When delivering the frame to Host B out its access port, Switch 2 strips the tag before sending.

If the trunk does not allow VLAN 10, VLAN 10 traffic will not cross the link between the switches, even though both endpoint ports are properly assigned to VLAN 10.

## 3. Inter-VLAN Communication: Inter-VLAN Routing

VLANs create separate Layer 2 domains. A Layer 2 switch does not forward frames directly from VLAN 10 to VLAN 20. When two devices in different subnets need to communicate, IP packets must pass through a Layer 3 routing device.

That process is called **inter-VLAN routing**. The routing device can be a router or a Layer 3 switch.

Two common models:

- **Router-on-a-stick:** a single physical router port connects to a trunk. The router creates multiple logical subinterfaces, each bound to a VLAN and usually holding a gateway IP for that subnet.
- **Layer 3 switch with SVIs:** the switch creates a Switched Virtual Interface (SVI) for each routed VLAN. Each SVI acts as the default gateway for devices in the corresponding subnet.

~~~mermaid
flowchart TB
    A["PC A - VLAN 10"] --> S1["Layer 2 Switch"]
    B["PC B - VLAN 20"] --> S1
    S1 -->|"802.1Q Trunk"| L3["Router or Layer 3 Switch"]
    L3 --> G10["Gateway / SVI VLAN 10"]
    L3 --> G20["Gateway / SVI VLAN 20"]
    G10 <-->|"Layer 3 Routing"| G20
~~~

The diagram illustrates two VLANs connected to the same Layer 3 device. When PC A sends a packet to PC B in another subnet, PC A sends the frame to the MAC address of VLAN 10's default gateway. The Layer 3 device receives the frame, inspects the IP packet, looks up its routing table, and forwards the packet out the VLAN 20 interface if routes and policies allow. A new frame is constructed with appropriate MAC addresses for the next hop.

Inter-VLAN routing does not imply every VLAN is permitted to reach every other VLAN. ACLs or firewalls can restrict protocols, service ports, sources, and destinations. For instance, a guest VLAN might be allowed to reach the Internet while blocked from reaching internal server subnets.

### 3.1. Gateways, subnets, and DHCP

In a typical design, each user VLAN has its own IP subnet and a default gateway inside that subnet. Illustrative example:

| VLAN | Subnet | Gateway |
|---|---|---|
| VLAN 10 — Employees | 10.20.10.0/24 | 10.20.10.1 |
| VLAN 20 — Servers | 10.20.20.0/24 | 10.20.20.1 |
| VLAN 30 — Guests | 10.20.30.0/24 | 10.20.30.1 |

When a client lacks an IP address, DHCP Discover is broadcast within the client's VLAN. If the DHCP server sits in a different VLAN, the router or Layer 3 switch can use a DHCP relay to forward requests to the server. Relays allow DHCP to operate across broadcast boundaries without stretching one huge Layer 2 domain across the entire network.

In IPv6, Neighbor Discovery uses link-scoped multicast instead of ARP broadcasts. VLANs still establish Layer 2 boundaries; link-local multicast messages are not forwarded across routers like ordinary routed IP traffic.

## 4. Network Segmentation with VLANs

**Network segmentation** divides a network into zones with distinct connectivity scopes and policies. VLANs are a Layer 2 segmentation tool. An organization can group devices by role, function, trust level, or service type.

Example:

| Segment | Purpose | Typical access policy |
|---|---|---|
| Internal users | Employee computers | Access work services per authorization |
| Servers | Applications and databases | Accept connections only from required groups |
| IP Voice | Phones and voice systems | Prioritize voice traffic, restrict admin access |
| Guest | Visitor or BYOD devices | Internet access only, restricted from internal network |
| Management | Admin interfaces of switches, routers, and servers | Allowed only from authorized admin hosts or groups |

### 4.1. Benefits

- **Limiting broadcasts:** broadcasts in one VLAN do not spread to other VLANs, keeping broadcast scopes contained.
- **Functional organization:** role-based device groups can be maintained even across different physical locations.
- **Supporting security policy:** VLAN boundaries provide clear enforcement points for ACLs, firewalls, and inter-zone access control.
- **Service management:** distinct QoS or operational rules can be applied to voice, servers, guests, and management devices.
- **Fault and change isolation:** certain Layer 2 faults or changes can be contained within their VLAN.

### 4.2. Security limitations of VLANs

VLANs by themselves do not encrypt frames or authenticate user identities. Devices in the same VLAN can still communicate at Layer 2 according to switch policy. If a device is compromised, an attacker can attempt to contact other devices in the same domain or exploit misconfigurations at VLAN boundaries.

VLANs also do not replace firewalls or access control. For segmentation to provide real security, combine:

- ACLs or firewalls to restrict communication flows between VLANs.
- Network access control to verify which devices or users may connect.
- Switch port security, admin authentication, and firmware updates.
- Traffic monitoring, logging, and alerting on anomalous behavior.
- Separating management networks from user networks and restricting sources allowed to reach management interfaces.

Insecure trunk setups can expose paths for VLAN hopping, where a device crafts frames to inject traffic into an unauthorized VLAN. Common causes include automatic trunk negotiation, inconsistent native VLANs, or allowing unnecessary VLANs on trunks. Mitigate risks by statically configuring access/trunk ports, disabling unnecessary trunk negotiation, pruning trunk VLAN lists, using a non-user native VLAN, and keeping both ends synchronized.

VLAN segmentation should be treated as one layer in defense in depth. High-isolation environments may require firewalls, VRFs, physically separate networks, or deeper segmentation mechanisms.

## 5. Disciplined VLAN Design

Good VLAN design starts from communication requirements and policies, then selects VLAN IDs and port configs. Creating too many VLANs without clear goals increases operational complexity.

A design workflow might include:

1. **Identify device groups and trust levels.** Classify users, servers, guests, IoT devices, voice, and management systems.
2. **Map required communication flows.** Determine which groups need which services, which protocols/ports must open, and which flows must be blocked.
3. **Define Layer 2 boundaries.** Decide which devices share a VLAN, which VLANs span switches, and where routing occurs.
4. **Plan IP addressing.** Typically assign one subnet per user VLAN, choosing gateways, DHCP scopes, DNS, and needed static addresses.
5. **Define allowed VLAN lists on trunks.** Include only VLANs that actually need to traverse each link.
6. **Configure Layer 3 policies.** Apply ACLs or firewalls following least-privilege rules.
7. **Test and monitor.** Verify broadcasts are contained, devices get proper IPs, gateways work, and forbidden flows are actually blocked.

Helpful operational practices:

- Use clear, consistent VLAN names across switches.
- Maintain documentation mapping VLAN IDs, subnets, gateways, DHCP scopes, and purposes.
- Avoid using the default VLAN for user traffic when the platform permits dedicated VLANs.
- Restrict VLANs on trunks instead of permitting all VLANs across every link.
- Shut down or isolate unused ports according to operational procedures.
- Protect management VLANs so ordinary users cannot access device management interfaces.
- Audit consistency of native VLANs, trunk allowed lists, and spanning tree settings.

### 5.1. Example design for an office

An office has employee workstations, application servers, IP phones, and a guest network. It can be partitioned as follows:

| VLAN ID | Name | Example subnet | Gateway | Purpose |
|---:|---|---|---|---|
| 10 | USERS | 10.20.10.0/24 | 10.20.10.1 | Employee workstations |
| 20 | SERVERS | 10.20.20.0/24 | 10.20.20.1 | Application servers |
| 30 | VOICE | 10.20.30.0/24 | 10.20.30.1 | IP phones |
| 40 | GUEST | 10.20.40.0/24 | 10.20.40.1 | Guest devices |
| 99 | MGMT | 10.20.99.0/24 | 10.20.99.1 | Infrastructure management |
| 998 | PARKING | No user subnet | No user gateway | Isolates unused ports |
| 999 | NATIVE | No user subnet | No user gateway | Native VLAN on trunks per policy |

This is an illustrative layout. VLAN 998 and VLAN 999 do not automatically become secure simply by having high IDs; ensure unused ports are shut down or properly isolated, user ports are never placed in the native VLAN, and native VLANs match on both ends.

Communication policy might be set as:

- USERS may access required application services in SERVERS.
- GUEST may reach only the Internet and minimal infrastructure services such as DHCP and DNS per design.
- VOICE may communicate with the PBX/call system and voice services.
- MGMT permits only authenticated admin hosts to access network equipment.
- SERVERS expose services only to approved sources.

VLANs create Layer 2 zones. ACLs or firewalls on Layer 3 devices enforce the communication rules between zones.

## 6. Tracing Frame and Packet Paths

Clearly distinguishing Layer 2 frames from Layer 3 IP packets explains why two devices in the same VLAN communicate directly while two devices in different VLANs go through a gateway.

### 6.1. Two devices in the same VLAN

Suppose PC A and PC B are both in VLAN 10 and the same IP subnet:

1. PC A checks the destination IP and determines PC B lies in the local subnet.
2. Without PC B's MAC cached, PC A broadcasts an ARP Request in VLAN 10.
3. The switch floods the ARP Request to ports in VLAN 10 and trunks carrying VLAN 10.
4. PC B receives the request and replies with an ARP Reply.
5. PC A sends a unicast frame to PC B's MAC. The switch forwards the frame using VLAN 10's MAC table.

The IP packet does not need to pass through a router because both devices are in the same IP network and can exchange traffic directly at Layer 2.

### 6.2. Two devices in different VLANs

Suppose PC A is in VLAN 10, PC B is in VLAN 20, and the two VLANs use different subnets:

1. PC A compares the destination IP with its subnet mask and recognizes PC B is on another network.
2. PC A resolves the MAC of VLAN 10's default gateway via ARP.
3. PC A sends a frame to the gateway's MAC; source and destination IPs inside the IP packet remain PC A and PC B.
4. The router or Layer 3 switch receives the frame, processes the IP packet, and checks its routing table.
5. If permitted, the Layer 3 device forwards the packet out VLAN 20, encapsulating it in a new Ethernet frame suitable for the next hop.
6. The VLAN 20 switch delivers the frame to PC B.

MAC addresses change at each routed Ethernet hop, while source and destination IP addresses generally remain unchanged if no NAT is present. ACLs or firewalls can drop packets at the Layer 3 device before they reach the destination VLAN.

## 7. Troubleshooting VLANs and Segmentation Issues

When a device cannot communicate, check systematically from port settings, VLANs, and trunks up to routing and policies.

| Symptom | Possible cause | What to check |
|---|---|---|
| Two devices in same group cannot see each other | Access port in wrong VLAN, VLAN not created, or MAC table learned wrong | Check port VLAN, link status, and per-VLAN MAC table |
| Devices on different switches cannot communicate despite same VLAN | VLAN missing from trunk allowed list or trunk down | Check trunk status, allowed VLAN list, and config on both ends |
| Some frames misclassified | Mismatched native VLAN/PVID or unexpected untagged frame handling | Check native VLAN config and untagged frame rules |
| Same-VLAN works, inter-VLAN fails | Missing gateway, SVI/subinterface down, missing route, or ACL blocking | Check IP, default gateway, Layer 3 interfaces, routing table, and ACLs |
| Hosts fail to get DHCP address | Wrong DHCP scope, missing relay for VLAN, or trunk missing VLAN | Check DHCP server, relay, VLAN, and broadcast/relay path |
| Network has abnormal broadcasts or packet loss | Layer 2 loop, broadcast storm, or misconfigured spanning tree | Check STP, port states, broadcast counters, and switch logs |

A practical verification sequence:

1. Verify cabling, link state, and port speed/duplex.
2. Confirm the endpoint receives the intended VLAN and IP/subnet.
3. Check that the default gateway is active and the device can ARP the gateway.
4. Check that trunks between switches carry the required VLAN and match on both ends.
5. Check SVIs or subinterfaces, routing tables, and ACLs/firewalls if traffic crosses VLANs.
6. Check DHCP relay, DNS, and dependent services once basic IP connectivity works.
7. Review logs, MAC tables, ARP tables, broadcast stats, and spanning tree state for Layer 2 root causes.

Inspection commands vary by OS and vendor. Collected data normally includes VLAN lists, switchport modes, trunk status and allowed VLANs, per-VLAN MAC tables, SVI states, routing tables, ARP/neighbor tables, and spanning tree status.

## Conclusion

Broadcast domains define the scope within which broadcast frames are forwarded in a Layer 2 network. VLANs partition an Ethernet infrastructure into multiple logical broadcast domains, allowing devices to be grouped by function and limiting Layer 2 traffic scope. IEEE 802.1Q tags identify VLANs across multi-VLAN trunks, while access ports usually connect endpoints to a single VLAN.

VLANs communicate with each other via Layer 3 routing. This is the right boundary to enforce ACLs, firewalls, and traffic control policies. VLANs organize and segment networks, though they do not provide encryption or absolute security on their own. Strong network design combines VLANs, subnets, gateways, trunk VLAN lists, access control, and operational monitoring.

When analyzing a network, trace frames within their VLAN, identify broadcast boundaries, verify 802.1Q tags on trunks, and locate where IP packets are routed between VLANs. This layered perspective clearly explains why traffic is forwarded, restricted, or blocked across Ethernet and IP systems.
