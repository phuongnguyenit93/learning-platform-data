# Bounding Message Size Before Sending

UDP transfers data as individual datagrams. Each time an application calls `sendto()` or `sendmsg()`, it sends one datagram; UDP does not transparently turn a large message into multiple small datagrams the way TCP segments a byte stream. If a datagram is too large, the send operation may fail, or IP must fragment the packet to traverse a link with a smaller MTU.

For reliable UDP transmission, an application needs to enforce a message size limit before sending. This limit must account for the **Path MTU (PMTU)**, the IP header, the UDP header, and the application protocol's own header. Sizing based solely on the local NIC's MTU is insufficient, because the path may include VPNs, tunnels, PPPoE, or links with lower MTUs.

Sending larger datagrams does not necessarily mean higher efficiency. When an IP datagram is fragmented, losing just one fragment prevents the entire datagram from being reassembled and delivered to UDP. Therefore, common practice is to keep datagrams small enough to avoid IP fragmentation, or split large messages into application-layer units with explicit limits and reassembly mechanisms.

In the `NETWORK_PROTOCOL_TCP_UDP` module, this lesson helps you calculate a byte budget before calling send, distinguish UDP's theoretical limits from practical network-path sizes, handle message-too-large errors, and design safe chunking. After this lesson, you will be able to choose message limits based on PMTU, explain IPv4/IPv6 differences during fragmentation, and diagnose sizing errors using packet captures.

## 1. Three Size Limits to Distinguish

When designing UDP messages, there are three distinct limits:

1. **Protocol limit:** the UDP Length field is 16 bits; the maximum size also depends on the IP version and header length.
2. **Network-path limit:** the MTU of each link and the PMTU of the entire path limit the IP packet size that can travel without fragmentation.
3. **Application limit:** the application protocol, buffers, socket libraries, devices, and operational policies may impose smaller limits.

A message can only be sent safely when it satisfies all three. The largest size UDP/IP can represent is not the size that should be used on the Internet.

### UDP Length and Payload Size

The UDP header is 8 bytes long. The Length field includes both the UDP header and the UDP payload:

~~~text
UDP Length = 8 + UDP payload length
~~~

The Length field is 16 bits wide, so its typical maximum value is 65,535 bytes.

- With IPv4 and no IP options, the maximum total IPv4 packet length is 65,535 bytes. Subtracting the 20-byte IPv4 header and 8-byte UDP header gives a theoretical maximum UDP payload of 65,507 bytes.
- With IPv6, no extension headers, and no jumbograms, the typical maximum IPv6 Payload Length is 65,535 bytes. Subtracting the 8-byte UDP header gives a maximum UDP payload of 65,527 bytes.

These are theoretical packet-length limits, not recommendations to send datagrams that large. Datagrams of that size exceed the MTU of most networks and require fragmentation or cannot traverse the current path.

## 2. What Is MTU and How Is the UDP Budget Calculated?

**MTU (Maximum Transmission Unit)** is the maximum network-layer packet size that can be carried over a link without fragmentation at that layer. On standard Ethernet, the IP MTU is typically 1500 bytes. This MTU counts the IP packet, excluding the Ethernet header, FCS, or preamble.

To compute the maximum unfragmented UDP payload on a path, use the model:

~~~text
UDP payload budget = PMTU - IP header - UDP header
~~~

If the application protocol has its own header inside the UDP payload, the remaining business data budget is:

~~~text
Application data budget = PMTU - IP header - UDP header - Application header
~~~

For IPv4 without options, the IPv4 header is typically 20 bytes. The IPv6 base header is 40 bytes. The UDP header is 8 bytes. If IPv4 options, IPv6 extension headers, or encapsulation are present, those additional headers must also be subtracted.

### Example with a 1500-Byte PMTU

Suppose a path has a 1500-byte PMTU and no IP options or IPv6 extension headers:

| Component | IPv4 | IPv6 |
|---|---:|---:|
| PMTU | 1500 | 1500 |
| IP header | 20 | 40 |
| UDP header | 8 | 8 |
| Calculated max UDP payload | 1472 | 1452 |

If the application protocol has a 16-byte header, the remaining business data budget is:

- IPv4: 1500 - 20 - 8 - 16 = 1456 bytes.
- IPv6: 1500 - 40 - 8 - 16 = 1436 bytes.

Here, the UDP payload includes both the 16-byte application header and the business data. When stating "message size" in protocol documentation, specify whether it refers to the entire UDP payload or only the business data portion.

### Example with PPPoE

Some PPPoE connections use an MTU of 1492 bytes. If the actual PMTU is 1492 with no extra headers:

| Component | IPv4 | IPv6 |
|---|---:|---:|
| PMTU | 1492 | 1492 |
| IP header | 20 | 40 |
| UDP header | 8 | 8 |
| Calculated max UDP payload | 1464 | 1444 |

This example shows why you should not assume 1472 bytes is safe for every IPv4 path, or 1452 bytes is safe for every IPv6 path. Use the actual PMTU and account for all encapsulation layers.

## 3. PMTU Differs from Local NIC MTU

The sending host may have an Ethernet interface with MTU 1500, but packets must cross multiple different links to reach the destination. PMTU is the smallest MTU along the path for that packet:

~~~text
Sender           Router/VPN          PPPoE            Receiver
 MTU 1500  ---->  MTU 1500  ------->  MTU 1492  ----> MTU 1500
                       \_____________________/
                            Max PMTU 1492
~~~

The actual path MTU can be smaller due to:

- PPPoE or certain access technologies.
- VPNs, GRE, IP-in-IP, VXLAN, or other tunnels adding encapsulation headers.
- Cellular links or overlay networks.
- Routers/firewalls with lower configured MTUs.
- Asymmetric routing causing outbound and return paths to have different characteristics.

Therefore, taking the local MTU and subtracting headers to set a fixed limit can still produce oversized packets at a downstream hop. Applications should rely on PMTU discovery, conservative limits configured for the deployment environment, or appropriate packetization-layer discovery mechanisms.

## 4. Why Avoid IP Fragmentation?

If an IP packet exceeds a link's MTU, IP may have to fragment it according to the IP version's rules. The receiver must collect all fragments to reassemble the entire IP packet before UDP can process the datagram.

~~~text
Large UDP datagram
       |
       v
    IP packet
       |
       v
  Fragmented into:
  [Fragment 1] [Fragment 2] [Fragment 3]
       |             |             |
       +-------------+-------------+
                     |
             Receiver reassembles
                     |
          +----------+----------+
          |                     |
    All fragments          Missing fragment
          |                     |
          v                     v
  UDP receives datagram   Drops entire packet
~~~

If one fragment is lost, IP cannot deliver a partial datagram to the UDP application. The application loses the entire datagram. Fragments can also be filtered by firewalls, NATs, or middleboxes with incomplete fragment handling.

A fragmented datagram can increase:

- The probability of losing the entire datagram, since all fragments must arrive.
- Reassembly overhead and memory usage at the receiver.
- The likelihood of drops by firewalls or middleboxes.
- Difficulty observing and diagnosing traffic, as the UDP header is usually only in the first fragment.
- Resource exhaustion risks if the system must hold many incomplete fragment sets.

For these reasons, standard design practice avoids relying on IP fragmentation for normal UDP traffic.

## 5. Fragmentation Differences Between IPv4 and IPv6

### IPv4

In IPv4, packets can be fragmented by the sending host or intermediate routers if the DF (Don't Fragment) flag is not set. When DF is set and a packet exceeds the next hop's MTU, the router can drop the packet and send an ICMP Destination Unreachable, Fragmentation Needed message reporting the MTU limit.

Classic IPv4 Path MTU Discovery relies on sending unfragmentable packets and receiving ICMP notifications when packets are too large. If ICMP is blocked, the connection can hit a PMTU black hole: small packets pass, while large packets are dropped without the sender learning to reduce size.

### IPv6

IPv6 routers do not fragment packets on behalf of the sender. If a packet is too large for a link, the router drops the packet and sends ICMPv6 Packet Too Big. The sender can reduce packet size or fragment using a Fragment extension header if permitted by the protocol and policy.

IPv6 requires links to support a minimum MTU of 1280 bytes. That does not mean an application can always use a fixed 1232-byte UDP payload on every path: extension headers, tunnels, and real configurations can still affect it. The value 1232 is often used as a conservative budget for minimal DNS/UDP over IPv6 (1280 - 40-byte IPv6 base header - 8-byte UDP), but it does not replace PMTU discovery for all applications.

| Characteristic | IPv4 | IPv6 |
|---|---|---|
| Intermediate router fragmentation | Possible, if DF does not forbid it | No; the sender handles fragmentation |
| Packet-too-large signal | ICMP Fragmentation Needed | ICMPv6 Packet Too Big |
| PMTU mechanisms | Classic PMTUD and PLPMTUD | PMTUD and PLPMTUD |
| Risk when ICMP is filtered | PMTU black hole | PMTU black hole |

## 6. PMTUD and PLPMTUD

**Path MTU Discovery (PMTUD)** finds the maximum packet size that can traverse a network path without fragmentation. The sender uses interface MTU information and network feedback to adjust packet size.

Important ICMP messages:

- IPv4: Destination Unreachable, code Fragmentation Needed.
- IPv6: ICMPv6 Packet Too Big, carrying the constraining hop's MTU.

If firewalls block these notifications, the sender may continue sending oversized packets without knowing it needs to reduce size. This is one cause of a PMTU black hole.

**Packetization-Layer Path MTU Discovery (PLPMTUD)** probes size at the packetization/transport layer using probes and appropriate responses, reducing reliance on receiving ICMP from the network. Implementation depends on the protocol and application; merely sending UDP does not automatically provide PLPMTUD.

When building a UDP application, you can:

1. Use a library or protocol that already supports PMTU/PLPMTUD.
2. Query the socket or route MTU when provided by the platform and handle changes.
3. Use a conservative limit verified for a fixed environment.
4. Design packetization-layer probes if a custom protocol genuinely requires dynamic adjustment.
5. Always enforce a maximum limit and handle message-too-large errors explicitly.

Do not assume PMTU remains constant for the lifetime of a connection. Routes can change, VPNs can connect/disconnect, or a peer can move to another network.

## 7. Enforcing an Application Limit Before Calling `sendto()`

An application should define a constant or configuration setting representing the protocol's **maximum UDP payload**, calculated from PMTU and all headers. Before sending, check the serialized size:

~~~text
if (serialized_message_length > max_udp_payload):
    reject, split, or use another transport
else:
    send one UDP datagram
~~~

The check must run on the post-serialization size, because data can grow due to:

- Application headers or envelopes.
- Encryption, nonces, authentication tags, or padding.
- Compression, which can increase size in some cases with small inputs.
- Metadata, extensions, or version fields.
- Encapsulation from higher-level protocols.

If using TLS/DTLS or another protocol with overhead, budget based on the final on-the-wire packet size, not just the pre-encryption payload size.

### C Example: Checking Before Sending

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stddef.h>
#include <stdio.h>

int send_udp_message(int fd,
                     const void *message,
                     size_t message_len,
                     size_t max_udp_payload,
                     const struct sockaddr *peer,
                     socklen_t peer_len) {
    if (message_len > max_udp_payload) {
        fprintf(stderr, "UDP message too large: %zu > %zu\n",
                message_len, max_udp_payload);
        return -2;
    }

    ssize_t sent = sendto(fd, message, message_len, 0,
                          peer, peer_len);
    if (sent < 0) {
        if (errno == EMSGSIZE) {
            /* Packet cannot be sent at the current size. */
            return -3;
        }
        perror("sendto");
        return -1;
    }

    if ((size_t)sent != message_len) {
        /* For a datagram socket, treat this abnormal result as an error. */
        fprintf(stderr, "Unexpected partial UDP send\n");
        return -4;
    }
    return 0;
}
~~~

This is a condensed POSIX example. `max_udp_payload` must be derived from PMTU/configured limits and actual overhead, not an arbitrary number. A successful `sendto()` only indicates that the OS accepted the datagram for sending; it does not prove the datagram reached the peer.

On Windows Winsock, message-too-large errors are typically reported via `WSAEMSGSIZE`. Check the platform-specific error code and log the datagram size, destination address, protocol family, and relevant interface/route.

## 8. How to Choose a Safe Size

A practical strategy:

1. Determine the minimum PMTU the application must support or how to discover PMTU dynamically.
2. Subtract the IP header, UDP header, and any extension/encapsulation headers.
3. Subtract the application header, nonce, tag, padding, and metadata.
4. Set a maximum payload limit with reasonable headroom.
5. Check the size after serialization before calling send.
6. If a message exceeds the limit, reject it or split it into application chunks.
7. Monitor `EMSGSIZE`/`WSAEMSGSIZE` errors and signs of PMTU black holes.

Do not confuse **maximum UDP payload** with **maximum application data**. If the UDP payload limit is 1200 bytes and the application header takes 24 bytes, the maximum business data portion is only 1176 bytes.

### Budget Example with Application Overhead

Suppose a protocol runs over IPv6 with a 1280-byte PMTU. The IPv6 base header is 40 bytes, the UDP header is 8 bytes, the application header is 24 bytes, and the authentication tag is 16 bytes:

~~~text
PMTU                         1280
- IPv6 base header             40
- UDP header                    8
- Application header           24
- Authentication tag           16
---------------------------------
Application data budget      1192 bytes
~~~

If IPv6 extension headers or tunnel overhead are present, subtract them as well. If actual PMTU is larger, the application may raise the size after measuring and verifying, while still keeping an upper bound.

## 9. When Should Messages Be Split at the Application Layer?

If a business message exceeds the single-UDP-datagram budget, it can be split into multiple smaller datagrams. Each chunk needs enough metadata for the receiver to reassemble and detect missing or duplicate parts:

| Field | Role |
|---|---|
| Message ID | Identifies the original message |
| Fragment index or byte offset | Determines chunk position |
| Total fragments or total length | Indicates when all parts have arrived |
| Payload length | Validates chunk size |
| Version/flags | Extends the protocol and indicates data type |
| Integrity/authentication | Detects modified or spoofed data |

~~~text
5 KB Message
       |
       v
Split into chunks below the UDP payload limit
       |
       +---- Datagram 1: ID=42, part=0
       |
       +---- Datagram 2: ID=42, part=1
       |
       +---- Datagram 3: ID=42, part=2
       |
       v
Receiver stores chunks by ID and offset
       |
       +-- all parts arrived --> reassemble and validate
       |
       +-- missing part --> wait until timeout or apply recovery
~~~

Never chunk messages without resource limits. A safe receiver needs:

- A limit on total message size after reassembly.
- A limit on incomplete messages per peer and globally.
- A limit on fragment count and per-fragment size.
- A timeout to release messages that never finish arriving.
- Detection of duplicates, overlaps, and inconsistent fragments.
- Peer authentication before allocating large memory if possible.
- Clear policies for lost chunks, retransmission, and deadlines.

If the requirement is transferring files or data that must arrive completely and in order, consider TCP or QUIC streams instead of building a custom fragmentation, ACK, and retransmission protocol.

## 10. Sending a Large Message via Multiple Datagrams Is Not Equivalent to TCP

Splitting a message at the application layer only produces multiple independent datagrams. UDP does not automatically guarantee they arrive completely or in order:

- Datagram 2 may arrive before datagram 1.
- Datagram 1 may be lost while the others arrive.
- A datagram may be duplicated.
- The receiver may restart mid-reassembly.
- Timeouts or full queues may drop reassembly state.

If the application requires reliability, it must define ACKs, retransmission, timeouts, duplicate suppression, and congestion control. If reliability is not required, it can drop incomplete messages after a deadline and move on to newer data.

Retransmitting every chunk can also increase load during network congestion. You need retry limits, backoff, pacing, and appropriate rate adjustment mechanisms.

## 11. Detecting Message-Too-Large Errors

When a datagram exceeds the limit permitted by the OS or network path, sending may fail:

- On POSIX, the syscall can fail with `errno = EMSGSIZE`.
- On Windows Winsock, you may get `SOCKET_ERROR` and `WSAGetLastError() == WSAEMSGSIZE`.
- With PMTUD, ICMP notifications can arrive after the initial send succeeded at the local API. Some platforms place asynchronous errors in a socket error queue or report them on the next operation.
- If ICMP is blocked, the application may only see large packets get no reply, mimicking packet loss or timeouts.

Distinguishing local errors from path errors:

| Symptom | Likelihood |
|---|---|
| `sendto()` immediately returns `EMSGSIZE` | Size exceeds the limit known to the stack at send time or cannot be fragmented per config |
| Small sends succeed, large sends get no reply | PMTU may be lower than expected, fragments are filtered/lost, or peer is not handling them |
| ICMP Fragmentation Needed / Packet Too Big observed | Explicit feedback that the packet exceeded MTU |
| Only certain routes or VPNs fail | PMTU or overhead differs by path |
| Stabilizes after reducing payload | Suggests an MTU/PMTU or application limit |

Do not blindly shrink the size indefinitely after every timeout. Timeouts can result from a busy server, firewalls, or application bugs. Rely on PMTU signals, controlled testing, and clear logging of root causes.

## 12. Measuring PMTU and Checking with Tools

### Linux

`tracepath` can help observe PMTU along a path if network devices return sufficient information:

~~~bash
tracepath -n 198.51.100.20
~~~

You can use `ping` with PMTU options to probe ICMP packet sizes. IPv4 example on `iputils`:

~~~bash
# -M do forbids fragmentation; -s is ICMP payload size
ping -M do -s 1472 198.51.100.20
~~~

In a typical IPv4 example, 1472 bytes of ICMP payload plus an 8-byte ICMP header and 20-byte IPv4 header form a 1500-byte packet. This is an ICMP probe, not a direct measurement of maximum UDP payload; you must account for headers and overhead of your actual protocol.

Options and IPv6 support vary by tool version. Check the `ping` help on your target system and inspect ICMPv6 Packet Too Big in captures.

### Windows

For IPv4, you can test unfragmented packets with:

~~~powershell
ping -f -l 1472 198.51.100.20
~~~

`-f` sets Don't Fragment and `-l` sets the number of ICMP data bytes. As on Linux, this is an ICMP probe; do not directly use the `-l` value as the UDP payload budget. Add ICMP/IP headers to determine the packet size, then subtract UDP and application headers when computing the UDP budget.

### Wireshark

Useful display filters:

~~~text
# UDP datagrams larger than 1200 bytes by UDP Length
udp.length > 1200

# IPv4 fragments
ip.flags.mf == 1 || ip.frag_offset > 0

# IPv6 fragment header
ipv6.fraghdr

# ICMPv4 Destination Unreachable
icmp.type == 3

# ICMPv6 Packet Too Big
icmpv6.type == 2

# A specific UDP stream
udp.stream eq N
~~~

When reading UDP Length, remember that value includes the 8-byte UDP header. When reading IP Total Length or IPv6 Payload Length, account for IP headers and extension headers for that IP version.

## 13. Diagnostic Example: Small UDP Arrives, Large UDP Disappears

An application sends 100-byte heartbeats and 3000-byte telemetry batches to the same server. Heartbeats always get replies; batches regularly time out.

Investigation workflow:

1. Capture packets at the sender and confirm the 3000-byte datagram actually leaves the host.
2. Capture packets at the receiver to see whether the datagram arrives intact.
3. Check for IP fragmentation; the batch may have been split into multiple fragments.
4. Look for ICMP Fragmentation Needed or ICMPv6 Packet Too Big.
5. Check whether firewalls/NATs filter fragments or ICMP.
6. Determine the actual PMTU on the route, including VPNs/tunnels.
7. Try reducing the datagram size according to the calculated PMTU budget.
8. If the message remains large, split it into bounded application chunks with a reassembly timeout.

If the sender capture shows the first fragment yet the receiver does not have all fragments, UDP will not receive a complete datagram. If the receiver sees the complete datagram yet the application does not process it, investigate socket buffers, truncation, or the parser; that is a separate issue from PMTU.

## 14. Common Misconceptions

- **The maximum UDP payload from the Length field is not the size you should send.** PMTU usually imposes a much smaller limit.
- **Local MTU is not PMTU.** The path may include hops, tunnels, or encapsulation with lower MTUs.
- **MTU measures the IP packet, not the Ethernet header.** Know which layer you are measuring.
- **IP fragmentation does not split a datagram into multiple UDP messages.** IP reassembles the full packet before delivering it to UDP.
- **Losing one fragment can lose the entire datagram.** UDP does not receive the remaining parts.
- **IPv4 and IPv6 handle fragmentation differently.** IPv6 routers do not fragment packets on behalf of the sender.
- **Success at the local send API does not prove the peer received it.** UDP has no default ACK.
- **Lowering size to a common number does not guarantee it fits every path.** Account for PMTU, overhead, and environment limits.
- **Application chunking does not provide reliability on its own.** You need sequences, IDs, timeouts, and recovery if required.
- **`SO_RCVBUF` does not dictate what datagram size can be sent over the network.** It is part of the local socket's receive queue.

## Self-Check

1. PMTU is 1500 bytes, IPv4 header is 20 bytes, and UDP header is 8 bytes. What is the calculated maximum unfragmented UDP payload?
2. If the UDP payload contains a 24-byte application header and a 16-byte authentication tag, what is the remaining business data budget in the example above?
3. Why can a fragmented UDP datagram be lost completely even if only one fragment is dropped?
4. What is the main difference between IPv4 routers and IPv6 routers when a packet exceeds MTU?
5. Does a successful `sendto()` prove the datagram reached the receiving application?
6. A large application message is split across four UDP datagrams. What information is needed for the receiver to reassemble safely?
7. Why does `ping -M do -s 1472` not mean the safe UDP payload is always 1472 bytes?

**Answer hints:** (1) 1500 - 20 - 8 = 1472 bytes. (2) 1472 - 24 - 16 = 1432 bytes. (3) IP must reassemble all fragments before delivering the datagram to UDP; missing one fragment leaves the packet incomplete. (4) IPv4 routers can fragment if DF is not set; IPv6 routers do not fragment on behalf of the sender and return ICMPv6 Packet Too Big. (5) No; it only indicates the local stack accepted the send operation, and UDP has no built-in ACK. (6) Message ID, index/offset, total count or length, size bounds, timeout, duplicate checks, and integrity/authentication. (7) 1472 is the ICMP payload in a typical IPv4 probe; you must add ICMP/IP headers and recalculate for the UDP header, application header, and actual PMTU.
