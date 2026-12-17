# Hung Connections Caused by a PMTU Black Hole

A network may deliver small packets fine while silently dropping large packets. A classic symptom is that the TCP handshake succeeds and short requests go through, yet when the application starts downloading large content or exchanging TLS messages, the connection stalls abnormally and hangs. One possible cause is **broken Path MTU Discovery (PMTUD)**, creating a condition commonly called a **PMTU black hole**.

PMTU (Path Maximum Transmission Unit) is the largest IP packet size that can traverse the entire path without fragmentation at any hop. When a router encounters a packet exceeding the MTU of the next link, it needs to notify the source of this limit. If the required ICMP messages are blocked by a firewall or intermediate device, the sender never learns to shrink its packets. Large packets continue being dropped while small packets pass, making the application appear to hang only on certain operations.

This lesson explains PMTU, PMTUD for IPv4/IPv6, the relationship between MTU and TCP MSS, black hole signs, testing with sized pings, `tracepath`, and packet captures, as well as fixes ranging from permitting essential ICMP to controlled MTU or MSS adjustments.

## 1. MTU and Path MTU

**MTU (Maximum Transmission Unit)** is the maximum network-layer protocol payload size an interface or link can carry in a single packet without fragmenting at that link. On standard Ethernet, common IP MTU is 1500 bytes. This figure excludes the Ethernet header and frame check sequence.

**Path MTU (PMTU)** is the smallest MTU among all links along the path from source to destination. For example:

~~~text
Host A            Router 1          VPN / Router 2        Host B
  |                  |                    |                  |
  | MTU 1500         | MTU 1500           | Tunnel MTU 1400  |
  +----------------->+------------------->+----------------->|
  |                                       |                  |
  |          Path PMTU = 1400             |                  |
~~~

In this example, the end interfaces support an MTU of 1500, but the tunnel only carries 1400-byte IP packets. Therefore, the path's PMTU is 1400 bytes. An IP packet larger than this cannot pass through the tunnel intact without an appropriate fragmentation mechanism.

PMTU can vary by:

- Direction: the route from A to B may differ from the route from B to A.
- Traffic type: policy routing, ECMP, or tunnels may pick different paths.
- Time: routes or encapsulation can change during failover.
- Network namespaces, VPNs, overlays, and cellular links.

Do not infer PMTU solely from the NIC MTU at both ends. Examine the entire path, especially tunnels, PPPoE, VPNs, overlays, and lower-MTU links.

## 2. Why Does PMTUD Exist?

If a sender always transmitted packets smaller than every conceivable MTU, delivery might work, but header overhead would be wasted and packet rates would rise. If a sender transmits oversized packets, routers may be unable to forward them. PMTUD helps the source discover a packet size that fits the path.

General process:

1. The sender transmits packets sized for its assumed MTU.
2. A router encounters a next link with an MTU smaller than the packet.
3. The router cannot forward the packet under the active fragmentation policy.
4. The router sends an ICMP message to the source stating the packet is too large and providing the next-hop MTU if possible.
5. The sender reduces its packet size and retries.
6. Subsequent packets are sized to fit the PMTU better.

PMTUD relies on network error notifications returning to the sender. If data packets are dropped while ICMP notifications are blocked, the sender may keep using an oversized packet length.

## 3. PMTUD in IPv4

IPv4 has a **Don't Fragment (DF)** flag. When DF is set, routers are not allowed to fragment that packet. If the packet exceeds the next link's MTU, the router drops the packet and normally sends ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4) back to the source.

This ICMP message can include the next-hop link MTU, enabling the sender to shrink its packets. This is classic IPv4 PMTUD, described in RFC 1191.

~~~text
Sender                 Router with smaller MTU        Receiver
  |                            |                         |
  |---- IPv4 packet, DF=1 ---->|                         |
  |       too large            |                         |
  |                            X  cannot forward         |
  |<--- ICMP Type 3 Code 4 ----|                         |
  |     Fragmentation Needed                            |
  |                            |                         |
  |---- smaller packet ------->|------------------------>|
~~~

If DF is unset, an IPv4 router may fragment the packet per IPv4 rules unless disallowed by device or network policy. However, fragmentation increases processing overhead, and losing a single fragment prevents reassembly of the entire IP datagram.

Many modern operating systems and protocols set DF to discover PMTU rather than relying on router fragmentation. Consequently, blocking ICMP Fragmentation Needed can cause a black hole.

## 4. PMTUD in IPv6

IPv6 behaves differently from IPv4: intermediate routers **do not fragment IPv6 packets**. If a packet is too large for the next link's MTU, the router drops the packet and sends ICMPv6 Packet Too Big (Type 2) to the source. The source reduces the packet size or fragments it itself if the protocol and use case permit.

~~~text
IPv6 source             Router with small MTU          Destination
    |                          |                            |
    |---- IPv6 packet -------->|                            |
    |       too large          |                            |
    |                          X  drop                      |
    |<--- ICMPv6 Packet Too Big (Type 2) -------------------|
    |                                                       |
    |---- packet sized to PMTU ---------------------------->|
~~~

IPv6 requires links to support a minimum MTU of 1280 bytes. If an underlying link cannot carry a 1280-byte packet intact, the link layer or an appropriate mechanism must handle that constraint. IPv6 PMTUD is described in RFC 8201.

Because IPv6 routers do not fragment packets, ICMPv6 Packet Too Big is critical. Firewalls blocking this message can break IPv6 connectivity in a subtle way: small handshakes succeed, yet large data packets are dropped.

## 5. What Is a PMTU Black Hole?

A PMTU black hole occurs when packets larger than PMTU are dropped along the path and the source does not receive the feedback needed to shrink packet size. The source keeps sending oversized packets; they keep disappearing at the same hop or segment.

A typical sequence:

1. The TCP handshake completes because SYN, SYN-ACK, and ACK are relatively small.
2. The application sends a small request and receives a reply.
3. The application starts sending large data or a larger TLS record.
4. TCP generates segments whose IP packet size exceeds PMTU.
5. A router/tunnel drops the packet because it cannot forward or fragment as required.
6. The ICMP packet-too-large message is blocked by a firewall or intermediate device.
7. The sender retransmits the data still using the oversized segment length.
8. Throughput collapses, requests time out, or the connection appears hung.

~~~text
Application       TCP sender        Router / Tunnel        TCP receiver
    |                  |                   |                     |
    |--- large data -->|                   |                     |
    |                  |--- large packet ->|                     |
    |                  |                   X dropped due to MTU  |
    |                  |                   |                     |
    |                  |<-- required ICMP blocked                |
    |                  |                   |                     |
    |                  |--- retransmit --->X                     |
    |                  |                   X                     |
    |                  |                   |                     |
    |<------ timeout / application waits ------------------------|
~~~

This is a form of "large packets silently vanish." The application usually sees only timeouts or stalled progress, without a direct message stating that the path MTU is too small.

## 6. Recognizing the Symptoms

The following clues increase suspicion of a PMTU black hole:

- The TCP three-way handshake succeeds, yet large data transfers hang.
- Small requests succeed, while large responses stall or fail to finish.
- The TLS handshake or certificate exchange starts but stalls when transmitting large records; exact behavior depends on data size and segmentation.
- Large TCP packets retransmit repeatedly without matching ACKs.
- Sender-side packet capture sees large packets leave the host, while receiver-side capture never sees them.
- Neither ICMPv4 Fragmentation Needed nor ICMPv6 Packet Too Big reaches the sender despite a lower-MTU hop.
- The issue occurs only over a VPN, tunnel, overlay, PPPoE, or a specific network path.
- Reducing MSS or payload size makes the connection work again.

None of these signs alone proves a PMTU black hole. Retransmissions can also result from congestion, packet loss, firewalls, NIC faults, or a receiver not reading data. Inspect packet sizes, PMTU, and ICMP messages at multiple points.

### Distinguishing from Zero Window

| Symptom | PMTU black hole | TCP Zero Window |
|---|---|---|
| Proximate cause | Packets exceeding PMTU dropped; required ICMP blocked | Receiver ran out of receive buffer space |
| Capture signal | Large packets retransmit or vanish on a hop; ICMP PTB may be missing | Receiver advertises `Window=0` |
| Can the receiver still read normally? | Yes | Usually reading slowly or failing to free buffer |
| Changing payload size | Packets smaller than PMTU may get through | Does not fix slow receiver reads |
| Investigation direction | MTU, tunnel overhead, ICMP, MSS | Socket `Recv-Q`, reader, workers, and backpressure |

If Wireshark shows `Window=0`, investigate flow control first. If the window stays open while large packets vanish and retransmit, check PMTU.

## 7. MTU, TCP MSS, and Segment Size

**MSS (Maximum Segment Size)** is the maximum TCP payload an endpoint is willing to receive in a single TCP segment. MSS is advertised in TCP SYN. MSS excludes IP and TCP headers.

For IPv4 with no IP options and TCP with no TCP options in the data segment, a 1500-byte Ethernet MTU normally corresponds to:

\[
MSS = 1500 - 20_{\text{IPv4}} - 20_{\text{TCP}} = 1460\ \text{bytes}
\]

For a 40-byte IPv6 base header and 20-byte basic TCP header:

\[
MSS = 1500 - 40_{\text{IPv6}} - 20_{\text{TCP}} = 1440\ \text{bytes}
\]

These are illustrative values for basic headers. IP extensions/options, TCP options, and encapsulation alter the overhead and how segments are packaged along the path.

The MSS advertised in SYN reflects the endpoint's TCP payload receive capability. It does not prove end-to-end PMTU. A TCP sender must also factor in PMTU and other constraints when choosing actual segment sizes.

### Why Can MSS Clamping Help?

A firewall or router can rewrite MSS in TCP SYN so neither side builds segments whose payload is too large for the downstream link. This technique is commonly called **MSS clamping**.

For example, a tunnel lowers usable MTU to 1400 bytes. With IPv4 and basic headers, maximum TCP payload by simple arithmetic is 1360 bytes. An intermediate device can lower advertised MSS accordingly to prevent segments from exceeding the tunnel limit.

MSS clamping is a useful workaround in some networks, though it must be configured correctly in both directions and for the right protocol. It does not fix every IP traffic type, UDP, or packets bypassing TCP handshakes. Prioritize restoring PMTUD by permitting required ICMP; use clamping when topologies or legacy devices require a compatibility workaround.

## 8. Tunnels, VPNs, and Encapsulation Reduce Usable MTU

Tunnels add outer headers around the original packet. Those headers consume part of the underlying link's MTU.

Conceptual example:

~~~text
Original IP packet
  +------------------------------+
  | IP header | TCP/UDP | Data   |
  +------------------------------+

After encapsulation:
  +---------------------------------------------------+
  | Outer IP | Tunnel header | Inner IP | TCP/UDP |Data|
  +---------------------------------------------------+
~~~

If the underlying link has a 1500-byte MTU and encapsulation adds 80 bytes of overhead, the inner packet's maximum MTU by simple arithmetic drops to 1420 bytes. Actual overhead depends on tunnel protocol, outer IPv4/IPv6 headers, encryption, authentication, padding, and configuration.

Environments deserving special attention:

- IPsec ESP tunnel mode.
- WireGuard or other VPNs.
- GRE, VXLAN, Geneve, and overlay networking.
- PPPoE.
- Cloud virtual networks and container overlays.
- Cellular links or networks with lower MTU than standard Ethernet.

If failures happen only over a tunnel, check the tunnel interface MTU, underlay MTU, actual overhead, and PMTU in both directions. Do not set MTU to a common number without verifying the encapsulation in use.

## 9. Testing PMTU with Sized Pings

Ping can test whether a packet of a given size reaches a destination, provided ICMP is permitted and devices along the path process it properly.

### Linux IPv4

With `ping -M do`, you can forbid fragmentation and test ICMP payload sizes:

~~~bash
ping -4 -M do -s 1472 -c 3 198.51.100.20
~~~

With a 20-byte basic IPv4 header and 8-byte ICMP header, a 1472-byte payload creates a 1500-byte total IP packet. If the packet exceeds a hop's MTU with DF set, you may receive ICMP Fragmentation Needed or an equivalent error message.

`198.51.100.20` is a documentation address; substitute an authorized test endpoint.

### Windows IPv4

~~~powershell
ping -4 -f -l 1472 198.51.100.20
~~~

- `-f` sets Don't Fragment for IPv4.
- `-l` specifies the ICMP data byte count.

Depending on Windows version and network policy, error messages may vary. Firewalls may also block echo requests or ICMP errors, so ping failure does not by itself prove a PMTU black hole.

### Finding the Threshold with Binary Search

If a small size passes while a large size fails, test intermediate sizes to find the threshold. Use low probe counts and low rates against authorized endpoints.

1. Start from a size known to pass.
2. Increase the size in a controlled manner.
3. If it fails, narrow the search interval downward.
4. Repeat until you determine the approximate threshold.
5. Include IP and ICMP headers when converting back to packet size.

Do not flood large pings. ICMP can be rate-limited or filtered; cross-check results against TCP traffic and packet captures.

### IPv6

For IPv6, use a ping tool supporting IPv6 with an appropriate payload size. Syntax depends on OS; on Linux it is typically:

~~~bash
ping -6 -s 1232 -c 3 2001:db8::20
~~~

With a 40-byte IPv6 base header and 8-byte ICMPv6 header, a 1232-byte payload builds a 1280-byte IPv6 packet. Do not use the IPv4 DF flag for IPv6: IPv6 routers do not fragment packets, and PMTUD relies on ICMPv6 Packet Too Big.

`2001:db8::/32` is reserved for documentation; substitute an actual test address.

## 10. Using `tracepath` and Route Tools

On Linux, `tracepath` can assist in discovering PMTU along a path:

~~~bash
tracepath -n 198.51.100.20
~~~

Output may show hops and the PMTU inferred from network responses. Some routers do not reply to probes or ICMP, so `tracepath` will not always uncover the entire path.

Combine with route lookups:

~~~bash
ip route get 198.51.100.20
ip -d link show
~~~

`ip -d link show` displays interface details, including MTU and link types. Check physical interfaces, tunnels, bridges, and veth pairs involved.

On Windows, `ping -f -l` can test IPv4 sizes; trace-route tools and packet captures add visibility. Not every traceroute tool detects PMTU. Verify whether it varies probe sizes or merely probes hops via TTL.

## 11. Packet Capture: Finding Missing ICMP and Dropped Segments

Capturing at sender and receiver separates packets that never left the host from packets lost in transit.

### Wireshark Display Filters

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.analysis.retransmission
tcp.len > 0
~~~

- `icmp.type == 3 && icmp.code == 4`: IPv4 Destination Unreachable, Fragmentation Needed.
- `icmpv6.type == 2`: IPv6 Packet Too Big.
- `tcp.analysis.retransmission`: TCP segments identified by Wireshark as retransmissions.
- `tcp.len > 0`: segments carrying TCP payload.

Exact field names and decoding depend on Wireshark version. Expand packet details to verify the ICMP type, reported MTU, and original packet quoted inside the ICMP error.

### tcpdump

~~~bash
sudo tcpdump -nn -s 0 -i any 'icmp or icmp6 or tcp port 443'
~~~

Save the capture to a file:

~~~bash
sudo tcpdump -nn -s 0 -i any -w pmtu-check.pcap 'icmp or icmp6 or tcp port 443'
~~~

`any` is convenient when the interface is unknown, though it may observe packets multiple times across virtual/bridge interfaces. When you need exact hop or Ethernet header details, capture on the specific interface.

### Reading Two-Ended Traces

| Sender capture | Receiver capture | Possibility |
|---|---|---|
| Large packets leaving | No large packets arriving | Packets may be dropped at an intermediate hop; check PMTU, firewalls, and routes |
| ICMP PTB/Fragmentation Needed arrives at sender | Large packets need not reach receiver | PMTUD is signaling the limit; check whether sender reduces size |
| Required ICMP missing at sender | Large packets repeat and vanish | Suspect ICMP filtering or an intermediate device failing to emit notices |
| Packets reach receiver yet app does not respond | Packets traversed the path | Investigate sockets, local firewall, and the application |
| Small segments pass, large segments retransmit | Size-dependent divergence | Suspect PMTU black hole; rule out congestion and policy filtering |

A sender-side capture only shows packets at that capture point on the host. Captures at the receiver and intermediate points isolate which hop dropped the packet.

## 12. Distinguishing a PMTU Black Hole from Other Failures

| Failure | Distinguishing signs | What to check |
|---|---|---|
| PMTU black hole | Large packets drop, small packets pass; ICMP PTB/Fragmentation Needed fails to reach source | Per-hop MTU, tunnel overhead, ICMP captures, and payload size tests |
| Congestion | Loss/RTT climbs with load, multiple flows affected, `cwnd` shifts | RTT, retransmissions, ECN, queues, and link load |
| Zero Window | Receiver advertises `Window=0` | TCP window, `Recv-Q`, application read speed |
| Firewall blocking port/protocol | SYN or datagrams blocked by policy regardless of packet size | Firewall logs, rules, two-sided captures |
| Server not reading socket | `Recv-Q` grows, slow app reads; may lead to Zero Window | Socket queues, thread dumps, event loops, and workers |
| DNS/TLS/application delay | Slow before or after payload delivery; packets may still flow | Stage-by-stage timing, TLS traces, DNS, and application logs |
| NIC/driver drops | Interface counters climb, errors may affect multiple protocols | `ip -s link`, `ethtool -S`, drivers, and near-NIC captures |

Packet size is a crucial clue. If all packets to a port are dropped, suspect a firewall or route. If only packets above a size threshold disappear, prioritize investigating PMTU.

## 13. Fixes in Order of Priority

### Permit Essential ICMP

PMTUD needs appropriate error messages to return to the source:

- IPv4: permit ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4).
- IPv6: permit ICMPv6 Packet Too Big (Type 2).

Do not block all ICMP/ICMPv6. Many network functions depend on these messages, including PMTUD and several diagnostics. Firewalls should allow relevant messages under stateful policies and proper scope while still restricting unwanted traffic.

### Fix MTU on Interfaces or Tunnels

If a tunnel or interface has a misconfigured MTU, adjust the MTU to reflect actual overhead. Check both ends of the tunnel, intermediate hops, and backup routes. Afterward, repeat packet-size tests and captures.

### MSS Clamping Where Appropriate

MSS clamping can reduce TCP segment payload in SYN to fit a lower downstream MTU. Use it when devices or environments cannot handle PMTUD properly, but:

- Calculate from actual overhead for both IPv4 and IPv6.
- Verify both directions and all failover paths.
- Apply only to necessary traffic.
- Re-measure throughput and retransmissions.
- Do not treat it as a fix for UDP or all IP packets.

### PLPMTUD and DPLPMTUD

**Packetization Layer PMTU Discovery (PLPMTUD)** lets endpoints probe packet sizes at the packetization/transport layer instead of relying solely on ICMP. It sends progressively larger probe packets and confirms delivery via higher-layer feedback.

**Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** extends the concept to datagram protocols. RFC 8899 describes how a datagram protocol probes PMTU without depending strictly on ICMP.

PLPMTUD/DPLPMTUD requires protocol or stack support. Not every UDP application provides it automatically. For TCP, support depends on the OS and implementation.

## 14. Why Shouldn't You Just Lower MTU System-Wide?

Lowering MTU across every interface may make some connections work again, yet can also:

- Increase packet counts and header overhead.
- Reduce bulk data transfer efficiency.
- Introduce MTU mismatches across hosts or VLANs.
- Impact workloads that were not failing.
- Mask a device blocking ICMP instead of fixing the root cause.
- Fail to solve another route with an even lower PMTU.

If a temporary workaround is needed, scope it narrowly to the affected interface, tunnel, or traffic, record old values, and maintain a rollback plan. Do not alter production MTUs wholesale based on a single failed ping.

## 15. Example: Investigating a Hung TLS Connection Over VPN

Suppose a client accesses HTTPS over a VPN. The TCP handshake completes, the server sends the first few bytes, and then the client waits while retransmissions climb.

Investigation procedure:

1. Capture on the client's tunnel interface and physical NIC; distinguish inner vs. outer packets.
2. Capture on the server or VPN gateway if accessible.
3. Inspect TCP SYN/SYN-ACK to record MSS advertised in both directions.
4. Determine the MTU of the NIC, tunnel, and underlay; calculate encapsulation overhead.
5. Use sized pings or `tracepath` to locate the passing packet-size threshold.
6. Filter for ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big in captures.
7. Check whether VPN firewalls and gateways block essential ICMP.
8. Inspect TCP retransmissions: which large-sized packets repeat without being ACKed?
9. Test one narrowly scoped change in a controlled environment, such as permitting required ICMP or fixing tunnel MTU.
10. Repeat the same-size transfer and confirm large packets pass, retransmissions drop, and the application completes.

If lowering MSS makes the connection work, that supports the PMTU hypothesis—yet you should still find why PMTUD failed initially.

## 16. PMTU Black Hole Diagnostic Checklist

- [ ] Did the TCP handshake complete?
- [ ] Do small requests/responses pass through?
- [ ] Does the failure appear when payload exceeds a size threshold?
- [ ] Are large packets retransmitted or lost between two capture points?
- [ ] Is IPv4 DF set on the affected packets?
- [ ] Does ICMPv4 Type 3 Code 4 reach the sender?
- [ ] Does ICMPv6 Packet Too Big reach the sender?
- [ ] Have interface, tunnel, overlay, and underlay MTUs been checked?
- [ ] Is the MSS advertised in SYN compatible with the path?
- [ ] Is bidirectional routing asymmetric or failing over?
- [ ] Is a firewall, ACL, or intermediate device blocking ICMP?
- [ ] Have Zero Window, congestion, firewall port policies, and application bugs been ruled out?
- [ ] Was the fix re-verified with packet captures and a real transfer?

## 17. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| NIC MTU equals PMTU for all connections. | PMTU is the smallest MTU along the path; tunnels or intermediate links may be lower. |
| Successful TCP handshake proves MTU is correct. | Small handshakes can pass even when large data packets are dropped. |
| IPv6 routers fragment packets when the next link is smaller. | IPv6 routers send Packet Too Big; the source adjusts size or fragments per IPv6 rules. |
| Blocking all ICMP makes networks safer with no application impact. | Blocking essential ICMP can break PMTUD and hang connections. |
| MSS is the same as MTU. | MSS is maximum advertised TCP payload; MTU bounds IP packets on a link/path. |
| MSS clamping fixes every PMTU problem. | It affects TCP SYN/MSS and is not a general solution for UDP or all IP packets. |
| All retransmissions are caused by PMTU. | Congestion, loss, firewalls, NICs, and receivers can also trigger retransmissions. |
| Lowering MTU on all hosts is the best fix. | Identify the exact hop, overhead, and scope; broad changes can hurt performance and hide root causes. |

## 18. Key Takeaways

- MTU is the packet limit on one link/interface; PMTU is the smallest limit along the path from source to destination.
- Classic IPv4 PMTUD uses DF and ICMP Fragmentation Needed (Type 3, Code 4) to report oversized packets.
- IPv6 routers do not fragment packets; ICMPv6 Packet Too Big (Type 2) is vital for sources to shrink sizes.
- A PMTU black hole happens when large packets are dropped and required ICMP notices do not reach the sender.
- TCP handshakes and small packets can succeed while large transfers hang.
- MSS is the TCP payload cap advertised in SYN; it relates to MTU but is not synonymous with PMTU.
- Tunnels/VPNs/overlays add overhead and can lower PMTU below NIC MTU.
- Wireshark, `tcpdump`, pings with DF, and `tracepath` help locate the size threshold and missing ICMP.
- Allowing essential ICMP and fixing MTU at the proper hop are foundational fixes; MSS clamping is a scoped workaround.
- PLPMTUD/DPLPMTUD can reduce reliance on ICMP where supported by the protocol.
- Verify remediation with two-ended captures and an actual transfer, not ping alone.

### Self-Check

1. Distinguish an interface's MTU from a path's PMTU.
2. Why can a TCP handshake succeed while a large data transfer hangs?
3. What notification does IPv4 send when a packet with DF set exceeds the next hop's MTU?
4. Why is ICMPv6 Packet Too Big especially critical for IPv6?
5. How does a PMTU black hole differ from TCP Zero Window in packet-capture symptoms?
6. What does MSS advertised in SYN represent, and why is it not PMTU?
7. How does a VPN tunnel reduce usable MTU?
8. When a sender capture shows large packets that the receiver capture does not see, where should additional observation points be placed?
9. What limitations does MSS clamping have compared to permitting essential ICMP?
10. How do PLPMTUD/DPLPMTUD differ from traditional ICMP-dependent PMTUD?
