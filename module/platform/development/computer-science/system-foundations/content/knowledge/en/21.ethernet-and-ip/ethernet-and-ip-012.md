# Path MTU Discovery, Fragmentation, and Subtle Path Transmission Failures

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, learners connect networking mechanisms, operating systems, and performance to explain why an application can work reliably on a local network yet hang or drop data over the Internet, a VPN, or a network tunnel. This lesson belongs to the **Ethernet and IP** chapter and focuses on the maximum IP packet size a path can carry, how devices discover that limit, and the failures that occur when MTU feedback fails to reach the sender.

A network connection may pass small packets normally while failing on large packets. A login page loads while heavy content stalls; a TCP handshake succeeds while data transfer hangs; small DNS queries receive replies while large responses disappear. These symptoms are commonly tied to **Path MTU (PMTU)**, **Path MTU Discovery (PMTUD)**, IP fragmentation, or filtered ICMP messages.

## 1. What Are MTU and Path MTU?

**MTU (Maximum Transmission Unit)** is the maximum size of the protocol data unit an interface or link can transmit in a single transfer at the relevant network layer. On standard Ethernet, the IP MTU is typically 1500 bytes: this is the maximum size of an IP packet carried inside the Ethernet payload, excluding the Ethernet header and FCS.

MTU is not always 1500. A PPPoE link commonly has an IP MTU of 1492; a VPN or tunnel must reserve space for outer encapsulation headers, so the inner packet's MTU must be smaller. Different link technologies and configurations set different MTUs.

**Path MTU (PMTU)** is the largest IP packet size that can traverse the entire path from source to destination without requiring fragmentation at any hop. If a path crosses multiple links with different MTUs, the PMTU is bounded by the smallest MTU along that path:

\[
PMTU = \min(MTU_1, MTU_2, \ldots, MTU_n)
\]

For example, a path with three hops having MTUs of 1500, 1492, and 1400 bytes has a PMTU of 1400 bytes in that direction. A 1450-byte IP packet can cross the first two hops but cannot cross the last hop unless the device there fragments it.

PMTU can differ between outbound and return directions because bidirectional routing is not guaranteed to be symmetric. It can also change when routes shift, a VPN turns on/off, or a backup link activates.

## 2. Why Does Packet Size Matter?

An IP packet must fit within the MTU of the next link. If a packet exceeds that limit, the sender or router must handle it according to the IP version and flags inside the packet.

In IPv4, some interfaces or routers can fragment a packet if it exceeds the MTU and the DF (Don't Fragment) bit is not set. If DF is set, the router must not fragment the packet; it drops the packet and may send an ICMP notice back to the source.

In IPv6, routers along the path do not fragment packets. If a packet is too large for the next link's MTU, the router drops the packet and sends ICMPv6 Packet Too Big back to the source. The source host can reduce packet size or proactively fragment via a Fragment Extension Header if needed, but in-transit router fragmentation is eliminated in IPv6.

MTU measures the IP packet size, not the application data size. A TCP packet also includes an IP header and a TCP header; a UDP packet includes an IP header and a UDP header. Thus, maximum application data per packet is smaller than PMTU.

Example with a 1500-byte PMTU and basic headers:

| Packet type | IP header | Transport header | Approximate max payload |
|---|---:|---:|---:|
| IPv4 + TCP | 20 bytes | 20 bytes | 1460 bytes |
| IPv6 + TCP | 40 bytes | 20 bytes | 1440 bytes |
| IPv4 + UDP | 20 bytes | 8 bytes | 1472 bytes |
| IPv6 + UDP | 40 bytes | 8 bytes | 1452 bytes |

These figures assume no IP options or IPv6 extension headers and do not account for TCP options inside each segment. TCP MSS (Maximum Segment Size) specifies the maximum TCP data per segment, excluding IP and TCP headers. TCP options consume space in each segment's TCP header, so actual application payload per segment can be smaller than the negotiated MSS.

## 3. How Does IPv4 Fragmentation Work?

When an IPv4 packet exceeds the next link's MTU and DF equals 0, a router or source host can split the packet into multiple smaller **fragments**. Each fragment is an independent IP packet with its own IP header and is routed separately across the network. The destination host is responsible for reassembling the fragments to reconstruct the original datagram.

Fields in the IPv4 header supporting reassembly include:

- **Identification:** identifies fragments belonging to the same datagram.
- **Fragment Offset:** indicates where the fragment's data belongs in the original datagram; offset units are 8-byte blocks.
- **MF (More Fragments):** indicates whether more fragments follow. The final fragment has MF equal to 0.
- **DF (Don't Fragment):** requests that the packet not be fragmented.

Illustration: a datagram with 4000 bytes of IP payload must cross a link with MTU 1500. Ignoring optional header details and assuming a 20-byte IPv4 header, each fragment can carry at most 1480 bytes of data. Because fragment offsets are measured in 8-byte units, the payload size of all non-final fragments must be a multiple of 8. The router builds fragments sharing the same Identification, corresponding offsets, and MF set on all non-final fragments.

Fragmentation carries costs and risks:

1. Every fragment carries its own IP header, increasing overhead.
2. Losing just one fragment prevents the entire original datagram from being reassembled; upper layers typically must retransmit the data.
3. Fragments can arrive out of order and must be buffered until all pieces arrive.
4. The destination host must maintain reassembly state; missing or late fragments consume resources before timing out and being discarded.
5. Some firewalls, NATs, load balancers, or middleboxes handle fragments inconsistently, especially when only the first fragment holds TCP/UDP port numbers.

Thus, IPv4 fragmentation provides compatibility on certain links but is usually not an optimal goal. PMTUD helps the sender size packets to avoid in-path fragmentation.

## 4. IPv6 and Handling Oversized Packets

IPv6 handles MTU differently from IPv4. Routers do not fragment packets. When a packet exceeds the outgoing link's MTU, the router sends ICMPv6 **Packet Too Big** (Type 2) back to the source, reporting the limiting hop's MTU when available.

If the source host needs to fragment IPv6 packets, it must do so at the source using a Fragment Extension Header. However, modern transport protocols and applications generally size packets to avoid relying on IPv6 fragmentation. IPv6 requires links to support a minimum MTU of 1280 bytes; if a link layer cannot carry a 1280-byte packet in one transfer, that layer must provide lower-level fragmentation and reassembly to meet IPv6 requirements.

ICMPv6 is essential to IPv6 network operation, not merely for ping. Blocking all ICMPv6 can break PMTUD, Neighbor Discovery, and other core functions. Firewall policies must permit required ICMPv6 types in appropriate directions and scopes.

## 5. Path MTU Discovery (PMTUD)

PMTUD is the mechanism by which a source host discovers the largest IP packet size able to reach the destination without in-path fragmentation. The classic mechanism sends packets requesting no fragmentation and relies on ICMP messages returned by routers when a packet is too large.

### 5.1. Classic PMTUD with IPv4

In classic IPv4 PMTUD, the source sets the DF bit in packets. If a router encounters a packet larger than its outgoing link's MTU, the router drops the packet and sends ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and Don't Fragment was Set). The message may include the next-hop MTU.

The source uses that feedback to shrink outbound packet sizes and continue transmitting. If a path with a larger MTU becomes available later, probing or PMTU cache expiration can allow the size to increase again.

### 5.2. PMTUD with IPv6

In IPv6, routers never fragment packets. If a packet is too big, the router sends ICMPv6 Packet Too Big (Type 2). The source shrinks packet sizes to fit the reported MTU. Receiving and processing Packet Too Big is therefore vital for IPv6 connectivity.

### 5.3. PMTU is per-path information

PMTU is not simply a static constant read from a NIC. It pertains to the specific path between source and destination and can change over time. Operating systems may cache PMTU entries per destination or route, updating them upon valid notifications or cache expiration.

Factors that change PMTU include:

- Routing changes or traffic traversing a different router.
- VPN, GRE, IP-in-IP, VXLAN, or another tunnel layer added to the path.
- Interface switching to Wi-Fi, cellular, or a link with a lower MTU.
- A backup link activating after a primary link fails.

Because paths can be asymmetric, PMTU from A to B does not necessarily apply from B to A.

## 6. PMTU Black Holes: When ICMP Feedback Fails to Reach the Sender

A subtle failure occurs when a router drops an oversized packet, yet the ICMP error message is blocked by a firewall, ACL, or middlebox. The sender never learns why large packets vanish and keeps sending packets exceeding the PMTU. Consequently, small packets pass through while large payloads repeatedly disappear. This phenomenon is commonly called a **Path MTU black hole**.

Common symptoms:

- TCP handshake finishes, yet transferring large data stalls or times out.
- A web page loads its initial markup, while large images or assets never appear.
- SSH or interactive protocols work for short commands, yet slow down or hang on large outputs.
- Small DNS queries succeed, while large responses (such as many records or DNSSEC) disappear.
- Connections over VPN fail for certain services even though direct connections work.

One reason this failure is hard to spot is that TCP ACKs and control packets are usually smaller than data segments. Small packets get through, making the connection appear alive while large data segments are dropped. Checking only socket state or small pings may miss the problem entirely.

### 6.1. Why should all ICMP not be blocked?

ICMP carries error feedback necessary for senders to adjust transmission sizes. Blocking all ICMP can suppress IPv4 Fragmentation Needed or IPv6 Packet Too Big notices. An overly broad firewall rule may seem restrictive while inadvertently breaking normal IP behavior.

Firewall designs should permit ICMP error messages related to authorized flows while applying stateful inspection, rate limiting, and validity checks. For IPv6, permit the ICMPv6 messages essential for protocol operation.

### 6.2. How far does TCP MSS clamping help?

**MSS clamping** is a technique where an intermediate device rewrites the MSS value in TCP SYN packets so both TCP endpoints send smaller segments tailored to the expected MTU. This is commonly deployed on VPN routers or gateways when editing endpoint MTUs is impractical.

MSS clamping can mitigate PMTU black holes for TCP, but it is not a universal fix:

- It does not directly address UDP, ICMP, or protocols that do not use TCP MSS.
- MSS affects only TCP; UDP/QUIC applications still must manage datagram sizing.
- If the path shifts or nested tunnels add extra overhead, a clamped value may still be too large or needlessly small.
- It masks part of the PMTUD issue; valid ICMP feedback still needs to reach the sender.

## 7. Transport-Layer PMTUD and PLPMTUD

Classic PMTUD depends on ICMP notices. To reduce this dependency, techniques called **Packetization Layer Path MTU Discovery (PLPMTUD)** (standardized in RFC 4821) and **Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** (RFC 8899) were developed.

Instead of waiting solely for routers to report oversized packets, the packetization layer proactively probes with packets of increasing sizes and checks whether probes are acknowledged at the protocol layer. If a larger probe goes unacknowledged under controlled conditions, the protocol falls back to a smaller size known to work.

Core idea:

1. Start with a safe or known-working packet size.
2. Pick a larger size within reasonable bounds and send an identifiable probe.
3. Use protocol-layer ACKs or replies to verify whether the probe reached the destination.
4. If the probe succeeds, raise the usable packet size; if it fails, keep or lower the size and retry on a timer.
5. Re-probe periodically to detect path changes.

PLPMTUD/DPLPMTUD is valuable for protocols that cannot rely on ICMP or want end-to-end verification. TCP can use ACK feedback to infer segment delivery; QUIC includes protocol-level PMTU probing. Exact implementation details depend on protocol and operating system.

UDP does not automatically split application data into smaller datagrams. If an application sends an oversized datagram, IP may fragment IPv4 or drop packets under PMTU rules; in IPv6, the sender must handle packetization or fragmentation. UDP applications should bound datagram sizes, segment at the application layer when necessary, and detect packet loss.

## 8. Tunnels and Effective MTU

Tunnels wrap inner packets or frames inside outer headers. Those headers consume part of the underlying network's MTU. Thus, if the underlay has a 1500-byte MTU, the effective MTU available to encapsulated inner packets must be smaller.

For example, VXLAN uses UDP and a VXLAN header to encapsulate an inner Ethernet frame. With outer IPv4, overhead is typically around 50 bytes for outer IPv4 (20), UDP (8), VXLAN (8), and inner Ethernet header (14), excluding VLAN tags or extra headers. With outer IPv6, corresponding overhead is typically 20 bytes higher. Exact figures depend on configuration, optional headers, and how devices account for MTU.

If workloads use a 1500-byte MTU while the underlay allows only 1500-byte total tunnel packets, post-encapsulation packets can exceed the limit. Some systems lower the tunnel interface MTU; some apply TCP MSS clamping; some rely on fragmentation or offload features. The sound approach is accounting for MTU at every layer and ensuring encapsulated packets fit the underlay.

For IPsec VPNs, GRE, WireGuard, or other tunnels, overhead depends on encryption algorithms, encapsulation mode, authentication, padding, and outer IP version. Do not apply a one-size-fits-all MTU reduction across every tunnel. Measure and inspect live packets on the path.

## 9. Diagnosing MTU and Fragmentation Issues

Diagnosing PMTU requires testing both small and large packets, inspecting ICMP traffic, and checking state at both endpoints. A passing ping alone does not prove MTU is healthy.

### 9.1. Testing with fragmentation-restricted ping

On Linux, use `ping -M do` to prohibit IPv4 fragmentation and test various payload sizes:

```bash
# Example: send IPv4 ICMP with 1472-byte payload and DF set
ping -4 -M do -s 1472 <destination>

# Lower size to find the threshold that passes
ping -4 -M do -s 1400 <destination>
```

For IPv4 without options, total IP packet size equals ICMP payload + 8-byte ICMP header + 20-byte IPv4 header. Hence a 1472-byte payload builds a 1500-byte IP packet. For IPv6, the base header is 40 bytes and ICMPv6 header is 8 bytes; the payload matching a 1500-byte MTU is 1452 bytes.

Ping flags differ across operating systems. On Windows, `ping -f -l <payload>` sets the DF bit for IPv4 pings. Not all networks permit ICMP Echo, so an unanswered ping does not guarantee normal data packets are being dropped.

### 9.2. Using tracepath and traceroute

On Linux, `tracepath <destination>` can display discovered PMTU along the path if routers return matching messages. `traceroute` or `tracert` is helpful for mapping the path, though not every variant probes PMTU and routers may suppress replies.

### 9.3. Observing ICMP and packet captures

Capture packets on the sender, gateway, or tunnel endpoints to look for:

- IPv4 ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed).
- IPv6 ICMPv6 Packet Too Big, Type 2.
- IPv4 fragments with MF set or nonzero Fragment Offset.
- Repeated TCP retransmissions, particularly on large segments.
- Packet sizes before and after encapsulation.

On Linux, `tcpdump` can observe ICMP and ICMPv6:

```bash
sudo tcpdump -ni any 'icmp or icmp6'
```

In Wireshark, filter `icmp.type == 3 && icmp.code == 4` for IPv4 Fragmentation Needed notices, and `icmpv6.type == 2` for IPv6 Packet Too Big. Note that filter syntax and field names can vary slightly by tool version.

### 9.4. End-to-end verification

A practical troubleshooting sequence:

1. Verify MTU settings on the sender's interface, routers, tunnel interfaces, and destination interface.
2. Record the protocol, source/destination addresses, direction, and failing packet size.
3. Send packets of increasing size while holding the path and test conditions constant.
4. Check whether ICMP error notices are generated by routers and actually reach the sender.
5. Capture at both ends to distinguish packets never leaving the sender, dropped by a router, or arriving at the destination unprocessed.
6. If tunnels exist, add up per-layer overhead and check effective MTU post-encapsulation.
7. After adjusting MTU, MSS, or firewall rules, retest TCP, UDP, and IPv6 if those protocols are used.

Additional counters such as TCP retransmissions, fragment reassembly failures, packet drops, and ICMP rate limits help pinpoint bottlenecks. Counter names and locations vary by OS and network device.

## 10. Key Takeaways

- MTU is the size limit of a single link; PMTU is the smallest limit across a path in a given direction.
- IPv4 can fragment packets when DF is unset; IPv6 routers never fragment and use ICMPv6 Packet Too Big to notify the sender.
- Fragmentation adds overhead, requires reassembly, and means losing one fragment breaks the entire datagram.
- Classic PMTUD requires ICMP Fragmentation Needed or ICMPv6 Packet Too Big notices to reach the source; blocking them creates a PMTU black hole.
- MSS clamping helps TCP but does not replace PMTUD and does not solve UDP/QUIC in general.
- PLPMTUD/DPLPMTUD uses probes and transport-layer feedback to reduce reliance on ICMP.
- Tunnels reduce effective MTU; calculate overhead based on the actual encapsulation.
- Diagnostics require testing varied packet sizes, checking ICMP feedback, capturing at both ends, and verifying MTU at each layer.

When an application fails only on large transfers, treat packet size as a variable to test alongside routing, firewalls, and connection state. Determining PMTU, verifying ICMP delivery, and accounting for tunnel overhead separate link-transmission faults from application bugs.
