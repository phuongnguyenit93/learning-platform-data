# Unicast, Broadcast, and Multicast

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish unicast, broadcast, and multicast by recipient scope.
- Explain how UDP sends datagrams to a single host, all hosts in an IPv4 broadcast domain, or a multicast group.
- Recognize an important limitation: IPv6 has no broadcast and uses multicast for many network-discovery functions.
- Describe the roles of IP addresses, UDP ports, IGMP/MLD, and multicast routers.
- Configure a UDP socket to receive broadcast traffic or join a multicast group at a basic level.
- Diagnose why datagrams fail to reach an application by checking addresses, ports, interfaces, memberships, and network policies.

## 1. Three Ways to Distribute Datagrams

UDP sends each datagram independently. The destination IP address determines network-layer delivery scope; the destination UDP port enables the operating system to deliver the datagram to the right socket on the receiving host.

The three common delivery types are:

- **Unicast:** one source sends to one specific destination host address.
- **Broadcast:** one IPv4 source sends to all hosts within a broadcast domain.
- **Multicast:** one source sends to a group address; hosts that joined the group and receive forwarded traffic from the network receive the datagram.

~~~mermaid
flowchart TD
    S[UDP sender]
    S --> U[Unicast: one host address]
    S --> B[IPv4 Broadcast: broadcast domain]
    S --> M[Multicast: group address]
    U --> H1[Destination host]
    B --> H2[Host A]
    B --> H3[Host B]
    B --> H4[Host C]
    M --> H5[Host that joined group]
    M --> H6[Another host in group]
~~~

These are network-layer distribution modes. UDP does not manage recipient lists itself, does not confirm that each host received a datagram, and does not guarantee exactly-once delivery. Datagrams can be lost, duplicated, or arrive out of order.

## 2. Unicast: One Source to One Host

Unicast is the most common communication mode. The sender sets a single host's IP address as the destination and sends datagrams to the UDP port an application on that host is listening on.

For example, an application sends telemetry data to `192.0.2.25:5000`. Routers forward the packet according to unicast routing tables; when the packet arrives at the destination host, the IP layer passes the UDP payload to the socket matching the address/port and socket state.

Characteristics:

- Each datagram has a single unicast destination address.
- Other hosts do not receive the datagram merely because they share the same LAN.
- Works with either IPv4 or IPv6 unicast addresses.
- Routers forward packets via standard unicast routing.

A UDP socket can be used in connectionless fashion: specifying the destination address on every send, such as `sendto()`. An application can also call `connect()` on a UDP socket to set a default peer and filter incoming datagrams to that peer. UDP `connect()` performs no TCP handshake and creates no automatic ACK/retransmission mechanism.

## 3. Broadcast in IPv4

IPv4 broadcast sends datagrams to all hosts within a broadcast domain. Hosts in that domain can receive the packet if their interfaces, firewalls, and sockets are configured appropriately.

### Two Common Broadcast Address Forms

- **Limited broadcast:** `255.255.255.255`. This address is used only on the local link and is not forwarded by routers.
- **Directed broadcast:** an address where all host bits of a specific subnet are 1. For example, for subnet `192.0.2.0/24`, the directed broadcast is `192.0.2.255`. Routers can be configured not to forward directed broadcasts; many networks disable this capability to reduce traffic-amplification risks and attacks.

Broadcast is not a way to send to every machine on the Internet. Routers normally do not forward limited broadcasts; directed broadcasts are also commonly blocked by network configuration and security recommendations.

### Sending Broadcast from a UDP Socket

Applications sending IPv4 broadcast traffic normally must enable the `SO_BROADCAST` option on the socket. Python example:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.sendto(b"discovery", ("255.255.255.255", 5000))
sock.close()
~~~

This example uses limited broadcast and UDP port `5000`. The operating system, interface, firewall, and network policies still govern whether the packet can be sent and received. On multi-homed hosts, real applications may need to bind or select the right interface.

### Receiving Broadcast

The receiver typically binds a UDP socket to the destination port, optionally binding the wildcard address (`0.0.0.0`) to accept datagrams sent to matching local IPv4 addresses per OS rules. Applications must also consider `SO_REUSEADDR`/`SO_REUSEPORT` if multiple processes need to bind the same port; datagram-sharing behavior differs across operating systems.

## 4. Multicast: Sending to a Group of Recipients

Multicast uses an IP address representing a group. The sender sends one datagram to the group address; hosts wishing to receive must join the group on an interface. Multicast routers can forward packets to networks with group members, depending on configuration and multicast routing protocols.

Multicast differs from broadcast in that receivers actively join the group. A host that has not joined the group normally does not need to receive that multicast traffic at the IP layer, although switches or network appliances may have their own handling for LAN multicast.

### IPv4 Multicast Addresses

IPv4 multicast addresses lie in the `224.0.0.0/4` range (from `224.0.0.0` to `239.255.255.255`). Some groups have special scopes or purposes:

- `224.0.0.0/24`: link-local multicast groups reserved for on-link control protocols; routers do not forward packets in this scope.
- `239.0.0.0/8`: administratively scoped range, commonly used within an organization or administrative domain.
- Other groups may be allocated to specific protocols or applications; do not pick arbitrary addresses without checking multicast addressing plans.

### IPv6 Multicast Addresses

IPv6 has no broadcast. Functions requiring delivery to multiple hosts use multicast. IPv6 multicast addresses carry prefix `FF00::/8`; scope bits define the scope such as interface-local, link-local, realm-local, admin-local, site-local, or global per IPv6 specifications.

For example, `FF02::1` is the all-nodes link-local group: IPv6 nodes on the link join this group. `FF02::2` is the all-routers link-local group. These are predefined groups, not arbitrary addresses for general applications.

~~~mermaid
flowchart LR
    S[Sender] --> G[Multicast group address G]
    G --> R1[Router / network with membership]
    R1 --> A[Receiver A joined G]
    R1 --> B[Receiver B joined G]
    R1 -.-> X[Host not joined to G]
~~~

Multicast does not automatically mean routers will deliver packets to every network containing a receiver. The network must support and configure multicast routing; within a LAN, switches can use IGMP snooping or MLD snooping to optimize Layer 2 forwarding.

## 5. Membership: IGMP and MLD

Hosts join or leave multicast groups via IP-layer membership mechanisms:

- **IGMP (Internet Group Management Protocol):** manages IPv4 multicast membership between hosts and routers on a link.
- **MLD (Multicast Listener Discovery):** the equivalent mechanism for IPv6, using ICMPv6.

Applications typically ask the operating system to join a group via a socket option. The OS then handles the required membership messages. Multicast routers use membership information to decide whether to forward that group's traffic onto the link.

IGMP/MLD manage which groups a host wants to receive; they do not construct full multicast paths across routers on their own. For multicast to traverse multiple networks, the infrastructure needs multicast routing protocols and proper configuration.

### Joining an IPv4 Multicast Group in Python

Example receiver joining group `239.1.2.3` on the default interface:

~~~python
import socket
import struct

group = "239.1.2.3"
port = 5000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("", port))

membership = struct.pack(
    "=4s4s",
    socket.inet_aton(group),
    socket.inet_aton("0.0.0.0"),  # default interface
)
sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)

data, sender = sock.recvfrom(65535)
print(sender, data)
~~~

This is a minimal example. On a host with multiple interfaces, specify the IPv4 address of the intended interface instead of `0.0.0.0`. Production applications must handle receive loops, timeouts, errors, and leaving the group on exit. `SO_REUSEADDR` and how packets are distributed across multiple sockets bound to the same port depend on the operating system.

### Leaving a Group

Applications can request to leave a group using the corresponding option such as `IP_DROP_MEMBERSHIP` on IPv4 or `IPV6_LEAVE_GROUP` on IPv6. When no listeners remain on an interface for that group, the OS can update membership with the network.

## 6. Source-Specific and Any-Source Multicast

A multicast group can be received under two models:

- **Any-Source Multicast (ASM):** receivers join a group and can receive from any sender transmitting to that group, subject to network policy.
- **Source-Specific Multicast (SSM):** receivers want traffic only from a specific source to a specific group. This reduces unwanted traffic and clearly identifies the source.

In IPv4, the SSM range is reserved in `232.0.0.0/8`. For IPv6, SSM addresses follow IPv6 multicast allocations, typically using prefix `FF3x::/32` with subsequent fields specifying scope and group. Exact addressing and API details depend on protocol/implementation.

IGMPv3 and MLDv2 support source filtering, allowing receivers to express inclusion or exclusion of specific sources. ASM/SSM are membership and distribution models; UDP payloads remain independent datagrams with no reliability guarantees.

## 7. Comparing Unicast, Broadcast, and Multicast

| Criterion | Unicast | IPv4 Broadcast | Multicast |
|---|---|---|---|
| Destination address | One host | All hosts in broadcast domain | One group address |
| Must receiver subscribe? | No group membership needed | No; hosts in broadcast domain can receive with a matching socket | Yes; host joins group on interface |
| IPv4 | Yes | Yes | Yes |
| IPv6 | Yes | No broadcast | Yes |
| Scope across routers | Follows unicast routing | Limited broadcast not forwarded; directed broadcast usually disabled | Requires multicast routing and proper config to cross networks |
| Network load | Usually one flow to one host | May force every host in domain to process packets | Can distribute efficiently to interested receivers |
| Example | Sending logs to one collector | Service discovery in a small LAN | Streaming internal audio/video or market data to subscribers |

Multicast saves bandwidth when many receivers need identical content, but it is more complex to design and operate than unicast. If each receiver needs distinct content or receiver counts are small, unicast may be a better fit.

## 8. UDP Ports and How the OS Delivers Datagrams

The IP address identifies the target host or group; the UDP port identifies the receiving application/socket on the host. A multicast packet addressed to group `239.1.2.3` and port `5000` is delivered to a matching socket only if the host has joined the group on the relevant interface and the socket is bound to the proper port/address per OS rules.

With broadcast, the receiver typically binds the destination UDP port and may bind a wildcard address to receive packets on local interfaces. With multicast, the receiver must also join the right group and interface. Whether to bind the group address or wildcard and how ports are shared depend on the API/OS.

Checklist items:

- Did the sender transmit to the right group/broadcast address and destination port?
- Is the receiver bound to the right UDP port?
- Did the receiver join the right multicast group on the right interface?
- Does the host have multiple NICs, VLANs, or routes sending packets out another interface?
- Does the firewall allow UDP to the corresponding port and address?
- Do switches have IGMP/MLD snooping and routers have proper multicast routing?

## 9. TTL, Hop Limit, and Traffic Scope

IPv4 multicast/broadcast and IPv6 multicast must be scope-limited to avoid unintended propagation:

- IPv4 uses TTL in the IP header to limit hop counts. For multicast, applications typically set a TTL matching the intended distribution scope.
- IPv6 uses Hop Limit. IPv6 multicast addresses also encode scope directly inside the address, such as link-local or global.
- IPv4 broadcast is confined to the broadcast domain; routers do not forward limited broadcasts.
- Link-local multicast such as IPv4 `224.0.0.0/24` and IPv6 `FF02::/16` are not forwarded off-link by routers.

TTL/Hop Limit are not authentication or access-control mechanisms. Firewalls, ACLs, multicast routing, and membership controls must still be configured properly. Never set a larger TTL or wider scope than needed just to "be sure" packets arrive.

## 10. Reliability and Load in UDP One-to-Many Delivery

UDP provides no built-in ACKs, retransmission, datagram reordering, or congestion control. Therefore, when sending broadcast or multicast:

- Some receivers may receive datagrams while others miss them.
- The sender does not automatically know exactly which receivers got the data.
- Datagrams can arrive duplicated or out of order.
- A slow receiver does not automatically slow down the sender.
- If acknowledgments, retransmissions, or rate regulation are needed, the application must design an auxiliary protocol.

For example, a multicast telemetry system can attach sequence numbers to each message so receivers detect gaps. Receivers can request snapshots or backfill over a separate unicast channel. With broadcast discovery, applications can switch to unicast request/response once the service is discovered.

Never transmit broadcast or multicast at high frequency without evaluating host counts, datagram sizes, and network capacity. Broadcast can force every host in the broadcast domain to inspect packets even when applications do not care about the payload. Multicast can also generate heavy load if group memberships or routing are overly broad.

## 11. Diagnostics with Wireshark and OS Tools

Useful Wireshark display filters:

| Filter | Purpose |
|---|---|
| `udp` | Display UDP datagrams. |
| `ip.dst == 255.255.255.255` | Find IPv4 limited broadcast. |
| `ip.dst == 192.0.2.255` | Example finding directed broadcast for the `/24` subnet. |
| `ip.dst == 239.1.2.3` | Find traffic to a specific IPv4 multicast group. |
| `ipv6.dst == ff02::1` | Find IPv6 multicast to the all-nodes link-local group. |
| `udp.port == 5000` | Find UDP with source or destination port 5000. |

The directed broadcast address in the example applies only to subnet `192.0.2.0/24`; compute the broadcast address from the actual network prefix. Filter names may vary by Wireshark version; you can select a packet and inspect the Destination Address field directly.

On Linux, these commands show addresses, routes, and multicast memberships:

~~~bash
ip address show
ip route show
ip maddr show
~~~

`ip maddr show` displays multicast addresses joined by interfaces at the host level; detailed IGMP/MLD and network state may require other tools or administrator privileges. On Windows, you can use `ipconfig /all` to inspect interfaces and `netsh interface ip show joins` on supported versions to view IPv4 multicast group memberships.

Isolation workflow:

1. Capture packets at the sender to confirm the right destination IP, UDP port, and egress interface.
2. Capture packets at the receiver to determine whether packets reach the host.
3. For multicast, confirm the receiver joined the right group on the receiving interface and check IGMP/MLD membership.
4. Check VLANs, switch snooping, multicast routers, TTL/Hop Limit, and ACLs/firewalls.
5. Verify the socket is bound to the right port and matching address; verify the application reads datagrams.
6. If packets reach the host yet not the application, check host firewall, socket reuse, namespaces/containers, and process status.

## 12. Common Misconceptions

- **"Broadcast sends to every host on the Internet."** IPv4 broadcast is confined to a broadcast domain; routers do not forward limited broadcasts and usually disable directed broadcasts.
- **"IPv6 has broadcast just like IPv4."** IPv6 has no broadcast; multicast handles multi-node delivery functions.
- **"Simply sending to a multicast address makes every network forward the packet."** Receivers must join the group and the infrastructure must support appropriate multicast membership/routing.
- **"Joining a multicast group is a UDP connection."** Membership only registers group reception at the IP layer; UDP remains connectionless datagrams.
- **"UDP multicast guarantees every member gets the exact same data."** UDP has no built-in ACK/retransmission; each receiver may experience different packet loss.
- **"The UDP port identifies the multicast group."** The destination IP address identifies the group; the UDP port selects the receiving socket/application on the host.
- **"TTL or Hop Limit replaces a firewall."** They restrict hop count/scope, do not authenticate senders, and do not replace ACLs or access policies.

## Key Takeaways

Unicast sends to one host; IPv4 broadcast sends to all hosts in a broadcast domain; multicast sends to a group that receivers actively join. IPv6 has no broadcast and uses multicast for corresponding roles. IGMP manages IPv4 membership, MLD manages IPv6 membership; crossing routers requires multicast routing infrastructure. The IP address identifies the host/group, whereas the UDP port selects the receiving socket. UDP guarantees neither reliability nor ordering for any delivery mode, so applications need sequence numbers, unicast replies, or custom recovery mechanisms when business requirements demand them.
