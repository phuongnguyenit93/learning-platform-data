# Receive Window Protects the Receiver

## Lesson Objectives

After this lesson, you will be able to:

- Explain how the Receive Window (rwnd) limits the amount of unacknowledged TCP data a sender can put onto the network.
- Read the Window field alongside the Acknowledgment Number to determine the sequence number range the receiver is ready to accept.
- Describe the relationship between the receive buffer, application read rate, and advertised window size.
- Distinguish between flow control and congestion control and understand why a sender must consider both rwnd and cwnd.
- Explain Window Scale, zero window, persist timer, and zero-window probes.
- Use Wireshark and OS tools to identify when the receiver is limiting transmission speed.

## 1. Why Does TCP Need a Receive Window?

TCP provides a reliable, ordered byte stream. A sender can transmit data faster than the receiving application can read it. If TCP kept accepting data without limit, the receive buffer could fill up, leaving no room to store new data.

TCP uses **flow control** to protect the receiver. Each endpoint advertises the amount of receive space it is willing to allocate for data from the peer. This information is called the **Receive Window**, commonly abbreviated as `rwnd`.

The Receive Window tells the sender how many additional bytes it may send without waiting for an ACK, measured from the next byte the receiver expects. When the receive buffer is nearly full, the receiver can advertise a smaller window. When the application reads data and frees buffer space, TCP can advertise a larger window.

~~~mermaid
flowchart TD
    A[Receiving app reads data slowly] --> B[Data accumulates in receive buffer]
    B --> C[Remaining free space shrinks]
    C --> D[Advertised Receive Window becomes smaller]
    D --> E[Sender limits new data]
    E --> F[Buffer avoids overflow]
    G[App reads data] --> H[Buffer space is freed]
    H --> I[Receive Window can expand]
    I --> J[Sender can resume transmitting more]
~~~

Flow control handles speed mismatches between the sender and the receiver's capacity to accept data. It does not replace TCP's congestion control mechanism, which protects the network along the path.

## 2. The Window Field in the TCP Header

The TCP header has a 16-bit **Window** field. This field is sent by an endpoint to its peer to advertise the receive window of the endpoint sending that segment.

When the ACK flag is set, the Acknowledgment Number indicates the next byte the endpoint is expecting. The Window describes how many subsequent bytes the endpoint is ready to receive starting from that position. You can think of the advertised receive range as a half-open interval:

`[Acknowledgment Number, Acknowledgment Number + Receive Window)`

For example, a segment from the receiver advertises:

- `ACK = 5001`
- `Window = 2048`

This means the receiver is expecting byte `5001` and advertises the receive range `[5001, 7049)`, i.e., bytes `5001` through `7048`. The sender needs to keep data in flight within the limit permitted by this window.

| Field | Example Value | Meaning |
|---|---:|---|
| Acknowledgment Number | 5001 | Next byte the receiver expects in the contiguous stream. |
| Window | 2048 | Number of bytes in the advertised receive window, before applying Window Scale if negotiated. |
| Right edge | 7049 | Boundary immediately after the last byte of the advertised receive range. |

The Window field is always present in the TCP header, but interpreting the receive window requires reading it together with sequence numbers and acknowledgment numbers. You should not look at the Window value in isolation and conclude how many bytes the sender is allowed to transmit in every situation.

The Window value is information TCP advertises to the peer; it does not necessarily equal the entire receive buffer size configured in the OS. TCP may reserve space for already received data, out-of-order data, or other internal needs. Buffer management and window update behavior depend on the implementation.

## 3. Receive Buffer and Application Read Rate

When a segment arrives, TCP verifies the sequence number and stores the data in the receive buffer. The application reads bytes from the socket through APIs such as `recv()` or `read()`. As the application reads data, used buffer space is freed and TCP gains room to accept new data.

For example, suppose a receive buffer has an 8192-byte capacity. The application has not yet read 6144 received bytes, leaving about 2048 bytes of free space for new data. If the endpoint advertises ACK `5001` and Window `2048`, the advertised receive range is `[5001, 7049)`.

If the application goes on to read 4096 bytes, the buffer gains more free space. TCP can update the Window in an ACK or a window update segment to let the sender know the receive range has expanded. Updates do not necessarily occur immediately after each small read by the application; TCP may adjust update timing and size to reduce overhead.

### When the application reads slowly

If the receiving application hangs, processes data slowly, or does not read the socket frequently enough, the receive buffer can gradually fill up. The Receive Window will shrink. When the window is small, the sender must reduce the new data it puts on the wire, even if the physical link still has capacity to carry more data.

This is why a connection can be slow even with no packet loss and no network congestion: the receiver itself can be the bottleneck because the application is not consuming data fast enough.

## 4. Sliding Window and In-Flight Data

The Receive Window works together with cumulative ACKs to form the **sliding window** mechanism. The sender can transmit multiple bytes before needing to wait for an ACK for each segment. As ACKs advance, the acknowledged sequence number region shifts forward. When the receiver advertises more space, the right edge of the window can also advance.

For example, the receiver is advertising:

`ACK = 1001, Window = 4000`

The receive range is `[1001, 5001)`. The sender can put data within this range onto the network, subject to the congestion window limit and un-ACKed data. When the receiver acknowledges up to `3001` and continues advertising Window `4000`, the new receive range is `[3001, 7001)`. The window has slid forward, allowing transmission of bytes in the new region.

~~~mermaid
flowchart LR
    A[ACK 1001<br/>Window 4000<br/>Receive range 1001-5000] --> B[ACK 3001<br/>Window 4000<br/>Receive range 3001-7000]
    B --> C[Window slides forward]
~~~

In this example, byte ranges can overlap because previously acknowledged data at the front is freed from the un-ACKed portion while the receive window continues covering new sequence numbers.

## 5. Window Scale Expands the Window Beyond 65,535 Bytes

The basic Window field is only 16 bits wide, so its maximum value is 65,535 bytes. On high-speed or high-latency networks, the amount of data needed in flight to use the link efficiently can exceed this limit.

TCP uses the **Window Scale** option to expand the receive window. Both endpoints negotiate this option in the SYN segments of the handshake:

- Kind = 3.
- Length = 3 bytes.
- Shift count between 0 and 14.

Each endpoint advertises the shift count for the receive window that it will send in subsequent segments. The peer uses the received shift count to interpret the Window field in non-SYN segments sent by that endpoint.

Once Window Scale is negotiated, the effective window value is calculated as:

`Effective Receive Window = Header Window × 2^(shift count)`

For example, if an endpoint advertises a Window of `16384` and the negotiated shift count for that direction is `7`, the effective window is:

`16384 × 2^7 = 2,097,152 bytes`

Several important notes:

- Window Scale is negotiated independently per direction; the two endpoints can choose different shift counts.
- The Window field in the SYN segments themselves is not multiplied by the shift count.
- If Window Scale is not negotiated during the handshake, the Window field remains subject to the 16-bit limit.
- You cannot deduce the effective window from a single data packet alone without inspecting the Window Scale option in the connection's SYN/SYN-ACK.

## 6. Zero Window and How TCP Pauses Data

If the receive buffer has no free space left to accept new data, the endpoint can advertise a **Zero Window** (`Window = 0`). This tells the peer to temporarily stop sending new data beyond the already accepted range. The receiver can still send ACKs and necessary control segments.

Zero Window does not mean the connection is closed or broken. It indicates the receiver temporarily cannot accept more data. When the application reads the buffer and frees space, the endpoint can send a **window update** with a value greater than 0.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: TCP data
    R-->>S: ACK, Window = 0
    Note over S: Pause sending new data
    Note over R: App reads buffer, frees space
    R-->>S: Window Update, Window > 0
    S->>R: Resume sending data in new window
~~~

If the receiver advertises a window of 0, the sender cannot simply wait indefinitely for a window update. A window update might be lost in transit. TCP uses a **persist timer** mechanism to periodically probe the receiver with a **zero-window probe**. The receiver replies with an ACK and current window information, letting the sender know whether the window has reopened or is still 0.

A zero-window probe serves to check window status, unlike normal retransmission of a lost data segment. When analyzing a capture, examine the sequence number, probe size, reply ACK, and subsequent window updates.

## 7. How Does Flow Control Differ from Congestion Control?

TCP has two important limits that affect the amount of un-ACKed data in flight on the network:

- **Receive Window (`rwnd`):** advertised by the receiver to protect the endpoint's receive buffer and intake capacity.
- **Congestion Window (`cwnd`):** maintained by the sender to control the amount of data injected into the network based on congestion conditions.

In a simplified view, the amount of data in flight (flight size) is bounded by the smaller of the two windows:

`Flight size ≤ min(rwnd, cwnd)`

Examples:

| Receive Window (rwnd) | Congestion Window (cwnd) | Primary Limit in Example |
|---:|---:|---|
| 64 KB | 16 KB | Congestion control limits to 16 KB. |
| 16 KB | 64 KB | Flow control limits to 16 KB. |
| 32 KB | 32 KB | Both limit at 32 KB. |

These numbers illustrate the principle; actual data in flight also depends on already in-flight data, ACKs, MSS, timers, and TCP algorithm state. It is crucial not to confuse `rwnd` with `cwnd`: the receive window protects the receiving host, while the congestion window protects the network.

If Wireshark shows a small receive window or zero window, investigate the receiving application and buffer. If the receive window remains large while the congestion window or transmission rate is constrained due to packet loss/ECN, examine congestion control and path quality.

## 8. Window Update and the Small-Window Phenomenon

When the application reads data, TCP can advertise a new window. A segment carrying a window update may simultaneously carry an ACK or data; it does not have to be a packet containing only a window update.

If the receiver advertises many tiny updates, the sender might only receive small increments of space and end up sending many small segments. This can reduce transmission efficiency. TCP includes algorithms and policies to mitigate **Silly Window Syndrome (SWS)**, in which the receiver avoids advertising tiny increments and the sender avoids generating overly small segments when conditions permit.

Nagle's algorithm is also sometimes mentioned when analyzing small segments, though it is a sender-side mechanism to reduce the number of small segments when un-ACKed data is still outstanding; it is not the Receive Window and does not replace flow control. Depending on the application, latency requirements, and socket configuration, this algorithm can be enabled or disabled.

## 9. Example Receive Window Calculation

Suppose a server receives data from a client with the following details:

- Current cumulative ACK: `12001`.
- Header Window field: `8192`.
- Negotiated Window Scale shift count for the server's outgoing direction: `2`.

The effective window is:

`8192 × 2^2 = 32768 bytes`

The advertised sequence number range is:

`[12001, 44769)`

Thus, the server is expecting byte `12001` and indicates it can accept up to 32,768 subsequent bytes within this window range, in a simplified interpretation. If the server application reads data and frees buffer space, it can advertise a larger window. If the buffer fills up, it can shrink the window or advertise a Zero Window.

Note: the shift count here belongs to the window advertised by the server. Do not use the client's shift count to calculate the Window in segments sent by the server.

## 10. Observing the Receive Window in Wireshark

In Wireshark, select a TCP segment and expand the **Transmission Control Protocol** section. Fields to inspect:

- **Window:** the 16-bit value appearing in the header.
- **Calculated window size:** the effective window after applying the negotiated Window Scale, if present.
- **Window size scaling factor:** the scaling factor inferred from the option in SYN.
- **Acknowledgment Number:** the next byte the receiver is expecting; used with Window to determine the right edge of the window.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.window_size_value == 0` | Find segments advertising Window equal to 0 in the header field. |
| `tcp.analysis.zero_window` | Find packets Wireshark identifies as zero window. |
| `tcp.analysis.zero_window_probe` | Find identified zero-window probes. |
| `tcp.analysis.window_update` | Find identified window updates. |
| `tcp.analysis.window_full` | Find cases where the sender is constrained by a full receive window. |
| `tcp.stream == 0` | Limit analysis to a single TCP stream. |

Diagnostic workflow:

1. Locate SYN and SYN-ACK to check whether both sides negotiated Window Scale.
2. Identify which direction of data is slow. The Receive Window in segments flowing from receiver back to sender constrains the opposite data direction.
3. Track ACK and Window over time; check whether the window shrinks steadily or drops to 0.
4. If Zero Window occurs, look for subsequent window updates and zero-window probes to see if the window reopens.
5. Correlate timestamps with socket read activity and CPU/memory load of the receiving application.
6. Compare rwnd against congestion control signals, retransmissions, and RTT to distinguish a receiver bottleneck from a network bottleneck.

Wireshark can infer the effective window from options seen in the capture. If the capture started after the handshake, Window Scale information may be missing and window value interpretation will be incomplete. Field names or analysis labels may vary across Wireshark versions.

On Linux, you can use:

    ss -tin

This command shows additional internal TCP information depending on the kernel and iproute2 version; fields such as receive space, bytes received, retransmissions, or window-limit indicators can be helpful. On Windows, `Get-NetTCPConnection` is useful for inspecting endpoints and connection state, but does not fully display dynamic receive windows; use packet capture or appropriate TCP diagnostic tools to inspect windows.

## 11. Common Misconceptions

- **"Window is the amount of data the sender has sent."** Window is the amount of receive space advertised by an endpoint to its peer; sent data must be tracked via sequence numbers, ACKs, and in-flight data.
- **"Receive Window and Congestion Window are the same."** rwnd is advertised by the receiver to protect its buffer; cwnd is adjusted by the sender to control network congestion.
- **"Window equal to 0 means the connection is dead."** It only indicates the receiver temporarily cannot accept additional new data; the connection can resume after a window update reopens it.
- **"Window Scale applies to SYN segments too."** The Window field in SYN is not scaled; the shift count is negotiated and applied to subsequent segments.
- **"Whenever the application reads data, the Window always increases immediately."** TCP may delay or coalesce updates to reduce overhead.
- **"A zero-window probe is a retransmission of lost application data."** A probe checks whether the window has reopened; its purpose differs from retransmitting a lost segment.
- **"A large window guarantees high speed."** Speed also depends on congestion window, RTT, packet loss, processing capacity of both applications, and other limits.

## Key Takeaways

The Receive Window is the amount of receive space an endpoint advertises to its peer, read alongside the Acknowledgment Number to define the acceptable sequence number range. It protects the receive buffer when the application reads slowly. The basic Window field is 16 bits; Window Scale is negotiated in SYN to support larger windows. When the buffer fills up, an endpoint can advertise Zero Window; the persist timer and zero-window probes prevent deadlock if a window update is lost. The sender must respect both rwnd and cwnd: rwnd protects the receiver, while cwnd protects the network from congestion.
