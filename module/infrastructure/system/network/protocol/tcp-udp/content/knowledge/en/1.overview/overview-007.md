# Packet Loss, Duplication, and Reordering on the Wire

As data travels across a network, packets may fail to reach the destination, arrive multiple times, or arrive in an order different from when they were sent. These three phenomena directly affect application quality, yet TCP and UDP handle them in different ways.

In the NETWORK_PROTOCOL_TCP_UDP module, we treat TCP as a connection-oriented byte-stream protocol and UDP as a protocol that transfers independent datagrams. TCP uses sequence numbers, ACKs, and retransmission to deliver a reliable, ordered byte stream to the application. UDP preserves individual datagram boundaries without natively guaranteeing that a datagram arrives, arrives only once, or arrives in order. Understanding these differences helps in selecting protocols and diagnosing issues properly.

## 1. Distinguishing Packets Across Layers

In networking discussions, the word "packet" is often used generically, even though data has specific names at each layer:

- At the transport layer, TCP divides the byte stream into TCP segments; UDP sends individual UDP datagrams.
- At the network layer, IP encapsulates transport data in IP packets.
- At the link layer, Ethernet or Wi-Fi transfers data in frames.

An IP packet can be dropped, duplicated, or delayed in transit. Those events can affect the TCP segment or UDP datagram inside. Therefore, when reading logs or analyzing captures, clarify whether you mean a frame, an IP packet, or a TCP/UDP data unit.

IP provides a best-effort packet delivery service: the network attempts to forward packets but does not guarantee delivery, ordering, or duplicate elimination in all scenarios. TCP adds mechanisms to build a reliable byte stream on top of this service. UDP retains a simple datagram model and lets the application decide whether additional handling is needed.

## 2. Packet Loss

Packet loss occurs when a transmitted packet fails to reach the receiving endpoint. Common causes include:

- Full queues on a router, switch, or network device causing the device to drop packets.
- Wireless interference, weak signal, or bit errors on the link.
- Faulty network ports, cables, NIC buffers, or intermediate devices.
- QoS policies, policing, or firewall filters actively dropping traffic.
- Route changes or unsuitable MTU preventing certain packets from passing.
- Overloaded sender or receiver hosts failing to process traffic in time or dropping packets in buffers.

Packet loss is not always caused by network congestion. Radio interference, hardware faults, MTU misconfiguration, and endpoint overload can produce similar symptoms.

### How TCP Reacts to Packet Loss

TCP numbers bytes in the data stream. ACKs typically acknowledge cumulatively: the ACK number indicates the next byte the receiver is expecting. When a segment is missing, the receiver cannot deliver the bytes after that gap to the application as a contiguous, ordered stream.

For example, the sender transmits segments A, B, C, and D. If B is lost while C and D arrive, the receiver can buffer C and D while continuing to ACK the first missing byte number. Once the sender receives enough signals indicating a gap, TCP can retransmit the missing data. After receiving the missing portion, the receiver reassembles the stream and delivers data to the application in order.

TCP has several mechanisms to detect and recover from data loss:

- **Retransmission timeout (RTO):** if an ACK does not arrive within a timeout calculated from RTT estimates and RTT variance, the sender retransmits unacknowledged data.
- **Fast retransmit:** multiple duplicate ACKs for the same next byte number can indicate an earlier segment was lost. TCP can retransmit early instead of waiting for RTO.
- **Selective Acknowledgment (SACK):** when supported and negotiated by both ends, SACK allows the receiver to report out-of-order data ranges received beyond the gap. This helps the sender identify the exact missing parts to retransmit.

When packet loss signals congestion, TCP's congestion control typically reduces the sending rate or congestion window and adapts according to the active algorithm. This helps avoid further overloading network queues. However, packet loss due to wireless errors or link faults can also trigger TCP's reaction even when congestion is not the cause.

### How UDP Reacts to Packet Loss

UDP has no ACKs, retransmission timers, or protocol-level datagram loss recovery. If a datagram is lost, the receiving application is not automatically notified by UDP which datagram disappeared. The application can detect missing data if it embeds its own sequence numbers or timing information into messages.

This fits real-time applications such as voice, video conferencing, or online games. An expired video frame or audio sample may no longer be useful; waiting for retransmission can worsen the experience more than skipping the missing data. Conversely, applications transferring files or critical commands over UDP must build their own ACKs, timeouts, retransmissions, and integrity checks at the application layer, or choose another protocol with those guarantees built in.

Note: the UDP checksum can help detect corrupted datagrams, but the checksum does not recover data or request datagram retransmission.

## 3. Duplicate Packets

Duplicate packets occur when the receiver observes the same data or message more than once. Network-level duplication must be distinguished from an application actively retrying a request.

Situations that can produce duplicates include:

- A device or network path forwarding the same datagram multiple times due to a bug or abnormal behavior.
- An application not receiving a timely response and resending the request when the first request was actually processed.
- Retry mechanisms at the application or middleware layer reissuing an operation after a timeout.
- A TCP retransmission appearing in a capture as a repeated segment; byte sequence numbers must be compared to distinguish it from new application data.

### How TCP Eliminates Duplicate Received Data

TCP uses byte sequence numbers to determine data position in the stream. If a segment contains a byte range the receiver has already received, TCP identifies the overlap and does not deliver those bytes to the application a second time. ACKs continue reflecting the next expected byte position. Thus, a TCP application sees an ordered byte stream rather than seeing duplicate segments as new messages.

This does not mean an application business operation is guaranteed to execute only once. For example, a client sends a payment request over TCP; the server finishes processing it, but the response is lost because the connection drops. The client may reconnect and send the request again. Because this is a new application-level request, TCP cannot know that the previous business operation already completed.

For operations with side effects such as payments, order creation, or data writes, applications need idempotent design or a unique request identifier (idempotency key) so the server recognizes retries and avoids executing the side effect twice.

### UDP and Duplicate Handling

UDP delivers datagrams to the application as separate units and provides no message-level deduplication. If an application receives two identical datagrams, it must decide whether they are two valid messages or a duplicated message.

A common approach is including a session ID and sequence number or message ID in the payload. The receiver maintains a small window of processed IDs; if it sees an ID already in the window, the application discards the duplicate. For write operations, this mechanism must be paired with persisting processing state long enough and handling server restarts safely.

One should not compare the entire payload alone to detect duplicates: two legitimate messages can have identical content. A unique identifier generated per operation is far more reliable.

## 4. Out-of-Order Packets (Packet Reordering)

Reordering happens when packets sent earlier arrive after packets sent later. For example, the sender transmits A, B, C, but the receiver observes B, C, A.

This phenomenon can appear when:

- Packets traverse different network paths, such as multipath routing or load balancing.
- The path changes while a connection is active.
- Queues on intermediate devices have varying delays.
- One packet is delayed by link-layer retransmission while subsequent packets continue forward.
- Traffic is treated differently due to QoS or priority levels.

### TCP Preserves Order for the Application

TCP numbers bytes and delivers data to the application in byte order. If a segment carrying later bytes arrives before a segment carrying earlier bytes, TCP can hold the early arrival in an out-of-order buffer. Once the gap is filled, the byte stream is reassembled and delivered in exact order.

In return, subsequent data may have to wait for missing data. This waiting phenomenon is commonly called **head-of-line blocking** within a TCP stream: even though later bytes have arrived, the application cannot read past the preceding gap. If packet loss persists, application latency increases due to waiting for loss detection and retransmission.

Duplicate ACKs and SACK help the sender recognize out-of-order arrivals and identify which ranges are already present. However, noticing an out-of-order packet does not automatically mean a packet was lost; a delayed packet might arrive shortly afterward. TCP must combine ACK info, SACK info, and timers to decide recovery actions.

### UDP Leaves Ordering to the Application

UDP does not reorder datagrams before delivering them to the application. If the application needs ordering, it must embed sequence numbers or timestamps into the payload, then use a bounded-time reordering buffer. When a datagram arrives past its playback deadline, the application can discard it to keep latency low.

For live voice or video, a short reordering buffer can absorb packets that are only slightly delayed. Waiting too long increases latency and makes stale data useless. For online games, applications can use timestamps and latest state to discard outdated updates. For transfers requiring completeness, the application must pair ordering with acknowledgments and retransmission.

## 5. Comparing How TCP and UDP Handle the Three Phenomena

| Phenomenon | TCP | UDP |
|---|---|---|
| Packet loss | Detected via ACKs, timers, and recovery mechanisms; can retransmit. | Not automatically detected or retransmitted at the UDP layer; application handles as needed. |
| Duplicate packets | Uses byte sequence numbers to discard already-received data without delivering duplicate bytes to the application. | No message-level deduplication; application identifies duplicates if needed. |
| Reordering | Buffers out-of-order data and delivers an ordered byte stream. | Delivers datagrams in arrival order; application reorders if needed. |
| Latency impact | Retransmission and waiting to fill gaps can increase latency. | Can skip missing or late data to reduce wait time. |
| Data unit | Byte stream; per-send boundaries are not preserved. | Independent datagrams; datagram boundaries are preserved. |

One should not conclude that UDP is always faster than TCP. UDP has fewer built-in mechanisms, yet actual latency depends on send size and frequency, network quality, application processing, congestion control, and whether the application has to retransmit itself. A UDP application building its own ACKs and retries can become complex and suffer high latency. Conversely, TCP is usually the right choice when an application needs a complete, ordered data stream.

## 6. Observing and Troubleshooting

When investigating packet loss, duplicates, or reordering, identify where the phenomenon occurs and how it affects the application. A single measurement is rarely enough to conclude a root cause.

### Capturing Packets at Both Ends

Whenever possible, capture packets simultaneously on the sender and receiver. Comparing both captures reveals whether packets left the sender without appearing at the receiver, or whether packets arrived while the application processed them slowly. Synchronizing clocks on both hosts makes correlation easier.

Example on Linux:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/transport.pcap 'tcp or udp'
~~~

Open the PCAP file in Wireshark to inspect TCP flows, sequence numbers, ACKs, retransmissions, and packet order. Useful display filters include:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
udp
~~~

Wireshark's analysis labels are inferred from what the tool observes. For example, "previous segment not captured" or "lost segment" can appear when the capture point missed a packet, not necessarily because the packet was lost on the network. High CPU load, an undersized capture buffer, or capturing at an unsuitable point can cause missing packets in a trace. When drawing conclusions, cross-check captures at both ends and OS counters.

### Checking the Path and Transmission Quality

Ping and MTR help inspect latency and probe-reply loss along the path:

~~~bash
ping example.com
mtr -rwzc 100 example.com
~~~

However, intermediate routers may rate-limit or drop ICMP packets used for probe replies while still forwarding normal application traffic. Probe loss at one hop while later hops and the destination respond steadily is insufficient to conclude forwarded data is being dropped at that hop. Pay attention to whether the issue persists all the way to the destination.

`iperf3` can generate controlled test traffic. Run the server on the receiving host:

~~~bash
iperf3 -s
~~~

From the sender, test UDP:

~~~bash
iperf3 -c 192.0.2.10 -u -b 5M -t 30
~~~

Replace the example address with your test server's address. UDP results from `iperf3` provide metrics such as bitrate, jitter, and lost datagram percentage during the test. You can compare with a TCP test:

~~~bash
iperf3 -c 192.0.2.10 -t 30
~~~

Only run tests in authorized environments and at authorized load levels. Results depend on test duration, send rate, datagram size, intermediate devices, and background load; a short test does not represent all times of day.

### Symptoms and Interpretation Table

| Observed Symptom | Possibilities to Check | What to Verify |
|---|---|---|
| Increasing TCP retransmissions | Data loss, congestion, link errors, or lost ACK packets. | Compare dual-end captures, RTT, interface load, and NIC error counters. |
| Many duplicate ACKs or SACK reporting later ranges | A gap in the stream or out-of-order arrivals. | Check whether the missing packet arrives late and whether retransmission follows. |
| TCP out-of-order | Packets arrived in a different order than sent or capture recorded a different order. | Compare timestamps and captures at both ends before concluding. |
| UDP application reports missing sequence numbers | Datagrams dropped, filtered, or application discarded data. | Compare sequence numbers at sender, receiver, and socket/interface counters. |
| UDP application receives the same message ID multiple times | Network duplication or application-layer retries. | Correlate request IDs, send timestamps, and server-side processing logs. |
| Ping loses replies while application stays stable | ICMP is filtered or rate-limited. | Verify using real application traffic and measurements at the destination. |

A single capture point can also mislead. For instance, if the sender records transmitting a segment while the receiver does not record it, the packet may have been lost in transit. If both ends record the packet arriving yet the application is still missing data, inspect the socket, receive queue, application buffers, and processing logic.

## 7. Choosing Appropriate Application-Layer Handling

With TCP, applications typically receive a continuous byte stream and let TCP handle packet loss, transport-layer duplication, and ordering. Applications still need to handle connection errors, business timeouts, and cases where it is uncertain whether the server executed the operation.

With UDP, explicitly decide which guarantees the application needs:

- If losing a datagram is harmless, skip it and proceed with the newest data.
- If ordering is needed, attach sequence numbers or timestamps and use a time-bounded reordering buffer.
- If deduplication is needed, attach unique message IDs and track processed IDs over an appropriate window.
- If reliable delivery is needed, design ACKs, timeouts, bounded retries, and rate control. Consider selective retransmission rather than resending everything.
- If messages have an expiration time, do not retransmit stale data merely to achieve a higher delivery ratio.
- If the application sends at high rates, implement pacing and appropriate congestion control to avoid congesting the link itself.

These mechanisms make UDP applications more complex. Do not build a custom reliable protocol from scratch if a proven protocol or library meets your requirements. For example, QUIC runs over UDP yet implements reliable delivery, congestion control, and multiplexing at the QUIC layer; that does not mean raw UDP provides those features itself.

## 8. Practical Scenarios

**Unusually slow TCP file download:** the user observes falling speed and rising completion time. Captures show frequent retransmissions alongside rising RTT. Check congestion and queues along the path, port or Wi-Fi errors, as well as receiver load. TCP is trying to recover missing data and may reduce its sending rate upon seeing congestion signals.

**Stuttering UDP voice call:** the application observes jumping datagram sequence numbers and rising jitter. Waiting too long for retransmission renders late audio useless. The application can use a short jitter buffer, conceal missing audio segments, and prioritize newer samples. Also inspect Wi-Fi quality, load levels, and QoS policies.

**UDP request processed twice:** the client times out and retries the request when the server already completed the first request, though the reply failed to reach the client. The server must recognize the request ID to return the cached result or ignore the duplicate execution rather than executing the action again.

**TCP with many out-of-order packets:** this can result from multipath routing or a delayed packet. If the late packet arrives before timeout, TCP can reassemble the stream without retransmitting. If the gap is not filled, TCP recovers via retransmission. Thus, seeing out-of-order packets alone is not enough to conclude packet loss.

## 9. Key Takeaways

- Packet loss means data fails to reach the receiving endpoint; causes can lie in the network or at the endpoints.
- Duplicate packets can stem from network behavior or application retries. TCP removes duplicate bytes using sequence numbers, while UDP leaves duplicate handling to the application.
- Reordering means packets arrive in a different order than sent. TCP preserves byte-stream order for the application; UDP delivers datagrams in arrival order.
- ACKs, retransmission, RTO, and SACK help TCP recover data, though they can add latency. UDP does not natively provide these mechanisms.
- Congestion control and flow control are two different things: congestion control protects the network, whereas flow control prevents the sender from overflowing the receiver's buffer.
- When troubleshooting, combine dual-end captures, OS counters, path measurements, and application metrics. Never infer end-to-end packet loss solely from a single ping or a Wireshark analysis label.

Once you determine whether the application needs complete, ordered data or rapid response with the latest data, you can choose TCP, UDP, or an appropriate upper-layer protocol and place the right recovery mechanisms for each data type.
