# Jumbo Frames, Tunnels, and Effective MTU

A packet can be constructed correctly on the sender yet still fail to reach the destination application if its size exceeds the forwarding capability of a link along the path. This issue frequently appears when combining Ethernet, VPNs, VLANs, virtual networks, or tunnels such as GRE and VXLAN. To understand and diagnose it, you must distinguish **MTU**, **jumbo frames**, tunnel encapsulation overhead, and the **effective MTU** along the entire path.

In TCP/UDP communication, MTU directly impacts IP packet size, TCP segment or UDP datagram size, fragmentation likelihood, retransmissions, and throughput. An unsuitable MTU configuration can allow small connections to work normally while causing large data transfers to become slow or stall.

After this lesson, you will be able to:

- Distinguish IP-layer MTU from Ethernet frame size and TCP MSS.
- Explain the benefits, limitations, and deployment requirements of jumbo frames.
- Calculate inner tunnel MTU from underlay MTU and encapsulation overhead.
- Describe Path MTU Discovery (PMTUD), IPv4/IPv6 fragmentation, and the PMTU black hole phenomenon.
- Diagnose packet-size errors using `ip`, `tracepath`, `ping`, `tcpdump`, and Wireshark.
- Choose suitable MTU/MSS settings for TCP/UDP services over LANs, VPNs, or overlay networks.

## 1. MTU, Ethernet Frames, and TCP MSS

### 1.1. What Is MTU?

**MTU (Maximum Transmission Unit)** is the maximum size of a network-layer data packet that an interface can transmit across a link without requiring network-layer fragmentation on that link. For standard Ethernet, the common IP MTU is **1,500 bytes**. This figure refers to the size of the IP packet carried in the Ethernet payload, not the total size of the Ethernet frame on the wire.

When an IP packet traverses multiple links, each link may have a different MTU. A packet may fit the first LAN's MTU yet be too large for a VPN tunnel or WAN link further downstream. Therefore, you must consider the smallest MTU on the route, commonly called **Path MTU (PMTU)**.

### 1.2. MTU Differs from Ethernet Frame Size

For standard untagged Ethernet II, a typical frame consists of:

| Component | Typical Size |
|---|---:|
| Ethernet header | 14 bytes |
| Ethernet payload (typically contains IP packet) | Up to 1,500 bytes |
| Frame Check Sequence (FCS) | 4 bytes |
| Total frame from destination address to FCS | 1,518 bytes |

If an 802.1Q VLAN tag is present, the header grows by 4 bytes; the corresponding frame size is typically 1,522 bytes including FCS. The Preamble, Start Frame Delimiter, and physical-layer inter-frame gap are generally not counted in this MTU figure.

Thus, when a device reports an MTU of 1500, it typically means the maximum IP payload on the Ethernet interface is 1500 bytes. Some management interfaces or vendor documentation report frame sizes using different conventions; verify whether headers and FCS are included in that figure.

### 1.3. Jumbo Frames

**Jumbo frames** are Ethernet frames larger than the standard Ethernet frame limit. In internal network environments, jumbo frames commonly refer to an IP MTU around 9,000 bytes, though specific thresholds and vendor naming can vary.

If the IP MTU is 9,000 bytes, an untagged Ethernet frame can be roughly 9,018 bytes long including the Ethernet header and FCS. With VLAN tags, the size can increase by 4 bytes. Because the term "9K frame" is sometimes used inconsistently across equipment docs, verify during configuration whether it refers to IP MTU or total frame size.

### 1.4. MTU Differs from TCP MSS and UDP Datagram Size

**MSS (Maximum Segment Size)** is the maximum amount of TCP data an endpoint is willing to receive in a single TCP segment, excluding IP and TCP headers. MSS is typically exchanged in TCP SYN/SYN-ACK during connection setup.

With a 1,500-byte MTU and base optionless headers:

- IPv4: TCP MSS is typically `1500 - 20 (IPv4) - 20 (TCP) = 1460 bytes`.
- IPv6: TCP MSS is typically `1500 - 40 (IPv6) - 20 (TCP) = 1440 bytes`.

These values are baseline examples. IP/TCP headers can be longer when options or extension headers are present; TCP must adjust actual data so the total packet does not exceed path limits. MSS is not the total IP packet size.

UDP has no equivalent MSS negotiation mechanism. The application itself decides the datagram payload size. With a 1,500-byte MTU and base headers only:

- UDP over IPv4 can carry up to about `1500 - 20 - 8 = 1472 bytes` of UDP payload in an unfragmented IP packet.
- UDP over IPv6 can carry up to about `1500 - 40 - 8 = 1452 bytes` of UDP payload in an unfragmented IP packet.

These are calculated limits for the 1500-byte MTU example, not payload sizes to use blindly on every network. Tunnels, extension headers, IP options, or a smaller PMTU lower the practical limit. UDP applications should avoid relying on IP fragmentation and choose datagrams fitting the PMTU.

## 2. Why Use Jumbo Frames?

### 2.1. Benefits

For the same amount of application data, larger frames can reduce the number of frames that must be processed. In a consistently designed and configured network, jumbo frames can:

- Reduce the number of packets/frames and header-processing operations per gigabyte of data.
- Lower packet-processing CPU load on hosts, NICs, switches, or hypervisors in certain workloads.
- Improve throughput for bulk data transfers between servers, storage systems, or compute clusters.
- Reduce the ratio of header overhead to total useful data.

Jumbo frames are typically helpful in data centers, storage networks, or high-performance computing networks where endpoints and intermediate devices are managed uniformly.

### 2.2. Limitations and Trade-offs

Jumbo frames do not increase the physical link speed. A 10 Gb/s link still has a nominal rate of 10 Gb/s whether using MTU 1500 or 9000. Jumbo frames can cut per-packet processing overhead, but they do not reduce RTT caused by physical distance or server processing time.

A large frame also occupies the link longer than a small frame at the same link rate. In some environments, this can increase wait times for small traffic competing on the same link. When a large packet is lost, the amount of data needing retransmission or reprocessing can also be larger.

More importantly, jumbo frames require end-to-end support across every segment the large frames must cross. You must verify:

- NICs and drivers on the sender and receiver.
- Switches, VLAN trunks, and intermediate ports.
- Routers or Layer 3 devices if they must forward packets of that size.
- Virtual switches, bridges, hypervisors, and VM/container network interfaces.
- Storage appliances or final endpoints.

If even one link in the chain does not support that size, packets can be dropped, fragmented (if allowed), or cause subtle failures. Increasing MTU on just the two endpoints does not guarantee the entire path supports jumbo frames.

### 2.3. When Should You Use Them?

Jumbo frames are suitable when you have bulk-transfer workloads, a controlled network, and all devices along the path can be configured consistently. For typical office networks, Wi-Fi, the Internet, or multi-ISP connections, a 1500-byte MTU is generally the more broadly compatible choice.

Do not enable jumbo frames just because a device offers the option. First identify a measurable benefit, inventory all network segments, and test both small and large traffic after making changes.

## 3. Tunnels Reduce Effective MTU

### 3.1. Encapsulation Adds Headers

A tunnel carries one packet or frame inside another packet. The inner unit is called the *inner packet*; the outer unit used to forward across the underlay network is called the *outer packet*.

The underlay network must carry both the outer header and all inner data. Extra headers, trailers, security fields, padding, or control info are collectively called **encapsulation overhead**. If the underlay MTU remains unchanged, this overhead shrinks the maximum size left for the inner packet.

Basic estimation formula:

\[
MTU_{inner} \leq PMTU_{underlay} - Overhead_{tunnel}
\]

Where `PMTU_underlay` is the PMTU of the underlay path and `Overhead_tunnel` is the total extra bytes added by the encapsulation mechanism. If multiple tunnel layers are nested, sum the overhead of every layer.

### 3.2. Common Overhead Examples

The following table illustrates a few simple setups to show header impact. Figures are examples with base headers, excluding underlay Ethernet header/FCS, VLANs, options, padding, encryption, or implementation-specific fields.

| Mechanism | Illustrative Overhead | Inner MTU if Underlay IP MTU Is 1500 |
|---|---:|---:|
| PPPoE over Ethernet | 8 bytes | 1492 bytes |
| GRE with outer IPv4 header and basic GRE header | 24 bytes | 1476 bytes |
| VXLAN with outer IPv4, UDP, VXLAN, and inner Ethernet header | About 50 bytes | About 1450 bytes |
| VXLAN with outer IPv6, UDP, VXLAN, and inner Ethernet header | About 70 bytes | About 1430 bytes |

For PPPoE, 8 bytes cover the PPPoE header and PPP encapsulation. For GRE, the GRE header can be longer if optional fields are enabled or an extra security layer is used. For VXLAN, the example includes a 14-byte inner Ethernet header because the tunnel carries an Ethernet frame inside UDP/IP. Actual calculation must follow the exact encapsulation format and how the device defines MTU.

IPsec, WireGuard, OpenVPN, or tunnels with NAT traversal have overhead depending on mode, cipher suite, authentication tags, padding, and implementation. Do not assume a single fixed number for every VPN configuration. Obtain actual specifications from configuration/vendor docs and verify with PMTU measurements.

### 3.3. End-to-End Calculation Example

Suppose the underlay path has an IP PMTU of 1500 bytes. A VXLAN overlay uses outer IPv4 and has an illustrative overhead of 50 bytes. The estimated maximum inner IP packet size is:

\[
1500 - 50 = 1450\ bytes
\]

If the inner packet is IPv4 using a base TCP header, a suitable MSS is approximately:

\[
1450 - 20 - 20 = 1410\ bytes
\]

If the inner packet is IPv6 with a base TCP header:

\[
1450 - 40 - 20 = 1390\ bytes
\]

These values assume no IPv4 options, IPv6 extension headers, or TCP options alter header size. In practice, TCP adjusts data size according to active headers and PMTU limits.

If the inner packet still uses an MTU of 1500 while the tunnel can only carry 1450 bytes, the outer packet can exceed the underlay MTU. When that happens, the outcome depends on the inner protocol, fragmentation bits/policies, PMTUD capability, and how the tunnel endpoint handles oversized packets.

### 3.4. Nested Tunnels

A packet can pass through multiple encapsulation layers, such as a VM sending a packet across VXLAN and then over an IPsec VPN. Each layer adds overhead. If the underlay PMTU is 1500, VXLAN takes roughly 50 bytes, and the VPN adds another 60 bytes in an illustrative configuration, the remaining inner MTU is roughly:

\[
1500 - 50 - 60 = 1390\ bytes
\]

The 60-byte figure here is purely illustrative and does not represent every IPsec/VPN setup. The key lesson is to sum all overhead layers and use the actual underlay PMTU. An MTU chosen correctly for a single tunnel in isolation can still be oversized when tunnels are nested.

## 4. Path MTU Discovery and IP Fragmentation

### 4.1. What Is Path MTU?

**Path MTU (PMTU)** is the largest MTU that can traverse the entire path from source to destination without requiring fragmentation at an intermediate hop. On a multi-link path, PMTU typically equals the smallest MTU among links on the route after accounting for active encapsulations.

For example, a sender crosses three segments with MTUs of 1500, 1492, and 1400 bytes. Without extra tunnels, the path's PMTU is 1400 bytes. A 1500-byte packet can cross the first segment but will not fit the third.

PMTU can change when routes shift, VPNs are toggled, or traffic goes through a different gateway. Therefore, a packet size that worked yesterday may no longer fit today.

### 4.2. IPv4 Fragmentation

In IPv4, routers can fragment a packet when it is larger than the outgoing link's MTU and the **Don't Fragment (DF)** bit is not set. Fragments are tagged so the destination can reassemble them into the original packet.

Fragmentation has several drawbacks:

- The destination must reassemble fragments before passing data up to upper layers.
- If one fragment is lost, the entire original IP packet cannot be completely reassembled.
- NAT devices, firewalls, or network appliances may handle fragments inconsistently.
- Some devices filter or drop fragments, causing hard-to-diagnose failures.

With TCP, losing a fragment leaves the packet holding the TCP segment incomplete and can trigger retransmission. With UDP, the application receives the datagram only after all fragments are reassembled; if one fragment is missing, the datagram is lost.

### 4.3. IPv6 Fragmentation

IPv6 routers **do not fragment packets on behalf of the sender**. If a packet is too large for a link, the router drops it and sends an ICMPv6 **Packet Too Big** message back to the source (if the notification can arrive). The source can reduce packet size or, when necessary, use a Fragment Header to fragment the packet itself.

This design makes PMTU discovery and receiving ICMPv6 Packet Too Big especially important. If a firewall blocks necessary ICMPv6 notifications, IPv6 connections can fail when sending large packets even though the initial handshake succeeded.

### 4.4. Path MTU Discovery (PMTUD)

PMTUD allows the source to determine a packet size suited to the path:

- With IPv4, the source typically sends packets with DF set. If a router cannot forward due to a smaller MTU, it sends ICMP Destination Unreachable, code "Fragmentation Needed", with next-hop MTU info when possible.
- With IPv6, the router sends ICMPv6 Packet Too Big when a packet exceeds the outgoing link's MTU.
- The source receives the notification and lowers packet size to fit the PMTU.

PMTUD relies on required ICMP messages returning to the source. If a firewall or intermediate device blocks these messages, the source does not know to shrink packets.

### 4.5. PMTU Black Hole

A **PMTU black hole** occurs when small packets get through yet large packets are dropped along the path, while ICMP messages reporting oversized packets never reach the source. Applications may exhibit symptoms like:

- TCP handshake succeeds and a web page begins loading, but large content hangs.
- SSH or an interactive session works, yet sending a large block of data stalls the connection.
- VPN connects successfully, yet certain applications or websites fail to finish loading.
- Small UDP datagrams arrive, while large datagrams disappear without clear feedback to the application.

This is why you should not blindly block all ICMP/ICMPv6. Permit essential error messages needed for diagnostics and PMTUD operation under an appropriate security policy.

### 4.6. PLPMTUD and DPLPMTUD

Some systems use **Packetization Layer PMTU Discovery (PLPMTUD)** or **Datagram PLPMTUD (DPLPMTUD)**. Instead of relying solely on ICMP from routers, this mechanism actively probes packet sizes at the transport or packetization layer and uses protocol feedback to determine what sizes can pass.

These probing mechanisms reduce reliance on filtered ICMP, but require protocol or application support. They do not mean you can ignore MTU, tunnel overhead, or underlay network limits.

## 5. How Does MTU Affect TCP and UDP?

### 5.1. TCP MSS and MSS Clamping

At connection startup, both TCP endpoints advertise MSS in SYN packets. MSS states the maximum amount of TCP data the receiver can accept in one segment per its advertised limit. The sender must also consider path PMTU and actual header sizes to avoid creating oversized packets.

If a tunnel lowers MTU while endpoints still advertise MSS based on MTU 1500, TCP can generate segments too large for the tunnel. If PMTUD works, the source can shrink packets. If ICMP messages are blocked, the connection can hit a PMTU black hole.

Some routers or firewalls support **TCP MSS clamping**: rewriting the MSS value in TCP SYN packets to cap segment sizes to fit the tunnel. For instance, if an IPv4 tunnel has an effective MTU of 1450, base IPv4 TCP MSS can be clamped around 1410 bytes.

MSS clamping is a helper measure for TCP. It does not fix MTU for all protocols, does not replace PMTUD, and does not automatically solve oversized UDP datagrams. Clamping values should reflect actual path overhead, avoiding overly low values that reduce transfer efficiency.

### 5.2. UDP Datagrams and Application Sizing

UDP does not negotiate MSS and does not split large datagrams into multiple smaller datagrams. If an application sends a UDP datagram larger than PMTU:

- IPv4 may fragment the packet if policy and the DF flag permit; otherwise, the packet may be dropped and the source may receive an error.
- IPv6 requires the source to adjust size or fragment itself using a Fragment Header; intermediate routers do not fragment on the source's behalf.
- If a fragment is lost, the application generally receives no complete datagram.

Real-time applications typically choose small payloads to avoid fragmentation and keep latency predictable. For large data, an application can split it into multiple numbered datagrams, check for packet loss, and reassemble at the receiver. That mechanism must account for overhead, retransmissions, congestion control, and buffer limits.

Some protocols like QUIC run over UDP yet implement reliability, congestion control, and PMTU discovery at their own protocol layer. Thus, you cannot assume every UDP application lacks packet-size adaptation merely because raw UDP provides no MSS.

### 5.3. Comparison Example

Suppose effective PMTU over a VPN is 1400 bytes:

| Inner Protocol | Base Headers | Reference Data Limit |
|---|---|---:|
| IPv4 + TCP | 20 bytes IP + 20 bytes TCP | MSS ~1360 bytes |
| IPv6 + TCP | 40 bytes IP + 20 bytes TCP | MSS ~1340 bytes |
| IPv4 + UDP | 20 bytes IP + 8 bytes UDP | UDP payload ~1372 bytes |
| IPv6 + UDP | 40 bytes IP + 8 bytes UDP | UDP payload ~1352 bytes |

These values assume no extension headers or options. With TCP, the sender also adjusts for actual headers. With UDP, the application should choose datagrams less than or equal to the safe path limit, accounting for application protocol and extra headers as well.

## 6. Diagnosing MTU and Tunnels in Practice

### 6.1. Identify Interfaces and Local MTU

On Linux:

```bash
ip link show
ip address show
ip route
```

Inspect a specific interface:

```bash
ip link show dev eth0
```

On Windows:

```powershell
Get-NetIPInterface
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
```

These commands show the MTU configured on local interfaces. They do not tell you the end-to-end PMTU across routers, VPNs, or tunnels.

### 6.2. Probe PMTU with `tracepath`

On many Linux systems, `tracepath` can display hops and discovered PMTU information:

```bash
tracepath -n 203.0.113.10
```

Address `203.0.113.10` belongs to a documentation range; replace it with a test server you are authorized to access. `tracepath` may not work completely if intermediate devices filter probes or ICMP notifications. Results must be cross-checked against actual routes and applications.

### 6.3. Test Unfragmented IPv4 Packets with `ping`

On Linux, you can set the DF bit and pick the ICMP payload size:

```bash
ping -M do -s 1472 203.0.113.10
```

With a 20-byte IPv4 header and 8-byte ICMP header, a 1472-byte payload produces a 1500-byte total IP packet. If the path has a lower PMTU, the source may receive a fragmentation-needed notification or send error.

On Windows:

```powershell
ping -f -l 1472 203.0.113.10
```

`-f` disallows fragmentation in the IPv4 test; `-l` sets the number of ICMP data bytes. You can decrease the size step by step to find the working threshold. When PMTU is unknown beforehand, binary search is faster than stepping byte by byte.

These tests only measure the path of ICMP probes at that point in time. Devices may deprioritize or filter ICMP, and actual TCP/UDP traffic may take a different route. Ping success does not prove every protocol shares the exact same PMTU.

### 6.4. Observe with tcpdump and Wireshark

On Linux, you can capture ICMP/ICMPv6 to spot messages related to oversized packets:

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

In Wireshark, you can look for:

- IPv4 ICMP Destination Unreachable / Fragmentation Needed.
- ICMPv6 Packet Too Big.
- IPv4 fragments or IPv6 Fragment Header.
- TCP SYN/SYN-ACK and advertised MSS values.
- TCP retransmissions, duplicate ACKs, or unusual stalls when sending large data.
- Large UDP datagrams lost or appearing incomplete at the capture point.

When comparing captures at both ends of a tunnel, take care to distinguish inner packets from outer packets. Capturing on a tunnel interface may show inner packets; capturing on a physical interface may show encapsulated packets. NIC offload or capture location can also make displayed packet sizes differ from actual frames on the wire.

### 6.5. Isolation Workflow

When a connection fails only on large data, proceed in order:

1. Identify whether the application uses TCP or UDP, IPv4 or IPv6, and the actual destination.
2. Record the MTU on endpoint, tunnel, and gateway interfaces.
3. Determine the route using routing tables and trace tools; check for VPN, PPPoE, VXLAN, or nested tunnels.
4. Estimate inner MTU by subtracting total encapsulation overhead from underlay PMTU.
5. Test increasing packet sizes with an appropriate tool; for IPv4 you can use DF ping.
6. Check whether ICMP Fragmentation Needed or Packet Too Big reaches the source.
7. For TCP, check MSS in SYN, retransmissions, and whether MSS clamping is applied properly.
8. For UDP, check application datagram size and whether fragmentation occurs.
9. Adjust MTU/MSS step by step, then retest small data, large data, and bidirectional traffic.

Do not simply lower MTU arbitrarily until the error disappears. Document the MTU of each segment and calculate overhead to avoid masking misconfigurations in tunnels or intermediate devices.

### 6.6. Symptoms and Investigation Directions

| Symptom | Possibilities to Check |
|---|---|
| TCP handshake succeeds, but large data transfers hang | PMTU black hole, blocked ICMP Fragmentation Needed/Packet Too Big, or wrong tunnel MTU. |
| VPN connects, but some websites fail to load fully | Inner MTU too large, MSS not adjusted, or PMTUD not working across tunnel. |
| Small ping succeeds, large DF ping fails | PMTU is lower than tested packet size or ICMP notifications are filtered. |
| Jumbo frames work between hosts on same switch, fail across router | Router or a Layer 3 hop does not support the corresponding MTU. |
| Small UDP works, large datagrams are dropped | Datagrams exceed PMTU, get fragmented, or application does not handle size errors. |
| Only IPv6 hits oversized-packet errors | ICMPv6 Packet Too Big blocked, MTU misconfigured, or extension headers not accounted for. |
| Performance drops after enabling a second tunnel | Combined overhead of encapsulation layers leaves inner MTU smaller than expected. |

Symptoms are hypotheses to test, not standalone proof. Cross-check captures, routes, MTUs, and application behavior.

## 7. Safe MTU Configuration Principles

- **Measure before changing.** Determine actual PMTU and tunnel overhead rather than assuming default NIC MTU.
- **Align all segments carrying jumbo frames.** Check NICs, switches, VLANs, routers, hypervisors, bridges, and endpoints.
- **Account for nested tunnels.** Every encapsulation layer consumes part of the outer packet's MTU.
- **Permit essential ICMP.** PMTUD needs Fragmentation Needed or Packet Too Big notifications; control specific types/messages rather than blocking all ICMP.
- **Use MSS clamping with justification.** It can serve as a compatibility measure for TCP across tunnels, though it does not adjust UDP and does not replace proper PMTU configuration.
- **Avoid IP fragmentation when possible.** Choose TCP segment or UDP datagram sizes fitting PMTU to reduce the risk of lost fragments.
- **Test both directions and varied traffic.** Forward and return paths can be asymmetric; test small packets, large packets, TCP, UDP, and both IPv4/IPv6 if supported.
- **Record configurations and results.** Save old/new MTUs, tunnel overhead, MSS, test routes, and before/after measurements for easy rollback and troubleshooting.

## 8. Self-Check

**Scenario 1:** An Ethernet network has an MTU of 1500. A server needs to send TCP over IPv4 with base headers. What is the reference MSS? If the same connection traverses a tunnel reducing inner MTU to 1450 bytes, roughly what is the MSS?

**Hint:** With MTU 1500, MSS is `1500 - 20 - 20 = 1460 bytes`. With inner MTU 1450, MSS is `1450 - 20 - 20 = 1410 bytes`.

**Scenario 2:** VPN handshake succeeds and small pings work, yet large file transfers stall. What would you check?

**Hint:** Check tunnel MTU, encapsulation overhead, PMTU, ICMP Fragmentation Needed/Packet Too Big, and MSS in TCP SYN. This is a common symptom when PMTUD fails to operate.

**Scenario 3:** A UDP application sends 3,000-byte datagrams over a path with a 1400-byte PMTU. What can happen?

**Hint:** Packets may be fragmented in IPv4 if allowed; IPv6 requires the source to handle fragmentation itself. If one fragment is lost or a device filters fragments, the application will not receive the complete datagram. The application should split the payload or use an appropriate transport mechanism.

**Scenario 4:** Two servers on the same switch transfer data well with MTU 9000, yet connections across a router lose packets. What needs verification?

**Hint:** Check the MTU on the router ports and each Layer 3 hop. Jumbo frames work end-to-end only if the entire relevant path supports that size.

## Conclusion

MTU limits the network-layer packet size on a link; jumbo frames allow larger packets across uniformly configured networks. Tunnels add headers and encapsulation fields, reducing the effective MTU of inner packets by the total overhead. PMTUD helps the source find an appropriate packet size, though it can fail if necessary ICMP notifications are blocked. For TCP, MSS and MSS clamping affect the data size per segment; for UDP, the application must pick suitable datagram sizes because UDP does not negotiate MSS. Combining overhead calculations, PMTU measurements, and packet analysis helps resolve large-data transfer issues across LANs, VPNs, and overlay networks.
