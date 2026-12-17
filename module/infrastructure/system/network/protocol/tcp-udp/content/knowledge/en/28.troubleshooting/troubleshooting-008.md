# Zero Window, Slow Application Reads, and Growing Queues

TCP uses flow control so the receiver can inform the sender how much space remains in its receive buffer. This information is carried in the Window field of the TCP header. When the receiver has no remaining room to accept data, it can advertise a window of 0 (Zero Window). The sender must then stop transmitting additional normal data beyond the allowed byte range, even though the TCP connection may remain in the ESTABLISHED state.

A common cause is that the receiving application reads from the socket more slowly than data arrives. Data accumulates in the receive buffer; when the buffer runs out of space, the receiver advertises Zero Window. The sender may block on writes, accumulate data in its send queue, or rely on the persist mechanism to probe when the window reopens. This is TCP flow control—not synonymous with packet loss or congestion.

This lesson explains how to recognize Zero Window, distinguish the kernel receive queue from application queues, find why an application reads slowly, observe window updates, and choose remediations without masking bottlenecks with oversized buffers.

## 1. TCP Flow Control and the Receive Window

TCP is an ordered byte stream. The receiver needs memory to hold received bytes that the application has not yet read. To prevent the sender from overflowing this memory, TCP uses the receive window (`rwnd`): the receiver advertises how much additional data it is willing to accept.

In the TCP header, the Window field represents the advertised receive window. When both sides negotiate the TCP Window Scale option during the handshake, the effective window value is computed using the negotiated scale factor. If the Window field is 0, the effective window is still 0.

~~~text
Sender                                      Receiver
  |                                            |
  |------ data within receive window --------->|
  |                                            |
  |<------------- ACK + Window ----------------|
  |            receiver has room               |
  |                                            |
  |------ continue sending within limit ------>|
  |                                            |
~~~

The receiver updates the window according to available buffer space. As the application reads data from the socket, space is freed. The TCP stack can advertise a window update so the sender knows it may resume sending.

### When Does Zero Window Occur?

If the application does not read data for a long enough period, the receive buffer can fill up. The receiver advertises Window=0 so the sender stops sending additional normal data.

~~~text
Sender                                      Receiver
  |                                            |
  |------ data ------------------------------->|
  |------ data ------------------------------->|
  |                                            | Application reads slowly
  |                                            | Receive buffer full
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |      Pause sending new data                |
  |                                            |
  |                         Application reads data
  |                         Buffer frees space
  |<------------- Window Update ---------------|
  |                                            |
  |------ resume sending --------------------->|
~~~

Zero Window is a valid flow-control signal. It does not by itself prove the connection is broken, the server crashed, or the network is congested. A brief zero window can occur when an application handles a burst or temporarily pauses reading.

## 2. Flow Control vs. Congestion Control

Both mechanisms limit how much data TCP can put on the wire, but they protect different resources:

- Flow control protects the receiver from being sent data faster than it can accept. The receiver advertises the receive window (`rwnd`).
- Congestion control protects the network from overload. The sender adjusts the congestion window (`cwnd`) based on congestion signals and the congestion control algorithm.

The amount of data the sender can keep in flight is typically bounded by the smaller of `rwnd` and `cwnd`, alongside other protocol limits.

| Indicator | Flow control | Congestion control |
|---|---|---|
| Who provides the primary signal? | Receiver advertises `rwnd` | Sender estimates network state and adjusts `cwnd` |
| Protected resource | Peer's receive buffer | Network capacity and path queues |
| Typical symptoms | Advertised window drops to 0 or very small | Loss, ECN (if used), rising RTT, and `cwnd` changes |
| Is Zero Window a primary indicator? | Yes | No |

If Wireshark reports Zero Window, check which endpoint is advertising a zero window and inspect the application on that endpoint. Do not rush to change the congestion control algorithm or conclude the network link is dropping packets.

## 3. How Slow Application Reads Fill the Receive Buffer

A TCP socket has a kernel receive buffer. Data is received and ordered by the TCP stack before the application calls `read`/`recv` to pull bytes out. If the application reads slowly, bytes waiting in the buffer pile up.

A common sequence of causes:

1. The sender transmits data steadily or in bursts.
2. The receiver places incoming data into the socket buffer.
3. The application does not read fast enough or stops reading.
4. The receive queue grows.
5. The buffer reaches its usable limit.
6. The receiver advertises Zero Window.
7. The sender becomes flow-control limited and write operations may slow down or block.

### Why Does an Application Read Slowly?

Common causes:

- The thread reading the socket also runs database queries or calls other services.
- The event loop is blocked by CPU work, synchronous I/O, or lock contention.
- The data-processing thread pool runs out of workers.
- Garbage collection or runtime pauses temporarily halt reading.
- The parser processes byte-by-byte or performs excessive data copying.
- The application reads in large batches with long intervals between reads.
- An internal queue fills up, causing the reader to stop pulling data.
- The client/server waits for another business operation before continuing to read the stream.

Zero Window is a TCP-layer symptom; the root cause may lie in application logic, scheduling, memory, or a slow dependency.

## 4. Distinguishing the Socket Receive Queue from Application Queues

A server can have multiple queue layers:

~~~text
NIC receive ring
       |
       v
Kernel network processing
       |
       v
TCP socket receive buffer
       |
       v
Application read()/recv()
       |
       v
Application work queue
       |
       v
Worker / business logic
       |
       v
Response queue and socket send buffer
~~~

Two distinct cases must be separated:

**Case A — socket receive queue grows:** the application is not pulling bytes out of the socket fast enough. As the receive buffer nears capacity, TCP may advertise Zero Window.

**Case B — application work queue grows:** the reader still pulls bytes from the socket quickly, so the TCP receive window may stay open. However, the application enqueues items into its work queue faster than workers consume them. User-space memory grows even with no Zero Window visible.

If a reader continuously drains the socket into an unbounded queue, TCP might never advertise Zero Window yet the process can still run out of RAM. Therefore, monitor both kernel queues and application queues.

### Which Queue Is Growing?

| Observation | Possibility to check |
|---|---|
| Socket `Recv-Q` grows, application reads little | Reader is blocked, lacking reader workers, or processing occupies the thread |
| Low `Recv-Q` but application queue grows | Workers process slower than reader; bounded queues and backpressure are needed |
| Socket `Send-Q` grows on sender | Data sent but not yet ACKed; check peer, network, and window |
| NIC/kernel queues grow or drop | Check drivers, interrupts/softirq, CPU, and packet processing capacity |
| Queue rises and falls during brief bursts | May be normal behavior; evaluate persistence duration and tail latency |

Do not draw conclusions from a single queue metric alone. Correlate both ends, packet captures, and application metrics.

## 5. Zero Window Probe and Persist Timer

If the receiver advertises `Window=0`, the sender cannot know for sure when the receiver has space again. A window update could be lost. TCP uses a persist mechanism to prevent both sides from waiting forever simply because the window-reopening update never reached the sender.

The sender can transmit Zero Window Probes under the persist mechanism. Probes check whether the receiver has reopened its window. The receiver responds with its current window state:

- If there is still no room, the receiver continues advertising `Window=0`.
- If the application has read and freed buffer space, the receiver can advertise a window greater than 0.

~~~text
Sender                                      Receiver
  |                                            |
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |     persist timer / zero-window probe      |
  |---------------- probe ------------------->|
  |<------------- ACK, Window=0 ---------------|
  |                                            |
  |     (receiver still hasn't read)           |
  |                                            |
  |     application reads, buffer freed        |
  |                                            |
  |<------------- Window Update ---------------|
  |                                            |
  |---------- resume sending data ------------>|
~~~

A Zero Window Probe is not the same as a retransmission caused by losing a data segment. Persist solves the zero-receive-window situation and prevents deadlock if a window update is lost. When analyzing captures, distinguish probes from ordinary retransmissions.

Zero Window Probes can appear on a still-valid connection. If probing persists, investigate why the receiver is not reading or not advertising an open window.

## 6. Symptoms on the Sender Side

When the peer advertises Zero Window:

- The sender keeps unsent data in its send buffer.
- Blocking write/send calls may block once the buffer fills.
- On non-blocking sockets, write/send may return `EAGAIN`/`EWOULDBLOCK` or accept only partial data depending on the API.
- The application's outbound queue may grow if the application keeps generating data.
- Stream throughput drops or pauses even though RTT and packet loss look normal.

The sending application must handle backpressure. Do not keep appending indefinitely to a user-space queue when the socket cannot make progress.

### Partial Writes and Non-Blocking I/O

One write call does not necessarily send the entire application buffer. With non-blocking sockets, only some bytes—or zero bytes—may be accepted because the socket is not currently ready. The application must retain the remainder and register for writable readiness via the event loop.

~~~text
outbound_queue has data
          |
          v
try write(socket, data)
          |
     +----+----------------+
     |                     |
partially written      EAGAIN / no progress
     |                     |
     v                     v
update offset          keep remainder
     |                 wait for writable
     +---------+-----------+
               |
               v
        resume when ready
~~~

Do not discard data from the outbound queue just because `write` was called. Remove only the number of bytes the API confirms were accepted; keep the rest or handle per cancellation policy.

## 7. Observing Zero Window in Wireshark

Wireshark provides useful display filters:

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.stream eq 5
~~~

`tcp.stream eq 5` is only an example; replace with the stream number in your capture. You can also filter directly on a window value of 0:

~~~text
tcp.window_size_value == 0
~~~

In packet details, inspect:

- Which endpoint sends segments with `Window=0`?
- Is that segment an ACK?
- When did Zero Window begin and how long did it last?
- Does the sender transmit Zero Window Probes?
- Does the receiver send a Window Update afterward?
- After the Window Update, does the sender resume transmitting data?
- Are there simultaneous retransmissions, duplicate ACKs, or rising RTT?

Wireshark may use relative sequence numbers and display both raw and scaled windows. Distinguish the raw Window field in the header from the effective window after Window Scale. A raw Window field of 0 still means an effective window of 0.

### How to Read a Trace

~~~text
1. Server -> Client: ACK, Window > 0
2. Client -> Server: Data
3. Server -> Client: ACK, Window=0
4. Client -> Server: Zero Window Probe
5. Server -> Client: ACK, Window=0
6. Server application reads more data
7. Server -> Client: Window Update, Window > 0
8. Client -> Server: Data continues
~~~

If no Window Update appears, check whether the server application is still reading the socket, whether the socket is still active, and whether the capture observes the right traffic direction.

## 8. Checking Queues and Socket State on Linux

`ss` shows sockets and queue information:

~~~bash
ss -tinm
ss -tn state established
~~~

For TCP `ESTABLISHED` connections on Linux, `Recv-Q` usually represents bytes received but not yet read by the process; `Send-Q` usually represents bytes sent but not yet acknowledged by the peer. Exact display formatting and extended fields depend on the kernel/iproute2 version.

Condensed sample output:

~~~text
State      Recv-Q  Send-Q  Local Address:Port  Peer Address:Port
ESTAB      65536   0       10.0.0.2:8443       10.0.0.8:51000
~~~

High `Recv-Q` on the receiver signals that you should inspect how the application reads the socket. It is not by itself proof of Zero Window; check the Window field in packet captures and receive buffer limits.

Inspect socket memory further with `ss -m`. When many sockets exist concurrently, verify the exact PID, peer, and connection tuple so you do not inspect the wrong connection's queue.

### Windows

On Windows, inspect connections and endpoints:

~~~powershell
Get-NetTCPConnection
netstat -ano
~~~

For deeper diagnostics, combine Performance Monitor counters, ETW/network traces, and application logs. Counter names and queue visibility vary by Windows version.

## 9. Measuring Slow Socket Reads in the Application

Packet captures show that the receiver advertised Zero Window; application metrics reveal why the reader could not keep up.

Track:

- Bytes read per second per connection.
- Time elapsed between consecutive reads.
- Count of blocked reads and block duration.
- Processing time per message or batch.
- Event-loop lag or callback blocking duration.
- Thread pool: active workers, pending tasks, and queue depth.
- CPU, context switches, GC pauses, and memory.
- Number of connections with high `Recv-Q` or prolonged Zero Window.

### Distinguishing a Slow Reader from a Slow Worker

A common design has a reader pulling bytes and placing messages into a queue for workers to process. Two bottleneck patterns occur:

**Slow reader:** the worker or event loop runs heavy work directly before reading again. The socket receive buffer grows and may advertise Zero Window.

**Slow worker:** the reader continues reading steadily, yet workers cannot keep up. The application queue grows while socket `Recv-Q` may stay low. If the queue is unbounded, process memory can grow continuously.

A single metric like overall CPU is insufficient to tell these two apart. Measure read rate, queue depth, and worker completion rate separately.

## 10. How to Fix Slow Application Reads

Prioritize fixing where data is being held back:

1. **Decouple I/O from heavy business logic:** have the reader read the socket quickly, perform minimal framing/parsing, and hand messages off to appropriate workers.
2. **Reduce blocking:** avoid database calls, HTTP calls, or synchronous file I/O on the event loop.
3. **Optimize processing:** reduce copying, parse efficiently, batch appropriately, and avoid lock contention.
4. **Tune bounded concurrency:** add workers only when CPU, memory, and downstreams have capacity.
5. **Use bounded queues:** cap message/byte counts; when full, apply intentional backpressure instead of accumulating unboundedly.
6. **Set deadlines:** expired work should be cancelled or handled per policy instead of occupying buffers and workers forever.
7. **Drain the stream continuously:** with TCP, keep reading bytes to free the receive buffer; message processing can run asynchronously while preserving framing and ordering if required by the protocol.

### Fast Reader and Bounded Queue

~~~text
TCP socket
    |
    v
Reader loop (read bytes, parse frame)
    |
    v
Bounded application queue
    |
    +----> Worker A
    +----> Worker B
    +----> Worker C
~~~

If the queue becomes full, the application must choose an explicit policy:

- Pause reading from the socket so TCP flow control creates backpressure.
- Throttle the producer if the application protocol supports it.
- Reject new requests or close overloaded sessions per protocol.
- Drop data only when semantics permit, such as telemetry where newer state supersedes older state.

Never arbitrarily discard bytes from a TCP stream. TCP is a byte stream; dropping partial bytes corrupts framing and can make the entire stream unparseable.

## 11. Should You Increase the Receive Buffer?

Increasing the receive buffer can help absorb brief bursts when the application is about to read, yet arrivals temporarily outpace reads. It does not make the application read faster and does not resolve sustained slow processing.

Before increasing it, check:

- How long and how often does Zero Window occur?
- Does the receive buffer fill constantly or only during bursts?
- Does the application have long read pauses?
- What is the per-socket memory cost and concurrent connection count?
- Will a larger buffer worsen p95/p99 latency due to queueing?
- Does the OS have TCP receive autotuning enabled, and what are the actual values?

If you increase the buffer, test on a small scope, record old values, re-measure, and prepare a rollback. Larger buffers allow more bytes to queue, consume more memory, and make the application process stale data later.

### Buffers Do Not Replace Backpressure

If a producer continually generates data faster than a consumer processes it, queues will grow until a resource is exhausted. Enlarging the receive buffer or application queue only delays when the failure surfaces. Rate regulation, queue bounds, or greater real processing capacity are needed.

## 12. Zero Window and UDP: Differences Under Receiver Overload

UDP has no receive window and does not send `Window=0` to ask the sender to pause. If a UDP receiving application does not read the socket fast enough, the kernel may drop datagrams when the queue fills. The sender may have no idea datagrams were lost unless the application protocol provides ACKs or feedback.

| Scenario | TCP | UDP |
|---|---|---|
| Receiver out of space | Advertises Zero Window | No standard transport-layer flow-control signal |
| Sender reaction | Reduces/pauses new data per `rwnd`; may use persist probes | Usually keeps sending unless application implements rate control |
| Data arrives too fast | Queues in buffers; sender feels backpressure | Datagrams may be dropped |
| Remediation | Read socket faster, backpressure, bounded queues | Rate-limit at application, increase receive capacity, or accept controlled loss |

If using UDP for real-time state, the receiver can drop older datagrams and prioritize fresh state. For data requiring completeness, the application needs ACKs, retries, sequence numbers, and appropriate rate control.

## 13. Example: Investigating a Prolonged Zero Window Connection

Suppose a client sends data to a TCP server on port 8443. The client reports slow writes; Wireshark shows the server repeatedly advertising `Window=0`.

Procedure:

1. Filter the exact TCP stream and confirm the server is the endpoint sending `Window=0`.
2. Note when Zero Window starts, its duration, and any subsequent Window Updates.
3. On the server, inspect socket `Recv-Q`, socket memory, and the PID holding the connection.
4. Measure application read rate, event-loop lag, and handler duration.
5. Check worker pools and application queues to determine whether the reader or workers are the bottleneck.
6. Correlate CPU, GC pauses, lock contention, and downstream dependencies called by the handler.
7. Check whether the sender has a growing outbound queue or blocked/`EAGAIN` writes.
8. Make one small change—such as decoupling socket reads from business logic—and repeat the workload.
9. Compare Zero Window duration, throughput, p99, queue depth, and memory.
10. Increase buffers only if evidence shows brief bursts must be absorbed and memory resources permit.

### Example Result Interpretation

| Observation | Likely interpretation |
|---|---|
| `Recv-Q` climbs steadily, read rate drops near 0 | Reader is unscheduled or blocked |
| `Recv-Q` climbs periodically, then drops | Application reads in batches or has periodic pauses |
| Low `Recv-Q`, application queue climbs continuously | Workers are slow; reader is still draining the socket |
| Prolonged `Window=0`, low CPU, threads waiting on locks | Possible deadlock or lock contention |
| `Window=0` coincides with long GC pauses | Runtime paused the reader; inspect heap and allocations |
| Window reopens right after a worker finishes a task | Reader may depend on synchronous processing |

These are directional indicators, not conclusive proofs. Confirm with thread dumps, profiling, timing logs, and captures at both ends.

## 14. Useful Tools and Filters

### Wireshark

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_update
tcp.stream eq 5
~~~

Use packet details to inspect the Window field, Window Scale, sequence/ACK numbers, timestamps, and direction.

### tcpdump

~~~bash
sudo tcpdump -nn -s 0 -i any 'tcp port 8443'
~~~

Save the capture for later analysis:

~~~bash
sudo tcpdump -nn -s 0 -w zero-window.pcap 'tcp port 8443'
~~~

### Linux Sockets and Protocol Counters

~~~bash
ss -tinm
ss -tn state established
nstat -az
~~~

Capture counters before and after a test run to compute deltas. System counters may include traffic from other processes, so filter by socket or isolate the workload when precise conclusions are required.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Zero Window means the TCP connection closed. | The connection can remain ESTABLISHED; the receiver is only signaling it currently lacks space for more data. |
| Zero Window equals packet loss or congestion. | It is receiver-driven flow control; congestion control is a separate mechanism. |
| Increasing the receive buffer always fixes Zero Window. | It can absorb bursts, but does not make the application read faster. |
| Low `Recv-Q` proves the application processes fast. | The reader may be draining into a growing application queue. |
| Unbounded application queues avoid Zero Window. | They can hide backpressure and exhaust process RAM. |
| Zero Window Probe is a retransmission of lost data. | Probes belong to the persist mechanism to test whether the window reopened. |
| `TCP_NODELAY` solves Zero Window. | `TCP_NODELAY` relates to Nagle's algorithm and small writes; it does not fix a full receive buffer. |
| UDP also advertises Zero Window when overloaded. | UDP has no transport receive window; datagrams may be dropped if the receiver falls behind. |

## 16. Troubleshooting Procedure

1. **Identify the stalled direction:** find which endpoint advertises `Window=0`; that is usually the receiver running out of receive space.
2. **Verify TCP state:** check the connection tuple, Zero Window onset, probes, and window updates.
3. **Measure socket queues:** check `Recv-Q`, socket memory, and socket state at the receiver.
4. **Measure the application:** read rate, time between reads, event-loop lag, worker pools, and queue depth.
5. **Find the root cause:** database calls, blocking I/O, locks, GC, CPU saturation, or slow downstreams.
6. **Check the sender:** outbound queue, partial writes, blocking/`EAGAIN`, and request deadlines.
7. **Fix at the right layer:** decouple I/O, optimize handlers, use bounded queues, backpressure, or bounded concurrency.
8. **Test buffer changes with control:** only when absorbing short bursts; measure memory and tail latency, and prepare rollback.
9. **Re-test:** repeat the workload and compare Zero Window duration, throughput, p95/p99, queues, and memory.
10. **Document:** save captures, metrics, confirmed root cause, and changes made.

## 17. Key Takeaways

- The TCP receive window (`rwnd`) is flow control advertised by the receiver to protect its receive buffer.
- Zero Window means the receiver currently has no room for more data; the connection can still be active.
- Slow application reads cause the socket receive queue to grow and can trigger `Window=0` advertisements.
- Flow control differs from congestion control: `rwnd` protects the receiver, while `cwnd` reflects sender-side limits protecting the network.
- The persist timer and Zero Window Probes let the sender detect when the receiver reopens its window; probes are not ordinary retransmissions.
- Distinguish kernel socket `Recv-Q` from application work queues. A fast reader with slow workers still grows user-space queues.
- Bounded queues and backpressure control memory; unbounded queues merely conceal the bottleneck.
- Enlarging receive buffers can absorb bursts but will not fix blocked readers or sustained slow consumers.
- UDP lacks a standard receive window; overloaded receivers may drop datagrams and require application-layer rate control.
- Use Wireshark, `ss`, `nstat`, and application metrics to pinpoint the exact stalled endpoint and layer.

### Self-Check

1. Which endpoint advertises Zero Window and what does it say about its receive buffer?
2. Distinguish `rwnd` from `cwnd`. Why does Zero Window not by itself prove network congestion?
3. If an application stops reading from a socket, how does the receive queue change?
4. What situation does Zero Window Probe solve, and how does it differ from a retransmission?
5. Why can low `Recv-Q` alongside a growing application queue still be a severe incident?
6. A TCP server's event loop runs a synchronous database query before each subsequent read. How can this lead to Zero Window?
7. Why might increasing `SO_RCVBUF` reduce Zero Window briefly while raising memory usage and latency?
8. How does an overloaded UDP receiver differ from a TCP receiver advertising Zero Window?
9. When Wireshark shows Zero Window, outline the inspection order from packet capture to socket queues and the application.
10. How should a bounded queue react when workers cannot keep up with the reader's rate?
