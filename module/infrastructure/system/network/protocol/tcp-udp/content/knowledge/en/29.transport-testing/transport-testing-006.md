# Testing UDP Packets Near MTU and Buffer-Exceeding Datagrams

UDP sends each transmission as an independent datagram. A datagram can be fragmented at the IP layer if the packet exceeds the MTU of any hop, and it can be dropped if the receiver lacks space in the socket receive queue. Another situation occurs when the application supplies a receive buffer smaller than the datagram size: the operating system may truncate the data beyond the buffer and discard the remainder. These three phenomena manifest differently and must be tested separately.

**MTU (Maximum Transmission Unit)** limits the network-layer packet size that can traverse a link. **Path MTU (PMTU)** is the smallest MTU along the path from sender to receiver. The **socket receive buffer** is kernel memory used to queue datagrams waiting for the application to read. The **application receive buffer** is the memory buffer the application passes to a receive call. Failing to distinguish these four concepts easily leads to misdiagnosis: increasing `SO_RCVBUF` will not fix a PMTU black hole, and increasing MTU will not allow an application to read an already-truncated datagram.

This lesson explains how to calculate safe UDP sizes based on MTU, the impact of IPv4/IPv6 fragmentation, how to detect ICMP "packet too big" notifications, how to test truncation and queue overflow, and practical tests using ping, iperf3, tcpdump, and Wireshark.

## 1. Distinguishing MTU, PMTU, and Receive Buffers

These limits operate at different layers:

| Concept | Where It Applies | What It Limits |
|---|---|---|
| Interface MTU | IP interface/link | Size of IP packets transmitted out of an interface |
| Path MTU (PMTU) | Entire transmission path | Largest IP packet size that can cross all hops without fragmentation handling |
| UDP datagram length | UDP/IP | Combined size of UDP header and payload inside the IP packet |
| Socket receive buffer | Kernel/socket | Amount of data and metadata that can wait in the receive queue |
| Application receive buffer | `recv`/`recvfrom`/`recvmsg` call | Maximum bytes an application can receive in one call |

MTU is normally configured at the IP layer, not as UDP payload size. UDP has an 8-byte header, and IP has its own header. Thus, the application payload must be smaller than the MTU by at least the sum of the relevant headers.

A packet may fit the sender's local interface MTU yet exceed the PMTU of a downstream tunnel, VPN, or WAN link. A sender looking only at its local MTU may remain unaware of a smaller bottleneck hop in the middle if PMTUD is not working.

## 2. Calculating UDP Payload Size from MTU

Over Ethernet with an IP MTU of 1500 bytes and no IP options or IPv6 extension headers:

| Case | IP Header | UDP Header | Maximum UDP Payload in One IP Packet |
|---|---:|---:|---:|
| Basic IPv4 | 20 bytes | 8 bytes | 1472 bytes |
| Basic IPv6 | 40 bytes | 8 bytes | 1452 bytes |

Calculation:

~~~text
IPv4 UDP payload = 1500 - 20 - 8 = 1472 bytes
IPv6 UDP payload = 1500 - 40 - 8 = 1452 bytes
~~~

These are illustrative values when the IP MTU is genuinely 1500 across the entire path with no extra headers. IP options, IPv6 extension headers, encapsulation, and tunnel overhead reduce the payload that can travel without fragmentation.

For example, over a path with an IP MTU of 1492 bytes:

~~~text
IPv4: 1492 - 20 - 8 = 1464 bytes
IPv6: 1492 - 40 - 8 = 1444 bytes
~~~

PPPoE often lowers IP MTU below 1500. VPNs, GRE, VXLAN, WireGuard, or other tunnels add encapsulation headers, so the PMTU inside a tunnel can be lower than the physical interface MTU.

Do not assume 1472 or 1452 is safe for every network. Determine the actual path PMTU and subtract all headers the packet must carry.

## 3. Protocol Maximum UDP Datagram Size Is Not What You Should Send

The Length field in UDP is 16 bits wide and covers both the UDP header and payload. For IPv4 without IP options, the 65,535-byte IP packet limit minus a minimum 20-byte IP header and 8-byte UDP header leaves a theoretical maximum UDP payload of 65,507 bytes.

For standard IPv6, the IPv6 Payload Length caps the IPv6 payload at 65,535 bytes. Without extension headers, that accommodates an 8-byte UDP header and a maximum 65,527-byte UDP payload. IPv6 jumbograms have a separate mechanism, but they are rare and not targeted by typical UDP applications.

These theoretical limits do not mean you should transmit datagrams that large. Large datagrams can require IP fragmentation, raise the probability of losing the entire message, consume reassembly resources, and fail across firewalls or tunnels.

For applications requiring reliability and broad compatibility, keep datagrams smaller than the PMTU to avoid IP fragmentation. If a business message is large, split it into chunks at the application layer with message IDs, sequences, lengths, integrity checks, and well-defined timeout/reassembly logic.

## 4. What Happens When a UDP Datagram Exceeds MTU?

When an IP packet carrying a UDP datagram exceeds the next hop's MTU, handling depends on the IP version and fragmentation flags/policies:

- IPv4 can fragment the packet if Don't Fragment (DF) is unset and the router/interface allows fragmentation.
- IPv4 packets with DF set are dropped at the hop unable to forward them; the router may send ICMP Destination Unreachable, Fragmentation Needed.
- IPv6 routers do not fragment packets on behalf of the sender. The router drops oversized packets and sends ICMPv6 Packet Too Big so the sender can adjust.
- The sender can proactively generate an IPv6 Fragment header, though applications should avoid relying on path fragmentation.

UDP itself does not know whether a datagram was fragmented at IP. The receiver can only deliver the datagram to the socket after the IP stack collects and completely reassembles every fragment.

## 5. Why Fragmentation Increases the Risk of Losing the Entire Datagram

Suppose one UDP datagram is split into four IP fragments. If just one fragment is lost or filtered, the receiver cannot completely reassemble that datagram. After the reassembly timeout expires, the IP stack discards the remaining fragments; the application never receives a partial datagram.

~~~text
Large UDP datagram
        |
        v
IP fragmentation
   |       |       |       |
  F1      F2      F3      F4
   |       |       X       |
   +-------+       |       +
                   |
            One fragment lost
                   |
                   v
        Reassembly fails
                   |
                   v
          UDP gets no datagram
~~~

If each fragment has an independent loss probability `p` and a datagram has `n` fragments, the probability all fragments arrive intact is roughly `(1-p)^n`. When `p` is small, the probability the datagram is lost because at least one fragment is dropped is roughly `1-(1-p)^n`. This model is illustrative only; real packet loss is often correlated rather than independent.

Fragmentation also carries additional costs:

- More IP packets for the same datagram.
- Increased metadata and reassembly work.
- Reassembly queues consuming receiver memory.
- Firewalls/NATs potentially handling non-initial fragments differently from normal packets.
- One lost fragment invalidating the entire datagram.
- Fragmentation complicating packet captures and troubleshooting.

## 6. Path MTU Discovery for IPv4 and IPv6

**Path MTU Discovery (PMTUD)** helps a sender discover the IP packet size that can traverse the path.

### IPv4

Traditional PMTUD sets the DF bit to request no fragmentation along the path. If a router encounters a packet larger than the next-hop MTU, it drops the packet and sends ICMP Destination Unreachable, code Fragmentation Needed (Type 3, Code 4), along with the next-hop MTU if supported.

The sender lowers packet size according to the feedback and retries. If ICMP is filtered by a firewall, the sender may keep sending oversized packets without receiving guidance, creating a PMTU black hole.

### IPv6

IPv6 routers do not fragment forwarded packets. If a packet exceeds the next link's MTU, the router drops the packet and sends ICMPv6 Packet Too Big (Type 2). The sender can reduce packet size or proactively fragment if the protocol permits.

ICMPv6 is required for normal IPv6 operation and should not be indiscriminately blocked in full. Messages such as Packet Too Big support PMTUD; Neighbor Discovery also relies on ICMPv6.

## 7. PMTU Black Holes

A PMTU black hole happens when large packets are dropped for exceeding MTU, yet the ICMP messages needed to notify the sender never reach the sender. Small packets still pass through, so applications can connect or exchange short requests while large responses or large datagrams hang or disappear.

Possible symptoms:

- Small pings succeed while pings with large payloads fail.
- Small UDP messages reach the receiver, while large messages vanish.
- TCP handshakes succeed, yet large data transfers stall or retransmit.
- Connections over a VPN/tunnel fail on large payloads while working on a LAN.
- IPv4 tests pass while IPv6 fails due to differences in PMTUD or ICMP policy.

Do not immediately blame the UDP socket or an application firewall. Compare packet sizes, capture ICMP, and inspect routes, tunnels, and PMTU.

## 8. Datagrams Exceeding the Application Receive Buffer

A separate issue from MTU occurs when the receiver supplies too small a buffer to the receive call.

For example, the sender transmits a 1200-byte UDP datagram, but the receiver calls `recvfrom()` with only a 512-byte buffer. On many datagram socket APIs, the application receives only the portion that fits in the buffer; the remainder of the datagram is discarded. The application cannot call `recvfrom()` again to fetch the rest as it would when reading a TCP stream.

Key points to remember:

- UDP preserves datagram boundaries.
- One receive call corresponds to at most one datagram.
- A small application buffer can truncate a datagram.
- Truncated leftover bytes do not become a subsequent datagram.
- Truncation reporting varies by API and OS; always inspect the flags or error status provided.

On Linux/POSIX, `recvmsg()` lets you inspect `msg_flags`, where `MSG_TRUNC` indicates datagram data was truncated. Linux also supports passing `MSG_TRUNC` as an input flag to obtain the real datagram length in certain cases; that behavior is not strictly portable. On Windows, `WSARecvFrom`/`recvfrom` can report `WSAEMSGSIZE` when a message exceeds the buffer.

## 9. Truncation vs. Socket Receive Queue Overflow

These two errors are frequently confused:

| Symptom | Cause | Consequence |
|---|---|---|
| Application buffer too small | Buffer passed to `recvfrom`/`recvmsg` is smaller than datagram | One datagram is delivered, but payload is truncated; excess bytes are discarded |
| Socket receive queue full | Application reads too slowly or datagrams arrive too fast; `SO_RCVBUF`/queue is insufficient | Kernel drops entire incoming datagrams or fails to enqueue them |
| IP reassembly failure | Missing fragment, timeout, or reassembly limit | No complete datagram is delivered to UDP |
| Packet exceeds PMTU | Packet is dropped or fragmented along the path | Receiver may never receive the datagram |

Increasing `SO_RCVBUF` helps absorb bursts when the queue fills. It does not enlarge `recvfrom`'s application buffer and does not prevent IP fragmentation. Increasing the application buffer prevents truncation but does not recover packets already dropped on the network path.

## 10. Using recvmsg() to Detect Truncated Datagrams

POSIX C example using `recvmsg()` and checking `MSG_TRUNC`:

~~~c
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/uio.h>

int receive_one_datagram(int fd) {
    char payload[2048];
    struct iovec iov;
    struct msghdr msg;

    memset(&msg, 0, sizeof(msg));
    iov.iov_base = payload;
    iov.iov_len = sizeof(payload);
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram was truncated\n");
        return 1; /* discard this datagram */
    }

    printf("received %zd bytes\n", n);
    /* Validate the complete message before processing it. */
    return 0;
}
~~~

In production code, handle peer addresses, ancillary data, `EINTR`/`EAGAIN` errors, size limits, and protocol framing checks. Never process a truncated payload as a complete message.

With APIs that do not expose `MSG_TRUNC` identically, use the platform's equivalent error mechanism. On Windows, check for `WSAEMSGSIZE` and treat that datagram as an incomplete message.

A UDP datagram with a 0-byte payload is valid. `recvfrom()`/`recvmsg()` returning 0 does not mean the peer closed a connection like EOF on TCP; it can simply be an empty datagram.

## 11. Choosing an Appropriate Receive Buffer Size

The application receive buffer should be large enough for the maximum datagram size permitted by the application's protocol. If datagram sizes vary, the application should:

1. Clearly define the maximum datagram size.
2. Allocate a buffer at least that large, accounting for application headers.
3. Check for truncation on every receive call.
4. Reject oversized messages instead of partially parsing them.
5. Record metrics for truncation events and observed sizes if the API provides them.

Do not allocate unnecessarily huge buffers for every socket. Having many open sockets can significantly increase memory consumption. Choose limits based on the protocol, PMTU, and real load.

For fixed maximum datagram sizes, allocate a buffer just large enough plus header room. For protocols allowing messages larger than PMTU, chunk messages into multiple small datagrams at the application layer with dedicated reassembly logic.

## 12. SO_RCVBUF and Queue Overflow

`SO_RCVBUF` adjusts a socket's receive buffer limit according to OS rules. If the application does not read fast enough, the queue can fill and drop incoming datagrams.

On Linux, inspect buffer limits and socket memory:

~~~bash
ss -u -a -m
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.udp_mem
~~~

An application can call `setsockopt(SOL_SOCKET, SO_RCVBUF, ...)` to request a larger buffer, then call `getsockopt()` to inspect what the kernel actually applied. Linux applies its own accounting rules, including doubling the requested value; do not assume the returned value equals the exact payload bytes queueable.

Enlarging the receive queue only absorbs bursts for longer. If the average arrival rate exceeds the application's processing rate, the queue will still fill. Measure packet rates, processing times, queue drops, and CPU instead of just raising buffers.

## 13. Example: Setting the Socket Receive Buffer

~~~c
int requested = 512 * 1024;
if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &requested, sizeof(requested)) == -1) {
    perror("setsockopt SO_RCVBUF");
}

int actual = 0;
socklen_t actual_len = sizeof(actual);
if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &actual, &actual_len) == -1) {
    perror("getsockopt SO_RCVBUF");
} else {
    printf("kernel receive buffer: %d bytes\n", actual);
}
~~~

This example illustrates requesting and reading back the value. System limits may clamp the request. Depending on the platform, when `setsockopt` is called, and accounting rules, the actual value can differ. Always check for errors and read back the effective configuration.

## 14. Splitting Large Messages into Small Datagrams

If an application message exceeds the safe PMTU payload, split the message into multiple small datagrams rather than relying on IP fragmentation.

An application-layer framing layout might include:

~~~text
protocol_version
message_id
chunk_index
chunk_count
total_length
payload_length
payload
integrity_tag
~~~

The receiver must verify:

- Is `message_id` valid and unexpired?
- Is `chunk_index` within `0` to `chunk_count - 1`?
- Are `chunk_count` and `total_length` within allowed limits?
- Do chunks sharing a `message_id` carry consistent metadata?
- Are duplicate chunks handled idempotently?
- Did all chunks arrive before the deadline?
- Is total reassembly memory bounded per sender and globally?
- Is the message authenticated/integrity-verified before processing?

Set timeouts for message reassembly and cap the number of pending incomplete messages. Otherwise, a sender could transmit many incomplete messages to tie up receiver memory. When chunks are missing, the application can discard the message or request retransmission per protocol rules.

## 15. PMTU Discovery and Testing with ping

On Linux, IPv4 ping can set the Don't Fragment bit to probe packet sizes:

~~~bash
ping -M do -s 1472 -c 3 192.0.2.2
~~~

With a 20-byte IPv4 header and 8-byte ICMP header, a 1472-byte ping payload builds a 1500-byte IP packet. If the path has a lower PMTU, the packet can fail and the system may receive ICMP Fragmentation Needed.

To binary-search or step down, reduce the payload gradually until packets succeed. Keep ping payload sizes distinct from UDP payload sizes: ICMP headers and UDP headers can differ in length.

With IPv6, for example:

~~~bash
ping -6 -s 1452 -c 3 2001:db8::2
~~~

With an IPv6 MTU of 1500, a 40-byte IPv6 header and 8-byte ICMPv6 header leave 1452 bytes of echo payload. Exact syntax and PMTU flags depend on the ping/iputils version; check the system man page.

Ping is only an ICMP probe. Some networks filter ICMP or apply different policies to ICMP vs. UDP. Use ping results as a clue, then verify with appropriately sized UDP datagrams and packet captures.

## 16. Testing UDP with iperf3

Run the server:

~~~bash
iperf3 -s
~~~

Run the UDP client with a specific bitrate and datagram size:

~~~bash
iperf3 -c 192.0.2.2 -u -b 5M -l 1200 -t 20
~~~

In this example, 1200 bytes is the buffer/datagram length used by iperf3 for the UDP test. Option names and exact interpretation can vary by version; confirm via `iperf3 --help`.

Repeat with increasing sizes within safe lab bounds. Observe:

- Datagram loss and jitter at the receiver.
- Send/receive throughput.
- Packet sizes in captures.
- ICMP Packet Too Big or Fragmentation Needed messages, if any.
- Drop counters on qdiscs, interfaces, and sockets.

Do not merely push datagram size up to the protocol maximum. The goal is to find which sizes clear the real PMTU and where the application starts seeing drops or truncation.

## 17. Capturing Packets for Fragmentation and MTU ICMP Errors

Capture UDP, fragments, and ICMP:

~~~bash
sudo tcpdump -ni any -nn -vv 'udp or icmp or icmp6'
~~~

Useful Wireshark display filters:

~~~text
ip.flags.mf == 1 || ip.frag_offset > 0
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp
~~~

- The first IPv4 fragment typically carries the UDP header; subsequent fragments do not start with a UDP header.
- IPv4 MF (More Fragments) and fragment offset help identify fragments.
- ICMP Type 3 Code 4 is Fragmentation Needed.
- ICMPv6 Type 2 is Packet Too Big.
- Sender-generated IPv6 fragmentation carries a Fragment extension header.

If a capture filters strictly on `udp`, non-initial IPv4 fragments may fail to match the UDP filter because they lack a UDP header at the fragment start. When suspecting fragmentation, capture IP fragments and ICMP too, or avoid overly narrow filters.

## 18. Distinguishing Network Drops from Application Truncation

A diagnostic workflow to separate the causes:

1. Capture at the sender to confirm datagrams were emitted at the expected size.
2. Capture at the receiver to verify whether packets/fragments arrive at the interface.
3. Check IP reassembly and ICMP Packet Too Big/Fragmentation Needed.
4. Check the byte count returned by `recvmsg`/`recvfrom` and truncation flags.
5. Inspect socket receive queue drops and `SO_RCVBUF`.
6. Compare message IDs/sequences between sender and receiver.

| Sender Capture | Receiver Capture | Application Receives | Likely Cause to Investigate |
|---|---|---|---|
| Datagram present | No matching packet | Nothing received | Lost in transit, PMTU, firewall, or route |
| Fragments present | One or more fragments missing | No complete UDP datagram | Fragment loss, reassembly timeout, or fragment filtering |
| Complete datagram | Complete datagram | Shorter payload, `MSG_TRUNC`/`WSAEMSGSIZE` | Application receive buffer too small |
| Many datagrams sent | Packets arrive, queue drops rise | Whole datagrams missing | Socket receive queue overflow or slow application reader |
| Complete datagram | Complete datagram | Full payload, parse error | Framing, byte order, version, or application validation |

Interface captures do not prove a datagram reached the socket. Packets can be dropped post-capture by a local firewall, IP reassembly, the socket queue, or protocol checks.

## 19. UDP GRO/GSO and Packet Captures

Some kernels and NICs support offloading to reduce per-packet processing overhead:

- **UDP GSO/UDP_SEGMENT:** the application/kernel can submit one buffer larger than a typical wire packet; the kernel/NIC splits it into UDP datagrams of the configured segment size.
- **UDP GRO:** the receiver can coalesce multiple datagrams from the same flow into one larger buffer to reduce processing cost; ancillary data can expose the segment size.

Consequently, the buffer size seen by the application or packets shown at a host capture point might not match individual wire frames. Do not assume a large buffer in the application means an oversized UDP datagram went out over the wire.

When analyzing, inspect socket options, cmsg/ancillary data, driver/NIC offload settings, and capture placement. You can temporarily disable offload in a lab for comparison, but never alter production NIC settings without evaluating the impact.

## 20. Designing Reproducible Tests

A test matrix should isolate each limit:

| Test | Change | Primary Observation |
|---|---|---|
| Baseline | Small datagrams, sufficient buffers | Normal throughput/loss |
| Near IPv4 PMTU | Payload near MTU minus IPv4 + UDP headers | Passes without fragmentation? |
| Near IPv6 PMTU | Payload near MTU minus IPv6 + UDP headers | Packet Too Big or drops? |
| Exceeds PMTU | Raise payload past threshold | Fragmentation or ICMP feedback behavior? |
| Small app buffer | Shrink `iovec`/`recv` buffer | Does `MSG_TRUNC` or `WSAEMSGSIZE` trigger? |
| Small queue/high rate | Shrink `SO_RCVBUF` or raise bitrate | Do socket drops rise? |
| Slow application reader | Add work before next `recv` | How do queue occupancy and drops change? |
| Tunnel/VPN | Add encapsulation or route via tunnel | Does PMTU shrink and large datagrams fail? |

For each run, record:

- IPv4/IPv6, interfaces, and routes.
- Interface MTU and observed PMTU.
- UDP payload size, application buffer size, and `SO_RCVBUF`.
- Bitrate, packet rate, and test duration.
- Sent/received datagram counts, sequence gaps, and duplicates.
- Fragment counts, ICMP PTB/Fragmentation Needed.
- Truncation count and socket queue drops.
- Kernel, iproute2, iperf3, and driver/offload details if relevant.

Varying one parameter at a time isolates MTU, truncation, and queue overflow. Only afterward combine conditions to test realistic load.

## 21. Example: A 2000-Byte Datagram on 1500-MTU Ethernet

Suppose a sender transmits a 2000-byte UDP payload over IPv4 with a 20-byte IP header and 8-byte UDP header:

~~~text
IP packet length = 20 + 8 + 2000 = 2028 bytes
Ethernet IP MTU  = 1500 bytes
~~~

The packet exceeds the MTU by 528 bytes. If IPv4 allows fragmentation, the sender or a router can split the IP packet into multiple fragments. The receiver must receive every fragment to reassemble one 2000-byte UDP datagram.

If DF is set or fragments are filtered, the datagram may never reach the application. If the packet arrives intact but the application supplies only a 1024-byte buffer, the receive call can flag truncation and discard the remaining payload. If the application buffer is an ample 2048 bytes yet the socket queue fills before the application reads, the kernel may drop the whole datagram.

All three outcomes look like "missing data" to the application, yet the fixes are completely different:

- Exceeding PMTU: reduce datagram size, fix PMTUD/ICMP, or design application chunking.
- Application truncation: enlarge per-datagram receive buffer and check truncation flags.
- Socket queue overflow: speed up reading, tune `SO_RCVBUF` with measurement, reduce bursts, or rate-limit the sender.

## 22. Limitations and Testing Notes

- MTU 1500 is not universal across all interfaces, tunnels, or WAN paths.
- VLAN tags enlarge Ethernet frames; they do not automatically lower IP MTU depending on link and hardware design.
- Fragmentation may be filtered or handled inconsistently by firewalls/NATs.
- ICMP Packet Too Big/Fragmentation Needed may be filtered, causing PMTU black holes.
- ICMP ping does not replace real UDP testing.
- Host-level packet captures can be affected by GRO/GSO and offloading.
- Application buffers, socket queues, and IP reassembly queues are separate bounds.
- A truncated UDP datagram cannot have its remainder read by a subsequent `recv` call.
- Raising `SO_RCVBUF` does not fix datagrams exceeding PMTU or undersized application buffers.
- Raising the application buffer does not fix queue overflow or network packet loss.
- Empty datagrams are valid; `recv` returning 0 on UDP is not equivalent to TCP EOF.

## 23. Common Misconceptions

- **MTU 1500 means max UDP payload is 1500 bytes:** incorrect. Subtract IP and UDP headers.
- **A 1472-byte payload is always safe:** only true for basic IPv4 over a 1500-PMTU path with no extra headers.
- **A datagram smaller than local MTU will never fragment:** incorrect if path PMTU is smaller due to a tunnel or downstream hop.
- **IPv6 routers fragment large packets automatically:** incorrect. IPv6 routers send Packet Too Big; the sender is responsible for resizing or fragmenting.
- **Losing one fragment only loses part of the payload:** incorrect. IP will not deliver an incomplete UDP datagram to the socket.
- **A large `SO_RCVBUF` prevents truncation:** incorrect. Truncation stems from a small application receive buffer; `SO_RCVBUF` governs the kernel queue.
- **`recvfrom` can read the rest of a UDP datagram on the next call:** incorrect. Remaining bytes are discarded after a truncated receive.
- **Queue overflow is the same as `MSG_TRUNC`:** incorrect. Queue overflow makes the kernel drop datagrams; `MSG_TRUNC` indicates a datagram was clipped when copied into the application buffer.
- **Ping succeeding proves large UDP payloads will pass:** incorrect. ICMP and UDP can face different policies.
- **A large buffer in a capture always equals a large UDP datagram on the wire:** incorrect when GRO/GSO is active.
- **`recv()` returning 0 means the UDP peer closed:** incorrect. UDP can carry empty datagrams.

## 24. Key Takeaways

- MTU limits IP packets on an interface; PMTU is the smallest limit across the entire path.
- With a 1500 IP MTU and basic headers, maximum unfragmented UDP payload is 1472 bytes for IPv4 and 1452 bytes for IPv6.
- Calculations must subtract IP options, IPv6 extension headers, and tunnel overhead when present.
- UDP's huge protocol limit does not mean large datagrams are practical on real networks.
- IPv4 may fragment depending on DF; IPv6 routers do not fragment and use ICMPv6 Packet Too Big.
- Missing a single IP fragment prevents the entire UDP datagram from being reassembled.
- A PMTU black hole lets small packets succeed while dropping large packets when required ICMP feedback is filtered.
- An undersized application buffer causes truncation; the leftover portion of the datagram is discarded.
- Too small an `SO_RCVBUF` or a slow application reader overflows the socket receive queue and drops whole datagrams.
- Use `recvmsg()`/`MSG_TRUNC` or platform errors such as `WSAEMSGSIZE` to detect truncation.
- Use controlled-size `ping`, UDP `iperf3`, `tcpdump`, and Wireshark to correlate PMTU, fragments, and packet loss.
- GRO/GSO can prevent host buffers/captures from directly reflecting individual wire datagrams.
- Split large messages into bounded application-layer chunks with sequences, timeouts, integrity checks, and reassembly budgets.
- Never process a truncated datagram as a complete message; never treat a 0-byte UDP receive as EOF.

When UDP messages go missing or fail to arrive, first check whether packets exceed PMTU, then check IP fragmentation and ICMP. If datagrams reach the host, inspect the application buffer and `MSG_TRUNC`; if there is no truncation yet messages are still missing, measure socket queue drops and read speed. Separating these layers lets you pick the right fix instead of guessing at buffer sizes or shrinking packets blindly.
