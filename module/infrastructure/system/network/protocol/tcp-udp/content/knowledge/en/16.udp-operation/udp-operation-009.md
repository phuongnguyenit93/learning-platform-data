# IPv4 Broadcast, IPv6 Multicast, and Transmission Scope

UDP lets an application send datagrams to a destination address without establishing a prior connection. With IPv4, an application can send to a **broadcast** address to target every host in a subnet or on the local link. IPv6 has no broadcast; instead, IPv6 uses **multicast** to deliver a packet to hosts that have joined a multicast group.

Both broadcast and multicast are useful for discovery, local-network announcements, or distributing a data stream to multiple receivers. However, they differ in scope, manage membership differently, and provide no delivery guarantees on their own. UDP still does not acknowledge that each host received the datagram, does not automatically retransmit on loss, and does not guarantee ordering across datagrams.

After this lesson, you will be able to:

- Compute the broadcast address of an IPv4 subnet and distinguish limited broadcast from directed broadcast.
- Explain why broadcast is typically confined to a single broadcast domain.
- Describe how IPv6 uses multicast in place of broadcast and read the scope in a multicast address.
- Recognize common IPv6 groups such as all-nodes, all-routers, and solicited-node multicast.
- Explain the roles of IGMP, MLD, multicast snooping, and multicast routing.
- Send/receive IPv4 UDP broadcast and join IPv6 UDP multicast groups via sockets.
- Diagnose issues caused by interfaces, firewalls, membership, VLANs, TTL/hop limit, or router configuration.

## 1. Unicast, Broadcast, and Multicast

The destination address determines the set of receivers a packet targets:

| Transmission Type | Meaning | Example |
|---|---|---|
| Unicast | One sender sends to one specific destination address | UDP from one client to one server |
| Broadcast | Sender sends to all hosts in a defined broadcast scope | IPv4 broadcast to hosts in a subnet |
| Multicast | Sender sends to a group; interested receivers join that group | IPv6 multicast to nodes that joined the group |

With unicast, the destination address specifies a single endpoint. With broadcast, every host in the broadcast domain may receive the packet at the link layer, after which the IP stack and firewall decide whether to pass the datagram up to the application. With multicast, packets are sent to a group address; the network can deliver traffic to segments containing receivers that joined the group.

```text
Unicast:       Sender ---------> Receiver A

Broadcast:     Sender ---------> Host A
                    |----------> Host B
                    |----------> Host C
                    |----------> Host D

Multicast:     Sender ---------> Member A
                    |----------> Member B
                    |----------> Member C
                               Host D did not join the group
                               so it does not need to receive the multicast stream
```

Broadcast and multicast are not reliable mechanisms. If a receiver misses a datagram, UDP does not automatically resend it. If the application needs per-receiver acknowledgments, detection of missing receivers, or guarantees that every node receives the same message, the application must implement suitable mechanisms at a higher layer.

## 2. IPv4 Broadcast and the Broadcast Domain

IPv4 supports broadcast addresses. When a datagram is sent to a subnet's broadcast address, the packet can be delivered to all hosts in that subnet. On Ethernet, IPv4 broadcast is typically encapsulated in a frame with destination MAC address `FF:FF:FF:FF:FF:FF`.

A **broadcast domain** is the Layer 2 network scope within which broadcast frames are forwarded. Routers normally prevent Layer 2 broadcasts from crossing boundaries between IP networks/VLANs. Consequently, a broadcast inside one VLAN does not automatically appear in another VLAN.

### 2.1. Computing a Subnet's Broadcast Address

For standard IPv4 subnets, the subnet broadcast address is formed by setting all host bits to `1` while keeping the network bits unchanged. For example:

- Network: `192.0.2.0/24`.
- Subnet mask: `255.255.255.0`.
- Host bits: last 8 bits.
- Broadcast address: `192.0.2.255`.

```text
Network:          11000000.00000000.00000010.00000000
Subnet mask:      11111111.11111111.11111111.00000000
Broadcast:        11000000.00000000.00000010.11111111
                  192.0.2.255
```

The broadcast address is not an ordinary host address in a `/24` subnet. Hosts typically use the remaining addresses in the subnet, excluding the network address and broadcast address per traditional IPv4 subnetting rules.

Example with `198.51.100.64/26`:

- Subnet mask: `255.255.255.192`.
- Block size: 64 addresses.
- Network address: `198.51.100.64`.
- Broadcast address: `198.51.100.127`.
- Usable host range: `198.51.100.65` through `198.51.100.126`.

Addresses in these examples belong to documentation ranges. In real networks, calculate using the actual prefix and subnet mask of the sending interface.

### 2.2. Limited Broadcast: `255.255.255.255`

`255.255.255.255` is the **limited broadcast** address. It is meaningful only on the local link, and routers do not forward packets with this destination to other networks. This address is useful when a host does not yet know its full network configuration or needs to broadcast on the local link as part of a procedure such as DHCP.

Limited broadcast specifies no target subnet. Therefore, it is not a way to send a broadcast announcement across multiple routers or to a remote network.

### 2.3. Directed Broadcast: Broadcast of a Specific Subnet

**Directed broadcast** is the broadcast address computed from the prefix of a destination network. For instance, `192.0.2.255` is the directed broadcast of `192.0.2.0/24`. Address-wise, it targets all hosts in that subnet.

Routers can be configured to forward directed broadcasts to the target subnet, yet this is typically disabled by default due to traffic-amplification risks and Smurf-style attacks. Only enable forwarding when there is an explicit network requirement, sources are controlled, and risks have been evaluated.

Distinguishing the two forms:

| Type | Example Address | Scope |
|---|---|---|
| Limited broadcast | `255.255.255.255` | Local link; not forwarded by routers |
| Directed broadcast | `192.0.2.255` for subnet `192.0.2.0/24` | Targets all hosts of the specified subnet; routers usually do not forward by default |

### 2.4. Special Subnet Cases

Do not mechanically apply the "last address is broadcast" rule to every prefix. For IPv4 `/31` on point-to-point links, RFC 3021 allows using both addresses as host addresses on that link; no subnet broadcast address is reserved in the usual way. For `/32`, the prefix identifies a single host/route address and has no traditional host/broadcast range.

## 3. Broadcast at the IP and Ethernet Layers

On Ethernet networks, an IPv4 broadcast is typically sent in a frame whose destination MAC has all bits set to 1 (`FF:FF:FF:FF:FF:FF`). Switches in the same VLAN forward broadcast frames to all ports belonging to the broadcast domain, except ports or policies restricted by configuration.

When the frame reaches a host, the NIC and IP stack accept the packet; firewalls and applications still determine whether to process the datagram. Hence, sending a broadcast does not guarantee every application on every host receives the data.

Broadcast can generate significant load if sent frequently or on a network with many hosts. Every host in the broadcast domain may have to process the frame to some degree, even when its applications have no interest in the content. Broadcast storms or excessive broadcast traffic can degrade network performance.

Routers segment broadcast domains. Limited broadcasts are not forwarded. Directed broadcasts can be forwarded by routers if explicitly enabled, though this is usually disabled due to amplification risks. If data must be distributed across multiple subnets, multicast routing or an application-layer distribution service is generally more suitable.

## 4. IPv6 Has No Broadcast

IPv6 eliminates broadcast addresses. Functions that previously relied on broadcast are handled by multicast or other discovery mechanisms. For example, Neighbor Discovery uses multicast in place of IPv4 ARP broadcast.

IPv6 multicast addresses fall under prefix `FF00::/8`. A multicast address designates a group of receivers. Receiving nodes join appropriate groups; the network can use membership state to forward packets to segments with receivers.

Do not view IPv6 multicast as merely "renamed broadcast." Multicast allows targeting a specific group and carries an explicit scope. For example, `ff02::1` is the all-nodes group on a link, whereas an application-specific group is received only by nodes that joined that group.

## 5. Structure of an IPv6 Multicast Address

An IPv6 multicast address has this general structure:

```text
+--------+---------+---------+------------------------------+
|  0xFF  | Flags   |  Scope  | Group ID                     |
| 8 bits | 4 bits  | 4 bits  | 112 bits                     |
+--------+---------+---------+------------------------------+
```

- The first byte is `FF`.
- The Flags field describes multicast address flags.
- The Scope field specifies the scope within which the multicast packet is permitted to operate.
- The Group ID identifies the specific multicast group within that scope.

Common scopes:

| Scope Value | Name | General Scope |
|---:|---|---|
| `1` | Interface-local | Within a single interface only; not forwarded to other interfaces |
| `2` | Link-local | Within a single link; routers do not forward to other links |
| `4` | Admin-local | Administratively defined scope |
| `5` | Site-local | Within a site per administrative configuration/definition |
| `8` | Organization-local | Within an organization |
| `E` | Global | Global scope, depending on multicast routing configuration |

Remaining scopes have reserved rules or are defined in relevant standards. Never assume an address with a wider scope will automatically be forwarded: the network still needs multicast routing and permissive policies.

### 5.1. Key IPv6 Groups

| Address | Name/Meaning | Notes |
|---|---|---|
| `ff02::1` | All Nodes | All IPv6 nodes on the link; scope 2 |
| `ff02::2` | All Routers | IPv6 routers on the link; scope 2 |
| `ff02::1:ff00:0/104` | Solicited-node multicast prefix | Used to construct solicited-node groups for unicast/anycast addresses |

Every IPv6 unicast or anycast address is associated with a solicited-node multicast address derived from the low 24 bits of that address. Neighbor Discovery uses this group to locate the node owning an address, replacing IPv4 ARP broadcast.

For example, if a unicast address ends with the 24 bits `0x123456`, its corresponding solicited-node multicast address is `ff02::1:ff12:3456`. Multiple unicast addresses can map to the same solicited-node group because only the low 24 bits are used; nodes still inspect the full target address when processing Neighbor Solicitation.

## 6. Scope and Multicast Propagation Boundaries

Scope in IPv6 multicast is built into the address. It helps confine packets to the intended boundary:

- Interface-local exists only on a single interface.
- Link-local is not forwarded by routers to another link.
- Site-local and organization-local require proper infrastructure and policies to define boundaries.
- Global scope can be multicast-routed across multiple networks if the network supports it.

For group `ff02::1234`, scope `2` means link-local multicast. The sender must select the right interface; receivers on the same link can join the group. Routers do not forward this packet to another link.

A multicast address does not create a path on its own. To transmit a group across multiple subnets, the network needs multicast routing and routers must know where receivers exist. Simply setting a destination address with a wide scope is not enough for packets to traverse routers automatically.

## 7. Membership Management: IGMP and MLD

The network needs to know which subnets or links have receivers interested in a multicast group. Common membership protocols are:

- **IGMP (Internet Group Management Protocol):** manages IPv4 multicast membership between hosts and routers on a local network.
- **MLD (Multicast Listener Discovery):** performs the equivalent role for IPv6, built on ICMPv6.

Hosts send membership reports when joining or maintaining groups per protocol rules. Multicast routers and snooping-capable switches use this information to decide which ports should receive multicast traffic.

### 7.1. IGMP Snooping and MLD Snooping

Ethernet switches can inspect IGMP/MLD control messages to learn which ports have receivers joined to a group. Consequently, the switch forwards multicast only to interested ports rather than flooding every port in the VLAN.

If snooping malfunctions or a querier is absent when the network design requires one, membership state can expire and multicast forwarding breaks. Depending on configuration, switches may fall back to flooding multicast or drop traffic that receivers need.

### 7.2. Multicast Routing

To forward multicast across multiple subnets, routers must support multicast routing and know where receivers live across network branches. Mechanisms such as PIM can be used to build multicast distribution trees. This is dedicated network configuration—it does not happen automatically just because an application sends UDP to a multicast address.

For link-local scope, routers never forward packets to another link. For wider scopes, forwarding still depends on multicast routing, membership, and organizational policy.

## 8. Mapping IPv6 Multicast to Ethernet MAC

When IPv6 multicast travels over Ethernet, the IPv6 multicast address maps to a multicast MAC beginning with `33:33`. The last four bytes of the IPv6 multicast address become the last four bytes of the MAC:

```text
IPv6 multicast:  ff02::1:ff12:3456
MAC multicast:   33:33:ff:12:34:56
```

This is a 32-bit suffix mapping, not a one-to-one mapping. Multiple IPv6 multicast groups can map to the same Ethernet multicast MAC. The NIC or IP stack still inspects the full IPv6 multicast address to decide whether the packet belongs to a group the node cares about.

IPv4 Ethernet multicast uses MAC prefix `01:00:5e` and maps the low 23 bits of the IPv4 multicast address. Similarly, collisions can occur across different IPv4 groups.

IPv4 Ethernet broadcast uses destination MAC `FF:FF:FF:FF:FF:FF`; this differs from multicast MACs with dedicated prefixes.

## 9. Sending IPv4 UDP Broadcast via Sockets

An application sending IPv4 UDP broadcast must enable the `SO_BROADCAST` option on the sending socket. Without it, the operating system usually refuses to send to a broadcast address.

### Sender

```python
import socket

PORT = 37020
BROADCAST_ADDRESS = "192.0.2.255"  # Replace with lab subnet broadcast

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.sendto(b"service-discovery", (BROADCAST_ADDRESS, PORT))
sock.close()
```

`192.0.2.255` is an illustrative documentation address. In a lab, replace it with the real broadcast address of the subnet in use. Never send broadcasts to a network you do not administer.

### Receiver

```python
import socket

PORT = 37020

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))

while True:
    data, peer = sock.recvfrom(2048)
    print(f"from {peer}: {data!r}")
```

The receiver binds to `0.0.0.0` to listen on matching IPv4 interfaces. Host firewalls, network firewalls, VLANs, and host configuration can still prevent datagrams from reaching the application. A successful send on the sender only means the datagram was accepted locally by the socket for transmission; it does not confirm all hosts received it.

### Notes When Designing Broadcast Discovery

- Use clearly documented ports and message formats.
- Include identifiers, version, and payload size limits for receiver validation.
- Do not send broadcasts continuously at high frequency.
- Implement timeouts and handling for hosts that do not respond.
- When replies are needed, each receiver should reply via unicast to the sender so many hosts do not simultaneously broadcast replies and cause a traffic storm.
- Do not rely on broadcast to cross routers or VLANs.

## 10. Sending and Receiving IPv6 UDP Multicast

To receive IPv6 multicast, a socket typically must join the group using `IPV6_JOIN_GROUP` (also named `IPV6_ADD_MEMBERSHIP` in some APIs). For link-local groups, the right interface must be selected. The sender must also select the interface and set the scope ID in the destination address when sending.

The example below uses illustrative group `ff02::1234` and port `37020`. Replace `eth0` with the actual IPv6 interface name on your host; on Windows, interface names differ and interface indices can be obtained via OS tools.

### Receiver

```python
import socket
import struct

GROUP = "ff02::1234"
PORT = 37020
INTERFACE = "eth0"

ifindex = socket.if_nametoindex(INTERFACE)
group_bin = socket.inet_pton(socket.AF_INET6, GROUP)

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("::", PORT))

# ipv6_mreq = 16-byte group address + native unsigned interface index
mreq = group_bin + struct.pack("@I", ifindex)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_JOIN_GROUP, mreq)

while True:
    data, peer = sock.recvfrom(2048)
    print(f"from {peer}: {data!r}")
```

`SO_REUSEADDR` is commonly used in multicast receiver examples so multiple sockets can bind the same port per OS policy. Datagram distribution across multiple bound sockets depends on platform and socket options; never assume every bound process automatically receives a copy. If an application needs distribution across multiple processes, verify OS semantics or receive in one process and fan out internally.

### Sender

```python
import socket

GROUP = "ff02::1234"
PORT = 37020
INTERFACE = "eth0"

ifindex = socket.if_nametoindex(INTERFACE)

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, ifindex)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)

# Scope ID = interface index for a link-local multicast destination.
sock.sendto(b"multicast-announcement", (GROUP, PORT, 0, ifindex))
sock.close()
```

Hop limit 1 keeps packets on the local link; address `ff02` already carries link-local scope. Sender and receiver must pick interfaces on the same link. This example illustrates socket APIs; interface names, permissions, and multicast support depend on the operating system.

## 11. Comparing IPv4 Broadcast and IPv6 Multicast

| Aspect | IPv4 Broadcast | IPv6 Multicast |
|---|---|---|
| Address | `255.255.255.255` or subnet directed broadcast | Prefix `FF00::/8` |
| Receivers | Every host in broadcast domain can receive at network layer | Nodes joined to the group; some well-known groups have default membership |
| Scope | Local broadcast domain; directed broadcast forwarded only if router allows | Scope encoded in address, e.g., interface/link/site/organization/global |
| Routers | Limited broadcast not forwarded; directed broadcast usually disabled | Forwarded only when scope and multicast routing allow |
| Membership | No multicast-style group membership | MLD manages listener membership |
| Switches | Flood broadcast within VLAN via L2 mechanisms | Can use MLD snooping to restrict receiving ports |
| UDP sockets | Sender needs `SO_BROADCAST` | Receiver joins group; sender selects matching interface/scope |
| Risks | Can create load on all hosts in broadcast domain | Enables selective delivery, but membership/routing config is more complex |

IPv4 also supports multicast and uses IGMP; IPv6 uses multicast much more broadly because it lacks broadcast. This table focuses on the two transmission modes discussed in this lesson.

## 12. Scope, TTL, and Hop Limit

IPv4 packets carry a **TTL (Time To Live)** field; routers decrement TTL when forwarding packets. For IPv4 multicast, TTL is commonly used to limit propagation distance. A TTL of 1 typically keeps packets on the local network; special link-local multicast addresses such as `224.0.0.0/24` are not forwarded by routers per dedicated rules.

IPv6 uses **Hop Limit** with a similar role in limiting hop counts. Multicast addresses `ff02::/16` have link-local scope; routers do not forward packets to other links. Senders typically set hop limit to match the scope and network policy.

TTL/Hop Limit is not a membership mechanism. A packet with a large enough TTL or Hop Limit still fails to reach receivers if routers lack multicast routing or group distribution paths. Conversely, link-local scope confines the packet regardless of how far the application wanted to send it.

## 13. Security and Operations

Broadcast and multicast can expose data to more hosts than intended if an application sends sensitive content. UDP does not authenticate senders; source addresses can be spoofed in some environments. Discovery applications should not blindly trust every received broadcast or multicast datagram.

Design measures:

- Send only necessary information; avoid tokens, passwords, or sensitive personal data.
- Authenticate replies or use cryptographic mechanisms when messages affect security decisions.
- Validate version, message type, length, and size bounds before processing.
- Rate-limit outgoing packets and incoming packet processing to prevent load amplification abuse.
- Use firewalls, VLANs, and multicast scopes to restrict where traffic is allowed to appear.
- For discovery, never let a spoofed datagram automatically trigger sensitive operations.

Broadcast risks abuse for amplification if a service accepts a small request and emits a large reply to a spoofed address. Directed broadcast forwarding is normally disabled in part to mitigate this risk. Multicast can also cause heavy load if senders transmit rapidly or group membership/routing is configured too permissively.

## 14. Diagnosing Why UDP Broadcast or Multicast Fails to Arrive

Check from address scope down to the application socket:

1. **Verify address type:** does the IPv4 broadcast match the subnet? Does the IPv6 multicast have prefix `FF` and the right scope?
2. **Verify interfaces:** which interface does the sender transmit on? Which interface does the receiver join multicast on? For link-local IPv6, both ends must be on the same link.
3. **Check UDP port:** do sender and receiver use the same destination port? Is the receiver bound to the right address/interface?
4. **Check socket options:** did the IPv4 sender enable `SO_BROADCAST`? Did the IPv6 receiver join the right group with the interface index?
5. **Check firewalls:** do host firewalls and network firewalls allow UDP to that port?
6. **Check VLAN/broadcast domain:** IPv4 broadcast does not cross routers automatically; are both hosts actually in the same subnet/VLAN?
7. **Check membership:** are IGMP/MLD reports sent, and does switch snooping record the right port?
8. **Check multicast routing:** if the group must cross subnets, do routers enable multicast routing and do scope/hop limits allow it?
9. **Capture at multiple points:** capture at sender, switch mirror/TAP, and receiver to see where packets vanish.
10. **Check the application:** if packets reach the host yet not the socket, check bind address, port conflicts, socket membership, buffers, and receive logic.

### Wireshark Display Filters

| Filter | Purpose |
|---|---|
| `udp` | Displays UDP datagrams |
| `ip.dst == 255.255.255.255` | Finds IPv4 limited broadcast |
| `ip.dst == 192.0.2.255` | Example finding directed broadcast of `192.0.2.0/24` |
| `ip.dst == 224.0.0.0/4` | Filters IPv4 multicast range `224.0.0.0/4` using CIDR prefix notation in display filters |
| `ipv6.dst == ff02::1` | Finds IPv6 all-nodes link-local multicast |
| `ipv6.dst == ff02::2` | Finds IPv6 all-routers link-local multicast |
| `ipv6.dst == ff02::1234` | Example finding the lab multicast group |
| `udp.port == 37020` | Example filtering the lab's UDP port |

For capture filters (BPF), syntax differs from display filters. For instance, capture filter `udp port 37020` restricts UDP packets by port; to filter specific broadcast or multicast addresses, use BPF syntax suitable for your libpcap version and IP version. Never mix display filter syntax with capture filter syntax.

## 15. Example Scenario Analysis

A discovery application sends UDP broadcast to `192.0.2.255:37020`. Host A receives the packet, while Host B in the same building does not.

Do not immediately conclude UDP dropped the packet. Check:

- Are Host A and Host B in the same subnet/VLAN? "Same building" does not imply the same broadcast domain.
- Did the sender compute the broadcast address properly from its interface prefix?
- Does Host B have a firewall blocking UDP port `37020`?
- Is the receiver on B bound to wildcard or the matching interface?
- Does the switch enforce port isolation, VLAN ACLs, or storm control?
- Does a capture at B's NIC show the broadcast frame arriving?

If the switch capture shows frames flooded across the VLAN yet B's NIC sees nothing, check the switch port, VLAN membership, or NIC filtering. If the NIC sees packets while the application receives nothing, inspect the firewall, socket bind, and receiving process.

Another IPv6 scenario: the sender transmits to `ff02::1234`, yet a receiver on another subnet receives nothing. This is expected behavior for link-local scope: routers do not forward packets to other links. To distribute the group across subnets, you need a multicast design with wider scope, multicast routing, and proper membership.

## 16. Hands-On Exercises

1. **Compute IPv4 broadcast:** given subnet `198.51.100.64/26`, determine the subnet mask, network address, broadcast address, and host range. Explain why `198.51.100.127` is the directed broadcast of this subnet.
2. **Compare limited and directed broadcast:** in an IPv4 lab, send to `255.255.255.255` and the subnet broadcast. Capture on two hosts in the same VLAN and note the differences. Do not attempt forwarding directed broadcasts across production routers.
3. **Observe Ethernet broadcast:** use Wireshark to inspect the destination MAC of an IPv4 broadcast frame and compare it with a unicast frame.
4. **Test IPv6 all-nodes:** on a lab link, observe packets sent to `ff02::1`. Identify the interface and scope; do not expect routers to forward packets to other links.
5. **Join an IPv6 multicast group:** run a Python receiver joining `ff02::1234`, and a sender transmitting datagrams to the group with the proper interface index. Confirm the receiver on the same link receives the packets.
6. **Inspect membership:** observe MLD reports or MLD snooping tables on lab equipment if accessible. Stop/start the receiver to watch membership change over time.
7. **Diagnose scope:** send a link-local group from one subnet and check captures on another subnet. Explain why routers did not forward the packets.

Only run lab exercises on networks you control. Never transmit high-rate broadcast or multicast on shared networks; use small payloads, low frequency, and stop the sender when done.

## 17. Common Misconceptions

- **"IPv6 has a broadcast address equivalent to `255.255.255.255`."** False. IPv6 has no broadcast; multicast performs equivalent functions.
- **"Every multicast reaches every host."** False. Only nodes that joined the matching group are intended receivers; some well-known groups have default membership.
- **"IPv4 directed broadcast is always forwarded by routers."** False. Routers normally disable directed broadcast forwarding by default for security reasons.
- **"Broadcast can automatically cross VLANs or routers."** False. Layer 2 broadcast is confined to the broadcast domain; limited broadcast is not forwarded by routers.
- **"Address `ff02::1` can traverse routers."** No. Scope 2 is link-local and routers do not forward to other links.
- **"Setting a multicast group alone delivers packets across subnets."** No. Membership, multicast routing, and proper scope policies are required.
- **"IGMP and MLD are application payload transport protocols."** No. They manage multicast membership; UDP payloads are transmitted separately.
- **"Multicast guarantees every member receives exactly one copy."** No. UDP guarantees neither delivery, ordering, nor deduplication.
- **"A successful UDP `sendto()` proves the receiver got it."** No. It only indicates data was accepted locally for transmission.
- **"The last address in a subnet is always usable as broadcast for every prefix."** No. `/31` point-to-point and `/32` follow distinct rules.
- **"TTL/Hop Limit replaces membership."** No. They restrict scope/hops; membership and multicast routing are still required.

## 18. Mastery Checklist

Before moving on to the next UDP topic, answer these yourself:

- [ ] How do unicast, broadcast, and multicast differ in receiver set?
- [ ] How do you calculate the broadcast address from an IPv4 subnet?
- [ ] How do limited broadcast and directed broadcast differ?
- [ ] Why do broadcasts normally not cross routers or VLANs?
- [ ] What mechanism does IPv6 use instead of broadcast?
- [ ] What do the prefix and scope in an IPv6 multicast address indicate?
- [ ] What are `ff02::1`, `ff02::2`, and solicited-node multicast used for?
- [ ] What information do IGMP and MLD manage?
- [ ] How does IGMP/MLD snooping help switches distribute multicast?
- [ ] Why does multicast across multiple subnets require multicast routing?
- [ ] How must sender and receiver configure sockets for IPv4 UDP broadcast and IPv6 multicast?
- [ ] How can packet captures distinguish scope, membership, firewall, and application errors?

You have mastered this topic when you can accurately calculate IPv4 broadcasts, explain IPv6 multicast scopes, configure UDP sockets properly, and diagnose why datagrams reach only certain hosts or work only within a single link.

## Key Terms

| Term | Meaning |
|---|---|
| Broadcast | Sending to all hosts within a defined broadcast domain or subnet |
| Limited broadcast | IPv4 address `255.255.255.255`, meaningful only on the local link |
| Directed broadcast | Address with all host bits set to 1 for a specific IPv4 subnet |
| Broadcast domain | Layer 2 scope within which broadcast frames are forwarded |
| Multicast | Sending to a group of receivers that joined or are configured to receive the group |
| IPv6 multicast | Addresses with prefix `FF00::/8`; IPv6 uses multicast instead of broadcast |
| Scope | Field in an IPv6 multicast address limiting packet propagation range |
| All-nodes group | IPv6 group `ff02::1`, all nodes on the link |
| Solicited-node multicast | IPv6 group formed from the low 24 bits of a unicast/anycast address, used in Neighbor Discovery |
| IGMP | Protocol managing IPv4 multicast membership |
| MLD | Protocol managing IPv6 multicast listener membership |
| Snooping | Switch observing IGMP/MLD to forward multicast only to ports with receivers |
| Multicast routing | Router mechanism distributing multicast across multiple subnets |
| Hop Limit / TTL | Field limiting hop count of an IPv6/IPv4 packet |
