# Impact of TCP Head-of-Line Blocking on Shared Streams

RSocket allows multiple logical streams to exchange data over a single connection. This design reduces the number of open connections required and enables client and server to exchange many types of messages concurrently. However, when the underlying transport is TCP, logical streams still share a single ordered byte stream. A single lost TCP packet can force data belonging to multiple streams to wait, even if the packets carrying that data have already arrived at the receiving machine.

This phenomenon is called *TCP head-of-line blocking* (TCP HOL blocking). It is a limitation at the transport layer. Having RSocket assign separate stream IDs or regulate demand per stream cannot eliminate TCP's byte-transmission ordering.

## 1. RSocket Multiplexes Multiple Streams on One Connection

A single RSocket connection can carry many logical interactions simultaneously. Each interaction is identified by a stream ID in the RSocket frame. For example, a client can use the same connection to:

- Send a request-response to fetch a user profile.
- Receive a request-stream containing realtime pricing data.
- Send or receive a request-channel for bidirectional event exchange.
- Send fire-and-forget to notify an event without needing a business response.

Frames belonging to different streams can be multiplexed over the same RSocket connection. At the application layer, each stream has its own lifecycle and demand regulation mechanism. Yet when using the TCP transport, frames are ultimately written into the same TCP connection in a definite byte order.

```mermaid
flowchart TB
    subgraph App[Client Application]
        A[Stream 1: profile]
        B[Stream 3: realtime prices]
        C[Stream 5: telemetry]
    end
    A --> M[Multiplex RSocket frames]
    B --> M
    C --> M
    M --> T[Single ordered TCP byte stream]
    T --> S[RSocket Server]
    S --> D[Dispatch frames by stream ID]
```

Multiplexing shares a single physical connection. It does not create a separate TCP connection per stream. Therefore, a transport fault on the connection can impact multiple interactions running on that connection.

## 2. How Does TCP HOL Blocking Occur?

TCP provides a reliable, ordered byte stream to the application. The receiver can only read contiguous data starting from the next byte it is expecting. If a byte segment is lost, TCP can receive and temporarily buffer later byte segments, but it will not deliver data after that gap to the application until the missing bytes are retransmitted and placed into the right position.

Suppose the client sends the bytes of two RSocket frames sequentially:

1. Part of a frame belonging to stream A sits in the TCP segment with the next sequence number the server expects.
2. That segment is lost on the network.
3. Subsequent segments, containing the rest of stream A or a frame belonging to stream B, still arrive at the server.
4. Server-side TCP records the later-arriving bytes but holds them in an out-of-order buffer. The RSocket application cannot read past the gap yet.
5. Client-side TCP retransmits the missing bytes. Once the gap is filled, TCP can deliver the contiguous ordered data to RSocket.

Consequently, stream B's frame may have to wait even though the segment containing stream B's frame has already arrived at the server machine. TCP only sees the connection's byte order; it does not know which frame is more important or which RSocket stream it belongs to.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as TCP server
    participant R as RSocket server
    C->>N: TCP segment X containing bytes of stream A
    Note over N: Segment X is lost
    C->>N: TCP segment Y containing stream B frame
    N->>S: Segment Y arrives
    Note over S: Hold Y in buffer; bytes before Y are missing
    S-->>C: ACK/SACK acknowledging bytes after gap
    C->>N: Retransmit segment X
    N->>S: Segment X received
    S->>R: Deliver contiguous ordered byte stream
    Note over R: RSocket can now process frame B
```

TCP can use duplicate ACKs, SACK, or other packet-loss recovery mechanisms to detect and retransmit data. These mechanisms shorten recovery time, yet they still do not allow the application to read bytes beyond the gap before the byte stream becomes contiguous.

## 3. Why Can One Affected Stream Drag Down Other Streams?

Consider three streams running together on one RSocket connection:

| Stream | Purpose | Load Characteristics |
| --- | --- | --- |
| A | Fetch profile information | Small payload, needs fast response |
| B | Receive realtime prices | Continuous data, latency-sensitive |
| C | Receive telemetry from server | High event volume, prone to bursts |

Suppose the server is sending stream C data to the client at high volume. One TCP segment in the server-to-client direction containing part of frame C's bytes is lost. Subsequent bytes in the same direction may contain a new frame of stream B or a response for stream A. Because all bytes sit on the same TCP connection and same transmission direction, data behind the gap must wait for recovery, even though streams A and B have no logic errors.

This can produce the following symptoms:

- **Increased tail latency:** a small response for stream A is delayed because it sits behind lost bytes belonging to stream C.
- **Jitter in realtime streams:** time intervals between events on stream B become uneven, even when the source emits steadily.
- **Temporary throughput drop:** TCP recovers from packet loss and adjusts the congestion window. Since streams share the connection, connection-level throughput limits affect all data on it.
- **Longer interaction completion times:** short request-response calls may also wait for earlier data in the same TCP direction to recover.

A frame lying completely before the gap in byte order can still be delivered to the application. HOL blocking primarily holds back bytes located after the missing position; it does not mean every frame on the connection is always halted whenever any packet is lost. The extent of impact depends on where loss occurs, byte order, and how frames are written to the transport.

## 4. Scope of Impact by TCP Direction

TCP is a full-duplex protocol. The client-to-server and server-to-client directions have separate sequence number spaces and retransmission mechanisms.

For instance, if a segment in the client-to-server direction is lost, client-to-server bytes behind the gap can be blocked. That packet loss by itself does not force the server-to-client direction to stop delivering bytes. The server can still send responses back to the client if the reverse direction operates normally.

Nevertheless, both directions can still affect each other through shared resources such as CPU, event loops, link bandwidth, network devices, or server load. Distinguish TCP byte-order constraints from resource contention at other layers.

## 5. Distinguishing TCP HOL from RSocket Backpressure

RSocket and Reactive Streams provide demand regulation mechanisms. A subscriber can request a number of elements via `request(n)`; RSocket also communicates stream demand via corresponding flow-control frames. This helps producers avoid emitting beyond a stream's consumption capacity.

TCP HOL is a different problem:

| Mechanism | Scope | What Happens? |
| --- | --- | --- |
| Reactive Streams demand | Publisher/subscriber of a pipeline | Subscriber indicates how many more elements it can accept. |
| RSocket flow control | RSocket stream | Consumer regulates how many payloads are sent on that stream. |
| TCP receive window | One TCP connection and one receive direction | Receiver advertises how much more data it can accept at the TCP layer. |
| TCP congestion control | One TCP connection | Sender adjusts transmission rate based on congestion and packet loss. |
| TCP HOL blocking | Byte order of one direction of a TCP connection | Bytes after a gap must wait for missing bytes to be recovered. |

Thus, one stream can have zero demand or be throttled by flow control while other streams still have demand. Yet if a TCP segment is lost, bytes arriving after it in the same connection direction must still wait per TCP ordering rules. Per-stream demand cannot instruct TCP to skip a byte gap and deliver later frames first.

## 6. Do TCP and WebSocket Avoid This Problem?

No. RSocket can run directly over TCP or via WebSocket. Standard WebSocket also runs over TCP, so it still inherits TCP's reliable, ordered byte stream.

| Transport | Encapsulation | Impact of TCP HOL |
| --- | --- | --- |
| RSocket over TCP | RSocket frames travel directly on a TCP connection | Yes; multiplexed streams share the connection's byte order. |
| RSocket over WebSocket | RSocket frames are carried in WebSocket frames, WebSocket runs over TCP | Yes; lost TCP bytes can still delay subsequent WebSocket data. |

WebSocket offers a convenient way to traverse HTTP infrastructure and proxies in many environments, but it does not turn a connection into multiple independent delivery streams at the TCP layer. Switching from RSocket TCP to RSocket WebSocket does not by itself eliminate TCP HOL.

## 7. Ways to Reduce Impact in System Design

There is no single choice suitable for every application. Base decisions on latency sensitivity, traffic volume, data criticality, and operational cost.

### 7.1. Separate Connections by Quality-of-Service Group

If a bulk or telemetry stream can produce large bursts, consider placing it on a separate RSocket connection from latency-sensitive request-response or realtime streams. Then packet loss on the bulk connection does not directly create a byte gap on the realtime connection.

For example, connections can be grouped as:

- Interactive connection: request-response and notifications requiring fast replies.
- Realtime connection: streams requiring stable latency.
- Bulk connection: data synchronization, high-volume telemetry, or background tasks.

Separating connections increases socket count, handshake overhead, TLS, keepalive, memory, and connection management configuration. Connections still share the host and physical network link, so this reduces the blast radius of TCP HOL rather than guaranteeing absolute isolation.

### 7.2. Limit Data Size and Rate

Avoid sending overly large payloads or unnecessary bursts on connections serving latency-sensitive interactions. Splitting work at the application layer, limiting concurrent tasks, and bounding buffers help control queued data.

RSocket has a fragmentation mechanism for large payloads, but fragmentation does not alter TCP byte order. It can help organize frames and bound payload sizes according to system capacity; it does not allow a frame sitting behind a TCP gap to be delivered early.

### 7.3. Use Backpressure Properly

Set demand to match the consumer's processing capacity. Do not request an excessively large batch of data if the application cannot process it in time. Combine concurrency limits, bounded buffers, and explicit overload policies.

Backpressure prevents producers from generating unnecessary load. It does not recover lost TCP segments, but it can reduce pressure on the connection and keep a high-volume stream from monopolizing shared resources.

### 7.4. Keep the Event Loop Unblocked

An event loop blocked by synchronous operations, blocking I/O, or long CPU processing can cause multiple streams on the same connection to respond slowly. This is an application execution issue rather than TCP HOL, though external symptoms can look similar.

In Spring WebFlux and Reactor, avoid calling blocking APIs on event-loop threads. Offload blocking tasks to an appropriate scheduler, limit concurrency, and measure callback processing times to separate application latency from transport latency.

### 7.5. Choose Another Transport When Transport-Layer Isolation Is Needed

A QUIC-based transport provides streams with independent delivery ordering; packet loss in one stream does not necessarily block delivery of fully received data in another stream like TCP HOL does. However, streams can still share congestion control and connection bandwidth. The system must also have an RSocket implementation and deployment infrastructure supporting that transport.

Do not assume simply changing a Spring Boot property gives you QUIC. Verify support from the RSocket library, proxies, load balancers, network environment, and security requirements before choosing this approach.

## 8. Observing and Diagnosing in Production Environments

When multiple streams slow down together, investigate whether the cause lies in TCP, RSocket flow control, the event loop, or downstream services. Collect telemetry at both the transport and application layers.

Metrics and signals to monitor include:

- Retransmission rate, duplicate ACK/SACK counts, and TCP retransmission timeouts.
- RTT, packet-loss recovery time, and latency variance per connection.
- Bytes queued in socket send/receive buffers and congestion window status if observability tools expose them.
- Elapsed time from request dispatch to frame receipt, tagged with connection ID and RSocket stream ID.
- Demand, requested element count, buffer length, and drop/error counts per pipeline.
- Event loop occupancy time, callback execution time, and latency of dependencies such as databases or other services.

A useful signal is multiple unrelated streams experiencing latency spikes on a single connection at the exact moment retransmissions increase. That is suggestive evidence of TCP HOL, though it should still be cross-checked against traces and application metrics. If only one stream slows down while other streams on the same connection behave normally, check flow control, processing logic, or dependencies specific to that stream first.

## 9. How to Verify with a Controlled Experiment

You can build an experiment with two streams on the same RSocket connection: the first stream sends large or continuous payloads, while the second stream sends small periodic messages. Then introduce controlled packet loss and latency on the network link.

Run two comparison passes:

1. Have both streams share a single connection.
2. Move the heavy-load stream onto a second connection, keeping the latency-sensitive stream on the first connection.

Record payload send times, payload receive times, RTT, retransmissions, and connection IDs. If in the first pass small messages behind lost byte ranges are also delayed, whereas in the second pass the impact drops noticeably on the remaining connection, the results demonstrate the per-TCP-connection scope of HOL.

During testing, keep application load, payload sizes, and network conditions equivalent between the two passes. Also monitor CPU and event loops to avoid misattributing application latency to TCP HOL. Do not run packet-loss injection tests in production environments.

## 10. Conclusions When Designing RSocket Systems

Multiplexing enables multiple logical streams to share one RSocket connection, but when the transport is TCP, all bytes in the same connection direction still obey transmission order. When a segment is lost, TCP must recover the gap before delivering subsequent bytes to the application; frames of other streams sitting behind it may also have to wait.

When designing, identify which streams are latency-sensitive, which generate high traffic volume, and whether they should share a connection. Combine backpressure, bounded buffers, proper event-loop handling, retransmission monitoring, and consider separating connections by quality of service. If stronger transport-layer isolation is needed, evaluate a transport with appropriate semantics supported by the implementation library.
