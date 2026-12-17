# Common Misconceptions and How to Verify Them Experimentally

## Lesson Objectives

After this lesson, you will be able to:

- Recognize common false conclusions when working with TCP and UDP.
- Distinguish transport behavior from socket API and application behavior.
- Turn a claim into a measurable hypothesis with controlled conditions and falsification criteria.
- Design experiments to test framing, reliability, ordering, latency, throughput, congestion, and socket lifecycles.
- Use `iperf3`, `tc netem`, `tcpdump`, Wireshark, `ss`, and application logs to collect evidence.
- Interpret results accounting for NAT, firewalls, offloads, capture drops, clock offsets, and workloads.
- Avoid inferring causality from a single benchmark or an isolated signal.
- Document methodology, configurations, results, and limitations so others can reproduce the experiment.

## 1. Why Verify Experimentally Instead of Relying on Slogans?

TCP and UDP have different semantics, yet pithy slogans about them are easily over-interpreted. For instance, "TCP is reliable" does not mean a business transaction is guaranteed to have committed; "UDP is fast" does not mean every UDP app always has low latency; "connect succeeded" does not prove the remote application is ready.

A misconception often forms when someone observes an outcome in one environment and generalizes it to every workload. Loopback throughput does not represent WAN performance. A packet capture on the sender does not prove the receiver got the packets. A single timeout after idle does not prove NAT deleted the mapping.

Follow this process:

1. Write the claim under test as a falsifiable statement.
2. Identify which layer owns the mechanism: application, socket API, TCP/UDP, IP, NIC, or middlebox.
3. State the predicted observation if the claim holds.
4. Choose measurements that distinguish your hypothesis from competing causes.
5. Change only one primary factor at a time while preserving a baseline.
6. Repeat enough times, save raw outputs, and check variance.
7. Record both disconfirming evidence and measurement limitations.

~~~mermaid
flowchart TD
    A[Misconception or claim] --> B[Formulate testable hypothesis]
    B --> C[Identify mechanisms and variables to measure]
    C --> D[Establish baseline]
    D --> E[Vary one factor]
    E --> F[Collect metrics, logs, and packet captures]
    F --> G{Does result match prediction?}
    G -->|No| H[Reject or revise hypothesis]
    H --> B
    G -->|Yes| I[Repeat and test competing hypotheses]
    I --> J[Write conclusion with limitations]
~~~

## 2. Misconception: "Sending One Message over TCP Means the Receiver Reads One Message"

**Reality:** TCP provides an ordered byte stream. TCP does not preserve boundaries between `write()` calls at the sender. One write may split into multiple segments; multiple writes may coalesce in transit. A single `read()` on the receiver may return part of a message, multiple concatenated messages, or fewer bytes than requested.

For example, a client calls `write()` twice with `HELLO` and `WORLD`. The receiver might read `HELLOWORLD` in one call, or `HEL`, then `LOWO`, then `RLD`. Both behaviors conform completely to a TCP byte stream.

**How to verify:** write a client sending two back-to-back buffers and a server reading with small buffers. Log the byte count returned by every `read()`. Repeat across different buffer sizes and timings. Never use packet boundaries to infer application message boundaries.

Proper designs require framing, such as:

- Fixed-size records when all messages share the same length.
- Delimiters such as newlines for text with explicit escaping rules.
- Length-prefixing when payloads vary in size.

With length-prefixing, the server must read the full header, verify length lies within bounds, then read the full payload. Never allocate memory from an unvalidated length, and never assume one `recv()` returns a complete frame.

## 3. Misconception: "Sending a UDP Datagram Guarantees the Receiver Gets It"

**Reality:** UDP preserves datagram boundaries, yet offers no transport ACK, retransmission, or delivery guarantee. A successful `sendto()` typically means only that the OS accepted the datagram for transmission. Packets can still be lost, filtered, dropped in queues, duplicated, or reordered.

**How to verify:** embed an incrementing sequence number in the payload. Log datagrams sent by the sender, capture on both sender and receiver, and count sequence numbers actually read by the receiver process. Compare three numbers:

1. Datagrams the sender application attempted to send.
2. Datagrams observed at the sender capture point.
3. Datagrams observed at the receiver capture point and read by the receiver process.

If the sender capture shows packets missing from the receiver capture, packets may have dropped in transit or the receiver capture dropped them. If the receiver capture sees packets that the process failed to count, inspect the socket receive queue, bind address, buffers, scheduling, and parser.

A sequence gap only proves the receiver did not observe that sequence in the captured dataset. It does not by itself tell whether packets dropped at a router, NIC, kernel, or application.

## 4. Misconception: "TCP ACK Means the Application Processed the Request"

**Reality:** A TCP ACK confirms bytes were received by the TCP stack per TCP semantics. It does not confirm the process read those bytes, the parser understood the message, the database committed, or business logic succeeded.

For example, the server kernel may ACK an entire request and place the bytes in its receive buffer. If the server process is hung or worker queues are clogged, the application never reads the request. The client still sees ACKs while receiving no response.

**How to verify:** correlate packet captures against milestone logs:

- Client calls `write()` and bytes accepted.
- Server TCP stack ACKs the bytes.
- Server process calls `read()`/`recv()` and bytes returned.
- Parser completes the frame.
- Handler starts and finishes execution.
- Response is written to the socket and read by the client.

If ACKs advance without read logs, investigate server socket queues, event loops, thread pools, and process scheduling. If reads complete without responses, focus on the parser and application logic.

For side-effecting operations, use application acknowledgements or idempotency keys. Never infer transaction state from TCP ACKs.

## 5. Misconception: "UDP Is Always Faster Than TCP"

**Reality:** UDP has a smaller header and skips TCP handshakes, retransmissions, and ordered byte-stream delivery, yet application latency also depends on many other factors:

- Actual RTT and routing path.
- Queueing delay, congestion, and packet loss.
- Message size and packet rate.
- User-space and kernel processing costs.
- Pacing, batching, encryption, and serialization.
- Reliability or retry logic the application builds over UDP.
- NAT, firewall, and load balancer behavior.

A UDP app sending datagrams too fast can trigger loss and application-layer retries, finishing slower than TCP. A persistent TCP connection with steady congestion state can serve many requests more cheaply than creating new session state per datagram exchange.

**How to verify:** compare identical workloads under identical network conditions. Record p50/p95/p99 latency, received goodput, loss, retransmissions, CPU, packet rate, and application processing time. If the UDP protocol adds ACKs/retries, include that overhead. Never compare a TCP file transfer against fire-and-forget UDP and call it an apples-to-apples speed comparison.

## 6. Misconception: "TCP Is Always Slower Than UDP Because of the Handshake"

**Reality:** A TCP handshake adds cost when opening a new connection. However, applications can reuse persistent connections, use connection pools, or multiplex at the application layer, amortizing handshake cost across many requests.

UDP has no mandatory transport handshake, yet protocols often require application handshakes, authentication, path validation, key exchange, or request-response peer verification. QUIC runs over UDP while still performing handshakes and transport controls.

**How to verify:** measure two scenarios separately:

- A new connection per request.
- One persistent connection serving many requests.

Record DNS, TCP connect, TLS handshake, application handshake, request processing, and response times. For UDP, record discovery/authentication overhead where present. Compare across equal request counts and equal security requirements.

## 7. Misconception: "UDP Does Not Need Congestion Control"

**Reality:** UDP lacks TCP's built-in congestion control. Still, applications/protocols sending UDP over shared networks must pace rates and respond to congestion. Unbounded sending increases packet loss, queueing delay, and degrades competing traffic.

Common mechanisms at the application or higher-protocol layer:

- Pacing to prevent large bursts.
- Bitrate adaptation driven by feedback.
- Standardized or reviewed congestion controllers.
- Packet-rate and byte-rate caps.
- Backoff when feedback stops or loss climbs.

**How to verify:** run UDP at multiple target bitrates—such as 1, 5, 10, and 20 Mbit/s—in an isolated lab. Record send rate, receive rate, sequence gaps, jitter, queue drops, and latency. When raising send rate stops increasing receive rate while loss and latency climb, the path or receiver has hit its limit.

Never test UDP floods across the Internet or production networks. Run tests only in authorized labs with explicit duration and rate caps.

## 8. Misconception: "TCP Connection ESTABLISHED Means the Service Is Ready"

**Reality:** A TCP handshake can finish in the kernel before the application calls `accept()` or processes requests. When the endpoint is a proxy/load balancer, the frontend handshake can complete even if backends are down. TLS and application handshakes may also remain pending.

**How to verify:** separate connect, TLS, application greeting, authentication, and request phases. Use `curl -v`, `openssl s_client`, or a protocol-specific client to locate which phase stalls. On the server, cross-check listeners, accept logs, socket states, and application logs.

A successful `nc -vz host port` only checks TCP connect. It does not prove HTTP, TLS, authentication, or custom protocols work properly.

## 9. Misconception: "Ping Succeeding Means TCP/UDP Ports Work"

**Reality:** `ping` typically uses ICMP Echo. Firewalls can permit ICMP while blocking TCP ports, or block ICMP while permitting TCP/UDP services. Protocols have separate policies and processing paths.

**How to verify:**

- Use `ping` to check ICMP reachability where policy permits.
- Use `nc`/`ncat` or an appropriate client to test TCP ports.
- Use `curl`/`openssl s_client` to test HTTP/TLS at the application layer.
- Use a dedicated UDP client or `iperf3 -u` to send datagrams to the target port.
- Capture at both ends to verify packets reach the intended interface and process.

Never substitute ping results for protocol testing.

## 10. Misconception: "One `send()` Call Maps to One Packet on the Wire"

**Reality:** The socket API, TCP segmentation, buffering, Nagle's algorithm, offloads, and NICs determine how bytes are packetized. A single `send()` can produce multiple TCP segments, multiple `send()` calls can coalesce, and host captures can observe packets before or after offload steps.

For UDP, one datagram send maps to one UDP datagram when successful, yet IP fragmentation can still split it into multiple IP fragments on the wire. Datagrams exceeding effective MTU may fragment or be dropped by network policy.

**How to verify:** log application byte counts and capture at multiple points. For TCP, match by sequence ranges and payload lengths rather than counting `send()` calls. For UDP, correlate UDP length, IP fragmentation, and application datagram IDs.

## 11. Misconception: "A Packet Missing from a PCAP Was Lost on the Network"

**Reality:** A packet can be absent from a capture because:

- Capture filter was too narrow or wrong direction.
- Wrong interface or capture point was selected.
- Kernel/libpcap buffer overflowed.
- NIC/driver offload altered the observed packet shape.
- Traffic traversed a different logical interface, bridge, bond, or tunnel.
- Capture started after the packet passed.
- Asymmetric routing bypassed the capture point on the return path.

**How to verify:** check packet-drop stats when stopping `tcpdump`, capture at both ends, verify interfaces and filters, match sequence/message IDs, and inspect interface counters. To know definitively what crossed the wire, consider a TAP or SPAN at the appropriate location.

## 12. Misconception: "Bad Checksums in Captures Prove Packet Corruption"

**Reality:** Checksum offload can cause sender-side captures to show placeholder checksums before the NIC computes the real value. The NIC inserts the checksum after the capture hook. On the receiver, GRO/LRO can coalesce multiple segments prior to capture inspection.

**How to verify:** compare sender and receiver captures, inspect offload settings with `ethtool -k`, check NIC counters, and capture via TAP/SPAN if needed. Disable offloads only in labs or controlled test windows because doing so alters performance and CPU load.

Never disable offloads in production just to make captures look "clean" without assessing impact.

## 13. Misconception: "Half the RTT Equals One-Way Latency"

**Reality:** RTT combines forward transit, remote processing, and return transit. Paths can be asymmetric, and processing time can be significant. Thus, `RTT / 2` is at best a rough approximation under strong assumptions, not a measurement of one-way delay.

**How to verify:** to measure one-way delay, synchronize clocks on both hosts using NTP/PTP and record clock offsets and error bounds. Capture matching packets at both ends, correlate via sequence/message IDs, and adjust for clock skew. If clock sync is insufficient, measure RTT from a single host using a monotonic clock and document the limitation.

## 14. Misconception: "TCP Retransmissions Prove Network Packet Loss"

**Reality:** Retransmissions signal that TCP did not receive expected ACKs under required conditions; causes include lost data packets, lost ACKs, reordering, congestion, or incomplete capture visibility. A capture at one end alone may not reveal where loss occurred.

**How to verify:** capture at both ends, comparing sequence ranges, ACK/SACK, duplicate ACKs, RTOs, and interface counters. Verify capture drop counts before blaming the network.

If the sender retransmits yet the receiver capture shows the original segment, ACKs may have dropped or capture visibility/timestamps may be misleading. Inspect both data and ACK directions.

## 15. Misconception: "Large UDP Datagrams Only Add Minor Overhead"

**Reality:** Oversized datagrams can exceed MTU and trigger IP fragmentation. Losing a single fragment prevents reassembling the whole datagram. Firewalls and NATs handle fragments inconsistently, and some paths drop fragments outright. Fragmentation also raises processing cost and reduces reliability.

**How to verify:** test stepping payload sizes upward, capture IP fragmentation, and watch for ICMP Packet Too Big / Fragmentation Needed. Record interface MTUs and tunnel overhead. Keep payloads safely below path limits when protocols must operate reliably across the Internet.

Never adopt the theoretical maximum UDP payload as your default message size.

## 16. Misconception: "TCP Keepalive Verifies the Remote Application Is Healthy"

**Reality:** TCP keepalive checks reachability at the TCP layer. The peer's TCP stack can ACK probes even when the application process is hung or failing to handle requests. Default keepalive timers can also outlast middlebox idle timeouts.

**How to verify:** compare TCP keepalive against request/response application heartbeats. Record probes/ACKs in captures, heartbeat outcomes, and process health metrics. Choose intervals below the shortest known idle timeout with safety margin, accounting for packet rates and system load.

## 17. Misconception: "UDP `connect()` Creates a TCP-Like Connection"

**Reality:** On a UDP datagram socket, `connect()` sets a default peer for send/receive calls and may filter incoming datagrams to that peer. It sends no TCP SYN, runs no three-way handshake, and does not verify the peer exists.

**How to verify:** call `connect()` on a UDP socket targeting an address with no running service, then inspect syscalls and packet captures. Call success does not prove a remote process received anything. Send a datagram and require an application reply to verify the peer.

## 18. Misconception: "TCP `TIME_WAIT` Means Stuck or Broken Sockets"

**Reality:** `TIME_WAIT` is a normal TCP state after an endpoint performs an active close under standard protocol rules. It protects against delayed segments on the network and ensures the final ACK can be retransmitted if needed. Many `TIME_WAIT` sockets naturally appear in systems opening and closing high rates of short-lived connections.

**How to verify:** inspect TCP state distributions with `ss -tan`, measure connection open/close rates, and identify which endpoint actively closes. If counts strain resources, evaluate connection reuse, pooling, and workload patterns before changing kernel settings.

Never strip out `TIME_WAIT` or slash timers arbitrarily. First determine whether connection churn is truly causing ephemeral port or resource exhaustion.

## 19. Misconception: "Enlarging Socket Buffers Always Makes TCP Faster"

**Reality:** Undersized buffers bottleneck throughput on high-BDP paths, yet oversized buffers increase memory usage and queueing latency. If the application reads slowly, growing the receive buffer merely postpones queue saturation.

**How to verify:** measure throughput, RTT, receive windows, socket memory, and application read rates before and after buffer changes. Change one side at a time while holding RTT, loss, bandwidth, and concurrency constant. Use `ss -tinm` and host metrics to confirm whether buffers are truly the bottleneck.

## 20. Misconception: "More TCP Connections Always Increase Throughput"

**Reality:** Multiple parallel flows can achieve higher aggregate throughput than one flow when each flow holds independent congestion state or a single flow is RTT/window-bound. However, more flows also raise CPU, memory, connection state, and can starve competing traffic.

**How to verify:** run `iperf3` with `-P 1`, `-P 2`, and `-P 4` under identical conditions. Record aggregate throughput, per-flow throughput, retransmissions, CPU, RTT, and fairness. Compare against real application workloads before raising concurrency in production.

## 21. Misconception: "Disabling Nagle Always Reduces Latency"

**Reality:** Nagle's algorithm coalesces small writes to cut down tiny segments. Disabling Nagle via `TCP_NODELAY` can lower latency when applications perform multiple small writes needing immediate transmission, while also increasing packet rate and overhead. Peer delayed ACKs and application write patterns also shape the result.

**How to verify:** create a workload with small writes, toggle `TCP_NODELAY` on/off, and record p50/p95/p99 latency, packet counts, throughput, and CPU. Keep server, RTT, and message patterns identical. Never tune based on one capture or a single run.

## 22. Misconception: "A Successful TCP Handshake Proves MTU Is Correct"

**Reality:** SYN and SYN-ACK packets are small. Large payloads can hit MTU/PMTUD failures despite a clean handshake. If required ICMP messages are blocked, Path MTU Discovery fails and connections stall at certain payload sizes.

**How to verify:** send progressively larger payloads, check MSS in SYN, interface/tunnel MTUs, retransmissions, and ICMP Packet Too Big / Fragmentation Needed. Capture on both sides of the suspected link. Never infer MTU health from a small ping.

## 23. Misconception: "One Benchmark Run Is Enough to Conclude"

**Reality:** Throughput and latency fluctuate with CPU scheduling, background traffic, caches, warm-up, congestion, queues, and VM scheduling. Any single run can be an outlier.

**How to verify:**

1. Run baselines multiple times under identical conditions.
2. Record duration, warm-up, payload, flow count, and direction.
3. Save raw outputs and captures.
4. Compare medians, percentiles, and spread.
5. Repeat after every configuration change.
6. Report failed runs rather than silently discarding them.

## 24. Designing a Lab to Test Misconceptions

A safe lab can use two Linux network namespaces linked by a veth pair or two VMs. Example topology:

~~~mermaid
flowchart LR
    C[Client namespace<br/>192.0.2.10] <-->|veth pair| S[Server namespace<br/>192.0.2.20]
    C --> PC[Capture sender]
    S --> PR[Capture receiver]
~~~

The `192.0.2.0/24` addresses are reserved for documentation. Substitute non-conflicting private ranges in a real lab. Confirm interfaces and namespaces before running modifying commands.

Start the `iperf3` server:

~~~bash
iperf3 -s -B 192.0.2.20 -p 5201
~~~

Run a TCP baseline:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 20 -O 3 -i 1
~~~

Run UDP at a target bitrate:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -l 1200 -t 20
~~~

Example adding 20 ms egress delay on the client:

~~~bash
sudo tc qdisc replace dev veth-c root netem delay 20ms
~~~

Example injecting 0.1% loss:

~~~bash
sudo tc qdisc replace dev veth-c root netem loss 0.1%
~~~

Remove impairments after testing:

~~~bash
sudo tc qdisc del dev veth-c root
~~~

`tc` commands affect egress traffic on the selected interface. To simulate impairments in both directions, configure egress on both endpoints or apply shaping on a router namespace. Run only in isolated labs; never attach qdiscs to production interfaces.

## 25. Experiment Table: Claims, Measurements, and Valid Conclusions

| Claim to verify | Test | Metrics to record | Valid conclusion |
|---|---|---|---|
| TCP `write`/`read` preserves message boundaries | Send multiple writes, read with small buffers | Bytes per read, framing outcome | TCP is a byte stream; applications must frame. |
| UDP always delivers datagrams | Send incrementing sequences across bitrates | Sent/received sequences, socket drops, pcap | Quantifies loss under lab conditions; does not generalize to all networks. |
| UDP is faster than TCP | Same workload, measure both transports | Latency percentiles, goodput, CPU, loss | Comparison holds only for that workload and test setup. |
| TCP ACK means request was processed | Correlate capture with read/handler logs | ACKs, bytes read, handler timing | Separates transport receipt from application processing. |
| TCP connect proves service health | Test connect, TLS, and request separately | Duration per stage, errors | Identifies which layer actually works. |
| Packets missing from pcap dropped on network | Capture both ends, check drop counters | Packet IDs, pcap drops, interface counters | Pinpoints visibility gaps; further evidence needed to prove wire loss. |
| Bigger buffers always raise throughput | Step buffer sizes one at a time | Throughput, RTT, `rwnd`, memory | Determines whether buffers bottlenecked this workload. |
| More flows are always better | Compare `iperf3 -P 1/2/4` | Total/per-flow rate, CPU, fairness | Measures concurrency impact under specific conditions. |

## 26. How to Record Experiment Results

Each run should save these fields:

~~~text
Experiment ID:
Hypothesis:
Expected observation:
Falsification condition:
Date/time UTC:
Topology and endpoints:
OS/kernel/tool versions:
TCP congestion control:
RTT / jitter / loss / bandwidth cap:
Payload size / message pattern:
Flow count / concurrency:
Warm-up / duration / repetitions:
Latency p50 / p95 / p99:
Throughput / goodput:
Retransmissions / sequence gaps:
CPU / socket queues / interface drops:
Capture files and capture-drop counters:
Observed result:
Limitations and alternative explanations:
Conclusion and confidence:
~~~

Never fill in fabricated numbers as if measured. When using `iperf3` output, retain raw files and note exact version, command line, and endpoints. When using PCAPs, note interface, filter, timestamp type, and capture position.

## 27. Avoiding Methodological Mistakes During Testing

- **Changing multiple variables at once:** makes it impossible to tell which change shifted results. Vary one primary factor at a time.
- **No baseline:** leaves no reference for whether post-change results differ from normal.
- **Running only once:** easily skewed by random noise. Repeat and report variance.
- **Unequal workloads:** comparing mismatched payloads, durations, or concurrency yields invalid conclusions.
- **Observing only one end:** makes it hard to separate in-transit loss from capture/process drops at the other endpoint.
- **Ignoring capture drops:** risks mistaking tool drops for network packet loss.
- **Forgetting to clean up qdiscs:** leftover impairments taint subsequent baselines.
- **Unsynchronized clocks:** timestamps across hosts can invert order or skew one-way delay.
- **Ignoring CPU and application overhead:** low throughput is not always caused by transport or link limits.
- **Over-generalizing:** lab results hold only under the documented conditions.

## 28. Common Misconceptions — Summary

| Misconception | Accurate understanding |
|---|---|
| One `write()` maps to one `read()` | TCP is a byte stream; framing is required. |
| UDP datagrams always arrive | UDP has no default delivery guarantee. |
| TCP ACK confirms business work | ACK only confirms bytes at transport. |
| UDP is always faster than TCP | Performance depends on workload and network conditions. |
| UDP needs no congestion control | UDP applications must pace traffic and react to congestion. |
| TCP ESTABLISHED means the app is healthy | TLS/application handshakes and processes may not be ready. |
| Successful ping means ports are open | ICMP and TCP/UDP services are distinct checks. |
| One `send()` equals one packet | Buffering, segmentation, and offloads alter packetization. |
| Missing packet in pcap means network loss | Capture filters, drops, or wrong interfaces can omit packets. |
| `RTT/2` is one-way delay | Requires clock sync and accounting for path asymmetry. |
| Retransmissions prove data packet loss | ACK loss, reordering, and capture visibility must also be checked. |
| Larger UDP payloads are always more efficient | Fragmentation and MTU issues can lower reliability. |
| TCP keepalive checks app health | It only probes reachability at the TCP layer. |
| UDP `connect()` runs a handshake | It sets a default peer in the socket API with no TCP handshake. |
| `TIME_WAIT` is an error | It is a normal post-close TCP state. |
| Bigger buffers are always better | Oversized buffers increase memory and queueing latency. |
| More flows are always faster | Can boost throughput while raising resource cost and hurting fairness. |
| Disabling Nagle is always better | Measure latency, packet rate, and throughput for your workload. |
| Handshake proves MTU is fine | Large payloads can still hit PMTUD black holes. |
| One benchmark settles it | Repeat runs under consistent comparison conditions. |

## Key Takeaways

Do not turn TCP or UDP traits into universal slogans applied blindly to every system. TCP provides a reliable, ordered byte stream without confirming business operations; UDP preserves datagram boundaries without guaranteeing delivery and still needs congestion control in upper-layer protocols. Socket APIs, framing, buffering, offloads, NAT, and application code all shape what you observe. Convert every claim into a hypothesis with predictions and falsification conditions. Establish a baseline, change one variable, measure at both ends, check capture drops, and repeat. Report findings strictly within the scope of your workload, topology, and tools, separating observed facts from inferred root causes.
