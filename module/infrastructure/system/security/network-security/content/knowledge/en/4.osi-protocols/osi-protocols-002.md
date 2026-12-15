# The Network Layer (Layer 3) in the OSI Model: IP Addressing, Routing, and Network Security

## 1. What Problem Does the Network Layer Solve?

Within a LAN, the Data Link Layer (Layer 2) can deliver **frames** between devices on the same link. However, when a computer needs to reach a server on a **different network**, MAC addresses and local switching are no longer enough. A mechanism is needed to identify the destination network, select paths across routers, and forward data across multiple links. That is the core role of the **Network Layer (Layer 3, L3)**.

Within the **SECURITY_NETWORK_SECURITY** course, understanding the Network Layer helps analyze traffic and determine where to apply controls such as network segmentation, secure routing, firewalls, anti-IP spoofing, IDS/IPS, monitoring, and securing connections between internal networks and the Internet or cloud infrastructure.

After this lesson, you will be able to:

- Distinguish IP addresses from MAC addresses, IP packets from frames, and the role of L3 compared to L2/L4.
- Explain how subnets, routing tables, next hops, and TTL/Hop Limit govern packet paths.
- Identify the roles of IPv4, IPv6, ICMP/ICMPv6, and supporting packet-forwarding mechanisms.
- Read basic path-diagnostic commands and correlate their output with common outages or security risks.

## 2. Position of the Network Layer in the OSI Model

| Layer | Common Data Unit | Related Responsibilities |
| --- | --- | --- |
| L4 — Transport | Segment (TCP), datagram (UDP) | Service ports, connections, end-to-end delivery |
| **L3 — Network** | **Packet / IP packet** | Logical addressing, path selection, forwarding across networks |
| L2 — Data Link | Frame | Single-link delivery, MAC addresses, VLANs |
| L1 — Physical | Bit | Signal transmission over copper, radio, or fiber |

When Host A sends data to Host B, application data moves down the protocol stack. TCP/UDP creates the L4 unit; IP encapsulates it into a packet; L2 places the packet into a frame suited to the active link. Each router along the path strips the incoming L2 encapsulation, inspects the IP header to pick the next hop, and wraps the packet in a **new L2 frame** for the next segment.

```mermaid
flowchart LR
    A[Host A\n192.0.2.10] -->|Ethernet frame\ncontaining IP packet| R1[Router R1]
    R1 -->|Next-link frame\ncontaining IP packet| R2[Router R2]
    R2 -->|New Ethernet frame\ncontaining IP packet| B[Host B\n198.51.100.20]
```

Key points to remember:

- **MAC addresses** identify interfaces on an L2 link; source/destination MACs normally change at every router hop.
- **Source/destination IP addresses** identify L3 endpoints; in normal routing they remain unchanged across the path. NAT is an intentional exception that rewrites part of the IP header (and often L4 info).
- **Routers** decide where to forward packets next; **L2 switches** primarily decide where to forward frames within an L2 domain.
- IP provides *best-effort* packet delivery: it does not natively guarantee arrival, ordering, or retransmission on loss. End-to-end reliability, when needed, is provided by upper layers like TCP.

> The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` used in this lesson are documentation address blocks. Do not use them as real public Internet addresses.

## 3. Core Functions of Layer 3

### 3.1. Logical Addressing and Subnetting

IP specifies a **source address**, **destination address**, and **network prefix**. An IP address does not replace a MAC address; it determines whether the destination resides on the local network or must be sent to a router.

In IPv4, addresses are **32 bits**; for example, `192.0.2.10/24` uses the first 24 bits to describe the network prefix `192.0.2.0/24`. Another device at `198.51.100.20/24` lies outside that prefix, so Host A must use an appropriate route, typically via its default gateway.

In IPv6, addresses are **128 bits**; for example, `2001:db8:10:1::10/64` belongs to prefix `2001:db8:10:1::/64`. IPv6 uses a different header structure and neighbor discovery mechanism than IPv4; having an IPv6 address **does not** mean every IPv6 network can reach that device.

| Concept | Meaning | Example |
| --- | --- | --- |
| Host IP | Logical identity of an interface on a network | `192.0.2.10` |
| Prefix/CIDR | Bits defining the address set of a network | `192.0.2.0/24` |
| Default gateway | Router forwarding packets to external networks when needed | `192.0.2.1` |
| Next hop | Address of the next router along the chosen path | `192.0.2.1` |
| Default route | Route matched when no more-specific route exists | `0.0.0.0/0`, `::/0` |

### 3.2. Routing vs. Forwarding

Two related but distinct concepts:

- **Routing:** discovering and maintaining route information via static configuration or routing protocols, organized into a routing table.
- **Forwarding:** processing individual packets through a router, looking up a matching route, and sending each packet out the corresponding interface/next hop.

Routers typically select routes using **longest prefix match**: among routes matching the destination IP, the one with the longest (most specific) prefix wins. After selecting the matching prefix, choosing among multiple candidates with the same prefix depends on route source, metric, policy, and device implementation.

Example routing table:

| Destination Prefix | Forwarding Direction | Meaning |
| --- | --- | --- |
| `192.0.2.0/24` | Directly out `eth0` | Directly attached network |
| `198.51.100.0/24` | Via `192.0.2.254` | Route to server network |
| `0.0.0.0/0` | Via `192.0.2.1` | Default route |

If the router receives a packet for `198.51.100.20`, it selects `198.51.100.0/24` instead of the default route. For `203.0.113.50`, lacking a more specific route, it uses `0.0.0.0/0`.

**Having no valid route** usually causes the packet to be dropped; the device may return ICMP Destination Unreachable depending on configuration and filtering policies. Having a route also does not guarantee the service works: return paths, ACLs, firewalls, or the target host may still block the connection.

### 3.3. Preventing Infinite Packet Loops

The **TTL (Time To Live)** field in IPv4 or **Hop Limit** in IPv6 is decremented when a router forwards a packet. When the value is exhausted, the router drops the packet and can typically send ICMP Time Exceeded back to the source. This behavior underlies how `traceroute` discovers intermediate hops.

In practice, TTL/Hop Limit counts forwarding hops, not seconds of lifetime. It helps stop routing loops, but **does not** authenticate the packet's source or protect its payload.

### 3.4. Packet Size Handling and MTU

**MTU (Maximum Transmission Unit)** is the largest packet size a link can carry at that layer; on Ethernet, the IP MTU is commonly **1500 bytes**. If an IP packet exceeds a path link's MTU:

- **IPv4:** routers may fragment the packet when permitted; if the *Don't Fragment* (DF) flag is set and the packet is too large, the router drops it and may send an ICMP fragmentation-needed message with the next-hop MTU.
- **IPv6:** routers **do not** fragment packets in transit. A router sends **ICMPv6 Packet Too Big** so the sender adjusts packet size; if fragmentation is needed, the sender uses a Fragment extension header.

**Path MTU Discovery (PMTUD)** determines the maximum transmittable size across the entire path. Blindly blocking all ICMP/ICMPv6 can cause connections to hang or fail to transfer large payloads. Network security policies must permit essential error messages while rate-limiting and monitoring anomalous traffic.

## 4. Related Protocols and Mechanisms

| Component | Function | Boundary to Understand |
| --- | --- | --- |
| **IPv4 / IPv6** | Addressing and internetwork packet transport | Core of L3 |
| **ICMP / ICMPv6** | Error reporting, diagnostics, and control functions | Not synonymous with just `ping` |
| **IGMP** | Manages IPv4 multicast group membership on local networks | Related to multicast delivery |
| **Neighbor Discovery (ND)** | Router/neighbor discovery and L2 address resolution in IPv6 | Built on ICMPv6; directly affects L2/L3 security |
| **ARP** | Resolves MAC for an IPv4 address on the same link | Helper protocol at the L2/L3 boundary, not an IPv4 packet |
| **OSPF / IS-IS / BGP** | Exchanges route info between routers/networks | Routing control protocols; do not assume all their messages are plain L3 IP data. BGP runs over TCP. |
| **IPsec** | Cryptographically protects IP traffic at the network layer | Commonly used for site-to-site or host-to-host VPNs |

### 4.1. Key IPv4 and IPv6 Header Fields to Inspect

| Attribute | IPv4 | IPv6 |
| --- | --- | --- |
| Address length | 32 bits | 128 bits |
| Base header size | Minimum 20 bytes; may include options | Fixed 40 bytes; may use extension headers |
| Addresses | Source / Destination Address | Source / Destination Address |
| Hop limit | TTL | Hop Limit |
| Next protocol | Protocol | Next Header |
| Fragmentation | Identification, Flags, Fragment Offset fields | Sender uses Fragment extension header when needed |
| Header checksum | Present, covers IPv4 header | No checksum in base IPv6 header |
| QoS / classification | DSCP, ECN | Traffic Class; plus Flow Label |

IPv6 addresses many limitations of the IPv4 address space, but **does not automatically encrypt** or **automatically protect** all traffic. Both IPv4 and IPv6 require access controls, monitoring, and proper configuration.

### 4.2. ICMP Is a Vital Operational Signal

Important messages to recognize:

- **Echo Request / Echo Reply:** commonly used by `ping` to test destination reachability.
- **Destination Unreachable:** reports undeliverability due to missing routes or administrative blocks (case dependent).
- **Time Exceeded:** triggered when TTL/Hop Limit expires; useful for `traceroute`.
- **Packet Too Big (ICMPv6)** and IPv4 fragmentation-needed messages: support Path MTU Discovery.
- **Router Solicitation / Advertisement, Neighbor Solicitation / Advertisement (ICMPv6):** support IPv6 Neighbor Discovery and address autoconfiguration.

Getting no reply to `ping` **does not prove** a host is down: the host or a firewall may drop Echo Replies while TCP/UDP services work normally. Conversely, successful `ping` does not prove application service ports are open.

## 5. End-to-End Example: An IP Packet Leaving the LAN

Suppose Host A has address `192.0.2.10/24`, gateway `192.0.2.1`, and needs to reach Host B at `198.51.100.20` on TCP port 443.

```text
Host A                    Router/Gateway                  Host B
192.0.2.10/24              192.0.2.1                  198.51.100.20
     |                          |                            |
     |-- IP pkt src A, dst B -->|                            |
     |   Frame dst MAC gateway  |                            |
     |                          |-- Route selected to B ---->|
     |                          |   New L2 frame next hop    |
     |                          |   TTL decremented          |
     |<----------------- Return path needs valid route ------|
```

Detailed sequence:

1. **Determine target network.** A compares `198.51.100.20` with its local prefix `192.0.2.0/24` and determines B is off-link.
2. **Select next hop.** A checks its routing table, typically choosing gateway `192.0.2.1` via the default route.
3. **Resolve L2 address.** On Ethernet/IPv4, A uses ARP to learn the gateway's MAC if not cached. In IPv6, Neighbor Discovery performs the equivalent step.
4. **Encapsulate and send.** The IP header has source `192.0.2.10` and destination `198.51.100.20`; the TCP header has destination port `443`. The Ethernet frame's destination MAC is the **gateway's MAC**, not B's MAC.
5. **Router forwarding.** The router receives the frame, inspects the IP packet, decrements TTL, queries its forwarding table, picks the next hop, and re-encapsulates at L2 for the egress interface. ACLs, firewalls, or other devices along the path may block or log it.
6. **Host B processes data.** If the packet arrives and the service accepts connections, B handles it at L4/L7. Bidirectional communication only succeeds if the **return path** is valid and permitted by policies in both directions.

If **NAT/PAT** exists at the network edge, private source addresses or ports may be translated. You must identify NAT points when correlating logs across the sender, edge router, firewall, and receiver.

**Three easily confused failures:**

| Symptom | Possible L3 or L3-adjacent Cause | Verification Step |
| --- | --- | --- |
| Can reach subnet peers but not the Internet | Missing default gateway, routing error, NAT, or block policy | Check IP/prefix, route table, gateway, firewall logs |
| Can reach some IPs but not a specific network | Missing/wrong specific route, ACL, asymmetric return route | Inspect longest-prefix match and bidirectional routing tables |
| Small packets work, large transfers hang | Broken MTU/PMTUD, essential ICMP filtered, or tunnel overhead | Check Path MTU and relevant ICMP messages |

## 6. Routing in Enterprise and Cloud Networks

In multi-subnet environments, simply setting a default gateway is insufficient for reliable operation. Common mechanisms include:

**Static routes:** explicitly configured by administrators. Easy to understand and suitable for stable paths, but require manual updates when topology changes.

**Dynamic routing:** routers exchange topology and reachability information. OSPF or IS-IS are commonly used within an administrative domain; BGP is widely used between autonomous systems and in many large network architectures. Route learning and advertisement must be constrained to avoid misrouting or route leaks.

**Segmentation and VRF:** separates routing scopes between network groups, reducing lateral movement when combined with firewall/ACL policies. VLANs divide L2 domains; **VLANs do not automatically block traffic between subnets** if a router or L3 switch performs inter-VLAN routing.

**Cloud networking:** subnets, route tables, virtual gateways, security groups, network ACLs, and VPN/peering/tunnels all participate in packet paths. Names and enforcement points differ by provider, so consistently verify **forward routes, return routes, allow rules, NAT, and post-translation addresses**.

## 7. Protecting Layer 3 in Network Security

Network Layer security analysis asks: *Who may send packets from which prefix, along which path, to which prefix, using which protocol, and where are controls observing or blocking traffic?*

| Threat or Misconfiguration | Impact | Related Controls |
| --- | --- | --- |
| **IP spoofing** | Hides true source, enables reflection attacks or bypasses naive checks | Ingress/egress source filtering (BCP 38), uRPF where topology permits |
| **Route hijack / route leak** | Diverts packets onto wrong paths, causing outages or interception | Prefix filters, advertisement limits, session/protocol authentication; RPKI/ROV for BGP origin validation |
| **Weak segmentation** | Expands access scope and lateral movement | Separate subnets/VRFs, place ACLs/firewalls between trust zones, enforce least privilege |
| **Over-aggressive ICMP/ICMPv6 filtering** | Hinders troubleshooting, breaks PMTUD or IPv6 Neighbor Discovery | Allow required message types by scope, monitor and rate-limit appropriately |
| **Rogue IPv6 Router Advertisement** | Hosts receive false gateway/prefix info, risking traffic redirection | Control physical port access, RA Guard on access switches where appropriate, monitor ND |
| **L3 packet flooding / DDoS** | Exhausts bandwidth, router CPU, or control plane | Layered DDoS mitigation, edge filtering, rate limiting, control-plane policing, telemetry |
| **Malformed fragments / MTU issues** | Complicates inspection, hurts performance, or creates blind spots | Consistent fragment handling policies, ICMP/MTU monitoring, proper security appliance tuning |

### 7.1. Distinguishing Control Layers

- **Routers/route tables** determine forwarding paths; having a route entry does not imply access permission.
- **L3/L4 ACLs** typically evaluate source/destination IP, protocol, and sometimes TCP/UDP ports, permitting or denying per rule.
- **Stateful firewalls** track connection/flow state to allow new flows and corresponding return traffic; firewalls must sit in the actual packet path.
- **IDS/IPS** inspect traffic or events to detect/block suspicious activity per deployment capabilities. Path changes or encryption can alter visibility.
- **IPsec VPNs** protect confidentiality and integrity of IP traffic inside a tunnel; building a tunnel **does not replace** access control between connected networks.

### 7.2. Checklist for Reviewing an Internetwork Flow

When evaluating `client -> service` across multiple network zones, verify in order:

1. Actual IP/prefix and interfaces of both endpoints, including both IPv4 and IPv6 in dual-stack setups.
2. Default gateway and specific routes at each routing hop; confirm the real next hop.
3. Return path; check for multipath, asymmetric routing, and stateful firewall traversal.
4. Any NAT, tunnel, or VPN locations; document pre- and post-translation addresses and ports.
5. ACLs, security groups, network ACLs, and firewall policies across every zone in both request and response directions.
6. Essential ICMP for diagnostics/PMTUD and physical/virtual/tunnel MTUs.
7. Logs/flow telemetry at key hops; correlate source/destination IPs, protocol, timestamps, and allow/deny decisions.

## 8. Hands-on Layer 3 Observation on Linux

The following commands are for **observation and diagnosis**. Interface names vary by machine; output reflects live system state and will not necessarily match examples below.

```bash
# IPv4/IPv6 addresses on interfaces
ip -br address

# Active routing tables
ip route
ip -6 route

# Route the kernel intends to use for a specific IP
ip route get 198.51.100.20

# L2 neighbor mappings: ARP (IPv4) / ND (IPv6)
ip neigh show
ip -6 neigh show

# Test ICMP reachability
ping -c 3 192.0.2.1

# Observe intermediate hops (requires traceroute installed)
traceroute -n 198.51.100.20

# Observe path MTU hints (if tracepath is available)
tracepath -n 198.51.100.20
```

Sample `ip route` output:

```text
default via 192.0.2.1 dev eth0
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
```

Interpretation: the kernel knows `192.0.2.0/24` is directly reachable on `eth0`; other IPv4 destinations go to gateway `192.0.2.1` when no more-specific route matches. `ip route get` verifies the host's own routing decision for a given destination IP.

If permitted in a lab environment with proper privileges, you can observe ICMP/ICMPv6 via packet capture:

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

When reading captures, check source/destination IPs, TTL/Hop Limit, protocol, and ICMP type. `tcpdump` only sees traffic traversing the selected interface; it cannot see all traffic on a network merely because devices share a subnet.

### Reasoning Exercise

A host has IP `192.0.2.10/24` and default gateway `192.0.2.1`. Its routing table also includes `198.51.100.0/24 via 192.0.2.254`.

1. Which router does the host use to send to `192.0.2.40`?
2. Which next hop does it use for `198.51.100.20`, and why?
3. Which next hop does it use for `203.0.113.8`?
4. Why is fixing the outbound route on the host insufficient if return packets cannot come back?

**Answers:** (1) The target is on the directly attached network, so the host sends locally over the link without a router. (2) Via `192.0.2.254` because `/24` is more specific than `/0`. (3) Via default gateway `192.0.2.1`. (4) Because two-way communication also depends on the return route, filters, NAT, and connection state along the return path.

## 9. Misconceptions to Avoid

- **"Same VLAN means same subnet."** VLANs and subnets are often paired in design, but they live at different layers; actual configuration defines their relationship.
- **"A router having a route means the firewall permits it."** A route only provides reachability; security policies can still deny packets at any enforcement point.
- **"IPv6 is inherently secure because it doesn't need NAT."** NAT is not a firewall; IPv6 still requires segmentation, access policies, and Neighbor Discovery protection.
- **"Blocking all ICMP is safe."** Doing so can break PMTUD, disrupt IPv6 operations, and blind diagnostics.
- **"If ping fails, IP cannot reach the host."** Echo messages alone may be filtered, or an intermediate hop may not respond to traceroute while still forwarding data.
- **"A larger TTL makes a connection more secure."** TTL only bounds hop count to prevent loops; it provides neither authentication nor encryption.

## 10. Summary and Self-Check Questions

The Network Layer enables data to **travel from one network to another**. IP/prefix, next hop, routing, TTL/Hop Limit, MTU, and ICMP must be understood together to diagnose packet flows accurately. In security work, connect these fundamentals to segmentation, bidirectional routing, firewalls/ACLs, VPNs, anti-spoofing, and live traffic observation.

Self-check before moving on:

1. When an IP packet passes through an Ethernet router, what changes at L2 and what normally stays unchanged at L3?
2. If both `10.0.0.0/8` and `10.10.0.0/16` exist, which route matches a packet to `10.10.5.7` first?
3. Why is ICMPv6 Packet Too Big especially critical in IPv6?
4. A TCP connection fails even though `ping` through the gateway succeeds: what additional places on the forward and return paths should you check?

**Answer hints:** (1) L2 MAC addresses and frames change per hop; source/destination IPs normally stay intact unless NAT occurs. (2) The `/16` route. (3) IPv6 routers do not fragment, so the sender must learn the Path MTU to shrink packet sizes. (4) Forward and return routes, ACLs/firewalls, NAT, service port and status, MTU/PMTUD, and logs at enforcement points.

### Standards for Further Reference

- **RFC 791:** Internet Protocol (IPv4).
- **RFC 8200:** Internet Protocol, Version 6 (IPv6) Specification.
- **RFC 792 / RFC 4443:** ICMP for IPv4 / ICMPv6.
- **RFC 4861:** Neighbor Discovery for IP version 6.
- **RFC 8201:** Path MTU Discovery for IP version 6.
- **BCP 38 (RFC 2827):** Network Ingress Filtering to defeat denial-of-service attacks employing IP source address spoofing.
