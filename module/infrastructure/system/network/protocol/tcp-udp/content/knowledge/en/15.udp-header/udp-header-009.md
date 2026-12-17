# Practical Payload Limits Based on Path MTU

UDP preserves datagram boundaries: each send creates one datagram and the receiver reads each individual datagram. However, the datagram must be encapsulated inside an IP packet, and that IP packet must fit within the MTU of every hop along the transmission path. Consequently, the amount of application data you can safely send over UDP is usually much smaller than the theoretical limit of the Length field in the UDP header.

To choose an appropriate payload size, you need to know the **Path MTU (PMTU)**, subtract the IP header and UDP header, and account for any extension headers or tunnel overhead if they are not already reflected in the PMTU. If a datagram exceeds the MTU, IP may fragment it or the packet may be dropped. Losing a single fragment typically means the entire UDP datagram cannot be reassembled.

This lesson belongs to module **NETWORK_PROTOCOL_TCP_UDP**, focusing on UDP datagrams, headers, MTU, reliability, and diagnostics with network tools. It helps you calculate practical payload limits, understand IPv4/IPv6 differences, and avoid relying on a single default MTU figure for every path.

## Objectives

After this lesson, you will be able to:

- Distinguish a single link's MTU from the end-to-end path's PMTU.
- Calculate maximum UDP payload size from PMTU and headers.
- Explain practical limit differences between IPv4 and IPv6.
- Describe the consequences of IP fragmentation for UDP datagrams.
- Explain PMTUD, ICMP Packet Too Big, and the PMTU black hole phenomenon.
- Recognize overhead from VPNs, tunnels, VLANs, and extension headers.
- Test limits using `ping`, `tracepath`, `tcpdump`, and Wireshark.
- Design MTU-appropriate UDP messages and handle oversized-send errors.

## 1. MTU, PMTU, and UDP Payload Size

**MTU (Maximum Transmission Unit)** is the maximum network-layer packet size a link can carry in a single transmission. On standard Ethernet, the common IP MTU is 1500 bytes. This figure excludes the Ethernet header and FCS.

**PMTU (Path MTU)** is the smallest MTU along the path a packet must traverse from source to destination, in a specific direction. A packet that fits the sending NIC's MTU may still be too large for an intermediate link or tunnel.

The basic UDP header is 8 bytes long. To calculate the maximum application data size in a single unfragmented UDP datagram, use the formula:

\[
\text{Max UDP payload} =
\text{PMTU} - \text{IP header} - 8
\]

This formula assumes PMTU is expressed as IP packet size and has not yet subtracted additional IP headers. If IPv4 options, IPv6 extension headers, or encapsulation not yet factored into PMTU are present, subtract those amounts as well.

~~~text
An IP packet carrying a UDP datagram
+-----------------------------------------------+
| IP header | UDP header (8 byte) | UDP payload |
+-----------------------------------------------+
<---------------- PMTU ------------------------->
~~~

Key point: PMTU is the limit for the entire IP packet, not the UDP payload alone.

## 2. Payload Calculation Examples on 1500 Ethernet MTU

Suppose a path has a PMTU of 1500 bytes, with no IP options, IPv6 extension headers, or extra tunnel overhead.

### IPv4

A basic IPv4 header is 20 bytes long:

\[
1500 - 20 - 8 = 1472 \text{ bytes}
\]

Therefore, the maximum UDP payload under this calculation is **1472 bytes**.

### IPv6

A basic IPv6 header is 40 bytes long:

\[
1500 - 40 - 8 = 1452 \text{ bytes}
\]

The maximum UDP payload under this calculation is **1452 bytes**.

| Case | PMTU | IP header | UDP header | Max UDP payload |
|---|---:|---:|---:|---:|
| Basic IPv4 | 1500 | 20 | 8 | 1472 |
| Basic IPv6 | 1500 | 40 | 8 | 1452 |
| IPv4 over PMTU 1492 | 1492 | 20 | 8 | 1464 |
| IPv6 over PMTU 1492 | 1492 | 40 | 8 | 1444 |
| IPv6 with PMTU 1280 | 1280 | 40 | 8 | 1232 |

These are calculated limits for basic headers. If packets contain additional headers, payload must be smaller. Actual PMTU can also be lower than 1500 due to tunnels, overlay networks, or specific links.

### IPv6 Minimum MTU and the 1232-Byte Figure

IPv6 requires every link to support a minimum MTU of 1280 bytes. With a 40-byte basic IPv6 header and an 8-byte UDP header:

\[
1280 - 40 - 8 = 1232 \text{ bytes}
\]

Hence, 1232 bytes is often used as a conservative UDP payload baseline in some protocols over IPv6. However, this is not a guarantee that every path has a PMTU of 1280 or that a 1232-byte datagram is always safe when extension headers or other encapsulations are involved.

## 3. UDP Length and Theoretical Limits

The UDP header has a 16-bit **Length** field. This field indicates the total length of the UDP header and UDP data, in bytes.

For ordinary UDP:

- The UDP header occupies 8 bytes.
- The maximum Length value of the 16-bit field is 65,535 bytes.
- Therefore, the maximum UDP data length based on this field alone is 65,527 bytes.

IP limits can be even lower:

- For IPv4 without options, the max IP Total Length is 65,535 bytes. Subtracting the 20-byte IPv4 header and 8-byte UDP header yields a max UDP payload of 65,507 bytes.
- For an ordinary IPv6 packet, the 16-bit Payload Length covers extension headers and upper-layer data. Without extension headers, the UDP payload limit for an ordinary IPv6 packet is 65,527 bytes.

IPv6 has a **Jumbo Payload** mechanism for jumbograms exceeding 65,535 bytes when conditions are met and the Hop-by-Hop Jumbo Payload option is used. In this special case, UDP Length is set to 0 per jumbogram rules. This is not a common way to transport UDP over the Internet and does not eliminate individual link PMTU constraints.

Those 65 KB figures are theoretical packet-format limits, not sizes you should use for a UDP datagram on an ordinary network path. A datagram can be completely valid according to its Length field while still exceeding the PMTU by dozens of times.

## 4. Why Should IP Fragmentation Be Avoided for UDP?

If an IP packet exceeds the next link's MTU, handling depends on the IP version and fragmentation flags/policies.

### IPv4 Fragmentation

In IPv4, routers can fragment a packet if it exceeds the outgoing link's MTU and the DF (Don't Fragment) bit is not set. If DF is set, the router does not fragment; instead it can drop the packet and send ICMP Destination Unreachable, Fragmentation Needed.

Fragments are tracked via Identification, Fragment Offset, and the More Fragments flag. The receiver must receive all fragments and reassemble the IP packet before UDP can process the datagram.

If a single fragment is lost, the entire IP packet cannot be reassembled and the UDP datagram is lost. UDP does not automatically retransmit fragments or datagrams.

### IPv6 Fragmentation

IPv6 routers do not fragment packets in transit. If a packet is too large, the router drops it and sends ICMPv6 Packet Too Big so the source can reduce size. If IPv6 fragmentation is necessary, the source itself can generate a Fragment extension header.

This mechanism encourages the source to learn the PMTU and send appropriately sized packets. Relying on source-side IPv6 fragmentation still incurs overhead and the risk of losing the entire datagram if one fragment is lost.

### Risks When a Datagram Is Fragmented

- Losing one fragment loses the entire datagram after the reassembly timeout expires.
- Firewalls, NATs, or inspection devices may handle fragments differently from unfragmented packets.
- Some devices only see UDP ports in the first fragment; subsequent fragments lack the UDP header.
- Reassembly consumes memory and state at the receiver.
- More fragments increase the probability of losing the entire datagram.

If a datagram is split into \(n\) fragments and the independent loss probability of each fragment is \(p\), the probability that a datagram requiring reassembly loses at least one fragment is:

\[
P(\text{datagram lost}) = 1 - (1-p)^n
\]

For example, if each fragment has a 1% loss probability and the datagram is split into 4 fragments:

\[
1 - 0.99^4 \approx 3.94\%
\]

This is a simple probability model assuming independent losses. In real networks, packet loss can be burst-correlated.

## 5. PMTUD: Path MTU Discovery

**Path MTU Discovery (PMTUD)** is the mechanism allowing a sender to discover the maximum packet size that can traverse a path without fragmentation.

### PMTUD with IPv4

A sender can send IPv4 packets with the DF bit set. If a packet is too large for a link along the path, the router does not fragment it, drops the packet, and sends ICMP Destination Unreachable, Code 4 (Fragmentation Needed), including the next-hop MTU if available.

The sender uses that information to reduce packet size and retry.

### PMTUD with IPv6

In IPv6, routers do not fragment. When a packet is too large, the router sends ICMPv6 Packet Too Big (Type 2). The sender reduces packet size to fit the new PMTU.

### Why Is ICMP Important?

PMTUD relies on ICMP notifications so the source learns that packets are too large. If a firewall or network device blocks the necessary ICMP messages, the sender may never receive PMTU feedback.

A typical symptom:

1. Small UDP datagrams pass through normally.
2. Larger datagrams get dropped at an intermediate hop.
3. The sender never receives ICMP reporting packet-too-big.
4. The application keeps sending datagrams of the same size and gets no response.
5. The application appears to hang or lose data above a certain size threshold.

This is commonly called a **PMTU black hole**. Do not block all ICMP to "improve security"; permit the necessary ICMP messages according to network policy and verify the exact ICMP types.

## 6. PLPMTUD: Probing PMTU at the Packetization Layer

**Packetization Layer Path MTU Discovery (PLPMTUD)** adds packet-size probing at the packetization layer without relying solely on ICMP. The mechanism is described in RFC 8899.

General idea:

1. Start with a known safe packet size.
2. Send probes of larger sizes.
3. Use protocol-layer responses or appropriate acknowledgment signals to determine whether probes get through.
4. If a probe succeeds, increase the usable packet size.
5. If a probe fails per protocol criteria, fall back to a safe size and continue controlled probing.

UDP itself has no ACK or retransmission, so a UDP application wanting to implement PLPMTUD must have application-layer probe acknowledgment or use an upper protocol with an appropriate mechanism. You cannot infer a datagram arrived merely because the local send call returned success.

Protocols like QUIC running over UDP can implement packet-size probing and acknowledgments at the protocol layer. That does not make UDP itself reliable; reliability and acknowledgment belong to the upper protocol's logic.

## 7. Tunnels and Encapsulation Reduce Usable MTU

A packet can fit the physical network's MTU yet exceed the limit once wrapped in extra headers. Technologies that commonly reduce usable MTU include:

- IPsec VPNs.
- GRE.
- VXLAN or overlay networks.
- PPPoE.
- Various provider or mobile-network encapsulations.

When a tunnel encapsulates an IP packet inside an outer packet, the outer packet needs extra headers. If the outer path's MTU stays unchanged, less space remains for the inner packet.

Illustrative example: if the outer MTU is 1500 bytes and total encapsulation overhead is 50 bytes, the maximum MTU available for the inner packet is approximately:

\[
1500 - 50 = 1450 \text{ bytes}
\]

If the inner packet is IPv4 with a 20-byte header and an 8-byte UDP header, the maximum UDP payload in this example is:

\[
1450 - 20 - 8 = 1422 \text{ bytes}
\]

Actual overhead depends on the tunnel protocol, encryption mode, NAT traversal, outer headers, and padding. Do not treat 50 bytes as a universal constant for every VPN.

### Avoid Subtracting Overhead Twice

Know whether the MTU being measured is the outer packet's MTU or the inner packet's PMTU:

- If you already have the **inner PMTU** computed after subtracting tunnel overhead, subtract only the inner IP header and UDP header.
- If you only know the outer path's MTU, you must subtract tunnel overhead to estimate the MTU available for the inner packet.

Subtracting overhead twice makes payloads unnecessarily small; subtracting it zero times can create oversized packets.

## 8. Factors That Shrink Maximum Payload

Beyond the basic IP header and 8-byte UDP header, there may also be:

| Factor | Impact |
|---|---|
| IPv4 options | Makes the IPv4 header longer than 20 bytes |
| IPv6 extension headers | Consumes additional space inside the IPv6 payload |
| IPsec or tunnel headers | Reduces MTU available for the inner packet |
| Small PMTU at a hop | Limits the entire packet along the path |
| Overlay protocols | Adds outer headers or encapsulation |
| Endpoint policies | May cap datagrams below PMTU |
| Socket/OS limits | May reject oversized send requests |

VLAN tags normally make Ethernet frames longer, though on equipment supporting full VLAN MTU you do not necessarily subtract 4 bytes from the configured IP MTU. Check how your hardware and provider define MTU rather than automatically subtracting Layer 2 overhead from IP MTU figures.

## 9. Choosing a Safe Payload for UDP Applications

If an application must send large messages, determine maximum payload from actual PMTU and leave a safety margin when paths can change.

A practical workflow:

1. Identify destination address, IP version, and path.
2. Determine PMTU in the exact sending direction.
3. Account for IP header, extension headers, and UDP header.
4. Account for tunnel overhead if PMTU does not already include it.
5. Choose a payload less than or equal to the calculated limit; consider headroom if paths are unstable.
6. Test sending under load and check for fragmentation, ICMP Packet Too Big, or send errors.
7. Monitor changes when endpoints switch networks, toggle VPNs, or get rerouted.

There is no single maximum payload suitable for every UDP service. Client and server may traverse different network paths, and PMTU can be asymmetric by direction.

### Do Not Confuse Socket Buffers with MTU

`SO_SNDBUF` and `SO_RCVBUF` tune socket buffers on the local host. They do not increase MTU or PMTU. Increasing the send buffer does not enable a larger UDP datagram to cross a low-MTU link.

A successful `sendto()` call usually only indicates the data was accepted locally per the API. It does not prove the datagram reached the destination or avoided fragmentation/dropping in transit.

## 10. Oversized Sends and the EMSGSIZE Error

When an application sends a UDP datagram larger than the size permitted by the OS or path under current policy, the send call may fail with an error such as `EMSGSIZE` on POSIX systems. On Windows, Winsock has a corresponding error such as `WSAEMSGSIZE` in applicable situations.

General C example:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>

ssize_t n = sendto(fd, payload, payload_len, 0,
                   (struct sockaddr *)&peer, peer_len);

if (n < 0) {
    if (errno == EMSGSIZE) {
        fprintf(stderr, "UDP datagram exceeds permitted size\n");
    } else {
        perror("sendto");
    }
}
~~~

How the OS reports errors depends on PMTUD configuration, socket options, and platform. Some path-related errors may be reported asynchronously after the initial send call. Applications need to check error queues or suitable diagnostic APIs if they need to catch subsequent network errors.

If a datagram gets fragmented yet succeeds locally, that still does not guarantee the receiver receives all fragments. You must observe packet captures or application-layer responses to verify.

## 11. When Messages Exceed Safe UDP Payload Size

If an application message exceeds the safe payload limit, there are two main approaches:

### Design Smaller Messages

Split business data into independent messages that can be processed individually. Each datagram stays within the chosen payload limit. This is usually the simplest approach if the application does not need to reassemble one large message.

### Application-Layer Fragmentation

If a large message must be split across multiple UDP datagrams, the application must manage reassembly itself. Each piece should carry enough metadata for the receiver to know:

- Message or datagram-group identifier.
- Fragment sequence number.
- Total fragment count, or offset and total length.
- Data version/type and appropriate integrity checking.
- Fragment retention timeout to avoid holding memory indefinitely.

The application must also decide how to handle duplicates, missing fragments, out-of-order fragments, expired messages, and memory limits. If delivery guarantees are needed, add ACKs, retries, deduplication, and congestion control at the application layer, or use a suitable protocol.

Application-layer fragmentation does not automatically make UDP reliable. It only moves responsibility for splitting/reassembling messages up to the application layer. The design must cap pending fragment counts and total buffered memory to prevent memory-exhaustion abuse.

### Why Not Just Send Huge Datagrams?

A huge datagram easily triggers IP fragmentation. If any fragment is lost, the whole datagram is lost. If the application splits into smaller datagrams, each datagram can be handled independently, though the application must manage reassembly and missing-piece handling itself.

For large transfers needing reliability, flow control, and congestion control, consider TCP or an application-layer protocol that already solves these problems.

## 12. Measuring and Diagnosing PMTU

### Linux: tracepath and ping

The `tracepath` command can help discover PMTU along a path if devices respond properly:

~~~bash
tracepath 203.0.113.10
~~~

The address above belongs to a documentation range; replace with an authorized test destination.

For IPv4, `ping` on Linux has an option requiring no fragmentation:

~~~bash
ping -M do -s 1472 203.0.113.10
~~~

In a basic IPv4 example, a 1472-byte ICMP payload plus a 20-byte IPv4 header and 8-byte ICMP header yields a 1500-byte IP packet. This is an ICMP test, not sending a UDP datagram. To test UDP, use a controlled UDP testing tool or application and inspect packet captures.

### Windows

You can test IPv4 with the Don't Fragment flag:

~~~powershell
ping -f -l 1472 203.0.113.10
~~~

The `-l` size is ICMP data, not UDP payload. Account for the ICMP header and IP header when deriving the IP packet size.

### Wireshark

Useful display filters:

- `udp` — UDP traffic.
- `udp.length` — inspect total UDP header and payload length.
- `ip.flags.mf == 1` — IPv4 fragments with more fragments following.
- `ip.frag_offset > 0` — non-initial IPv4 fragments.
- `icmp.type == 3 && icmp.code == 4` — IPv4 Fragmentation Needed.
- `icmpv6.type == 2` — IPv6 Packet Too Big.
- `ipv6.fragment` — packets with an IPv6 Fragment header if your Wireshark version supports this field.

Field names may vary by version. Expand Packet Details to view IPv4/IPv6, UDP, and ICMP fields and create filters from the selected field.

### tcpdump

Capture UDP and related ICMP traffic:

~~~bash
sudo tcpdump -ni eth0 -s 0 -vv 'udp or icmp or icmp6'
~~~

Observe packet sizes, fragments, ICMP packet-too-big messages, and application send timestamps. Capturing on only one side is insufficient to prove datagrams reached the destination; if possible, capture at both sender and receiver.

## 13. Diagnostic Example: Small UDP Works, Large UDP Drops

An application sends telemetry over UDP. 500-byte datagrams reach the server normally, yet 1,400-byte datagrams are never processed.

Hypotheses to test:

- Path PMTU is smaller than expected.
- Large datagrams are fragmented and one fragment is dropped.
- ICMP Fragmentation Needed or Packet Too Big is blocked, preventing the sender from learning PMTU.
- A VPN or overlay reduces usable MTU.
- A firewall permits only the first fragment or handles fragments inconsistently.
- The receiving application has a small buffer limit and truncates datagrams.

How to investigate:

1. Capture at the sender to see IP packet size and whether fragmentation occurs.
2. Capture at the receiver to determine whether packets/fragments arrive completely.
3. Check for ICMP packet-too-big messages on the return path.
4. Determine interface MTU, tunnel MTU, and PMTU in the exact direction.
5. Resend with decreasing payload sizes in a test environment.
6. Inspect the receive buffer and how the application detects truncation.
7. Choose a safe payload or implement packetization-layer PMTU probing.

If small datagrams work while large datagrams fail at a fairly consistent threshold, MTU/PMTU is a hypothesis worth checking. Still, capture traffic and inspect sockets before concluding.

## 14. Common Misconceptions

- **"MTU 1500 means UDP payload can be 1500 bytes."** False. You must subtract the IP header and UDP header; for basic IPv4 that is 1472 bytes, and for basic IPv6 1452 bytes.
- **"PMTU equals the NIC's MTU."** False. PMTU is the smallest limit along the path, which can be lower than the source interface's MTU.
- **"Large UDP datagrams are always split at the UDP layer."** False. UDP has no built-in protocol-layer segmentation/reassembly; IP may fragment packets, or packets may be dropped.
- **"IPv6 routers will fragment oversized packets."** False. IPv6 routers do not fragment; the source must handle sizing based on Packet Too Big / PMTU.
- **"Losing one fragment only loses part of the payload."** False. Without reassembling the full IP packet, the entire UDP datagram is not delivered to UDP.
- **"Blocking ICMP does not affect UDP."** False. ICMP Packet Too Big / Fragmentation Needed may be needed for PMTUD; blocking them can create a PMTU black hole.
- **"A larger SO_SNDBUF allows datagrams larger than MTU."** False. Socket buffers and MTU are separate limits.
- **"sendto() succeeding means the datagram reached the destination."** False. It usually only indicates the local kernel accepted the data.
- **"1232 bytes is always the IPv6 UDP payload limit."** Not in every case. That figure comes from the 1280-byte IPv6 minimum MTU with basic headers; extension headers and tunnel overhead can make the limit lower.

## 15. Self-Check

**Question 1:** With PMTU 1500 bytes, a 20-byte IPv4 header, and an 8-byte UDP header, what is the maximum unfragmented UDP payload?

**Answer:** \(1500 - 20 - 8 = 1472\) bytes.

**Question 2:** With the same 1500-byte PMTU but a 40-byte basic IPv6 header, what is the maximum UDP payload?

**Answer:** \(1500 - 40 - 8 = 1452\) bytes.

**Question 3:** Why does a fragmented UDP datagram carry a higher risk of losing all data?

**Answer:** The receiver must receive all fragments to reassemble the IP packet. Losing just one fragment or hitting the reassembly timeout prevents the entire datagram from being delivered to UDP.

**Question 4:** When can a PMTU black hole occur?

**Answer:** Large packets are dropped for exceeding MTU, yet ICMP Fragmentation Needed or Packet Too Big notifications fail to reach the sender, causing the sender to keep sending oversized packets.

**Question 5:** Why must tunnel overhead be accounted for?

**Answer:** Encapsulation adds outer headers, shrinking the MTU remaining for the inner IP packet. Without accounting for it, UDP datagrams can exceed the outer path's MTU.

**Question 6:** What should an application do if it needs to send messages larger than the safe UDP payload?

**Answer:** Split messages at the application layer into appropriately sized datagrams and design metadata, timeouts, reassembly, duplicate/loss handling, and memory caps; or use TCP/a suitable reliable protocol if large data transfers are needed.

## Key Takeaways

The UDP header is only 8 bytes long, yet practical payload size is constrained by PMTU and IP/encapsulation headers. At PMTU 1500, the max payload is typically 1472 bytes for basic IPv4 and 1452 bytes for basic IPv6. IPv4 may fragment when allowed; IPv6 routers do not fragment. Losing one fragment loses the entire datagram after reassembly. PMTUD relies on essential ICMP messages, while PLPMTUD can probe sizes at the packetization layer. Measure PMTU along the exact path and direction, factor in tunnel overhead, keep datagrams sufficiently small, and never treat a successful `sendto` as proof of delivery.
