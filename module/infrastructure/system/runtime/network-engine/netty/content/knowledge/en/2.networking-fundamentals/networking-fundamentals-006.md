# Latency, Throughput, and Concurrent Connections

## 1. Why Must You Look at All Three Metrics?

When building **asynchronous network clients/servers with Netty**, a system can hold tens of thousands of open connections yet still respond slowly; or respond very fast at low load yet collapse in performance as request rate rises. The three quantities **latency**, **throughput**, and **concurrent connections** describe different facets of the same system.

In the **Networking Fundamentals** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`, the goal is to understand these metrics from the network layer up to the application layer, and then use them to design and measure `EventLoop`, `Channel`, `ChannelPipeline`, codecs, TCP/UDP, `ByteBuf` management, backpressure, and TLS. The core point: an asynchronous architecture saves threads from blocking on I/O, but **it does not automatically eliminate CPU, bandwidth, memory, or business-processing limits**.

| Metric | What does it measure? | Common units | Question to answer |
| --- | --- | --- | --- |
| Latency | Time from a **clearly defined** start milestone to end milestone | ms, µs; p50/p95/p99 | How long does one request take to receive its result? |
| Throughput | Number of work units completed per unit of time | request/s, message/s, byte/s, bit/s | How much work does the system serve per second? |
| Concurrent connections | Number of sessions/connections open at the same point in time | connections | How many sockets/`Channel`s currently exist? |
| In-flight requests | Requests that entered the system without a final result yet | in-flight requests | How much work is actually occupying processing capacity? |
| Error rate | Percentage of failed, timed-out, or rejected requests | % | Is reported throughput hiding errors? |

**Important distinction:** 20,000 open TCP connections does not mean 20,000 simultaneous requests. An idle connection consumes some resources but almost no CPU for message processing; conversely, a single HTTP/2 connection can carry many active streams/requests.

## 2. Latency: Start and End Milestones Must Be Defined

### 2.1. Types of Latency

- **One-way latency:** time for data to travel from A to B. Measuring accurately across two machines generally requires proper clock synchronization.
- **Round-trip time (RTT):** time for one outbound trip and one return response; measurable from one side without synchronizing clocks across two machines.
- **Connection establishment latency:** time to complete a TCP connection, plus TLS handshake if present. DNS and connect may be included or excluded depending on the definition.
- **Request/response latency:** time from when the client starts sending a request until it receives the complete response per the application protocol.
- **Server processing latency:** duration the server spends processing between chosen measurement milestones; not identical to end-to-end latency perceived by the client.
- **Queueing latency:** time spent waiting for a resource, such as a worker executor, application queue, connection pool, or socket writability.

A useful breakdown for an end-to-end request is:

```text
T_client_observed
  ≈ T_dns_connect_tls (if a new connection is needed)
  + T_network_request
  + T_server_queue
  + T_server_processing
  + T_response_encode_write
  + T_network_response
  + T_client_decode
```

This is a **component model**, not a rigid formula: some stages can overlap via streaming/pipelining, and measurement boundaries vary. For reused connections, the DNS/TCP/TLS handshake portion is normally excluded from individual request latency.

### 2.2. Why Does p99 Matter?

Across 10,000 measured requests, `p50 = 10 ms` means roughly half of requests have latency at or below 10 ms; `p99 = 250 ms` means roughly 99% of requests do not exceed 250 ms under the percentile method used. p99 **does not mean every slow request takes exactly 250 ms**. Some requests may still take seconds.

For example, an API with p50 of 12 ms but p99 of 900 ms. The average may look fine, while roughly 1% of requests suffer a bad experience. At high traffic, 1% is still a substantial volume. Measure **p50, p95, p99, sample count, timeouts, and errors** together, grouped by endpoint, payload size, and client type.

As load increases, latency typically rises sharply just before or as the system reaches saturation: queues grow because the arrival rate approaches or exceeds the service rate. Even at steady load below capacity, latency spikes can arise from GC, retransmissions, CPU scheduling, locks, synchronous I/O, or downstream issues.

### 2.3. What Typically Adds Latency in Netty?

```mermaid
flowchart LR
    A["Client sends request"] --> B["Network and TCP/TLS"]
    B --> C["EventLoop reads Channel"]
    C --> D["Framing / Decode"]
    D --> E["Process or wait for worker"]
    E --> F["Encode / Outbound queue"]
    F --> G["Socket and network"]
    G --> H["Client receives response"]
```

At every stage, distinguish **actual execution time** from **waiting time**. For instance, the `EventLoop` might take only 0.5 ms to decode, yet the message waited 80 ms because the event loop thread was blocked by another handler. If you only measure from the start of `channelRead0()` to the end of that method, you miss the queueing delay before the callback began.

## 3. Throughput: Useful Work Completed per Second

Throughput should always be stated with its **unit type**. `10,000 request/s` differs from `10,000 message/s` if each request generates multiple messages; `10 MB/s` of application data differs from wire bandwidth because of headers, TLS, retransmissions, and lower protocol layers.

- **Request throughput:** requests completed per second, preferably including success rate.
- **Message throughput:** messages processed/sent per second, useful for custom TCP protocols or WebSocket.
- **Payload goodput:** bytes of useful application data delivered successfully per second.
- **Network throughput:** total bits/bytes traversing the network interface per second, including overhead.
- **Sustainable throughput:** throughput sustained over a sufficiently long measurement window **within acceptable latency and error thresholds**.

**Example 1 — load by message size:** a server sends 5,000 replies/second, each carrying a 2 KiB payload:

```text
Payload per second = 5,000 × 2,048 bytes
                   = 10,240,000 bytes/s
                   = 10.24 MB/s
                   ≈ 81.92 Mbit/s
```

This is outbound payload alone, **excluding** TCP/IP headers, TLS, Ethernet, ACKs, retransmissions, and inbound traffic. A 100 Mbit/s link will have very little headroom left for overhead/other traffic; you cannot treat all 100 Mbit/s as application goodput.

**Example 2 — same requests/s, very different load:** 2,000 requests/s with 1 KiB responses yields ~2.048 MB/s of payload; increasing the response to 100 KiB requires ~204.8 MB/s, exceeding a 1 Gbit/s link in one direction (theoretical ceiling 125 MB/s before subtracting overhead). Benchmark results must therefore state request/response sizes.

Actual throughput is capped by the **bottleneck**: network bandwidth, encryption/decryption CPU, TLS, business logic, DB speed, disk, queues, memory, or load balancers. Adding threads or connections does not make a bottleneck vanish.

## 4. Concurrent Connections vs. In-Flight Requests

### 4.1. Open Connections Are Not Running Requests

A Netty application can hold tens of thousands of `Channel`s. Each TCP `Channel` corresponds to a socket and is usually managed by **one `EventLoop`** for its lifetime. Many channels share a single event loop thread: the model is **not one thread per connection**.

Track these separately:

| Quantity | Meaning | Typical collection method |
| --- | --- | --- |
| Open/active channels | Sockets/channels still active in the process | Track `channelActive`, `channelInactive`, and connection state |
| Idle channels | Open connections with no messages sent/received within a window | Activity timestamps, `IdleStateHandler` |
| Active requests | Requests currently in progress; possibly multiple per channel | Counter incremented on receive, decremented on completion/failure |
| Pending writes | Messages/bytes queued outbound, not yet drained from respective buffers | Queue metrics and writability state |
| Connection churn | Connections opened/closed per second | Connects/s, disconnects/s, TLS handshakes/s |

**Example:** 30,000 clients hold long-lived WebSocket connections, while at any instant only 500 clients are sending requests requiring work. An asynchronous architecture helps manage many idle connections efficiently; business capacity must be evaluated by **requests, bytes, CPU, and in-flight work**, not socket count alone.

### 4.2. Little's Law Connects Latency and Concurrency

In a stable system, given consistent measurement boundaries, Little's Law states:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of work items inside the system, **including both waiting and processing**.
- `λ`: average completion rate (throughput), in requests/s.
- `W`: average time a work item spends in the system, in seconds/request.

**Example 3:** a stable system completes 8,000 requests/s, with each request averaging 150 ms = 0.15 s end-to-end:

\[
L = 8\,000 \times 0.15 = 1\,200\ \text{in-flight requests (average)}
\]

At the same 8,000 requests/s, if time in the system increases to 600 ms, the average in-flight requests rise to **4,800**. That can cause queues and memory to surge even before the RPS chart changes.

**Applicability conditions:** the system is relatively stable; arrival/completion rates are well defined; `W` is the **mean**, not p99. If load exceeds capacity and queues grow unboundedly, do not plug numbers into this steady-state formula to deduce maximum limits or conclude the system is safe. Also, `L` for requests is not the TCP connection count.

### 4.3. Resource Cost of Holding Many Connections

Connection cost includes `Channel` structures, socket/kernel state, file descriptors, on-demand buffers, TLS state (if used), timers, metrics, and session-scoped application data. Consumption **is not a single fixed constant per connection**; it depends on the OS, Netty version, TLS, and traffic.

Budgeting example: if you measure an average of **16 KiB of additional resources per connection** in a specific workload, 40,000 connections require roughly **625 MiB** for that component (40,000 × 16 KiB). This is an **illustrative assumption for calculation**, not Netty's default footprint; measure actual heap, direct memory, and kernel memory.

Related limits include file descriptor/socket limits, ephemeral ports and NAT limits when a client opens many outbound connections, accept backlogs, memory limits, TLS handshake rates, load balancer limits, and idle timeouts. `SO_BACKLOG` primarily affects the queue of connections waiting to be accepted, **not the limit on total open connections**.

## 5. How Do TCP and UDP Affect These Three Metrics?

### 5.1. RTT, Bandwidth, and Bandwidth-Delay Product

TCP data transfer is governed by RTT, send/receive windows, congestion control, and the ability to keep enough data in flight on the wire. **Bandwidth-delay product (BDP)** is the data volume equal to bandwidth multiplied by RTT:

\[
\text{BDP (bytes)} = \frac{\text{bandwidth (bit/s)} \times \text{RTT (s)}}{8}
\]

For a **100 Mbit/s** link with a **40 ms** RTT:

\[
\text{BDP}=\frac{100\,000\,000\times0.04}{8}
=500\,000\ \text{bytes}\approx 500\ \text{kB}
\]

To utilize the link efficiently under ideal conditions, the allowed in-flight data must be large enough, and factors like receiver window, congestion window, and OS socket buffers must be adequate. BDP is **not** a value to plug directly into Netty's `WriteBufferWaterMark`.

### 5.2. TCP Characteristics

TCP provides an **ordered byte stream with retransmission**, without preserving message boundaries. You must therefore use framing such as `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` before measuring messages/s or processing payloads.

- **RTT and packet loss:** lost packets cause retransmissions and increase tail latency; TCP's byte stream must wait for missing data to deliver bytes in order.
- **New connections:** TCP handshake, and TLS handshake if enabled, add overhead compared to connection reuse; if clients constantly open/close connections, throughput can become dominated by handshakes and socket churn.
- **`TCP_NODELAY`:** disables Nagle's algorithm for small, latency-sensitive messages; can increase packet counts and overhead. Benchmark before broad rollout.
- **Frequent small writes:** calling `writeAndFlush()` per message can incur syscall/flush cost; sensible batching improves throughput at the expense of batching latency.
- **Connection pooling/keep-alive:** reusing connections reduces handshakes, but requires idle timeouts, concurrency limits, and handling server-initiated closes.

### 5.3. UDP Characteristics

UDP sends/receives datagrams with no transport-layer guarantees for delivery, ordering, deduplication, or flow control. One `NioDatagramChannel` can receive packets from many peers without spawning a TCP connection per peer.

UDP fits when the application tolerates some packet loss or implements its own pacing/recovery protocol. When measuring UDP latency, always report **packet loss rate** as well; reporting latency only on received packets misrepresents user experience when many packets never arrive. Keeping datagrams below the path MTU reduces IP fragmentation risk. If you implement retransmission over UDP, throughput and latency accounting must include retries.

## 6. Where Does Netty Affect Latency and Throughput?

### 6.1. `EventLoop`: Asynchronous Does Not Mean Infinite CPU

`NioEventLoopGroup` contains event loop threads that process I/O and assigned tasks. Normally one `Channel` belongs to one `EventLoop`, while one event loop manages **many** channels. This avoids dedicating a blocking thread per socket.

However, a handler running on an event loop that calls `Thread.sleep()`, synchronous JDBC, a blocking HTTP client, large file reads, or long CPU computations stalls **other channels on that same loop**. Arbitrarily increasing event loop thread counts can raise scheduling overhead without fixing the bottleneck.

Practical rules:

1. Keep framing, decode/encode, and I/O handlers short; measure CPU and callback duration.
2. Offload potentially blocking work to a separate **bounded-queue** executor or use genuinely asynchronous APIs.
3. When returning results back to a `Channel`, handle the possibility that the channel closed, the request expired, and message ordering needs to be preserved.
4. Never call `sync()`/`await()` on a network future from its event loop; they can block or trigger deadlock-protection errors.
5. Monitor event loop lag, handler execution time, queue depth, and CPU to detect overload.

### 6.2. `ChannelPipeline`, Codecs, and Frame Sizes

Each inbound message can pass through a framing decoder, codec, and business handler. Every extra stage that allocates, copies, or computes adds CPU and latency.

A TCP protocol formatted as `[length][payload]` should validate maximum size before allocating memory. `LengthFieldBasedFrameDecoder` helps block oversized frames. For HTTP, `HttpObjectAggregator` is convenient for small requests, but buffering entire bodies raises memory and latency for large uploads; consider streaming/chunk processing.

`ByteBuf` enables efficient byte manipulation, yet reference-counted buffers must be managed properly: premature release causes use-after-free errors; missing release causes memory leaks. `SimpleChannelInboundHandler` auto-releases inbound messages after the callback by default; keeping a buffer for async work requires copying or `retain()` with clear `release()` rules.

### 6.3. TLS and Security Overhead

TLS provides encryption and peer authentication per configuration. `SslHandler` is placed appropriately in the pipeline to encrypt/decrypt ahead of the application protocol. TLS adds handshake cost, per-connection state memory, and encryption/decryption CPU. **TLS session resumption** and connection reuse reduce handshake overhead when configured safely, but do not reduce per-byte cryptographic cost to zero. Never disable certificate/hostname verification to optimize latency.

## 7. Backpressure: When Receive Speed Exceeds Send or Processing Speed

Imagine a Netty server receiving 20,000 messages/s while downstream can only process 10,000 messages/s. Putting everything into an unbounded queue makes the queue grow by roughly 10,000 messages every second, raising latency along with it. After 60 seconds, the idealized backlog reaches **600,000 messages**, excluding new bursts or other limits. Adding more memory only delays the failure.

```mermaid
flowchart LR
    P["Client / producer"] --> I["Channel inbound"]
    I --> Q["Bounded queue"]
    Q --> D["Worker / downstream"]
    D --> O["Outbound buffer"]
    O --> N["Socket"]
    Q -. "Queue nearly full" .-> C["Slow down / pause reading / reject"]
    O -. "isWritable = false" .-> C
```

**Backpressure** is the mechanism by which a slower consumer signals the data producer to slow down or pause; over TCP, throttling can propagate through socket reads, the receive window, and the application layer. Over UDP, there is no reliable transport-layer backpressure, so you must define explicit drop, rate-limiting, or protocol-feedback policies.

In Netty, `Channel.isWritable()` and the `channelWritabilityChanged()` event indicate when the outbound buffer crosses configured thresholds. Example configuration on a TCP server:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// In ServerBootstrap configuration for accepted child Channels:
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
~~~

Here the low watermark is **64 KiB** and the high watermark is **256 KiB**. When pending outbound bytes exceed the high watermark, the channel typically switches to `isWritable() == false`; after draining below the low watermark, it can become writable again. These thresholds are **throttling signals**, not hard memory caps, and do not include application, TLS, or kernel queues.

Example handler throttling **inbound reads based on outbound writability** in a simple request-response protocol:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ReadBackpressureHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        boolean canWrite = ctx.channel().isWritable();
        ctx.channel().config().setAutoRead(canWrite);
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

When outbound backs up, the handler pauses reading more from the socket via `AUTO_READ`; when writable again, it resumes reading. **This is an illustrative example**, not a complete policy: real applications must coordinate pauses triggered for other reasons, bound internal queues, enforce timeouts, prioritize control messages, and ensure pausing reads cannot cause a protocol deadlock. Never assume `isWritable() == true` means you can write unboundedly.

Common combined strategies include bounded queues, in-flight request limits, checking writability before producing responses, slowing producers, returning explicit overload errors (if protocol permits), timeouts, and downstream circuit breakers. Each `writeAndFlush()` returns a `ChannelFuture` reporting success or failure at the Netty layer; **a successful future does not confirm the peer processed the business logic**.

## 8. Measuring and Validating with Load Experiments

### 8.1. Define SLOs and Measurement Scope First

Example criteria for an internal TCP request/response service:

- **Target load:** 5,000 requests/s, 1 KiB request payload and 2 KiB response payload.
- **Client latency:** p99 under 200 ms at target load, post warm-up.
- **Reliability:** timeouts/errors under 0.1% over the same measurement window.
- **Connections:** 20,000 open connections, with at most 2,000 in-flight requests.
- **Resource limits:** stay within CPU, heap/direct memory, descriptor, and queue limits defined for the test environment.

This is an **illustrative SLO**. Each system must pick thresholds suited to its business, topology, and real hardware.

Metrics to observe simultaneously:

| Scope | Metrics | Interpretation hints |
| --- | --- | --- |
| Client | Request rate, success RPS, p50/p95/p99 latency, errors/timeouts | Actual experience and served load |
| Connections | Open connections, opens/s, closes/s, TLS handshakes/s | Long-lived connections or abnormal churn |
| Netty I/O | Event loop lag, callback time, pending outbound bytes, unwritable transitions | Are I/O handling or writes bottlenecked? |
| Application | In-flight requests, queue depth, executor wait time, downstream latency | Where are queues and tail latency forming? |
| Memory | Heap, direct memory, GC pauses, leak reports | Are `ByteBuf`/pipelines creating memory pressure? |
| OS/network | CPU, RSS, sockets/FDs, NIC traffic, TCP retransmissions, drops | Is the bottleneck in transport/infra or JVM? |

### 8.2. Design Tests That Isolate Causes

1. **Hold connection count fixed, vary request rate:** e.g., 2,000 → 5,000 → 8,000 requests/s to locate saturation and the p99 knee.
2. **Hold RPS fixed, vary connections:** e.g., 1,000 → 10,000 → 30,000 to separate socket/idle/TLS footprint from request processing cost.
3. **Hold requests/s fixed, vary payload:** 1 KiB → 16 KiB → 128 KiB to reveal bandwidth, encoding, and copy overhead.
4. **Induce connection churn:** keep active connections steady while opening/closing many per second; measure TCP/TLS handshakes and file descriptors.
5. **Simulate slow networks and slow downstream:** inject RTT, packet loss, bandwidth caps, or slow down the DB; watch queues and `isWritable()`.
6. **Compare TCP and UDP under real requirements:** for UDP, report packet delivery and loss rates, not only latency of successful packets.

Every test needs warm-up, a steady measurement window, and repeatability. Isolate the load generator or monitoring so the client never becomes the bottleneck. Publish hardware, JVM/Netty versions, Netty/OS settings, payload sizes, TLS, request rates, connection counts, and error percentages alongside results.

**Load generation note:** closed-loop tests (each client waits for a response before sending the next request) throttle send rates when the server slows down, under-sampling overload periods and causing **coordinated omission**. When measuring tail latency at a fixed arrival rate, use open-loop load patterns or tools with appropriate correction, and include timeouts and rejected requests.

### 8.3. Hypothetical Results Table and How to Read It

The following table is purely **illustrative**, not actual Netty benchmark data:

| Target RPS | Successful RPS | p50 | p99 | Errors/timeouts | Notes |
| ---: | ---: | ---: | ---: | ---: | --- |
| 2,000 | 2,000 | 9 ms | 30 ms | 0% | Headroom remaining |
| 6,000 | 5,995 | 16 ms | 105 ms | 0.08% | Tail latency beginning to rise |
| 10,000 | 8,100 | 85 ms | 1,100 ms | 19% | Saturated; failing to meet target load |

In the last row, you cannot claim "throughput reached 10,000 RPS" when only 8,100 RPS succeeded. When latency and errors spike together, investigate the bottleneck before tweaking thread counts or tuning knobs.

## 9. Testing Codecs/Handlers and Verifying Performance

`EmbeddedChannel` is useful for checking framing logic, handlers, and `ByteBuf` lifecycles without real sockets. For example, a TCP line can split across two reads:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Inside a JUnit 5 test method.
EmbeddedChannel channel =
    new EmbeddedChannel(new LineBasedFrameDecoder(64));

channel.writeInbound(
    Unpooled.copiedBuffer("hello ", StandardCharsets.UTF_8)
);
assertNull(channel.readInbound()); // Not a full frame yet.

channel.writeInbound(
    Unpooled.copiedBuffer("Netty\n", StandardCharsets.UTF_8)
);

ByteBuf frame = channel.readInbound();
try {
    assertEquals(
        "hello Netty", frame.toString(StandardCharsets.UTF_8)
    );
} finally {
    frame.release(); // Test takes ownership of the ByteBuf.
    channel.finishAndReleaseAll();
}
~~~

The test verifies that the decoder reassembles the message properly and memory is released. You can add cases for oversized frames, truncated packets, mid-stream closes, codec errors, `SimpleChannelInboundHandler` auto-release, and queue state. **`EmbeddedChannel` does not simulate NICs, TCP congestion, real TLS handshakes, OS scheduling, or network latency**; logic unit tests do not replace real-socket client/server benchmarks.

For performance benchmarks, record timelines using a monotonic clock like `System.nanoTime()` within the **same process** to measure elapsed durations. Comparing timestamps across machines requires considering clock sync and skew. Completion time of Netty's `writeAndFlush()` measures write progress, **not RTT or client response processing time**.

## 10. Identifying Bottlenecks and Choosing the Right Action

| Observed symptom | Likely causes | Verification / adjustment |
| --- | --- | --- |
| High p99, high event loop lag | Blocking handler, CPU-bound work, GC, or overloaded event loop | Profile callbacks, thread dumps, GC metrics; move blocking work to bounded executor |
| RPS plateaus despite more connections; NIC near saturation | Bandwidth/goodput ceiling | Measure bidirectional bytes/s, payloads, retransmissions; shrink payloads or add network capacity |
| RPS drops while queues/in-flight keep growing | Arrival rate exceeds service rate | Bounded queues, backpressure, rate limits, load shedding, scale downstream |
| Direct memory/RSS grows with connection count | Large buffers or TLS state; possible ref-count leak | Measure memory/channel and leak detector; audit `release`/`retain` |
| Slowness mainly on new connections | DNS/TCP/TLS handshake, connection churn | Measure connect/TLS latency separately, reuse connections, check certs and load balancer |
| `isWritable()` frequently false, pending writes rise | Slow reader or outbound rate too high | Throttle producer, bound queues, inspect bandwidth and peer speed |
| UDP p99 looks good yet high packet loss | Measuring only successful packets; drops/fragmentation | Report delivery rate, datagram size, packet loss; add retries/compensation if needed |

Never optimize based solely on "high connection count." Validation should start with **SLOs, metrics, and actual bottlenecks**, changing one variable at a time to measure exact impact.

## 11. Practice Exercises and Self-Check Questions

**Exercise A — Calculate concurrency:** a steady service completes 4,000 requests/s with an average time in system of 75 ms. Using Little's Law:

\[
L = 4\,000 \times 0.075 = 300\ \text{average in-flight requests}
\]

If 3,000 TCP connections are open, what can we conclude? **Answer:** you cannot infer how many channels are actively processing from Little's Law alone; 300 is the average **in-flight requests**, while 3,000 is the connection count. A channel may be idle or carry multiple requests depending on the protocol.

**Exercise B — Calculate payload throughput:** 12,000 messages/s × 512 bytes = **6,144,000 bytes/s**, equal to **6.144 MB/s** or **49.152 Mbit/s** one-way payload; add overhead and reverse-direction traffic when estimating NIC utilization.

**Exercise C — Netty experiment:** build a TCP server with length-prefixed frames that echoes small payloads and holds 5,000 connections. Keeping connections constant, ramp up send rate until `isWritable()` starts turning false. Record success RPS, p50/p99, pending writes, queue depth, event loop lag, heap/direct memory, and CPU. Then vary one by one: watermarks, queue bounds, write batching/flushing, and a dedicated executor for blocking tasks; state the latency vs. throughput trade-offs. Use `EmbeddedChannel` to test framing and reference counting; use real sockets to measure network latency.

Answer these questions yourself:

1. Why do 50,000 open TCP connections not equal 50,000 in-flight requests?
2. Why can reporting only RPS without p99 and error rate be misleading?
3. Why can increasing load make queues and p99 jump sharply even before CPU hits 100%?
4. When can `TCP_NODELAY` reduce latency and when can it increase overhead?
5. Why is `WriteBufferWaterMark` not a hard memory cap?
6. Why is measuring latency of received UDP packets while ignoring packet loss insufficient?
7. When should TLS handshake time be separated from per-request latency?
8. Why must the `EventLoop` be protected from blocking operations when building Netty clients/servers?

**Core principle to master:** Netty system performance must be evaluated across **completion time, successful work rate, and concurrent work/connections**, under the same load conditions. Event-driven architecture enables scaling connections; real-world limits are governed by the entire data path, from transport and `ByteBuf` to queues, business logic, and downstream services.
