# Head-of-Line Blocking on a Single TCP Stream

TCP provides the application with an ordered byte stream. The receiver only delivers bytes to the application in strict sequence number order, even if segments arrive over the network in a different order. This mechanism spares applications from having to reorder data themselves, but it creates a consequence: if a chunk of bytes earlier in the stream is lost, subsequent data may have already arrived yet must still wait for the missing chunk to be retransmitted.

This phenomenon is called **Head-of-Line Blocking (HOL blocking)**: data sitting behind an unavailable piece of data is blocked, even though the trailing data itself has already arrived. On a TCP connection, a lost byte range can delay all subsequent bytes in the same stream. If an application protocol multiplexes multiple logical streams onto the same TCP connection, the delay can spread across multiple requests or logical streams.

In module NETWORK_PROTOCOL_TCP_UDP, understanding HOL blocking helps explain the trade-off between TCP's simplicity, ordering, and reliability versus UDP-based multiplexed protocols such as QUIC. After this lesson, you will be able to describe HOL using sequence numbers, analyze the impact of segment loss on applications, explain why HTTP/2 still suffers from HOL at the TCP layer, compare it with HTTP/3/QUIC, and use packet capture tools to spot its signs.

## 1. TCP is an ordered byte stream

TCP does not preserve the boundaries of messages sent by an application. The application writes bytes to a socket; TCP splits the stream into segments suitable for MSS, transmission windows, and network conditions. On the receiving side, TCP orders bytes by sequence number, discards duplicates, and delivers only a contiguous, in-order byte range to the application.

For example, suppose an application sends three pieces of data consecutively:

~~~text
Application writes:
[Message A][Message B][Message C]

TCP sees a single byte stream:
|---------------- A ----------------|------ B ------|------ C ------|
1001                              2000            2500            3000
~~~

Boundaries A, B, and C are merely how the application organizes its data. TCP sees only a contiguous byte range. A single `write()` call can be split into multiple segments; multiple `write()` calls can also be combined into the same segment. Similarly, a single `read()` at the receiver can return less than, equal to, or more than the data of a specific `write()` call.

The critical property is **byte order**. If the application can read the byte at position 2501, TCP must ensure that all preceding bytes in the stream have been received contiguously and can be delivered in order.

## 2. Losing one segment blocks subsequent data

Suppose the sender transmits four consecutive segments:

| Segment | Sequence Number | Byte range | Outcome |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Arrived |
| B | 1501 | 1501–2000 | Lost |
| C | 2001 | 2001–2500 | Arrived |
| D | 2501 | 2501–3000 | Arrived |

The receiver has A, C, and D, but is missing B. The cumulative ACK remains 1501 because the next expected byte is 1501:

~~~text
Sender                                        Receiver
  |                                             |
  | Seq=1001 Len=500 (A)                        |
  |-------------------------------------------->|
  | ACK=1501                                    |
  |<--------------------------------------------|
  |                                             |
  | Seq=1501 Len=500 (B)                        |
  |---------------------- X  lost               |
  |                                             |
  | Seq=2001 Len=500 (C)                        |
  |-------------------------------------------->|
  | ACK=1501, data C buffered                   |
  |<--------------------------------------------|
  |                                             |
  | Seq=2501 Len=500 (D)                        |
  |-------------------------------------------->|
  | ACK=1501, data D buffered                   |
  |<--------------------------------------------|
~~~

TCP can store C and D in an out-of-order buffer (out-of-order queue). However, it will not deliver C and D to the application before B. The application can read part A, which is contiguous up to byte 1500, but cannot read past the gap starting at 1501.

Once B is retransmitted and arrives successfully, TCP can combine B with the buffered C and D, and deliver the entire contiguous byte range to the application:

~~~text
Before B is recovered:
Application can read: A
TCP holds:            C, D
Cumulative ACK:       1501

After B retransmission arrives:
Application can read: A + B + C + D
Cumulative ACK:       3001
~~~

The interval from when the missing bytes are detected until the data is recovered is the HOL blocking duration of that stream. It can include loss detection time, waiting for retransmission, network retransmission time, and receiver-side processing.

## 3. Why is it called Head-of-Line Blocking?

Imagine data as a line of people queuing through a narrow doorway. If the person at the head of the line cannot move through, everyone behind must wait, even if they are ready. In TCP, the first missing byte forms the blocking point; every subsequent byte in the same stream must wait to preserve ordering.

~~~text
Ordered byte stream:

[Received][Received][LOST][Arrived][Arrived][Arrived]
                      ^
                      |
               Stream blocking point

Application can read up to the gap.
Subsequent bytes are buffered but cannot be delivered yet.
~~~

HOL blocking does not mean the entire network or every connection on the machine stops. Its scope is limited to the TCP stream experiencing a missing byte range. Another independent TCP connection can still transfer data if resources and the network path allow.

The key point is that TCP prioritizes preserving byte stream order. This is a useful property for many applications, but it carries a latency cost when data is lost.

## 4. ACKs, retransmission, and blocking duration

TCP uses cumulative ACKs to indicate the next expected byte. When B is lost while C and D arrive, the receiver keeps sending ACK=1501. These duplicate ACKs can help the sender detect the gap and trigger fast retransmit. Without sufficient signals, TCP may have to wait for a retransmission timeout (RTO).

Recovery typically involves:

1. The receiver detects out-of-order data and holds it in a buffer.
2. The receiver sends duplicate ACKs for the first missing byte; if SACK was negotiated, it can report the received blocks.
3. The sender infers which segment was likely lost.
4. The sender retransmits the missing data.
5. Once the gap is filled, the cumulative ACK advances and TCP delivers the contiguous data to the application.

SACK helps the sender know which trailing ranges have arrived, but it does not eliminate HOL blocking on a single TCP stream. Even though the sender knows C and D are at the receiver, the application still cannot read bytes after B until B is recovered.

For example, if the RTT is 40 ms and packet loss is detected quickly via duplicate ACKs, the wait can be shorter than waiting for an RTO. If there are not enough returning ACKs or the path is disrupted, the blocking duration can be substantially longer. Do not assume a fixed number for all connections, because it depends on RTT, recovery algorithms, transmission windows, and where the loss occurred.

## 5. HOL blocking within one logical stream vs. across multiple logical streams

Two scopes should be distinguished:

- **HOL within a single TCP stream:** bytes after a lost byte range are not delivered to the application until the gap is recovered.
- **HOL across multiple logical streams sharing one TCP connection:** application streams multiplexed onto the same TCP byte stream can all be affected by a single loss at the TCP layer.

For example, an application uses one TCP connection to transmit data for three logical tasks:

~~~text
One TCP connection
  └── Single byte stream
       ├── Frames of logical stream A
       ├── Frames of logical stream B
       └── Frames of logical stream C

A TCP segment carrying mid-stream bytes is lost
       |
       v
TCP holds back bytes after the gap
       |
       v
Frames of A, B, or C trailing behind must also wait
~~~

TCP has no awareness of the boundaries between logical streams A, B, and C. It only preserves a single byte order. Consequently, one lost segment can delay frames belonging to multiple application streams, even when another stream's frames have already arrived completely behind it.

## 6. HTTP/2 example: multiplexing still suffers HOL at the TCP layer

HTTP/2 allows multiple logical HTTP streams to share a single TCP connection. Frames from multiple streams can be interleaved on the same connection. This reduces the need to open multiple connections and enables multiplexing at the HTTP/2 layer.

However, all HTTP/2 frames are still transported inside a single ordered TCP byte stream. If a TCP segment is lost, TCP holds back subsequent bytes until the gap is recovered. HTTP/2 cannot process frames sitting behind the missing byte range just because they belong to a different logical stream.

~~~text
One HTTP/2 connection over TCP

Byte stream:
[Frame A1][Frame B1][Frame C1][Frame A2][Frame B2]
                         ^
                         |
               Segment containing these bytes is lost

TCP holds back trailing bytes:
Frames A2 and B2 are not delivered up to HTTP/2 yet
~~~

Thus, HTTP/2 multiplexing avoids some HTTP/1.1 issues such as application-layer request queuing, but it does not eliminate HOL blocking caused by packet loss at the TCP layer. A single lost segment can affect multiple HTTP/2 streams on the same connection.

This does not mean HTTP/2 is always slower than HTTP/1.1. Multiplexing, header compression, connection reuse, and other optimizations can still significantly improve performance. HOL is a specific trade-off that surfaces when TCP has to recover missing bytes.

## 7. Does opening multiple TCP connections solve it?

If two tasks use two independent TCP connections, segment loss on connection A does not directly prevent TCP from delivering data on connection B. Each connection has its own sequence space and recovery state:

~~~text
Connection A: [A1][A2][LOST][A4]  -> A4 waits for retransmission

Connection B: [B1][B2][B3][B4]    -> can still be delivered
~~~

This is one way to reduce HOL impact across tasks. However, opening multiple connections has costs:

- Each connection requires its own TCP state, buffers, and socket resources.
- Additional TCP and TLS handshakes may be needed.
- Multiple connections can compete in congestion control over the same path.
- Servers, NATs, and firewalls must maintain more state.
- Increasing connection count does not eliminate HOL inside each individual connection.

Therefore, opening multiple connections is an architectural trade-off, not a free solution. Applications must weigh latency, concurrency, resource limits, and server connection management.

## 8. How do QUIC and HTTP/3 reduce cross-stream HOL?

QUIC runs over UDP and provides multiple independent logical streams within a single connection. Each QUIC stream has its own byte order. If data on one stream is lost, QUIC only needs to recover data belonging to that stream; completely received data on other streams can continue being delivered to the application without waiting for the gap on the lost stream.

~~~text
One QUIC connection
  ├── Stream A: [A1][A2][LOST][A4] -> A4 waits for A3
  ├── Stream B: [B1][B2][B3][B4]   -> continues to be delivered
  └── Stream C: [C1][C2][C3][C4]   -> continues to be delivered
~~~

HTTP/3 uses QUIC to multiplex HTTP streams. Unlike HTTP/2 over a single TCP byte stream, data loss on one QUIC stream does not force data on all other streams to wait at the stream delivery layer.

However, QUIC does not eliminate every form of HOL:

- Within a single QUIC stream, data is still ordered. If part of that stream's bytes is lost, trailing bytes in the same stream must wait for recovery.
- Congestion control is typically managed at the connection level. Packet loss can reduce the connection's sending rate and indirectly affect multiple streams.
- If a single packet carries data from multiple streams and is lost, the data belonging to those streams must be recovered; other streams with no data in the lost packet can proceed.
- Packet decryption, flow control, and application processing still have their own dependencies.

Therefore, the accurate statement is that QUIC reduces cross-stream HOL blocking at the transport layer; it does not eliminate intra-stream HOL or every effect of shared congestion.

## 9. Comparing TCP, HTTP/2, and QUIC/HTTP/3

| Feature | Plain TCP | HTTP/2 over TCP | QUIC / HTTP/3 |
|---|---|---|---|
| Delivery unit to application | One ordered byte stream | HTTP/2 frames over one TCP stream | Multiple QUIC streams with independent ordering |
| Multiplexing level | Built by the application | Multiple HTTP/2 streams over one TCP connection | Multiple streams over one QUIC connection |
| Data loss | Bytes after a gap in the same TCP stream wait for recovery | May block frames of multiple HTTP/2 streams on the connection | Primarily blocks trailing data in the affected stream(s) |
| Recovery | TCP retransmission, ACK/SACK | TCP retransmission, ACK/SACK | QUIC loss recovery |
| Congestion control | Per TCP connection | Shared across the TCP connection | Typically shared across the QUIC connection |
| Stream boundaries | Not native to TCP | HTTP/2 defines streams/frames | QUIC defines streams at the transport layer |

QUIC still uses UDP as a datagram substrate, but QUIC itself provides reliability, sequencing, congestion control, encryption, and stream multiplexing at the protocol layer. Plain UDP does not provide these guarantees.

## 10. Mitigating HOL impact in application design

No single solution fits every application. You can choose an approach based on ordering, latency, and resource requirements:

- **Use multiple TCP connections for independent task groups:** reduces packet loss spillover between groups, at the cost of extra connection state and handshake overhead.
- **Use QUIC/HTTP/3 when appropriate:** independent streams help keep loss on one stream from blocking others.
- **Keep messages small and bounded:** reduces the amount of data needing recovery per transmission unit, though it does not eliminate HOL if an earlier byte in the same stream is lost.
- **Separate traffic with different latency requirements:** avoid multiplexing latency-sensitive interactive data with a bulk download stream if the architecture allows splitting into separate connections/streams.
- **Design explicit framing:** since TCP is a byte stream, applications need length prefixes, delimiters, or other framing to identify message boundaries once bytes are delivered.
- **Measure retransmissions and RTT:** determine whether HOL delays come from packet loss, path latency, or application processing.
- **Assess whether strict ordering is actually required:** if data units are independent, a datagram protocol or independent streams may be a better fit than a single byte stream.

If using raw UDP to avoid TCP ordering, the application must decide how to handle loss, duplicates, ordering, flow control, and congestion control itself. Do not switch to UDP without designing the mechanisms required for your data type and network load.

## 11. Reading HOL blocking in Wireshark

A trace can show signs of HOL when the cumulative ACK stalls at a sequence number while subsequent segments have already arrived or are reported via SACK. The receiver has out-of-order data, yet the application cannot receive bytes beyond the gap.

Useful display filters:

~~~text
# Select a TCP stream; replace N with the stream number
tcp.stream eq N

# Segments carrying data
tcp.len > 0

# Duplicate ACKs
tcp.analysis.duplicate_ack

# Retransmissions
tcp.analysis.retransmission

# Out-of-order segments
tcp.analysis.out_of_order

# SACK option
tcp.options.sack
~~~

Trace reading workflow:

1. Select the target TCP stream and identify the data direction.
2. Note the sequence numbers, TCP segment lengths, and byte ranges carried by each segment.
3. Look for cumulative ACKs stalling at the first missing byte.
4. Check whether subsequent segments arrive out of order.
5. Inspect SACK blocks if present to see which byte ranges have already been received.
6. Find the retransmission that fills the gap.
7. Check whether the ACK advances after the retransmission and measure the duration from loss to recovery.
8. Correlate with when the application received the data or completed the request.

Wireshark flags duplicate ACKs, retransmissions, and out-of-order packets based on heuristics. Analysis labels do not by themselves prove exactly where a packet was lost. When possible, capture at both ends to distinguish loss on the data path from ACK loss on the return path.

### Capturing packets with tcpdump

~~~bash
# Capture a TCP stream by IP and port
sudo tcpdump -ni any -s 0 -w stream-hol.pcap 'host 203.0.113.20 and tcp port 443'

# Quickly view absolute sequence and ACK numbers in the terminal
sudo tcpdump -ni any -S -vv 'host 203.0.113.20 and tcp port 443'
~~~

The `-S` option prints absolute sequence numbers. When analyzing, keep in mind that TSO/GSO/GRO and NIC offloads can cause host-based captures to show segments that differ from the packets actually on the wire.

## 12. Example: diagnosing a slow HTTP/2 application

Users report that a web page loads many resources in parallel, yet occasionally every resource on the same session slows down together. A packet capture shows:

1. The TCP connection was established successfully.
2. HTTP/2 multiplexes multiple streams over the same connection.
3. One TCP segment carrying mid-stream bytes is lost.
4. The receiver continues receiving subsequent segments and sends duplicate ACKs/SACKs.
5. TCP does not deliver bytes past the gap up to HTTP/2.
6. After retransmission, the cumulative ACK advances and the trailing HTTP/2 frames are finally processed.

Investigation steps:

- Identify the lost segment and how long retransmission took.
- Check for burst packet loss or retransmission timeouts.
- Compare RTT against application response time.
- Verify whether the slowdown affects all HTTP/2 streams on the connection or only one request.
- Compare with HTTP/3 if both client and server support it, keeping network conditions identical during measurement.

If HTTP/3 improves the behavior when one stream experiences data loss, that aligns with the HOL difference between TCP and QUIC. However, benchmarks must control for cache, DNS, TLS, server load, network path, and congestion control to avoid attributing every difference to HOL.

## 13. Common misconceptions

- **TCP HOL does not mean every connection on the machine is blocked.** It affects the TCP stream that has an unrecovered byte gap.
- **TCP can receive out-of-order data, but it does not deliver bytes past a gap to the application.** Subsequent data sits in the buffer.
- **SACK does not eliminate TCP HOL.** SACK helps the sender recover more efficiently; byte ordering is still enforced.
- **HTTP/2 multiplexing does not eliminate HOL at the TCP layer.** Multiple HTTP/2 streams still share a single TCP byte stream.
- **Opening multiple TCP connections reduces HOL across connections but adds resources and overhead.** Each connection still has its own HOL.
- **QUIC reduces HOL across streams, not within a single stream.**
- **QUIC's congestion control can still affect multiple streams on the same connection.** Packet loss can reduce the overall sending rate.
- **Plain UDP does not provide reliability or multiplexed streams.** QUIC is a protocol running on top of UDP with those additional mechanisms.

## Self-check

1. TCP has received segments A, C, and D, while segment B was lost. Why can the application read A but not yet read C and D?
2. An HTTP/2 connection has four logical streams. One TCP segment is lost in the middle of the byte stream. Why can the other streams also be delayed?
3. Opening two separate TCP connections can reduce what kind of HOL, and at what cost?
4. Does QUIC completely eliminate HOL blocking? Explain the scope that remains blocked.
5. In Wireshark, the cumulative ACK stays flat while SACK blocks grow. What does that tell you about received data?

**Answer hints:** (1) TCP delivers bytes in order; A precedes the gap so it can be read, whereas C and D sit after missing segment B and must wait. (2) Frames from all HTTP/2 streams are carried inside the same TCP byte stream; TCP has not delivered bytes after the gap up to HTTP/2 yet. (3) It reduces HOL spillover between the two connections; in return, it requires extra sockets, state, handshakes, and resources, and each connection still has its own HOL. (4) No; QUIC reduces HOL between independent streams, but bytes after a loss within the same stream still wait for recovery, and congestion control can still affect the whole connection. (5) The receiver is receiving additional out-of-order data in the ranges reported by SACK, but is still missing the bytes at the cumulative ACK and thus cannot deliver anything beyond the gap in order.
