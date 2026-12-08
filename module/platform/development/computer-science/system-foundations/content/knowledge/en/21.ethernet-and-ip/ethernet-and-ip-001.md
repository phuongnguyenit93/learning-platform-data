# Ethernet Frames, MAC Addresses, and Local Network Forwarding

When a computer sends data to another computer on the same local area network (LAN), the IP data is encapsulated in an **Ethernet frame**. The network interface card transmits the frame onto the medium; the switch reads the MAC address to forward the frame to the appropriate port. This mechanism operates underneath familiar actions such as opening a web page, transferring a file, or calling an API.

This lesson belongs to the **Ethernet and IP** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. Knowledge of Ethernet bridges data representation, device controllers, operating systems, and computer networking: the NIC processes frames, the driver manages transmit/receive queues, and the operating system and IP protocol decide where the data needs to go. In distributed systems, understanding the boundary between MAC addresses, IP addresses, and forwarding across switches and routers helps diagnose connectivity issues, analyze latency, and design reliable networks.

After this lesson, you will be able to:

- Describe the basic structure of an Ethernet frame and the role of each field.
- Read MAC addresses and distinguish between unicast, multicast, and broadcast.
- Explain how a switch learns a MAC table and forwards or floods frames within a VLAN.
- Describe the role of ARP in IPv4 and Neighbor Discovery in IPv6.
- Distinguish link-layer forwarding from IP routing, and explain how VLANs limit broadcast domains.
- Use observational tools on Linux to inspect interfaces, neighbors, and forwarding tables.

## 1. Ethernet in a Local Area Network

**Ethernet** is a family of wired LAN technologies standardized primarily in IEEE 802.3. Ethernet specifies how devices construct and receive frames, how link-layer addresses are identified, and many physical-layer characteristics such as speed, signaling, and transmission media. This lesson focuses on the **Ethernet frame**, **MAC addresses**, and how bridges/switches forward frames.

In the commonly used layered model:

- **Data Link layer (Layer 2):** Ethernet encapsulates data into frames and uses MAC addresses for delivery within a link or LAN domain.
- **Network layer (Layer 3):** IP provides logical addressing and routes packets across different networks.
- **Physical layer (Layer 1):** transmits bits over copper cable, fiber-optic cable, or the corresponding physical medium.

A **NIC** (*network interface controller/card*) is a machine's network interface. The NIC has a MAC address configured or assigned to the interface, receives frames from the medium, and passes data to the system. An **Ethernet switch** is a multi-port bridge: it reads source/destination MAC addresses and forwards frames at Layer 2. A **router** processes IP packets at Layer 3 to forward between networks.

```text
Application
   |
TCP / UDP
   |
IP packet                       Layer 3
   |
Ethernet frame                  Layer 2
   |
NIC  ---- cable / medium ------ Switch
                                  |
                            Other host's NIC
```

The diagram illustrates two hosts on the same LAN. On a real path, a switch may connect to other switches, access points, or routers; each Ethernet link carries its corresponding frames. An ordinary Ethernet frame is meaningful only on the link/Layer 2 domain where it is forwarded. A router decapsulates the incoming frame and builds a new link-layer frame for the next hop.

### 1.1. Frames, packets, and segments are units at different layers

The terminology depends on the protocol layer:

| Layer | Common data unit | Example |
| --- | --- | --- |
| Application | Message / application data | HTTP request |
| Transport | TCP segment or UDP datagram | TCP/UDP data |
| Network | IP packet / IP datagram | IPv4 or IPv6 packet |
| Link | Ethernet frame | Frame carrying IP or ARP |
| Physical | Bit / signal | Encoded bits on the wire |

An Ethernet frame can carry an IPv4 packet, IPv6 packet, ARP message, or another protocol. **Not every Ethernet frame contains IP**: ARP is a common example of link-layer data carried directly in an Ethernet frame.

## 2. Ethernet Frame Structure

Ethernet II is the prevailing frame format in modern IP networks. Without a VLAN tag, the basic Ethernet II header is **14 bytes** long: a 6-byte destination MAC address, a 6-byte source MAC address, and a 2-byte EtherType field. Following that are the payload and FCS.

```text
On the wire:

Preamble 7 B | SFD 1 B | Destination 6 B | Source 6 B
            | EtherType 2 B | Payload + padding | FCS 4 B

Ethernet frame size portion counted:
Destination ... FCS
```

The Preamble and SFD help the receiver synchronize and detect the start of the frame. They precede the portion commonly counted as the Ethernet frame size in Ethernet documentation. The **interpacket gap** (spacing between two transmissions) is equivalent to 96 bit times per Ethernet specification and is also not a payload field of the frame.

### 2.1. Important fields

| Field | Basic size | Meaning |
| --- | ---: | --- |
| Preamble | 7 B | Synchronization sequence preceding the frame |
| Start Frame Delimiter (SFD) | 1 B | Marks the start of the frame |
| Destination MAC | 6 B | Link-layer destination interface |
| Source MAC | 6 B | Link-layer source interface |
| EtherType / Length | 2 B | Identifies payload protocol or length depending on format |
| Payload + padding | Typically 46–1,500 B in standard Ethernet with common MTU | Upper-layer data and padding bytes if needed |
| Frame Check Sequence (FCS) | 4 B | CRC-32 to detect frame transmission errors |

The Preamble and SFD are listed to describe what appears on the wire; when referring to the "Ethernet frame size" normally, the count starts at Destination MAC and ends at FCS.

### 2.2. Minimum and maximum sizes

For standard Ethernet, excluding the preamble/SFD and interpacket gap:

- **Minimum frame:** 64 bytes, consisting of a 14-byte header, at least 46 bytes of payload/padding, and a 4-byte FCS.
- **Common maximum frame:** 1,518 bytes, consisting of a 14-byte header, at most 1,500 bytes of payload, and a 4-byte FCS.

If the actual payload is shorter than 46 bytes, the NIC adds **padding** to reach the minimum size. The switch/receiver does not treat padding as application data; the actual payload length is determined by the encapsulated protocol.

The value 1,500 bytes is typically associated with the **default Ethernet MTU** (Maximum Transmission Unit — the maximum link-layer payload size accepted by an interface under common configuration). Networks can support larger **jumbo frames** if devices along the path are configured compatibly. Do not assume every switch, NIC, and link supports the same large MTU.

With an 802.1Q VLAN tag, the common frame grows by 4 bytes, typically up to 1,522 bytes when counting the FCS. Preamble/SFD and interpacket gap are still not included in those frame numbers.

### 2.3. EtherType: which protocol is in the payload?

In Ethernet II, the EtherType field indicates the type of protocol carried in the payload. Some common values:

| EtherType | Protocol |
| --- | --- |
| `0x0800` | IPv4 |
| `0x0806` | ARP |
| `0x86DD` | IPv6 |
| `0x8100` | IEEE 802.1Q VLAN tag (common TPID) |

IEEE 802.3 Ethernet also interprets this 2-byte field as **Length** in certain formats; the data may be further classified using LLC/SNAP. Ethernet II using EtherType is the common form when carrying IP. In practice, field values and formats must be read according to the specific standard or frame type.

### 2.4. FCS and error detection

The FCS contains a **CRC-32** result computed over the specified portion of the frame. The receiver recomputes and compares it to detect bit errors that occurred during transmission. If the FCS is invalid, the frame is typically dropped at the link layer.

CRC detects random transmission errors very effectively, but it is **not an authentication code or a security mechanism**. It does not prove the frame came from a trusted device and does not prevent an attacker from intentionally modifying content and recomputing the CRC. Some NICs verify and strip the FCS in hardware; as a result, packets captured with tools on a host may not display the four FCS bytes.

## 3. MAC Addresses

A **MAC address** (*Media Access Control address*) is a link-layer address used to identify an interface on an Ethernet network. A standard Ethernet address is **48 bits (6 bytes)** long and is commonly written as six pairs of hexadecimal digits, for example:

`02:1A:2B:3C:4D:5E`

Each pair represents one byte. The example address has first byte `02`; by bit convention, this is a locally administered unicast address.

### 3.1. Structure and significant bits

A 48-bit MAC address is often described in two parts:

- **OUI / organization identifier portion:** a portion of the address assigned under global address management mechanisms; modern allocation schemes may use different block sizes.
- **Remaining portion:** assigned by the organization to create a unique interface address within the allocated block.

The two least significant bits of the **first octet** have special meaning:

| Bit | Name | Value 0 | Value 1 |
| --- | --- | --- | --- |
| Bit 0 (LSB) | I/G — Individual/Group | Individual address (unicast) | Group address (multicast) |
| Bit 1 | U/L — Universal/Local | Universally administered | Locally administered |

Examples:

- `00:11:22:33:44:55`: first octet `00`, I/G = 0 and U/L = 0, universally administered unicast.
- `02:11:22:33:44:55`: first octet `02`, I/G = 0 and U/L = 1, locally administered unicast.
- `01:00:5E:00:00:01`: first octet `01`, I/G = 1, a group address used in mapping IPv4 multicast onto Ethernet.
- `FF:FF:FF:FF:FF:FF`: Ethernet broadcast address.

Do not infer the manufacturer or device identity solely from a MAC string. Addresses can be configured manually, changed in software, or randomized (for instance, for privacy when Wi-Fi devices connect to networks). The U/L bit indicates how the address is administered, not its level of trustworthiness.

### 3.2. Unicast, multicast, and broadcast

**Unicast** sends a frame to a single individual destination MAC address. **Multicast** sends to a group of interested interfaces. **Broadcast** sends to all interfaces within the corresponding Ethernet/VLAN broadcast domain.

| Type | Address example | Scope/meaning |
| --- | --- | --- |
| Unicast | `02:1A:2B:3C:4D:5E` | One destination interface |
| Multicast | `01:00:5E:...` | Group of interfaces; IPv4 multicast mapping within a range |
| Broadcast | `FF:FF:FF:FF:FF:FF` | All interfaces in the Layer 2 domain receiving broadcast |

Switches typically forward multicast based on multicast snooping or configuration; without appropriate group information, some types of multicast may be flooded within the VLAN. Broadcast is flooded to eligible ports in the same VLAN, excluding the ingress port.

### 3.3. MAC addresses have hop-by-hop scope

MAC addresses serve frame delivery within the current Layer 2 network. When an IP packet passes through a router, the router receives the frame on the ingress link, processes the IP packet, and encapsulates it in a new frame for the egress link. Therefore, **source and destination MAC addresses typically change at every routed Ethernet hop**, while the packet's source/destination IP addresses can remain unchanged end-to-end (aside from mechanisms such as NAT or proxies).

A MAC address is not an IP address and does not replace routing. It answers "which interface receives the frame on this link?", whereas IP answers "which network holds the logical destination?".

## 4. How Switches Learn MAC Addresses and Forward Frames

An Ethernet switch operates like a **multi-port bridge**. It maintains a forwarding table, commonly called a **MAC address table**, **forwarding database (FDB)**, or CAM table. Each entry typically associates a MAC address with its corresponding port and VLAN.

### 4.1. Address learning process (MAC learning)

When a frame enters a switch port:

1. The switch reads the **source MAC address** and VLAN of the frame.
2. The switch records that this source address is reachable via the ingress port in that VLAN.
3. If the address already exists on another port, the switch updates it or applies MAC move/flapping protection mechanisms.
4. The switch looks up the **destination MAC** in the VLAN's forwarding table.
5. Depending on the result, the switch forwards, floods, or filters the frame.

Key point: the switch learns from the **source MAC** of received frames, without waiting for the destination host to send data first. Dynamic entries typically expire after an inactivity period (*aging time*) so the table reflects the current topology.

### 4.2. Basic forwarding rules

| Destination MAC lookup result | Typical behavior |
| --- | --- |
| Known, on a port different from ingress | Forward frame out the learned port, in the corresponding VLAN |
| Known, on the same ingress port | Filter frame, do not send back out the same port |
| Unknown (unknown unicast) | Flood out other eligible ports in the same VLAN |
| Broadcast | Flood out other eligible ports in the same VLAN |
| Multicast | Based on group state/configuration; may flood if no filtering info exists |

Flooding does not mean the switch transmits the frame out every physical port on the entire device. VLAN membership, port state, security policies, and filtering mechanisms determine the set of eligible ports. The ingress port typically does not receive a copy of the frame that just entered it.

### 4.3. MAC table example

Suppose a switch has four ports in VLAN 10:

| VLAN | MAC address | Port |
| ---: | --- | --- |
| 10 | `02:00:00:00:00:0A` | Gi1/0/1 |
| 10 | `02:00:00:00:00:0B` | Gi1/0/2 |
| 10 | `02:00:00:00:00:0C` | Gi1/0/3 |

Host A on port 1 sends a unicast frame to Host B on port 2. The switch learns Host A's source MAC on port 1, looks up Host B's destination MAC, and sends the frame out port 2. Host C on port 3 does not need to receive a copy of this frame.

If the switch does not yet know Host B's destination MAC, it floods the frame in VLAN 10 out other eligible VLAN 10 ports (e.g., ports 2 and 3), excluding the ingress port. When B replies, the switch learns B's source MAC on port 2; subsequent frames to B can be forwarded directly.

```mermaid
flowchart LR
    A["Host A<br/>MAC A"] -->|Frame destined for B| S["Switch<br/>FDB: A → port 1<br/>B → port 2"]
    S -->|Forward only out port 2| B["Host B<br/>MAC B"]
    S -.->|Do not send copy of known unicast| C["Host C<br/>MAC C"]
```

The diagram assumes the switch has already learned MAC B. For unknown unicast, the switch floods out other eligible ports in the VLAN.

### 4.4. Why is Layer 2 loop prevention necessary?

If switches are connected in a loop without control mechanisms, broadcast and unknown unicast frames can circulate, replicate continuously, and cause the MAC table to oscillate between ports. A basic Ethernet frame has no TTL like an IP packet to decrement its hop count. The consequences can be a **broadcast storm**, MAC table instability, and network congestion.

Bridged networks typically use **Spanning Tree Protocol (STP)** or variants such as RSTP to detect topology and block certain redundant paths from forwarding, keeping the Layer 2 topology loop-free. Link aggregation and fabric architectures have their own mechanisms; configuration must match the devices and network design.

## 5. ARP and Neighbor Discovery: Finding the MAC for the Next-Hop IP

Applications usually know the destination IP address, but Ethernet needs a destination MAC to send the frame. The system must find the link-layer address corresponding to the **next hop**.

### 5.1. ARP in IPv4

**Address Resolution Protocol (ARP)** maps an IPv4 address to a MAC address on the local link. If Host A wants to send IPv4 traffic to Host B in the same subnet without an existing mapping, A typically:

1. Checks the neighbor/ARP cache to see if B's MAC is already known.
2. If unknown, sends an ARP Request as an Ethernet broadcast to `FF:FF:FF:FF:FF:FF`, asking "who has this IPv4 address?".
3. The host owning the queried IPv4 address sends an ARP Reply, usually unicast to A's MAC, providing its MAC address.
4. A stores the mapping in the cache for a period of time and sends unicast Ethernet frames to B's MAC.

```mermaid
sequenceDiagram
    participant A as Host A
    participant S as Switch
    participant B as Host B
    A->>S: Ethernet broadcast: ARP Request (Who has IP B?)
    S->>B: Flood in VLAN
    B-->>S: ARP Reply: IP B is at MAC B
    S-->>A: Unicast frame to MAC A
    A->>S: IP frame: Dest MAC B
    S->>B: Forward via MAC table
```

ARP works only within the appropriate link domain. Routers do not forward ARP broadcasts like ordinary IP packets. If B is on a different network, A needs to find the MAC of the **default gateway**, not query the MAC of the remote host B.

### 5.2. Same subnet vs. different subnet

Suppose:

| Device | IPv4 | MAC |
| --- | --- | --- |
| Host A | `192.168.10.10/24` | `02:00:00:00:00:0A` |
| Host B | `192.168.10.20/24` | `02:00:00:00:00:0B` |
| Gateway | `192.168.10.1/24` | `02:00:00:00:00:01` |

**A sends to B in the same subnet:** A determines that IP B is in the local subnet, finds B's MAC via ARP, and sends a frame with source MAC A and destination MAC B. The payload is an IP packet with source address `192.168.10.10` and destination `192.168.10.20`.

**A sends to a host on another network**, for example `203.0.113.25`: A compares subnets and determines the destination is not directly on the link. A checks the route to select gateway `192.168.10.1`, finds the gateway's MAC via ARP, and sends a frame whose destination MAC is the gateway's MAC. The encapsulated IP packet still carries destination address `203.0.113.25`.

```text
IP destination on same LAN:
  Ethernet: MAC A  → MAC B
  IP:       IP A   → IP B

IP destination on remote network:
  Ethernet: MAC A  → MAC Gateway
  IP:       IP A   → Remote IP
```

This is a core distinction: **the destination MAC address is the next hop on the current link**, while the destination IP address is typically the final host the application wants to communicate with.

### 5.3. IPv6 uses Neighbor Discovery, not ARP

IPv6 does not use ARP. **Neighbor Discovery Protocol (NDP)** is part of ICMPv6 and uses Neighbor Solicitation and Neighbor Advertisement to discover a neighbor's link-layer address, verify reachability, and support functions such as Router Advertisement.

Neighbor Solicitation typically uses the corresponding IPv6 solicited-node multicast address mapped to an Ethernet multicast address, rather than broadcasting an Ethernet frame to every device. NDP has more functions than IPv4-to-MAC mapping; it should not be dismissed merely as "IPv6's ARP" while overlooking its other roles.

### 5.4. Neighbor table and cache expiration

The operating system keeps IP–MAC mappings in a **neighbor cache**. Entries can transition through states such as reachable, stale, delay, probe, or failed depending on the network stack and operating system. When an entry expires or needs verification, the system can send a re-resolution request.

ARP/ND avoids sending broadcasts/solicitations for every packet. However, stale cache entries, misconfiguration, or a device changing its MAC can cause traffic to be misdirected until the neighbor entry is updated.

## 6. VLANs: Partitioning Layer 2 Domains

A **Virtual LAN (VLAN)** allows a physical switch infrastructure to be divided into multiple logical Layer 2 domains. Devices in different VLANs typically do not receive each other's broadcasts and cannot exchange Layer 2 frames directly without a Layer 3 routing mechanism or an explicitly configured bridge.

Example:

| VLAN | Purpose | Example subnet |
| ---: | --- | --- |
| 10 | Employees | `192.168.10.0/24` |
| 20 | Servers | `192.168.20.0/24` |
| 30 | Guests | `192.168.30.0/24` |

VLANs can traverse the same physical switch while maintaining separate forwarding tables and logical broadcast domains. For VLAN 10 to communicate with VLAN 20, a **router or Layer 3 switch** is typically needed to route between subnets; firewall/ACL policies can restrict permitted flows.

### 6.1. Access ports and trunk ports

- **Access port:** typically configured to belong to a single VLAN; frames to/from the endpoint are usually sent/received without an 802.1Q tag on this port.
- **Trunk port:** carries traffic for multiple VLANs between switches, switches and routers, or switches and hosts; frames usually carry an 802.1Q VLAN tag to identify the VLAN.

This is the common usage; some platforms have native VLAN settings or proprietary trunk protocols. Do not assume every trunk carries every VLAN: the allowed VLAN list, native VLAN, and tagging policy depend on configuration.

### 6.2. The 802.1Q tag

The IEEE 802.1Q tag is **4 bytes** long, inserted after the source MAC and before the original EtherType field:

```text
Destination MAC | Source MAC | 802.1Q tag | EtherType | Payload | FCS
     6 B        |    6 B     |    4 B     |   2 B     |   ...   | 4 B
```

The tag consists of TPID (commonly `0x8100`) and TCI (Tag Control Information). TCI contains the following fields:

| Component | Bits | Meaning |
| --- | ---: | --- |
| PCP | 3 | Priority Code Point, supports service priority classification |
| DEI | 1 | Drop Eligible Indicator, indicates drop eligibility during congestion |
| VID | 12 | VLAN Identifier |

VLAN IDs 1–4094 are normal assignable VLAN values; VID 0 is used for priority-tagged frames, and 4095 is reserved. Configuration rules and handling of VLAN 1 depend on the platform; do not assume VLAN 1 is always the native VLAN or always safe.

VLANs help divide broadcast domains and organize networks, but they **do not replace a firewall or authentication by themselves**. Misconfigured trunk/access ports, inconsistent native VLANs, or allowing unnecessary VLANs can create unintended access paths.

## 7. Hubs, Switches, and Collision Domains

An **Ethernet hub** is a physical-layer device: signals received on one port are repeated to all other ports, and hosts share the transmission medium. A **switch** is a Layer 2 bridge: it receives frames, learns MAC addresses, and forwards based on a table.

| Characteristic | Hub | Switch |
| --- | --- | --- |
| Primary operating layer | Layer 1 | Layer 2 (Layer 3 switches also perform routing) |
| Forwarding decision | Repeats signal | Based on MAC/VLAN and forwarding table |
| Collision domain | Ports share the same medium | Each point-to-point Ethernet port is its own collision domain in traditional Ethernet models |
| Full duplex | No | Standard on modern links |
| Performance and traffic isolation | Does not filter frames by MAC | Sends known unicast only to destination port; broadcast/flood scoped to VLAN |

**CSMA/CD** (Carrier Sense Multiple Access with Collision Detection) is the medium-access and collision-detection mechanism for half-duplex shared-medium Ethernet. Modern full-duplex switched Ethernet does not use CSMA/CD for normal data transmission because both ends have separate transmit/receive paths. If a modern link is forced into a mismatched duplex mode, misconfiguration can cause poor performance and transmission errors.

## 8. Tracing a Frame in a LAN

Suppose Host A and Host B are in VLAN 10 and the same IPv4 subnet. A does not yet know B's MAC. A typical sequence:

1. A determines IP B belongs to the directly connected subnet, checks the neighbor cache, and finds no mapping.
2. A creates an ARP Request in an Ethernet broadcast. The switch receives the frame, learns A's source MAC on the ingress port, and floods the broadcast in VLAN 10.
3. B receives the ARP Request and sends a unicast ARP Reply. The switch learns B's source MAC and forwards the reply to A if A's port is known.
4. A caches the mapping IP B → MAC B, creates the IP packet, and encapsulates it in an Ethernet frame with destination MAC B.
5. The switch looks up the MAC table and forwards the frame to B's port. B's NIC receives the frame, checks the FCS, and passes the payload up to the IP stack.
6. IP on B processes the packet and hands the data to TCP/UDP or the appropriate protocol.

```mermaid
sequenceDiagram
    participant A as Host A / NIC A
    participant S as Switch VLAN 10
    participant B as Host B / NIC B
    A->>S: ARP Request, Dest MAC FF:FF:FF:FF:FF:FF
    Note over S: Learn MAC A on port A
    S->>B: Flood broadcast in VLAN 10
    B-->>S: Unicast ARP Reply to MAC A
    Note over S: Learn MAC B on port B
    S-->>A: Forward reply to port A
    A->>S: Ethernet unicast: MAC A → MAC B
    S->>B: Forward via MAC table
```

If A sends to an IP outside the subnet, the ARP step resolves the gateway's MAC. After receiving the frame, the router checks its routing table, decrements TTL/Hop Limit according to the IP protocol, updates necessary fields, and encapsulates the IP packet into a frame for the next link.

## 9. Observing Ethernet on Linux

The following commands illustrate how to **observe network state** on Linux. Interface names and permissions vary by machine; some commands require additional tool packages or administrative privileges.

```bash
# View MAC addresses, state, and MTU of interfaces
ip link show

# View IP addresses and interface state
ip addr show

# View neighbor cache (IPv4/IPv6)
ip neigh show

# View bridge forwarding table / FDB on a Linux machine with a bridge
bridge fdb show

# Capture packets and display Ethernet headers
sudo tcpdump -i eth0 -e -nn
```

Explanation:

- `ip link show` typically displays the MAC (`link/ether`), MTU, and link state.
- `ip neigh show` displays IP–MAC neighbor mappings along with cache state on the host.
- `bridge fdb show` displays the forwarding database of a Linux bridge; it does not directly query every physical switch on the network.
- `tcpdump -e` requests displaying the link-layer header when supported by the interface/capture. Replace `eth0` with the actual interface name.

Captures on the sending/receiving host may not match every bit on the wire due to NIC and kernel offloading (e.g., checksum, segmentation, or VLAN offload). Some cards do not pass the FCS to the operating system. For exact on-the-wire analysis, port mirroring/SPAN or a network TAP with an appropriate capture tool may be required.

## 10. Common Issues and Reasoning

| Symptom | Possible cause | Layer-by-layer checks |
| --- | --- | --- |
| Hosts in same subnet cannot communicate | Wrong VLAN, wrong subnet/mask, ARP unanswered, port down | Check link/MTU, IP route, `ip neigh`, VLAN, and MAC table |
| Host receives ARP but not unicast data | Stale/wrong MAC table, MAC move, blocked port, or faulty NIC | Inspect FDB, port state, switch logs, and captures at both ends |
| Sudden spike in broadcast traffic | Layer 2 loop, broadcast storm, malfunctioning device | Check STP, topology, broadcast counters, and VLAN |
| Some frames lost under heavy load | Duplex/negotiation mismatch, physical errors, buffer/queue drops, MTU mismatch | Check error/drop counters, link speed, MTU, and driver/NIC |
| Communication works within VLAN, fails across VLANs | Missing routing, wrong route/gateway, ACL/firewall blocking | Check gateway, routing table, and Layer 3/4 policies |
| Gateway MAC changes unexpectedly | HA gateway, config change, or ARP spoofing | Cross-check gateway design, neighbor table, and security logs |

### 10.1. ARP spoofing and trust limits of MAC addresses

In IPv4, ARP lacks strong built-in origin authentication by default. A malicious device in the same Layer 2 domain can send forged ARP Replies, causing other hosts to cache a mapping from the gateway IP to the attacker's MAC. This is the basis for certain types of **ARP spoofing/poisoning** and man-in-the-middle attacks.

Defenses depending on the environment may include:

- DHCP snooping combined with Dynamic ARP Inspection on supporting switches, with properly configured trust/untrust ports.
- VLAN segmentation and restricting permitted connected devices.
- Access port security and identity control using 802.1X where appropriate.
- Encryption and authentication at higher layers (TLS, SSH, IPsec as needed); never treat MAC as a user authentication mechanism.

IPv6 NDP also carries spoofing risks for neighbor/router advertisement messages; mechanisms like RA Guard and SEND have specific applicability and deployment requirements. No single setting replaces proper trust-boundary design and network monitoring.

### 10.2. MTU mismatch

MTU specifies the maximum link-layer payload size an interface accepts as configured. If one hop has a lower MTU than others, large IP packets may require fragmentation (for IPv4 under suitable conditions), be dropped depending on Path MTU Discovery, or fail if required ICMP messages are blocked. Jumbo frames work reliably only when all devices along the path support the corresponding size.

An Ethernet frame carries headers and FCS in addition to the IP payload. Therefore, **an IP MTU of 1,500 bytes does not mean the entire frame on the wire is only 1,500 bytes long**; a standard untagged Ethernet frame with a 1,500-byte payload is 1,518 bytes including FCS.

## 11. Distinguishing MAC, IP, and Transport Ports

These three identifiers often appear together but have different scopes and roles:

| Attribute | MAC address | IP address | TCP/UDP port |
| --- | --- | --- | --- |
| Layer | Link (L2) | Network (L3) | Transport (L4) |
| Identifies | Interface/destination on the link | Host or logical interface in an IP network | Application/service endpoint on a host |
| Forwarding scope | Current link/VLAN | Routable across multiple networks | Processed after IP packet reaches host |
| Example | `02:00:00:00:00:0A` | `192.168.10.10` | TCP `443` |
| Changes across routers? | Ethernet header is recreated per hop | Usually preserved end-to-end, except NAT/proxy or other mechanisms | Usually preserved end-to-end across routers, unless modified by proxy/NAT |

An HTTPS request might use TCP port 443, the server's destination IP, and the gateway's destination MAC on the first hop if the server is outside the LAN. The three pieces of information answer three distinct questions: which application/service, which IP destination, and which next-hop interface the frame must reach.

## 12. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "Switches send every frame to every port." | Known unicast is forwarded to the destination port; broadcast/unknown unicast and some multicast are flooded per VLAN/policy. |
| "A MAC address is a fixed machine identity." | MAC addresses can be changed or randomized; they are not authentication credentials. |
| "Routers forward the original Ethernet frame across networks." | Routers process the Layer 3 packet and re-encapsulate it with a link-layer header for the outgoing hop. |
| "ARP finds the MAC of any IP on the Internet." | ARP resolves only on the local link; for out-of-subnet IPs, hosts typically resolve the gateway's MAC. |
| "Every Ethernet frame carries IP." | Frames can carry ARP or other protocols. |
| "FCS prevents frame spoofing." | FCS/CRC detects transmission errors; it does not authenticate the sender or protect against intentional modification. |
| "A VLAN is a subnet." | A VLAN is a Layer 2 domain; designs often pair one VLAN with one subnet, but the two concepts are not identical. |
| "An MTU of 1,500 means the maximum frame length is 1,500 bytes." | 1,500 bytes is typically the payload MTU; a standard untagged Ethernet frame can be 1,518 bytes including FCS. |
| "Modern full-duplex Ethernet still runs CSMA/CD." | CSMA/CD belongs to shared-medium half-duplex Ethernet; switched full-duplex does not use this mechanism. |

## 13. Self-Check Questions

**Question 1.** Host A sends IP traffic to Host B in the same subnet. Whose MAC is in the frame's destination MAC field?

**Answer:** The MAC of B's interface on the local link. If A does not yet know the IP B–MAC B mapping, A uses ARP in IPv4 or Neighbor Discovery in IPv6 to find it.

**Question 2.** Host A sends to a host on a different subnet. Is the first frame's destination MAC the remote host's MAC or the gateway's MAC?

**Answer:** Typically the MAC of the default gateway/next hop on the LAN. The destination IP address remains that of the remote host.

**Question 3.** A switch has not yet learned the destination MAC of a unicast frame. What does it do?

**Answer:** Performs unknown-unicast flooding out other eligible ports in the same VLAN, excluding the ingress port. When it sees a reply frame, the switch can learn the destination host's source MAC.

**Question 4.** Why does a switch need STP or a loop-prevention mechanism?

**Answer:** Basic Ethernet frames have no TTL. A Layer 2 loop can cause broadcast and unknown unicast frames to circulate and replicate into a broadcast storm while causing the MAC table to oscillate.

**Question 5.** How large is a standard Ethernet frame carrying a 1,500-byte payload when including the FCS but excluding preamble/SFD?

**Answer:** 1,518 bytes: 14-byte header + 1,500-byte payload + 4-byte FCS. With an 802.1Q tag, add 4 bytes.

**Question 6.** Can a MAC address be used to reliably verify a machine's identity?

**Answer:** No. MAC addresses can be modified or spoofed; authentication and protection mechanisms at an appropriate layer are required.

## Key Takeaways

Ethernet delivers data within a LAN using **frames**. The header contains **Destination MAC**, **Source MAC**, and **EtherType/Length**; the payload carries IP, ARP, or other protocols; the FCS supports transmission error detection. A MAC address is a standard 48-bit link-layer address with unicast, multicast, and broadcast types.

Switches learn source MAC locations by port/VLAN, look up destination MACs to forward known unicast, filter frames that do not need to go back out the ingress port, and flood broadcast/unknown unicast within the appropriate VLAN scope. ARP resolves IPv4 to MAC within a LAN; IPv6 uses Neighbor Discovery. When the IP destination is outside the subnet, the host sends the frame to the gateway's MAC, and the router forwards the IP packet to the next hop.

These distinctions form the foundation for learning IP routing, DNS, TCP/UDP, network security, network virtualization, and distributed systems. When troubleshooting, identify clearly whether you are observing an **Ethernet frame, an IP packet, or an application connection**, and inspect the right layer and the right VLAN domain before drawing conclusions.
