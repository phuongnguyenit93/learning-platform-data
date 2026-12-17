# Interaction Between Nagle, Small Packets, and Delayed ACK

TCP provides a continuous byte stream and does not preserve boundaries between application `write()` calls. When an application writes multiple small chunks of data, TCP can coalesce them before transmitting to reduce segment count and header overhead. **Nagle's algorithm** is a common mechanism aimed at curbing back-to-back transmission of overly small TCP segments while unacknowledged data remains in flight.

On the receiving side, **Delayed ACK** allows TCP to delay an ACK briefly to gain an opportunity to acknowledge more data with a single ACK or piggyback the ACK onto reverse-direction data segments. Both mechanisms aim to reduce overhead, but when combined with an application that sends small chunks step by step, they can introduce noticeable waiting gaps.

This phenomenon frequently occurs in interactive protocols that send part of a command, wait for processing, and then send more, or in applications that send headers and payloads using multiple small writes. Understanding this interaction helps determine when to batch data in the application, when to consider `TCP_NODELAY`, and how to verify behavior with packet captures.

After this lesson, you will be able to:

- Explain Nagle's algorithm and the conditions under which TCP holds small data.
- Describe Delayed ACK and why the receiver does not always ACK every segment immediately.
- Analyze the sequence of events where Nagle combined with Delayed ACK increases latency.
- Distinguish small-packet optimization from TCP preserving message boundaries.
- Choose between batching, `TCP_NODELAY`, and appropriate data coalescing mechanisms.
- Observe delayed ACKs, small segments, and pauses in Wireshark/tcpdump.
- Avoid configuration changes that increase packet counts or cause side effects for other applications.

## 1. Why do applications generate many small segments?

An application may call `send()` or `write()` multiple times with very small amounts of data. For example, a client sends parts of an interactive command individually:

```python
sock.sendall(b"GET ")
sock.sendall(b"/status ")
sock.sendall(b"HTTP/1.1\r\n")
```

These three writes do not necessarily produce three TCP segments. TCP is a byte stream; the kernel can coalesce bytes in the send buffer and segment data based on MSS, pacing, and connection state. However, if data is transmitted as many small segments, the header-to-payload ratio rises and the receiver must process more packets.

A TCP segment typically carries a TCP header and an IP header alongside the payload. With a payload of only a few bytes, the overhead can exceed the application data itself. Many small packets also increase interrupts, protocol stack traversals, ACKs, and bookkeeping, depending on hardware and offloads.

Nagle and Delayed ACK are two overhead-reduction mechanisms operating at opposite ends:

- Nagle regulates the sender from emitting additional small segments while unacknowledged data remains in flight.
- Delayed ACK helps the receiver avoid sending an immediate ACK for every segment when it can acknowledge more data or piggyback the ACK on reverse-direction data.

## 2. How does Nagle's algorithm work?

Nagle is designed to limit consecutive small segments. A practical interpretation:

1. If no unacknowledged data remains in flight, the sender may transmit a first small chunk.
2. If unacknowledged data is still in flight and the application writes another small chunk, TCP typically holds that chunk in the send buffer.
3. When an ACK confirms the pending data, the sender can transmit the coalesced data.
4. If the accumulated data grows large enough to form an MSS-sized segment, TCP can transmit a full segment without waiting for ACKs of prior small chunks.

MSS (Maximum Segment Size) is the maximum TCP data per segment according to negotiated parameters, excluding base IP/TCP headers. Actual send conditions are also influenced by congestion window, receive window, pacing, and socket state.

Nagle does not mean TCP always waits for a full MSS. It primarily curbs emitting a new small segment while previously sent data remains unacknowledged. If the path is idle and no data is outstanding, the first small segment can still be sent immediately.

### 2.1. Simple example

Suppose an application sends 20 bytes, then quickly sends another 30 bytes. The connection's MSS is much larger than 50 bytes:

- The first write can be sent as a small segment because no data is outstanding.
- The second write, arriving while the first segment is unacknowledged, may be held back.
- When the ACK for the first segment arrives, TCP emits the 30 pending bytes.

If the ACK returns quickly, the wait is short. If the receiver uses Delayed ACK and has no reason to send an immediate ACK, the second write may have to wait for an ACK timer or another event.

## 3. How does Delayed ACK work?

TCP's cumulative ACK indicates the next byte the receiver expects. The receiver does not necessarily have to send a separate ACK immediately after every segment. Delayed ACK allows delaying an ACK briefly in order to:

- Acknowledge multiple segments with a single ACK.
- Piggyback the ACK onto a reverse-direction data segment.
- Reduce pure-ACK packet count and processing overhead.

A TCP implementation can typically send an ACK early when enough data arrives past a threshold, when an out-of-order segment arrives, or when it needs to report a gap. If there is no reverse-direction data and no trigger for an immediate ACK, it can wait briefly. Exact thresholds and timers vary by operating system, TCP stack version, and connection conditions.

Delayed ACK does not mean the receiver skips acknowledging data. ACKs must still be sent within reasonable bounds per TCP specifications and stack policy. The receiver can also ACK immediately rather than waiting, such as when receiving out-of-order data or when it has data to send back.

## 4. When Nagle combined with Delayed ACK adds latency

The problem arises when the sender has small data waiting on Nagle, while the receiver delays the ACK for the previous segment. The sender needs an ACK to emit the next small data chunk; meanwhile, the receiver is waiting for more incoming data or for the delayed-ACK timer to expire before sending the ACK.

Example of an interactive application sending one message in two writes:

1. The client writes the first 20 bytes. TCP transmits the first segment.
2. The client writes the next 20 bytes while the first segment has not been ACKed yet.
3. Nagle holds the second 20 bytes in the send buffer.
4. The server receives the first segment. Delayed ACK waits for more incoming data or reverse-direction data to piggyback the ACK.
5. No further data arrives at the server because the client is waiting for the ACK to send the second part.
6. When the delayed-ACK timer expires, the server sends the ACK; the client receives the ACK and transmits the waiting data.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Small segment A (20 bytes)
    Note over C: A not yet ACKed
    C->>C: Application writes another 20 bytes B
    Note over C: Nagle holds B in send buffer
    Note over S: Delayed ACK waits for more data or timer
    S->>C: ACK for A after a wait
    C->>S: Small segment B
```

This is a delay-inducing interaction, sometimes called the Nagle/Delayed ACK interaction. It is not a true deadlock: the delayed-ACK timer will eventually trigger the ACK, or another event will cause an ACK to be sent. However, for protocols needing fast responses, a pause of tens to hundreds of milliseconds can be quite noticeable.

Not every connection experiences this. The outcome depends on write sizes and timing, outstanding data state, receiver ACK behavior, RTT, delayed-ACK timers, piggybacked ACKs, and TCP stack optimizations.

## 5. Timeline illustration

Suppose the network RTT is 30 ms and the receiver's delayed-ACK timer in this illustrative scenario is 100 ms. These are example numbers, not universal defaults.

| Time | Client | Server |
|---:|---|---|
| 0 ms | Sends segment A, 20 bytes | — |
| 2 ms | Writes segment B, 20 bytes; Nagle holds it | — |
| 15 ms | — | Receives A, begins waiting for delayed ACK |
| 30 ms | No ACK yet; B still waiting | No other data to piggyback ACK |
| 115 ms | — | Timer expires, sends ACK for A |
| 130 ms | Receives ACK, transmits B | — |

In this example, data B is delayed much longer than the RTT. If Nagle were disabled, B could be emitted right after the second write, even before A's ACK returned. If the application combined A and B before writing, it could send one 40-byte segment from the start and avoid the interaction delay altogether.

In real investigations, do not deduce the delayed-ACK timer from a single gap in a capture. Check the preceding segment, the subsequent ACK, reverse-direction traffic, and captures at both ends to pinpoint where the wait occurred.

## 6. Why can TCP_NODELAY help?

`TCP_NODELAY` is a socket option to disable Nagle's algorithm on a TCP connection. When enabled, TCP does not hold small writes solely because prior data is unacknowledged under Nagle's rule; data can be pushed onto the network sooner, provided other limits like congestion window and receive window allow.

Python example:

```python
import socket

sock = socket.create_connection(("198.51.100.80", 9000), timeout=3)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

try:
    sock.sendall(b"PING ")
    sock.sendall(b"node-7\n")
finally:
    sock.close()
```

On many operating systems, `TCP_NODELAY=1` disables Nagle for that socket. Exact API names and detailed behavior can vary across platforms, but the common meaning is prioritizing earlier transmission of small data.

### 6.1. Trade-offs of disabling Nagle

Pros:

- Reduces waiting time caused by Nagle holding small chunks.
- Useful for latency-sensitive interactive protocols.
- Can prevent Nagle/Delayed ACK interactions in certain request/response exchange patterns.

Trade-offs:

- Can produce more small segments and raise the packet rate.
- Increases header, ACK, interrupt, and kernel/device processing overhead.
- When many clients send small chunks simultaneously, total packet-processing load can increase substantially.
- Does not solve latency caused by slow server processing, congestion, zero window, or application buffering.

Therefore, enable `TCP_NODELAY` only on connections or workloads that require low latency and have been measured. Do not enable it globally without checking its impact on packet rate and CPU.

## 7. Application-layer batching is often a good choice

If an application can combine small pieces of data before writing, batching usually reduces overhead without changing TCP behavior.

Instead of:

```python
sock.sendall(header)
sock.sendall(metadata)
sock.sendall(payload_prefix)
```

you can combine the data:

```python
message = header + metadata + payload_prefix
sock.sendall(message)
```

A single write does not guarantee producing exactly one TCP segment, but combining bytes before calling the API reduces call count and gives TCP an opportunity to transmit data more efficiently.

Batching fits well when:

- Data parts are already available at roughly the same time.
- The protocol can wait until a complete frame or group of fields is ready.
- Throughput and CPU efficiency matter more than flushing each part immediately.

Batching does not fit if the application needs to send a small signal immediately and then wait for a response before continuing. For that type of protocol, measure latency and consider `TCP_NODELAY` on the relevant socket.

## 8. TCP_CORK and coalescing mechanisms

On Linux, `TCP_CORK` lets an application ask TCP to hold back data that is not yet large enough to form an efficient segment, commonly used when writing headers followed by payloads. The application can cork before writing multiple parts and uncork once the group of data is complete.

C example on Linux:

```c
int enabled = 1;
setsockopt(fd, IPPROTO_TCP, TCP_CORK, &enabled, sizeof(enabled));

send(fd, header, header_len, 0);
send(fd, body, body_len, 0);

enabled = 0;
setsockopt(fd, IPPROTO_TCP, TCP_CORK, &enabled, sizeof(enabled));
```

`TCP_CORK` is a Linux-specific option, not a portable API across all operating systems. Applications must uncork promptly; leaving cork enabled too long delays data. It is useful for intentional batching, not as a default fix for all TCP latency.

## 9. Nagle, Delayed ACK, and message boundaries

A common design bug is assuming one `send()` corresponds to one segment, or one `recv()` corresponds to one message. TCP makes no such guarantee.

For example, an application calls:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

The receiver can read `HELLOWORLD` in a single `recv()`, or receive it across multiple reads such as `HEL`, `LOWO`, `RLD`. TCP only guarantees byte order within the stream, not write call boundaries.

Applications need explicit framing, such as:

- Length prefix: send the message byte count before the payload.
- Delimiter: use a terminator character if the payload cannot contain the delimiter or has an escaping mechanism.
- Fixed-size frame: every message has a fixed length.

Nagle and Delayed ACK can alter when and how data is segmented, but they do not alter byte order or create message boundaries for the application.

## 10. When should TCP_NODELAY be enabled?

Consider `TCP_NODELAY` when:

- An interactive application sends small chunks and requires immediate feedback.
- Captures show a second small segment being held while awaiting the ACK of the first segment.
- Wait gaps correlate with delayed ACKs and measurably impact latency.
- Batching is unsuitable because data only becomes available step by step depending on responses.

Do not enable it merely because:

- You see many small packets in a capture without verifying they cause a problem.
- The server is slow to process or does not send a response.
- The receiver is advertising zero window.
- The network has packet loss or high RTT due to congestion.
- The application itself buffers data before calling `send()`.

In those cases, the root cause lies at another layer. Disabling Nagle will not make an application call `send()` any earlier if the data is still sitting inside a library or framework buffer.

## 11. Observing with Wireshark

Capture a TCP stream while reproducing the small-data send pattern. Useful display filters:

```text
tcp.stream == 0
tcp.len > 0
tcp.len < 100
tcp.analysis.duplicate_ack
tcp.analysis.ack_rtt
```

Field names and how Wireshark computes ACK RTT can vary by version. You can select a segment in Packet Details to inspect:

- Sequence Number and Acknowledgment Number.
- TCP payload length (`tcp.len`).
- When the small segment was emitted and when its corresponding ACK arrived.
- The gap between the first segment, the next write, and the ACK.
- Whether reverse-direction data existed to piggyback the ACK.

A pattern consistent with a Nagle/Delayed ACK interaction is:

1. The first small segment is sent.
2. The application has subsequent data, yet no corresponding segment appears on the wire immediately.
3. The receiver sends an ACK after a pause.
4. Immediately after the ACK, the sender emits the next small segment.

A capture only shows when packets appeared at the capture point. It does not directly prove when the application called `send()` or that the kernel held data because of Nagle. To conclude definitively, correlate the packet capture with application logs or system-call traces at the sender.

## 12. Capturing packets with tcpdump

On Linux, save the connection's traffic for analysis:

```bash
# Capture TCP traffic to an example service on port 9000
sudo tcpdump -nn -i any 'host 198.51.100.80 and tcp port 9000' -s 0 -w nagle-delay-ack.pcap

# Display timestamps, sequence numbers, ACKs, and TCP options
sudo tcpdump -nn -tttt -S -vvv 'host 198.51.100.80 and tcp port 9000'
```

To see waiting gaps clearly, you need sufficiently accurate timestamps and filtering on a single TCP stream. If possible, capture simultaneously at both client and server to distinguish a segment held at the sender from an ACK delayed on the return path.

Offloads such as TSO/GSO at the sender or GRO/LRO at the receiver can make packet shapes in a capture differ from packets actually on the wire. When analyzing small segments, understand the capture point and the interface's offload state.

## 13. Checking socket options on the operating system

### 13.1. Linux

Applications can set `TCP_NODELAY` via `setsockopt()`. You can consult the API manuals:

```bash
man 7 tcp
man 2 setsockopt
```

`TCP_NODELAY` applies to a specific socket. `TCP_CORK` is also a Linux option and should be used intentionally. Avoid changing system-wide sysctl settings when an issue affects only one application.

### 13.2. Windows

Winsock supports the `TCP_NODELAY` option via `setsockopt()` with `IPPROTO_TCP`. C example:

```c
BOOL noDelay = TRUE;
setsockopt(sock, IPPROTO_TCP, TCP_NODELAY,
           (const char *)&noDelay, sizeof(noDelay));
```

This change affects the specified socket. Check socket initialization code and networking library configuration if the application does not call Winsock directly.

## 14. Process for diagnosing Nagle/Delayed ACK latency

When small requests exhibit unusual latency:

1. **Identify the TCP stream:** filter by the exact addresses, ports, and direction.
2. **Reproduce with timestamps:** record when the application calls write/send and when the response arrives.
3. **Inspect small segments:** check payload lengths, sequence ranges, and corresponding ACKs.
4. **Find wait gaps:** check whether the sender emits the next segment immediately or only after an ACK.
5. **Check the receive side:** see whether the receiver delays ACKs, has reverse data for piggybacking, or receives other segments.
6. **Rule out other causes:** congestion, retransmissions, zero window, server processing, TLS buffering, and application buffering.
7. **Try batching:** combine already-available data chunks and re-measure.
8. **Test TCP_NODELAY in a controlled way:** compare latency, packet rate, CPU, and throughput under the actual workload.
9. **Verify at both ends:** use dual-sided captures or system-call tracing if you need to prove where data is being held.

| Symptom | Possibility | Next check |
|---|---|---|
| First small segment leaves immediately, next segment leaves only after ACK | Nagle is holding small data | Check for outstanding data and whether Nagle is enabled on the socket |
| ACK arrives after a delay, no reverse-direction data | Delayed ACK may be contributing | Compare ACK timer, receiver capture, and OS behavior |
| Disabling Nagle lowers latency but raises packet rate | Nagle/Delayed ACK interaction may be the cause | Measure CPU, packet rate, and load with many clients |
| Disabling Nagle does not change latency | Data may be held in application, TLS, proxy, or server | Trace write/send calls and inspect upper-layer buffers |
| Retransmissions or zero window present | Issue may be loss or flow control | Inspect ACKs, rwnd, RTO, and receiving application |

## 15. Common misconceptions

- **"Every send creates one packet."** TCP can coalesce or split data; write call boundaries are not preserved.
- **"Nagle always waits for a full MSS."** Nagle mainly holds small data while data is outstanding; the first small segment can be sent immediately.
- **"Delayed ACK means the receiver does not acknowledge."** The receiver still ACKs within an appropriate time; it only delays briefly to acknowledge multiple segments or piggyback.
- **"Nagle and Delayed ACK are the same algorithm."** Nagle regulates sending at the sender; Delayed ACK regulates acknowledgments at the receiver.
- **"TCP_NODELAY speeds up every connection."** It can lower latency for small workloads, but increases packet rate and overhead.
- **"Disabling Nagle fixes a slow server."** If latency resides in the application, TLS, proxy, or queues, `TCP_NODELAY` does not address the cause.
- **"One late ACK proves delayed ACK."** The ACK may be delayed on the return path or missed in the capture; observe both sides.
- **"TCP preserves message boundaries."** The application must define framing over the byte stream itself.

## 16. Summary

Nagle restricts back-to-back transmission of small segments while unacknowledged data remains in flight. Delayed ACK gives the receiver a brief window to acknowledge multiple segments or piggyback the ACK onto reverse-direction data. When the sender holds the next small chunk under Nagle while the receiver waits on Delayed ACK, the application can experience noticeable pauses even with zero packet loss.

Verify using sequence numbers, payload lengths, ACK timing, and captures at both ends. If an application must send individual small chunks immediately, consider `TCP_NODELAY` on the appropriate socket; if data parts are already ready together, batching generally reduces overhead more effectively. Every change should be measured across latency, packet rate, CPU, and throughput, because TCP remains a byte stream and does not guarantee per-write message boundaries.
