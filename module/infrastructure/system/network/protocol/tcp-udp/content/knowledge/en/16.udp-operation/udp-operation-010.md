# UDP Does Not Perform Flow Control or Congestion Control

UDP sends each datagram independently and provides very few transport-layer mechanisms. UDP establishes no connections, assigns no datagram sequence numbers, sends no ACKs, performs no retransmission of lost data, and advertises no receive window to the sender. Therefore, **UDP has no built-in flow control or congestion control like TCP**.

That does not absolve UDP applications of responsibility when sending too fast. If an application generates datagrams faster than the receiving host can process them, receive buffers can fill up and datagrams get dropped. If multiple applications push too much data onto a link, network queues can build up, packets get dropped, and latency rises. Networked UDP applications must choose suitable send rates themselves and add feedback when their requirements demand flow or congestion control.

This lesson distinguishes flow control from congestion control, explains what happens when UDP exceeds receive capacity, and presents application-layer mechanisms that can be added for safe UDP usage.

## 1. What Does UDP Provide and What Does It Omit?

UDP is a connectionless transport protocol. Each send creates a datagram with its own boundary; the receiver reads one datagram at a time. UDP maintains no TCP-style connection state and negotiates no flow-control parameters during a handshake.

UDP provides:

- Multiplexing and demultiplexing by source/destination port.
- Datagram boundaries preserved at the UDP layer.
- A Length field specifying the length of the UDP header plus data.
- A Checksum for error checking when checksums are used per IPv4/IPv6 rules.

UDP does not automatically provide:

- ACKs confirming a datagram arrived.
- Sequence numbers for ordering datagrams.
- Retransmission when datagrams are lost.
- Flow control between sender and receiver.
- Congestion control to adapt rate to network conditions.
- Guarantees of datagram delivery, deduplication, or delivery deadlines.

| Property | TCP | UDP |
|---|---|---|
| Transmission model | Connection-oriented byte stream | Independent datagrams |
| Ordering | TCP delivers bytes in order | UDP does not order datagrams |
| ACK | Yes | None at the UDP layer |
| Retransmission | TCP automatically retransmits unacknowledged data | Application or upper protocol decides |
| Flow control | Has receive window (`rwnd`) | No built-in receive window |
| Congestion control | Algorithms at the TCP layer | No built-in algorithm in UDP |
| Message boundaries | Application must frame the byte stream itself | Each UDP send creates one datagram |

UDP's minimalism lets applications choose how to handle latency, data loss, and message sizes. In return, applications must add whatever guarantees their business requirements need.

## 2. What Is Flow Control?

**Flow control** protects the receiver from being sent data faster than it can accept and process. The core concern is receiver capacity, such as:

- Available receive buffer space.
- Speed at which the application reads the socket.
- Capacity to decode or process datagrams.
- Process memory and queue limits.

In TCP, the receiver advertises a receive window (`rwnd`) to inform the sender how much additional data it can accept. The sender caps in-flight data based on the receive window and congestion window.

UDP has no field equivalent to `rwnd`. The sender does not automatically know how much space remains in the peer's receive buffer and receives no standard UDP-layer notice when the receiving application is overloaded.

## 3. What Happens When UDP Sends Faster Than the Receiver Reads?

Suppose an application sends 20,000 datagrams per second, while the receiving application can only process 12,000 datagrams per second. Without throttling or queue limits, waiting datagrams will steadily pile up.

~~~text
Sender: 20,000 datagrams/sec
              |
              v
       +----------------+
       | Receive buffer |  <-- queue grows steadily
       +----------------+
              |
              v
Receiver: 12,000 datagrams/sec

Gap: 8,000 datagrams/sec
~~~

Once the kernel buffer or queue fills up, subsequent incoming datagrams can be discarded. UDP sends no flow-control message back to the sender asking it to slow down. The receiving application may observe sequence gaps if the application protocol numbers datagrams; without sequence numbers, it may simply see less data arriving than expected.

Bottlenecks can arise at multiple places:

- Kernel socket receive buffer.
- Application process processing queue.
- CPU unable to decode or process datagrams fast enough.
- Application-imposed memory or queue limits.
- Intermediate network devices or NIC interface queues.

Increasing the receive buffer can absorb short bursts, but it does not solve a sustained state where arrival rate always exceeds processing rate. In that case, the queue merely fills more slowly and latency can climb before datagrams are dropped.

## 4. Socket Buffers Are Not End-to-End Flow Control

Operating systems provide send buffers and receive buffers for UDP sockets. These buffers manage data locally between the application and the kernel; they are not an end-to-end flow-control mechanism.

For example:

- A successful `sendto()` usually only means the datagram was accepted locally for transmission. It does not confirm the peer received or processed the datagram.
- If the send buffer or local resources are insufficient, the send call can fail or return an error depending on API and socket mode.
- The receive buffer can hold datagrams waiting for the application to read.
- If the receive buffer fills, the kernel can drop newly arriving datagrams.
- UDP does not automatically notify the sender that the receiver's buffer is full.

Therefore, enlarging socket buffers only tunes local buffering capacity. It does not inform the sender of a safe send rate toward the peer and does not replace an application-layer feedback protocol.

## 5. What Is Congestion Control?

**Congestion control** protects the network from offered load exceeding the forwarding capacity of links and routers. It focuses on path conditions, not just the capacity of one specific receiving application.

When multiple sources push data into a bottleneck simultaneously:

- Router queues can grow long.
- Queueing delay and RTT increase.
- Buffers can fill and drop packets.
- Other flows sharing the link are impacted.
- Retransmission traffic can worsen overall load.

TCP tracks ACKs, loss, RTT, and potentially ECN to adjust its congestion window (`cwnd`). UDP has no ACKs, `cwnd`, or built-in congestion control algorithms. A UDP application sending at a fixed rate can keep injecting traffic into the network even while packet loss and latency rise.

This is especially important for applications running over the Internet. UDP applications must design suitable rate-control mechanisms to avoid hogging capacity and harming competing flows.

## 6. Comparing Flow Control and Congestion Control

The two concepts are often mentioned together, yet they solve two distinct problems:

| Criterion | Flow Control | Congestion Control |
|---|---|---|
| Who does it protect? | The receiver | The network and flows sharing the network |
| Core question | How much more data can the receiver accept? | What send rate can the path sustain? |
| Typical signals | Free buffer space, credits, or receive window | Loss, RTT, ECN, throughput, and network feedback |
| Scope | Sender to receiver | Sender adapting to the path |
| TCP example | `rwnd` | `cwnd` |
| Built into UDP? | No | No |

A receiver may have abundant free memory while the network path is congested. Conversely, the network may have spare capacity while the receiving application is overloaded. UDP applications must distinguish these two scenarios separately if they need robust control.

~~~mermaid
flowchart TD
    A[UDP app generates datagram] --> B{Receiver still able to process?}
    B -->|No| C[App-layer flow control: slow down or pause sending]
    B -->|Yes| D{Network showing congestion signs?}
    D -->|Yes| E[Congestion control: reduce rate/pacing]
    D -->|No| F[Continue sending within limits]
    C --> G[Monitor credits or buffers]
    E --> H[Monitor loss, RTT, ECN]
    G --> A
    H --> A
    F --> A
~~~

## 7. Adding Flow Control at the Application Layer

If an application needs to protect the receiver, it can define a custom feedback protocol. Common design patterns include:

### Credit-Based Flow Control

The receiver grants the sender a number of credits representing how many bytes or datagrams the sender is allowed to transmit before receiving fresh credits.

Example:

1. The receiver announces `credit = 32`, meaning the sender may send up to 32 datagrams in the current batch.
2. The sender transmits up to its allotted datagrams.
3. The receiver reads and processes data, then grants additional credits.
4. If the receiver is busy, it grants fewer credits or temporarily grants none.

Credits require rules for units, expiration, and handling duplicate messages. If a credit message is lost, the sender could stall indefinitely; the protocol needs timeouts, queries, or re-grant mechanisms.

### Window-Based Flow Control

The receiver advertises an application window, such as `app_window = 64 KB`. The sender only sends more data within the unacknowledged window limit. The receiver advances the window as the application frees buffer space.

This mirrors TCP's receive-window idea, implemented inside UDP application payloads or control messages.

### Pause/Resume

The receiver can send a `PAUSE` message when its queue nears full and `RESUME` once space opens. This is simple, yet must handle lost, delayed, or out-of-order control messages. Use timeouts and bounded states so the sender never stays paused forever.

### Queue Bounds

The receiving application should set clear limits on internal queues. When limits are exceeded, decide which datagrams to keep, drop, or prioritize. An unbounded queue can turn overload into uncontrolled memory consumption and ever-growing latency.

## 8. Adding Congestion Control at the Application Layer

UDP applications need to adapt to network capacity. Designs typically combine multiple signals:

- **Packet loss:** application sequence numbers or feedback indicate datagrams were lost.
- **RTT:** time from sending a probe/datagram to receiving the matching reply.
- **ECN:** if supported end-to-end, congestion marks can be reflected via protocol mechanisms.
- **Throughput/goodput:** useful data actually reaching the peer.
- **Queueing delay:** rising latency under increasing load can signal growing queues.

A simple controller can reduce rate when loss or RTT rises persistently and increase gradually when the network is stable. AIMD is a conceptual example: increase rate in small steps under good conditions and reduce proportionally upon congestion signals. Real algorithms must be designed and validated per application type; never apply arbitrary thresholds blindly across all networks.

### Pacing

Instead of transmitting a large burst immediately, the sender can spread datagrams evenly over time (*pacing*). Pacing reduces burstiness and prevents network queues from spiking abruptly.

For example, if an application needs to send 100 datagrams in one second, it can space them evenly at roughly one datagram every 10 ms rather than blasting all 100 at once. The target rate must still adapt to network feedback and receiver capacity.

### Rate Limiting

Applications can enforce a maximum rate in bytes/sec or datagrams/sec. Token bucket is a popular technique allowing brief bursts while capping average rate:

- Tokens are generated at a configured rate.
- Each datagram consumes tokens proportional to its size or send cost.
- If insufficient tokens remain, the application waits, slows down, or drops data per policy.
- Bucket capacity bounds the maximum burst.

Static rate limits protect resources, yet do not adapt to changing network capacity on their own. For Internet traffic, combine feedback with adaptive congestion control policies.

## 9. Application-Layer Sequence Numbers and ACKs

UDP has no sequence numbers or ACKs in its header. If an application needs to detect datagram loss or reorder data, it can place its own sequence number inside the payload.

Example application frame:

~~~text
+----------------+----------------+----------------------+
| Message ID     | Sequence No.   | Application payload  |
| 32 bits        | 32 bits        | Variable length      |
+----------------+----------------+----------------------+
~~~

The receiver can use sequence numbers to:

- Detect gaps in the datagram stream.
- Identify out-of-order datagrams.
- Discard duplicate messages if the protocol requires it.
- Estimate loss rate over an interval.

If acknowledgment is needed, the receiver can send application ACKs containing received sequence numbers or ranges. The sender can use timeouts to decide on retransmissions, while considering whether late data remains useful.

Application ACKs do not turn UDP into TCP. They only provide a custom mechanism for an application protocol; the application must still handle buffers, timeouts, retransmissions, deduplication, congestion control, and security itself.

## 10. Should Every Lost Datagram Be Retransmitted?

No. Retransmission depends on data semantics and deadlines.

| Data Type | Suitable Lost-Datagram Handling |
|---|---|
| Critical control commands | ACKs, bounded retries, request IDs, and duplicate-execution protection |
| Latest state updates | Skip old updates and send fresher state only |
| Real-time audio | Typically prioritize fresh data; use concealment or FEC instead of overly late retransmission |
| Real-time video | Can use feedback, bitrate adaptation, keyframe requests, or FEC depending on latency budget |
| Periodic telemetry | Tolerate losing an occasional sample, or resend/batch if archival completeness matters |
| File transfer | Requires application-layer sequences, ACKs, retransmission, integrity checks, and rate control |

For real-time data, a retransmission may arrive past the deadline and hold no value. For transactional data, losing a message may be unacceptable and require explicit confirmation. Policies must reflect business requirements rather than blindly resending everything.

## 11. Example: Periodic State Updates Over UDP

A sensor device sends temperature readings every 100 ms to a collector. UDP fits if each sample is independent and the application tolerates losing occasional samples. If the collector gets overloaded, it cannot send a TCP-style receive window to tell the device to slow down.

The application can add sequence numbers and loss statistics:

~~~text
Datagram:
  sensor_id = S17
  sequence = 1205
  sample_time = 2026-12-11T10:00:00Z
  temperature = 27.4
~~~

If the receiver sees sequence 1205 followed by 1208, it can log two missing samples in between. If stale data is no longer useful, the receiver does not need to request retransmission. The sender can keep sending fresh samples on schedule or adjust its rate if it receives feedback that the receiver is overloaded.

For data requiring complete archival storage, the application can use batching, ACKs, and bounded retries. In that case, IDs are needed to avoid writing duplicate samples if an ACK is lost and the sender retries.

## 12. Python Example: UDP Has No Automatic ACK

Simple sender:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(b"temperature=27.4", ("192.0.2.20", 9000))
sock.close()
~~~

The `sendto()` call does not wait for a reply from the receiver. Even with no local error, it does not prove the datagram reached the destination. UDP generates no automatic ACKs and does not automatically resend lost datagrams.

A receiver can receive datagrams with:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(2048)
    print(f"received {len(data)} bytes from {peer}: {data!r}")
~~~

If the receiver does not call `recvfrom()` fast enough, the receive buffer can fill and new datagrams can be dropped. This example has no application-layer flow control or congestion control; it merely illustrates basic UDP sending and receiving.

## 13. QUIC: Using UDP with Flow and Congestion Control Above

A common misconception is that every protocol running over UDP lacks flow control or congestion control. The accurate statement is that **UDP itself provides neither mechanism**. Upper-layer protocols can implement them themselves.

QUIC is a prime example:

- QUIC runs over UDP datagrams.
- QUIC implements congestion control to regulate how much data enters the network.
- QUIC provides protocol-level flow control, including data limits per stream and across the entire connection.
- QUIC provides reliable streams, per-stream byte ordering, and retransmission at the QUIC layer.
- UDP underneath still only transports datagrams; those guarantees belong to QUIC.

Therefore, seeing UDP traffic in a packet capture does not let you deduce the application has no flow or congestion control. You must identify the protocol running above UDP.

## 14. Diagnosing Overload and Datagram Loss

When a UDP application reports data loss, determine where datagrams are being lost. Causes may include:

- Sender fails to generate datagrams at target rate or hits local send errors.
- Sender kernel rejects additional data into the socket buffer.
- Packets are dropped at the NIC, switch, router, or network queues.
- Receiver kernel drops datagrams because the receive buffer is full.
- Receiving application reads slowly or drops data in internal queues.
- Packets arrive yet the application fails to recognize them due to wrong port, bad format, or processing errors.

### Linux

~~~bash
# Inspect UDP sockets and socket memory
ss -u -a -m

# Kernel UDP statistics
netstat -su

# Selected UDP counters via nstat if supported
nstat -az UdpInErrors UdpRcvbufErrors UdpNoPorts

# Capture UDP packets on an interface
sudo tcpdump -ni eth0 -s 0 -w udp-overload.pcap 'udp'
~~~

`UdpRcvbufErrors` helps detect datagrams dropped due to insufficient receive buffer space on Linux. Exact counters and formatting depend on the kernel. Record before/after values during a test to see whether counters increment.

### Windows

~~~powershell
# View open UDP endpoints
Get-NetUDPEndpoint

# View UDP protocol statistics
netstat -s -p udp

# View UDP performance counters if provided by the system
Get-Counter '\UDPv4\Datagrams Received Errors'
~~~

Counter names and availability vary by Windows version and system locale. Use Performance Monitor or equivalent counters if those names are unavailable.

### Wireshark

Useful display filters:

~~~text
# All UDP
udp

# UDP datagrams with payload
udp.length > 8

# ICMP reporting no UDP listener (IPv4)
icmp.type == 3 && icmp.code == 3

# ICMPv6 reporting no listener
icmpv6.type == 1 && icmpv6.code == 4
~~~

Wireshark only sees packets at the capture location. If packets are sent by host A yet missing from host B's capture, capture at multiple points to isolate the drop. UDP has no default retransmission, so you cannot rely on a `tcp.analysis.retransmission` filter to spot UDP datagram loss. If the application embeds sequence numbers, analyzing sequence gaps is much more useful.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| UDP lacks flow control so the receiver always gets every datagram | Receive buffers or application queues can fill; incoming datagrams can be dropped. |
| A successful `sendto()` means the peer received it | It only indicates data was accepted locally by the API. |
| The UDP socket buffer is a receive window | Buffers are local resources; UDP does not advertise free space to the sender. |
| Flow control and congestion control are the same thing | Flow control protects the receiver; congestion control protects the network. |
| UDP cannot have ACKs or retries | UDP does not build them in; applications can build their own feedback and retry protocols. |
| Every UDP application must retransmit lost packets | Real-time data may expire before retransmission arrives; policy depends on the application. |
| No UDP congestion control means you can send without limit | Excessive sending causes packet loss, higher latency, and harms other flows; Internet apps need rate control. |
| Protocols running over UDP also lack flow control | Upper protocols such as QUIC can implement their own flow control and congestion control. |
| Enlarging the receive buffer always solves overload | If long-term arrival rate exceeds processing rate, a larger buffer only delays filling up and can increase latency. |

## 16. Self-Check

1. **The sender transmits UDP faster than the receiver processes it.** The receive buffer can fill and the kernel drops datagrams; UDP sends no automatic window update asking the sender to slow down.
2. **`sendto()` returns success.** You can only conclude the datagram was accepted locally per the API, not that the peer received it.
3. **The network has spare capacity while the receiving application is overloaded.** This is a flow-control or receiver-processing-capacity issue.
4. **The receiver still has buffer space, yet routers show long queues and packet loss.** This is a sign of congestion; network-adaptive congestion control is needed.
5. **The application embeds sequence numbers in the UDP payload.** The receiver can detect gaps and out-of-order datagrams.
6. **A real-time application does not retransmit old frames.** This can be the right choice if frames arriving past their deadline have no value.
7. **QUIC appears in a UDP capture.** Flow control and congestion control mechanisms may be implemented by QUIC at the upper layer, not by UDP.
8. **`UdpRcvbufErrors` increases on Linux.** This signals the need to check the receive buffer and application read rate, while comparing captures to scope the data loss.

UDP does not perform flow control or congestion control on its own. Flow control must help the sender respect the receiver's intake capacity; congestion control must help the sender adapt to network capacity. When an application uses UDP, decide which data is allowed to be lost, which requires ACKs/retries, bound buffers and send rates, and measure loss, RTT, queueing delay, and socket counters. Mechanisms at the application layer or protocols above UDP determine the recovery behavior suited to your system's goals.
