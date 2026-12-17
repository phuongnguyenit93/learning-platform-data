# Protocol Selection Criteria by Network, Load, and Error Handling

Both TCP and UDP transmit data over IP, yet handle data differently. TCP builds a connection-oriented byte stream, acknowledges data, retransmits when necessary, preserves ordering, and adapts transmission rate to receiver capacity and network conditions. UDP sends independent datagrams, preserving datagram boundaries without built-in delivery guarantees, ordering, deduplication, or congestion control.

Neither protocol is universally superior. Selection depends on data semantics, processing deadlines, packet-loss tolerance, expected load, link quality, and how much machinery the application is prepared to implement itself. This lesson outlines a workflow for choosing TCP or UDP under real-world conditions and highlights when to adopt an upper-layer protocol like QUIC rather than building reliability over UDP from scratch.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, covering the differences between TCP's connection-oriented byte stream and UDP's lightweight datagrams, along with trade-offs in ordering, reliability, and latency. The emphasis is choosing a protocol based on service requirements and measurable network evidence.

## Objectives

After this lesson, you will be able to:

- Select TCP or UDP based on delivery, ordering, and message-boundary requirements.
- Evaluate the impact of RTT, packet loss, jitter, bandwidth, and congestion.
- Distinguish low latency from reliable delivery guarantees.
- Identify the error-handling responsibilities an application takes on when using UDP.
- Recognize the effects of NATs, firewalls, MTU, multicast, and network transitions.
- Choose TCP, UDP, or QUIC across diverse service scenarios.
- Build a decision matrix and pre-deployment test plan.
- Use packet captures and application metrics to validate protocol choices.

## 1. Start With Data Semantics

Before examining bandwidth or benchmarks, ask what must hold true when data arrives.

Some data requires every byte to arrive in exact order. For example, files, backups, software updates, and transactional payloads generally cannot accept missing a chunk and continuing as though intact.

Some data has a short shelf life. For instance, a player's latest position, real-time sensor telemetry, or a video frame may become useless once stale. Waiting to retransmit an old sample can slow the app down; the application may prefer the freshest data.

Some data needs message boundaries preserved. UDP preserves datagram boundaries: one send corresponds to one received datagram if it arrives and fits the buffer. TCP is a byte stream: applications must frame messages themselves using length prefixes, delimiters, or structured framing formats.

### Initial Questions

| Question | If Answer Is “Yes” | Consideration |
|---|---|---|
| Must every byte arrive? | Data cannot be dropped | TCP or a reliable protocol such as QUIC |
| Must messages arrive strictly in order? | Later data cannot be used before earlier data | TCP stream or ordered streams in an upper protocol |
| Does data expire quickly? | Stale data can be discarded | UDP with deadlines and proper loss handling |
| Must datagram boundaries be preserved? | Each message is an independent unit | UDP may fit |
| Do you need IP multicast or broadcast? | One sender reaching many receivers | UDP usually fits better |
| Does the app want to avoid managing ACK/retry/congestion itself? | Prefer prebuilt transport mechanisms | TCP or QUIC |

Do not pick UDP solely because an application sends small messages. Small messages can still require reliable delivery, deduplication, and strict ordering. Conversely, large transfers do not strictly require TCP if an upper-layer protocol already supplies sound reliability and congestion control.

## 2. Differences in Transport Semantics

| Property | TCP | UDP |
|---|---|---|
| Model | Connection-oriented byte stream | Connectionless datagrams |
| Message boundaries | Does not preserve read/write boundaries | Preserves datagram boundaries |
| Acknowledgment | TCP-layer ACKs | No built-in ACKs |
| Retransmission | TCP retransmits unacknowledged data | App decides if needed |
| Ordering | Delivers bytes in order to app | Datagrams can drop or arrive out of order |
| Duplicates | TCP eliminates retransmitted duplicates at transport layer | App may need to detect duplicates |
| Flow control | Receive window | No built-in flow control |
| Congestion control | Congestion control inside TCP stack | Base UDP does not control congestion itself |
| Setup | TCP handshake before regular data exchange | No UDP-layer handshake |
| Multicast | Standard TCP is point-to-point | UDP can use multicast/broadcast where supported |

### What Does TCP Guarantee?

TCP provides a reliable, ordered byte stream for the lifetime of a connection. It uses sequence numbers, ACKs, retransmissions, receive windows, and congestion control to move data.

A TCP ACK confirms that bytes were accepted by the remote TCP stack per protocol rules. An ACK does not prove the application processed the message, wrote to a database, or committed a transaction. If business confirmation is required, the application still needs an application-layer reply or commit acknowledgment.

### What Does UDP Guarantee?

UDP delivers datagrams with source/destination ports and a checksum per IP version rules. UDP does not promise a datagram will arrive, arrive only once, or arrive in send order. A successful send call typically means only that the local kernel accepted the datagram for transmission.

If an application needs reliability, it must define ACKs, retries, timeouts, duplicate suppression, ordering, flow control, and congestion control. Each added feature increases protocol complexity and testing scope.

## 3. Choosing by Latency and Data Deadlines

Latency is more than wire propagation time. Applications are also affected by handshakes, queues, CPU processing, retransmissions, buffering, and waiting for ordered delivery.

### When Low Latency Is Priority

UDP may fit when:

- Data has a tight deadline and expired samples can be discarded.
- The application can interpolate, conceal errors, or replace old samples with new ones.
- Losing one datagram does not corrupt overall state.
- The application adapts bitrate to loss, RTT, and congestion.
- Processing new data need not wait for retransmissions.

For example, real-time voice can prioritize a fresh audio frame over a late old frame. Retransmitting expired audio can inflate delay without improving quality.

### When Predictable Delivery and Completeness Matter

TCP usually fits when an application needs:

- In-order data reads.
- Built-in retransmission without writing custom logic.
- Large transfers across lossy networks.
- Broad ecosystem support from standard libraries, proxies, and infrastructure.
- Simpler application-layer error handling.

TCP can make an application wait when a segment drops because subsequent bytes cannot be delivered in order yet. This is head-of-line blocking within a TCP stream. Retransmissions can lengthen completion time while ensuring the app receives a complete, ordered byte stream.

### Do Not Assume “UDP Is Always Faster Than TCP”

UDP skips certain TCP transport machinery, yet the application may end up building ACKs, retries, encryption, anti-replay, congestion control, and reassembly itself—each consuming time and resources.

TCP can also transfer rapidly once established with well-sized windows over clean paths. Valid comparisons must measure end-to-end task completion time rather than just `send` call latency or packets per second.

## 4. Choosing by Packet Loss, Jitter, and Reordering

Wi-Fi, cellular networks, WANs, VPNs, and the public Internet exhibit packet loss, jitter, and path shifts. Protocol selection must reflect how the application responds to them.

### Packet Loss

With TCP, segment loss typically triggers duplicate ACKs/SACK, fast retransmit, or retransmission timeouts. TCP adjusts its congestion window upon congestion signals. The application receives complete, ordered bytes as long as the connection survives, at the cost of waiting for missing data recovery.

With UDP, lost datagrams are not automatically resent. The application can ignore loss, request a resend, apply redundancy, or reconstruct state from subsequent messages depending on data semantics.

### Jitter

Jitter is variation in inter-packet delay. UDP does not pace datagrams back into send order. Real-time applications commonly use a jitter buffer to hold datagrams briefly and play them out on schedule. Buffers too small cause glitches on late packets; buffers too large raise latency.

TCP hides reordering internally by delivering bytes in order, yet stalls subsequent data when a segment drops. Consequently, apps may experience smooth flow in clean conditions punctuated by pauses under loss.

### Reordering and Duplicates

A UDP receiver may get datagram #12 before #11, or see duplicate datagrams caused by sender retries. If ordering matters, the application protocol requires sequence numbers, a receive window, and a policy for late datagrams.

TCP handles sequencing and transport duplicates automatically. Even so, applications still need request IDs or idempotency keys to avoid executing a business action twice when a client retries after a timeout.

## 5. Choosing by Load and Congestion Control

A protocol must behave soundly when many clients transmit concurrently, not only in a single-stream lab test.

### TCP

TCP uses congestion control to pace in-flight data based on network conditions. The congestion window (`cwnd`) bounds unacknowledged data in flight; the receive window (`rwnd`) reflects peer buffer capacity. In-flight data is constrained by the effective window and related rules.

TCP also provides flow control to protect the receiver's buffer. This differs from congestion control: flow control protects the receiver, while congestion control protects the network.

### UDP

UDP has no built-in congestion control. Sending rapidly without adapting to network state increases queuing delay, packet loss, and collateral harm to competing flows.

Any UDP application sending unicast traffic over the Internet needs congestion control appropriate for its traffic profile—such as lowering bitrate, throttling, pacing, bounding in-flight packets, or running an application-level algorithm. A static rate cap alone is not always sufficient under changing congestion.

RFC 8085 outlines UDP usage guidelines for the Internet, emphasizing congestion control, datagram sizing, and fragmentation handling.

### Bandwidth-Delay Product

A high-bandwidth, high-RTT path needs sufficient data in flight to saturate the link. Simple estimate:

\[
BDP = \text{bandwidth} \times RTT
\]

For example, a 100 Mbit/s path with an 80 ms RTT has a BDP of:

\[
100\,000\,000 \times 0.08 / 8 = 1\,000\,000 \text{ bytes}
\]

That corresponds to roughly 1 MB of in-flight data to fill the pipe in an ideal model. TCP needs sufficiently large receive and congestion windows to exploit the BDP. A self-paced UDP application must likewise factor in RTT, loss, and receiver capacity.

BDP is not a license to blast unconditionally. Pushing past bottleneck capacity builds queues and congestion.

## 6. Choosing by Data Size and MTU

A UDP datagram must fit within the PMTU to avoid IP fragmentation. The UDP header is 8 bytes; usable payload also subtracts the IP header and any extension or tunnel headers.

At a 1500-byte PMTU with basic headers:

- IPv4: maximum UDP payload is `1500 - 20 - 8 = 1472 bytes`.
- IPv6: maximum UDP payload is `1500 - 40 - 8 = 1452 bytes`.

This calculation covers base headers only, excluding encapsulation or extension headers.

If a UDP datagram fragments at IP, losing one fragment loses the entire reassembled datagram. IPv6 routers do not fragment packets; sources must handle `Packet Too Big` messages and PMTU.

TCP normally chunks byte streams into segments matching MSS and adapts to PMTU. Applications do not need to split files to MTU size manually, though they still must frame messages inside the byte stream.

When carrying large messages over UDP, split messages at the application layer into appropriately sized datagrams and define reassembly, timeouts, memory bounds, deduplication, and loss handling. When reliable bulk transfer is needed, TCP or QUIC eliminates substantial custom engineering.

## 7. Network Environment and Deployability

A protocol that looks clean on paper can struggle in real networks.

| Environmental Factor | TCP | UDP |
|---|---|---|
| Enterprise firewalls | Broadly supported; policies may restrict ports | May be blocked or expire faster depending on policy |
| NAT | Stateful TCP mappings | UDP mappings can expire when idle; may need keepalives |
| Cellular / roaming | IP changes can break existing TCP connections | Datagrams can arrive from new endpoints; app must authenticate and handle rebinding |
| Multicast | Standard TCP does not offer IP multicast | UDP multicast works on supporting networks |
| VPN / tunnels | Must check MSS/PMTU | Must check PMTU and avoid fragmented datagrams |
| Proxies / load balancers | Wide TCP proxy support | Needs infrastructure supporting UDP proxying or L4 forwarding |
| Restrictive networks | Permitted TCP ports generally work reliably | Arbitrary UDP ports are often blocked by policy |

Never assume UDP traverses firewalls more easily than TCP. Many networks permit specific UDP ports while blocking arbitrary UDP traffic. Test from the actual networks, devices, and paths used in production.

### NAT and UDP Session Lifetimes

NATs maintain UDP mappings with inactivity timeouts. If an application sends datagrams too infrequently, the mapping can expire, preventing subsequent packets from reaching the server or blocking replies on the old mapping.

Long-lived UDP sessions can use properly authenticated heartbeats/keepalives at reasonable intervals. Keepalives add traffic and mobile battery drain, so avoid overly aggressive frequencies.

## 8. Security and State Management

TCP provides neither encryption nor application authentication on its own. The TCP handshake establishes connection state, not TLS or user identity.

UDP likewise lacks built-in encryption, authentication, anti-replay, or amplification protection. A UDP server can receive packets with spoofed source addresses in some environments, so avoid allocating heavy state or sending large replies before verifying the source per protocol design.

Common options:

- TCP paired with TLS for services needing reliable byte streams and channel security.
- UDP paired with DTLS or suitable AEAD schemes for authenticated/encrypted datagrams.
- QUIC providing transport security and reliability features over UDP in a standardized protocol rather than assembling custom pieces.

When designing a custom UDP protocol, ensure session IDs referencing state are unpredictable, authenticate headers/payloads, enforce anti-replay, cap unauthenticated sessions, rate-limit traffic, and bound reorder/reassembly memory. A session ID alone is not authentication.

## 9. When Should You Choose TCP?

TCP is a sensible choice when most of the following hold:

- The application needs every byte delivered strictly in order.
- Lost data must be recovered automatically.
- Data can wait for retransmission rather than being skipped.
- The team prefers not to build congestion control and retransmissions itself.
- The network experiences loss yet complete delivery is required.
- Existing infrastructure, proxies, firewalls, and libraries work smoothly with TCP.

Common examples:

- File transfer, backups, and data replication.
- HTTP/1.1 and HTTP/2 over TCP.
- Database queries over network connections.
- SSH and interactive terminal sessions.
- APIs or RPCs needing a reliable byte stream.

TCP does not automatically guarantee a business request ran exactly once. If a client misses a response and resends a request, the server may have executed the first attempt. Stateful operations still need idempotency or request IDs.

## 10. When Should You Choose UDP?

UDP fits when most of the following hold:

- Each datagram is an independent data unit.
- Expired data can be dropped.
- The application tolerates loss or handles loss specifically for its domain.
- Freshness and immediate transmission outweigh waiting for stale data.
- Multicast/broadcast is required on a supporting network.
- The application already implements or is prepared to implement proper congestion control, pacing, and rate limits.

Common examples:

- DNS queries/responses where UDP applies.
- Real-time RTP media such as voice and video.
- Periodic telemetry where newer samples supersede older ones.
- Game state or character coordinates requiring continuous updates.
- LAN multicast discovery or data distribution.

Using UDP does not imply “zero reliability.” Some UDP protocols implement ACKs, retries, or ordering above UDP. The distinction is tailoring those rules to application needs instead of inheriting TCP's fixed model.

## 11. When Should You Consider QUIC?

If you need security, multiplexing, loss recovery, and reliable delivery while avoiding certain TCP constraints, evaluate QUIC.

QUIC runs over UDP yet acts as a complete transport protocol above it. It provides:

- Integrated connection setup and security.
- Congestion control and loss recovery.
- Reliable, per-stream ordered delivery.
- Multi-stream multiplexing over one connection.
- Connection IDs and migration support across network address changes per protocol rules.
- Dedicated packetization and PMTU discovery mechanisms.

QUIC is not “raw UDP that runs faster than TCP.” It implements full transport features over UDP. Within a QUIC stream, bytes remain ordered; loss stalls the affected stream while independent streams can continue making progress depending on conditions. Applications still must design message semantics and business error handling.

Consider QUIC when you need independent streams, integrated security, connection migration, or modern transport features. Verify library support, proxies, firewalls, observability, and operational readiness in your environment.

## 12. Quick Decision Matrix

| Core Requirement | Typical Fit | Reasoning and Conditions |
|---|---|---|
| Complete, ordered file transfer | TCP or QUIC stream | Built-in reliability and ordering |
| Reliable request-response RPC | TCP/TLS or QUIC | Straightforward timeout and response handling; still requires idempotency |
| Interactive voice/video with deadlines | UDP with RTP/media architecture | Can drop expired packets, use jitter buffers, and adapt bitrate |
| Continuous game state updates | UDP or QUIC datagrams depending on needs | Prioritizes newest state, yet requires congestion control |
| Telemetry where occasional sample loss is acceptable | UDP | Sequence/loss counters may suffice; needs rate limits |
| Telemetry where every record must be stored | TCP or reliable protocol | Cannot silently drop records |
| LAN multicast | UDP multicast | IP multicast relies on datagrams |
| Multiple independent reliable streams | QUIC or multiple TCP streams/connections | Weigh head-of-line effects and deployment support |
| Lossy networks needing custom deadline control | UDP with a carefully designed upper protocol | Requires selective ACK/retry and congestion control |
| Simple app needing ubiquitous libraries and tooling | TCP | Minimal custom reliability code |

Treat this matrix as a starting point. Compliance, security, platform limits, and real network behavior can shift the decision.

## 13. Real-World Scenarios

### Scenario A: Large File Transfer Over WAN

A service transfers a 2 GB file across a WAN with 90 ms RTT and occasional packet loss. The destination must match a checksum.

TCP or a QUIC stream usually fits because completeness and ordering are mandatory. Track throughput, retransmissions, RTT, and progress, then verify the final checksum. Using raw UDP forces building block numbering, congestion control, ordering, flow control, and verification with little benefit unless special constraints demand it.

### Scenario B: Real-Time Voice Over Cellular

A call must play audio smoothly on schedule. Late voice packets offer little value. RTP over UDP suits deadline-driven playback: receivers use sequence numbers and timestamps to track loss/reordering, jitter buffers to pace playback, and codecs to conceal brief drops.

The system still requires congestion control or bitrate adaptation, bandwidth caps, and media encryption. Blasting UDP at fixed rates during congestion degrades call quality and disrupts other traffic.

### Scenario C: Game State Updates

Clients transmit positions periodically. If an older packet drops, the next packet carries newer state. UDP works well when the server checks sequences/timestamps and discards stale updates.

Critical operations like purchases, currency transfers, or match outcomes must not rely on unconfirmed datagrams. They require request IDs, authentication, idempotency, and explicit business replies.

### Scenario D: Zero-Loss Audit Telemetry

A device sends accounting metrics or audit events where every record must be persisted and reconciled. TCP or a reliable protocol with durable acknowledgment fits far better than best-effort UDP. Using UDP here demands durable queues, sequence numbers, ACKs, retries, deduplication, congestion control, and gap detection across device reboots.

### Scenario E: Modern Web Service

If HTTP/3 is needed, QUIC provides reliable streams, security, loss recovery, and congestion control over UDP. Where environments lack support or require legacy compatibility, HTTP/1.1 or HTTP/2 over TCP remains common. Measure on real user networks and verify fallback paths.

## 14. Decision and Verification Workflow

Use this checklist when designing a new service:

1. **Define semantics:** can data be lost, duplicated, reordered, or expired?
2. **Set deadlines:** what is the maximum age at which generated data remains valuable?
3. **Characterize load:** expected clients, messages/sec, datagram sizes, throughput, and bursts.
4. **Measure the path:** RTT, jitter, loss, bandwidth, PMTU, and roaming behavior.
5. **Audit the environment:** NATs, firewalls, proxies, multicast, VPNs, and port policies.
6. **Account for app effort:** framing, ACKs, retries, deduplication, ordering, flow/congestion control, and authentication.
7. **Select transport:** TCP, UDP with a suitable upper protocol, or QUIC.
8. **Fault testing:** simulate drops, delays, reordering, duplicates, small MTUs, NAT timeouts, and overloaded servers.
9. **Measure end-to-end:** p50/p95/p99 latency, throughput, loss, retries, queue depth, CPU, and completion rates.
10. **Verify graceful degradation:** does the system adapt bitrate, drop stale data, back off, or report clear errors?

### Metrics to Collect

| Metric | Why It Matters |
|---|---|
| RTT p50/p95/p99 | Evaluates latency and tail variance |
| Packet loss | Shows path drop levels |
| Jitter | Crucial for media and real-time streams |
| Goodput | Measures useful data delivered to the application |
| Retransmissions | Reflects TCP or upper-protocol recovery work |
| Datagram sequence gaps | Measures loss/reordering in UDP applications |
| Duplicate rate | Detects retries or packet duplication |
| Queue depth | Reveals app or network backlogs |
| CPU and memory | Quantifies protocol/application overhead |
| PMTU / fragmentation | Identifies oversized packets and fragment loss |
| Request completion rate | Measures actual outcomes rather than raw send speed |

Do not look solely at average throughput. High average throughput with huge p99 latency can still miss deadlines.

## 15. Testing With Network Tools

### Testing TCP and UDP With `iperf3`

In a controlled testbed, `iperf3` generates TCP or UDP load to observe throughput and loss.

Server:

~~~bash
iperf3 -s
~~~

TCP client:

~~~bash
iperf3 -c 192.0.2.20 -t 30
~~~

UDP client with bounded target rate:

~~~bash
iperf3 -c 192.0.2.20 -u -b 5M -t 30
~~~

`192.0.2.20` is a documentation IP; replace it with your test host. For UDP, keep target bitrate realistic for the path. Never run high-load tests on shared networks without authorization.

`iperf3` measures synthetic test streams rather than real application behavior. Repeat tests using message sizes, concurrency, and burst shapes matching production workloads.

### Inspecting Packet Captures

Capture TCP and UDP:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w transport-test.pcap 'tcp or udp or icmp or icmp6'
~~~

In Wireshark, inspect:

- TCP handshakes, ACKs, retransmissions, windows, and RTT.
- UDP datagram lengths, packet rates, and application sequence gaps if present.
- ICMP `Fragmentation Needed` or ICMPv6 `Packet Too Big`.
- `RST` packets, timeouts, and NAT address/port changes.
- Packet arrival timestamps compared against application logs.

A single-point capture does not prove packets reached the destination. To locate drops, capture at both sender and receiver or intermediate hops.

### Checking Socket State

On Linux:

~~~bash
ss -ti
ss -u -a -m
~~~

These commands show TCP states, RTT, retransmissions, and socket memory depending on kernel support. For UDP, socket/buffer stats uncover full queues or host-level datagram drops; UDP has no TCP-equivalent connection state table.

## 16. Common Selection Pitfalls

- **Choosing UDP assuming it is always faster:** overlooks ACK/retry/congestion costs the application may have to build itself.
- **Choosing TCP for all real-time data:** retransmissions and strict ordering let stale data stall fresh data.
- **Using best-effort UDP for zero-loss transactions:** missing ACKs, commits, and deduplication lead to lost or duplicated records.
- **Building reliable UDP without congestion control:** risks congestion collapse and starves competing traffic.
- **Assuming TCP ACKs mean business completion:** ACKs confirm TCP bytes, not database commits.
- **Forgetting framing over TCP:** one write can split across multiple `recv()` calls or multiple writes can coalesce; framing is mandatory.
- **Sending oversized UDP datagrams:** triggers fragmentation, PMTU black holes, or complete datagram loss.
- **Unbounded retries:** amplifies load and creates failure loops when networks or servers are overloaded.
- **Measuring only mean throughput:** ignores p95/p99 latency, jitter, loss, and completion rates.
- **Substituting session IDs for authentication:** unauthenticated IDs neither prevent spoofing nor stop replay attacks.

## 17. Self-Check

**Question 1:** A file transfer service needs every byte delivered in order. What typically fits?

**Answer:** TCP or a QUIC stream. Both provide reliable, ordered delivery; the app must still verify final file integrity.

**Question 2:** Why can UDP fit real-time voice?

**Answer:** Expired packets can be dropped rather than waiting for retransmission. Receivers use sequence numbers, timestamps, and jitter buffers to manage loss/reordering within deadlines. Congestion and bitrate control remain necessary.

**Question 3:** Does a TCP ACK prove the server wrote data to the database?

**Answer:** No. ACKs confirm receipt by the peer TCP stack. Business completion requires an application-level confirmation.

**Question 4:** Why do unicast UDP applications over the Internet still need congestion control?

**Answer:** UDP does not automatically slow down under congestion. Sending too fast builds queues and drops, hurting other traffic as well.

**Question 5:** When should you consider QUIC instead of building reliability over UDP?

**Answer:** When you need reliable streams, security, congestion control, multiplexing, or migration with suitable QUIC libraries/infrastructure. QUIC is a full transport over UDP, not bare best-effort UDP.

**Question 6:** Which metrics matter beyond mean throughput when evaluating real-time services?

**Answer:** RTT p95/p99, jitter, packet loss, deadline misses, queue depth, and the share of data arriving while still useful.

## Key Takeaways

Choose TCP when you need a complete, ordered byte stream and want the TCP stack to handle ACKs, retransmissions, flow control, and congestion control. Choose UDP when datagrams are independent, data has deadlines, or the app must control loss and reordering directly—while still enforcing congestion control and bounded packet sizes over unicast Internet paths. Consider QUIC when you want reliability, security, and multiple streams over UDP. Final decisions must rest on data semantics, network quality, load, NAT/firewall constraints, and end-to-end measurements rather than assuming one protocol is inherently faster than another.
