# Backpressure from Sockets Up to Application Processing

## Lesson Objectives

After this lesson, you will be able to:

- Describe the data path from a TCP socket to application queues and processing workers.
- Explain why slow socket reading by an application shrinks the Receive Window and can eventually produce a Zero Window.
- Distinguish application-layer backpressure from TCP flow control and network congestion control.
- Design bounded queues, high/low watermarks, and socket read pause/resume mechanisms.
- Recognize send-side backpressure, partial writes, and the meaning of drain operations.
- Diagnose bottlenecks using socket metrics, queue depth, and packet captures.

## 1. What Is Backpressure?

**Backpressure** is a mechanism for signaling upstream data producers when a downstream component cannot accept or process data as fast as it arrives. The upstream component must slow down, pause, or reject additional data so queues do not grow without bound.

In a TCP server application, data can traverse multiple layers before being processed:

~~~mermaid
flowchart TD
    N[Network / TCP peer] --> K[IP and TCP in kernel]
    K --> R[Socket receive buffer]
    R --> A[App reads socket]
    A --> Q[Application work queue]
    Q --> W[Processing worker]
    W --> D[Result / storage / response]
    W -.->|Queue full: pause reads| A
    A -.->|No longer reading: buffer grows| R
    R -.->|Receive Window shrinks| K
    K -.->|Advertises smaller window| N
~~~

Effective backpressure must be maintained across this entire chain. If workers process slowly yet the application keeps reading the socket continuously and pushing data into an unbounded queue, TCP never sees the worker's slowdown. The kernel still has its receive buffer drained, while the application queue keeps growing and consuming memory.

The goal is to keep total pending data within controllable bounds. When the consumer cannot keep up, the producer must receive a signal to slow down before the system exhausts memory or develops excessive latency.

## 2. From Application Processing Speed to the Receive Window

TCP does not know the business meaning of the data and does not know whether application workers are busy or idle. TCP only manages bytes in the socket and advertises receive space to the peer.

A receive-side backpressure chain typically unfolds as follows:

1. The peer sends data over the TCP connection.
2. The receiving kernel validates sequence numbers and stores bytes in the socket's receive buffer.
3. The application reads bytes via `recv()`, `read()`, or an asynchronous API.
4. If the application processes slowly, its work queue can fill up.
5. The application pauses reading from the socket or waits for space in the queue.
6. Because the application stops pulling bytes out, the kernel receive buffer gradually fills.
7. TCP advertises a smaller Receive Window; when no room remains for new data, it may advertise Zero Window.
8. The peer reduces or pauses sending new data according to the advertised receive window.

A TCP receiver generally must not shrink the advertised window right edge, because the peer may already have sent data falling within that region. When the application stops reading, previously permitted bytes may still be in transit or sitting in the buffer. Available window space can decrease as data arrives and ACKs advance; when the receiver has no new region to grant, it can advertise Window equal to 0. Therefore, backpressure does not necessarily flip the Window field to 0 at the exact moment the application pauses.

~~~mermaid
sequenceDiagram
    participant P as TCP peer
    participant T as TCP kernel
    participant A as Application
    participant Q as Queue / worker
    P->>T: Send TCP data
    T->>A: Socket readable
    A->>Q: Enqueue work item
    Note over Q: Worker processes slowly, queue hits high watermark
    Q-->>A: Queue full, request pause
    Note over A: App pauses socket reads
    Note over T: Receive buffer fills gradually
    T-->>P: ACK with shrinking Receive Window or 0
    Note over P: Peer slows or pauses new data
~~~

Receive Window shrinkage does not necessarily occur immediately when the application stops reading. The kernel may still have free space in the receive buffer and continue accepting previously authorized data. Backpressure propagates backward through the layers over time as downstream buffers fill up.

## 3. Unbounded Application Queues Break Backpressure

Consider two ways of handling the same data stream:

| Design | Behavior | Consequence |
|---|---|---|
| Read socket and push to unbounded queue | App keeps draining data from kernel despite slow workers | Receive Window can stay large; app queue and memory grow steadily. |
| Bounded queue and stop reading when full | App stops pulling more bytes from socket until workers clear backlog | Pressure propagates to receive buffer, then to TCP peer via Receive Window. |

For example, an application receives 20 MB/s while workers can only process 8 MB/s. If the application reads continuously into an unbounded queue, backlog grows by roughly 12 MB every second. After one minute, pending data can grow by about 720 MB, excluding object overhead, metadata, and memory copies.

With a bounded queue, the application can stop reading when the threshold is hit. The peer will gradually observe a shrinking receive window and be throttled. This does not make workers faster; it keeps backlog bounded and shifts waiting back to the data source.

Bounded queues must apply at every intermediate layer. If the socket reader passes data into a bounded queue yet the framework copies all data into an unbounded internal buffer, backpressure still breaks.

## 4. High Watermark and Low Watermark

A common way to regulate a queue is using two thresholds:

- **High watermark:** when pending data or queued item count reaches this threshold, pause reading the socket or pause accepting more work.
- **Low watermark:** when backlog drops below this threshold, resume reading the socket.

Two separate thresholds prevent rapid on/off oscillation when the queue fluctuates around a single value.

~~~mermaid
flowchart TD
    A[Reading socket] --> B{Queue hits high watermark?}
    B -->|No| A
    B -->|Yes| C[Pause socket reads]
    C --> D[Worker drains backlog]
    D --> E{Queue below low watermark?}
    E -->|No| D
    E -->|Yes| F[Resume socket reads]
    F --> A
~~~

For example, a queue has a limit of 1000 items, a high watermark of 800, and a low watermark of 400. When the queue reaches 800, the reader pauses. Workers continue processing; once the queue drops to 400, the reader is allowed to resume. These numbers are illustrative and must be chosen according to item size, processing time, and memory budget.

Watermarks can be measured by item count, byte count, or both. If items vary widely in size, bounding item count alone is insufficient to protect memory. A queue of 1000 tiny items may be lightweight, whereas 1000 items containing large files can far exceed the budget.

## 5. Example with a Bounded Queue

The Python snippet below illustrates an asynchronous reader using a bounded `asyncio.Queue`. When the queue is full, `await queue.put()` waits for the worker to consume items; meanwhile, the coroutine stops reading from the socket.

~~~python
import asyncio

async def receive_loop(reader, work_queue):
    while True:
        chunk = await reader.read(16 * 1024)
        if not chunk:
            break  # EOF: peer finished its send direction

        # When queue is full, wait for worker to drain before reading more.
        await work_queue.put(chunk)

async def process_loop(work_queue):
    while True:
        chunk = await work_queue.get()
        try:
            await process_chunk(chunk)
        finally:
            work_queue.task_done()

async def main(reader):
    # Limit backlog to 64 chunks; max 16 KiB per chunk.
    work_queue = asyncio.Queue(maxsize=64)
    worker = asyncio.create_task(process_loop(work_queue))
    try:
        await receive_loop(reader, work_queue)
        await work_queue.join()
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
~~~

This is an example of the queue mechanism, not a complete server: an application must implement `process_chunk`, manage worker lifecycles, task cancellation, errors, and connection closure. The worker runs concurrently with the reader; `await work_queue.put()` creates the wait point when the queue is full. In production systems, clearly define worker error handling so the reader does not wait forever if the consumer exits.

`reader.read(16 * 1024)` returns part of a byte stream, up to the requested limit. TCP does not preserve application message boundaries; one read may return fewer bytes than requested, may hold part of a message, or may hold multiple messages. The application needs its own parser/framing, such as length-prefixing or delimiters, before treating data as a complete work unit.

## 6. Pausing and Resuming Socket Reads

Depending on the API, an application can create backpressure by withholding further `read`/`recv` calls, pausing read callbacks, or instructing the transport to stop reading from the socket.

Common patterns:

| I/O Model | How backpressure is applied |
|---|---|
| Blocking socket | Do not call `recv()` until the application is ready to accept more. |
| Non-blocking socket with `select`/`poll`/`epoll` | Temporarily unregister readable events when backlog hits threshold; re-register when backlog drops. |
| Event loop / async transport | Use pause/resume reading APIs or bounded stream/queue mechanisms. |
| Reactive streams | Use demand or request signals for downstream to ask for the next N items. |

Not every framework stops reading from the kernel when an application queue fills. Some frameworks maintain their own internal buffers and watermarks; understand where pause/resume takes effect. Backpressure only works when every buffer between the socket and the worker is bounded or has an overload handling policy.

## 7. Send-Side Backpressure

Backpressure also appears when an application sends data. When the application calls `send()` or `write()`, data is typically placed into the kernel's send buffer before transmission. If the network is slow or the peer advertises a small Receive Window, the send buffer can fill up.

With blocking sockets, send operations may block when insufficient buffer space remains. With non-blocking sockets, send operations may accept only part of the data or return temporary errors like `EAGAIN`/`EWOULDBLOCK` on POSIX systems. The application must retain the unsent portion and wait for the socket to become writable before continuing.

In asynchronous stream APIs, operations like `drain()` typically wait until the transport's write buffer drops below a permitted threshold. It serves as a signal for the application not to keep pushing data into internal buffers indefinitely.

Python asyncio example:

~~~python
async def send_response(writer, payload):
    writer.write(payload)
    # Wait for write buffer to drain before producing more data.
    await writer.drain()
~~~

`drain()` is not an ACK from the peer and does not prove the remote application processed the payload. It only paces the local write buffer per the transport API. A TCP ACK confirms that bytes were accepted by the receiving TCP stack in the byte stream; that likewise does not mean the remote application's business logic has completed.

## 8. Backpressure and Three Kinds of Limits

When investigating a slow connection, distinguish three limits that can appear simultaneously:

| Mechanism | Controlling Component | Purpose | Typical Symptoms |
|---|---|---|---|
| Application backpressure | Queues, workers, parsers, stream frameworks | Keep backlog and app memory within bounds | Queue depth rises, workers slow, reader paused. |
| TCP flow control (`rwnd`) | TCP receiver advertising Window | Protect endpoint receive buffer | Small Window or Zero Window, zero-window probes. |
| TCP congestion control (`cwnd`) | TCP sender adjusting data in flight | Limit network load when congestion signals appear | Transmission rate varies with loss, ECN, RTT, and TCP algorithm. |

These three mechanisms can form a chain. Slow workers fill the queue; the application stops reading; the receive buffer fills; TCP advertises a small `rwnd`; the peer is throttled. Meanwhile, `cwnd` can still limit speed due to network conditions. You cannot draw conclusions from a single Window value or a single queue metric alone.

## 9. Designing Overload Policies

Backpressure throttles rate, but it does not solve every scenario. If the source keeps sending and the application cannot process fast enough over long periods, the system needs an explicit overload policy.

- **Wait and throttle:** keep the connection open, pause reads, or reduce demand when slowness is temporary.
- **Time limits:** if waiting too long, cancel work or close the connection per application timeout policies.
- **Early rejection:** return an error or overload status code if supported by the application protocol.
- **Intentional load shedding:** drop best-effort data or lower resolution/frequency when the application permits.
- **Durable queuing:** offload work to a bounded broker or storage with retention policies when decoupling ingestion time from processing time is needed.

Do not use unbounded queues as a way to "absorb" traffic bursts. If average arrival rate still exceeds processing rate, backlog is merely delayed until memory runs out or business deadlines expire.

For request/response protocols, design the server so it can still read or process data needed to complete responses. If both endpoints stop reading while waiting for the other side to send more data, the application can create a protocol-layer deadlock even while TCP remains healthy. Clearly specify exchange ordering, size limits, and half-close rules.

## 10. Diagnosing Backpressure in Practice

When users report slow application performance or stalled connections, collect metrics at both the application layer and TCP layer.

### Application metrics

- Queue depth and number of pending bytes.
- Age of the oldest item in the queue (queue wait time).
- Incoming data rate versus worker completion rate.
- Per-item processing time and active worker count.
- Reader pause/resume counts and total time reader spent paused.
- Counts of rejections, timeouts, cancellations, or dropped tasks.

### Socket metrics and packet captures

- Receive Window over time in the receiver-to-sender direction.
- Zero Window, window updates, and zero-window probes.
- Retransmissions, duplicate ACKs, and RTT.
- OS socket receive/send queue usage and socket state.
- Timestamp when the application stopped reading versus when Receive Window began shrinking.

On Linux, some useful commands:

~~~bash
ss -tin
ss -tanm
~~~

`ss -tin` shows internal TCP details; `ss -tanm` adds socket memory info on supported iproute2 versions. Available fields and granularity depend on kernel, privileges, and tool version.

In Wireshark, these display filters help get started:

| Filter | Purpose |
|---|---|
| `tcp.analysis.zero_window` | Find Zero Window notifications. |
| `tcp.analysis.zero_window_probe` | Find probes when receive window is 0. |
| `tcp.analysis.window_update` | Find receive window updates. |
| `tcp.window_size_value == 0` | Find segments with Window field equal to 0. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.stream == 0` | Scope analysis to a single TCP stream. |

Isolation workflow:

1. Identify which data direction is slow and which endpoint is receiving that data.
2. Check queue depth, worker latency, and reader pause duration in the receiving application.
3. Check whether the application keeps reading the socket while queues grow.
4. Inspect the Receive Window sent by the receiving endpoint back to the peer. If Window drops after the reader pauses, backpressure has reached TCP.
5. If Window stays large while application queues grow, look for an unbounded intermediate queue or buffer.
6. If Window is small yet application queues are not growing, check receive buffers, socket configuration, and other data streams sharing resources.
7. Compare with RTT, retransmissions, and congestion signals to rule out network congestion.

A single-point packet capture does not show what workers are processing. Align packet timelines with application metrics and logs to pinpoint where backlog starts.

## 11. Common Misconceptions

- **"TCP automatically knows when the application processes data slowly."** TCP only observes whether bytes are pulled out of the receive buffer; the application must create backpressure by bounding queues and throttling reads.
- **"A bounded queue is enough."** If a framework keeps reading the socket into an unbounded internal buffer, pressure still never propagates back to the TCP peer.
- **"Stopping socket reads stops the peer immediately."** The kernel may still have receive-buffer space and the peer may already have data in flight; the window shrinks gradually as the buffer is consumed.
- **"Zero Window means the connection is dead."** It signals the receiver temporarily has no space for new data; persist probes check when the window reopens.
- **"A TCP ACK means the remote application processed the data."** ACK is a TCP-layer confirmation, not a business-layer confirmation.
- **"Successful `write()` or `send()` means the peer received the data."** It usually only means data was partially or fully accepted into the local buffer; handle partial writes and track transmission state.
- **"Backpressure and congestion control are the same."** Backpressure originates from downstream intake capacity; congestion control reacts to load conditions along the network path.

## Key Takeaways

Effective backpressure connects application processing speed to socket reading and writing. When workers slow down, queues must be bounded; when a queue hits its high watermark, the application pauses reading and only resumes once backlog drops to the low watermark. Once the application stops pulling data from the socket, the receive buffer grows and TCP can advertise a small or zero Receive Window to throttle the peer. On the send side, applications must respect partial writes and buffer draining. Monitor queue depth, worker latency, socket buffers, rwnd, and cwnd together to locate the true bottleneck.
