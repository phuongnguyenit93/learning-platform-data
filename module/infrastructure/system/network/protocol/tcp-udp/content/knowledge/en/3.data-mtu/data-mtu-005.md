# How IP Fragmentation Differs from TCP Segmentation

When data travels across a network, a large message often must be broken into smaller pieces to cross links with size limits. Two terms that are easily confused are **TCP segmentation** and **IP fragmentation**. Both produce smaller data units, but they operate at different layers, serve different purposes, and recover from loss differently.

TCP splits a byte stream into TCP segments for reliable, ordered transmission. IP encapsulates segments into IP packets. If an IP packet is larger than the MTU of the next link, IPv4 can fragment the packet under certain conditions; IPv6 requires the source to handle packet sizing, and routers do not fragment on behalf of the source. Understanding this boundary properly helps when designing applications, configuring MTU/MSS, and diagnosing data transfer failures.

## 1. MTU and Data Units at Each Layer

**MTU (Maximum Transmission Unit)** is the maximum size of a network-layer packet that a link can carry in a single transmission. For standard Ethernet, the common IP MTU is 1500 bytes. This number describes the IP packet size, excluding the Ethernet header and Ethernet frame check sequence. Some networks support jumbo frames with a larger MTU, but all segments along the path must be configured compatibly.

To avoid confusion, distinguish the following units:

| Layer | Unit | Contents |
|---|---|---|
| Application | Message / application data | Content produced by the application protocol, which may exceed MTU |
| TCP Transport | TCP segment | TCP header and a portion of bytes from the TCP stream |
| UDP Transport | UDP datagram | UDP header and a single UDP message with its own boundary |
| IP Network | IP packet / IP datagram | IP header and payload (TCP segment, UDP datagram, or other data) |
| Ethernet Link | Ethernet frame | Ethernet header, IP packet, and frame trailer |

A TCP segment is a unit created by TCP. An IP packet is the unit IP routes. An Ethernet frame is the unit sent over an Ethernet link. A TCP segment is typically placed inside one IP packet, and the IP packet is placed inside one Ethernet frame. When needed, IP can fragment a packet; doing so does not turn IP fragments into independent TCP segments.

## 2. What Is TCP Segmentation?

TCP provides a bidirectional byte stream. The application writes bytes to a socket; TCP decides how to split that stream into segments suitable for transmission. Each segment has a TCP header containing information such as source/destination ports, sequence number, ACK, control flags, and checksum. The receiving side uses sequence numbers to reassemble data into an ordered byte stream before delivering it to the application.

TCP does not preserve the boundaries of application `send` or `write` calls. For example, if an application writes 3000 bytes at once, TCP may send them across multiple segments. Conversely, multiple small writes may be coalesced by TCP into one segment depending on conditions and implementation. The application must define its own message framing, such as a length field or delimiter.

### MSS Limits TCP Data Volume

**MSS (Maximum Segment Size)** is the maximum amount of TCP application data carried in one segment, excluding the TCP header and IP header. During the TCP handshake, each side can advertise the MSS it is willing to receive. The advertised value is typically calculated from the link MTU and base IP/TCP header sizes.

For example, with a 1500-byte MTU, no IP options, and a base TCP header:

- IPv4: `1500 - 20-byte IPv4 header - 20-byte TCP header = 1460-byte MSS`.
- IPv6: `1500 - 40-byte IPv6 header - 20-byte TCP header = 1440-byte MSS`.

TCP options such as timestamps make the actual TCP header longer, so the amount of data in a specific packet may be lower than the MSS. TCP algorithms may also send less data than the MSS limit due to the receive window, congestion window, pacing, or queued data waiting to be sent.

The MSS advertised in SYN indicates the TCP data limit the advertising side can receive; it is not an end-to-end MTU measurement. The actual path may have a smaller MTU than the local network's MTU. Therefore, TCP often needs to learn the Path MTU or use an MSS adjustment mechanism to avoid generating oversized IP packets.

## 3. What Is IP Fragmentation?

IP fragmentation occurs when an IP packet must cross a link with an MTU smaller than the packet size. IP splits the packet into fragments so that each fragment fits the link's MTU. Each fragment is transmitted as a separate IP packet with its own IP header. Only the final destination host reassembles the fragments back into the original IP datagram.

IP fragmentation does not split a TCP byte stream into new segments. Fragments are simply pieces of the same IP datagram. For a packet carrying TCP, the TCP header usually appears only in the first fragment; subsequent fragments contain the remainder of the IP payload.

### Fragmentation in IPv4

IPv4 supports fragmentation at the source host and, if the DF flag is not set, at routers along the path. The IPv4 header contains related fields:

- **Identification:** helps the destination identify fragments belonging to the same datagram.
- **DF (Don't Fragment):** if set, routers must not fragment that packet.
- **MF (More Fragments):** set on fragments that have more fragments following; the final fragment has MF equal to 0.
- **Fragment Offset:** position of the fragment's payload within the original datagram, measured in 8-byte units.

For example, suppose a 4000-byte IPv4 datagram including a 20-byte IPv4 header needs to cross a 1500-byte MTU link. The original payload is 3980 bytes. Each fragment needs a 20-byte header, so the maximum fragment payload is 1480 bytes. This value is divisible by 8, fitting the unit of Fragment Offset.

| Fragment | Fragment Payload | Total Size | Fragment Offset | MF |
|---|---:|---:|---:|---:|
| 1 | 1480 bytes | 1500 bytes | 0 | 1 |
| 2 | 1480 bytes | 1500 bytes | 185 | 1 |
| 3 | 1020 bytes | 1040 bytes | 370 | 0 |

The destination uses source address, destination address, protocol, Identification, and offset to reassemble the pieces properly. If any fragment is missing, the original datagram cannot be completely reassembled and is typically discarded after a reassembly timeout expires. IP does not require routers to retransmit individual lost fragments.

### Fragmentation in IPv6

IPv6 handles this differently: **IPv6 routers do not fragment packets in transit**. If a packet is larger than the next link's MTU, the router drops the packet and sends an ICMPv6 Packet Too Big message back to the source. The source host can reduce the packet size or, when necessary, create fragments using a Fragment Extension Header. The destination host performs reassembly.

IPv6 links must support a minimum MTU of 1280 bytes. The source still needs to find a size suitable for the actual path. Because routers do not fragment on their own, blocked ICMPv6 Packet Too Big messages can cause a connection to hit a *Path MTU black hole*: small packets get through, while large packets are lost without the source receiving notice to shrink them.

## 4. How Do TCP Segmentation and IP Fragmentation Work Together?

The two mechanisms operate at different layers and can be viewed along the encapsulation chain:

```mermaid
flowchart TD
    A[Application produces byte stream] --> B[TCP splits stream into segments per MSS and send state]
    B --> C[IP encapsulates each TCP segment into an IP packet]
    C --> D{Does packet fit link MTU?}
    D -->|Yes| E[Send packet inside link frame]
    D -->|No, IPv4 and fragmentation allowed| F[IPv4 creates multiple IP fragments]
    D -->|No, IPv4 DF or IPv6 router| G[Do not forward; send MTU error to source]
    F --> H[Destination reassembles IP datagram]
    E --> I[Destination TCP verifies, ACKs, and reassembles byte stream]
    H --> I
    G --> J[Source reduces size; IPv6 may fragment at source]
```

On a well-configured path, TCP chooses segment sizes so that IP packets fit the Path MTU. In that case, each TCP segment is usually carried in one IP packet without needing fragmentation. If TCP generates an oversized packet and IPv4 permits fragmentation, a single TCP segment may be split into multiple IP fragments. If one fragment is lost, the destination cannot reassemble that IP packet; TCP never receives the complete segment and can retransmit the data after detecting loss.

For UDP, the application sends individual datagrams. UDP has no negotiated MSS like TCP. If a large UDP datagram causes the IP packet to exceed the MTU, IP can fragment the IPv4 datagram if allowed; IPv6 requires the source to handle sizing and may use a Fragment Header. Losing one fragment prevents the original UDP datagram from being delivered intact to the application. UDP does not automatically retransmit that datagram.

## 5. Why Should IP Fragmentation Generally Be Avoided?

Fragmentation can help IPv4 move a large datagram across a smaller-MTU link, but it comes with several costs and risks:

- **Losing one piece loses the entire datagram:** if one fragment fails to arrive, the entire datagram cannot be reassembled. For TCP, this can trigger retransmission; for UDP, the application must handle it if needed.
- **Increased overhead:** each fragment carries its own IP header. The same amount of application data requires extra header bytes and more packets.
- **Reassembly consumes memory and time:** the destination must hold fragments in buffers until enough data arrives or a timeout expires.
- **Network devices may handle fragments differently:** some firewalls, NAT devices, load balancers, or packet-inspection systems filter, delay, or mishandle fragments.
- **Harder to observe and diagnose:** the TCP/UDP header is not present in every fragment, so tools or intermediate devices cannot read transport ports from non-initial fragments without reassembly.

With TCP, segmentation by MSS and Path MTU Discovery help avoid IP fragmentation. With UDP, applications should keep datagrams small enough to fit the Path MTU under expected conditions, or use a higher-level protocol with appropriate chunking and recovery mechanisms. Do not assume that a large UDP datagram will always traverse the network successfully.

## 6. Path MTU Discovery and MSS Clamping

**Path MTU (PMTU)** is the smallest MTU along the path between two endpoints in one direction. The local NIC's MTU may be 1500 bytes, but a VPN tunnel, encapsulation tunnel, or intermediate link can make the PMTU smaller. The two directions of a connection can also have different PMTUs.

Path MTU Discovery (PMTUD) helps the source find a packet size that can cross the path without requiring routers to fragment:

- With IPv4, the source usually sets DF. If a packet is too large, the router returns ICMP Destination Unreachable, code Fragmentation Needed, with next-hop MTU information if available.
- With IPv6, the router returns ICMPv6 Packet Too Big when a packet exceeds the next link's MTU.
- The source adjusts packet size based on the received message and continues transmitting.

PMTUD relies on required ICMP messages reaching the source. If a firewall blocks ICMP, a connection may work for small packets yet hang or lose data when sending large packets. This is a classic sign of a PMTU black hole. Some systems use Packetization Layer PMTUD (PLPMTUD), probing packet sizes via transport-layer or packetization-layer feedback to reduce dependency on ICMP.

**MSS clamping** is a technique where a network device modifies the MSS value in TCP SYN packets so endpoints send smaller segments tailored to the MTU of paths like VPNs or PPPoE. This can be a useful compatibility measure, but you need to understand which MTU limit it is masking or compensating for; it does not apply directly to UDP and does not replace proper ICMP/PMTUD handling.

## 7. How to Diagnose MTU and Fragmentation Issues

When an application fails only with large data, file downloads stall, TLS handshakes hang, or certain web pages fail to finish loading, investigate MTU/PMTU. A practical workflow:

1. **Determine the scope:** check whether the issue occurs for all destinations or only over a VPN, tunnel, specific ISP, or specific path. Record the protocol and data size where failures appear.
2. **Check interface MTUs:** on Linux use `ip link show`; on Windows use `netsh interface ipv4 show subinterfaces` and inspect relevant interface configurations.
3. **Probe PMTU with ICMP:** for IPv4 on Linux, `ping -M do -s 1472 <dest-IPv4>` tests a 1500-byte IP packet with basic IPv4 and ICMP headers. On Windows, `ping -f -l 1472 <dest-IPv4>` performs the same test. If unsuccessful, decrease the payload and retry to find the limit.
4. **Use path-probing tools:** `tracepath -n <dest>` on Linux can display PMTU info when devices along the path send the required responses. Results may be incomplete if ICMP is filtered.
5. **Capture packets at both ends if possible:** look for oversized packets, fragments, ICMP Fragmentation Needed, or ICMPv6 Packet Too Big; verify whether notifications make it back to the source.
6. **Check tunnel and firewall settings:** VPNs, encapsulation, NAT, and firewalls can alter usable size or block ICMP. Compare behavior inside and outside the tunnel.

The 1472-byte value in the ping example assumes a 20-byte IPv4 header and 8-byte ICMP header on a 1500-byte MTU path. If IP options, encapsulation, or different headers exist, the limit changes. The target host may block ICMP Echo, so a failed ping test alone is not enough to prove a low MTU; cross-check multiple sources of evidence.

### Useful Wireshark Filters

| Display filter | Purpose |
|---|---|
| `ip.flags.mf == 1` | Find IPv4 fragments with more fragments following |
| `ip.frag_offset > 0` | Find IPv4 fragments with non-zero offset, typically missing the original TCP/UDP header |
| `icmp.type == 3 && icmp.code == 4` | Find ICMPv4 Destination Unreachable / Fragmentation Needed |
| `icmpv6.type == 2` | Find ICMPv6 Packet Too Big |
| `tcp.analysis.retransmission` | Find TCP retransmissions possibly related to packet or ACK loss |

In `tcpdump`, you can capture ICMP to find MTU-related notifications:

```bash
sudo tcpdump -ni eth0 'icmp or icmp6'
```

If you see TCP retransmissions without seeing ICMP packet-too-big messages, you cannot yet conclude MTU is the cause. Packets or ACKs may be lost due to congestion, link errors, or filtering policies. Capturing at both ends helps identify which segment of the path is dropping packets.

## 8. Notes When Reading Captures on a Host

Some NICs and operating systems support offloading to reduce CPU load. With TCP Segmentation Offload (TSO) or Generic Segmentation Offload (GSO), the OS can pass a large buffer down to the NIC; the NIC or lower network layer splits it into properly sized segments before sending it on the wire. On the receive side, Generic Receive Offload (GRO) or Large Receive Offload (LRO) can coalesce multiple packets before passing them up to higher layers.

As a result, a packet capture directly on the sender sometimes shows a TCP packet larger than the MTU or a checksum that looks incomplete. This can be an artifact of the capture point and offloading, not necessarily an oversized packet actually appearing on the transmission path. When you need to confirm frame sizes on the wire, capture at an independent point such as a switch mirror port or suitable network tap, or temporarily disable offload in a controlled test environment.

## 9. Misconceptions to Avoid

**"TCP segmentation and IP fragmentation are the same operation."** Incorrect. TCP segmentation happens at the transport layer and produces TCP segments with sequence numbers. IP fragmentation happens at the network layer and produces fragments of the same IP datagram.

**"MTU 1500 means TCP can send 1500 bytes of application data in one segment."** Incorrect. MTU includes the IP header and IP payload. With basic IPv4/TCP headers, MSS is typically 1460 bytes; with basic IPv6/TCP headers, it is 1440 bytes.

**"If a fragment is lost, IP will automatically resend that fragment."** Incorrect. IP provides no fragment retransmission mechanism. TCP can detect data loss and retransmit the corresponding bytes; UDP does not do this automatically.

**"IPv6 routers can fragment packets like IPv4."** Incorrect. IPv6 routers do not fragment packets in transit. The source must adjust the size or generate fragments itself when needed after processing MTU information.

**"A successful ping proves the application has no MTU issue."** Incorrect. Ping may use packets much smaller than application data; the application can still fail with large packets. Test sizes near the limit and observe ICMP, TCP retransmissions, and actual traffic.

## 10. Things to Remember for Design and Operations

Identify which data unit you are discussing before analyzing: a TCP segment belongs to the transport layer; an IP fragment is part of an IP datagram; an Ethernet frame belongs to the link layer. MTU limits packet size on a link, whereas MSS limits TCP data in a segment. TCP usually adjusts segments so packets fit the PMTU; UDP requires the application to manage datagram size because UDP does not negotiate MSS or retransmit automatically.

When you observe fragmented packets or connections failing only with large data, check MTU along the entire path, PMTUD/ICMP, tunnels, and firewalls. Clearly distinguishing TCP segmentation from IP fragmentation helps identify the responsible layer and choose the right fix.
