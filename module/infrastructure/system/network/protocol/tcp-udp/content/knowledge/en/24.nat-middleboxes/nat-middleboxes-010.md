# VPNs, Tunnels, and Resulting MTU Issues

VPNs and tunnels encapsulate original packets inside outer packets to traverse an intermediate network. Encapsulated packets carry additional IP, UDP, GRE, ESP, or tunnel-specific headers. This overhead makes the outer packet larger than the inner packet. If the post-encapsulation packet size exceeds the Path MTU (PMTU) of the outer path, the packet may be fragmented or dropped.

This is a common reason why a VPN completes its handshake and small pings succeed, yet large data transfers become slow, hang, or time out. Some applications send only small packets initially; once TLS, SMB, RDP, file transfers, or large responses begin, oversized packets appear.

To troubleshoot, distinguish the **tunnel interface MTU**, the **outer path MTU**, **PMTU**, pre-encapsulation packet size, and post-encapsulation packet size. Tunnel MTU configuration must leave enough room for all added headers. PMTUD and ICMP messages must function so both ends learn when packets are too large; TCP MSS clamping can reduce TCP segment sizes, though it cannot fix every type of traffic.

In module NETWORK_PROTOCOL_TCP_UDP, this lesson explains why VPNs reduce effective MTU, how to calculate overhead, IPv4/IPv6 fragmentation differences, and how to test for PMTU black holes. After this lesson, you will be able to estimate tunnel MTU, recognize oversized-packet symptoms, understand the role of ICMP and MSS clamping, and gather evidence at both ends of a tunnel.

## 1. How do tunnels and encapsulation work?

A tunnel creates a logical link by wrapping the original packet (inner packet) inside a new packet (outer packet). Routers on the intermediate network typically route by the outer header; the receiving tunnel endpoint strips the outer layer (decapsulation) and forwards the inner packet onward.

~~~text
Source host
  |
  | Inner packet: IP + TCP/UDP + data
  v
Tunnel endpoint A
  |
  | Encapsulation: add outer header and tunnel header
  v
Outer packet on intermediate network
  |
  v
Tunnel endpoint B
  |
  | Decapsulation: strip outer header/tunnel header
  v
Inner packet forwarded to destination
~~~

A tunnel can add:

- An outer IPv4 header or IPv6 header.
- A UDP header if the tunnel runs over UDP, such as certain VPNs.
- Protocol headers like GRE, VXLAN, or WireGuard.
- An ESP header, nonce/IV, authentication tag, and padding in IPsec ESP.
- An inner Ethernet header if the tunnel carries Layer 2 frames.

Exact overhead depends on protocol, operating mode, encryption algorithms, options, and the outer IP version. Do not apply a single fixed overhead number to every VPN.

### Inner and outer packets

| Component | Inner Packet | Outer Packet |
|---|---|---|
| Role | Original packet of the application or internal network | Packet used for transport across the intermediate network |
| IP addresses | Endpoint addresses inside the VPN | Tunnel endpoint addresses routable on the underlay |
| Applicable MTU | MTU of the internal network/tunnel | MTU/PMTU of the outer path |
| Intermediate routers | Usually cannot inspect if payload is encrypted | Use the outer header to forward |

Saying a tunnel interface has an MTU of 1400 typically means inner IP packets handed into the tunnel must not exceed that configured limit. The tunnel endpoint must add overhead while keeping outer packets within the underlay's PMTU.

## 2. Tunnel MTU must subtract overhead

Suppose the outer path has a PMTU of 1500 bytes. If the tunnel adds 60 bytes of headers/overhead total, the maximum inner packet size so the outer packet stays within PMTU is:

~~~text
Tunnel MTU ≈ Outer PMTU - Tunnel overhead
           = 1500 - 60
           = 1440 bytes
~~~

This is the basic calculation. In real deployments, accurately account for:

- Outer IP header.
- UDP/GRE/ESP or tunnel headers.
- Nonce/IV, authentication tag, and padding if present.
- Additional headers from nested tunnels or encapsulations.
- Smaller PMTU if the path includes nested VPNs, PPPoE, or overlays.

If there are multiple tunnel layers, subtract the overhead of every layer. For example, a packet may travel inside an IPsec tunnel and then be wrapped inside VXLAN; each layer expands the outer size.

### Example: WireGuard over outer IPv4 and IPv6

For WireGuard transport data, base overhead consists of the outer IP header, UDP header, and WireGuard header/tag, excluding payload-dependent padding and extra headers:

| Component | Outer IPv4 | Outer IPv6 |
|---|---:|---:|
| Base outer IP header | 20 bytes | 40 bytes |
| UDP header | 8 bytes | 8 bytes |
| WireGuard message header and authentication tag | 32 bytes | 32 bytes |
| Base overhead | 60 bytes | 80 bytes |
| Assumed outer PMTU | 1500 bytes | 1500 bytes |
| Estimated inner packet budget | 1440 bytes | 1420 bytes |

WireGuard may add padding for payload alignment; IPv4 options, IPv6 extension headers, or other tunnels also alter overhead. Thus, 1440/1420 are illustrative calculations for the basic case, not mandatory values for every deployment. The common 1420 setting is typically a conservative choice to support outer IPv6 over a 1500 PMTU, though actual paths still need verification.

## 3. Common tunnel types and overhead

| Technology | General Encapsulation | Overhead to Account For |
|---|---|---|
| IP-in-IP | Adds outer IP header around inner IP packet | Outer IPv4 or IPv6 header |
| GRE | Adds GRE header and outer IP header | Base GRE header, GRE options, and outer IP |
| VXLAN | Carries Ethernet frames inside UDP/IP | Outer IP, UDP, VXLAN, and inner Ethernet/frame |
| IPsec ESP tunnel mode | Wraps packet in ESP and outer IP | ESP header, IV/nonce, padding, tag/ICV, outer IP |
| IPsec NAT-T | Encapsulates ESP inside UDP to traverse NAT | ESP overhead plus UDP and outer IP |
| WireGuard | Encapsulates packet in WireGuard message over UDP | WireGuard header/tag, UDP, outer IP, and padding |

Do not compare tunnels solely by fixed header byte counts. Some protocols also add encryption, authentication, padding, custom fragmentation, or Layer 2 encapsulation. Check the exact mode and version running.

### IPsec and NAT-T

ESP tunnel mode encrypts/authenticates the inner packet and encapsulates it in ESP. If NAT is on the path, NAT Traversal (NAT-T) typically wraps ESP inside UDP, commonly using UDP port 4500 after NAT detection. The extra UDP header increases overhead. ESP also includes IV/nonce, authentication tag, and padding depending on the algorithm.

NAT-T helps ESP packets pass through NAT devices handling UDP, yet it does not remove MTU limits. Post-UDP-encapsulation packets must still fit the outer path's PMTU.

## 4. Two layers of fragmentation: inner and outer

When packets are too large in a tunnel, fragmentation can occur at two different places:

**Inner fragmentation:** the inner packet is fragmented prior to encapsulation. The tunnel carries each fragment as a separate inner packet; the internal destination must reassemble them. This can increase packet counts and make partial datagrams unusable if a fragment goes missing.

**Outer fragmentation:** the tunnel endpoint encapsulates an inner packet into a large outer packet, and the outer packet is fragmented on the underlay. The receiving tunnel endpoint must reassemble the outer packet before decapsulation. If one outer fragment is lost, the inner packet cannot be recovered.

~~~text
Inner packet
    |
    v
Encapsulation creates outer packet
    |
    +-- Outer packet fits PMTU --> transmitted normally
    |
    +-- Outer packet too large
             |
             +-- Outer fragmentation
             |       |
             |       +-- all fragments arrive -> reassemble -> decapsulate
             |       +-- missing fragment -> entire outer packet lost
             |
             +-- No suitable fragmentation mechanism or policy forbids
                     |
                     +-- drop + ICMP packet-too-big (if delivered)
~~~

Outer fragmentation is often harder to handle than expected because firewalls/NATs may track only the first fragment or drop fragments lacking transport headers. Many tunnel designs try to avoid outer fragmentation by setting an appropriate tunnel MTU and relying on PMTUD.

## 5. IPv4 and IPv6 when tunnel packets exceed MTU

### IPv4

IPv4 can fragment packets at the source or an intermediate router if the Don't Fragment (DF) flag is unset. If DF is set and a packet exceeds the next hop's MTU, the router can drop the packet and send ICMP Destination Unreachable, code Fragmentation Needed.

Some tunnels have a policy to copy DF from the inner packet to the outer packet; other configurations set DF by their own rules. This behavior governs whether outer packets are fragmented or trigger ICMP errors.

### IPv6

IPv6 routers do not fragment packets on behalf of the sender. If an outer packet is too large, the router drops the packet and sends ICMPv6 Packet Too Big. The tunnel source must reduce packet size or perform fragmentation at the source if supported and needed by the protocol.

IPv6 requires a minimum link MTU of 1280 bytes. Consequently, a tunnel carrying IPv6 must support transporting inner IPv6 packets of at least 1280 bytes. If the outer PMTU is smaller than 1280 bytes plus tunnel overhead, the tunnel endpoint needs an appropriate mechanism, such as generating outer IPv6 fragments at the source for the destination tunnel endpoint to reassemble, or link-specific fragmentation/reassembly. You cannot simply set an inner IPv6 MTU below 1280 and treat it as standards-compliant; if a tunnel cannot carry the minimum IPv6 packet, it does not meet IPv6 MTU requirements.

| Characteristic | IPv4 Outer Packet | IPv6 Outer Packet |
|---|---|---|
| Can routers fragment? | Yes, if DF is unset | No |
| When oversized packets cannot pass | ICMP Fragmentation Needed if DF is set | ICMPv6 Packet Too Big |
| Where outer fragments reassemble | Destination tunnel endpoint | Destination tunnel endpoint; fragments created by tunnel source |
| What to inspect | DF policy, fragments, ICMP | Packet Too Big, extension headers, PMTU |

## 6. PMTUD: ICMP messages must reach the source

Path MTU Discovery (PMTUD) lets a sender learn the largest packet size that can traverse a network path without fragmentation. With tunnels, pay attention to the **outer path** PMTU and how tunnel endpoints translate that information into limits for inner traffic.

Critical messages:

- IPv4: ICMP Destination Unreachable, code 4 (Fragmentation Needed).
- IPv6: ICMPv6 Packet Too Big (type 2).

If a router sends ICMP yet a firewall blocks it on the return path, the tunnel source can keep sending oversized packets. Small packets pass normally while large packets vanish. This phenomenon is called a **PMTU black hole**.

Do not block all ICMP simply assuming ICMP is unnecessary. ICMP and ICMPv6 carry control messages essential for PMTUD, diagnostics, and network operation. Firewall policies should allow necessary error messages while validating their legitimacy and scope.

### Inner PMTUD across a tunnel

When an outer router sends ICMP Packet Too Big back to a tunnel endpoint, the tunnel endpoint must adjust outer packet sizes or relay an appropriate signal back to the inner packet source. Handling depends on the tunnel implementation. If ICMP is not propagated or is filtered, inside hosts may remain unaware of the lower effective MTU.

Some tunnel endpoints advertise a fixed interface MTU so inside hosts avoid sending oversized packets in the first place. This approach is simple, yet must be configured accurately for actual overhead and PMTU.

## 7. PLPMTUD and packetization-layer MTU probing

Packetization-Layer PMTU Discovery (PLPMTUD) uses probes at the packetization/transport layer to find transmissible sizes instead of relying solely on ICMP. A probe is deemed successful when the protocol receives a suitable acknowledgment; if large probes fail while small probes succeed, the sender can reduce size.

For tunnels/VPNs, PLPMTUD is helpful when:

- ICMP is filtered or not properly forwarded through the tunnel.
- PMTU changes as routes or access networks change.
- The application/protocol can acknowledge probes at the other end.
- The protocol has clear rules for packet sizing and retries.

Not every tunnel implements PLPMTUD automatically. Check documentation and status of the VPN client/server instead of assuming the capability exists.

## 8. How much does TCP MSS clamping solve?

MSS (Maximum Segment Size) is the maximum TCP payload a peer advertises it is willing to accept in one segment. During the TCP handshake, each side sends an MSS option in SYN. A middlebox can adjust the MSS value in SYN/SYN-ACK to cap TCP segments so packets after encapsulation fit the tunnel MTU.

For example, if the tunnel's inner MTU is 1400 bytes with no IP options:

| Inner IP Version | IP Header | Base TCP Header | MSS Based on Base Headers |
|---|---:|---:|---:|
| IPv4 | 20 | 20 | 1360 bytes |
| IPv6 | 40 | 20 | 1340 bytes |

The MSS option expresses the TCP data limit, excluding the base IP and TCP headers. TCP options on individual segments can make actual payload smaller. In practice, tunnel operators may set the MSS clamp lower than the theoretical calculation to leave room for overhead or match varied paths.

### Limitations of MSS clamping

- Applies only to TCP; does not fix sizes of UDP, QUIC DATAGRAMs, ICMP, or other IP protocols.
- Usually applied upon seeing SYN/SYN-ACK; already-established connections do not automatically pick up new MSS values.
- Must be handled properly in both directions to avoid one side continuing to send oversized segments.
- Does not replace PMTUD and cannot fix every tunnel, ICMP, or fragmentation issue.
- Can reduce throughput if MSS is clamped lower than needed.

MSS clamping is a useful compatibility measure for TCP over VPNs, yet it should be calculated from inner MTU and verified with packet captures.

## 9. UDP and QUIC over VPN

UDP has no MSS. Applications or protocols running over UDP must choose datagram sizes that fit PMTU. If a datagram is too large, IP may fragment it or drop the packet; UDP does not split datagrams into smaller pieces to avoid tunnel limits.

QUIC runs over UDP and has protocol-level packetization/PMTU mechanisms. However, QUIC cannot ignore outer path limits. If tunnel overhead reduces effective MTU, QUIC must detect and adjust packet sizes; applications must also avoid creating datagram messages larger than supported limits.

For custom UDP apps:

- Set maximum datagram payload according to tunnel PMTU.
- Subtract the UDP header, inner IP header, and application headers.
- Avoid depending on IP fragmentation.
- If messages must be split, add message ID, index/offset, total length, and reassembly timeouts.
- Cap the number of in-flight reassemblies and memory per peer.
- If reliability is needed, design ACKs/retransmissions and congestion control, or use an established protocol.

## 10. Calculating effective MTU in nested tunnels

Suppose the physical path has a PMTU of 1500 bytes. An IPsec NAT-T tunnel runs outside another overlay. If the total overhead of both layers is 110 bytes:

~~~text
Maximum inner MTU ≈ 1500 - 110
                  = 1390 bytes
~~~

If an application header also sits inside the TCP/UDP payload, that header is not subtracted from the interface MTU, yet it must be accounted for when picking the application's maximum payload.

A calculation workflow:

1. Determine the outer path PMTU, not just the NIC MTU.
2. List every encapsulation layer in order.
3. Sum fixed headers and the largest variable overhead that can appear.
4. Subtract overhead to find the inner packet budget.
5. Set the tunnel interface MTU equal to or below the budget per deployment policy.
6. Derive TCP MSS or maximum UDP payload from the inner MTU.
7. Verify actual post-encapsulation packets using an underlay capture.

If overhead includes variable padding, use the worst-case maximum or the protocol's formula. Subtracting only fixed headers can still exceed PMTU once packets are encrypted or aligned.

## 11. Signs of VPN MTU/PMTU failures

Common symptoms:

- VPN handshake succeeds, yet application file transfers hang.
- Small pings succeed, large pings with DF fail.
- SSH logs in, yet commands producing large output freeze.
- Web/TLS connects, yet some pages or large responses time out.
- RDP/SMB works intermittently during large data transfers.
- One direction transfers fine while the reverse is slow due to asymmetric PMTU or routing.
- Lowering tunnel MTU or MSS makes the issue disappear.

These symptoms suggest MTU issues without proving them conclusively. Slow servers, firewalls, packet loss, DNS, applications, or congestion can also cause timeouts. Measure packets and compare sizes.

## 12. Diagnostic workflow from both tunnel ends

1. **Record configuration:** inner interface MTU, tunnel MTU, underlay MTU, tunnel type, IP version, and encapsulation layers.
2. **Identify both directions:** inner and outer source/destination addresses; check for asymmetric routing.
3. **Test small and large packets:** compare small pings against DF probes or PMTU tools.
4. **Check ICMP:** look for Fragmentation Needed or Packet Too Big and confirm firewalls let them return to the proper source.
5. **Capture on the tunnel interface:** see whether inner packets exceed the tunnel MTU.
6. **Capture on the underlay:** see whether outer packets exceed PMTU, get fragmented, or are dropped.
7. **Check TCP MSS:** inspect SYN/SYN-ACK, MSS options, and TCP payload sizes after clamping.
8. **Check UDP/QUIC:** compare datagram/QUIC packet sizes against the budget; MSS clamping does not apply to them.
9. **Test a controlled tunnel MTU reduction:** if large traffic resumes working, that supports the MTU hypothesis while you still locate the root cause.
10. **Re-test after route changes:** VPNs, Wi-Fi, 4G/5G, or roaming can alter PMTU.

Capturing on both the tunnel interface and physical interface reveals packets before and after encapsulation. A single host capture can be affected by checksum offload, segmentation offload, or capture placement; interpret according to capture point.

## 13. MTU inspection tools on Linux

### Checking interface MTU

~~~bash
ip link show
ip route get 198.51.100.20
~~~

`ip link show` shows the MTU configured on interfaces. `ip route get` shows the selected route and interface to a destination. Interface MTU does not necessarily equal end-to-end PMTU.

### Probing PMTU with tracepath and ping

~~~bash
tracepath -n 198.51.100.20

# IPv4: request no fragmentation, test ICMP payload
ping -M do -s 1472 198.51.100.20
~~~

With standard IPv4, 1472 bytes of ICMP payload plus an 8-byte ICMP header and 20-byte IPv4 header form a 1500-byte packet. This is an ICMP test; do not directly use 1472 as the maximum UDP payload. Recalculate for the UDP header and tunnel overhead.

### Capturing packets

~~~bash
# Watch ICMP and ICMPv6 related to PMTU
sudo tcpdump -ni any 'icmp or icmp6'

# Capture outer UDP tunnel traffic (adjust port for VPN)
sudo tcpdump -ni any 'udp port 51820'

# Save capture on tunnel interface
sudo tcpdump -ni wg0 -s 0 -w inner.pcap
~~~

Port 51820 is a common default port for WireGuard, though it can be configured differently. Substitute interface names and ports for your actual deployment.

## 14. Inspection tools on Windows

### Checking interface MTU

~~~powershell
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
Get-NetIPInterface | Select-Object InterfaceAlias, AddressFamily, NlMtu
~~~

### IPv4 Ping with Don't Fragment

~~~powershell
ping -f -l 1472 198.51.100.20
~~~

`-f` sets Don't Fragment and `-l` specifies ICMP payload bytes. Add the 8-byte ICMP header and 20-byte IPv4 header to get total packet size in standard cases. Step the payload down to find the limit, while confirming ICMP is not blocked by a firewall.

### Capturing packets

Wireshark or pktmon can capture packets on VPN interfaces and physical interfaces. Compare pre-encapsulation inner packets against post-encapsulation outer packets, then search for ICMP Fragmentation Needed or ICMPv6 Packet Too Big.

## 15. Wireshark: filters and points to inspect

Useful display filters:

~~~text
# ICMPv4 Fragmentation Needed
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big
icmpv6.type == 2

# IPv4 fragments
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv6 Fragment header
ipv6.fraghdr

# TCP SYN and MSS option
tcp.flags.syn == 1

# TCP retransmissions
tcp.analysis.retransmission

# UDP tunnel traffic
udp.port == 51820
~~~

When inspecting captures:

- Identify whether a packet belongs to the inner or outer network.
- Check IP Total Length/IPv6 Payload Length and UDP Length.
- Check whether outer packets exceed calculated PMTU.
- Inspect fragment ID, offset, and More Fragments if present.
- Look for ICMP oversized-packet errors and advertised MTUs.
- Check TCP MSS in SYN/SYN-ACK to verify clamping.
- Correlate retransmissions with when the application hangs.

Some devices only allow captures on one side of NAT/tunnel. If you need to locate where packets drop, capture at both tunnel endpoints and, if possible, on both sides of middleboxes.

## 16. Example: VPN connects yet file transfers hang

A client connects to the VPN successfully. Small pings to an internal server receive replies, yet SMB file transfers stall right after starting.

One hypothesis:

1. Inner packets are sized close to a 1500 MTU.
2. The VPN adds outer IP, UDP, and encryption overhead.
3. Outer packets exceed the underlay's 1500 PMTU.
4. Outer packets are fragmented or routers send ICMP Packet Too Big.
5. A firewall blocks ICMP or the tunnel endpoint does not update inner MTU.
6. Large packets are repeatedly lost; TCP retransmits without making progress.

Verification steps:

- Capture on the inner interface to check TCP segment sizes.
- Inspect MSS options during the handshake.
- Capture outer traffic to check packet sizes and fragments.
- Look for ICMP Fragmentation Needed/Packet Too Big.
- Temporarily test lowering tunnel MTU or clamping MSS in a controlled environment.
- If the issue clears, recalculate MTU from real overhead and apply a durable configuration.

If MSS clamping alone stabilizes TCP, UDP applications can still fail due to oversized datagrams. Configure MTU/PMTUD properly for all traffic, not just TCP.

## 17. Common misconceptions

- **VPNs do not increase MTU.** Encapsulation adds headers and typically lowers the effective MTU of inner packets.
- **Tunnel MTU does not equal underlay MTU.** All overhead must be subtracted.
- **Interface MTU is not end-to-end PMTU.** The path may contain another hop or tunnel with a lower MTU.
- **MSS clamping only affects TCP.** It does not fix UDP, QUIC DATAGRAMs, or ICMP.
- **Small pings succeeding does not prove large packets can pass.** Probe sizes and check DF/ICMP.
- **ICMP is not traffic you can safely block wholesale.** PMTUD needs oversized-packet error messages to return to the source.
- **IPv6 routers do not fragment packets.** The sender must react to Packet Too Big.
- **Outer fragmentation and inner fragmentation occur at two different layers.** Identify which packet the fragments belong to.
- **One popular MTU number does not fit every tunnel.** IP version, NAT-T, padding, nested tunnels, and actual PMTU change overhead.
- **MSS clamping does not replace PMTUD.** It is a helper for TCP, not a universal fix for every protocol.

## Self-check

1. Outer PMTU is 1500 bytes and base tunnel overhead is 80 bytes. What is the calculated maximum inner MTU?
2. Why might a 1500-byte inner packet fail to traverse a VPN even though the physical interface also has an MTU of 1500?
3. What is the difference between inner fragmentation and outer fragmentation?
4. When an IPv6 router encounters an oversized packet, how does it handle it and what message does it send?
5. Tunnel MTU is 1400 bytes. Roughly what is the MSS based on base headers for inner IPv4 and IPv6?
6. Why cannot MSS clamping fix a UDP application losing large datagrams?
7. If small pings succeed yet file transfers over a VPN hang, on which interfaces should evidence be collected?

**Answer hints:** (1) 1500 - 80 = 1420 bytes. (2) Encapsulation adds outer headers and tunnel overhead so the outer packet exceeds the underlay PMTU. (3) Inner fragmentation splits the inner packet before encapsulation; outer fragmentation splits the encapsulated packet on the underlay. (4) The IPv6 router drops the packet and sends ICMPv6 Packet Too Big back to the source. (5) IPv4: 1400 - 20 - 20 = 1360 bytes; IPv6: 1400 - 40 - 20 = 1340 bytes, excluding TCP options. (6) The MSS option caps only TCP segments; UDP has no MSS and datagrams must be packetized to PMTU by the app/protocol. (7) Capture on the tunnel interface to see inner packets and on the physical/underlay interface to see outer packets, while also checking ICMP at both ends.
