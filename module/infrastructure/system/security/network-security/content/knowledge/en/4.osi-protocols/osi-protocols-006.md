# IP Packet: Structure, Forwarding, and Security Significance

In the OSI model, **IP (Internet Protocol)** operates at **Layer 3 — Network**. Its protocol data unit is commonly called an **IP packet** or **IP datagram**. This is the unit routers inspect to decide which network to forward traffic toward. In the **SECURITY_NETWORK_SECURITY** course, accurately understanding IP packets is foundational for traffic analysis, network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, and securing Wi-Fi or cloud connectivity.

After this lesson, learners will be able to:

- Distinguish an IP packet from an Ethernet frame, TCP segment, and UDP datagram.
- Read key fields in IPv4 and IPv6 headers and infer their functions.
- Explain packet traversal through routers, MTU, fragmentation, and Path MTU Discovery.
- Recognize risks such as source IP spoofing, IDS evasion via fragmentation, and misconfigured ICMP filtering.
- Inspect packets using Wireshark/tcpdump to validate network hypotheses.

## 1. Where Does the IP Packet Sit in Encapsulation?

An application creates data; TCP or UDP (Layer 4) adds transport metadata; IP (Layer 3) prepends a header containing source/destination IP addresses and forwarding fields; link-layer technologies such as Ethernet or Wi-Fi (Layer 2) wrap the IP packet in a frame for single-link transmission.

~~~text
Application data
      ↓
[ TCP header | Application data ]               ← TCP segment
      ↓
[ IP header | TCP segment ]                     ← IP packet
      ↓
[ Ethernet header | IP packet | Ethernet FCS ]  ← Ethernet frame
      ↓
Bits transmitted over the physical medium
~~~

With UDP, the inner payload is a UDP datagram instead of a TCP segment. IP can also carry ICMP, IPsec ESP, or other upper-layer protocols—not strictly TCP or UDP.

**Important boundary:** MAC addresses in an Ethernet frame deliver frames across the **current link**; the destination IP tells routers where to send the packet at the **network layer**. Layer 2 headers generally change at every hop. Source and destination IP addresses typically remain intact across routers, except for intentional transformations like NAT or tunneling.

IP provides a **connectionless**, **best-effort** delivery service. It does not promise every packet arrives, arrives in order, or avoids duplication. Loss recovery, ordering, and flow control in TCP reside at the transport layer, not inside IP itself.

## 2. Structure of an IPv4 Packet

An IPv4 packet consists of a **20–60 byte header** and a variable-length **payload**. Without options, the base header is 20 bytes:

~~~text
  0                   15                  31
  +--------+--------+----------+----------+
  |Version |  IHL   | DSCP/ECN |Total Len  |
  +--------+--------+----------+----------+
  |        Identification     |Flags|Offset|
  +---------------------------+-----+------+
  |      TTL      |  Protocol  |  Checksum |
  +---------------+------------+-----------+
  |             Source IPv4 address       |
  +---------------------------------------+
  |           Destination IPv4 address    |
  +---------------------------------------+
  | Options + padding (if present)        |
  +---------------------------------------+
  | Payload: TCP, UDP, ICMP, ...          |
  +---------------------------------------+
~~~

The diagram illustrates **field groupings**, not proportional bit widths. Exact field widths per specification:

| IPv4 Field | Width | Role When Reading Packets |
|---|---:|---|
| Version | 4 bits | Value **4** identifies IPv4. |
| IHL (Internet Header Length) | 4 bits | Header length in **4-byte** words; IHL = 5 means 20 bytes; max 15 means 60 bytes. |
| DSCP and ECN | 6 + 2 bits | QoS service class marking and Explicit Congestion Notification; may be processed or remarked per network policy. |
| Total Length | 16 bits | Length of the **entire IPv4 packet** (header + payload); maximum **65,535 bytes**. |
| Identification | 16 bits | Together with source/destination, protocol, and offset, helps the receiver reassemble fragments belonging to one datagram. |
| Flags | 3 bits | Includes **DF** = Don't Fragment and **MF** = More Fragments. One bit is reserved. |
| Fragment Offset | 13 bits | Position of this fragment's payload within the original datagram, in **8-byte units**. |
| TTL (Time To Live) | 8 bits | Decremented as routers forward the packet to prevent infinite forwarding loops. |
| Protocol | 8 bits | Encapsulated payload protocol, e.g., **1 = ICMP**, **6 = TCP**, **17 = UDP**, **50 = ESP**. |
| Header Checksum | 16 bits | Detects errors across the **IPv4 header** only; does not verify payload and is not cryptographic authentication. |
| Source Address | 32 bits | Source IPv4 address carried in the packet; does not guarantee sender identity. |
| Destination Address | 32 bits | Destination IPv4 address used by forwarding devices for routing lookups. |
| Options + Padding | 0–40 bytes | Optional fields extending the header beyond 20 bytes; uncommon in typical application traffic. |

### Reading Three Easily Confused Fields

**Total Length is not the Ethernet frame size.** If IPv4 Total Length = 1,040 bytes and IHL = 5, the IP payload = 1,040 − 20 = **1,020 bytes**. Ethernet frame size includes link-layer overhead outside Total Length.

**Protocol is not a port number.** Protocol = 6 only indicates IP carries TCP. Source port 51,234 or destination port 443, if present, lives inside the **TCP header**. In non-initial IPv4 fragments, the payload may lack the TCP/UDP header, making port-based rules difficult to apply.

**TTL does not measure actual seconds.** Despite the word "Time," in practice TTL acts as a hop limit: each router decrements it by at least 1; when it reaches zero and cannot be forwarded, the router typically drops the packet and may send **ICMP Time Exceeded**. `traceroute` relies on this exact behavior to discover intermediate hops.

## 3. Structure of an IPv6 Packet

IPv6 uses a **fixed 40-byte base header** carrying **128-bit** source and destination addresses. Extensions are organized into separate **extension headers** instead of packing options into the base header like IPv4.

~~~text
  +---------------------------------------+
  | Version | Traffic Class | Flow Label  |
  +---------------------------------------+
  | Payload Length | Next Header |HopLimit|
  +---------------------------------------+
  |           Source IPv6 address         |
  |                 (128 bits)            |
  +---------------------------------------+
  |         Destination IPv6 address      |
  |                 (128 bits)            |
  +---------------------------------------+
  | Extension headers (if present)        |
  +---------------------------------------+
  | Upper-layer payload                   |
  +---------------------------------------+
~~~

| IPv6 Field | Width | Meaning |
|---|---:|---|
| Version | 4 bits | Value **6**. |
| Traffic Class | 8 bits | Service classification and ECN info, analogous to DSCP/ECN in IPv4. |
| Flow Label | 20 bits | Flow label allowing supporting devices to recognize packets in the same flow. |
| Payload Length | 16 bits | Length of **everything after the 40-byte base header**, including any extension headers; excludes the 40-byte base header. Jumbograms follow separate rules. |
| Next Header | 8 bits | Identifies the **immediately following** header: an extension header or upper-layer protocol, e.g., TCP (6), UDP (17), ICMPv6 (58). |
| Hop Limit | 8 bits | Equivalent role to IPv4 TTL. |
| Source/Destination Address | 128 bits each | Source and destination IPv6 addresses. |

Differences with direct operational impact in network analysis:

| Aspect | IPv4 | IPv6 |
|---|---|---|
| Base header length | 20 bytes, extensible via options | Fixed 40 bytes |
| Addresses | 32 bits | 128 bits |
| Size field | **Total Length** includes IPv4 header | **Payload Length** excludes base header |
| Loop prevention | TTL | Hop Limit |
| IP header error check | Has Header Checksum | **No** header checksum |
| Fragmentation | Source and some routers may fragment if permitted | **Source only** via Fragment extension header; routers do not fragment |
| Local address resolution | Typically ARP | Neighbor Discovery (part of ICMPv6) |
| Payload protocol | Protocol field | Next Header chain, possibly spanning multiple extension headers |

**Security note:** An IPv6-capable firewall or IDS/IPS must traverse the extension header chain to find the upper-layer protocol. Inspecting only the base header's Next Header can miss TCP/UDP when extension headers sit in between. Conversely, not all IPv6 packets contain extension headers.

## 4. How Does an IP Packet Traverse the Network?

Suppose Host A sends TCP traffic to Host B on a different network:

~~~text
Host A (192.0.2.10)
    │  IPv4 packet: 192.0.2.10 → 198.51.100.20
    │  Layer 2 frame: Host A MAC → Router R1 MAC
    ▼
Router R1
    │  Looks up route by destination IP; decrements TTL;
    │  updates IPv4 Header Checksum; builds new frame for next hop
    ▼
Router R2
    │  Continues routing and appropriate Layer 2 framing
    ▼
Host B (198.51.100.20)
    │  IP delivers payload to TCP (Protocol = 6)
    ▼
Application receives data via transport layer
~~~

The **192.0.2.0/24** and **198.51.100.0/24** blocks in this example are documentation prefixes; they are not real Internet destinations to ping.

The process has five key points:

1. **Source selects path:** using destination IP and its routing table, the host decides whether to send directly on the local link or to its default gateway.
2. **Resolve next-hop link-layer address:** typically ARP for IPv4 or Neighbor Discovery for IPv6. For off-link destinations, the target MAC is the **next-hop gateway's MAC**, not the final host's MAC.
3. **Router processes IP header:** looks up route for next hop, decrements TTL/Hop Limit, and re-frames for the outgoing link. In IPv4, changing TTL requires updating the Header Checksum.
4. **Middleboxes may act per policy:** firewalls may permit/drop, NAT may rewrite IPs and ports for supported protocols, VPNs may encapsulate packets inside outer headers. These transformations depend on architecture; pure routers do not do them automatically.
5. **Receiver processes packet:** IP validates required headers, reassembles fragments if any, and passes payload to the matching protocol like TCP, UDP, or ICMP.

The return path may differ from the forward path (**asymmetric routing**). Consequently, stateful firewalls must see required bidirectional traffic per architecture; never assume all packets traverse the exact same device in both directions.

## 5. Concrete IPv4 Packet Decoding Example

Suppose a packet capture shows these values:

| Field | Example Value | Inference |
|---|---|---|
| Version / IHL | 4 / 5 | IPv4, header 5 × 4 = **20 bytes**. |
| Source / Destination | 192.0.2.10 / 198.51.100.20 | Source and destination IP; does not imply authenticated origin. |
| Protocol | 6 | Payload contains TCP. |
| TTL | 64 at observation point | Packet has hop limit 64 remaining; insufficient alone to prove exact hop count traversed. |
| DF | 1 | Routers must not fragment this IPv4 packet. |
| TCP header | 20 bytes | Assumes no TCP options. |
| Application data | 1,000 bytes | Carried inside TCP payload. |
| Total Length | 1,040 bytes | 20 (IP) + 20 (TCP) + 1,000 (data). |

Here, **IPv4 payload = 1,020 bytes**. Over a 1,500-byte MTU link, a 1,040-byte IP packet fits comfortably without needing size-based fragmentation. Crossing one router decrements TTL from 64 to 63; source/destination IPs normally stay identical while the IPv4 Header Checksum changes.

Initial TTL values depend on OS and configuration. You cannot reliably conclude exact OS, hop count traversed, or whether an attack occurred solely from an observed TTL.

## 6. MTU, Fragmentation, and Path MTU Discovery

**MTU (Maximum Transmission Unit)** is the largest network-layer PDU a link can carry without network-layer fragmentation. Ethernet IP MTU is commonly **1,500 bytes**, though real paths may be smaller, especially across VPNs and encapsulation layers.

### IPv4 Fragmentation

Consider an original IPv4 packet of **20-byte header + 4,000-byte payload = 4,020 bytes** crossing a 1,500-byte MTU link. Assume IHL = 5, no IP options, **DF = 0**, and forwarding devices can fragment:

- Each fragment carries its own 20-byte IP header.
- Maximum payload per non-final fragment is 1,500 − 20 = **1,480 bytes**; 1,480 is divisible by 8.
- Fragment Offset uses **8-byte units**, not raw byte counts.

| Fragment | Fragment Payload | Total Length | Fragment Offset | MF |
|---|---:|---:|---:|---:|
| 1 | 1,480 bytes | 1,500 bytes | 0 | 1 |
| 2 | 1,480 bytes | 1,500 bytes | 185 | 1 |
| 3 | 1,040 bytes | 1,060 bytes | 370 | 0 |

Reassembled payload totals **1,480 + 1,480 + 1,040 = 4,000 bytes**. Fragments carry datagram identifiers for reassembly; the **destination host** performs reassembly rather than every router reassembling before forwarding.

If **DF = 1** and an IPv4 router encounters a smaller MTU link, it cannot fragment the packet. It drops the packet and may send **ICMP Destination Unreachable, code 4 (Fragmentation Needed)** back to the source to support Path MTU Discovery.

### IPv6 and Avoiding Fragmentation

IPv6 routers **do not fragment** packets. If a packet exceeds the egress link MTU, the router drops it and sends **ICMPv6 Packet Too Big (type 2)** per protocol rules. The source reduces packet size or, when needed, creates fragments itself using a **Fragment extension header**. IPv6 requires links to support a minimum **1,280-byte** IP MTU via corresponding mechanisms.

Modern deployments favor **Path MTU Discovery (PMTUD)** or **Packetization Layer PMTUD (PLPMTUD)** to choose suitable sizes and avoid unnecessary fragmentation. If firewalls indiscriminately drop ICMP Fragmentation Needed or ICMPv6 Packet Too Big, flows can suffer a **PMTU black hole**: small packets pass, while large transfers repeatedly fail.

Fragmentation also complicates security: out-of-order, missing, or overlapping fragments can cause endpoints and IDS sensors to reassemble differently. Inspection devices must normalize fragments consistently, bound reassembly state resources, and adhere to IPv4/IPv6 rules.

## 7. Connecting IP Packets to Network Defense Layers

Reading IP headers properly distinguishes **routing fields**, **transport fields**, and **application content**, placing policies at the right control points.

| Scenario / Risk | What Does the IP Packet Reveal? | Defensive or Diagnostic Action |
|---|---|---|
| **IP source spoofing** | Source Address can be forged; the packet's listed IP does not authenticate the sender. | Edge anti-spoofing via ingress filtering / BCP 38, uRPF where routing topology allows; pair with upper-layer auth. |
| **Inter-subnet access filtering** | Source/destination IP and Protocol show traffic direction and payload type; TCP/UDP ports sit deeper. | ACLs, L3/L4 firewalls, VLAN/VPC segmentation; apply policies to both IPv4 and IPv6 accounting for connection state. |
| **IDS/IPS fragmentation evasion** | IPv4 Fragment Offset, MF, or IPv6 Fragment extension header indicates fragmentation. | Consistent fragment reassembly/normalization, anomaly checks, bounded state tracking. |
| **Scanning, abnormal paths** | Destination IP, Protocol, and TTL/Hop Limit provide clues about traffic and path. | Correlate flow logs, IDS/IPS, firewall logs, and context; never assert an attack from one header field alone. |
| **Large packet failures over VPN/tunnels** | IP Total/Payload Length, DF flag, and ICMP errors help pinpoint MTU mismatches. | Configure proper tunnel MTU/MSS and permit essential ICMP per policy. |
| **Incomplete IPv6 filtering** | Next Header can point to an extension header rather than directly to TCP/UDP. | Use firewalls/IDS aware of IPv6 and extension headers; enforce consistent dual-stack policies. |
| **Confusing IP with content security** | Headers remain visible during forwarding; IPv4 checksum only checks header errors. | Use TLS, IPsec, or VPNs per threat model for confidentiality, integrity, and authentication. |

Principles to remember:

- **Source/destination IPs are not authenticated identities.** NAT, proxies, load balancers, tunnels, and spoofing make attributing an IP to a specific user unreliable without logs and context.
- **Inspecting only IP headers cannot understand applications.** Policies may need transport headers, session state, or application payload inspection.
- **NAT is neither encryption nor authentication.** NAT translates addresses/ports; access protection still requires firewall policies and security layers.
- **ICMP is part of IP operation.** Dropping all ICMP/ICMPv6 breaks diagnostics, PMTUD, and critical IPv6 functions like Neighbor Discovery.

### Troubleshooting Example: HTTPS Works for Small Requests but Hangs on Large Downloads

Suppose two branches connect over a VPN. DNS, TCP handshake, and loading a small page succeed, yet large transfers stall.

1. Verify forward path, return path, and capture locations: tunneled IP packets incur outer header overhead.
2. Compare IP packet size against effective tunnel MTU; watch for IPv4 DF flags or ICMPv6 Packet Too Big messages.
3. Check whether PMTUD ICMP messages are dropped by firewalls; verify both tunnel MTU and TCP MSS clamping.
4. Adjust MTU/MSS or allow essential ICMP based on measurements; re-capture to confirm large transfers succeed.

This is a **diagnostic hypothesis**, not a foregone conclusion: similar symptoms can stem from packet loss, asymmetric routing, middleboxes, or application bugs. Evidence from IP headers and ICMP narrows down the root cause.

## 8. Hands-on IP Packet Inspection with Wireshark or tcpdump

Capture traffic only on systems/networks you are authorized to monitor. Use legitimately provided PCAP files if live capture is not permitted.

### A. Inspecting with Wireshark

Open a packet and expand **Internet Protocol Version 4** or **Internet Protocol Version 6**. Inspect Version, Source, Destination, TTL/Hop Limit, Protocol/Next Header, and Length. Useful display filters:

~~~text
ip                                # IPv4 packets only
ipv6                              # IPv6 packets only
ip.proto == 6                     # IPv4 carrying TCP
ip.flags.df == 1                  # IPv4 with Don't Fragment set
ip.flags.mf == 1 || ip.frag_offset > 0
                                  # IPv4 packets in a fragment chain
icmp.type == 3 && icmp.code == 4  # IPv4: Fragmentation Needed
icmpv6.type == 2                  # IPv6: Packet Too Big
~~~

An IPv6 packet with extension headers requires expanding each header to reach the upper-layer protocol; filtering solely on **ipv6.nxt** does not replace reading the full Next Header chain.

### B. Observing with tcpdump on Linux

On a host with tcpdump installed and capture privileges, substitute the appropriate interface name:

~~~bash
sudo tcpdump -nni eth0 -vv -c 10 'ip or ip6'
~~~

Depending on version and packet type, output shows fields like **ttl**, **id**, **flags [DF]**, **proto**, **length**, source/destination IPs, and transport ports. **-nn** disables name and port resolution; **-vv** increases verbosity; **-c 10** stops after 10 packets.

Pick an IPv4/TCP packet and verify the calculation:

~~~text
IPv4 header length = IHL × 4
IPv4 payload length = Total Length − IPv4 header length
TCP application data length =
    IPv4 payload length − TCP header length
~~~

The final formula applies to **unfragmented packets containing the full TCP header and data**; do not apply it blindly to non-first IPv4 fragments, truncated captures, or other protocols. For IPv6, account for extension header lengths if computing application data size.

### C. Self-Check Questions When Reading a PCAP

1. Is the packet IPv4 or IPv6? Which field tells you?
2. Is the destination IP on the same local subnet as the sender? If not, which device's MAC is in the Layer 2 frame?
3. Which field shows IPv4 fragmentation is disallowed? What can happen if the packet exceeds MTU?
4. Why can checking only IPv6's first Next Header misclassify a packet?
5. Why does capturing a packet with a specific Source Address not prove the sender is authenticated?

## 9. Core Takeaways

**IP packet = IP header + payload**, at Layer 3; it rides inside link-layer frames and can carry TCP, UDP, ICMP, or other protocols. **IPv4** has a 20-byte base header, Total Length covering the header, TTL, and Header Checksum; **IPv6** has a 40-byte base header, Payload Length excluding the base header, Hop Limit, and a Next Header chain.

Routers select next hops from destination IP, decrement TTL/Hop Limit, and rewrite Layer 2 frames for each outgoing link. **MTU and PMTUD** govern appropriate packet sizes; IPv4 allows in-network fragmentation when permitted, while IPv6 routers do not fragment. When designing firewalls, VPNs, and IDS/IPS, account for **spoofable addresses, fragments/extension headers, and essential ICMP** so policies remain both secure and functional.
