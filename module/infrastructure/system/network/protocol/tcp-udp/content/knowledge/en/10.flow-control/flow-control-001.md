# Send Buffer and Receive Buffer

Each TCP socket has OS-managed memory queues that decouple the application's processing rate from the network's transmission rate. The **send buffer** holds bytes that the application has written but TCP has not yet finished transmitting and acknowledging; the **receive buffer** holds bytes that have arrived at the local machine but the application has not yet finished reading. The size and state of these buffers affect the ability to transmit data continuously, latency, memory usage, and TCP's flow control mechanism.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, helping you understand how TCP transmits a connection-oriented byte stream and UDP transfers discrete datagrams, along with the trade-offs in ordering, reliability, and latency. This lesson focuses on send/receive buffers, how they relate to `send()`, `recv()`, ACKs, and the receive window, as well as how to observe them during network troubleshooting.

## Objectives

After this lesson, you will be able to:

- Distinguish between the send buffer and receive buffer of a TCP socket.
- Explain why a successful `send()` call does not mean the data has reached the application on the other machine.
- Describe how data is stored in the receive buffer and why `recv()` may return fewer bytes than requested.
- Explain the receive window (`rwnd`), window scaling, zero window, and window updates.
- Distinguish between flow control and congestion control.
- Estimate the impact of RTT, bandwidth, and window size on throughput.
- Configure and observe `SO_SNDBUF`, `SO_RCVBUF`, and operating system limits.
- Compare how UDP buffers handle datagrams and recognize buffer overflow conditions.

## 1. Where do socket buffers reside?

When an application creates a TCP socket, the kernel allocates connection management structures and memory to store sent/received data. The application interacts with the socket via APIs such as `send()`, `write()`, `recv()`, or `read()`. The kernel manages TCP segmentation, sequence numbers, ACKs, retransmissions, and data exchange with the network interface card (NIC).

Conceptual model:

~~~text
Application A
   | send()/write()
   v
[A's TCP Send Buffer]
   | TCP segment -> IP packet -> network link
   v
==================== Network ====================
   |
   v
[B's TCP Receive Buffer]
   | recv()/read()
   v
Application B
~~~

Buffers are memory inside the operating system, not a specific packet. They can hold many bytes belonging to multiple segments, or data arriving from a single segment can be read by the application across multiple calls.

Beyond socket buffers, there are other queues such as the network interface transmit queue, NIC DMA buffers, qdisc queues, and application buffers. You should not call all of these memory regions "TCP socket buffers"; they sit at different points along the data path and have their own limits.

## 2. TCP Send Buffer

The send buffer is a kernel memory region used to hold data that the application writes to a TCP socket. When the application calls `send()` or `write()`, the kernel may accept part or all of the bytes into the send buffer. TCP then places the data into segments, transmits them, and tracks the unacknowledged portion of the data.

A simple flow:

1. The application calls `send(fd, data, length, ...)`.
2. The kernel accepts some bytes into the send buffer if resources and space are available.
3. TCP selects eligible bytes to transmit based on connection state, receive window, congestion window, and path conditions.
4. Segments are sent out.
5. When ACKs acknowledge bytes, the kernel can free the corresponding memory from the send queue.
6. The application can continue writing more data as space becomes available in the buffer.

### send() does not wait for the peer's ACK

In the normal case, `send()` returns once some bytes are accepted by the kernel for sending. It does not wait for the peer to receive the bytes, nor does it wait for the peer application to read or process them.

Example:

~~~c
const char *message = "hello";
ssize_t n = send(fd, message, 5, 0);
~~~

If `n` equals 5, that indicates 5 bytes were accepted locally according to the API. It does not prove the 5 bytes were transmitted over the network or read by the peer. If the connection encounters an error afterward, the application may still receive an error on a subsequent operation.

Applications must also handle **partial writes**: `send()` can return a byte count smaller than the requested length. When that happens, the application needs to continue sending the remainder. On a nonblocking socket, if the send buffer has no space left, the call may return `EAGAIN` or `EWOULDBLOCK` instead of waiting.

### When does the send buffer become full?

If the application writes data faster than TCP can transmit it and have it acknowledged, data accumulates in the send buffer. When no space remains:

- A blocking socket may cause `send()` to wait until space is available or an error occurs.
- A nonblocking socket may return `EAGAIN`/`EWOULDBLOCK`; the application must wait for the socket to become writable and retry.
- Some APIs may return the number of bytes partially written before running out of space.

This is a form of backpressure: the application's write rate must adapt to the rate at which the system can move data out. If the application ignores backpressure and keeps accumulating data in its own queue, latency and memory usage can grow.

## 3. TCP Receive Buffer

The receive buffer holds TCP data that has arrived at the local machine but has not yet been read by the application. TCP checks sequence numbers, handles out-of-order data, discards duplicates, and places bytes into the receive stream in order.

When the application calls `recv()`, the kernel pulls bytes from the receive stream and returns them to the application. If the application reads slowly, data continues to accumulate in the receive buffer.

Example:

~~~c
char buffer[4096];
ssize_t n = recv(fd, buffer, sizeof(buffer), 0);
~~~

If `n` equals 1200, the application has read 1200 bytes. There is no requirement that `recv()` must return the full 4096 bytes. It can return fewer due to the amount of data currently available, socket state, or execution conditions. Because TCP is a byte stream, a single `recv()` call does not correspond to one message or one TCP segment.

### Reading data frees up space

When the application reads bytes from the receive buffer, the kernel gains more space to accept new data. This relates directly to flow control: the receiving TCP advertises a receive window to inform the sender how much unacknowledged data it can still send to the receiver.

If application B stops reading for a long time, the receive buffer can fill up. B will advertise a shrinking window and may eventually advertise a zero window. A must reduce or pause sending new data until B can accept more.

The receive buffer does not necessarily contain only contiguously ordered bytes. TCP can temporarily hold out-of-order segments while waiting for missing bytes. Even so, the application will only read an in-order byte stream.

## 4. Receive Window and Flow Control

TCP uses the **receive window (`rwnd`)** to protect the receiving host from buffer overflow. The receiver advertises a window value in the TCP header; this value tells the sender how many additional bytes it can send without yet being acknowledged, measured from the current acknowledgment point.

A simple visualization:

~~~text
B's Receive Buffer
+------------------------------------------+
| Bytes received, not yet read by app      |
+------------------------------------------+
                                           | free space
                                           v
                                 Receive window (rwnd)
~~~

When the application reads data, the free space grows. B can advertise a larger window in an ACK or a window update segment. A uses that information to resume sending.

### Example of a changing window

Suppose the receive buffer has an advertisable capacity of 16 KiB:

| Event | Occupied data | Remaining advertised window |
|---|---:|---:|
| Initial | 0 KiB | 16 KiB |
| B receives data | 8 KiB | 8 KiB |
| Application reads 6 KiB | 2 KiB | Can increase to 14 KiB |
| Application stops reading, B receives more data | 16 KiB | 0 KiB |
| Application reads more data | 10 KiB | Can reopen the window |

The numbers above are illustrative only. Actual window calculation also depends on TCP window scale, allocated socket memory, advertisement thresholds, and OS policies.

### 16-bit window and Window Scale

The Window field in the basic TCP header is 16 bits wide, so the maximum unscaled value is 65,535 bytes. On connections with high bandwidth or large RTT, that size can be too small to keep enough data in flight on the path.

TCP provides the **Window Scale** option negotiated during SYN/SYN-ACK. The scale factor applies to Window fields after the handshake completes, allowing receive windows larger than 65,535 bytes to be advertised. This option cannot be arbitrarily enabled mid-connection if the two endpoints did not negotiate it during the handshake.

### Zero window

If the receive buffer has no room left for additional bytes, the receiver can advertise a window of 0. The sender must stop sending new data beyond that window. However, TCP still needs a mechanism to detect when the receiver has room again.

TCP uses **zero-window probing** or a persist mechanism: the sender periodically sends a probe to ask whether the window has opened. The receiver responds with an ACK/window update carrying the current window value. This mechanism prevents both sides from waiting forever if a window update is lost.

Once the application reads data and frees buffer space, the receiver advertises a positive window. The sender can resume transmitting data according to the new window.

## 5. Flow Control vs. Congestion Control

Both mechanisms limit the amount of data in transit, but they protect different components.

| Mechanism | Protects | Signal/policy |
|---|---|---|
| Flow control | Receiver's buffer and processing capacity | Receive window (`rwnd`) advertised by the receiver |
| Congestion control | Network and routers along the path | Congestion window (`cwnd`) adjusted by the sender per TCP algorithm |

The amount of data TCP can have in flight is typically bounded by both `rwnd` and `cwnd`. You can think of the effective limit as approximately the smaller of these two windows:

\[
\text{effective send window} \approx \min(rwnd, cwnd)
\]

This is a conceptual model for understanding the unacknowledged data limit; actual TCP algorithms and implementation conditions include additional details.

Examples:

- If the receiver advertises only `rwnd = 8 KiB` while `cwnd = 64 KiB`, the sender is still limited to 8 KiB to protect the receive buffer.
- If the receiver advertises `rwnd = 128 KiB` while congestion control only allows `cwnd = 24 KiB`, the sender is limited to 24 KiB to avoid overloading the network.

Increasing the receive buffer does not automatically increase speed if the bottleneck is congestion control, bandwidth, RTT, or the sending application.

## 6. Buffer Size, RTT, and Throughput

A TCP connection needs enough data in flight to utilize the path's bandwidth. A useful metric is the **Bandwidth-Delay Product (BDP)**:

\[
BDP = \text{bandwidth} \times RTT
\]

If bandwidth is measured in bits/second and RTT in seconds, divide the result by 8 to convert to bytes.

For example, a link with 100 Mbit/s bandwidth and 40 ms RTT:

\[
BDP = \frac{100\,000\,000 \times 0.04}{8}
= 500\,000 \text{ bytes}
\]

To keep the link continuously busy, the connection must be able to sustain an amount of in-flight data on the order of the BDP, assuming other factors allow it. If the receive window or congestion window is much smaller than the BDP, throughput can be constrained because the sender must wait for ACKs before sending more.

BDP is an estimation tool, not a rule that every socket must set its buffer to that exact number. TCP autotuning, window scaling, application read/write patterns, memory limits, and OS policies all affect the required size.

### Buffers that are too small or too large

- **Too small:** can limit in-flight data, reducing throughput on high-RTT paths.
- **Too large:** can allow queues of data to build up for a long time, increasing latency when the application or link cannot keep up. This is one contributing factor to bufferbloat.
- **Imbalanced:** a large send buffer while the peer reads slowly can hold large amounts of unprocessed application data; a receive buffer that is too small can cause the sender to frequently be limited by `rwnd`.

The right size depends on the workload. A bulk file transfer service, an interactive API, and a real-time application have different data characteristics.

## 7. Configuring SO_SNDBUF and SO_RCVBUF

Socket APIs commonly provide:

- `SO_SNDBUF`: requests the send buffer size.
- `SO_RCVBUF`: requests the receive buffer size.

C example:

~~~c
#include <sys/socket.h>
#include <stdio.h>

int send_size = 256 * 1024;
int recv_size = 256 * 1024;

if (setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
               &send_size, sizeof(send_size)) == -1) {
    perror("SO_SNDBUF");
}

if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &recv_size, sizeof(recv_size)) == -1) {
    perror("SO_RCVBUF");
}
~~~

To read back the value reported by the OS:

~~~c
int actual_size;
socklen_t size_len = sizeof(actual_size);

if (getsockopt(fd, SOL_SOCKET, SO_SNDBUF,
               &actual_size, &size_len) == 0) {
    printf("send buffer: %d\n", actual_size);
}
~~~

The requested value is not necessarily equal to the allocated value. The kernel may enforce minimum/maximum limits, account for memory management overhead, or adjust dynamically.

### Linux differences

Linux has system-wide limits related to socket memory and TCP buffers. TCP can automatically tune the receive buffer within a configured range. Setting `SO_RCVBUF` in an application can affect or cap autotuning depending on configuration and kernel version.

On Linux, the `SO_SNDBUF`/`SO_RCVBUF` value read back may be larger than the requested value because the kernel doubles it to account for bookkeeping overhead. Therefore, you should not directly compare returned numbers across operating systems without checking documentation.

Commonly inspected Linux system parameters include `net.core.rmem_max`, `net.core.wmem_max`, and the TCP receive/send buffer thresholds under `net.ipv4`. Only administrators who understand the actual workload should change system-wide limits; increasing these values can raise RAM consumption.

### Windows and other platforms

Winsock also provides `SO_SNDBUF` and `SO_RCVBUF`, but defaults, allocation behavior, limits, and interactions with autotuning differ from Linux. BSD and macOS also have their own policies.

Cross-platform applications should:

1. Call `setsockopt()` and check for errors.
2. Read the value back with `getsockopt()` if verification is needed.
3. Measure throughput, latency, and memory under realistic load.
4. Consult the target OS documentation rather than assuming the same value has the same meaning on every platform.

## 8. Blocking, Nonblocking, and Backpressure

How an application invokes socket calls determines how it reacts when a buffer is full or empty.

### Blocking sockets

With a blocking socket:

- `send()` may block when the send buffer lacks sufficient space.
- `recv()` may block when no data is yet available to return.
- Calls may return fewer bytes than requested; blocking does not mean waiting for the entire application buffer to be filled or drained.

If a thread blocks in `send()`, it usually indicates that more data cannot currently be accepted into the local buffer. Applications should use timeouts or an appropriate processing architecture to avoid holding threads indefinitely.

### Nonblocking sockets

With a nonblocking socket:

- `send()` may return a partial write or `EAGAIN`/`EWOULDBLOCK` when no space remains.
- `recv()` may return `EAGAIN`/`EWOULDBLOCK` when no bytes are currently available to read.
- The application uses `select()`, `poll()`, `epoll`, or an equivalent mechanism to wait for socket readiness.

Writable readiness does not mean an entire large message will be sent in one call. The application still needs to track offsets and send the remaining bytes when the socket becomes writable again.

### Application-layer backpressure

If an application receives data but processes it slowly, bound internal queues instead of reading endlessly from the socket and holding everything in RAM. When the application queue reaches a threshold, the application can pause reading from the socket. The TCP receive buffer gradually fills and the receive window shrinks, causing the sender to throttle or pause its send rate.

This is how backpressure propagates from the receiving application through TCP back to the sending application. It helps keep memory within bounds and prevents producers from generating data faster than consumers can process it.

## 9. How do UDP buffers differ from TCP?

UDP also has send and receive buffers at the socket layer, but data semantics differ from TCP.

| Characteristic | TCP | UDP |
|---|---|---|
| Unit received by app | Byte stream | Individual datagram |
| Send/receive boundaries | Does not preserve message boundaries | Preserves datagram boundaries |
| Full receive buffer | Receive window shrinks; may advertise zero window | Incoming datagrams may be dropped if no space remains |
| Flow control | Built-in `rwnd` | No receive-window flow control at UDP layer |
| Sending when buffer is full | Blocking may wait; nonblocking may return EAGAIN or partial send | Typically a datagram is sent whole or the call fails; no partial datagram in normal semantics |
| Retransmission | Handled by TCP | Application-designed if needed |

If the UDP receive buffer is full, the kernel may discard newly arriving datagrams. The sender does not automatically receive a standard notification that a datagram was dropped due to a full receive buffer. Applications can use payload sequence numbers, socket metrics, or system statistics to detect datagram loss.

If the buffer passed by the application to `recvfrom()` is smaller than the datagram, the datagram data may be truncated depending on the API/OS. Some APIs allow detecting truncation, such as the `MSG_TRUNC` flag. Applications must allocate buffers large enough for expected datagrams and check receive flags/results.

UDP has no built-in flow control like TCP. If the receiver processes slowly, the sender can keep transmitting until datagrams are dropped or the application throttles itself. Real-time application protocols often need rate limiting, packet-loss tracking, and avoidance of flooding the receiver with too many datagrams.

## 10. Reading Buffer and Flow Control Signals in Wireshark

When analyzing a TCP stream, inspect:

- `tcp.window_size_value`: the window value advertised in the header.
- `tcp.window_size`: the window calculated by Wireshark taking window scaling into account, if present.
- `tcp.analysis.zero_window`: Wireshark detects the receiver advertising a zero window.
- `tcp.analysis.window_update`: segment analyzed as a window update.
- `tcp.analysis.zero_window_probe`: probe associated with zero window if identified.

Filter field names may vary across Wireshark versions. You can select a field in Packet Details and use the filter builder instead of guessing names.

A typical sequence:

1. The receiver advertises a shrinking receive window.
2. The receiver sends window = 0 because the buffer is full.
3. The sender pauses new data and may send zero-window probes.
4. The receiving application reads data, freeing the buffer.
5. The receiver sends a window update with a positive window.
6. The sender resumes transmitting within the new limit and congestion window.

Do not conclude from a zero window alone that the network is congested. Zero window usually indicates the receiver has no space left or the receiving application is not reading fast enough. Congestion control is a different issue related to path capacity.

## 11. Diagnostic Example: Slow-Reading Receiving Application

A TCP service receives data from a client, but a worker's CPU is busy handling another task. The worker does not call `recv()` for a period of time.

You may observe the following sequence:

- The server's receive buffer gradually accumulates data.
- The receive window advertised by the server decreases.
- When the buffer reaches its limit, the server advertises a zero window.
- The client stops sending new data, even though the client application still wants to send.
- When the worker resumes reading, the server advertises a window update.
- The client resumes sending.

How to investigate:

1. Inspect the capture to pinpoint when zero window begins.
2. Check whether the server process is reading the socket or blocked in other processing.
3. Inspect buffer sizes and the number of bytes the application holds in queues.
4. Measure per-message processing time and data consumption rate.
5. Evaluate whether increasing concurrency, slowing down the producer, or bounding internal queues resolves the bottleneck better than increasing the buffer.

If you only increase `SO_RCVBUF`, the slow-read issue may appear later, but it will still occur. Larger buffers can also increase the time data waits in queues before the application processes it.

## 12. Common Misconceptions

- **"send() returning means the peer received the data."** False. The data may have only been accepted into the sender's kernel buffer.
- **"recv() always returns the exact number of bytes sent."** False. TCP is a byte stream; a single receive call may return fewer bytes than requested.
- **"A full send buffer definitely means the network is congested."** Not necessarily. A slow-reading peer, small receive window, overly fast sending application, or congestion control can all limit the rate.
- **"Zero window means congestion window equals 0."** False. Zero window is the receive window advertised by the peer; congestion window is a sender-managed limit.
- **"Increasing SO_RCVBUF always increases throughput."** False. It only helps when the receive buffer/window is the bottleneck; throughput also depends on RTT, congestion window, CPU, and the application.
- **"SO_SNDBUF equals the exact number of un-ACKed data bytes."** Not necessarily. The kernel incurs overhead, data can be in various states, and memory accounting depends on the OS.
- **"UDP also stops automatically when the receiver runs out of buffer."** False. UDP has no built-in flow control; datagrams can be dropped when the receive buffer is full.
- **"Larger buffers are always better."** False. Large buffers can increase RAM usage and latency caused by long queues.

## 13. Self-Check

**Question 1:** `send()` returns a byte count equal to the data length. What does that prove?

**Answer:** The sending kernel accepted that number of bytes according to the API. It does not prove the peer TCP received the data or the peer application processed it.

**Question 2:** Why can a slow-reading application cause a TCP sender to stop sending?

**Answer:** Data accumulates in the receive buffer. The receiver shrinks `rwnd` and may advertise a zero window, forcing the sender to reduce or pause unacknowledged data.

**Question 3:** How do `rwnd` and `cwnd` differ?

**Answer:** `rwnd` is advertised by the receiver to protect its receive buffer; `cwnd` is adjusted by the sender to control network congestion. Data in flight is bounded by both.

**Question 4:** If the UDP receive buffer becomes full, what typically happens?

**Answer:** New datagrams may be dropped. UDP does not automatically advertise a receive window or retransmit lost datagrams.

**Question 5:** Why measure BDP when evaluating buffers on a high-RTT path?

**Answer:** BDP estimates how much data needs to be in flight to utilize bandwidth. A window too small relative to BDP can cap throughput, though buffer values must still fit memory and workload constraints.

**Question 6:** To confirm the peer has processed a critical request, is waiting for a TCP ACK enough?

**Answer:** No. A TCP ACK confirms bytes at the peer's TCP stack; the application needs a business-layer response to confirm the request was processed.

## Key Takeaways

The send buffer holds bytes handed off by the application to the kernel for TCP transmission and acknowledgment; the receive buffer holds arrived bytes for the application to read in order. `send()` does not imply peer receipt, and `recv()` does not preserve message boundaries. The receive window (`rwnd`) reflects the peer's receive capacity and enables flow control; the congestion window (`cwnd`) limits sending according to network conditions. When the receiver reads slowly, the window can drop to zero and the sender pauses until a window update arrives. UDP keeps datagrams separate but has no built-in flow control, so a full receive buffer can drop datagrams. Always measure workload and BDP before tuning buffer sizes, and verify differences across operating systems.
