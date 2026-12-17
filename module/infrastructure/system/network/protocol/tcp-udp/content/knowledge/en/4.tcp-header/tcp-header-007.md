# Window and the Meaning of the Advertised Window

TCP does not only number bytes and acknowledge received data. In every segment, the receiver can also advertise the amount of additional data it is ready to accept. This information sits in the **Window** field of the TCP header and forms the foundation of flow control.

If the receiving application reads data slowly, the receive buffer may become nearly full. By advertising a smaller window, the receiver asks the peer to reduce the amount of data in flight. When the application reads data and frees up space in the buffer, the window can increase again. This mechanism protects the receiver from buffer overflow.

After this lesson, you will be able to:

- Locate the Window field in the TCP header and explain the meaning of the advertised value.
- Distinguish the receive window (`rwnd`) from the congestion window (`cwnd`).
- Calculate the byte range the receiver allows to be sent next based on ACK and the advertised window.
- Explain the 16-bit limit of the Window field and how TCP Window Scale expands the value.
- Recognize zero window, window updates, and the persist probe mechanism.
- Read window information in Wireshark and use OS tools to isolate slow-reader receiver issues.

## 1. The Window Field in the TCP Header

The TCP header has a 16-bit Window field. This value is sent in segments traveling from the data receiver to the data sender, indicating how many additional bytes the receiver can currently accept starting from the byte identified by the ACK in the same segment.

In other words, the Window field is the **advertised receive window**. It is commonly referred to simply as the advertised window or `rwnd` (receive window). This value belongs to the receive state of the side emitting that segment; it is not a metric indicating how much space remains in the emitter's own send buffer.

A simplified TCP header layout looks like this:

```text
  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Sequence Number                             |
 +---------------------------------------------+
 | Acknowledgment Number                       |
 +----------------------+----------------------+
 | Data Offset | Flags | Window (16 bits)      |
 +----------------------+----------------------+
 | Checksum              | Urgent Pointer      |
 +---------------------------------------------+
 | Options (if any) and data                   |
 +---------------------------------------------+
```

The Window field can carry values from 0 to 65,535 when Window Scale has not been applied. Thus, using only the 16-bit field, the maximum advertised receive window is 65,535 bytes. The Window Scale mechanism is negotiated during the TCP handshake to support larger windows.

## 2. ACK and Advertised Window Define the Allowed Byte Range

TCP numbers bytes in the stream. The cumulative ACK indicates the next byte the receiver is expecting. The advertised window indicates how many additional bytes the receiver can accept starting from that position.

For example, a segment from the receiver has:

- ACK = `10000`
- Window = `12000` bytes

This means the receiver has contiguously received data through byte 9999 and is waiting for byte 10000. It advertises that it can accept the byte range from 10000 to 21999, which is 12,000 bytes. The right edge of the window is byte 22000, which is outside the currently advertised range.

```text
Byte sequence:
  ... [received] | 10000 ------------------- 21999 | 22000 ...
                 ^                             ^
               ACK=10000                  ACK + Window
                 <------ 12000 bytes ----->
```

When the receiver processes data and frees buffer space, it can advertise additional room. For instance, if ACK remains 10000 while Window increases from 12000 to 18000, the right edge shifts from 22000 to 28000. The sender can put more bytes onto the network within the permitted window, provided other limits also allow it.

When ACK advances, the window slides forward as well. For example, if ACK advances to 16000 and Window is 12000, the advertised range becomes 16000–27999. The TCP window is therefore often visualized as a byte interval sliding along the sequence number space.

## 3. How Do Receive Window and Congestion Window Differ?

Two limits typically work together to govern how much unacknowledged TCP data the sender is allowed to keep in flight:

**Receive window (`rwnd`)** is advertised by the receiver. It protects the receive buffer and reflects the peer's capacity to accept data.

**Congestion window (`cwnd`)** is maintained by the sender based on congestion control algorithms. It limits the amount of data circulating in the network to avoid overloading the path.

In a simplified model, the amount of unacknowledged data the sender can put into the network is bounded by the smaller of `rwnd` and `cwnd`:

\[
\text{Send window} \leq \min(\text{rwnd},\text{cwnd})
\]

Examples:

| Scenario | `rwnd` | `cwnd` | Governing limit |
|---|---:|---:|---|
| Receiver has little buffer space left | 8 KB | 64 KB | `rwnd` — flow control |
| Network is congested | 128 KB | 16 KB | `cwnd` — congestion control |
| Both are large | 128 KB | 96 KB | `cwnd` — the smaller limit |

Therefore, you should not conclude that every slow TCP transfer is caused by the receive window. If `rwnd` is still large while `cwnd` is small, the cause may lie in network conditions. Conversely, a small or zero `rwnd` shows that the receiver is throttling new data, even if the network could carry more.

## 4. Why Does the Receive Window Change?

TCP receives data into a socket buffer. The application reading data from the socket frees space in the buffer; if the application reads slowly or pauses reading, data accumulates and free space shrinks.

A simplified model:

```text
Network ---> TCP receive buffer ---> Application reads socket
                   |
                   +-- plenty of free space: advertises large window
                   +-- nearly full: advertises small window
                   +-- full: may advertise window of 0
```

The operating system calculates the window based on usable receive space and TCP state. The advertised value does not necessarily equal the exact physical free bytes at every instant; buffer management and window updates depend on the TCP stack. However, the operational meaning remains how much additional data the receiver is permitting the peer to send beyond what has been acknowledged.

For example, a server receives records from a client, but the application writes them slowly to disk. The socket buffer gradually fills up and the advertised window shrinks. The client must slow down sending or wait. Once the server process finishes writing and resumes reading from the socket, buffer space opens up and the window can expand.

Flow control is a cooperative mechanism between the two TCP endpoints. It does not make the application read faster by itself, nor does it increase the server's processing capacity. If the application consistently cannot keep up with reading, investigate CPU, I/O, locks, work queues, memory, and concurrency handling.

## 5. Window Scale: Expanding the Window Beyond 65,535 Bytes

The basic Window field is only 16 bits wide, so it cannot directly represent windows larger than 65,535 bytes. On links with high bandwidth and high latency, this limit can reduce throughput because the sender must wait for acknowledgments before putting more data onto the wire.

TCP solves this limitation using the **Window Scale** (WS) option, defined in TCP. Both endpoints negotiate this option in the SYN segments of the handshake. Each side announces the shift factor it intends to use for its own receive window.

After successful negotiation, the 16-bit value in the Window field of normal segments is multiplied by the factor (2^s), where (s) is the negotiated shift count for that advertising direction:

\[
\text{Effective Window} = \text{Window Field} \times 2^s
\]

For example, if the Window field is 30,000 and the shift factor is 4:

\[
30,000 \times 2^4 = 480,000\text{ bytes}
\]

The effective window value is 480,000 bytes, exceeding the 65,535-byte limit of the base field.

### 5.1. Window Scale Is Negotiated Per Direction

Each endpoint advertises the shift factor applicable to the receive window that it itself will advertise. Thus, the client's shift factor is used to interpret the window the client advertises to the server; the server's shift factor is used for the window the server advertises to the client. The two directions can have different factors.

The Window Scale option is exchanged only in SYN segments. If an endpoint does not advertise this option in its SYN, the connection does not use standard negotiated window scaling. The Window field in SYN segments themselves is also not multiplied by the scale factor; scaling applies to segments after the handshake has negotiated the option.

The defined maximum shift count is 14. In theory, combining a 16-bit field with a factor of (2^{14}) can represent a window of nearly 1 GiB. Actual window sizes also depend on the operating system, buffers, application, and TCP configuration; not every connection uses the maximum value.

### 5.2. Reading Window Scale in the Handshake

When analyzing a capture, inspect the SYN and SYN-ACK segments to find the Window Scale option. Illustrative example:

```text
Client -> Server: SYN
  Window: 64240
  TCP Option: Window scale: 7 (multiply by 128)

Server -> Client: SYN, ACK
  Window: 65160
  TCP Option: Window scale: 8 (multiply by 256)
```

After the handshake, if the server sends a segment with a Window field of 500, the factor of 8 advertised by the server is applied to the server-to-client direction:

```text
Advertised window = 500 x 256 = 128000 bytes
```

Do not use the client's factor to calculate the window advertised by the server. Each direction has its own negotiated information.

## 6. Zero Window and the Persist Mechanism

When the receive buffer has no space left, TCP may advertise a Window of 0. This is a **zero window**. It tells the peer to pause sending new data within that stream, because the receiver cannot accept more bytes yet.

A zero window does not necessarily mean the connection is broken. The receiving application may be busy, temporarily paused from reading, or blocked on an I/O operation. When the application reads data and frees buffer space, the receiver can send a **window update** to announce that space is available again.

### 6.1. Why Is a Zero-Window Probe Needed?

If the receiver advertises a window of 0, the sender must stop sending new data. However, a subsequent window-opening notification could be lost. If both sides simply wait for each other, the connection risks deadlocking: the receiver waits for data, while the sender waits for a window-opening update.

TCP uses a persist mechanism to avoid waiting indefinitely. The sender periodically transmits a small probe (zero-window probe) to check whether the window has reopened. The peer responds with an ACK and the current window value. If the window is still 0, the sender continues waiting according to its timer mechanism; once the window opens, normal data transmission can resume.

Probes are not a way to send normal application data to bypass the receiver's limit. They allow both endpoints to detect window updates even if an earlier window update notification was lost.

### 6.2. Window Update

An ACK segment can carry a new window value even when carrying no application data. When the receiving application reads some data, TCP can send an ACK advertising a larger window. Window updates do not necessarily occur immediately after every single byte read; the TCP stack may coalesce updates to reduce segment count and processing overhead.

If the window opens from 0 to 16,384 bytes, the sender knows it can resume transmitting within the new limit. If the window opens and quickly drops back to 0, the receiving application may be reading in bursts or failing to keep pace with the sending rate.

## 7. Small Windows and Silly Window Syndrome

If the receiver continuously advertises very small amounts of free space, the sender may transmit many tiny segments. This increases header-to-payload overhead, processing work, and ACK traffic. Sending small chunks of data inefficiently due to tiny windows is associated with **Silly Window Syndrome (SWS)**.

SWS avoidance algorithms coordinate between both endpoints:

- The receiver avoids advertising tiny incremental window openings continuously; it can wait until enough space or an appropriate threshold is reached.
- The sender can coalesce small writes before sending rather than immediately transmitting tiny segments. Nagle's algorithm is a commonly cited mechanism on the sender side.

These mechanisms balance network utilization efficiency against latency. For latency-sensitive interactive applications, coalescing data for too long can degrade user experience. Therefore, understand the application's characteristics before changing settings such as disabling Nagle or tuning socket buffers.

## 8. Observing Window in Wireshark and OS Tools

### 8.1. In Wireshark

Select a TCP segment and expand the Transmission Control Protocol section in Packet Details. Depending on the Wireshark version, you may see:

- **Window:** the raw 16-bit value in the TCP header.
- **Calculated window size:** the effective window after applying the negotiated Window Scale, if handshake details are present in the capture.
- **Window size scaling factor:** the factor derived from the Window Scale option.
- **Window update / zero window:** indicators showing window changes or drops to 0.

Some useful display filters:

```text
tcp.window_size == 0
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.options.wscale
tcp.window_size_value < 1024
```

Field names may vary slightly across Wireshark versions. You can look up field names in the display filter list or select a field directly in Packet Details to generate a filter.

When you see `tcp.window_size == 0`, identify which receiving endpoint sent that packet and inspect the subsequent segments. A single zero window may only be a transient state. If it persists, check whether the receiving application resumes reading from the socket and whether a window update follows.

### 8.2. On Linux

`ss -tin` displays extended TCP information for active sockets, which may include window parameters and TCP state depending on the kernel/iproute2 version:

```bash
# Extended TCP info for sockets
ss -tin

# Filter sockets by local/remote port if needed
ss -tin '( sport = :8080 or dport = :8080 )'
```

To inspect default socket buffers and system limits:

```bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_window_scaling
```

These values help you understand buffer configuration and scaling capability. They do not directly show the advertised window in a specific segment; to confirm on-the-wire values, use a packet capture.

### 8.3. On Windows

You can view connection states and socket-owning processes with PowerShell:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

This command helps identify connections and associated processes, but it does not display the advertised window values of individual segments. To inspect the Window field, Window Scale, and zero-window probes, use Wireshark or an equivalent packet capture tool.

## 9. Diagnostic Workflow When Receive Window Is Too Small

When throughput is low and you suspect the receive window is throttling the connection, follow these steps:

1. **Identify the right transmission direction:** the window is advertised by the data receiver. If the client sends data to the server, inspect the window advertised by the server back to the client.
2. **Check Window Scale negotiation:** inspect SYN and SYN-ACK to see whether the WS option is present, and determine the shift factor for each direction.
3. **Observe advertised window over time:** see whether the window shrinks gradually, hits 0, reopens, or stays small.
4. **Correlate ACKs and data:** determine whether the sender is constrained by `rwnd` or by `cwnd`, and check for retransmissions or rising RTT.
5. **Inspect the receiving application:** verify whether the process reads from the socket regularly, or is blocked by CPU, I/O, locks, or long synchronous processing.
6. **Re-measure after changes:** if you tune buffers or the data-reading model, capture again and compare throughput, latency, and advertised window.

Example: a client downloads data slowly from a server. The capture shows the server sending data while the client ACKs with a continuously shrinking window that hits 0. The server stops sending new data and periodically sends probes. This indicates the client is not consuming data fast enough. Check the client application, disk write speed, and socket reads. Increasing `cwnd` or changing congestion control algorithms will not solve the issue when the bottleneck is the client's `rwnd`.

If `rwnd` stays large while data still transmits slowly, investigate `cwnd`, RTT, packet loss, rate limits, CPU, and the network path. A large receive window only indicates the receiver is ready to accept more data; it does not prove the network has enough capacity to deliver it.

## 10. Common Misconceptions

- **"Window is the number of bytes already received."** It is the number of additional bytes the receiver advertises it can accept starting from the ACK, not the total data received.
- **"Window is the send buffer of the side emitting the segment."** The Window field describes the receiving capacity of the side advertising it.
- **"Window 0 means the connection is closed."** It usually means the receiver temporarily has no free buffer space; transmission can resume when the window reopens.
- **"Window Scale multiplies every Window value, including SYN."** Window Scale applies only after negotiation; Window values in SYN segments are not scaled.
- **"Window Scale is a single shared factor for both directions."** Each endpoint advertises the factor for its own receive window; the two directions can differ.
- **"Receive window and congestion window are the same thing."** `rwnd` protects the receiver's buffer; `cwnd` regulates in-flight data for network congestion control.
- **"A large window guarantees high throughput."** Throughput also depends on RTT, `cwnd`, packet loss, bandwidth, application processing, and system resources.

## 11. Key Takeaways

The 16-bit Window field in the TCP header advertises how much additional data the segment sender is able to receive. Combined with ACK, it defines the byte range the peer can send next. This mechanism is the basis of flow control and helps prevent receive buffer overflow.

Window Scale expands the window beyond the 65,535-byte limit by negotiating a shift factor in SYN. Zero window asks the peer to pause new data; persist probes help detect when the window reopens. When analyzing performance, examine the window in the proper direction, distinguish `rwnd` from `cwnd`, inspect the receiving application, and verify with packet captures rather than relying solely on socket state.