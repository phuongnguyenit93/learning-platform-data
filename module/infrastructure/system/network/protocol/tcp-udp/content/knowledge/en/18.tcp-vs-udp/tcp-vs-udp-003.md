# UDP Is Not Inherently Faster Than TCP

In the `NETWORK_PROTOCOL_TCP_UDP` module, we compare TCP—which delivers a connection-oriented byte stream—with UDP—which transfers independent datagrams. TCP includes handshakes, ACKs, retransmission, flow control, and congestion control; UDP has a lightweight header and does not automatically perform those reliability mechanisms. Consequently, UDP is often described as “faster” than TCP. That claim holds only in specific scenarios and is not a universal rule.

Application speed and latency depend on many factors: connection setup time, data size, RTT, packet loss, congestion control algorithms, how the application processes data, CPU capacity, network devices, and link quality. UDP can reduce certain overhead when an application tolerates datagram loss or manages reliability in a tailored way. However, when complete, ordered, and congestion-safe data delivery is required, building ACKs, retransmission, reordering, and rate control yourself can make UDP more complex and slower than TCP.

## 1. What Does “Faster” Mean?

Before comparing, clarify which metric you are measuring. One protocol may excel at small-message latency yet perform worse in throughput during large file transfers. Common metrics include:

| Metric | Meaning | Question to Answer |
|---|---|---|
| Setup time | Time from when the application starts until useful data can be exchanged. | Must you wait for a handshake or authentication before sending data? |
| Latency | Time for data to travel from source to destination, or round-trip time. | How long until a small message reaches the destination? |
| Throughput | Amount of useful data transferred per unit of time. | How many bits or bytes are delivered per second? |
| Loss rate | Proportion of datagrams or data lost. | How much data fails to reach the destination? |
| Jitter | Variation in delay between data units. | Is arrival timing consistent? |
| CPU and memory | Resources spent on processing, copying, encryption, ACKs, and buffering. | Which protocol consumes fewer resources under realistic load? |

Never rely on a single figure such as Mbps to conclude which protocol is faster across all applications. Voice calls may prioritize latency and jitter; file transfers typically prioritize complete data and steady throughput; online games may prioritize the latest state over retransmitting an outdated update.

## 2. What Transport Overhead Advantages Does UDP Have?

UDP has a fixed 8-byte header consisting of source port, destination port, Length, and Checksum. TCP has a minimum 20-byte basic header, which can grow when carrying options such as MSS, Window Scale, SACK, and Timestamps. For the same payload size, UDP can use fewer transport-layer header bytes.

UDP also requires no transport-layer connection setup before sending a datagram. The application can send immediately once it knows the destination IP address and port. UDP does not wait for ACKs, does not automatically retransmit lost datagrams, and does not buffer bytes for in-order delivery like TCP. For applications sending independent updates that can discard stale data and tolerate some datagram loss, these traits reduce processing work and delay.

For example, a location-tracking application may send new coordinates multiple times per second. If one update is lost while the next update has already arrived, retransmitting the old coordinates may no longer add value. UDP allows the application to process the new datagram as soon as it arrives without waiting for older bytes to be recovered in order.

However, the header bytes saved are usually a small fraction of the total IP packet. At a 1500-byte MTU, Ethernet, IP headers, and link-layer overhead still account for a sizable share. If the application must add message IDs, ACKs, application checksums, encryption, retransmissions, and a reorder buffer, that self-added overhead can exceed the difference between UDP and TCP headers.

## 3. TCP Has Overhead, Yet Its Mechanisms Also Create Efficiency

TCP requires a handshake to establish connection state and synchronize initial sequence numbers. If an application opens a new connection for each short operation, setup time can be significant relative to payload transfer time. Yet many applications keep long-lived connections open or reuse connections across many requests, amortizing the handshake cost across multiple exchanges.

TCP also includes ACKs, retransmission, and in-order byte delivery. When a segment is lost, TCP may need to retransmit; later data may be held in a buffer until the gap is filled. This can increase application latency, especially when RTT is high or packet loss occurs frequently.

On the other hand, TCP's mechanisms spare the application from building a reliable protocol itself. TCP uses a receive window to avoid outpacing the peer's buffer capacity, and congestion control to pace in-flight data according to network conditions. Modern TCP stacks are heavily optimized in operating systems, NICs, and server infrastructure; they can achieve high throughput without forcing the application to implement complex machinery.

For a long file transfer over a stable network, TCP typically utilizes the link efficiently and guarantees bytes reach the application in exact order. A UDP application seeking the same guarantees must design equivalent features and test them under packet loss and congestion.

## 4. Situational Comparison

| Scenario | UDP May Be Advantageous When | TCP May Be Advantageous When |
|---|---|---|
| Small, one-off messages | You want to send immediately without transport setup and accept no delivery confirmation. | You need confirmation per TCP semantics or need to send multiple exchanges over an open connection. |
| Large file transfer | The application already has a well-designed reliable transfer and congestion control protocol. | You need all bytes delivered in order and want built-in reliability. |
| Real-time voice or video | Late packets can be dropped in favor of fresh data; the application handles jitter and loss. | Complete data and ordering matter more than immediate latency, such as downloading content or file distribution. |
| DNS queries | Query datagrams are small, replies are usually short, and the app can retry on timeout. | Handling large responses, DNS zone transfers, or fallback when DNS switches to TCP. |
| Online gaming | Newer state can supersede older state; low latency is critical and the app defines recovery. | Actions requiring reliable delivery, such as login, purchases, or asset downloads. |
| Multiple independent data streams | The application wants custom ordering, deadlines, and loss policies per stream. | A single continuous byte stream fits the app model and simplifies data management. |

No row in this table is an absolute rule. Implementation details, message sizes, real network conditions, and business requirements can change the outcome.

## 5. Why Can UDP Be Slower in Practice?

### 5.1. Packet Loss Forces Application-Level Recovery

UDP does not retransmit lost datagrams. If data must arrive, the application must detect loss via timeouts, ACKs, or NACKs and resend. This can introduce one or more additional RTTs. If the application sends duplicate data without deduplication, the receiver may process the same request multiple times.

TCP also retransmits on loss, but its mechanism is integrated with sequence numbers, ACKs, timers, and congestion control. In a homegrown UDP protocol, if those mechanisms are poorly designed, retransmissions can fire too early, too late, or generate excessive redundant traffic.

### 5.2. UDP Has No Built-In Congestion Control

UDP does not automatically throttle its send rate in response to network congestion. An application sending continuously at high speed can fill router queues, raise latency, and cause packets to be dropped. When many applications behave this way, they interfere with one another and degrade overall network performance.

TCP includes congestion control to adjust transmission rates when congestion signals appear. UDP applications running over the Internet also need appropriate rate control—such as pacing, rate limits, loss/RTT feedback reactions, and backoff. Sending faster than path capacity does not equate to delivering more useful data.

### 5.3. Fragmentation and Oversized Datagrams

A large UDP datagram can exceed the MTU or PMTU. When that happens, IP may fragment IPv4 packets; IPv6 requires the source to handle fragmentation and intermediate routers send Packet Too Big messages. If a single fragment is lost, the entire datagram may fail to reassemble. The application must resend the whole datagram or split data into smaller units itself.

TCP normally sizes segments according to MSS and PMTU, transferring streams smoothly across multiple packets. UDP must choose datagram sizes appropriate for the path or implement application-layer fragmentation when truly necessary. IP fragmentation can reduce efficiency and increase the chance of losing entire datagrams.

### 5.4. Application-Layer Processing Overhead

When an application adds reliability itself, it must manage message IDs, sequence numbers, timeouts, ACK/NACKs, duplicate caches, reorder buffers, sessions, and recovery state. These components consume CPU, memory, and engineering time. Bugs in this logic can trigger retransmission storms, duplicate execution, or higher latency.

Meanwhile, the TCP stack already provides widely tested and optimized machinery. Thus, even though UDP has a smaller header, a UDP application's total system cost can still be higher.

## 6. Latency and Head-of-Line Blocking

TCP delivers data to the application strictly in byte order. If an earlier byte in the stream is lost, subsequent data must wait for the missing piece to be retransmitted and placed into position. This waiting is commonly called **head-of-line blocking** at the TCP stream level.

With raw UDP, each datagram is independent. If datagram #10 is lost while datagram #11 arrives, the application can process #11 immediately if the application protocol allows it. This benefits real-time data where newer updates are more valuable than old ones.

However, if a UDP application requires every datagram to be received and processed in order, it must buffer out-of-order packets, detect gaps, and wait for retransmissions itself—recreating the same waiting behavior. The latency advantage exists only when application policy genuinely permits skipping lost or late data.

### QUIC Shows UDP Can Carry a Reliable Protocol

QUIC is an important example that prevents the overly simplistic conclusion “UDP is unreliable, TCP is reliable.” QUIC runs over UDP yet implements reliable data delivery, acknowledgments, retransmission, congestion control, security, and multiple independent streams. HTTP/3 uses QUIC.

QUIC still has to handle packet loss and congestion; UDP does not give it those for free. Its multi-stream design ensures that packet loss on one stream does not necessarily block delivery on other streams the way multiple app streams sharing one TCP stream do. Still, all streams share the QUIC connection's network path and congestion control.

Therefore, when comparing performance, specify whether you are comparing **raw UDP**, **TCP**, or a protocol like **QUIC over UDP**. You cannot take HTTP/3 results and conclude that raw UDP provides similar reliability and features.

## 7. Testing Example with iperf3

`iperf3` can measure TCP throughput and send UDP at a target rate. Start the server on the receiving host:

```bash
iperf3 -s
```

On the sender, measure TCP for 30 seconds:

```bash
iperf3 -c 192.0.2.20 -t 30
```

Then measure UDP with a 20 Mbit/s target rate and 1200-byte datagram payload:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30
```

Replace `192.0.2.20` with the server's address. In the UDP output, inspect the actual received bitrate, jitter, and lost/total datagrams. The `-b` flag sets the target send rate for the UDP test; setting it higher than link capacity can increase packet loss.

These two commands are a starting point for observing behavior, not a complete fair comparison. TCP tries to transfer reliably and adapts its rate; the UDP test tries to send at a fixed target rate. To compare properly, test multiple UDP rates—including a rate with near-zero loss—and compare against TCP throughput over the same path.

### Designing Repeatable Measurements

1. Use the same two hosts, network path, tool versions, and comparable background load.
2. Run each test separately to avoid concurrent tests competing for bandwidth.
3. Use the same duration and repeat multiple times; record timestamps, transfer direction, and configuration.
4. For UDP, test multiple target rates and datagram sizes; record loss and jitter.
5. For TCP, record throughput, retransmissions, RTT if reported by the tool or OS, and CPU usage on both ends.
6. If the application cares about latency, measure from send time to application receipt/processing; report median, p95, and p99 rather than just a single mean.
7. Test both clean networks and networks with controlled RTT/loss in a test environment to observe behavior as conditions change.

Never compare a fixed 100 Mbit/s UDP test against a self-regulating TCP test by looking solely at bitrate. Evaluate useful data delivered to the application, loss rate, latency, and the reliability level required by the application.

## 8. Choosing a Protocol Based on Application Requirements

Start from data requirements rather than assuming which protocol is faster:

| Question | If Answer Is “Yes” | Evaluation Direction |
|---|---|---|
| Must every byte arrive completely and in order? | Yes | TCP or a reliable protocol over UDP such as QUIC. |
| Can newer data supersede older data? | Yes | UDP may fit if the application manages loss and deadlines. |
| Must the app send immediately without a transport handshake? | Yes | UDP can reduce startup time, though check for application-layer handshakes. |
| Are there multiple independent streams where loss on one should not block others? | Yes | Consider QUIC or a UDP datagram design with custom framing and policies. |
| Does the team lack resources to build ACKs, retransmissions, and congestion control? | Yes | TCP is usually simpler and safer for data needing reliability. |
| Can the network experience packet loss or congestion? | Yes | Whether choosing UDP or TCP, understand how the app reacts; UDP needs rate control on shared networks. |

Examples:

- **File transfer or data sync:** TCP fits because the app needs complete, ordered data. Choosing UDP requires a full reliable transfer protocol.
- **Live audio:** UDP often fits because an audio sample arriving too late is less valuable than a newer sample. The app still needs a jitter buffer, rate control, and packet loss concealment.
- **Continuous game state:** UDP can fit frequent state updates; critical operations like purchases or logins need proper confirmation mechanisms.
- **Web APIs:** TCP via HTTPS or HTTP/3 via QUIC are both practical choices. Measure the entire path and connection reuse behavior rather than just comparing UDP/TCP headers.

## 9. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| UDP is always faster than TCP because its header is smaller. | Headers are only a small piece; loss, congestion, RTT, application logic, and extra processing determine overall performance. |
| UDP has no handshake, so apps always start faster. | UDP has no transport handshake, yet applications may still need authentication, negotiation, or custom handshakes. |
| UDP sends faster, so useful throughput is always higher. | Sending beyond network capacity can raise packet loss and reduce useful data reaching the destination. |
| TCP is always slow because it retransmits. | On stable networks, tuned TCP stacks achieve high throughput and spare apps from building reliability. |
| UDP has no retransmission, so there is no packet-loss latency. | Applications needing complete data may retransmit themselves and wait for ACKs or timeouts. |
| QUIC proves raw UDP is reliable. | QUIC implements its own reliability, security, and congestion control on top of UDP. |
| Comparing Mbps alone tells you which protocol is better. | You must evaluate loss, jitter, latency, deadlines, CPU, and data actually received by the application. |

## 10. Key Takeaways

- UDP has an 8-byte header and no transport handshake, which can reduce overhead in certain scenarios.
- TCP has a minimum 20-byte header, a handshake, and reliability mechanisms; long-lived connections can be reused so the handshake is not paid per message.
- UDP does not automatically acknowledge, retransmit, order, or control congestion; applications needing those must implement them or use a higher-layer protocol.
- Packet loss, RTT, PMTU, data size, CPU, and buffering often impact performance far more than header size differences.
- TCP can experience head-of-line blocking within a single stream; UDP allows processing later datagrams if the app does not wait for old data.
- QUIC runs over UDP yet provides its own reliability, congestion control, and security; do not confuse QUIC with raw UDP.
- Fair benchmarking requires identical paths, identical loads, repeated runs, and metrics for throughput, loss, jitter, latency, and CPU.
- Choose a protocol based on reliability, ordering, deadlines, and implementation capabilities.

UDP is not inherently faster than TCP. UDP excels when a datagram model and loss-handling policy fit the application; TCP excels when complete, ordered data is required and you want to rely on OS-implemented reliability mechanisms. Measure under realistic conditions and account for the work the application must shoulder itself before deciding.
