# Message Throughput, Inbound/Outbound Bytes, and Response Latency in Netty

> **Chapter:** Observability  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Instrumenting asynchronous clients/servers using `EventLoop`, `Channel`, pipeline handlers, codecs, `ByteBuf`, TCP/UDP, TLS, and backpressure. Java examples follow Netty 4.1 conventions without requiring a specific metrics library.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **message throughput** (messages/sec) from **byte throughput** (bytes/sec), as well as per-connection versus service-wide measurements.
2. Clearly define measurement boundaries for **transport bytes** versus **application messages** in `ChannelPipeline`, including with TLS and decoders.
3. Explain the differences between **server-side processing latency**, **outbound write duration**, and **client-side round-trip time (RTT)**.
4. Design Counters, Histograms, Gauges, and metric labels without causing excessive cardinality.
5. Place inbound/outbound traffic handlers, correlate requests and responses via correlation IDs, and use `System.nanoTime()` properly.
6. Interpret p50, p95, and p99 results and diagnose throughput drops caused by `EventLoop` congestion, business queues, slow clients, or network errors.
7. Verify measurement correctness with `EmbeddedChannel` and end-to-end testing over real sockets/TLS.
8. Avoid double-counting, logging sensitive data, running blocking work on the `EventLoop`, or misinterpreting `ChannelFuture` states.

## 2. Why Measure Both Throughput and Latency?

A Netty server can handle tens of thousands of asynchronous connections and still fail when clients ramp up send rates, business handlers slow down, downstream dependencies stall, or clients consume too slowly.

Looking at a single metric easily leads to wrong conclusions:

- "20,000 messages/sec" does not tell you whether each message is 100 bytes or 1 MiB.
- "80 MiB/sec inbound" does not tell you how many valid requests were decoded.
- "`writeAndFlush()` succeeded" does not prove the peer received or processed the business operation.
- "12 ms average latency" can hide 1% of requests waiting several seconds.
- "Low CPU" does not mean there is no bottleneck: threads may be waiting on a DB, TCP flow control, or queues.

A useful dashboard must answer three questions:

1. **How much data is entering and leaving?**
2. **How long does each request take to produce a response?**
3. **When throughput or latency degrades, where is data waiting?**

```mermaid
flowchart TD
    A[TCP socket / Channel] --> B[Count transport bytes]
    B --> C[TLS / codec / decoder]
    C --> D[Count business messages]
    D --> E[Business handler / executor]
    E --> F[Measure request -> response duration]
    F --> G[Encoder / TLS / outbound]
    G --> H[Count outbound bytes]
    D -. correlate .-> F
    I[EventLoop lag / queue / writability] -. explain bottlenecks .-> E
```

## 3. Three Foundational Metric Groups

| Group | Unit | Example Meaning | Do Not Confuse With |
| --- | --- | --- | --- |
| Message throughput | messages/s, requests/s, responses/s | Number of business messages crossing a boundary | Number of TCP packets or `channelRead()` callbacks |
| Byte throughput | bytes/s, MiB/s | Data volume at the chosen pipeline position | Payload size may differ from bytes on the wire |
| Response latency | ms, s; p50/p95/p99 | Time to complete a transaction by a specific definition | `ChannelFuture` success is not a business ACK |

To compare environments or software releases, always document **the definition and start/end points**. Two systems sharing the name "request latency"—one stopping at `write()`, the other when the client receives the response—will report different numbers.

### 3.1. Throughput Is a Rate Over a Time Interval

If a handler receives 48,000 valid messages over 10 seconds:

\[
\text{message throughput} = \frac{48\,000}{10} = 4\,800\ \text{message/s}
\]

If the transport receives 80,000,000 bytes over 10 seconds:

\[
\text{byte throughput} = \frac{80\,000\,000}{10} = 8\,000\,000\ \text{B/s}
\]

This is decimal **bytes/sec**; to display MiB/s, divide by `1\,048\,576`. Distinguish **MB** (10^6 bytes) from **MiB** (2^20 bytes), and **Mb/s** (megabits/sec) from **MB/s** (megabytes/sec).

Throughput over a 1-second window is sensitive to bursts, whereas a 5-minute window shows a steadier trend. Use both short and long views so you neither miss transient congestion nor overreact to an isolated spike.

### 3.2. Computing Average Message Size

For example, if the same interval records 60 MiB inbound and 120,000 application messages:

\[
\text{bytes/message} \approx \frac{60 \times 1\,048\,576}{120\,000} \approx 524{,}3\ \text{B/message}
\]

However, this division **is only meaningful if bytes and messages measure the exact same traffic set**. If the byte counter includes TLS handshakes, Ping/Pong frames, OS retransmissions, or other traffic excluded from the message counter, the ratio is only an approximation and must not be interpreted as "exact average request size."

To measure payload sizes accurately, read `readableBytes()` on the frame/message right at the application boundary and record it in a dedicated Histogram.

## 4. Choosing Measurement Boundaries in ChannelPipeline

Netty inbound events flow from the head of the pipeline toward downstream handlers; outbound writes flow in reverse. **Handler placement defines the metric's meaning.**

Suppose a TCP client/server uses TLS and a line-delimited protocol:

```text
HEAD
  │
  ├─ wireByteMetrics       ← Transport ByteBuf (before TLS decryption)
  ├─ SslHandler            ← decrypt inbound / encrypt outbound
  ├─ LineBasedFrameDecoder
  ├─ StringDecoder
  ├─ StringEncoder
  ├─ businessMetrics       ← String request/response
  └─ businessHandler
TAIL
```

- **Inbound:** socket → `wireByteMetrics` → `SslHandler` → decoder → `businessMetrics` → business.
- **Outbound:** business → `businessMetrics` → encoder → `SslHandler` → `wireByteMetrics` → socket.
- If `wireByteMetrics` sits **before `SslHandler` in pipeline order**, it counts `ByteBuf` TLS records passing through the handler, including Netty-generated overhead/handshakes. This is the byte count at the pipeline boundary near the transport; it is **not** a counter of every physical NIC byte or TCP retransmission.
- If byte metrics sit **after `SslHandler`**, the measured bytes are typically **application-side plaintext**, which differs from bytes with TLS overhead.
- `businessMetrics` after the decoder counts framed messages rather than arbitrary TCP fragments.

A single `ByteBuf` read from a socket may contain multiple messages; conversely, one message may span multiple `channelRead()` calls before the decoder emits a frame. Therefore, **never** treat every `channelRead()` event at the head of the pipeline as one "request."

### 4.1. Metric Definitions by Pipeline Position

| Position | What It Counts | What It Does Not Count or Prove |
| --- | --- | --- |
| Before inbound TLS | `ByteBuf` containing data from transport, possibly TLS records | Valid request count |
| After TLS, before decoder | Decrypted plaintext bytes | TLS overhead or completed requests |
| After decoder | Valid frames/messages forwarded down the pipeline | TCP packet count or finished request processing |
| Before outbound encoder | Application responses/messages submitted to the pipeline | Whether the peer actually received them |
| After encoder, before outbound TLS | Encoded protocol payload bytes | TLS overhead |
| After outbound TLS, before transport | Encrypted/outbound `ByteBuf` passed down | TCP ACK or client processing |
| Client-side via correlation ID | Protocol-contract RTT/response latency | Exact breakdown per network hop without tracing |

With WebSockets, counting `WebSocketFrame` does not equal counting **business messages** when fragmentation/continuation frames exist. With HTTP/2, one TCP `Channel` carries many streams; metrics must track requests/streams, not just `Channel` reads. With UDP, each `DatagramPacket` is one datagram, yet a successful send does not guarantee delivery.

## 5. Counter, Histogram, and Gauge: Using the Right Type

| Metric Type | Nature | Netty Example |
| --- | --- | --- |
| **Counter** | Monotonically increasing within a process lifetime; resets on restart | `netty_wire_bytes_read_total`, `netty_app_requests_total` |
| **Histogram** | Distribution of observations across buckets, count, and sum | `netty_response_latency_seconds` |
| **Gauge** | Value that can rise or fall | `netty_active_channels`, `netty_pending_requests` |
| **Rate from Counter** | Derived speed over a time window | `rate(netty_app_requests_total[5m])` |

Units should be explicit in metric names:

- `_total` for monotonic counters.
- `_seconds` for durations; convert ms/nanos to seconds when exporting.
- `_bytes` for byte values; `_bytes_total` when a Counter.
- `_in_flight` or `_pending` for Gauges of waiting counts.
- `_ratio` when representing a ratio (0 to 1), if your system emits ratio metrics.

Do not measure latency with a "total milliseconds" Counter and inspect raw totals alone. Histograms expose distributions, especially p95/p99 tail latency.

### 5.1. Suggested Minimum Metric Set

| Metric | Type | Boundary / Meaning |
| --- | --- | --- |
| `netty_wire_bytes_read_total` | Counter | Inbound `ByteBuf` bytes at the wire handler |
| `netty_wire_bytes_write_attempted_total` | Counter | Outbound bytes submitted to the pipeline at the wire handler |
| `netty_wire_bytes_write_success_total` | Counter | Bytes whose outbound write promise succeeded |
| `netty_app_requests_total` | Counter | Valid requests passing through the business metrics handler |
| `netty_app_responses_attempted_total` | Counter | Responses written into the application pipeline |
| `netty_app_responses_write_failed_total` | Counter | Failed response write futures |
| `netty_response_latency_seconds` | Histogram | Decoded request received → response write future completed |
| `netty_response_timed_out_total` | Counter | No response within measurement deadline |
| `netty_active_channels` | Gauge | Currently open/active connections |
| `netty_pending_business_requests` | Gauge | Application requests currently pending |
| `netty_unwritable_channels` | Gauge | Channels experiencing outbound pressure |
| `netty_eventloop_task_lag_seconds` | Histogram | Delay while tasks wait for EventLoop execution |

In documentation and dashboards, clearly distinguish **write attempted** from **write future success**; never add them together as two independent traffic sources.

## 6. Netty Code: Counting Inbound/Outbound Bytes at the Transport Boundary

The example below avoids coupling to Prometheus or Micrometer to keep focus on Netty. A real `MetricsRecorder` must record metrics **quickly, thread-safely, without blocking, and without throwing exceptions on the I/O thread**.

```java
interface MetricsRecorder {
    void add(String metricName, long delta);
    void observeSeconds(String metricName, double seconds);
}
```

The handler extends `ChannelDuplexHandler` to observe both reads and writes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WireByteMetricsHandler extends ChannelDuplexHandler {
    private final MetricsRecorder metrics;

    WireByteMetricsHandler(MetricsRecorder metrics) {
        this.metrics = metrics;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            metrics.add("netty_wire_bytes_read_total", bytes);
        }

        // Observe only; do not modify readerIndex or release.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();

            metrics.add(
                "netty_wire_bytes_write_attempted_total", bytes);

            promise.addListener(done -> {
                if (done.isSuccess()) {
                    metrics.add(
                        "netty_wire_bytes_write_success_total", bytes);
                } else {
                    metrics.add(
                        "netty_wire_write_failure_total", 1L);
                }
            });
        }

        // Preserve the promise and message ownership.
        ctx.write(msg, promise);
    }
}
```

**Exact interpretation:**

- `readableBytes()` does not advance the read index; never call `readBytes(...)` just to count.
- Inbound forwards via `ctx.fireChannelRead(msg)`, outbound via `ctx.write(msg, promise)` to preserve data flow.
- Attach the listener **before** forwarding the write; the callback updates success/failure based on `ChannelPromise`.
- Do not `release()` the buffer because this handler only observes and does not take lasting ownership.
- "Write success" follows Netty/transport write semantics at the observation point; it is **not equivalent to a business ACK** or proof that the client read the data.
- The example handler counts only `ByteBuf`. If placed where `ByteBufHolder`, `DatagramPacket`, `FileRegion`, or custom messages arrive, add matching handling; never cast blindly or assume every object is a `ByteBuf`.
- Counting before `SslHandler` includes TLS record bytes, including control/handshake traffic; separate TLS and non-TLS connections with a **bounded-cardinality** transport-type label.

If recording metrics throws an exception, it can break the pipeline or leak messages if forwarding is skipped. Production recorders must be fail-safe and never perform blocking I/O, synchronous network pushes, or heavy histogram work directly on the EventLoop.

### 6.1. Placing the Handler in the Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class ObservedServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tls; // null for plaintext TCP service.
    private final MetricsRecorder metrics;

    ObservedServerInitializer(SslContext tls, MetricsRecorder metrics) {
        this.tls = tls;
        this.metrics = metrics;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        // Inbound: WireByteMetricsHandler runs before SslHandler.
        // Outbound: TLS encrypts before reaching WireByteMetricsHandler.
        ch.pipeline().addLast(
            "wireMetrics", new WireByteMetricsHandler(metrics));

        if (tls != null) {
            SslHandler ssl = tls.newHandler(ch.alloc());
            ch.pipeline().addLast("tls", ssl);
        }

        ch.pipeline().addLast("frame",
            new LineBasedFrameDecoder(8192));
        ch.pipeline().addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));

        ch.pipeline().addLast(
            "businessMetrics", new BusinessMetricsHandler(metrics));
        ch.pipeline().addLast(
            "business", new ExampleRequestHandler());
    }
}
```

`BusinessMetricsHandler` is implemented in Section 7. `ExampleRequestHandler` represents business logic and should be replaced by your real handler. For HTTPS/WebSocket/HTTP/2 servers, swap in the appropriate codecs and "logical message" measurement points.

**The placement of `wireMetrics` is deliberate.** Moving it after TLS in pipeline order changes byte counts into decrypted/pre-encryption application-layer bytes. Never move its position between releases while comparing charts as though the metric definition stayed identical.

## 7. Netty Code: Counting Messages and Measuring Response Latency

Example line-based TCP protocol:

```text
Request:  requestId|command\n
Response: requestId|result\n
```

Assumptions:

- `requestId` is non-empty, up to 64 characters long, and unique among pending requests **on a single Channel**.
- `LineBasedFrameDecoder` already bounds frame length.
- Each request has at most one response correlated by ID; responses may complete out of request order.
- The metric tracking timer has a 5-second timeout; measurement timeout **does not** automatically cancel the business request.
- The metrics handler holds per-channel state, so create a **new instance per Channel** and **do not** annotate it `@Sharable`.

### 7.1. Handler Measuring Request → Write Completion

```java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

final class BusinessMetricsHandler extends ChannelDuplexHandler {
    private static final int MAX_TRACKED = 128;
    private static final long TIMING_TIMEOUT_SECONDS = 5L;

    private final MetricsRecorder metrics;

    // Handler is per-Channel; state is mutated only on the EventLoop.
    private final Map<String, PendingTiming> pending = new HashMap<>();

    private static final class PendingTiming {
        final long startNanos;
        ScheduledFuture<?> timer;

        PendingTiming(long startNanos) {
            this.startNanos = startNanos;
        }
    }

    BusinessMetricsHandler(MetricsRecorder metrics) {
        this.metrics = metrics;
    }

    private static String idOf(String line) {
        int p = line.indexOf('|');
        if (p <= 0 || p > 64) {
            return null;
        }
        return line.substring(0, p);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof String) {
            metrics.add("netty_app_requests_total", 1L);
            String id = idOf((String) msg);

            if (id == null) {
                metrics.add("netty_app_invalid_request_id_total", 1L);
            } else if (pending.containsKey(id)) {
                metrics.add("netty_app_duplicate_request_id_total", 1L);
            } else if (pending.size() >= MAX_TRACKED) {
                // Bounded tracking; DO NOT allocate unbounded memory.
                metrics.add("netty_timing_tracking_overflow_total", 1L);
            } else {
                PendingTiming timing =
                    new PendingTiming(System.nanoTime());

                timing.timer = ctx.executor().schedule(() -> {
                    if (pending.remove(id, timing)) {
                        metrics.add(
                            "netty_response_timed_out_total", 1L);
                    }
                }, TIMING_TIMEOUT_SECONDS, TimeUnit.SECONDS);

                pending.put(id, timing);
            }
        }

        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        if (msg instanceof String) {
            metrics.add(
                "netty_app_responses_attempted_total", 1L);

            String id = idOf((String) msg);
            PendingTiming timing =
                id == null ? null : pending.remove(id);

            if (timing != null) {
                timing.timer.cancel(false);

                promise.addListener(done -> {
                    double elapsedSeconds =
                        (System.nanoTime() - timing.startNanos)
                            / 1_000_000_000.0;

                    metrics.observeSeconds(
                        "netty_response_latency_seconds",
                        elapsedSeconds);

                    if (!done.isSuccess()) {
                        metrics.add(
                            "netty_app_responses_write_failed_total",
                            1L);
                    }
                });
            } else {
                metrics.add(
                    "netty_app_unmatched_response_total", 1L);
            }
        }

        ctx.write(msg, promise);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        int abandoned = pending.size();
        for (PendingTiming timing : pending.values()) {
            timing.timer.cancel(false);
        }
        pending.clear();
        metrics.add("netty_response_aborted_total", abandoned);

        ctx.fireChannelInactive();
    }
}
```

### 7.2. Metric Semantics in the Example

- `netty_app_requests_total` increments when the handler sees a decoded inbound `String`. This measures **decoded input reaching the handler**, not that the request was accepted or processed successfully by business logic.
- `netty_app_responses_attempted_total` increments when a `String` response passes through the metrics handler's `write()`. Avoid calling `write()` from a pipeline position that bypasses this handler if complete measurement is desired.
- `netty_response_latency_seconds` records elapsed time from decoded request arrival until the **outbound write promise** completes, including wait and processing times in steps executed between those two points.
- Measuring at write promise completion may include network write/backpressure wait time; it **does not** confirm that the client application read the data or the remote side processed it.
- `netty_response_timed_out_total` is only an **instrumentation** timeout after 5 seconds. It neither cancels the request nor guarantees the request is no longer running.
- `netty_response_aborted_total` counts open timing entries when the Channel closes; do not interpret this as an exact count of business transactions guaranteed to have failed.
- When two responses share an ID or a response has no matching request, metrics signal a **correlation** bug. The metrics handler must never try to "fix" business logic by guessing another request.

**Threshold note:** `MAX_TRACKED=128` only bounds memory of the *metrics handler*. It is **not an admission quota** for the business handler. The application still needs independent limits on in-flight requests, worker queues, payload bytes, and outbound writes; under overload, return errors or close the Channel per your protocol contract.

### 7.3. Connecting a Business Handler for Testing

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

// Fast-response example only; never run database/blocking calls on the EventLoop.
final class ExampleRequestHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {
        int separator = line.indexOf('|');
        if (separator <= 0) {
            ctx.close();
            return;
        }

        String id = line.substring(0, separator);

        // ctx.writeAndFlush travels backward through businessMetrics handler.
        ctx.writeAndFlush(id + "|OK\n");
    }
}
```

The pipeline from Section 6 uses `StringEncoder` to convert responses to `ByteBuf` and `LineBasedFrameDecoder` for inbound framing. Calling `ctx.writeAndFlush(...)` **from the metrics handler's own context** without adjusting the outbound path would start the write ahead of it and bypass `BusinessMetricsHandler.write()`. Handler placement and write APIs must be verified with tests.

### 7.4. How Does Client-Side Measurement Differ?

If a client wants to know **application RTT**, capture the timestamp **before sending the request** and stop when the client decodes the correlated response; this spans client queue/encoding, network, server time, return network, and client callbacks.

```text
Client:
t0 = System.nanoTime() before submitting request
    -> write/encode/TLS/TCP
    -> network to server
    -> server processing
    -> network back to client
t1 = System.nanoTime() upon receiving response with matching requestId

Client RTT = (t1 - t0) / 1_000_000.0 ms
```

A client can also measure `write_completion_latency` from `t0` to write future success. That metric is **distinct from** request-response RTT. If a request times out or reconnects, end measurement according to the attempt's termination rules; never match a response from an old Channel to a new request.

If client and server clocks are not synchronized, never subtract client `t0` from server `t1` to compute latency. Use a monotonic clock within **the same process**; for cross-service breakdowns, use tracing spans while accounting for clock-skew limits.

## 8. Metrics Architecture and Impact on EventLoop

One EventLoop can serve many Channels. Every metrics callback sits on the hot path: even a few microseconds accumulate across millions of messages.

An observability design should ensure:

- Counters/Gauges/Histograms update via thread-safe structures without network I/O per message.
- Exporters or scrapers collect on an independent schedule; never `HTTP POST` metrics directly inside `channelRead()`.
- Full payloads/requests/responses are never stored inside metric structures.
- New metric series are never created per `channelId` or `requestId`.
- Global locks are avoided on every callback wherever possible.
- Queue depth/latency of the **telemetry subsystem itself** is monitored.

### 8.1. Separating Measurement by Level

| Level | How to Measure | Value |
| --- | --- | --- |
| Channel | Per-handler state or attributes, aggregated on close | Understand per-connection behavior |
| EventLoop | Task lag, task runtime, active Channel count | Detect blocking callbacks |
| Server process | Node-wide Counters/Histograms | Track capacity and performance |
| Upstream/tenant/route | Bounded, meaningful label sets | Identify overload sources |
| Cluster | Aggregated across instances | Evaluate capacity and SLOs |

**Do not export every Channel as an independent time series.** 100,000 Channels with multiple labels each creates massive cardinality. To inspect a specific connection, use sampled logging/tracing or access-controlled debugging.

### 8.2. Labels to Use and Labels to Avoid

Labels with bounded cardinality:

```text
service="netty-gateway"
direction="inbound"
protocol="tcp"
transport_security="tls"
result="success"
operation="publish"
```

Labels that can explode cardinality and should be avoided:

```text
channel_id="... per connection ..."
request_id="... per request ..."
client_ip="... per client ..."
user_id="... per user ..."
raw_exception_message="... unbounded text ..."
```

Never place secrets, tokens, or payloads in metric labels or logs. TLS errors, exceptions, and endpoints must be grouped into controlled categories rather than using raw exception strings as labels.

## 9. Histograms and Tail Latency: Why p99 Matters

Suppose 990 requests complete in 10 ms, while 10 requests take 2 seconds.

Average:

\[
\frac{990 \times 10 + 10 \times 2\,000}{1\,000}
= 29{,}9\ \text{ms}
\]

An average of 29.9 ms may look "fine," yet 1% of requests actually took **2,000 ms**. Users and callers care deeply about tail latency because a single user action often fans out across multiple sequential service calls.

By standard percentile definitions:

- **p50:** roughly half of observations do not exceed this value.
- **p95:** roughly 95% of observations do not exceed this value.
- **p99:** roughly 99% of observations do not exceed this value.
- Percentiles require sufficient sample volume to be meaningful; p99 over 10 requests carries far less weight than p99 over tens of thousands of requests.

With fixed-bucket histograms, percentiles are **approximated** from buckets; overly coarse buckets can make p99 inaccurate.

### 9.1. Choosing Buckets Aligned with SLOs

Suppose the target is "95% of responses under 200 ms." The histogram should include buckets bracketing that threshold:

```text
5 ms, 10 ms, 25 ms, 50 ms, 100 ms,
200 ms, 400 ms, 800 ms, 1.6 s, 3.2 s, ...
```

Specifically in Prometheus, the base unit for duration should be **seconds**, e.g., 0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.4, ...

Buckets should be tested against your actual workload profile to avoid unnecessary overhead or poor resolution in critical regions.

## 10. Reference Prometheus/PromQL Queries

The following expressions **assume** the application exports Counters and classic Histograms with the exact names listed above. If using Micrometer, OpenTelemetry, or native histograms, series names and query syntax may differ.

**Service-wide request throughput, 5-minute average rate:**

```promql
sum(rate(netty_app_requests_total[5m]))
```

**Inbound/outbound byte throughput in MiB/s:**

```promql
sum(rate(netty_wire_bytes_read_total[5m])) / 1048576

sum(rate(netty_wire_bytes_write_success_total[5m])) / 1048576
```

**p95 response latency from histogram buckets:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(netty_response_latency_seconds_bucket[5m])
  )
)
```

**p99 by service/operation when labels are bounded:**

```promql
histogram_quantile(
  0.99,
  sum by (le, service, operation) (
    rate(netty_response_latency_seconds_bucket[5m])
  )
)
```

**Recent write error ratio relative to attempted responses:**

```promql
sum(rate(netty_app_responses_write_failed_total[5m]))
/
clamp_min(
  sum(rate(netty_app_responses_attempted_total[5m])),
  1
)
```

The final expression only estimates the error ratio measured at that handler and clamps the denominator to avoid division by zero; it does not represent **business error rate**. Under low traffic or when metrics span different scopes, design matching numerators and denominators instead of relying on this ratio blindly.

### 10.1. Counter Resets and Rate Windows

Counters reset to 0 when a process restarts. `rate(...)` is designed to handle resets within appropriate observation windows; never calculate rates by manually subtracting end minus start values without accounting for restarts.

A 1-minute window reacts fast but is noisy; 5-minute or 15-minute windows are smoother. For alerting, require minimum sample volume and sustained duration to prevent alerts when traffic is near zero.

## 11. Reading Throughput, Latency, and Backlog Together

A drop in throughput does not automatically mean the server is "less busy." Downstream slowdowns can trigger backpressure that throttles incoming requests.

| Observation | Hypotheses to Verify |
| --- | --- |
| Requests/s up, p95/p99 steady | Headroom remains or per-request work is smaller |
| Requests/s up, p99 surges | Queues, CPU, GC, DB, TLS, or outbound nearing saturation |
| Requests/s down, inbound bytes/s still high | Larger payloads, protocol/control traffic, decode failures, or drops |
| Inbound messages/s high, outbound responses/s low | Pending work, timeouts, full queues, or asymmetric protocol |
| Bytes write attempted up, write success low | Unwritable channels, slow peers, write failures, or buffering |
| p99 high while CPU is low | Blocking I/O, DB pool exhaustion, timers, flow control, or network |
| EventLoop task lag high, many Channels slow | Blocking handlers, task queue buildup, or GC pressure |
| Wire bytes up while app messages flat | TLS handshakes, incomplete frames, malformed traffic, or mismatched boundaries |
| Server response latency low while client RTT high | Network path, client queues, client decoder, or differing metric stop points |

Pipeline-oriented breakdown:

```mermaid
flowchart LR
    A[Ingress bytes/s] --> B[Decoded messages/s]
    B --> C[Accepted in-flight]
    C --> D[Business completions/s]
    D --> E[Outbound responses/s]
    E --> F[Wire bytes/s]
    G[Queue wait / EventLoop lag / DB timeout] -. investigate .-> C
    H[Channel writability / TCP RTT] -. investigate .-> F
```

Measure **queue entry**, **execution start**, **processing completion**, and **response write** if you need to pinpoint latency causes. A single end-to-end measurement cannot isolate where the bottleneck sits.

### 11.1. Cross-Checking with Little's Law

In steady state:

\[
L = \lambda W
\]

Where `L` is average in-flight requests, `λ` is throughput, and `W` is average time a request spends in the system.

For example, 500 requests/s at 0.2 s average duration yields roughly 100 in-flight requests. If thousands of requests remain pending continuously in practice, timed-out requests may not be getting cleaned up, a large backlog has accumulated, or metric definitions are inconsistent.

Little's Law does not authorize unbounded queues; it applies only within a consistent boundary and a sufficiently stable observation interval.

## 12. Relationship to Netty Backpressure

`WriteBufferWaterMark` and `Channel.isWritable()` tell the application whether outbound buffers are under pressure. To interpret them alongside throughput and latency, track:

- Count of unwritable Channels and duration spent unwritable.
- Outbound pending bytes, application queue depth, and oldest-message age.
- Byte rate of `write attempted` versus `write success`.
- In-flight request count and queue wait time before the business executor picks up work.
- How often `AUTO_READ` is toggled off/on due to inbound overload.
- EventLoop lag to catch long-running tasks.

**Watermarks are signals, not hard caps.** If handlers keep calling `writeAndFlush()` unboundedly while `isWritable=false`, memory pressure continues to climb. Application queues must enforce byte/count caps, and metrics must demonstrate that queues **do not grow without bound under sustained load**.

When throughput drops after backpressure engages, that may be the **expected protective behavior** rather than a bug. Evaluate it alongside wait times, error rates, latency SLOs, and recovery speed once downstream catches up.

### 12.1. Managing `ByteBuf` During Measurement

Handlers measuring `ByteBuf` must:

1. Never call `release()` on messages merely passing through.
2. Never retain message references in an unbounded collection for "later analysis."
3. Inspect only `readableBytes()` without altering `readerIndex`/`writerIndex`.
4. If duplicating or calling `retain()` for processing outside the callback, enforce quotas and release exactly once.
5. Isolate telemetry failures so instrumentation errors never leak buffers or corrupt application data.

Off-heap direct memory must also be monitored alongside message throughput; large numbers of pending `ByteBuf` instances can drive up RSS even when Java heap stays flat.

## 13. Avoiding Double-Counting and Miscounting

A message traverses multiple handlers. If every handler increments `requests_total`, one request gets counted multiple times. Define **one canonical measurement point** for each metric.

For example:

- `received_frames_total`: incremented after the frame decoder, optionally including control frames per protocol.
- `requests_accepted_total`: incremented after successful validation/admission.
- `requests_completed_total`: incremented when business processing completes per contract.
- `responses_write_success_total`: incremented when the write future succeeds.
- `client_responses_observed_total`: incremented when the client decodes a correlated response.

These Counters measure **distinct stages**; do not mechanically compare arithmetic differences across them when streaming, fire-and-forget requests, or multi-part responses exist.

### 13.1. Protocol-Specific Considerations

| Protocol / Scenario | What to Watch |
| --- | --- |
| TCP stream | No message boundaries at TCP layer; requires a frame decoder |
| UDP | Track datagram sizes and drops; send success does not guarantee delivery |
| WebSocket | Text/Binary frames, continuations, Ping/Pong, and Close must be defined separately |
| HTTP/1.1 | Requests/responses may use chunked bodies; distinguish head, content, and full message |
| HTTP/2 | Multiplexed streams on one Channel; measure per stream/request, not per `channelRead` |
| TLS | Wire bytes include handshake and record overhead; plaintext bytes differ |
| Compression | Compressed wire bytes can be smaller than payload bytes |
| Reconnect / retry | An attempt differs from a logical operation; separate request attempts from idempotent operations |
| Batch processing | One batch contains multiple business events; choose "message" or "event" as the unit |

## 14. Testing with EmbeddedChannel

`EmbeddedChannel` is effective for verifying that metrics handlers count accurately, do not mutate buffers, and do not break the pipeline. Do not test merely that a Counter increments; verify **why and by how much** in each case.

### 14.1. Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Inbound 3 `ByteBuf`s of 10, 20, 30 bytes | `wire_bytes_read_total` increases by 60 bytes |
| One TCP frame split across multiple `ByteBuf`s | App request count increments only after decoder emits a full frame |
| One `ByteBuf` containing two request lines | App request count increments by 2; wire read counts actual received bytes |
| One request and one response with matching ID | Exactly one latency observation recorded |
| Two requests completing out of order | Correlation IDs record accurate latency per request |
| Response with no pending ID | Unmatched counter increments; other requests' timings untouched |
| Request exceeds 5 seconds | Measurement timeout increments; pending timing entry cleaned up |
| Channel closes with multiple pending requests | Timers cancelled, pending cleared, aborted counter increments |
| Outbound write promise fails | Failure counter increments; not counted as write success |
| TLS handshake occurs | Wire byte metric may include handshake if handler precedes TLS |
| Channel not writable | Attempted bytes may grow if app keeps writing, exposing missing backpressure |
| Shared stateful handler across Channels | Test catches scoping bug; handler must be per-Channel |
| Disconnect/reconnect reusing request IDs | Timing metrics do not cross-correlate sessions |
| Inbound `ByteBuf` release | Metrics handler neither double-releases nor leaks |

To test timers with `EmbeddedChannel`, use deterministic pending/scheduled task execution APIs on the test channel. Latency assertions using wall/nano time should only verify bounds/monotonicity rather than exact nanosecond equality; inject a fake clock/ticker to unit-test duration math directly.

### 14.2. Simple Unit Test Example for Byte Counts

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

final class TestMetricsRecorder implements MetricsRecorder {
    private final ConcurrentHashMap<String, LongAdder> counters =
        new ConcurrentHashMap<>();

    @Override
    public void add(String name, long delta) {
        counters.computeIfAbsent(name, ignored -> new LongAdder())
            .add(delta);
    }

    @Override
    public void observeSeconds(String name, double seconds) {
        // Only byte counters are checked in this unit test.
    }

    long total(String name) {
        LongAdder adder = counters.get(name);
        return adder == null ? 0 : adder.sum();
    }
}

void testReadBytes() {
    TestMetricsRecorder stats = new TestMetricsRecorder();

    EmbeddedChannel channel =
        new EmbeddedChannel(new WireByteMetricsHandler(stats));

    try {
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[10]));
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[20]));

        if (stats.total("netty_wire_bytes_read_total") != 30) {
            throw new AssertionError("Expected 30 inbound bytes");
        }
    } finally {
        // ByteBufs continue down the pipeline; test releases them.
        channel.finishAndReleaseAll();
    }
}
```

Put tests into a full JUnit test class for automated runs. The example focuses on counting and ownership principles; actual metrics also depend on handler ordering relative to TLS and encoders.

### 14.3. Integration and Load Testing with Real Sockets

- Measure plaintext TCP and TLS with identical payloads; verify wire bytes differ due to TLS overhead.
- Test large messages, tiny messages, and fragmentation.
- Slow down a client reader to observe `isWritable`, outbound bytes, and p99 response latency.
- Stall the business executor to compare queue wait against EventLoop task lag.
- Generate short bursts followed by sustained load; verify both histograms and throughput reflect them.
- Restart the server and verify Counter resets do not produce false spikes in rate queries.
- Simulate network errors, reconnects, and late responses; verify correlation never mixes into new requests.
- Confirm instrumentation does not become a bottleneck at higher connection counts.
- Compare metrics with the traffic generator and appropriate network captures (accounting for TLS, kernel retransmissions, and the measured segment).

## 15. Building Dashboards and Alerts

A minimal Netty dashboard should display together:

1. **Ingress messages/s and bytes/s:** incoming request/message rates and near-transport byte rates.
2. **Egress responses/s and bytes/s:** initiated response writes and completed outbound bytes.
3. **p50/p95/p99 response latency:** distinguishing server milestones from client RTT.
4. **Pending/in-flight requests:** queued work load.
5. **Active, new, closed, unwritable Channels:** connection utilization and pressure.
6. **EventLoop lag and worker queue wait:** execution bottlenecks.
7. **Timeouts, write failures, decoder failures, TLS failures:** error categories.
8. **Heap/direct memory/RSS, GC, CPU:** supporting resource metrics.

Example SLO definition:

> Over a 30-minute window, at least 99% of requests must reach **successful business completion** within at most 200 ms from server request admission.

This illustrative target **differs** from latency ending at the write promise and **differs** from write success. To enforce such a business SLO, measure from exact **accepted** time to exact **business success** time, with a separate Counter for business failures.

Alerts should combine conditions:

- High p99 **and** sufficient request volume.
- Throughput drops **while** pending queues/timeouts rise.
- Unwritable channels stay elevated while outbound pending bytes fail to drain.
- EventLoop task lag continuously exceeds threshold.
- Decoder, TLS, or write error rates jump sharply above baseline.

Do not alert merely because bytes/s drops when incoming traffic itself has dropped.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Counting each `channelRead()` as a business message | Wrong under TCP fragmentation or coalescing | Count after the decoder |
| Reusing one Counter for encrypted and plaintext bytes | Inconsistent dashboards | Name metrics by pipeline boundary |
| Treating `writeAndFlush()` success as peer ACK | Misinterpreting delivery guarantees | Use application-layer ACKs/results |
| Using `System.currentTimeMillis()` for short intervals | Wall clock can jump or adjust | Use `System.nanoTime()` for same-process durations |
| Reporting only mean latency | Hides tail latency | Use p95/p99 histograms and distributions |
| Adding `requestId`, `channelId` labels | Cardinality explosion, telemetry overload | Aggregate metrics; use selective traces/logs for details |
| Logging payloads inside metrics handlers | Sensitive data exposure and I/O overhead | Log only controlled metadata |
| Pushing HTTP metrics inside `channelRead()` | Blocks the EventLoop | Use nonblocking recorders and independent scraping/export |
| Counting attempted outbound bytes as delivered bytes | Optimistic statistics | Separate attempted, write completion, and app ACK |
| Failing to cancel timers on finished requests | State retention / memory leak | Cancel timers and clear on Channel close |
| Sharing one mutable `BusinessMetricsHandler` across Channels | Cross-client correlation corruption | Create a separate handler instance per Channel |
| Skipping hard pending caps just because metrics exist | Unbounded OOM or latency | Enforce per-channel/global quotas and backpressure |
| Comparing p99 directly across different workloads or buckets | Wrong conclusions | Standardize scope, labels, and buckets |
| Ignoring errors, cancellations, and timeouts | Only observes "lucky" completed requests | Measure all outcomes and open pending counts |

## 17. Rollout Checklist for a Netty Service

1. **Define "message" and "response":** frame, request, logical event, or stream; document exact semantics.
2. **Diagram the pipeline:** mark encrypted/plaintext byte, decoded message, and encoded response measurement points.
3. **Select Counter/Histogram/Gauge:** include units in names and separate attempted/success/failure.
4. **Track timers by correlation ID:** store timestamps on the EventLoop or request context; handle timeouts and Channel-close cleanup.
5. **Keep overhead low:** thread-safe, nonblocking recorder; never retain payloads or create unbounded labels.
6. **Add diagnostic metrics:** EventLoop lag, worker queues, inbound/outbound pressure, and memory.
7. **Test with `EmbeddedChannel`:** byte counts, fragmentation, message counts, write promises, timeouts, closes, and `ByteBuf` lifecycle.
8. **Test with real sockets/TLS:** compare wire vs. application bytes, simulate slow peers and bursts.
9. **Build dashboards/SLOs with clear semantics:** choose exact latency milestones and accepted/success boundaries.
10. **Observe and tune:** evaluate traffic, tail latency, and error rates together to adjust capacity or backpressure.

## 18. Self-Check Questions

1. Does a single `channelRead()` receiving 100 bytes necessarily represent one request? Why or why not?
2. How can byte metrics placed after `SslHandler` differ from byte metrics placed before TLS?
3. What is the difference between message throughput and byte throughput when payload sizes vary?
4. Why is it important to separate `write_attempted`, `write_success`, and business ACK?
5. How does measuring response latency from decoded request to write future completion differ from client-side RTT?
6. Why use `System.nanoTime()` instead of `System.currentTimeMillis()` for duration measurement?
7. If a request times out and its response arrives late, how should timers and metrics be handled?
8. Why does a handler tracking responses by request ID need a separate instance per Channel or session key?
9. Which labels must be excluded from Counters or Histograms when serving hundreds of thousands of Channels?
10. At the same requests/sec rate, why can TLS bytes/sec differ from plaintext bytes/sec?
11. When p99 latency rises alongside outbound unwritable channels, which additional metrics should you inspect?
12. Why is testing with both `EmbeddedChannel` and real sockets necessary?
13. If metrics report low server response latency yet clients observe high RTT, list three hypotheses.
14. In a WebSocket service that fragments messages, where should logical messages be counted?

## 19. References

- **Netty 4.1 API:** `ChannelPipeline`, `ChannelDuplexHandler`, `ChannelHandlerContext`, `ChannelPromise`, `ChannelFuture`, `ByteBuf`.
- **Netty 4.1 API:** `SslHandler`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `EmbeddedChannel`, `WriteBufferWaterMark`.
- **Micrometer / OpenTelemetry Metrics / Prometheus:** Counter, Gauge, Histogram concepts, aggregation, units, label cardinality, and telemetry overhead.
- **PromQL:** `rate(...)`, `histogram_quantile(...)`, aggregating Histograms by the `le` label.
- **Java SE:** `System.nanoTime()` and monotonic-clock timing principles.
- **Queueing Theory:** Little's Law, throughput, in-flight count, and latency in asynchronous systems.

> **Key takeaway:** A metric is only useful when its **measurement boundary is clearly defined**. In Netty, transport bytes, decoded messages, and request–response duration are three distinct views; measure at the right pipeline points, protect the EventLoop, and read throughput together with latency and backlog to understand true system state.
