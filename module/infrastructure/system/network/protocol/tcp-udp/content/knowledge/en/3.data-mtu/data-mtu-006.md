# Fragmentation Differences Between IPv4 and IPv6

## Lesson Objectives

After this lesson, you will be able to:

- Explain MTU, IP fragmentation, and why a packet can exceed the MTU along a transmission path.
- Read IPv4 fragmentation fields such as Identification, DF, MF, and Fragment Offset.
- Describe how IPv6 uses the Fragment extension header and why IPv6 routers do not fragment packets.
- Distinguish IP fragmentation from TCP splitting data into segments.
- Explain the role of Path MTU Discovery (PMTUD) and the impact of fragmentation on TCP and UDP.
- Use packet-capture and MTU-testing tools to find errors related to oversized packets.

## 1. MTU and IP Fragmentation

**MTU (Maximum Transmission Unit)** is the maximum size of a network-layer packet that a link can carry in a single transmission. For standard Ethernet, the IP MTU is typically 1500 bytes. This figure measures the IP packet size, excluding the Ethernet header and link-layer overhead.

A transmission path may traverse multiple links with different MTUs. **Path MTU (PMTU)** is the smallest MTU along the entire path from source to destination. An IP packet may fit the LAN MTU yet be too large for an intermediate link, such as a VPN tunnel or an encapsulated connection.

When an IP packet is larger than the MTU of the next link, the sending device must handle that condition. Depending on the IP version and control flags, the packet can be divided into fragments, or dropped with an error reported back to the source. Fragmentation happens at the IP layer; it is not an application-level data splitting operation.

~~~mermaid
flowchart TD
    A[Source creates IP packet] --> B{Does packet fit next MTU?}
    B -->|Yes| C[Forward packet]
    B -->|No| D{IP version and fragmentation policy?}
    D -->|IPv4, DF = 0| E[IPv4 fragmentation allowed]
    D -->|IPv4, DF = 1| F[Drop and report error if possible]
    D -->|IPv6 via router| G[Router drops and sends Packet Too Big]
    E --> H[Destination reassembles fragments]
    F --> I[Source adjusts size]
    G --> I
~~~

Each IP fragment is forwarded as a separate IP packet. If one fragment is lost, the destination cannot reassemble the entire original datagram. Therefore, fragmentation increases overhead and makes a large packet depend on all fragments arriving.

## 2. Fragmentation in IPv4

The IPv4 header has fields supporting fragmentation:

- **Identification:** value used to identify fragments belonging to the same original datagram.
- **DF (Don't Fragment):** if set to 1, the packet must not be fragmented. If a router needs to send the packet over a link with a smaller MTU, the router must drop the packet and typically sends an ICMP message indicating fragmentation is needed.
- **MF (More Fragments):** equals 1 if more fragments follow; equals 0 on the final fragment of the datagram.
- **Fragment Offset:** position of the fragment's data within the original payload, measured in 8-byte units.

When fragmented, each fragment has its own IPv4 header. Fragments of the same datagram share the same source address, destination address, protocol, and Identification; Fragment Offset indicates data position, while MF indicates whether the last fragment has been reached. The first fragment has an offset of 0; if more fragments follow, MF is 1. The last fragment has MF equal to 0.

For example, suppose an IPv4 datagram has 4000 bytes of payload and must traverse a 1500-byte MTU link. With a basic 20-byte IPv4 header, each fragment can carry at most 1480 bytes of payload. 1480 is divisible by 8, matching the Fragment Offset representation. The datagram can be divided into three fragments:

| Fragment | Fragment Payload | Fragment Offset | MF |
|---|---:|---:|---:|
| 1 | 1480 bytes | 0 | 1 |
| 2 | 1480 bytes | 185 | 1 |
| 3 | 1040 bytes | 370 | 0 |

The second fragment's offset is `1480 / 8 = 185`; the third fragment's offset is `2960 / 8 = 370`. Each fragment also has a 20-byte IPv4 header, making their sizes 1500, 1500, and 1060 bytes respectively. The example assumes no IPv4 options and a link MTU of exactly 1500 bytes.

IPv4 allows the source to create fragments and allows routers to fragment packets when DF is 0. Fragments are reassembled at the final destination host, not at intermediate routers. If a fragment is lost or fails to arrive before the reassembly buffer times out, the entire datagram cannot be reassembled and will be discarded.

## 3. Fragmentation in IPv6

The base IPv6 header does not contain DF, MF, and Fragment Offset fields like IPv4. IPv6 uses a separate **Fragment extension header** when the source needs to split a packet into multiple fragments.

The key difference is that **IPv6 routers do not fragment packets while forwarding**. If a packet is larger than the next link's MTU, the router drops the packet and sends an ICMPv6 **Packet Too Big** message back to the source. The source is responsible for reducing packet size or generating IPv6 fragments if upper-layer protocols and the application need to transmit large datagrams.

The Fragment extension header holds the information needed for reassembly, including:

- **Identification:** 32-bit value used to match fragments belonging to the same original packet.
- **Fragment Offset:** position of the fragment's data, measured in 8-byte units.
- **M flag:** indicates whether more fragments follow or this is the last fragment.

Each IPv6 fragment carries an IPv6 header and a Fragment extension header. Extension headers preceding the Fragment header are copied according to IPv6 rules; the data following the Fragment header is split into fragments. Only the final destination reassembles the original packet.

IPv6 requires every link to support a minimum MTU of 1280 bytes. If a link cannot carry a 1280-byte packet intact, the link layer must provide its own fragmentation and reassembly mechanism so IPv6 can still operate with this minimum size.

~~~mermaid
sequenceDiagram
    participant S as IPv6 Source
    participant R as IPv6 Router
    participant D as Destination
    S->>R: IPv6 packet larger than next MTU
    R-->>S: ICMPv6 Packet Too Big (appropriate MTU)
    Note over S: Source reduces size or creates Fragment header
    S->>R: IPv6 fragments fitting MTU
    R->>D: Forward each fragment
    Note over D: Destination reassembles original packet
~~~

Thus, IPv6 shifts the responsibility for sizing and fragmentation back to the source. Intermediate routers only forward packets that fit the MTU or inform the source that an adjustment is needed.

## 4. Comparing IPv4 and IPv6 Fragmentation

| Criterion | IPv4 | IPv6 |
|---|---|---|
| Fragmentation information | Fields in IPv4 header: Identification, DF, MF, Fragment Offset | Separate Fragment extension header |
| Can routers fragment while forwarding? | Yes, if DF = 0 | No |
| Can the source fragment? | Yes | Yes, using the Fragment extension header |
| When packet is oversized and not fragmented | With DF = 1, router drops and typically sends ICMP Destination Unreachable, code Fragmentation Needed | Router drops and sends ICMPv6 Packet Too Big |
| Where reassembly occurs | Final destination | Final destination |
| Required minimum MTU | No universal minimum MTU for all links; IPv4 hosts must be prepared to receive 576-byte datagrams | Every IPv6 link must support a minimum MTU of 1280 bytes |

IPv6 does not eliminate the possibility of fragmentation altogether. It changes where and how fragmentation happens: the source can create a Fragment header, while routers do not split packets in transit. In modern network design, both IP versions should minimize reliance on fragmentation by discovering and respecting PMTU.

## 5. Path MTU Discovery

**Path MTU Discovery (PMTUD)** helps the source find the largest IP packet size that can traverse the entire path without requiring router fragmentation.

With IPv4, PMTUD transmits packets with DF set to 1. If a router encounters a link with an MTU smaller than the packet size, the router drops the packet and sends ICMP Destination Unreachable, code 4 (Fragmentation Needed), along with the next-hop MTU if possible. The source reduces packet size and retries.

With IPv6, the router sends ICMPv6 Packet Too Big (Type 2) when a packet is too large. This message contains the MTU of the link that prevented the packet from passing. The source uses that information to adjust packet size; the router does not create fragments on the source's behalf.

~~~mermaid
flowchart TD
    A[Source sends packet at current size] --> B[Router on path]
    B --> C{Does size fit MTU?}
    C -->|Yes| D[Destination receives packet]
    C -->|No| E[ICMP reports Fragmentation Needed or Packet Too Big]
    E --> F[Source updates PMTU]
    F --> G[Reduce packet size]
    G --> A
~~~

PMTUD works properly only when the required ICMP messages can return to the source. If a firewall or network device blocks ICMP, the source may keep sending oversized packets without receiving the necessary notice. This phenomenon is commonly called a **PMTU black hole**: connections can be established successfully and some small data passes through, but large responses or transfers hang.

A complementary approach is **Packetization Layer PMTUD (PLPMTUD)**. This mechanism uses feedback at the packetization or transport layer to probe suitable packet sizes, reducing reliance on receiving ICMP messages. PLPMTUD does not mean all ICMP can be blocked safely; error messages necessary for network operation must still be handled properly.

## 6. How Does IP Fragmentation Affect TCP and UDP?

### TCP: Uses MSS to Avoid IP Fragmentation

TCP provides a byte stream and divides the data stream into segments itself. Each segment is encapsulated in an IP packet. The maximum TCP data size in one segment is called **MSS (Maximum Segment Size)**; MSS only counts TCP data, excluding the IP header and TCP header.

During the TCP handshake, each side can advertise the MSS it is willing to receive. MSS is typically calculated from the interface MTU and basic IP/TCP header sizes. For example, with a 1500-byte MTU and no IP options or IPv6 extension headers:

| Case | IP Header | Base TCP Header | Approximate MSS |
|---|---:|---:|---:|
| IPv4 | 20 bytes | 20 bytes | 1460 bytes |
| IPv6 | 40 bytes | 20 bytes | 1440 bytes |

TCP options and extension headers increase the actual overhead of each packet. TCP must account for them when creating segments so packet sizes do not exceed PMTU. The MSS advertised in the handshake is a receive data limit for the peer; the PMTU along the path can still be lower than the source interface MTU, so TCP must adjust via PMTUD or PLPMTUD.

If TCP uses segments fitting the PMTU, IP can carry each segment as one packet matching the MTU without fragmentation. This is generally more reliable and efficient than letting IP split a segment into multiple fragments: if a single fragment is lost, the entire IP datagram must be reassembled before TCP can process that segment.

### UDP: One Datagram May Need Multiple IP Fragments

UDP preserves application datagram boundaries. UDP does not split an application datagram into multiple smaller datagrams to fit PMTU. If a UDP datagram after IP encapsulation exceeds the MTU, IP can fragment it per IPv4 or IPv6 rules; if it cannot be fragmented, the packet is dropped and the source must adjust.

UDP has no built-in ACK or retransmission. If one fragment of a UDP datagram is lost, the destination cannot reassemble that datagram; the application misses the datagram entirely. Therefore, UDP applications should generally bound datagram size by PMTU, or design application-layer fragmentation with sequence numbers, missing-piece detection, and an appropriate retransmission policy.

For example, with a 1500-byte MTU and basic headers only, the maximum UDP payload of an unfragmented packet is approximately 1472 bytes on IPv4 (`1500 - 20 - 8`) and 1452 bytes on IPv6 (`1500 - 40 - 8`). This is an illustrative limit at MTU 1500; actual PMTU may be lower due to VPNs, tunnels, PPPoE, or other encapsulation.

## 7. Example and Diagnostics

Suppose a client sends data over a path with a 1500-byte MTU, while a tunnel along the path only allows 1400-byte IP packets. If the source keeps sending 1500-byte packets:

- With IPv4 and DF = 0, the router can fragment the packet so each fragment fits the 1400-byte MTU.
- With IPv4 and DF = 1, the router must drop the packet and send ICMP Fragmentation Needed if possible.
- With IPv6, the router drops the packet and sends ICMPv6 Packet Too Big; the source must shrink the packet or create fragments.
- With TCP, proper PMTUD/MSS creates segments fitting the 1400-byte PMTU.
- With UDP, the application must send smaller datagrams or implement handling for large datagrams; it should not rely on IP fragmentation to deliver large messages.

### Signs in Packet Captures

| Sign | Meaning to Check |
|---|---|
| IPv4 with MF = 1 or non-zero Fragment Offset | The IPv4 packet is a fragment of a fragmented datagram. |
| IPv4 DF = 1 and ICMP Fragmentation Needed appears | The packet exceeded the next hop's MTU and was not allowed to fragment. |
| ICMPv6 Packet Too Big present | An IPv6 router reported the packet was too large and provided the MTU to follow. |
| Only large data hangs while small data works | May involve a PMTU black hole or filtered ICMP. |
| One large UDP datagram appears as multiple IP fragments | Check PMTU and the risk of losing the entire datagram if one fragment is lost. |

Wireshark can use the following display filters to begin analysis:

    ip.flags.mf == 1 || ip.frag_offset > 0
    icmp.type == 3 && icmp.code == 4
    icmpv6.type == 2

For IPv6, inspect the packet's extension headers to look for a Fragment header. Not every IPv6 packet has a Fragment header; most normal TCP traffic should adjust to PMTU so fragmentation is unnecessary.

On Windows, you can test an unfragmented IPv4 packet with the following command:

    ping -f -l 1472 <dest-IPv4-address>

`-f` sets the Don't Fragment flag and `-l 1472` sets the ICMP payload size. Replace `<dest-IPv4-address>` with a testable target address. Adding 8 bytes of ICMP and 20 bytes of IPv4 produces a 1500-byte IP packet. To test other sizes, decrease the payload step by step and record responses. Results also depend on whether ICMP is allowed along the path; ping failure does not automatically prove the MTU is too small.

A practical diagnostic workflow:

1. Identify the protocol, source/destination addresses, and packet size failing.
2. Check MTU on the source interface, path, and any tunnels or encapsulation layers.
3. Capture packets at the source and, if possible, past the suspected link to see if packets are fragmented or dropped.
4. For IPv4, check DF, MF, Fragment Offset, and ICMP Fragmentation Needed. For IPv6, check ICMPv6 Packet Too Big and the Fragment extension header.
5. Check whether firewalls allow required ICMP notifications back to the source.
6. For TCP, check MSS and PMTUD/PLPMTUD capability. For UDP, check datagram size and how the application reacts to datagram loss.

Note when capturing directly on the sender: offload features like TSO, GSO, or GRO can cause a host capture to display data units larger than the actual packets on the wire. When results appear to exceed MTU, compare against a capture on the physical interface or an intermediate network device before concluding fragmentation occurred.

## 8. Common Misconceptions

- **"IPv6 does not support fragmentation."** IPv6 still supports fragmentation via the Fragment extension header; only the source creates fragments, and routers do not fragment while forwarding.
- **"IPv4 routers always fragment oversized packets."** Routers can only fragment when DF equals 0. When DF equals 1, the router must drop the packet and report an error if possible.
- **"TCP segmentation and IP fragmentation are the same thing."** TCP segmentation splits a byte stream into segments at the transport layer. IP fragmentation splits one IP datagram into fragments at the Internet layer.
- **"One lost fragment only loses part of the application data."** If one fragment is lost, the entire IP datagram cannot be reassembled. TCP can recover the segment via retransmission; UDP has no built-in recovery.
- **"Blocking ICMP keeps the network secure without affecting data transfer."** Blocking necessary ICMP messages can break PMTUD, causing connections to work only for small data.

## Key Takeaways

MTU limits IP packet size on each link; PMTU is the smallest MTU along the path. IPv4 can fragment at the source or routers if DF equals 0, using Identification, MF, and Fragment Offset for reassembly at the destination. IPv6 uses a Fragment extension header and only the source fragments; routers send Packet Too Big when packets exceed MTU. PMTUD helps the source adjust sizes to avoid fragmentation. TCP typically uses MSS and PMTU to create segments that fit the path, while UDP applications must watch datagram sizes because losing one fragment loses the entire datagram.
