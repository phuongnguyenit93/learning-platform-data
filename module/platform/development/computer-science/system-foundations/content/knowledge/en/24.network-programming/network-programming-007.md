# Send Buffers, Receive Buffers, Backpressure, and Bounding In-Flight Data

A server can receive data faster than the application processes it. A client can generate requests faster than the network transmits them. If a system simply keeps accepting and queuing data, memory grows until the process or host runs out of resources. If a system discards data arbitrarily, connections fail or the application loses information. Network programming therefore requires managing **send buffers, receive buffers, application queues, and backpressure** as parts of a single cohesive design.

When using TCP, the kernel maintains send and receive queues for each socket. The send buffer holds data awaiting transmission or acknowledgment; the receive buffer holds bytes that have arrived but have not yet been read by the application. TCP uses a receive window to tell the sender how much additional data it can accept. If the application reads slowly, the receive buffer gradually fills, the receive window shrinks, and eventually it can drop to zero; the sender must slow down or pause sending under flow control.

UDP lacks built-in flow control and retransmission like TCP. If the application cannot keep up with incoming packets, datagrams can be dropped when the socket queue fills up. Thus, UDP systems must design their own pacing, queue limits, feedback mechanisms, or appropriate drop policies.

**Larger buffers do not automatically make the network faster.** Buffers that are too small can leave the link underutilized; buffers that are too large can hold queued data too long, increasing latency and creating bufferbloat. Good design bounds pending data across both application and kernel, measures throughput alongside tail latency, and applies backpressure before memory grows out of control.

## Learning Objectives

After this lesson, you can:

1. Distinguish buffers in the application, libraries, kernel sockets, and network devices.
2. Describe the data path through TCP send buffers, receive buffers, and the NIC.
3. Explain the meaning of SO_SNDBUF, SO_RCVBUF, and how Linux reports buffer sizes.
4. Distinguish socket buffers from the TCP receive window, congestion window, and application queues.
5. Explain TCP flow control and how the receive window exerts backpressure on the sender.
6. Contrast UDP buffering and drop behavior with TCP.
7. Handle partial send/recv, EINTR, EAGAIN, and EWOULDBLOCK on non-blocking sockets.
8. Design bounded queues, high/low watermarks, and backpressure policies.
9. Estimate required buffering using the bandwidth-delay product (BDP).
10. Recognize bufferbloat and trade-offs among throughput, latency, and memory footprint.
11. Bound pending data per connection and server-wide.
12. Observe socket queues, socket memory, TCP/UDP drops, and network throughput on Linux.
13. Design benchmarks and troubleshoot when sender and receiver fall out of pace.

## 1. Buffer Layers in the Network Data Path

### 1.1. Application Buffers

Applications often maintain their own queues before sending data and after receiving data. For instance, a server may read requests from a socket, place them in a work queue, and hand them to workers for processing.

Application buffers decouple network speeds from business-logic speeds. However, if a queue is unbounded, clients can keep pushing requests while workers are already overloaded. RAM then grows with queued requests and latency grows with queue length.

An application queue should have explicit limits:

- Maximum number of messages.
- Maximum total bytes.
- Maximum single message size.
- Maximum wait time.
- Per-client limits and a server-wide limit.

Byte-based limits are usually more important than message-count limits, because a single message can range from a few dozen bytes to many megabytes.

### 1.2. Library and Runtime Buffers

Some network libraries, TLS stacks, or runtimes maintain their own buffers. For example, TLS may hold records being encrypted/decrypted; an async runtime may keep task queues or buffer pools.

These buffers live outside kernel socket buffers. Increasing SO_SNDBUF does not automatically enlarge application or TLS queues. Conversely, large application queues can consume lots of RAM even when socket buffers are small.

### 1.3. Kernel Socket Send Buffer

With TCP, data sent via send()/write() is normally accepted by the kernel into the socket's send buffer. The TCP stack manages unacknowledged bytes, segments data, handles retransmissions, and coordinates with congestion control.

The send buffer can hold data not yet transmitted because the receive window or congestion window does not yet allow it, data awaiting ACK, and kernel packet-management structures. Kernel memory accounted to a socket also includes packet/metadata overhead, not merely payload bytes.

### 1.4. Kernel Socket Receive Buffer

Received data is kept by the kernel in socket queues until the application calls recv()/read() to retrieve it. With TCP, this is an ordered, protocol-checked byte stream. With UDP, the queue holds discrete datagrams.

If the application does not read fast enough, the receive queue grows. As the TCP receive buffer approaches capacity, TCP shrinks the advertised receive window so the sender slows down. With UDP, datagrams arriving when the queue is full may be dropped.

### 1.5. NIC Buffers and Queues

A network interface card (NIC) has receive/transmit descriptor rings and DMA buffers. Drivers, NAPI/interrupt processing, and the kernel network stack work together to move incoming and outgoing data.

NIC rings are not the same as socket buffers. A full NIC ring can cause drops before packets ever reach sockets; a full socket receive queue causes drops at the socket layer. Diagnosis requires identifying which layer dropped packets.

### 1.6. Data Path Diagram

~~~text
Sending application
    │
    ▼
Application output queue
    │ send()/write()
    ▼
TCP socket send buffer
    │ TCP/IP stack, congestion control
    ▼
qdisc / NIC transmit queue
    │ DMA
    ▼
Network
    │
    ▼
NIC receive ring / driver
    │
    ▼
IP/TCP processing
    │
    ▼
TCP socket receive buffer
    │ recv()/read()
    ▼
Application input queue
    │
    ▼
Worker / business logic
~~~

Each layer has its own limits and error signals. Backpressure works effectively when propagated backward from workers to application input, then to the TCP receive window or sender control protocol.

## 2. TCP Send Buffer and What send() Means

### 2.1. send() Does Not Mean Data Reached the Peer Application

When send(fd, data, length, 0) returns a positive byte count, that result usually only indicates that the local kernel accepted that many bytes for transmission processing. It does not prove:

- Data has left the NIC.
- Data has reached the destination host.
- Remote TCP has ACKed it.
- The remote application has called recv().
- The remote application has processed or persisted the data.

A TCP ACK confirms that data was received by the peer's TCP stack per the protocol; ACK also does not prove the application processed the message. If business-level confirmation is required, the application needs a protocol-layer response or acknowledgment.

### 2.2. Partial Send

send() can return fewer bytes than requested. This is normal, particularly on non-blocking sockets or when buffers/queues lack free space.

The application must track the sent offset and resume with the remaining bytes. Ignoring the return value can silently drop the tail of a message.

### 2.3. Send Buffer Full

With blocking sockets, send() can block until space opens or sending conditions change. With non-blocking sockets, the operation may return -1 with errno set to EAGAIN or EWOULDBLOCK.

Do not handle this by tightly looping send() when no space is available; that creates a busy loop and wastes CPU. Wait until the socket becomes writable via poll, epoll, or the corresponding event-loop mechanism.

### 2.4. TCP Send-Q

In ss, the Send-Q column for an established TCP connection generally reflects data waiting to be acknowledged by the peer as reported by the tool. It is neither identical to total application queues nor the maximum capacity of the send buffer.

If Send-Q stays elevated, the sender may be producing data faster than ACK/link rates allow, the receiver may be window-limited, congestion control may be throttling transmission, or the network path may have issues. Inspect RTT, retransmissions, congestion window, and whether the application continues enqueuing data.

### 2.5. TCP Preserves Byte Order, Not Message Boundaries

TCP is a byte stream. One send does not correspond to one recv. The receiver may get part of a message, multiple messages merged together, or arbitrary byte chunks.

Applications need framing such as length prefixes, delimiters with escaping, or fixed-size records. Parsers must also enforce maximum frame lengths so a peer cannot declare an enormous message and force unbounded memory allocation.

## 3. TCP Receive Buffer and Flow Control

### 3.1. Receive-Q

For an established TCP connection, Recv-Q in ss typically shows the number of bytes received that the application has not yet read from the socket. If Recv-Q grows steadily, the application may be reading slowly or blocked in downstream processing after reading.

For a socket in LISTEN state, Recv-Q means something else: the number of connections awaiting accept() in the completed accept queue; Send-Q typically reflects the backlog cap as reported by ss. Do not apply the established-socket interpretation of Recv-Q to listening sockets.

### 3.2. TCP Advertised Receive Window

A TCP receiver advertises a receive window (rwnd) to tell the sender how much additional data it can accept. As the application reads data from the socket, space in the receive buffer frees up and the window can open again.

~~~text
Application reads slowly
       │
       ▼
TCP receive buffer fills up
       │
       ▼
Free space shrinks
       │
       ▼
Advertised receive window narrows
       │
       ▼
Sender reduces allowed in-flight data
~~~

This is TCP flow control. It protects the receiver from having its buffer overrun by the sender.

The advertised receive window is not simply SO_RCVBUF minus Recv-Q. The kernel also accounts for packet overhead, memory already used, and TCP/window-scaling rules; therefore, you cannot deduce exact rwnd from a single socket option or queue figure alone.

### 3.3. Zero Window

If the receive buffer has no space left, the receiver can advertise a window of zero. The sender pauses sending new data and uses persist/zero-window probes to check when the receiver opens the window again.

Zero window signals that the receiver cannot accept more data at that moment. It is not necessarily a network failure; the receiving application may simply be slow, paused, or have a full worker queue.

### 3.4. Receive Window vs. Congestion Window

These two windows serve different roles:

- **Receive window (rwnd):** limit advertised by the receiver to protect the receive buffer.
- **Congestion window (cwnd):** limit maintained by sender congestion control to avoid overloading the network.

The amount of data TCP can inject into the network is constrained by both, along with unacknowledged data and other limits. Increasing the receive buffer does not lift the congestion window limit; increasing the congestion window does not permit exceeding the receive window.

### 3.5. TCP Window Scaling

The window field in the basic TCP header has a limited bit width. The window scaling extension is negotiated during the handshake to represent larger receive windows, which are essential on high-bandwidth, high-RTT paths.

If window scaling is not negotiated, the receive window can cap throughput on high-BDP paths. Raising SO_RCVBUF should go hand in hand with checking window scaling, autotuning, and system limits.

## 4. UDP Receive Queue and Packet Loss Limits

### 4.1. UDP Has No Built-In Flow Control

UDP sends independent datagrams. The sender does not know whether the receiver read a datagram unless the application builds explicit feedback. UDP does not automatically slow down based on the peer's receive buffer like TCP.

If datagrams arrive faster than the application processes them, the socket receive queue grows. Once the queue is full, the kernel can drop incoming datagrams or drop according to resource and processing-path policies.

### 4.2. Datagram Boundaries

Unlike TCP, UDP preserves datagram boundaries. Each recvfrom()/recvmsg() receives one datagram; if the user-space buffer is smaller than the datagram, trailing bytes can be truncated depending on API/flag semantics. Applications should size buffers for valid datagrams and check MSG_TRUNC when using recvmsg() if truncation detection is needed.

### 4.3. SO_RCVBUF with UDP

Increasing the receive buffer helps absorb short bursts while workers catch up. However, it does not make UDP reliable and does not fix a receiver that is persistently slower than the sender. If the average arrival rate exceeds the consumption rate, the queue will eventually fill.

Combine buffering with:

- Sender-side rate limiting or pacing.
- Datagram/second and byte/second limits.
- A worker pool with known capacity.
- Clear drop policies under overload.
- Sequence numbers to detect lost packets.
- Application-layer retransmission or repair if data requires reliability.

### 4.4. UDP Drops at Different Layers

Datagrams can be dropped at the NIC ring, softnet backlog, firewall, socket receive queue, or inside the application due to insufficient buffers. Raising SO_RCVBUF only addresses certain socket receive-queue drops; it will not fix drops at the NIC or along the network path.

## 5. SO_SNDBUF and SO_RCVBUF on Linux

### 5.1. Reading and Setting Socket Buffers

Applications can set socket options via setsockopt() and read current values via getsockopt().

~~~c
#include <stdio.h>
#include <sys/socket.h>
#include <sys/types.h>

int show_socket_buffers(int fd) {
    int send_size = 0;
    int recv_size = 0;
    socklen_t len = sizeof(int);

    if (getsockopt(fd, SOL_SOCKET, SO_SNDBUF,
                   &send_size, &len) != 0) {
        perror("getsockopt SO_SNDBUF");
        return -1;
    }

    len = sizeof(int);
    if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
                   &recv_size, &len) != 0) {
        perror("getsockopt SO_RCVBUF");
        return -1;
    }

    printf("SO_SNDBUF reported: %d bytes\n", send_size);
    printf("SO_RCVBUF reported: %d bytes\n", recv_size);
    return 0;
}
~~~

Setting values:

~~~c
#include <stdio.h>
#include <sys/socket.h>

int set_socket_buffers(int fd, int send_size, int recv_size) {
    if (setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
                   &send_size, sizeof(send_size)) != 0) {
        perror("setsockopt SO_SNDBUF");
        return -1;
    }

    if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
                   &recv_size, sizeof(recv_size)) != 0) {
        perror("setsockopt SO_RCVBUF");
        return -1;
    }

    return 0;
}
~~~

These are requested values, not guarantees that the kernel will allocate that exact number of payload bytes. The kernel may enforce system-wide caps and bookkeeping overhead.

### 5.2. Linux Reports Doubled Sizes

On Linux, values passed to SO_SNDBUF and SO_RCVBUF are doubled by the kernel to account for socket bookkeeping overhead; getsockopt() typically returns the doubled value. Thus, if an application requests 256 KiB, the value read back may be close to 512 KiB, subject to system limits.

This is a Linux accounting detail, not a portable rule across operating systems. When measuring, distinguish requested value, reported socket limit, and actual payload capacity.

### 5.3. System Limits

Linux exposes parameters affecting socket memory, including:

- net.core.rmem_max: upper limit on receive buffer requested by applications via socket options.
- net.core.wmem_max: upper limit on send buffer requested by applications via socket options.
- net.core.rmem_default and net.core.wmem_default: default sizes on certain socket paths.
- net.ipv4.tcp_rmem: min/default/max for TCP receive buffer autotuning.
- net.ipv4.tcp_wmem: min/default/max for TCP send buffer.
- net.ipv4.tcp_moderate_rcvbuf: enables/disables TCP receive buffer autotuning on Linux.

Values and semantics can vary by kernel, distribution, and network namespace configuration. Use sysctl to inspect; do not change host-wide settings just to test one production application.

### 5.4. TCP Autotuning

Linux can dynamically tune TCP receive buffers based on connection conditions and data rates. When an application explicitly sets SO_RCVBUF, receive buffer autotuning for that socket is disabled under Linux semantics.

This means a hardcoded value that is too small can prevent the kernel from growing the receive buffer for high-BDP paths. Before hardcoding SO_RCVBUF, measure and verify why a cap is needed. With many connections, per-socket limits can significantly impact total RAM.

### 5.5. Bigger Buffers Are Not Always Better

Larger buffers can:

- Absorb bursts.
- Allow more outstanding data over high-RTT paths.
- Reduce stalls caused by overly small queues.

Yet they can also:

- Increase per-socket memory footprint.
- Mask slow consumers.
- Increase queueing latency and bufferbloat.
- Let large volumes of unprocessed data pile up before the system reacts.
- Lengthen recovery time after bursts.

Set limits based on workload, concurrent connection count, and RAM budget.

## 6. Estimating Buffers with Bandwidth-Delay Product

### 6.1. What Is BDP?

Bandwidth-delay product (BDP) is the amount of data that can be in flight during one RTT when the link runs at the target rate:

\[
BDP = Bandwidth \times RTT
\]

If bandwidth is measured in bits/second and RTT in seconds, the result is in bits. Divide by 8 to convert to bytes.

BDP helps estimate how much outstanding data is needed to keep the pipe full. It is not a mandatory exact setting for SO_RCVBUF or SO_SNDBUF, because TCP windows, congestion control, overhead, stream counts, and OS behavior all play a role.

### 6.2. Example: 1 Gbit/s and 40 ms RTT

\[
BDP = 1,000,000,000 \times 0.04
= 40,000,000\ bits
\]

\[
40,000,000 / 8 = 5,000,000\ bytes
\]

The path needs roughly 5 MB of outstanding data to fill the bandwidth over one RTT, in decimal units. If the TCP window is substantially smaller, throughput can be capped even though link capacity remains available.

### 6.3. BDP Is Not a Target to Grow Buffers Unboundedly

BDP describes data in flight on the link, not a rule that every socket must hold buffers equal to multiples of BDP. With 1,000 connections each holding several MB, total memory demand becomes huge.

Consider:

- Actual RTT and RTT distribution.
- Target bandwidth per connection and host total.
- Concurrent connection count.
- Receive window and congestion window.
- Memory overhead for packets/metadata.
- RAM and cgroup limits.
- Application queues before and after sockets.

### 6.4. Throughput, RTT, and Window

A simple model:

\[
Throughput \lesssim \frac{Window}{RTT}
\]

Here Window is the outstanding data bound by the receive window, congestion window, and other constraints. If RTT doubles while the window stays fixed, maximum throughput under this model can drop by half.

This is an approximation for understanding the relationship, not a substitute for congestion-control models or real measurements.

## 7. Backpressure in Applications

### 7.1. What Is Backpressure?

**Backpressure** is the mechanism that causes producers to slow down or stop generating data when consumers can no longer accept more. It propagates overload signals backward toward the data source to bound queues.

Server example:

1. Socket receives requests.
2. Parser pushes requests onto a worker queue.
3. Worker queue nears capacity.
4. Server pauses reading from the socket or rejects new requests.
5. TCP receive buffer gradually fills and advertised window shrinks.
6. Client TCP slows down or must wait.

Backpressure keeps memory bounded and turns overload into controlled waiting or rejection rather than OOM crashes.

### 7.2. Bounded Queues

A queue should bound both item count and byte size. For example:

- Maximum 1,000 messages.
- Maximum 16 MiB payload.
- Single message no larger than 256 KiB.
- Separate quota per client.
- Global quota across the whole server.

These numbers are examples only. Choose limits according to RAM, message size, worker count, and SLAs.

### 7.3. High Watermark and Low Watermark

Use two thresholds to avoid rapid toggling of reads:

- **High watermark:** when the queue exceeds this threshold, pause accepting more data or stop reading from the socket.
- **Low watermark:** when the queue falls below this threshold, allow reading again.

~~~text
Queue bytes
    ▲
    │       PAUSE reads
HIGH├────────────────────────
    │       queue drains
    │
LOW ├────────────────────────
    │       RESUME reads
    └────────────────────────> time
~~~

The gap between high and low creates hysteresis, preventing oscillation when the queue hovers near a single threshold.

### 7.4. Backpressure Across Layers

- If the application output queue is full, stop accepting new work that produces output.
- If the worker queue is full, pause socket reads or reject requests.
- If the socket send buffer is full, hold unsent bytes in a bounded queue and wait for a writable event.
- If a UDP receiver is overloaded, throttle senders or drop per policy.
- If total server memory nears budget, enforce global admission control.

Simply pausing recv() is not enough if the application keeps enqueuing work from other sources. Backpressure must connect the actual producer and consumer.

### 7.5. Drop, Reject, or Block?

| Policy | When Suitable | Risks |
| --- | --- | --- |
| Block producer | Producer can wait in a controlled way | Can deadlock if locks/workers form cycles |
| Pause socket reads | TCP services able to leverage flow control | Keeps connections open longer, raising open connection count |
| Reject request | APIs able to return overload/busy | Clients must retry with backoff |
| Drop data | Telemetry/metrics data that can tolerate loss | Sample loss; must count drops |
| Priority load shedding | Mix of critical and non-critical requests | More complex policy |
| Persist queue | Must survive restarts and long bursts | Adds I/O, durability, and operational complexity |

Client-side retries need exponential backoff and jitter. If all clients retry simultaneously, the system can suffer a retry storm.

## 8. Non-Blocking Sockets and Handling Partial I/O

### 8.1. Non-Blocking Send

With non-blocking sockets, send() may transmit only part of the data. The remainder must stay in the application output queue.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/types.h>

int flush_output_queue(int fd, struct output_queue *q) {
    while (!queue_empty(q)) {
        const void *data;
        size_t length;

        queue_peek_contiguous(q, &data, &length);

        ssize_t n = send(fd, data, length, MSG_NOSIGNAL);

        if (n > 0) {
            queue_consume(q, (size_t)n);
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n < 0 &&
            (errno == EAGAIN || errno == EWOULDBLOCK)) {
            /* Keep remainder; wait for EPOLLOUT and try again. */
            return 0;
        }

        /* Connection error or other send failure. */
        return -1;
    }

    /* Queue empty: unregister EPOLLOUT to avoid busy loop. */
    return 0;
}
~~~

struct output_queue and queue_* represent a conceptual application queue interface. The key point is to remove from the queue only the exact number of bytes send() actually accepted. On EAGAIN, do not discard the remainder and do not hot-loop; wait until the socket is writable.

MSG_NOSIGNAL suppresses SIGPIPE on Linux when the peer closes the connection; other platforms may use different mechanisms. The application still must handle EPIPE or connection errors.

### 8.2. Enable EPOLLOUT Only When Needed

TCP sockets are writable most of the time. Keeping EPOLLOUT constantly registered in an edge-triggered or level-triggered event loop can trigger continuous events and waste CPU.

A common policy:

1. When the output queue transitions from empty to non-empty, try sending immediately.
2. If everything sends, EPOLLOUT is not needed.
3. If send returns EAGAIN or unsent data remains, enable EPOLLOUT.
4. Once the queue empties, disable EPOLLOUT.
5. When the socket becomes writable again, continue draining the queue until empty or EAGAIN.

With edge-triggered epoll, drain until EAGAIN before waiting for the next event so ready data is not missed.

### 8.3. Non-Blocking Receive

When reading TCP, applications usually loop reads until EAGAIN or until the bounded queue hits the high watermark.

~~~c
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

int read_socket(int fd, struct input_queue *q) {
    unsigned char buffer[16 * 1024];

    while (!input_queue_at_high_watermark(q)) {
        size_t capacity = input_queue_writable_capacity(q);
        if (capacity == 0)
            return 0;

        size_t want = capacity < sizeof(buffer) ? capacity : sizeof(buffer);
        ssize_t n = recv(fd, buffer, want, 0);

        if (n > 0) {
            if (input_queue_append(q, buffer, (size_t)n) != 0) {
                /* Insufficient capacity: apply backpressure. */
                return -1;
            }
            continue;
        }

        if (n == 0) {
            /* Peer closed sending direction cleanly. */
            return 1;
        }

        if (errno == EINTR) {
            continue;
        }

        if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return 0;
        }

        return -1;
    }

    /* Queue full: temporarily disable EPOLLIN, re-enable below low watermark. */
    return 0;
}
~~~

Both queue and parser must enforce their own limits. If a parser can construct a large object from a byte stream, check the length prefix before allocating. When the queue hits the high watermark, pause reading; once workers drain it below the low watermark, re-enable EPOLLIN.
In this example, input_queue_writable_capacity() is a conceptual helper returning available space before the queue's hard limit. recv() is bounded by that capacity so data is not read off the socket only to discover the queue cannot hold it. The event loop should ensure capacity checks and appends are serialized or use reservations if multiple threads access the queue.

### 8.4. TCP Half-Close

recv() returning 0 means the peer closed its sending direction (FIN received) and no bytes remain to read at that moment. The TCP connection can still permit local sending depending on state; applications should not always treat recv=0 as an immediate close of both directions.

## 9. UDP and Application-Layer Backpressure

### 9.1. sendto Does Not Guarantee Delivery

A successful sendto() usually means only that the local kernel accepted the datagram for transmission. UDP does not wait for peer ACKs and does not retransmit lost datagrams.

If the local send buffer is full or resources are insufficient, sendto may block or return an error depending on socket mode. Yet sendto succeeding does not tell you whether the receiver still has room in its queue.

### 9.2. Full Receive Queue

When a UDP receive queue fills up, incoming datagrams can be dropped. The sender receives no standard flow-control signal like TCP provides. When throttling is needed:

- Send application-layer credit/window feedback.
- Use rate limits/pacing.
- Cap burst sizes.
- Prioritize high-value message types.
- Count drops and report overload state.
- Implement application-level retransmission or repair if data is critical.

### 9.3. Detecting UDP Receive Queue Overflow

Linux supports ancillary data SO_RXQ_OVFL on certain sockets to provide a counter of packets dropped at the socket receive queue. Applications enable the socket option and read control messages from recvmsg().

This counter helps pinpoint socket-queue drops, though it does not include packets lost at the NIC, network, or other layers. Combine it with interface and kernel statistics.

### 9.4. Do Not Use Unbounded Queues to Hide Packet Loss

A large queue can delay drops but cannot fix consumption lagging behind arrival rates over time. For real-time data such as telemetry, audio, or game state, dropping stale data to keep fresh updates is often better than processing an outdated backlog. For financial transactions or control commands, dropping may be unacceptable; use a reliable transport or protocol-level acknowledgments.

## 10. Bufferbloat and Queueing Latency

### 10.1. What Is Bufferbloat?

**Bufferbloat** occurs when network queues hold too much data, forcing packets to wait a long time before transmission. Throughput may stay high while latency and jitter climb sharply.

A path with megabytes of buffering is not inherently faster. Once queues fill up, new packets sit behind large amounts of queued data; interactive applications experience high delay even with zero packet loss.

### 10.2. Queueing Delay

If a queue holds Q bytes and the link drains at R bytes/second, waiting time is roughly:

\[
Queueing\ delay \approx \frac{Q}{R}
\]

For instance, a 2 MB queue on a 10 MB/s link can introduce around 0.2 seconds of delay if that queue drains ahead of subsequent packets. This is a simplified estimate ignoring scheduling, packet priorities, and multiple flows.

### 10.3. Cumulative Delays Across Multiple Queue Layers

A request may wait across:

- Application output queue.
- TCP send buffer.
- qdisc.
- NIC transmit ring.
- Router/modem queues.
- Destination host receive queue.
- Application worker queue.

If every layer allows huge limits, total queueing delay can breach SLAs. Tuning requires identifying which queue is holding data and why the consumer cannot keep up.

### 10.4. Reducing Bufferbloat

- Enforce bounded queues in the application.
- Limit pending bytes per connection.
- Use pacing to smooth out transmission.
- Use appropriate queue management at bottlenecks.
- Avoid enqueuing stale data.
- Size buffers to absorb brief bursts without masking sustained overload.
- Measure p95/p99 latency alongside throughput.

Algorithms such as FQ-CoDel or CAKE can help manage queues in certain router or Linux traffic-control setups; choices depend on topology and administrative control over network devices.

## 11. Bounding Pending Data and Memory Budgets

### 11.1. Per-Connection Limits

A server with 10,000 connections, each allowed up to 1 MiB of output queue, already has a maximum payload budget of roughly 10 GiB, before counting objects, allocator overhead, kernel socket memory, and metadata.

Per-connection limits alone are therefore insufficient. A global limit is also required.

### 11.2. Server-Wide Limits

A memory budget model:

\[
M_{total} =
M_{app\ queues} +
M_{socket\ buffers} +
M_{TLS} +
M_{workers} +
M_{runtime} +
M_{reserve}
\]

Each component must be bounded or estimated from concurrent connection counts and maximum queue sizes. Leave headroom for the kernel, page cache, stacks, heap, and other workloads.

### 11.3. Admission Control

When a server approaches its memory budget, it can reject new connections or requests, reduce concurrency, shed non-essential work, or enforce per-tenant quotas.

Admission control must happen before allocating large buffers. Checking limits after allocating the entire payload fails to protect memory.

### 11.4. Frame and Decompression Limits

A TCP peer can send an enormous length prefix. Parsers must validate limits before allocating. If payloads are compressed, decompressed sizes can be vastly larger; bound decompressed bytes, nesting depth, and processing time.

### 11.5. Slowloris and Slow Consumers

- **Slow consumer:** a peer reading data very slowly, causing server send queues to build up.
- **Slow sender:** a peer sending tiny chunks very slowly, holding server connections and parser state for long periods.
- **Slowloris:** an exploit pattern keeping many connections open by slowly trickling incomplete requests.

Mitigations include read/write timeouts, connection limits, header/frame limits, per-client quotas, rate limits, and bounded queues.

## 12. Observing Socket Buffers and Queues on Linux

### 12.1. ss -tinm

~~~sh
ss -tinm
~~~

This command displays TCP connections, TCP metrics, and socket memory. Depending on iproute2/kernel version, it can show RTT, retransmissions, congestion info, and skmem.

For established TCP connections:

- Recv-Q is typically received bytes not yet read by the application.
- Send-Q is typically bytes awaiting ACK as reported by ss.
- skmem shows socket memory fields such as current usage and kernel buffer limits.

Exact field meanings depend on version. Check ss -h or the local man page to verify the format.

### 12.2. ss -lnt

~~~sh
ss -lnt
~~~

For listening sockets, Recv-Q and Send-Q relate to the accept backlog: connections awaiting accept() and the enforced backlog limit as reported by the tool. If Recv-Q stays close to Send-Q, the application may not be accepting fast enough or may lack workers.

### 12.3. UDP Sockets

~~~sh
ss -u -a -m
~~~

Useful for viewing UDP sockets and memory queues. Combine with netstat -su or nstat to watch receive-buffer errors and kernel drop counters.

### 12.4. /proc/net/sockstat

~~~sh
cat /proc/net/sockstat
cat /proc/net/sockstat6
~~~

These files report socket counts and network memory usage at the host/network-namespace scope per the kernel. They help assess overall pressure, though they do not replace per-socket statistics.

### 12.5. netstat and nstat

~~~sh
netstat -s
nstat
~~~

Useful for inspecting TCP/UDP counters such as retransmissions, segment errors, receive-buffer errors, listen overflows, or drops. Counter names and metrics vary by kernel. Compare deltas before and after a workload rather than looking only at cumulative totals since boot.

### 12.6. sar and ethtool

~~~sh
sar -n DEV,TCP,ETCP 1
ethtool -S eth0
~~~

sar shows interface throughput, TCP activity, and errors over time if sysstat is installed. ethtool -S shows driver/NIC-specific counters; field names differ by device. Use this to distinguish NIC drops from socket drops.

### 12.7. Correlating Metrics

Never conclude a socket buffer is too small from a single counter. Cross-check:

- Per-connection Recv-Q/Send-Q.
- Socket memory and buffer limits.
- TCP RTT, retransmissions, zero-window, or receive window.
- Event-loop and worker CPU usage.
- Application queue length/bytes.
- NIC drops, softnet drops, and UDP receive errors.
- Throughput, p95/p99 latency, and connection counts.

## 13. Diagnostic Scenarios

### 13.1. TCP Server Receiving Slowly

Symptoms: Recv-Q rising, request latency rising, high worker CPU.

Possible causes:

- Workers processing requests slowly.
- Full application queue.
- Downstream parser or database bottleneck.
- Event loop reading sockets quickly while worker queues fail to drain.

Remediation:

1. Measure queue bytes and per-worker processing time.
2. Set high/low watermarks.
3. Pause EPOLLIN when downstream is full.
4. Bound request/frame sizes and connection counts.
5. Add workers only if downstream has capacity and CPU has headroom.

### 13.2. TCP Sender Sending Faster Than the Link

Symptoms: application output queue and Send-Q climbing, send() frequently returning EAGAIN.

Possible causes:

- Sender generating data faster than network throughput.
- Receiver advertising a small or zero receive window.
- High RTT or congestion-control limits.
- Packet loss triggering retransmissions and shrinking the congestion window.

Remediation:

1. Bound output queues per connection and server-wide.
2. Measure RTT, retransmissions, and cwnd/rwnd if tools expose them.
3. Pace or throttle the producer.
4. Discard stale data if semantics permit.
5. Do not raise send buffers endlessly to mask a bottleneck.

### 13.3. UDP Receive Drops

Symptoms: missing datagrams in application, rising UdpRcvbufErrors, or rising SO_RXQ_OVFL counters.

Possible causes:

- Workers not reading the socket fast enough.
- Receive buffer too small for bursts.
- NIC/softnet backlog dropping packets before the socket.
- Sender bursts exceeding processing capacity.

Remediation:

1. Determine whether drop counters increment at the socket or NIC.
2. Increase the receive buffer within bounds if only short bursts are the issue.
3. Optimize batch receiving with recvmmsg where suitable.
4. Throttle senders and scale worker distribution.
5. Track sequence gaps and define drop/recovery policies.

### 13.4. Good Throughput but Poor Latency

Symptoms: high MB/s, rising p99 latency, deep queues.

Possible causes:

- Oversized buffers.
- Accumulation across multiple queue layers.
- Worker queues lacking backpressure.
- Large transfers starving small requests.

Remediation:

- Shrink queue limits and batch sizes.
- Apply fair scheduling or per-client quotas.
- Enforce high/low watermarks.
- Measure queueing delay at each layer.
- Prioritize deadlines or discard stale real-time data.

## 14. Testing and Benchmarking

### 14.1. iperf3

iperf3 measures TCP/UDP throughput between two hosts:

~~~sh
# Server
iperf3 -s

# TCP client
iperf3 -c 192.0.2.10 -t 30

# UDP client with target rate
iperf3 -c 192.0.2.10 -u -b 100M -t 30
~~~

192.0.2.10 is a documentation example address; substitute your test server's address. For UDP, pick appropriate bitrates and datagram sizes and watch loss/jitter; do not drive traffic above production network capacity.

### 14.2. Adding RTT/Loss in a Test Environment

Linux tc netem can emulate delay, jitter, or packet loss on a test interface:

~~~sh
sudo tc qdisc add dev eth0 root netem delay 40ms 5ms loss 0.1%
~~~

This command affects all traffic traversing the interface; use only on lab/test machines under your control. Remove the rule after testing:

~~~sh
sudo tc qdisc del dev eth0 root
~~~

### 14.3. Test Matrix

Vary one factor at a time to find the balance point:

| Test | Variable Changed | Metrics to Watch |
| --- | --- | --- |
| Small/large buffers | SO_SNDBUF/SO_RCVBUF | Throughput, queues, latency, memory |
| Fast/slow consumer | Worker rate | Recv-Q, backpressure, p99 |
| Low/high RTT | Network delay | BDP, window, throughput |
| TCP/UDP | Transport | Retransmissions, loss, ordering |
| Low/high queue limits | App queue bytes | Memory, rejections, latency |
| One/many clients | Concurrency | Fairness, CPU, per-client queues |
| Burst/steady | Arrival pattern | Drops, peak queue, recovery time |

### 14.4. Warm-Up and Repetition

Run multiple iterations, warm up before measuring, and record kernel, NIC, MTU, congestion control, RTT, socket options, and connection counts. Measure p50/p95/p99 rather than averages alone. Benchmarks measuring only throughput can miss severe queueing latency.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Successful send() means peer received the message | Only the local kernel accepted bytes; TCP ACK and app processing are later milestones |
| One send corresponds to one recv | TCP is a byte stream and preserves no message boundaries |
| Send-Q is all data in app queues | Send-Q is a socket/TCP metric as reported by ss |
| Larger receive buffers are always better | Can raise memory usage and queueing latency |
| Raising SO_RCVBUF prevents UDP packet loss | Only absorbs bounded bursts; UDP can still drop packets |
| TCP flow control and congestion control are the same | rwnd protects the receiver; cwnd protects the network |
| TCP zero window is always a network error | May stem from a slow receiving app or full receive queue |
| Non-blocking send always transmits all data | May partial-send or return EAGAIN |
| EPOLLOUT should always stay enabled | Enable only while unsent data remains to avoid busy loops |
| Unbounded queues handle bursts well | Merely postpone overload and risk OOM |
| BDP is the mandatory buffer size | BDP estimates outstanding data needed to fill the pipe |
| Linux getsockopt always returns the exact value passed to setsockopt | Linux typically reports doubled SO_SNDBUF/SO_RCVBUF values |
| Stopping recv() alone gives backpressure | Other producers can keep enqueuing; propagate backpressure across the pipeline |
| UDP packet loss only happens on the network | Drops can happen at the NIC, kernel backlog, or socket receive queue |

## 16. Backpressure Design Checklist

1. **Measure producer and consumer rates:** bytes/second, messages/second, and processing times.
2. **Identify every queue:** app input/output, TLS/runtime, socket, NIC, and workers.
3. **Set byte limits:** per-message, per-connection, per-client, and server-wide.
4. **Pick high/low watermarks:** define when to pause and resume reads/receives.
5. **Define overload policies:** block, pause, reject, drop, or persist.
6. **Handle partial I/O:** track offsets, preserve unsent bytes, and wait on readiness.
7. **Throttle senders:** pacing, rate limits, credits, or app-level ACKs as needed.
8. **Monitor TCP/UDP distinctly:** flow control/retransmissions for TCP; loss/sequence gaps for UDP.
9. **Measure queueing latency:** not just throughput and CPU.
10. **Test concurrent load:** multiple clients, bursts, slow consumers, and high RTT.
11. **Verify recovery:** queues must drain after bursts without getting stuck at watermarks.
12. **Alert early:** queue bytes, drops, zero-window, send EAGAIN, p99 latency, and memory pressure.

## 17. Self-Check Exercises

### Exercise 1: Meaning of send()

A server calls send() and gets back the full requested byte count. Can we conclude the client application processed the data?

**Hint:** No. That only indicates the local kernel accepted the bytes; an application-layer ACK is required to know the client's business logic processed them.

### Exercise 2: Partial Send

A non-blocking socket has 10 KiB in its output queue. send() returns 4 KiB. What must the application do with the remaining 6 KiB?

**Hint:** Retain the unsent portion in the queue, advance the offset by 4 KiB, and continue when the socket becomes writable.

### Exercise 3: Rising Receive-Q

ss shows Recv-Q on an established TCP connection climbing steadily. What is one likely cause?

**Hint:** The application is not reading the socket fast enough or downstream workers are slow.

### Exercise 4: Zero Window

A receiver advertises a TCP window of zero. Which component does this protect?

**Hint:** Protects the receiver's receive buffer from being overrun by the sender; the sender pauses new data and probes until the window reopens.

### Exercise 5: rwnd vs. cwnd

A path has zero packet loss yet low throughput. The receive window is large while the congestion window is small. Where may the bottleneck lie?

**Hint:** Sender congestion control may be limiting outstanding data; a large rwnd does not lift the cwnd limit.

### Exercise 6: UDP Queue Overflow

A UDP server increases SO_RCVBUF yet still loses datagrams during long bursts. Why?

**Hint:** Buffers only absorb finite bursts; if average arrival rate exceeds processing rate, the queue still fills. Drops may also occur at the NIC or another layer.

### Exercise 7: Calculating BDP

A 500 Mbit/s link has an 80 ms RTT. Roughly how many bytes is the BDP?

**Hint:** 500,000,000 × 0.08 / 8 = 5,000,000 bytes, about 5 MB decimal.

### Exercise 8: Backpressure

The worker queue hits the high watermark. What should the event loop do with EPOLLIN on the TCP socket?

**Hint:** Pause reading the socket; once the queue falls below the low watermark, re-enable reading. The TCP receive window will gradually push backpressure to the sender.

### Exercise 9: Bufferbloat

Throughput is high, yet p99 latency spikes sharply when queues are large. Why?

**Hint:** Packets spend too long waiting in queues; oversized buffers raise queueing delay even without packet loss.

### Exercise 10: RAM Budget

A server has 5,000 connections, each allowed up to 256 KiB of application output queue. What is the maximum payload queue memory alone?

**Hint:** 5,000 × 256 KiB = 1,280,000 KiB, about 1.22 GiB, excluding socket buffers, objects, TLS, and allocator overhead.

## 18. Core Terminology

| Term | Meaning |
| --- | --- |
| **Socket send buffer** | Kernel memory holding socket data awaiting transmission/processing |
| **Socket receive buffer** | Kernel memory holding received data awaiting application reads |
| **Application queue** | User-space data queue |
| **TCP Send-Q** | Outbound data metric awaiting ACK as reported by ss |
| **TCP Recv-Q** | Bytes received but not yet read by app on an established socket |
| **Receive window (rwnd)** | Window advertised by the receiver to pace the sender |
| **Congestion window (cwnd)** | Sender-side window limiting in-flight data to avoid network congestion |
| **Flow control** | Rate-regulation mechanism protecting the receiver |
| **Congestion control** | Transmission-regulation mechanism avoiding network overload |
| **Zero window** | Receiver announcement that no receive window space is currently available |
| **Window scaling** | TCP extension allowing larger advertised receive windows |
| **Partial send** | A single send call accepting only part of the requested bytes |
| **Backpressure** | Mechanism slowing producers when consumers are overloaded |
| **Bounded queue** | Queue capped by item count or byte volume |
| **High/low watermark** | Thresholds to pause and resume receiving data |
| **BDP** | Bandwidth-delay product, data volume equal to bandwidth times RTT |
| **Bufferbloat** | Elevated latency caused by network queues holding excessive data |
| **UDP receive drop** | Datagrams discarded when a receive layer lacks resources |
| **Autotuning** | Kernel dynamically adjusting buffer sizes based on connection conditions |
| **EAGAIN/EWOULDBLOCK** | Non-blocking socket cannot proceed with the operation right now |
| **EPOLLIN/EPOLLOUT** | Socket readable/writable event flags in epoll |
| **Admission control** | Rejecting or limiting new work when resources near exhaustion |
| **Slow consumer** | Peer or worker consuming data slower than it is produced |
| **Queueing delay** | Time data waits in a queue before being processed or transmitted |

Send/receive buffers are only one part of the overall network pipeline. TCP provides flow control to protect receivers and congestion control to protect the network path; UDP requires applications to pace themselves and define policies when queues fill. SO_SNDBUF/SO_RCVBUF adjust socket limits under OS semantics, but never replace bounded queues and backpressure in the application. **Bound pending data in bytes at every layer, propagate pressure back to producers, and measure both throughput and p95/p99 latency**; the goal is to absorb brief bursts without turning sustained overload into unbounded queues.
