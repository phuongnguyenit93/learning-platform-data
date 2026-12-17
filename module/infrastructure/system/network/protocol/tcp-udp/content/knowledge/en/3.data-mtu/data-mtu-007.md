# Path MTU Discovery and the Role of ICMP

An IP packet may pass through multiple networks and devices before reaching its destination host. Each link along the path has its own packet size limit. If the sender generates a packet larger than an intermediate hop's limit, the packet can be fragmented or dropped. When the required error notification fails to reach the sender, connections sometimes complete the handshake yet stall when transferring large data.

**Path MTU Discovery (PMTUD)** helps the sender find the largest IP packet size that can traverse a transmission path without router fragmentation. ICMP provides vital feedback for this mechanism to work: ICMPv4 reports that fragmentation is needed while the DF flag is set; ICMPv6 sends Packet Too Big messages. Understanding the relationship between MTU, PMTUD, and ICMP helps diagnose network failures that appear only with large packets, especially over paths with VPNs or tunnels.

## 1. What Are MTU and Path MTU?

**MTU (Maximum Transmission Unit)** is the maximum size of a data packet that a link can carry in one transmission unit without requiring fragmentation at the IP layer. In an IP context, an interface's MTU is generally understood as the maximum size of the entire IP packet, including the IP header and inner data; it does not count the Ethernet frame header and error-checking trailer.

For example, standard Ethernet has an IP MTU of `1500` bytes. An IPv4 packet up to 1500 bytes long can fit inside a standard Ethernet payload. The Ethernet header and frame check trailer are counted separately. Some networks support jumbo frames with a larger MTU, but all involved devices and links must be configured compatibly.

**Path MTU (PMTU)** is the smallest MTU among the links a packet crosses on a specific path. If a path has three hops with MTUs of 1500, 1492, and 1400 bytes respectively, the PMTU of that path is 1400 bytes.

```text
Sender             Router A             Router B             Receiver
MTU 1500           MTU 1500             MTU 1400
   |                   |                    |                    |
   +--- packet 1450 ---+--- packet 1450 ----X                    |
                                            |
                                   Packet exceeds MTU 1400
                                   Router B must handle it
```

Points to remember:

- PMTU depends on the routing path currently in use. When routes change, PMTU can change as well.
- The two directions of a communication session may traverse different paths, so forward and return PMTUs do not have to be equal.
- IPv4 and IPv6 have different header sizes, so the same link MTU can allow different upper-layer data sizes.
- VPNs, GRE, VXLAN, and other encapsulation mechanisms add headers to packets. That overhead reduces the remaining space for the inner IP packet.

Do not confuse MTU with application data size. MTU bounds the entire IP packet; TCP or UDP payloads must share that space with their respective headers.

## 2. IP Fragmentation and the Oversized Packet Problem

When an IP packet is larger than the next hop's MTU, handling differs between IPv4 and IPv6.

### IPv4: The DF Flag Decides Whether Routers May Fragment

The IPv4 header includes the **DF (Don't Fragment)** flag:

- If DF equals `0`, routers can fragment the IPv4 datagram so each piece fits the next hop's MTU. The destination host reassembles the fragments before passing the datagram up.
- If DF equals `1`, routers must not fragment. If a packet exceeds MTU, the router drops the packet and typically sends back ICMPv4 Destination Unreachable, Type `3`, Code `4` — *Fragmentation Needed and Don't Fragment was Set*. Under classic PMTUD, the message can indicate the next-hop MTU so the sender can adjust packet size.

IPv4 fragmentation at routers has several drawbacks. Each fragment has its own IP header; losing one fragment can prevent the entire datagram from being reassembled; some firewalls or NAT devices handle fragments poorly. Thus, PMTUD tries to let the source send packets that fit the PMTU rather than relying on in-path fragmentation.

### IPv6: Routers Do Not Fragment Packets

IPv6 routers do not fragment packets while forwarding. If a packet is larger than the next link's MTU, the router drops the packet and sends **ICMPv6 Packet Too Big**, Type `2`, Code `0`, along with the MTU the source must respect.

If IPv6 fragmentation is needed, it is performed by the source host using a Fragment extension header. IPv6 has no equivalent DF flag in its base header because routers are never permitted to fragment. ICMPv6 therefore plays an essential role in telling the source when to shrink packets.

## 3. What Does ICMP Do in Path MTU Discovery?

ICMP (Internet Control Message Protocol) is a control and error-reporting protocol accompanying IP. ICMP does not use TCP/UDP ports. It carries notifications that help network devices and hosts inform one another about packet forwarding status or errors encountered.

Some familiar ICMP messages:

| Message | Meaning | Example Usage |
| --- | --- | --- |
| Echo Request / Echo Reply | Request and reply to test reachability | `ping` command |
| Destination Unreachable | Unable to deliver packet to destination or target service | Reporting no route, refusal, or size handling needed |
| Time Exceeded | IPv4 TTL or IPv6 Hop Limit expired | Traceroute tools receiving responses from intermediate routers |
| IPv4 Fragmentation Needed | Packet exceeded MTU while DF was set | Classic IPv4 PMTUD |
| IPv6 Packet Too Big | Packet exceeded next hop's MTU | IPv6 PMTUD |

The two notifications directly tied to PMTUD are:

| IP | Notification Name | Type | Code |
| --- | --- | ---: | ---: |
| IPv4 | Destination Unreachable — Fragmentation Needed | 3 | 4 |
| IPv6 | Packet Too Big | 2 | 0 |

Error messages usually include part of the original packet so the sender can identify which flow or packet triggered the error. With ICMPv4 Fragmentation Needed, the Next-Hop MTU field can indicate the maximum size accepted by the next hop. ICMPv6 Packet Too Big likewise carries the MTU value of the limiting link.

ICMPv6 is also used for many other IPv6 functions, such as Neighbor Discovery. Blocking all ICMPv6 can break not only PMTUD but basic IPv6 operation as well. Firewall policies should permit required ICMP/ICMPv6 messages under appropriate rules rather than blindly blocking everything by protocol name.

## 4. How Does Classic PMTUD Work?

PMTUD helps the source host adjust packet sizes to the PMTU. The basic mechanism works as follows:

1. The sender starts with a packet size matching the local MTU or a known PMTU value. With IPv4, classic PMTUD sets DF so routers do not fragment the packet.
2. The packet traverses routers. If a router encounters a link with an MTU smaller than the packet, the router drops the packet instead of forwarding it.
3. The router sends ICMP Fragmentation Needed (IPv4) or ICMPv6 Packet Too Big (IPv6) back to the sender.
4. The sender identifies the affected packet or path, updates its PMTU information, and sends smaller packets.
5. The process repeats if another hop further along has an even lower MTU. Once the size fits, packets can traverse the entire path without router fragmentation.

```mermaid
sequenceDiagram
    participant H as Sender
    participant R as Router with small MTU
    participant D as Receiver
    H->>R: IP packet exceeding MTU (IPv4 DF=1)
    R--xD: Do not forward packet
    R-->>H: ICMP Fragmentation Needed / Packet Too Big
    Note over H: Update PMTU and reduce packet size
    H->>R: Smaller IP packet
    R->>D: Forward packet
```

PMTUD can cache learned PMTU values so subsequent packets along that path use an appropriate size. This cached information may expire or require updating when routing paths change. PMTU can also be tracked separately for different flows or destinations.

## 5. PMTU Black Hole: When ICMP Fails to Reach the Sender

Classic PMTUD depends on ICMP messages reaching the source host. If a firewall or intermediate device blocks ICMP Fragmentation Needed or ICMPv6 Packet Too Big, the sender does not know packets were dropped for exceeding MTU. This phenomenon is commonly called a **Path MTU black hole**.

Common symptoms:

- Small pings or TCP handshakes succeed, while large data transfers become slow, hang, or time out.
- A web page loads its initial interface, but large content fails to finish loading.
- SSH or an interactive protocol works initially, then stalls when transferring large blocks of data.
- Large packets are retransmitted repeatedly; small packets still pass normally.
- The issue appears only over a VPN, tunnel, or specific network path.

Example: a path has a 1400-byte PMTU, yet the sender continues transmitting 1500-byte packets. The router at the bottleneck hop drops the packets and sends an ICMP message reporting a 1400-byte MTU. If the firewall blocks ICMP, the sender keeps retrying with the oversized packet size. The application can appear hung even though IP addresses and destination ports are completely correct.

Not every timeout when sending large packets is a PMTU black hole. The destination may block Echo Requests, the route may be dropping packets, or the service may simply be unresponsive. Combine size tests, packet captures, and routing information to confirm.

## 6. Distinguishing MTU, MSS, TCP Segmentation, and IP Fragmentation

These concepts relate to size but belong to different layers:

| Concept | Layer | Meaning |
| --- | --- | --- |
| MTU | Link / IP interface | Maximum IP packet size a link can carry |
| PMTU | IP path | Smallest MTU along the path from source to destination |
| MSS (Maximum Segment Size) | TCP | Maximum TCP data bytes in a segment, excluding IP and TCP headers |
| TCP segmentation | TCP | Splitting a byte stream into TCP segments before passing down to IP |
| IP fragmentation | IP | Splitting one IP datagram into multiple fragments to cross a smaller-MTU link; IPv6 routers do not do this |

With a 1500-byte Ethernet MTU, assuming no IP options or TCP options alter the actual calculation:

- IPv4 TCP MSS is typically `1500 - 20 - 20 = 1460` bytes.
- IPv6 TCP MSS is typically `1500 - 40 - 20 = 1440` bytes.

MSS only limits TCP data inside a segment. It is not the MTU and does not apply directly to UDP. When two TCP peers exchange MSS in SYN, they advertise the TCP data limit they can receive in a single segment. If the path has a PMTU lower than the local MTU, TCP still needs an adaptation mechanism like PMTUD or PLPMTUD to avoid building oversized packets.

Network devices sometimes perform **MSS clamping**: modifying the MSS value in SYN packets so both TCP endpoints send smaller segments, typically to accommodate VPN or tunnel overhead. This can be a practical workaround for TCP, but it does not replace general PMTUD and does not directly fix UDP datagrams.

## 7. PLPMTUD: Discovering MTU at the Packetization Layer

To reduce dependence on ICMP, modern systems can use **Packetization Layer Path MTU Discovery (PLPMTUD)**. Instead of only waiting for ICMP errors, the packet-producing layer (such as TCP or a datagram protocol) proactively tests larger sizes and uses the protocol's own feedback to assess whether packets arrived.

Overview of the approach:

1. Start from a known safe size.
2. Send probes of larger sizes under conditions where outcomes can be confirmed.
3. If the probe is confirmed successful, try probing larger sizes.
4. If the probe fails, distinguish packet loss due to congestion from failure due to size; fall back to the confirmed size and continue probing cautiously.

PLPMTUD can still use ICMP hints when received, without relying entirely on ICMP. Specific implementation details depend on the protocol and operating system. Some protocols running over UDP can also implement packet-size discovery at their own layer.

## 8. Testing PMTU in Practice

You can use ping with controlled packet sizes to check limits on a path. This is a useful test, though results depend on whether the destination and intermediate devices allow ICMP.

### Windows: Testing IPv4 with DF

```powershell
ping -4 -f -l 1472 198.51.100.20
```

In this command:

- `-4` forces IPv4.
- `-f` sets the Don't Fragment flag.
- `-l 1472` sets the ICMP Echo data size to 1472 bytes.

With a 20-byte IPv4 header and 8-byte ICMP Echo header, the total IP size is `1472 + 8 + 20 = 1500` bytes. If the path does not accept that size, lower the `-l` value to find the largest size that receives a reply. You can use binary search to narrow down the range faster.

### Linux: Testing IPv4 and Viewing PMTU

```bash
# Send 1500-byte IPv4 packet, disallow fragmentation
ping -4 -M do -s 1472 -c 3 198.51.100.20

# Probe path and display PMTU info if detected by the tool
tracepath -n 198.51.100.20

# View the route the host will use to the destination
ip route get 198.51.100.20

# View MTUs of local interfaces
ip link show
```

For IPv6, an Echo Request packet has a 40-byte IPv6 header and 8-byte ICMPv6 header. Thus, a 1452-byte payload creates a 1500-byte total IPv6 packet. You can test appropriate sizes with your OS's IPv6 ping tool; syntax varies by tool version. IPv6 has no DF flag, and routers do not fragment packets.

When testing, reduce size if errors occur and record the largest size that receives a reply. If the target blocks ping or ICMP error reports are filtered, the test may fail even while TCP/UDP applications still work. Cross-check against real application traffic and packet captures.

## 9. Observing ICMP and Oversized Packets with Wireshark or tcpdump

Packet captures help determine whether routers are sending PMTU messages and whether the sender shrinks packet sizes afterward.

On Linux, you can capture ICMP and ICMPv6 as follows:

```bash
sudo tcpdump -nn -i any 'icmp or icmp6'
```

In Wireshark, useful display filters include:

```text
# IPv4: Destination Unreachable, Fragmentation Needed
icmp.type == 3 && icmp.code == 4

# IPv6: Packet Too Big
icmpv6.type == 2

# TCP retransmissions (must be inspected in stream context)
tcp.analysis.retransmission
```

When analyzing, check:

1. The ICMP source address to identify which router or device generated the notification.
2. The original packet quoted inside the ICMP payload to match addresses, protocol, and the affected flow.
3. The MTU reported in ICMPv4 or ICMPv6 Packet Too Big.
4. The size of subsequent packets from the sender: did they decrease to an appropriate size?
5. If no ICMP appears, capture at multiple points if possible and check firewall policies along the path.

Do not conclude ICMP is blocked just because a single capture missed the notification. The packet may not have crossed the capture point, notifications may be rate-limited, or the destination may not reply to Echo Requests. Also keep in mind that some NICs and OSes use offload to coalesce or split segments; a capture directly on the host may display sizes different from the actual frames on the wire.

## 10. Troubleshooting PMTU Issues

When a connection fails only on large data, check in this order:

1. **Verify local MTU.** Check the MTU of the sending interface and virtual interfaces like VPNs. Do not assume every interface is 1500.
2. **Identify the path.** Use route lookups and trace tools to understand which gateway, VPN, or tunnel packets traverse.
3. **Test controlled sizes.** For IPv4, use DF to prevent routers from fragmenting during the test. Compare small and large sizes; for IPv6, check Packet Too Big responses.
4. **Check ICMP.** Verify whether ICMP Fragmentation Needed or ICMPv6 Packet Too Big is sent and reaches the sender. Check ACLs and firewalls in the return direction as well.
5. **Compare with application traffic.** Observe TCP retransmissions, UDP datagrams, and packet sizes in captures. Distinguish PMTU errors from ordinary packet loss or application bugs.
6. **Fix at the right place.** Permit necessary ICMP messages; fix misconfigured tunnel/interface MTUs; consider MSS clamping for TCP when appropriate; update devices or software if PLPMTUD is buggy.

Some common scenarios:

| Scenario | Investigation Direction |
| --- | --- |
| Fails only when VPN is enabled | Check VPN interface MTU and tunnel protocol overhead; check PMTU inside the tunnel. |
| Small ping succeeds, large ping with DF fails | Locate the hop with smaller MTU and verify whether ICMP Fragmentation Needed reaches the source. |
| IPv6 connects, but large data transfers stall | Check ICMPv6 Packet Too Big and ICMPv6 filtering policies along the entire path. |
| TCP works after lowering MSS | A PMTU limit or tunnel overhead may exist; verify with packet capture and fix the root cause on the path. |
| UDP drops large datagrams | Check datagram size, IP fragmentation in IPv4, PMTU, and the application's ability to handle size errors. |

Do not try to resolve issues by blocking more ICMP or arbitrarily lowering MTU on every host. Identify the constrained path and hop, then fix configuration where appropriate.

## 11. Key Points to Remember

- MTU limits IP packet size on a single link; PMTU is the smallest MTU along the path under consideration.
- PMTUD helps the source adjust packet size to PMTU so it avoids relying on fragmentation at routers.
- With IPv4, routers can fragment when DF equals 0; when DF equals 1 and a packet is oversized, ICMPv4 Type 3 Code 4 reports fragmentation needed.
- IPv6 routers do not fragment packets. ICMPv6 Type 2 Code 0 Packet Too Big reports the MTU of the limiting hop.
- If required ICMP messages are blocked, PMTUD can fall into a PMTU black hole: small packets pass while large packets are silently dropped.
- MSS is the TCP data limit within one segment; it differs from MTU and does not directly solve UDP datagram sizing.
- PLPMTUD proactively probes sizes at the packetization layer, reducing dependence on ICMP.
- When diagnosing, combine checks of interface MTU, routes, ICMP/ICMPv6, and packet captures along the path.
