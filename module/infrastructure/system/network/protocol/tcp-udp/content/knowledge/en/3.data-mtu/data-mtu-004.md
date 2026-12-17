# MTU, MSS, Protocol Headers, and Useful Payload

When TCP or UDP transmits data, application bytes are encapsulated across multiple protocol layers. Each layer adds its own header, and each link has a limit on the size of a packet or frame it can forward. This limit affects how much application data can fit into a single transmission, how many packets need to be sent, and the risk of fragmentation.

Three concepts to distinguish are **MTU** (*Maximum Transmission Unit*), **MSS** (*Maximum Segment Size*), and **useful payload**. MTU limits the packet size on a link; MSS limits the number of TCP data bytes in a segment; useful payload is the data that actually serves the application's goal after subtracting the overhead of protocol layers and application formatting.

## 1. Data Is Encapsulated Across Multiple Layers

An application message passes through TCP or UDP, is then placed inside an IP packet, and is finally encapsulated in a link frame. Each layer has its own header and limits:

```text
+-----------------------------------------------------------+
| Ethernet frame                                            |
|  +-----------------------------------------------------+  |
|  | IP packet                                           |  |
|  |  +-----------------------------------------------+  |  |
|  |  | TCP segment or UDP datagram                   |  |  |
|  |  |  +----------------------+------------------+  |  |  |
|  |  |  | Transport header    | Application data  |  |  |  |
|  |  |  +----------------------+------------------+  |  |  |
|  |  +-----------------------------------------------+  |  |
|  +-----------------------------------------------------+  |
+-----------------------------------------------------------+
```

For example, with TCP over Ethernet:

- Ethernet adds a link header and FCS to deliver the frame within the local network.
- IP adds an IPv4 or IPv6 header to route the packet.
- TCP adds a header to specify ports, sequence numbers, ACKs, windows, and options.
- The application provides data bytes; the application protocol or TLS may add its own metadata and overhead.

When calculating sizes, you must specify whether you are referring to the Ethernet frame, IP packet, TCP segment, UDP datagram, or application data. Mixing up these terms easily leads to errors when configuring MTU or diagnosing dropped packets.

## 2. MTU Is the Packet Limit on a Link

**MTU** is the maximum size of the data unit that an interface or link can transfer in a single transmission at the corresponding layer. In common IP networks, an interface's MTU is generally understood as the maximum size of the **entire IP packet**, including the IP header and IP payload.

Standard Ethernet typically uses an IP MTU of **1500 bytes**. That means an IP packet carried in an Ethernet payload can be at most 1500 bytes long. The Ethernet header and FCS sit outside those 1500 bytes:

| Untagged Ethernet Frame Component | Typical Size |
|---|---:|
| Ethernet header | 14 bytes |
| Ethernet payload (IP packet, up to standard MTU) | 1500 bytes |
| Frame Check Sequence (FCS) | 4 bytes |
| Total frame size from Destination MAC to FCS | 1518 bytes |

The Preamble/SFD and inter-frame gap are accounted for in link occupancy time and are not included in the 1518-byte frame size in the table above. A VLAN tag adds 4 bytes to the Ethernet header, so a tagged frame is typically longer, though that does not automatically increase the IP MTU.

MTU can vary by link technology, interface configuration, and tunnels. Some networks support **jumbo frames** with an MTU greater than 1500, but every device along the path must support the corresponding size. Increasing the MTU on a single host does not make routers or intermediate devices automatically accept larger packets.

## 3. How Many Bytes Do IPv4, IPv6, TCP, and UDP Headers Occupy?

To calculate how much data can be transmitted, you need to know each layer's header size:

| Header | Minimum or Base Size | Notes |
|---|---:|---|
| IPv4 | 20 bytes | Can be up to 60 bytes if IPv4 options are present |
| Base IPv6 | 40 bytes | Extension headers, if present, follow the base header |
| TCP | 20 bytes | Can be up to 60 bytes with TCP options and padding |
| UDP | 8 bytes | Fixed 8-byte UDP header |

The 20-byte values for IPv4 and TCP represent base headers with no options. TCP timestamps, SACK, and other options make the TCP header longer. IPv4 options or IPv6 extension headers also make the actual IP header portion larger.

Therefore, calculations based on minimum headers are a starting point. When you need to ensure packets do not exceed the MTU, you must account for the headers and options actually present on the wire.

## 4. What Is MSS?

**MSS** is the maximum amount of TCP data that a TCP endpoint is willing to receive in a segment, excluding the TCP header and IP header. MSS is exchanged via the MSS option in the SYN segments of the handshake.

For a path with a known IP MTU, the base MSS is typically calculated as:

\[
MSS = MTU - IP\ Header - TCP\ Header
\]

For example, with a 1500-byte MTU and base headers:

| Case | IP MTU | IPv4/IPv6 Header | Base TCP Header | Base MSS |
|---|---:|---:|---:|---:|
| IPv4 + TCP | 1500 | 20 | 20 | 1460 bytes |
| IPv6 + TCP | 1500 | 40 | 20 | 1440 bytes |

An MSS of 1460 is the common value for TCP/IPv4 over a 1500-byte Ethernet MTU. For TCP/IPv6, the base MSS is typically 1440 bytes because the base IPv6 header is 20 bytes longer than IPv4.

MSS is advertised in the receive direction: each endpoint announces the maximum TCP data it wants to receive. The two sides may advertise different values. The MSS value in SYN is not a guarantee that every actual segment will always carry that exact number of bytes; segments can be smaller due to the application sending less data, the receive window, the congestion window, or transmission conditions.

### TCP Options Affect Actual Payload

The base MSS is calculated using base IP and TCP header lengths. When a segment includes TCP options, the data portion must be smaller so that the total IP packet still fits within the MTU. For example, with a 1500-byte MTU, 20-byte IPv4 header, and an actual 32-byte TCP header, the maximum payload for that segment is:

\[
1500 - 20 - 32 = 1448\ \text{bytes}
\]

Therefore, you should not take the advertised MSS and ignore TCP options when calculating actual packet sizes. The TCP stack must adjust the data in the segment so it does not exceed the applicable packet limit.

## 5. Calculating UDP Payload from MTU

UDP does not have a negotiated MSS like TCP. A UDP datagram consists of an 8-byte UDP header and UDP data. The IP packet contains that UDP header and data.

With a 1500-byte IP MTU and base IP headers:

| Case | MTU | IP Header | UDP Header | Max UDP Payload by MTU |
|---|---:|---:|---:|---:|
| IPv4 + UDP | 1500 | 20 | 8 | 1472 bytes |
| IPv6 + UDP | 1500 | 40 | 8 | 1452 bytes |

These are limits calculated for a 1500-byte MTU without IP options or IPv6 extension headers. Applications should generally choose smaller datagrams if the path has a lower MTU, includes a tunnel, or needs to avoid fragmentation.

UDP datagrams preserve message boundaries at the transport layer, but the IP packet carrying the datagram must still fit the MTU or follow IP fragmentation rules. UDP does not automatically split a large message into multiple datagrams and reassemble them for the application. If an application needs to transmit large messages, it must design application-layer segmentation or choose a suitable protocol.

## 6. Header Overhead and Useful Payload

Not every byte on the wire is application data. Part of it is used for Ethernet, IP, TCP/UDP, TLS, and application-protocol headers. The useful payload ratio depends on payload size and the number of overhead layers.

For an IPv4 TCP segment on a 1500-byte Ethernet MTU, with no TCP/IP options and a full-MSS payload:

```text
IP packet (1500 bytes)
  IPv4 header       20 bytes
  TCP header        20 bytes
  TCP data        1460 bytes

Ethernet frame (1518 bytes, excluding preamble/IFG)
  Ethernet header   14 bytes
  IP packet       1500 bytes
  FCS                4 bytes
```

The ratio of TCP data within the IP packet is:

\[
\frac{1460}{1500} \times 100\% \approx 97.33\%
\]

The ratio of TCP data within the 1518-byte Ethernet frame is:

\[
\frac{1460}{1518} \times 100\% \approx 96.18\%
\]

These ratios do not yet subtract physical-layer overhead, preamble/SFD, inter-frame gap, ACKs, retransmissions, TLS records, or application framing. If an application sends only 20 bytes in a segment, the useful-data ratio is much lower even though the MTU is still 1500.

**Goodput** is the rate of useful data actually received by the application, distinct from the raw link rate or throughput measured across all bytes at a given layer. Goodput can be lower due to headers, ACKs, retransmissions, small packets, encryption, and wait times.

## 7. What Is Path MTU?

An IP path typically consists of multiple links with different MTUs. **Path MTU (PMTU)** is the smallest MTU among the links along the path from source to destination, for the route currently in use:

\[
PMTU = \min(MTU_1, MTU_2, \ldots, MTU_n)
\]

For example, a sender goes over Ethernet with an MTU of 1500, then through a tunnel with an effective MTU of 1420, and then to a destination network with an MTU of 1500. The PMTU of that path is no greater than 1420 bytes.

PMTU can differ by direction, routing path, VPN, encapsulation, and time. The path from A to B does not necessarily have the same MTU as the path from B to A. When routes change, a previously learned PMTU may no longer be accurate.

## 8. Path MTU Discovery (PMTUD)

**Path MTU Discovery (PMTUD)** helps the source determine the largest packet size that can traverse the path without requiring routers to fragment packets in the traditional way.

### With IPv4

The source can set the DF (*Don't Fragment*) flag to instruct routers not to fragment the packet. If the packet is larger than the MTU of a subsequent link, the router drops the packet and sends ICMP Destination Unreachable, code *Fragmentation Needed*, along with the next-hop MTU if possible. The source reduces the packet size and retries.

### With IPv6

IPv6 routers do not fragment packets while forwarding. If a packet is larger than the outgoing link's MTU, the router drops the packet and sends ICMPv6 **Packet Too Big** back to the source. The source adjusts the packet size. If IPv6 fragmentation is needed, only the source node creates the Fragment extension header.

```mermaid
sequenceDiagram
    participant S as Source
    participant R as Router with smaller MTU
    participant D as Destination
    S->>R: Packet larger than outgoing link MTU
    Note over R: Cannot forward packet
    R-->>S: ICMP Fragmentation Needed (IPv4) or Packet Too Big (IPv6)
    S->>R: Smaller packet
    R->>D: Forward packet
```

PMTUD depends on whether the required ICMP notifications can reach the source. If a firewall blocks ICMP Fragmentation Needed or ICMPv6 Packet Too Big, the source may not know to reduce the packet size. This can create a **PMTU black hole**: small traffic works, while large packets are dropped without proper adjustment.

## 9. PLPMTUD and Limits When ICMP Is Filtered

**Packetization Layer Path MTU Discovery (PLPMTUD)** finds a suitable packet size by probing at the packetization/transport layer instead of relying entirely on network ICMP messages. The source tests sending packets of increasing sizes and uses protocol feedback to determine which sizes succeed.

PLPMTUD can be helpful when ICMP is filtered or traditional PMTUD is unreliable. However, it requires support from the protocol or implementation; not every application automatically has PLPMTUD. Probing mechanisms must distinguish packet loss due to MTU from loss due to congestion or link errors.

Some TCP stacks include transport-layer MTU probing mechanisms to reduce reliance on ICMP. With UDP, the application or upper-layer protocol usually must handle probe sizes, feedback, and backoff strategies itself.

## 10. IPv4 and IPv6 Fragmentation

Fragmentation splits a large IP packet into multiple fragments so each fragment fits the link MTU. Its operation differs between IPv4 and IPv6:

| Characteristic | IPv4 | IPv6 |
|---|---|---|
| Can routers fragment while forwarding? | Yes, if DF is not set and conditions allow | No |
| Who can create fragments? | Source or routers along the path | Source only |
| Fragmentation info | Identification, Flags, and Fragment Offset in IPv4 header | Separate Fragment extension header |
| Reassembling fragments | Only at the final destination | Only at the final destination |
| When one fragment is missing | Original datagram cannot be reconstructed; dropped after reassembly timeout | Similarly, datagram cannot be completely reconstructed |

Fragmentation is generally undesirable because:

- Losing one fragment prevents the entire datagram from being reassembled.
- Each fragment has its own header, increasing overhead.
- Firewalls, NAT devices, or middleboxes may handle fragments inconsistently.
- Reassembly consumes memory and resources at the destination.
- Some links or devices filter fragments, causing hard-to-diagnose failures.

With TCP, PMTUD and MSS usually produce segments whose IP packets do not need fragmentation. With UDP, applications should keep datagrams within the appropriate PMTU limit or segment messages at the application layer.

## 11. Tunnels, VPNs, and Effective MTU

Tunnels add outer headers to carry the original packet across another network. The added headers consume part of the outer link's MTU, so the effective MTU available for the inner packet is smaller.

For example, an Ethernet link has an MTU of 1500, but a tunnel adds 60 bytes of overhead. Without an appropriate adjustment mechanism, the maximum MTU for the inner packet may only be around:

\[
1500 - 60 = 1440\ \text{bytes}
\]

The 60-byte figure is only an illustrative example; actual overhead depends on tunnel type, IP version, encryption, authentication, padding, and configuration. IPsec, GRE, VXLAN, WireGuard, and other VPNs can have different overheads.

PPPoE typically reduces the IP MTU from 1500 to 1492 bytes because the PPPoE/PPP header takes 8 bytes inside the Ethernet payload. Some providers or configurations support other sizes, so the actual value should be checked.

### MSS Clamping

Some routers or firewalls can adjust the MSS in TCP SYN packets so both endpoints send smaller segments across a tunnel or low-MTU WAN link. This mechanism is commonly called **MSS clamping**.

MSS clamping can help TCP avoid creating oversized IP packets in some broken-PMTUD scenarios. However:

- It only affects TCP; it does not directly solve large UDP datagrams.
- It must modify SYN packets in the appropriate direction.
- It does not replace PMTUD/PLPMTUD or proper ICMP handling.
- Too low a value increases segment count and overhead; too high a value fails to prevent packets from exceeding the MTU.

## 12. Multi-Layer Size Calculation Example

Suppose an application sends TCP data over IPv4 on a 1500-byte Ethernet MTU, with no IP options and no TCP options:

```text
IP MTU                         1500 bytes
Minus IPv4 header                20 bytes
Minus TCP header                 20 bytes
-----------------------------------------
Max TCP data (base MSS)        1460 bytes
```

If the connection traverses a tunnel with 80 bytes of overhead and the outer MTU remains 1500, the effective inner MTU may be 1420 bytes. With base IPv4/TCP headers:

\[
MSS = 1420 - 20 - 20 = 1380\ \text{bytes}
\]

If TCP options take an additional 12 bytes in an actual segment, the maximum payload for that segment drops to:

\[
1420 - 20 - (20 + 12) = 1368\ \text{bytes}
\]

This example shows that base MSS and actual payload in a segment can differ. You must subtract tunnel overhead first, and then subtract the actual IP header and TCP header.

## 13. Signs of a PMTU Black Hole

Some common symptoms when PMTUD does not work properly:

- TCP connection handshake succeeds, but transferring large data stalls or times out.
- Web pages partially load, but certain large responses do not finish.
- Pings with small payloads succeed, while pings with large payloads fail.
- VPN connects successfully, yet some applications or websites fail to load completely.
- Large packets are retransmitted repeatedly without ACK progress.

These are not definitive proof of a PMTU black hole. Firewalls, application bugs, congestion, asymmetric routing, or packet loss can produce similar symptoms. Compare packet captures, ICMP messages, and packet sizes at both ends.

## 14. Diagnosing MTU with System Commands

### Linux

```bash
# View interface MTU
ip link show dev eth0

# View route and interface used for destination
ip route get 198.51.100.20

# Test IPv4 with DF; -s is ICMP payload size
ping -4 -M do -s 1472 198.51.100.20

# Discover path MTU info if supported by the system
tracepath -n 198.51.100.20
```

With a 1500-byte IPv4 MTU, 1472 bytes of ICMP payload plus an 8-byte ICMP header and 20-byte IPv4 header equals 1500 bytes. If the packet does not go through, decrease the payload gradually to find the working threshold. `ping -M do` requests no fragmentation on Linux; syntax and support may vary by version.

### Windows

```powershell
# View interface MTUs
netsh interface ipv4 show subinterfaces

# Test 1500-byte IPv4 packet: 1472 bytes ICMP data + 28 bytes headers
ping -4 -f -l 1472 198.51.100.20

# View route to destination
tracert -d 198.51.100.20
```

The `-f` flag sets the Don't Fragment flag in IPv4; `-l` is the number of ICMP data bytes. Replace the example address with the target to test. Some devices or firewalls block ICMP Echo, so ping failure alone does not prove the MTU is too small.

### Wireshark

Useful display filters:

```text
# IPv4 fragment: More Fragments or non-zero Fragment Offset
ip.flags.mf == 1 || ip.frag_offset > 0

# ICMPv4 reporting fragmentation needed
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big
icmpv6.type == 2

# TCP segment with large payload
tcp.len > 1200
```

When analyzing, inspect IP Total Length or IPv6 Payload Length, TCP Data Offset, TCP options, Fragment Offset, and ICMP messages. A capture on the sending host may not reflect the final packet on the wire due to checksum offload or segmentation offload; when needed, compare with captures on the receiving host or an intermediate device.

## 15. Distinguishing MTU, MSS, PMTU, and Useful Payload

| Concept | Scope | Question It Answers |
|---|---|---|
| MTU | One link/interface | What is the largest IP packet that can cross this link? |
| PMTU | A path from source to destination | What is the smallest MTU along the current route? |
| MSS | TCP data in a segment | How many bytes of data can a TCP segment carry at most? |
| UDP payload | Data in a UDP datagram | After IP and UDP headers, how many bytes remain for datagram data? |
| Useful payload | Application layer | How many bytes are actually the application content being exchanged? |
| Throughput | A specific measurement layer | How many bits/bytes are transferred per unit of time? |
| Goodput | Useful application data | How much useful data reaches the application per unit of time? |

When reading benchmark reports, check at which layer throughput was measured. A tool might report TCP data rate, IP bytes, or link bytes; numbers cannot be compared directly if overhead accounting differs.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Ethernet MTU 1500 means the Ethernet frame is 1500 bytes | MTU 1500 is typically the max IP packet; untagged frames are usually 1518 bytes including FCS. |
| MSS includes TCP and IP headers | MSS is TCP data only; headers are subtracted from MTU. |
| MSS 1460 is always right for all TCP/IPv4 | This is the base value on MTU 1500 with 20-byte IPv4/TCP headers; tunnels and options can reduce actual payload. |
| UDP automatically segments large messages | UDP preserves datagrams; applications must segment if messages exceed appropriate limits. |
| IPv6 routers can fragment packets | IPv6 routers do not fragment while forwarding; the source handles fragmentation if needed. |
| MSS clamping fixes all MTU problems | It only affects TCP SYN and does not directly fix UDP or all PMTUD failures. |
| Jumbo frames only need enabling on the sender | Every involved link and intermediate device must support the appropriate size. |
| Ping payload 1472 is a 1472-byte packet | With IPv4, add 8-byte ICMP header and 20-byte IPv4 header; total is 1500 bytes in the no-options example. |

## 17. Self-Check

1. **Ethernet IP MTU is 1500 bytes, and both IPv4 and TCP headers are 20 bytes.** The base MSS is `1500 - 20 - 20 = 1460` bytes.
2. **Ethernet IP MTU is 1500 bytes, IPv6 header is 40 bytes, and UDP header is 8 bytes.** Maximum UDP payload with base headers is `1500 - 40 - 8 = 1452` bytes.
3. **A TCP segment has 12 extra bytes of TCP options.** Actual payload must decrease by 12 bytes compared to the base-TCP-header calculation so the IP packet stays within the MTU.
4. **A path has MTUs of 1500, 1420, and 1500 bytes.** The path's PMTU is 1420 bytes.
5. **An IPv4 packet has DF set and exceeds the next router's MTU.** The router can drop the packet and send ICMP Fragmentation Needed if the message is allowed back to the source.
6. **An IPv6 packet exceeds the outgoing link MTU.** The router sends ICMPv6 Packet Too Big; the source adjusts the packet size.
7. **A VPN adds 60 bytes of overhead on a 1500-byte MTU link.** Effective MTU for the inner packet may drop to around 1440 bytes before subtracting inner IP/transport headers.
8. **TCP handshake succeeds, but large data transfers stall.** Check for a PMTU black hole, filtered ICMP, tunnel overhead, and packet captures on both ends.

When calculating data sizes, start from the path MTU, subtract the actual IP header and TCP/UDP header, and then determine the payload that can be sent. With TCP, MSS helps bound segment data; with UDP, the application must proactively keep datagrams within the PMTU or segment them at the application layer. To achieve good goodput, minimize unnecessary overhead while respecting the MTU across the entire transmission path.
