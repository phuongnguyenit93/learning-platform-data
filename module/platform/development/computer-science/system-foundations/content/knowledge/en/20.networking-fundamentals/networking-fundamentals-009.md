# Unicast, Broadcast, Multicast, and Network Scopes

## 1. Why Are Multiple Data Delivery Models Needed?

When a process sends data over a network, it may want to communicate with a single specific device, every device in a network domain, or a group of devices that have subscribed to particular content. How the transmission target is chosen affects packet copy counts, network load, how routers and switches process traffic, and application scalability.

Three fundamental models:

- **Unicast**: one source sends to one specific destination.
- **Broadcast**: one source sends to all devices within a defined broadcast scope.
- **Multicast**: one source sends to a group of receivers that have joined the group.

These are packet distribution models, not three cable types or three application protocols. Ethernet, IP, UDP, and group membership management protocols coordinate to implement them at different layers.

This topic belongs to the Networking Fundamentals chapter of Computer Science System Foundations. It connects MAC/IP addressing, switches, routers, VLANs, subnets, IGMP, MLD, and multicast routing to explain who receives a packet, where its scope ends, and when to choose each model.

## 2. Distinguishing the Data Link Layer and the Network Layer

Unicast, broadcast, and multicast can appear at both the data link layer (Layer 2) and the network layer (Layer 3), yet their scopes and handling differ.

| Layer | Destination address | Primary handling devices | Typical scope |
|---|---|---|---|
| Ethernet / Layer 2 | Unicast, broadcast, or multicast MAC | Switch, bridge, NIC | One VLAN or broadcast domain |
| IP / Layer 3 | IPv4/IPv6 unicast or multicast; IPv4 also has broadcast | Router, host IP stack | One subnet, one link, or multiple routed networks |

An Ethernet broadcast is typically flooded by switches across ports in the same VLAN, whereas routers do not forward that frame to another network. IP multicast can be routed across multiple subnets if routers and networks are configured to support multicast.

Thus, when someone says "broadcast to the whole network," ask whether they mean Ethernet broadcast, IPv4 broadcast, or an application-layer broadcast mechanism.

## 3. Unicast: One Source to One Destination

**Unicast** is a one-to-one transmission model. A packet's destination address identifies a specific interface or endpoint.

Examples:

- A browser connecting to a web server's IP address.
- A client machine sending a unicast DNS query to a resolver.
- A server sending a TCP response to a client that opened a connection.
- A device sending logs to a specific collector.

~~~mermaid
flowchart LR
    S["Source"] --> D["Destination A"]
~~~

### 3.1. Unicast Addresses

In Ethernet, a unicast MAC typically identifies a network interface. In IP, a unicast address is assigned to an interface or routed to that interface. An IP address may change due to DHCP, reconfiguration, or workload migration.

Unicast does not necessarily mean only one end user receives the data: a server may sit behind a load balancer, NAT, or anycast. At the IP layer, the packet is still addressed to one specific destination address.

### 3.2. Advantages and Costs

Advantages:

- Easy to control paths and access permissions per destination.
- Broadly compatible with TCP and most client-server applications.
- Supports per-endpoint routing, firewalling, QoS, and monitoring.

Costs:

- When sending the same content to many receivers, the source may have to create multiple streams or copies.
- Connection counts and outbound data volume can grow with the number of receivers.
- A single source can become a bandwidth bottleneck.

## 4. Broadcast at the Ethernet Layer

Ethernet broadcast uses the destination MAC address:

~~~text
FF:FF:FF:FF:FF:FF
~~~

A switch receiving a broadcast frame floods it out all appropriate ports in the same VLAN, except the ingress port. Every device in the broadcast domain can receive the frame and decide in its network stack or application whether to process it.

~~~mermaid
flowchart TD
    S["Host A sends broadcast"] --> SW["Switch in VLAN 10"]
    SW --> B["Host B"]
    SW --> C["Host C"]
    SW --> D["Host D"]
    SW --> E["Host E"]
~~~

### 4.1. Broadcast Domain

A broadcast domain is the Layer 2 scope within which broadcast frames are distributed. VLANs typically define broadcast domain boundaries on managed switches.

One switch can host multiple independent VLANs. A broadcast frame in VLAN 10 is not flooded into VLAN 20 simply because both VLANs reside on the same switch.

### 4.2. Routers Do Not Forward Ethernet Broadcasts

A router terminates the Layer 2 frame on its receiving interface, processes the inner IP packet, and builds a new frame for the next link. It does not forward Ethernet broadcast frames as-is to other interfaces.

This confines Layer 2 broadcasts to the broadcast domain, aside from higher-layer relay mechanisms.

### 4.3. Broadcast Does Not Mean Every Host Processes It

A NIC or kernel may receive the frame, yet the host still filters by protocol, destination address, socket, and firewall. "Delivered onto the link" does not mean applications on every host receive the data.

## 5. IPv4 Broadcast

IPv4 has two commonly referenced broadcast forms:

1. **Limited broadcast**: address `255.255.255.255`, used only on the local link and not forwarded by routers.
2. **Directed broadcast**: an address whose host portion within a subnet consists of all 1 bits, such as `192.0.2.255` for subnet `192.0.2.0/24`.

### 5.1. Limited Broadcast

A host may use `255.255.255.255` when it does not yet know its subnet address or needs to broadcast a message on the current link, such as early steps of DHCP.

Routers do not forward limited broadcasts to other networks.

### 5.2. Directed Broadcast

For subnet `192.0.2.0/24`:

- Network address: `192.0.2.0`.
- Assignable host addresses: `192.0.2.1` through `192.0.2.254`.
- Directed broadcast: `192.0.2.255`.

Conceptually, directed broadcast targets every host in a destination subnet. However, modern routers generally disable directed-broadcast forwarding by default due to abuse risks in amplification attacks such as Smurf.

### 5.3. Broadcast Is Not a Normal Host Address

Do not assign a broadcast address as a unicast host address in a subnet. With different subnet masks, the broadcast address differs; always compute it from the actual prefix instead of assuming the last octet is always `255`.

## 6. IPv6 Has No Broadcast

IPv6 eliminates broadcast at the IP layer. Functions that require discovery or sending to multiple nodes use multicast instead.

Examples:

- Neighbor Discovery uses multicast instead of ARP broadcast.
- Certain control messages are sent to all-nodes or all-routers groups.
- DHCPv6 and discovery mechanisms use multicast under their own rules.

Removing broadcast avoids forcing every node on a link to process every kind of broadcast request. Still, multicast can create load if groups are overly broad or switches do not control distribution efficiently.

## 7. Multicast: One Source to a Group

**Multicast** is a group-based one-to-many model. A source sends one data stream to a group address; the network delivers data to places where receivers have joined that group.

~~~mermaid
flowchart TD
    S["Multicast source"] --> R["Multicast network"]
    R --> A["Receiver A: joined"]
    R --> B["Receiver B: joined"]
    R --> C["Receiver C: joined"]
~~~

If receiver D has not joined the group, the network can avoid forwarding the multicast stream to the branch containing D, depending on multicast mechanisms and switch/router configuration.

### 7.1. Group Membership

Receivers register interest in a multicast group. Membership management protocols inform the network of join/leave state:

- IGMP is used in IPv4.
- MLD is used in IPv6.

These protocols let routers and switches know whether any receivers on a link are interested in a group. They do not themselves carry video, audio, or application data.

### 7.2. Multicast Does Not Create a Separate Connection Per Receiver

The source typically transmits one stream to the group address. Routers replicate packets at branching points as needed, rather than requiring the source to send an independent copy to each receiver.

Multicast can save bandwidth on shared network branches, though it does not eliminate processing costs at receivers, routers, switches, or membership management systems.

## 8. IPv4 Multicast Addresses

IPv4 multicast uses the Class D address range:

~~~text
224.0.0.0/4
~~~

Equivalent to `224.0.0.0` through `239.255.255.255`.

Common ranges and groups:

| Address or range | Meaning |
|---|---|
| `224.0.0.0/24` | Link-local multicast for control traffic; routers do not forward as normal multicast |
| `224.0.0.1` | All Systems on the link |
| `224.0.0.2` | All Routers on the link |
| `224.0.0.251` | mDNS |
| `232.0.0.0/8` | Source-Specific Multicast (SSM) |
| `239.0.0.0/8` | Administratively scoped multicast |

Addresses in the table are group addresses, not unicast addresses of servers or receivers.

### 8.1. Link-Local Multicast

Groups in `224.0.0.0/24` are reserved for link-local control protocols. Routers do not forward this link-local multicast traffic onto other links.

For example, `224.0.0.251` is used by mDNS for service discovery on the local link. It is not a mechanism for sending mDNS across the entire Internet.

### 8.2. Administratively Scoped Multicast

The `239.0.0.0/8` range is reserved for administrative scoping. Organizations can allocate and confine group routing inside internal networks according to policy.

Administratively scoped does not mean routers automatically block packets. Administrators must configure appropriate boundaries and multicast policies.

### 8.3. Source-Specific Multicast

In SSM, a receiver subscribes to a source-and-group pair (S,G), rather than only a group G. This tells the network which specific source the receiver wants to receive the stream from.

IPv4 SSM commonly uses `232.0.0.0/8`. SSM removes the need for a rendezvous point in the PIM-SSM model and helps prevent receiving streams from unwanted sources in the same group.

## 9. IPv6 Multicast Addresses and Scope

IPv6 multicast uses the prefix:

~~~text
FF00::/8
~~~

Multicast addresses contain fields representing flags and scope. Scope defines the reach over which the group is meaningful, such as node-local, link-local, site-local, organization-local, or global.

After the `FF` prefix byte, the beginning of the address holds 4 flag bits and 4 scope bits; the remaining 112 bits identify the multicast group. Common scope values:

| Scope nibble | Scope name |
|---:|---|
| 1 | Interface-local |
| 2 | Link-local |
| 3 | Realm-local |
| 4 | Admin-local |
| 5 | Site-local |
| 8 | Organization-local |
| E | Global |

Scopes 0 and F are reserved. Using scopes wider than link-local depends on network configuration and policy; do not assume all routers forward them.

Common groups:

| Address | Meaning |
|---|---|
| `FF02::1` | All Nodes on the link |
| `FF02::2` | All Routers on the link |
| `FF02::1:FF00:0/104` | Solicited-node multicast prefix |

`FF02` indicates multicast with link-local scope. Routers do not forward packets addressed to link-local groups to other links.

### 9.1. Solicited-Node Multicast

Every IPv6 unicast address typically corresponds to a solicited-node multicast address formed from the low 24 bits of the unicast address. Neighbor Discovery uses this group to locate the node owning an IPv6 address without broadcasting to all nodes.

Multiple unicast addresses can map to the same solicited-node group because only the low 24 bits are used. Hosts still inspect the target address inside Neighbor Solicitation messages to confirm whether the message pertains to them.

### 9.2. Scope Is Not TTL

IPv6 multicast has a scope inside the address as well as a Hop Limit in the header. Scope defines the logical boundary of the group; Hop Limit caps the number of Layer 3 forwards.

Do not treat these two fields as the same. A low Hop Limit is no substitute for choosing the right multicast scope or configuring proper network boundaries.

## 10. Mapping IP Multicast to Ethernet MAC

On Ethernet, IP multicast must be carried inside frames with corresponding multicast MAC addresses.

### 10.1. IPv4 Multicast MAC

IPv4 multicast MAC addresses have the form:

~~~text
01:00:5E:xx:xx:xx
~~~

The mapping uses the low 23 bits of the IPv4 multicast address. Because IPv4 multicast groups have 28 variable bits, 5 bits are ignored in the mapping. Consequently, multiple distinct IPv4 multicast addresses can map to the same multicast MAC.

The NIC or IP stack must inspect the inner multicast IP address inside the frame to filter for the actual subscribed group.

### 10.2. IPv6 Multicast MAC

IPv6 Ethernet multicast MAC addresses have the form:

~~~text
33:33:xx:xx:xx:xx
~~~

The last four bytes are taken from the low 32 bits of the IPv6 multicast address. This mapping can also cause multiple IPv6 groups to share the same MAC because only the low 32 bits are used.

### 10.3. Consequence of Many-to-One Mapping

A switch or NIC filtering at the MAC layer may receive a frame with a matching MAC whose inner group IP address is not one the host actually joined. The IP stack filters it further.

Because MAC mapping is non-unique, observing only the multicast MAC is insufficient to uniquely identify the destination IP group.

## 11. IGMP in IPv4

**Internet Group Management Protocol (IGMP)** manages IPv4 multicast membership on a link. Hosts use IGMP to inform multicast routers that they want to join or leave a group.

IGMP does not route multicast streams between routers. Building inter-network distribution trees belongs to multicast routing protocols such as PIM.

### 11.1. IGMP Membership Report

When an application joins a group, the host can send a Membership Report. Multicast routers or IGMP-snooping switches use that information to decide which branches need to receive the multicast stream.

### 11.2. IGMP Querier

A router or network device supporting an IGMP querier on a VLAN can periodically send Membership Queries to check whether receivers are still interested in groups. A device acting as querier does not necessarily perform multicast routing.

Hosts respond with reports according to IGMP rules. This allows network devices to refresh membership when applications leave groups or hosts shut down unexpectedly.

### 11.3. IGMP Versions

| Version | High-level capabilities |
|---|---|
| IGMPv1 | Basic membership query/report |
| IGMPv2 | Adds Leave Group and more specific query mechanisms |
| IGMPv3 | Supports source filtering, foundation for SSM |

Network devices must support a version compatible with hosts and the deployed multicast model.

## 12. MLD in IPv6

**Multicast Listener Discovery (MLD)** is the IPv6 multicast membership management mechanism. MLD operates over ICMPv6 and serves a role analogous to IGMP in IPv4.

- MLDv1 supports basic membership reporting.
- MLDv2 supports source filtering, serving models such as SSM.
- Routers send queries to determine whether listeners remain on the link.
- Hosts send listener reports when joining or changing membership.

Switches supporting MLD snooping can watch reports to forward multicast frames only to ports with corresponding listeners.

## 13. IGMP Snooping and MLD Snooping

If a switch does not know which ports have multicast receivers, it may flood multicast frames within the VLAN like unknown destination traffic. **IGMP snooping** and **MLD snooping** allow a switch to inspect membership messages to build a group-to-port table.

~~~mermaid
flowchart TD
    S["Multicast source"] --> SW["Switch with IGMP snooping"]
    SW --> A["Port 1: receiver present"]
    SW --> B["Port 2: receiver present"]
    SW -. "not forwarded if no membership" .-> C["Port 3: no receiver"]
~~~

### 13.1. Snooping Is Not Routing

Snooping controls multicast frame forwarding only within a Layer 2 domain. It does not build multicast paths across routers and does not replace PIM or multicast routing protocols.

### 13.2. Querier and Membership State

Some switches require an active IGMP/MLD querier on the VLAN for memberships to be maintained and aged out properly. Without a querier, snooping tables can become stale or expire depending on device-specific behavior.

### 13.3. Fast Leave

Some switches support fast-leave to immediately remove port membership upon receiving a Leave message. Use this option cautiously if multiple receivers sit behind one port: one host leaving the group could cut off the stream for another host still participating.

## 14. Multicast Routing

For multicast to cross multiple subnets, routers must know which branches have receivers and construct distribution trees. Multicast routing differs from unicast routing: instead of choosing one next hop for a single destination, a router may replicate packets out multiple required interfaces.

### 14.1. PIM

**Protocol Independent Multicast (PIM)** uses information from the unicast routing table or RPF checks to build multicast paths. "Protocol independent" means PIM does not provide its own unicast routing protocol; it relies on existing unicast routing information.

### 14.2. Reverse Path Forwarding Check

An RPF check prevents multicast packets from looping. The router verifies whether a packet arrived on the interface it would use to reach back toward the source via unicast routing. If it does not match, the packet may be dropped.

### 14.3. Sparse Mode and Rendezvous Point

PIM Sparse Mode initially builds a shared tree through a **Rendezvous Point (RP)**. Routers near receivers send join requests toward the RP; routers near sources register sources with the RP via PIM Register. Later, routers may switch to a source-specific shortest-path tree depending on policy.

The RP is a coordination point in the ASM model; it does not necessarily lie on the long-term optimal data path.

### 14.4. SSM

PIM-SSM uses (S,G) pairs, meaning receivers explicitly specify both source and group. It avoids some RP complexity and is often suitable when applications know the multicast source address.

### 14.5. Multicast Does Not Automatically Traverse the Internet

Even though multicast addresses are IP addresses, not every ISP or Internet router forwards them. Inter-domain multicast routing is not as universally deployed as unicast routing; most practical multicast is confined to enterprise networks, provider networks, or specialized infrastructure.

## 15. TTL, Hop Limit, and Transmission Scope

IPv4 uses TTL in the IP header; IPv6 uses Hop Limit. Each router decrements the value when forwarding. When the value reaches 0, the packet is dropped.

For multicast, TTL/Hop Limit can constrain distribution reach, yet it does not replace group address scope or router policies.

- IPv4 link-local multicast control groups have their own non-forwarding rules.
- IPv6 link-local multicast scope is not forwarded by routers.
- Administratively scoped multicast requires configured administrative boundaries.
- A low TTL can cap hop counts, yet does not guarantee accurate organizational boundaries if topology changes.

Do not use TTL as an authentication or security mechanism. ACLs, multicast boundaries, and membership policies remain necessary.

## 16. Common Network Scopes

The word "scope" can refer to address scope, forwarding reach, or administrative boundaries. Distinguish:

| Scope | Meaning | Examples |
|---|---|---|
| Host-local | Within the same host only | Loopback `127.0.0.1`, `::1` |
| Link-local | A single Layer 2 link, not routed | IPv4 `169.254.0.0/16`, IPv6 `fe80::/10`, IPv6 multicast `ff02::/16` |
| Subnet | One IP prefix | `192.0.2.0/24` |
| Broadcast domain | Ethernet broadcast reach | One VLAN |
| Routed network | Multiple subnets connected by routers | Campus or enterprise network |
| Administrative scope | Scope managed by an organization | IPv4 multicast `239.0.0.0/8` |
| Global | Global routing reach per policy | Public unicast IP; global-scope IPv6 multicast where supported |

Subnets and broadcast domains are often designed to align in LANs, yet they are not identical concepts. One VLAN can carry multiple IP subnets; one subnet can also span complex Layer 2 infrastructure.

### 16.1. Link-Local Does Not Mean Host-Local

Link-local allows communication with other nodes on the same link. Host-local allows communication only inside a single machine. For example, `fe80::/10` is IPv6 link-local unicast, not loopback.

### 16.2. IPv6 Multicast Scopes

The scope field in IPv6 multicast indicates scopes such as interface-local, link-local, realm-local, admin-local, site-local, organization-local, and global. Routers must respect scopes and corresponding boundary configurations.

Some legacy or rarely used scopes may not be uniformly implemented. In design, use scopes well-defined and supported by the devices in your network.

## 17. Broadcast, Multicast, and Familiar Protocols

| Protocol / scenario | Typical model used | Reason |
|---|---|---|
| ARP request in IPv4 LAN | Ethernet broadcast | Find MAC of IPv4 target on link |
| DHCP Discover | IPv4 broadcast while client lacks config | Locate DHCP server or relay |
| DHCP relay | Unicast between relay and server | Forward request across subnet boundaries |
| mDNS | Link-local multicast | Discover services on the local link |
| IPv6 Neighbor Discovery | IPv6 multicast | Locate neighbors and routers |
| OSPF on broadcast-capable network | IP multicast for certain messages | Exchange routing info with routers on the link |
| IPTV in provider networks | Multicast | Distribute the same stream to many subscribers |
| Typical Web / API | Unicast | Request/response with a specific endpoint |

### 17.1. ARP

When an IPv4 host needs the MAC of an address in the same subnet, it sends an ARP Request as an Ethernet broadcast. The host owning the target IP typically replies via unicast to the requester.

ARP is not forwarded by routers to other subnets. If the destination is on another network, the host resolves the MAC of its default gateway instead of ARPing directly for the remote host.

### 17.2. DHCP

A client without an IP address can broadcast DHCP Discover. A DHCP relay agent receives the request on the client's subnet and forwards it to the DHCP server via unicast or an appropriate relay mechanism.

DHCP illustrates how an application can use broadcast on the initial segment and unicast on subsequent segments.

### 17.3. mDNS and Service Discovery

mDNS uses link-local multicast so devices on the same link query and answer names or services. If discovery is needed across multiple subnets, DNS-SD with unicast DNS or an explicitly configured gateway/reflector mechanism is typically required.

Do not arbitrarily bridge link-local multicast across subnets, as doing so alters discovery boundaries and can leak service information.

## 18. Multicast and UDP

IP multicast is usually paired with UDP because UDP supports connectionless datagrams and one stream can be received by many receivers.

TCP is designed for unicast connections between two endpoints; there is no standard TCP multicast mechanism equivalent to one connection sending to many receivers.

### 18.1. UDP Multicast Does Not Automatically Guarantee Reliability

UDP does not guarantee:

- Every receiver receives the packet.
- Packets arrive in order.
- No duplicate packets occur.
- Receivers are fast enough to process data.
- Lost packets are retransmitted.

Streaming or telemetry applications may tolerate losing some packets. When reliability is required, applications can add sequence numbers, FEC, NACKs, repair servers, or suitable retransmission mechanisms.

### 18.2. One Source, Many Receivers

If a source sends the same video to 1,000 receivers via unicast, the source or distribution infrastructure must generate many data streams. With multicast, the source transmits one stream and the network replicates it at branching points.

Multicast saves bandwidth on shared links, yet each end receiver still needs enough bandwidth to receive the entire stream.

## 19. Anycast Differs From Unicast, Broadcast, and Multicast

**Anycast** advertises the same unicast IP address from multiple locations. The routing system selects one location based on metrics and routing policy.

~~~mermaid
flowchart TD
    C["Client"] --> R["Routing system"]
    R --> A["Server location A"]
    R --> B["Server location B"]
    R --> D["Server location C"]
~~~

A client is typically routed to one instance among several sharing the same address, rather than all instances receiving the same packet.

| Model | Logical target | Receiving group |
|---|---|---|
| Unicast | One endpoint | One |
| Broadcast | Every node in scope | All nodes in scope |
| Multicast | One group | Group members |
| Anycast | One of multiple endpoints sharing an address | One endpoint chosen by routing |

Anycast is commonly used for DNS resolvers, CDN edges, and services that direct clients to a suitable serving point.

## 20. Performance and Scalability

### 20.1. Unicast

Transmission cost generally scales with the number of receivers if the source must send a separate copy to each one. Load balancers, CDNs, and caches can distribute load, yet resources are still needed per stream.

### 20.2. Broadcast

Broadcast imposes load on every node in the broadcast domain, including nodes uninterested in the content. As device counts and broadcast frequency grow, host CPUs and switches can face pressure.

### 20.3. Multicast

Multicast can reduce packet copies on shared links. The network delivers only to branches with receivers when membership and multicast routing work properly.

However:

- Routers and switches must support and be configured for multicast.
- Membership state must be accurately maintained.
- Multicast streams can compete with unicast for bandwidth.
- Packet loss can affect many receivers simultaneously.
- Debugging and observability are more complex than unicast.

## 21. Security and Operational Risks

### 21.1. Broadcast Storm

A broadcast storm occurs when broadcast traffic surges enormously, typically caused by Layer 2 loops, faulty devices, or chatty applications. It can saturate bandwidth and overload switch/host CPUs.

Mitigations:

- Design Layer 2 topologies without loops and use STP/RSTP appropriately.
- Bound broadcast domains sensibly using VLANs.
- Apply storm control according to policy.
- Monitor broadcast rates and port utilization.

### 21.2. Smurf and Directed Broadcast

Smurf is a classic amplification attack where an attacker spoofs the victim's source address and sends ICMP Echo Requests to a directed broadcast address. Many hosts reply to the victim.

Disabling directed-broadcast forwarding on edge routers is a key measure to reduce this risk. Firewalls and anti-spoofing filtering at network borders should also be properly configured.

### 21.3. Multicast Leakage

If multicast boundaries or ACLs are misconfigured, streams can travel to unintended places. This can expose video, audio, telemetry, or internal content.

### 21.4. Membership Is Not Authentication

An IGMP/MLD join merely states that a host wants to receive a group. It does not verify user identity or authorization to view content.

If content is sensitive, apply application-layer authentication and encryption or appropriate protections. Do not treat an obscure group address as a security boundary.

### 21.5. Practical Controls

- Use ACLs and multicast boundaries to restrict sources, groups, and scopes.
- Enable multicast routing only where needed.
- Monitor membership, sources, and traffic rates.
- Rate-limit broadcast/multicast when devices support it.
- Encrypt sensitive content at the application layer.
- Do not treat IGMP snooping as a firewall or authentication mechanism.

## 22. Observation and Diagnostics

Useful Linux tools:

~~~bash
ip addr
ip route
ip maddr show
ip -6 maddr show
ip link show
bridge mdb show
tcpdump -ni eth0 'ether broadcast or multicast'
tcpdump -ni eth0 'igmp or icmp6'
~~~

Meaning:

- `ip maddr` shows multicast addresses joined by an interface.
- `bridge mdb` shows the multicast database on a snooping bridge.
- `tcpdump` captures broadcast/multicast frames, IGMP, and ICMPv6.
- `ip route` shows unicast paths; it does not by itself show full multicast forwarding state.

On dedicated routers or switches, also inspect IGMP/MLD membership tables, querier state, multicast routing tables, RPF interfaces, and PIM neighbors.

### 22.1. Checking Frames and IP Addresses

When capturing Ethernet traffic, inspect all of:

- Destination MAC.
- EtherType.
- Destination IP.
- TTL/Hop Limit.
- UDP port or payload protocol.

A multicast MAC does not uniquely identify an IPv4/IPv6 multicast group because MAC mapping can be many-to-one.

### 22.2. Why Doesn't a Receiver Receive Multicast?

Common causes:

- The application has not joined the right group/interface.
- Wrong network interface or source address selected.
- IGMP/MLD reports do not reach the querier.
- Snooping switch lacks a querier or membership has expired.
- Router lacks a multicast route or RPF check fails.
- ACL/firewall blocks the group or UDP port.
- Insufficient TTL/Hop Limit or wrong scope.
- Source is not transmitting or is sending to the wrong address/port.

## 23. Choosing a Transmission Model by Scenario

| Requirement | Typically suitable model | Reason |
|---|---|---|
| Client calls an API or web server | Unicast | One request to a specific endpoint |
| Host finds MAC of an IPv4 neighbor | Layer 2 broadcast | Destination MAC is unknown |
| Client without IP locates DHCP server | Broadcast and/or relay | Initial discovery within subnet |
| Service discovery in a small LAN | Link-local multicast | Only hosts on the same link participate |
| Distributing IPTV to many subscribers in a managed network | Multicast | Shares stream across common links |
| Sending private logs to a collector | Unicast | Requires routing and destination control |
| Status updates to every node in a VLAN | Broadcast only if payload truly applies to every node; otherwise consider a group | Avoids unnecessary transmissions |
| Directing clients to a nearby service point via routing | Anycast | One of multiple instances serves the request |

Do not choose broadcast simply because it is easy to code. If only a small group needs data, multicast or an application-layer pub/sub system is usually more appropriate.

## 24. Self-Check

1. How do unicast, broadcast, and multicast differ in their receiver sets?
2. Which destination MAC does Ethernet broadcast use?
3. How does a broadcast domain typically relate to a VLAN?
4. Do routers forward Ethernet broadcast frames?
5. How does IPv4 limited broadcast differ from directed broadcast?
6. Why does IPv6 not use broadcast?
7. Which address range does IPv4 multicast use?
8. What is special about the `224.0.0.0/24` range?
9. What is `239.0.0.0/8` used for?
10. Which prefix does IPv6 multicast use and how is scope represented?
11. What tasks do IGMP and MLD perform?
12. How does IGMP snooping differ from multicast routing?
13. Why is a querier needed?
14. How do PIM and RPF participate in multicast routing?
15. How do TTL/Hop Limit differ from multicast scope?
16. How does anycast differ from multicast?
17. Why does UDP multicast not automatically guarantee reliable delivery?
18. What causes can prevent a receiver from receiving multicast?
19. Why is multicast group membership not authentication?
20. When should unicast be used instead of broadcast?

**Suggested answers:** Unicast sends to one destination, broadcast to all nodes in scope, multicast to group members; Ethernet broadcast uses FF:FF:FF:FF:FF:FF; a VLAN typically defines a broadcast domain; routers do not forward broadcast frames; limited broadcast stays on-link while directed broadcast targets a subnet; IPv6 uses multicast for discovery instead of broadcast; IPv4 multicast is 224.0.0.0/4; 224.0.0.0/24 is link-local control; 239/8 is administratively scoped; IPv6 multicast is FF00::/8 with a scope field; IGMP/MLD manage membership; snooping controls Layer 2 ports while PIM routes across subnets; the querier maintains membership state; PIM builds trees and RPF checks source direction; TTL/Hop Limit counts hops while scope defines logical boundaries; anycast routes to one instance while multicast distributes to a group; UDP has no default ACK/retransmission; join/interface/querier/snooping/RPF/ACL/TTL issues can all cause failures; membership does not verify authorization; unicast suits specific destinations or per-session control.

## 25. Conclusion

Unicast, broadcast, and multicast describe three data distribution models with different receiver sets. Unicast fits endpoint-to-endpoint communication; broadcast is useful for discovery within a local scope yet imposes load on every node; multicast sends one stream to a group of receivers and can save bandwidth when networks support membership and routing. Distinguish Layer 2 broadcast from IPv4 broadcast, multicast groups from host addresses, IGMP/MLD membership from multicast routing, and scope from TTL/Hop Limit. IPv6 has no broadcast, relying on multicast for functions like Neighbor Discovery. Selecting the right model requires understanding topology, network scope, device capabilities, consistency, security, and traffic observability.
