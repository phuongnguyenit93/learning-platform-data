# Packet Size, Encapsulation Overhead, and the Risk of Losing Entire Messages

When an application message travels across a network, it is encapsulated through multiple layers. Each layer adds its own header; sometimes there is also a trailer or tunnel header. Consequently, the number of bytes sent by the application does not equal the number of bytes actually occupying the wire. If a packet exceeds the size supported by a link or network path, the system may have to split, retransmit, or drop the packet.

These differences are especially important when choosing between TCP and UDP. TCP transmits a byte stream and handles lost segments itself with ACKs and retransmissions. UDP preserves datagram boundaries but does not guarantee delivery on its own; if an IP datagram is split into multiple fragments and just one fragment is lost, the entire datagram cannot be reassembled for delivery to the application.

After this lesson, you will be able to distinguish MTU, PMTU, and MSS; approximate maximum payload in a packet; explain encapsulation overhead and IPv4/IPv6 fragmentation; predict the consequences of losing a single fragment; and use network tools to find packet-size issues.

## 1. Which Layers Does a Message Traverse?

The application generates data, the transport layer adds a TCP or UDP header, the IP layer adds an IP header, and the link layer encapsulates the IP packet into a frame for transmission across a link. Each name describes a data unit at one layer:

| Layer | Common Data Unit Name | Added Components |
|---|---|---|
| Application | Message / application data | Content formatted per the application protocol |
| TCP | TCP segment | TCP header and data |
| UDP | UDP datagram | UDP header and data |
| IP | IP packet / IP datagram | IP header and segment/datagram |
| Link | Frame | Link technology header and trailer |

For example, a DNS query can be an application message inside a UDP datagram, inside an IP packet, and then inside an Ethernet frame. Layers can add information for routing, demultiplexing, error checking, or transport control.

~~~text
Frame on the link
┌──────────────────────────────────────────────────────────┐
│ Ethernet header │ IP header │ UDP header │ DNS message │FCS│
└──────────────────────────────────────────────────────────┘
                         IP packet
                                  UDP datagram
~~~

The diagram illustrates only a simple case with Ethernet, IPv4, and UDP. TCP replaces the UDP header with a TCP header; IPv6 has a longer base header than IPv4; VLANs, VPNs, or tunneling protocols may add other encapsulation information.

**Encapsulation overhead** is the portion of bytes spent on headers/trailers and control information instead of application data. Overhead is necessary for the network to transport data properly, but it consumes bandwidth and reduces the number of application bytes that can fit into a size-limited packet.

## 2. What Is MTU?

**MTU (Maximum Transmission Unit)** is the maximum size of a network-layer packet that a link can carry in a single transmission according to its configuration. For standard Ethernet, the IP MTU is typically **1500 bytes**. This figure refers to the IP packet size, excluding the Ethernet header and frame FCS.

Concepts to distinguish:

- **Link MTU:** the IP packet size limit on a specific link.
- **Path MTU (PMTU):** the smallest MTU among the links along a path from source to destination, in the direction under consideration.
- **MSS (Maximum Segment Size):** the maximum number of TCP data bytes a TCP segment can carry, excluding the TCP header and IP header.
- **Payload:** the data carried by a layer for the layer above it. Payload at the IP layer is a TCP segment or UDP datagram; payload at the transport layer is application data.

MTU is a packet limit on a link; MSS is a TCP data limit within a segment. These two terms cannot be used interchangeably.

For example, a computer has an Ethernet MTU of **1500**, yet the path traverses a VPN that adds extra headers. If the tunnel does not adjust MTU or MSS appropriately, the inner IP packet may exceed what a segment of the path can carry. The result can be fragmentation, size-reduction errors, or dropped packets.

MTU can differ across interfaces and paths. **1500** is a common value, not a guarantee that every LAN, Wi-Fi, VPN, cellular link, or overlay network uses the same value.

## 3. Headers Reduce Usable Payload

With an IP MTU of **1500** and no options or extension headers, we can approximate the maximum payload as follows:

| Case | IP Header | Transport Header | Maximum Data |
|---|---:|---:|---:|
| IPv4 + UDP | 20 bytes | 8 bytes | 1472 bytes |
| IPv6 + UDP | 40 bytes | 8 bytes | 1452 bytes |
| IPv4 + TCP | 20 bytes | 20 bytes | 1460 bytes (typical MSS) |
| IPv6 + TCP | 40 bytes | 20 bytes | 1440 bytes (typical MSS) |

These values assume an IP MTU of **1500**, IPv4 without IP options, TCP without options, and IPv6 with only the base header. IPv6 extension headers, IP options, or TCP options change the actual amount of data that fits in a packet/segment. Tunnels also reduce the effective size available for inner packets.

Example with UDP over IPv4:

~~~text
IP MTU                            1500 bytes
- IPv4 header                       20 bytes
- UDP header                         8 bytes
---------------------------------------------
UDP application payload            1472 bytes
~~~

UDP length includes the UDP header and application data. IPv4 Total Length includes the IPv4 header and the entire IP payload. Thus, if an application sends **1472 bytes** of UDP data in this example, the UDP datagram is **1480 bytes** long and the IP packet is exactly **1500 bytes** long.

With TCP, MSS is typically negotiated during the handshake. On a **1500-byte** Ethernet MTU, common MSS values are **1460 bytes** for IPv4 and **1440 bytes** for IPv6 under base headers. MSS is the maximum TCP data size, not the size of the entire TCP segment or IP packet.

TCP can use TCP options such as timestamps or selective acknowledgment. Options take space inside the TCP header and reduce the data that can fit in a specific segment. TCP may also send segments smaller than MSS due to application behavior, transport algorithms, or network path conditions.

## 4. IP Fragmentation and Why One Lost Fragment Can Lose the Entire Datagram

**IP fragmentation** splits a large IP datagram into multiple smaller fragments so each fragment can traverse links with a lower MTU. Fragments are forwarded as separate IP packets. The receiver must have all required fragments to reassemble the original datagram.

### IPv4 Fragmentation

IPv4 has a fragmentation mechanism. The IPv4 header includes fields supporting it:

- Identification helps identify fragments belonging to the same datagram.
- Fragment Offset specifies the position of the fragment's data within the original datagram.
- MF (More Fragments) indicates whether more fragments follow.
- DF (Don't Fragment) requests not fragmenting that datagram.

The offset is expressed in 8-byte units. Therefore, data in non-final fragments generally has a length that is a multiple of 8 bytes. Each fragment has its own IPv4 header; only the final receiver reassembles the fragments into the original datagram.

If one fragment is lost and the timeout expires before the receiver collects all fragments, the entire IPv4 datagram cannot be reassembled and is discarded. The application does not receive a partial reassembled datagram.

~~~text
Original datagram
┌──────────────────────────────────────────────┐
│ IP header │               data               │
└──────────────────────────────────────────────┘
                    |
                    v  fragmentation
┌──────────────────────┐ ┌──────────────────────┐ ┌───────────────────┐
│ IP hdr │ fragment 1  │ │ IP hdr │ fragment 2  │ │ IP hdr │ frag 3   │
└──────────────────────┘ └──────────────────────┘ └───────────────────┘
                    \             |             /
                     \            |            /
                      v           v           v
                   Receiver reassembles datagram
~~~

Fragmentation increases overhead because each fragment carries its own IP header. It also complicates processing at the receiver and can interact poorly with firewalls, NAT devices, or network appliances that handle fragments incompletely.

### IPv6 Fragmentation

IPv6 routers along the path **do not fragment packets**. If a packet is too large for the next link, the router drops the packet and sends an ICMPv6 Packet Too Big notification back to the source (if the message can arrive). The source can reduce packet size or generate fragments itself using an IPv6 Fragment extension header.

Thus, in IPv6, fragmentation is performed by the source; intermediate routers do not split packets into fragments as IPv4 can. The receiver still needs all fragments to reassemble the original datagram.

## 5. Risk of Datagram Loss Increases with Fragment Count

Suppose each fragment has an independent loss probability **p**, and a datagram requires **n** fragments. The probability that all fragments arrive is:

~~~text
P(all fragments arrive) = (1 - p)^n
~~~

Therefore, the probability that the datagram is lost because at least one fragment is missing is:

~~~text
P(datagram lost) = 1 - (1 - p)^n
~~~

For example, if each fragment has a **1%** loss probability and a datagram requires **8** fragments:

~~~text
1 - (1 - 0.01)^8 ≈ 0.0773 = 7.73%
~~~

Even when per-fragment loss probability is small, the probability of missing at least one fragment rises as the fragment count grows. This formula assumes independent losses with identical probability; real networks can exhibit burst loss or other correlations. Still, the example shows why you should avoid relying on fragmented datagrams whenever data can be sent in sizes that fit the PMTU.

## 6. TCP and UDP React Differently to Packet Loss

### TCP: Reliable Byte Stream

TCP provides an ordered byte stream to the application. The application does not see TCP segment boundaries and cannot assume one `write()` call corresponds to one segment or one `read()` call. TCP splits the stream into segments fitting MSS and path conditions.

When data is lost:

1. Receiver TCP detects the missing sequence-number gap via duplicate ACKs or other loss-detection mechanisms.
2. Sender TCP retransmits the unacknowledged data.
3. TCP delivers the byte stream to the application strictly in order; data arriving later may have to wait for earlier data to be recovered.

If a fragmented IPv4 packet carrying a TCP segment loses a fragment, receiver IP cannot reassemble the packet. TCP never receives that segment and can retransmit the corresponding data. Retransmission happens in TCP; IP does not request individual lost fragments.

TCP allows applications to receive a reliable byte stream while the connection remains alive, yet packet loss still adds latency due to loss detection, retransmission, and in-order waiting. For latency-sensitive applications, waiting for recovery can delay subsequent data.

### UDP: Independent Datagrams, No Automatic Retransmission

UDP preserves datagram boundaries: each send of a UDP datagram is a separate unit at the UDP layer. UDP does not have built-in ACKs, retransmissions, flow control, or congestion control like TCP.

If a UDP datagram inside an IP packet is lost, the application does not receive that datagram. If the IP packet was fragmented and one fragment is missing, the receiver likewise cannot deliver the original UDP datagram to the application. UDP does not automatically request retransmission of the datagram.

Applications using UDP can implement their own sequence numbers, ACKs, retries, duplicate checks, or recovery mechanisms. If large data must be sent, the application should consider splitting data into small datagrams sized to PMTU, numbering pieces at the application layer, and designing missing-piece detection. Adding custom retransmissions must also account for latency bounds and congestion control.

| Scenario | TCP | UDP |
|---|---|---|
| One segment/datagram is lost | TCP detects and can retransmit | UDP does not retransmit automatically |
| Message boundaries | Not preserved; application sees a byte stream | Preserved per datagram |
| IP fragmentation missing a fragment | Packet fails reassembly; TCP can retransmit data | Datagram never reaches application; UDP does not recover automatically |
| Data arrives out of order | TCP reorders before delivering stream | Application may receive datagrams in a different order |
| Latency on packet loss | May increase due to retransmission and in-order waiting | Can continue with subsequent datagrams, if application permits |

## 7. Path MTU Discovery Helps Avoid Oversized Packets

**Path MTU Discovery (PMTUD)** is a mechanism that helps the source find the largest packet size that can traverse the network path without router fragmentation.

### PMTUD with IPv4

A source can set the DF bit to request that packets not be fragmented. If a router encounters a link with an MTU smaller than the packet, it drops the packet and sends ICMP Destination Unreachable, fragmentation needed (Type 3, Code 4), with next-hop MTU info if available. The source reduces the packet size and retries.

### PMTUD with IPv6

IPv6 routers do not fragment packets. If a packet is too large, the router sends ICMPv6 Packet Too Big (Type 2) to the source. The source adjusts the packet size; if fragmentation is needed, the source itself creates fragments.

### PMTU Black Hole

PMTUD depends on required ICMP notifications reaching the source. If a firewall or network device blocks these messages, the source may keep sending oversized packets without knowing it must shrink them. This phenomenon is commonly called a **PMTU black hole**.

Some symptoms:

- TCP connection succeeds and small data exchanges work, yet loading pages or transferring large files hangs.
- Small pings succeed while large packets fail.
- Some applications work over direct networks yet fail over a VPN or tunnel.

Not every large-data transfer error is caused by MTU. DNS, routing, firewalls, servers, or applications can cause similar symptoms. Correlate packet sizes, ICMP messages, and packet captures before drawing conclusions.

Some systems implement **Packetization Layer PMTUD (PLPMTUD)**, testing sizes at the packetization layer and inferring from protocol feedback to reduce dependency on ICMP. Exact mechanisms depend on the protocol and operating system.

## 8. Tunnels and VPNs Reduce Effective MTU

When an inner packet is wrapped with additional headers to traverse a VPN, GRE, VXLAN, or another tunnel, the outer packet becomes larger than the inner packet. The added headers consume part of the underlay network's MTU.

Illustrative example:

~~~text
Underlay link MTU                       1500 bytes
- outer IP header                         20 bytes
- UDP + tunnel headers                    50 bytes
-------------------------------------------------
Remaining MTU for inner packet          1430 bytes
~~~

The **50-byte** figure is only an illustrative assumption; actual overhead depends on tunnel protocol, outer IP version, encryption options, and configuration. If the inner packet is still **1500 bytes**, the outer packet may exceed the **1500-byte** underlay MTU. The tunnel may then fragment the outer IPv4 packet, return a Packet Too Big / fragmentation needed error, or drop the packet depending on configuration and protocol version.

To handle this, administrators can adjust the tunnel interface MTU, configure MSS clamping for TCP, or adjust application packet sizes. MSS clamping affects TCP only; it does not directly fix large UDP datagrams. Configuration should be based on actual overhead and path PMTU.

## 9. IPv4 Fragmentation Calculation Example

Suppose an application sends **4000 bytes** of data in one UDP datagram over IPv4. The UDP header is **8 bytes**, so the IP payload is **4008 bytes**. Assume the link IP MTU is **1500**, the IPv4 header has no options, and the source/path allow fragmentation.

Each fragment can carry at most **1500 - 20 = 1480 bytes** of IP payload. Because non-final fragments must have a payload that is a multiple of 8 bytes, **1480** is a valid size. The datagram is split into:

| Fragment | IP Payload | IPv4 Header | Total IP Packet Size |
|---|---:|---:|---:|
| 1 | 1480 bytes | 20 bytes | 1500 bytes |
| 2 | 1480 bytes | 20 bytes | 1500 bytes |
| 3 | 1048 bytes | 20 bytes | 1068 bytes |
| **Total** | **4008 bytes** | **60 bytes** | **4068 bytes** |

The UDP header resides in the IP payload of the first fragment; the table counts total IP payload, including the UDP header and 4000 bytes of application data. The total IP packet size after fragmentation is **4068 bytes**, larger than the original **4008 bytes** of payload because each fragment needs its own IPv4 header.

If the second fragment is lost, the receiver cannot reassemble the IP datagram, so the application does not receive that 4000-byte UDP datagram. The arrival of the first and third fragments does not allow the application to receive a partial message.

If the IPv4 packet sets DF, routers are forbidden from fragmenting it. Upon hitting an MTU smaller than the packet size, the router drops the packet and should send ICMP fragmentation needed back to the source. If that notification is blocked, the application may see only a timeout.

## 10. Checking MTU and Fragmentation with Tools

Both local MTU and end-to-end PMTU should be checked. A single ping result is not enough to confirm PMTU if ICMP is blocked or handled specially by devices.

### Linux

~~~bash
# View interface MTU
ip link show dev eth0

# Test unfragmented IPv4 packet:
# 1472 bytes ICMP data + 8 bytes ICMP + 20 bytes IPv4 = 1500
ping -M do -s 1472 -c 3 203.0.113.10

# Probe path PMTU if tracepath is installed
tracepath -n 203.0.113.10

# Capture IPv4 fragments and related ICMP
sudo tcpdump -ni any 'ip[6:2] & 0x3fff != 0 or icmp'
~~~

With `ping -M do`, reduce `-s` incrementally if packets are too large. `-s` is the number of ICMP data bytes, not total IP packet size. In the optionless IPv4 example, total size is `-s` plus 8 bytes ICMP and 20 bytes IPv4.

### Windows PowerShell

~~~powershell
# View MTUs of IPv4 interfaces
netsh interface ipv4 show subinterfaces

# Test IPv4 with Don't Fragment bit:
# 1472 bytes ICMP data + 8 bytes ICMP + 20 bytes IPv4 = 1500
ping -f -l 1472 203.0.113.10
~~~

Reduce `-l` incrementally to find the largest size receiving a reply. If ping is blocked, no response does not prove the packet exceeded MTU; verify with other tools or capture at both ends.

### Wireshark

Useful display filters:

~~~text
# IPv4 fragments: More Fragments or non-zero fragment offset
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv4 fragmentation needed
icmp.type == 3 && icmp.code == 4

# IPv6 Packet Too Big
icmpv6.type == 2

# TCP retransmissions detected by Wireshark
tcp.analysis.retransmission
~~~

When analyzing, check:

1. Does the IP packet size exceed the interface or path MTU?
2. Are there IPv4 fragments or an IPv6 Fragment header?
3. Are ICMP fragmentation needed or ICMPv6 Packet Too Big notifications returning to the source?
4. Does TCP show retransmissions, duplicate ACKs, or missing sequence-number gaps?
5. Does the failure occur only over a tunnel/VPN or also on the direct network path?

## 11. How to Reduce Risks from Oversized Packets

- **Prefer packets fitting PMTU:** applications should pick payload sizes suited to the path rather than relying on default Ethernet MTU.
- **Avoid depending on IP fragmentation:** fragmentation increases overhead, and a single lost fragment can lose the entire datagram.
- **With TCP, let TCP size segments:** MSS and PMTUD bound segment sizes to the path. Avoid framing messages based on the assumption that one send equals one TCP segment.
- **With UDP, keep datagrams compact:** for large data, split at the application layer into multiple datagrams with sequence numbers and proper missing-piece detection. Account for UDP header, IP header, and tunnel overhead.
- **Allow necessary ICMP:** overly broad ICMP filtering can break PMTUD. Policies should allow error messages required for network operation.
- **Account for tunnel overhead:** determine effective MTU after adding VPN/overlay headers; consider adjusting tunnel MTU or TCP MSS clamping when necessary.
- **Measure on the actual path:** NIC MTU is only a local limit; PMTU can be lower at an intermediate hop.

## 12. Common Misconceptions

- **MTU is not MSS.** MTU bounds an IP packet on a link; MSS bounds TCP data in a segment.
- **Ethernet MTU 1500 does not mean an application can send 1500 bytes of payload.** Subtract the IP header and TCP/UDP header, plus any extension headers if present.
- **A TCP segment is not an application message.** TCP provides a byte stream; applications must define message boundaries themselves.
- **UDP datagrams have boundaries, but no delivery guarantee.** A lost datagram is not automatically retransmitted by UDP.
- **Losing one IP fragment can lose the entire IP datagram.** The receiver needs all fragments to reassemble.
- **IPv6 routers do not fragment packets.** The IPv6 source must adjust size or create fragments itself; routers send Packet Too Big.
- **A small ping succeeding does not prove all sizes can pass.** The path may have a lower PMTU, and ICMP may be filtered.

## Self-Check

1. With an MTU of **1500**, a **20-byte** IPv4 header, and an **8-byte** UDP header, what is the maximum UDP payload in a single unfragmented packet?
2. Why can an IPv4 UDP datagram split into four fragments be completely lost even though three fragments arrived?
3. A TCP application sends **5000 bytes** in a single `write()` call. Is the receiving application guaranteed to read one exact 5000-byte block in a single `read()` call? Explain.
4. A website loads small content but hangs when downloading large files over a VPN. State two MTU/PMTUD-related causes to check.
5. When an IPv6 router encounters a packet larger than the next link's MTU, will it fragment the packet itself or notify the source?

**Answer Hints:** (1) 1500 - 20 - 8 = **1472 bytes**. (2) IP reassembles the datagram only when all fragments arrive; missing one fragment prevents delivering the datagram to UDP. (3) No; TCP is a byte stream, `write()` boundaries are not preserved, and `read()` may return fewer bytes than requested. (4) Tunnel MTU too large for the underlay, or ICMP fragmentation-needed / Packet Too Big blocked causing PMTUD to fail. (5) The IPv6 router drops the oversized packet and sends ICMPv6 Packet Too Big; the source adjusts size or fragments itself.
