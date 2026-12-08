# MTU, Fragmentation, and Size Limits Along the Path

Every network link can carry only a maximum data unit determined by its technology and configuration. This limit is commonly called the **Maximum Transmission Unit (MTU)**. When an IP packet exceeds the MTU of a link along the path, the packet must be handled appropriately: IPv4 may fragment if policy allows, IPv6 requires routers not to fragment transit packets so the source must adjust size, or the transport/application layer must send data in smaller units.

MTU affects more than throughput. If a packet is too large and ICMP error messages are blocked, a connection can fall into a **PMTU black hole**: the TCP handshake succeeds, yet large data transfers stall or fail. Understanding MTU, Path MTU Discovery, IPv4/IPv6 fragmentation, and TCP MSS helps diagnose this class of failure.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish link MTU from the Path MTU of an IP path.
- Distinguish the sizes of Ethernet frames, IP packets, TCP segments, and UDP datagrams.
- Calculate Path MTU from the MTUs of individual hops.
- Explain how IPv4 fragments packets and reassembles them at the destination.
- Read the Identification, DF, MF, and Fragment Offset fields in IPv4.
- Explain why IPv6 routers do not fragment transit packets.
- Distinguish ICMP Fragmentation Needed from ICMPv6 Packet Too Big.
- Describe PMTUD, PLPMTUD, and DPLPMTUD.
- Compute typical TCP MSS from MTU and distinguish MSS from MTU.
- Analyze the impact of VLANs, PPPoE, VPNs, and tunnel overhead.
- Use `ping`, `tracepath`, `tcpdump`, and Wireshark to inspect MTU.
- Recognize a PMTU black hole and propose safe mitigations.

## 1. What Is MTU?

**MTU (Maximum Transmission Unit)** is the maximum size of a data unit that a protocol or link can carry in a single transmission as defined for the corresponding layer. In IP networks, saying "interface MTU 1500" typically means IP packets up to 1500 bytes in total length can be sent through that interface.

MTU is a size limit, not a transmission speed. A larger MTU can reduce the number of packets required for the same amount of data and lower some per-packet overhead, but it also makes packets larger and can increase costs when retransmitting or handling errors.

### How Does MTU Differ From Frame Size?

On standard Ethernet:

- Ethernet payload can carry an IP packet up to 1500 bytes when MTU is configured to 1500.
- The basic Ethernet header is 14 bytes.
- The Frame Check Sequence (FCS) is 4 bytes at the end of the frame.
- The Preamble and Start Frame Delimiter are transmitted at the physical layer and are not counted in the IP MTU.

Thus, a basic Ethernet frame carrying a 1500-byte IP packet has a total size of 1518 bytes including header and FCS, excluding preamble and inter-frame gap. An 802.1Q VLAN tag adds 4 bytes to the frame. Network devices usually support correspondingly larger tagged frames, though maximum frame limits must still be verified across all involved devices.

MTU 1500 does not mean the Ethernet frame itself is only 1500 bytes long. It usually means the Layer 3 payload carried inside the Ethernet frame is at most 1500 bytes.

## 2. Data Units Not to Confuse

An application sends data through multiple layers. Each layer adds its own header:

```text
Application:     Application data
Transport layer: TCP header + TCP data
IP layer:        IP header + TCP segment
Link layer:      Ethernet header + IP packet + FCS
```

| Term | Layer | Contents |
|---|---|---|
| Ethernet frame | Data Link | Ethernet header, payload, and FCS |
| IP packet/datagram | Network | IP header and IP payload |
| TCP segment | Transport | TCP header and TCP data |
| UDP datagram | Transport | UDP header and UDP data |
| Application message | Application | Data unit defined by the protocol/application |

When an interface has an IP MTU of 1500, the entire IP packet (IP header plus payload) must fit within 1500 bytes. The TCP header, UDP header, and application data all reside inside the IP packet's payload.

## 3. Link MTU and Path MTU

**Link MTU** is the MTU of one specific link. **Path MTU (PMTU)** is the smallest MTU along the entire IP path between source and destination in the direction under consideration.

If a path has three links with MTUs of 1500, 1492, and 9000 bytes respectively, then:

\[
PMTU = \min(1500,1492,9000)=1492\ bytes
\]

The sender must ensure IP packets do not exceed 1492 bytes if it wants to avoid fragmentation or packet-too-big errors along that path.

```mermaid
flowchart LR
    S[Host A] -->|MTU 1500| R1[Router 1]
    R1 -->|MTU 1492| R2[Router 2]
    R2 -->|MTU 9000| D[Server B]
    P[Path MTU = 1492] -.-> R2
```

Path MTU can differ by direction. The path from A to B may traverse different links than the path from B back to A, so forward and return PMTUs are not necessarily equal. PMTU can also change when routing shifts or tunnels are enabled/disabled.

### Why Can a Packet Valid on the Source Network Still Be Too Large?

A host may attach to a 1500-MTU Ethernet LAN and generate 1500-byte packets. However, if a downstream router forwards over a 1492-MTU PPPoE link or a tunnel whose overhead shrinks the effective MTU, that packet may not fit the next link.

You cannot check only the source host's NIC MTU and conclude the packet will reach its destination.

## 4. MTU of Ethernet, VLAN, PPPoE, and Jumbo Frames

### Standard Ethernet

The common Ethernet IP MTU is 1500 bytes. This is the typical value on LANs and many enterprise IP networks.

### 802.1Q VLAN

A VLAN tag adds 4 bytes to an Ethernet frame. Many switches and NICs support correspondingly larger frames so they can still carry a 1500-byte IP packet plus the VLAN tag. However, not all devices or circuits accept the same maximum frame size; verify frame limits across the entire Layer 2 path.

A VLAN tag does not automatically mean IP MTU must drop by 4 bytes. What matters is whether intermediate devices accept tagged frames of that size.

### PPPoE

PPPoE and PPP add a combined 8 bytes of overhead relative to standard Ethernet payload. If the maximum Ethernet payload is 1500 bytes and larger frames are not supported, IP MTU is typically reduced to 1492 bytes:

\[
1500 - 8 = 1492\ bytes
\]

Some providers or devices support slightly larger frames ("baby jumbo") to preserve a 1500-byte IP MTU over PPPoE. Always verify actual configuration instead of assuming every PPPoE link shares the same MTU.

### Jumbo Frames

Jumbo frames are Ethernet frames larger than standard size, commonly configured with an MTU around 9000 bytes in data centers or storage networks. "Jumbo 9000" is a widespread convention rather than a single mandatory value for all Ethernet.

For jumbo frames to work reliably, NICs, switches, virtual switches, routers, and any tunnels along the path must support the corresponding size. If even one hop does not support it, large packets may be dropped or require alternative handling.

## 5. Tunnels Reduce Effective MTU

A tunnel encapsulates one packet inside another packet. The outer header increases the size transmitted on the underlay, so the inner packet size must shrink to avoid exceeding MTU.

For example, VXLAN running over an underlay with 1500 IP MTU, ignoring extensions/options and other overhead:

- Outer IPv4 header: 20 bytes.
- UDP header: 8 bytes.
- VXLAN header: 8 bytes.
- Total outer IP-layer encapsulation overhead: 36 bytes.

Thus, the inner packet can be at most:

\[
1500 - 20 - 8 - 8 = 1464\ bytes
\]

If the outer IPv6 header is 40 bytes:

\[
1500 - 40 - 8 - 8 = 1444\ bytes
\]

This calculation illustrates basic VXLAN; outer VLANs, Geneve options, IPsec, GRE, extension headers, or nested encapsulation can add further overhead. Tunnel MTU must account for all actual headers.

### IPsec Example

IPsec can add an ESP header, sequence number, initialization vector/nonce, padding, authentication tag, and an outer IP header in tunnel mode. Overhead depends on algorithms, mode, NAT traversal, and configuration. Never assume a single fixed overhead number for every IPsec tunnel; calculate inner MTU from actual parameters.

## 6. What Happens When a Packet Exceeds MTU?

When an IP packet exceeds the next link's MTU, several outcomes are possible:

- An IPv4 router may fragment the packet if the DF bit is unset and policy allows.
- An IPv4 router must drop the packet if DF is set and send an ICMP Fragmentation Needed message, if able to send notifications.
- An IPv6 router does not fragment transit packets; it drops oversized packets and sends ICMPv6 Packet Too Big.
- The sender may reduce packet size, fragment IPv6 at the source when needed, or have the transport/application layer split data into smaller units.
- If ICMP notifications are blocked and the sender does not adapt, the connection may hit a PMTU black hole.

Fragmentation divides an IP packet into smaller pieces to traverse a lower-MTU link. For TCP, it is generally better to adjust segment size upfront rather than relying on IP fragmentation.

## 7. IPv4 Fragmentation

IPv4 includes a fragmentation mechanism. Either the source or an intermediary router may split an IP packet into multiple fragments if needed and if the DF bit does not forbid it.

### Relevant IPv4 Fields

- **Identification:** fragments of the same datagram carry the same Identification value so the destination can reassemble them.
- **DF (Don't Fragment):** if 1, routers must not fragment the packet.
- **MF (More Fragments):** 1 if additional fragments follow; the final fragment has MF = 0.
- **Fragment Offset:** position of this fragment's data within the original payload, measured in 8-byte units.
- **Total Length:** total length of the current fragment, including its IPv4 header and fragment data.

Each fragment carries its own IPv4 header. The header checksum is recomputed for each fragment's header. Fragments may arrive at the destination out of order; the IP destination host buffers them for reassembly.

### IPv4 Fragmentation Example

Suppose an IPv4 datagram has:

- IPv4 header: 20 bytes, no options.
- Payload: 4000 bytes.
- Total Length: 4020 bytes.
- Next link MTU: 1500 bytes.

Each fragment needs a 20-byte header, leaving up to 1480 bytes of data per fragment. Because offset is counted in 8-byte units, the data size of every non-final fragment must be a multiple of 8. 1480 is divisible by 8.

| Fragment | Payload bytes | Total Length | Fragment Offset | MF |
|---|---:|---:|---:|---:|
| 1 | 1480 | 1500 | 0 | 1 |
| 2 | 1480 | 1500 | 185 | 1 |
| 3 | 1040 | 1060 | 370 | 0 |

Fragment 2's offset is `1480 / 8 = 185`; fragment 3 begins at byte `2960`, so its offset is `2960 / 8 = 370`. All fragments share the same Identification and corresponding source/destination/protocol fields.

```mermaid
flowchart TD
    ORIG[IPv4 packet: 4020 bytes] --> FRAG[Router fragments to MTU 1500]
    FRAG --> F1[Fragment 1<br/>1500 bytes<br/>offset 0, MF=1]
    FRAG --> F2[Fragment 2<br/>1500 bytes<br/>offset 185, MF=1]
    FRAG --> F3[Fragment 3<br/>1060 bytes<br/>offset 370, MF=0]
    F1 --> DEST[Destination receives and reassembles]
    F2 --> DEST
    F3 --> DEST
```

### Reassembly at the Destination

Intermediary routers do not reassemble fragments. The final IP destination collects fragments belonging to the same datagram, orders them by Fragment Offset, and reassembles them once all data arrives. If one fragment is missing, the datagram cannot be reconstructed; the reassembly buffer may be discarded after a timeout.

This means losing a single fragment causes the entire datagram to be discarded, even if all other fragments arrived. If the datagram carried a TCP segment, TCP must retransmit the data; if it carried UDP, the application may not receive the complete datagram.

### DF and ICMP Fragmentation Needed

If an IPv4 packet has DF = 1 and a router encounters a link MTU smaller than the packet, the router cannot fragment it. The router drops the packet and typically sends ICMP Destination Unreachable, Type 3 Code 4 (*Fragmentation Needed and Don't Fragment was Set*). The message may carry the Next-Hop MTU so the sender can adjust packet size.

DF is used in classic Path MTU Discovery. If this ICMP message is blocked by a firewall, the sender may keep transmitting oversized packets without realizing it must shrink them.

## 8. IPv6 Fragmentation

IPv6 handles fragmentation differently from IPv4:

- IPv6 routers **do not fragment transit packets**.
- If a packet exceeds the outgoing link's MTU, the router drops the packet and sends ICMPv6 Packet Too Big back to the source.
- The source may reduce packet size or create fragments itself using a Fragment extension header.
- Only the destination reassembles IPv6 fragments.

IPv6 has no DF bit like IPv4 because routers are never permitted to fragment transit packets. Fragmentation is performed only at the source when necessary.

### Fragment Extension Header

IPv6 uses a Fragment extension header to describe fragments:

- Identification: identifies fragments belonging to the same datagram.
- Fragment Offset: position of the fragment data, in 8-byte units.
- M flag: indicates whether more fragments follow.

Fragments of a datagram share the same Identification and are reassembled at the destination. Not every IPv6 packet carries a Fragment header; only packets fragmented by the source include it.

### IPv6 Minimum Link MTU

IPv6 requires every link to be able to carry IPv6 packets of at least 1280 bytes. If a link technology cannot natively transmit 1280-byte packets, the link layer must provide fragmentation/reassembly or an adaptation mechanism so IPv6 still sees a minimum link MTU of 1280 bytes.

1280 MTU is the minimum for an IPv6 link, not a statement that every Internet Path MTU is 1280. Actual PMTU can be larger.

### ICMPv6 Packet Too Big

When a router cannot forward a packet because it exceeds the link MTU, it sends ICMPv6 Type 2 Code 0 (*Packet Too Big*) to the source, including the next-hop MTU. The source uses this information to shrink packet size or fragment at the source.

Do not block ICMPv6 Packet Too Big in firewalls. Blocking it can break IPv6 PMTUD and create black holes.

## 9. Comparing IPv4 and IPv6 Fragmentation

| Property | IPv4 | IPv6 |
|---|---|---|
| Can transit routers fragment? | Yes, if DF=0 and policy permits | No |
| Can the source fragment? | Yes | Yes, using Fragment extension header |
| Forbidding fragmentation | DF flag | Routers do not fragment by IPv6 design |
| Oversized packet notification | ICMP Type 3 Code 4 | ICMPv6 Type 2 Code 0 |
| Offset | Fragment Offset in 8-byte units | Fragment Offset in 8-byte units |
| Reassembly | Final destination | Final destination |
| Minimum link MTU | No universal minimum comparable to IPv6 | 1280 bytes |

IPv6 shifts the responsibility for adjusting packet size to the source. This avoids router fragmentation on transit paths and encourages PMTUD to work properly.

## 10. Path MTU Discovery (PMTUD)

**Path MTU Discovery** allows a sender to find the maximum packet size that can traverse the path to the destination without router fragmentation.

### Classic PMTUD for IPv4

1. The sender transmits packets with DF = 1.
2. If a packet exceeds a hop's MTU, the router drops the packet.
3. The router sends ICMP Fragmentation Needed, potentially including the next-hop MTU.
4. The sender updates its cached PMTU for the path/destination and sends smaller packets.
5. The process repeats until packets fit every link.

### PMTUD for IPv6

1. The sender transmits packets at its current size.
2. A router with a smaller link MTU drops the packet and sends ICMPv6 Packet Too Big.
3. The sender updates PMTU and reduces packet size or fragments at the source.
4. Smaller packets proceed along the path.

```mermaid
sequenceDiagram
    participant S as Source
    participant R as Router with smaller MTU
    participant D as Destination
    S->>R: Packet larger than next-hop MTU
    R--xD: Do not forward oversized packet
    R-->>S: ICMP Fragmentation Needed / Packet Too Big
    S->>S: Update PMTU
    S->>R: Send smaller packet
    R->>D: Forward successfully
```

PMTU is typically cached per destination or route/socket. When routes change, stale cache entries may no longer reflect the new path; implementations may need cache updates or expiration.

## 11. PMTU Black Hole

A **PMTU black hole** occurs when oversized packets are dropped due to MTU limits, yet ICMP Fragmentation Needed or Packet Too Big messages never reach the sender. The sender does not shrink packet size and continues transmitting oversized packets.

Common symptoms:

- Small pings succeed while large pings fail.
- TCP handshake completes, yet file transfers or loading large pages hang.
- Some applications work while others time out.
- Connections over VPN/PPPoE fail while accessing the same service over LAN works normally.
- One transfer direction works while the other fails due to asymmetric PMTU.

### Common Causes

- Firewalls blocking ICMP Fragmentation Needed or ICMPv6 Packet Too Big.
- Routers sending ICMP, but the return path to the source fails.
- Tunnel overhead making inner MTU exceed underlay capacity.
- Inconsistent interface MTUs across hosts, virtual switches, and routers.
- Intermediary devices mishandling ICMP or fragments.

### Mitigations

- Permit necessary PMTUD ICMP types through firewalls under appropriate policy.
- Configure proper MTUs on tunnels and involved interfaces.
- Use TCP MSS clamping when needed for compatibility with tunnels or devices that mishandle PMTUD.
- Use PLPMTUD/DPLPMTUD in supporting protocols to avoid total reliance on ICMP.
- Inspect packet captures on both sides of a suspected hop to pinpoint where packets are dropped.

Do not block all ICMP as a default security measure. Certain ICMP types are essential for normal IP operation, including MTU notifications.

## 12. Packetization Layer PMTUD (PLPMTUD and DPLPMTUD)

Classic PMTUD relies on ICMP from routers. If ICMP is filtered, the sender may not receive necessary notifications. **Packetization Layer PMTUD (PLPMTUD)** adds packet-size probing at the transport/packetization layer using probes and acknowledgments.

Overview:

1. Send packets/probes of a chosen size.
2. Observe acknowledgments at the packetization or application layer.
3. If probes are acknowledged, the size limit can be increased.
4. If probes fail, retry or reduce size according to the algorithm.
5. Maintain a verified safe size while continuing to probe.

**DPLPMTUD** (*Datagram Packetization Layer PMTUD*) applies this principle to datagram protocols, such as UDP-based transports. It is useful when the application/protocol can recognize probes and acknowledgments at its own layer.

PLPMTUD does not mean blindly sending oversized packets. The algorithm requires timeouts, probes distinguishable from ordinary packet loss, and safe bounds. When valid ICMP Packet Too Big messages arrive, implementations can still use them as supporting signals.

## 13. TCP MSS and Its Relationship to MTU

**Maximum Segment Size (MSS)** is the maximum amount of TCP data an endpoint advertises it can receive in a single segment, excluding the TCP header and IP header.

MSS is typically computed by subtracting basic IP and TCP headers from MTU:

\[
MSS = MTU - IP\ header - TCP\ header
\]

With a 1500 MTU and basic headers:

- IPv4: `1500 - 20 - 20 = 1460` bytes.
- IPv6: `1500 - 40 - 20 = 1440` bytes.

These figures assume no IP options or TCP options reduce the space available for data in a given packet. TCP timestamps, SACK, and other options lengthen the TCP header; actual payload in a packet may be smaller than the advertised MSS.

### When Is MSS Exchanged?

The MSS option is typically sent in TCP SYN segments. Each endpoint advertises the MSS it can receive. MSS values may differ in each direction. A TCP sender uses the MSS advertised by its peer while also respecting PMTU and other constraints when constructing segments.

### MSS Clamping

Routers/firewalls can rewrite the MSS in TCP SYN packets to cap segment sizes—for example, lowering MSS when traffic crosses PPPoE or VPN links. This technique is commonly called **MSS clamping**.

MSS clamping can reduce TCP PMTU failures, yet:

- It applies only to matching TCP handshakes/segments.
- It does not fix UDP datagram sizes or protocols that do not use TCP MSS.
- It does not replace proper MTU configuration and permitting ICMP.
- It can lower throughput if MSS is clamped lower than necessary.

## 14. UDP and Datagram Size

UDP has no MSS mechanism equivalent to TCP. The application decides UDP datagram size; IP may fragment according to IP version rules, or packets may be dropped if they exceed MTU without an appropriate mechanism.

A UDP datagram consists of an 8-byte UDP header and payload. The total IP packet also includes the IP header and any extension headers/options.

UDP applications should keep datagram sizes within PMTU to avoid fragmentation. If a datagram is fragmented and a single fragment is lost, the entire datagram cannot be reassembled. Some protocols over UDP, such as QUIC, implement their own PMTU/packet-size discovery and protocol-level retransmission when needed.

Do not assume every UDP application automatically splits a large message into smaller datagrams. Application-layer segmentation must be explicitly designed with numbering and reassembly if the protocol requires it.

## 15. Calculating Packet Sizes in Common Scenarios

### Example A: TCP Over 1500-MTU Ethernet

With IPv4 without options and basic TCP header:

\[
1500 - 20 - 20 = 1460\ bytes\ TCP\ data
\]

With IPv6 without extension headers and basic TCP header:

\[
1500 - 40 - 20 = 1440\ bytes\ TCP\ data
\]

### Example B: PPPoE 1492 MTU

With basic IPv4/TCP:

\[
1492 - 20 - 20 = 1452\ bytes\ MSS
\]

If a host still sends segments using MSS 1460 while the path can carry IP packets of at most 1492, packets can exceed MTU. PMTUD or MSS clamping helps adjust this.

### Example C: VXLAN Over 1500-MTU IPv4 Underlay

Basic overhead is 20-byte outer IPv4 + 8-byte UDP + 8-byte VXLAN = 36 bytes. The maximum inner packet so the outer IP packet fits within 1500 bytes is:

\[
1500 - 36 = 1464\ bytes
\]

If the inner packet is basic IPv4/TCP, the maximum inner MSS is roughly:

\[
1464 - 20 - 20 = 1424\ bytes
\]

This is an illustrative calculation; all actual headers must be added and outer path MTU verified.

### Example D: ICMP Ping to Test 1500 MTU

With IPv4, an ICMP Echo packet typically has a 20-byte IP header and an 8-byte ICMP header. The maximum payload for a 1500-byte total IP packet is:

\[
1500 - 20 - 8 = 1472\ bytes
\]

With IPv6 without extension headers:

\[
1500 - 40 - 8 = 1452\ bytes
\]

Calculations must be adjusted if IP options, IPv6 extension headers, or encapsulation are present.

## 16. Performance Impact of Fragmentation

Fragmentation allows a packet to traverse a smaller-MTU link in some cases, yet carries costs:

- Every fragment requires an additional IP header.
- The destination must buffer and collect all fragments before passing the datagram upward.
- Losing one fragment invalidates the entire datagram.
- Fragments can arrive out of order and consume reassembly buffers.
- Firewalls/NATs/load balancers may process fragments more complexly since non-initial fragments lack TCP/UDP ports.
- Some network devices process fragments slower than the fast path or apply different policies.

For TCP, reducing MSS/segment size appropriately is usually more efficient than letting routers fragment IP packets. For UDP, applications should pick datagram sizes within PMTU or segment at the application layer.

## 17. Security and Fragment Handling

Fragmentation can introduce additional attack surface:

- Overlapping or malformed fragments may be handled differently across operating systems.
- Attackers may send incomplete fragment sets that never reassemble in order to exhaust memory.
- Non-initial fragments lack transport headers, complicating firewall classification.
- Tiny fragments might evade simple filters if devices do not reassemble or inspect consistently.

Modern systems typically validate fragment sanity, bound reassembly memory/timeouts, and enforce clear policies. Avoid blindly dropping all fragments, as that can break valid applications; policies should match architecture and protocol requirements.

## 18. Diagnosing MTU on Linux and Windows

### Checking Interface MTU

Linux:

```bash
ip link show dev eth0
ip -br link
```

Windows PowerShell:

```powershell
Get-NetIPInterface | Format-Table InterfaceAlias,AddressFamily,NlMtu,ConnectionState
```

Check physical interfaces, bridges, VLANs, veth pairs, tunnels, and virtual NICs involved in the path.

### Testing Path MTU With Unfragmented Ping

Linux IPv4:

```bash
ping -4 -M do -s 1472 203.0.113.10
```

With a 20-byte IPv4 header and 8-byte ICMP header, a 1472-byte payload produces a 1500-byte IP packet. To find a lower limit, reduce the payload or perform a binary search.

Windows IPv4:

```powershell
ping -f -l 1472 203.0.113.10
```

Linux can use `tracepath` to observe PMTU:

```bash
tracepath -4 -n 203.0.113.10
tracepath -6 -n 2001:db8::10
```

With a 1500-byte IPv6 MTU, a basic 40-byte IPv6 header plus 8-byte ICMPv6 header gives a maximum Echo payload of 1452 bytes by simple subtraction. You can test `ping -6 -s 1452 <destination>` on systems supporting appropriate PMTU configuration; `tracepath -6` or packet captures help verify further.

A failed ping does not necessarily prove MTU is too large: the destination or a firewall may block Echo Request/Reply. Cross-check with `tracepath`, ICMP Packet Too Big/Fragmentation Needed, and captures along the path.

### Capturing MTU ICMP Notifications

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

Look for:

- IPv4 ICMP Destination Unreachable, Type 3 Code 4.
- ICMPv6 Packet Too Big, Type 2 Code 0.

### Observing Fragments

```bash
sudo tcpdump -ni eth0 'ip'
```

Wireshark can display IPv4 `More Fragments` and `Fragment Offset`, or IPv6 Fragment extension headers. Example filters:

```text
ip.flags.mf == 1 || ip.frag_offset > 0
ipv6.fraghdr
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
```

### Checking TCP MSS and PMTU

```bash
ss -ti
```

On Linux, TCP info output can display metrics such as MSS, retransmissions, and PMTU depending on kernel/socket. Packet captures at SYN show the MSS option advertised by both peers. If MSS exceeds what the tunnel/path supports, inspect PMTUD and MSS clamping configuration.

## 19. Workflow for Investigating a PMTU Black Hole

1. Confirm the failure is size-dependent: small data passes while large transfers fail.
2. Check MTU on the host and all intermediate interfaces under your control.
3. Determine the actual path using route lookup/traceroute/tracepath.
4. Test IPv4 ping with DF across increasing sizes; for IPv6, inspect Packet Too Big and PMTU.
5. Capture ICMP at the source host and observable router/firewall points.
6. Check tunnel overhead, PPPoE, VLANs, virtual switches, and encapsulation.
7. Verify whether firewalls permit ICMP Fragmentation Needed and ICMPv6 Packet Too Big.
8. Inspect MSS options in TCP SYN and evaluate whether MSS clamping is needed.
9. Verify using real data transfers in both directions.
10. After fixing, recheck throughput, retransmissions, and related UDP/IPv6 applications.

Do not arbitrarily lower MTU across the board. Overly small MTUs increase packet counts, overhead, and CPU load. Locate the specific bottleneck and select appropriate values for the tunnel/interface.

## 20. Common Mistakes

**Confusing 1500 MTU with a 1500-byte Ethernet frame.** IP MTU typically measures the Layer 3 packet; Ethernet header and FCS sit outside that payload.

**Assuming Path MTU equals the source NIC's MTU.** PMTU is the minimum value across the entire path.

**Assuming IPv6 routers fragment like IPv4 routers.** IPv6 routers do not fragment transit packets; they send Packet Too Big.

**Assuming every oversized IPv4 packet is fragmented.** DF=1 forbids router fragmentation; the packet is dropped and the source needs ICMP notification.

**Blocking all ICMP.** This can break PMTUD and cause connections to hang on large packets.

**Equating MSS with MTU.** MSS is TCP data size only, whereas MTU is the IP packet/link payload size depending on context.

**Assuming MSS clamping fixes UDP.** MSS applies only to TCP; UDP needs PMTU awareness or its own packetization logic.

**Assuming a VLAN tag always shrinks IP MTU by 4 bytes.** The tag adds frame overhead; supporting a 1500 IP MTU depends on device frame size limits.

**Forgetting tunnel overhead.** A 1500-byte inner packet plus outer headers can exceed a 1500-byte underlay MTU.

**Concluding large ping failure definitely means an MTU issue.** ICMP Echo may be blocked; corroborate with `tracepath` and packet captures.

## 21. Design and Operations Checklist

- Document the IP MTU of every interface and the frame sizes supported by devices.
- Account for overhead of VLANs, PPPoE, VXLAN, GRE, IPsec, and nested tunnels.
- Determine PMTU in each direction and per traffic/tunnel type.
- Allow ICMP Fragmentation Needed and ICMPv6 Packet Too Big back to senders.
- Prefer avoiding IPv4 fragmentation for TCP traffic via working PMTUD.
- Use TCP MSS clamping when needed for compatibility, calculated from actual inner/path MTU.
- For UDP, bound datagrams to PMTU or use protocol packetization/discovery.
- Test jumbo frames end-to-end before enabling them in production.
- Monitor fragments, reassembly failures, ICMP PTB, TCP retransmissions, and interface drops.
- Test both IPv4/IPv6, both directions, and paths with/without VPN.

## Self-Check Questions

1. How does MTU differ from Path MTU?
2. Why does an Ethernet MTU of 1500 not mean the frame is only 1500 bytes long?
3. If three links have MTUs of 1500, 1492, and 9000, what is the PMTU?
4. Which fields does IPv4 use to identify and reassemble fragments?
5. Why is Fragment Offset measured in 8-byte units?
6. With a 4000-byte IPv4 payload, 20-byte header, and 1500 MTU, how many fragments are needed and what are their offsets?
7. How does an IPv6 router handle a packet larger than the link MTU?
8. Which ICMP messages tell the sender to reduce packet size in IPv4 and IPv6?
9. Why can blocking ICMP create a PMTU black hole?
10. What is the basic IPv4/TCP MSS on a 1500 MTU?
11. Why does MSS clamping not solve UDP datagram sizing?
12. What is the basic VXLAN IPv4 overhead (outer IP + UDP + VXLAN) in bytes?

### Suggested Answers

- Link MTU is a single link's limit; PMTU is the smallest MTU along the IP path in the direction considered.
- Ethernet MTU normally measures the IP payload; the Ethernet header and FCS are outside those 1500 bytes.
- PMTU is 1492 bytes.
- Identification, DF, MF, and Fragment Offset.
- Offset expresses position in 8-byte units so the 13-bit field can represent a larger range.
- Three fragments: payloads 1480, 1480, 1040 bytes; offsets 0, 185, 370; MF values 1, 1, 0 respectively.
- IPv6 routers drop the oversized packet and send ICMPv6 Packet Too Big; the source shrinks packet size or fragments.
- IPv4 ICMP Type 3 Code 4; IPv6 ICMPv6 Type 2 Code 0.
- The sender never receives MTU feedback and keeps sending oversized packets that get dropped.
- `1500 - 20 - 20 = 1460` bytes.
- UDP has no TCP MSS option; applications/protocols must adjust datagrams separately.
- 20 + 8 + 8 = 36 bytes, excluding additional headers/options.

## Key Takeaways

MTU is the size limit of one link; Path MTU is the smallest value along the entire path. An Ethernet IP MTU of 1500 excludes the Ethernet header and FCS. Tunnels, PPPoE, and certain encapsulations shrink effective MTU; VLAN tags add frame overhead without automatically forcing IP MTU reductions if devices support larger frames. IPv4 can fragment when DF=0; fragments carry the same Identification, MF, and Fragment Offset, and are reassembled at the destination. IPv6 routers do not fragment transit packets, sending ICMPv6 Packet Too Big instead; the source reduces size or fragments itself. PMTUD requires ICMP Fragmentation Needed/Packet Too Big to reach senders; blocking them can cause PMTU black holes. TCP MSS is the advertised maximum TCP data size, not MTU; MSS clamping affects TCP only. When diagnosing, measure PMTU in each direction, calculate tunnel overhead, capture ICMP, and verify actual packet sizes before altering MTU.
