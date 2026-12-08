# ReadTimeoutHandler, WriteTimeoutHandler, and Deadline Scope

## 1. Why Does a Netty System Need Multiple Types of Timeouts?

A client opens a TCP connection to a Netty server, sends a request, and waits for the result. Failures can occur at very different moments: TCP has not connected yet, TLS has not finished handshaking, the remote peer stops sending data, the request gets stuck in a business queue, or response data has not been written out of the pipeline. Using a single "10-second timeout" for every situation will easily close valid connections prematurely and fail to detect requests that have waited too long.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous clients/servers based on `EventLoop`, `Channel`, and pipeline handlers. Netty provides `ReadTimeoutHandler`, `WriteTimeoutHandler`, and `IdleStateHandler` to track certain channel-level timings. The application must still design **end-to-end deadlines** per request, load limits, and connection recovery when needed.

Consider an example of a client calling an API over an established TCP connection:

1. The client sends `GET /orders/42`; the server receives the complete request in 20 ms.
2. A server worker waits in a queue for 800 ms and then queries the database for 3 seconds.
3. The server writes the response successfully to the channel in 5 ms, yet the client had set a 2-second deadline.
4. A "write succeeded" result on the server **does not mean** the request completed on time on the client side.

To understand and solve this properly, we must distinguish **when the clock starts**, **which events reset the clock**, **the protected scope**, **the action on expiration**, and **the remaining time budget**.

### Learning Objectives

After this lesson, learners can:

- Explain the trigger conditions of `ReadTimeoutHandler` and `WriteTimeoutHandler`, and the difference between write timeout and writer-idle.
- Place timeouts at appropriate positions in TCP/HTTP/TLS pipelines without confusing connection time with request processing time.
- Design end-to-end deadlines and propagate the remaining time budget across queues, workers, downstream calls, and retries.
- Handle exceptions, close connections, release `ByteBuf`/promises, and avoid blocking the `EventLoop`.
- Test scenarios with no incoming data, stalled writes, slow clients, multiplexing, and connection recovery.

## 2. Comparison Table of Deadline Types

| Mechanism | Monitored Scope | When Started / Reset? | On Expiration | What It Does Not Guarantee |
| --- | --- | --- | --- | --- |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | A single TCP setup attempt on the client | When `Bootstrap.connect(...)` starts the connection attempt | Connection fails; connect future reports error | Does not bound TLS, reading data, or request processing time |
| `SslHandler` handshake timeout | A single TLS handshake session | When the handshake starts | Handshake fails; channel is usually closed | Does not measure application processing time after handshake |
| `ReadTimeoutHandler` | **Channel-level**: no inbound read event passing through the handler for an interval | Measures silent read intervals from when the handler becomes active and from the latest read activity | Emits `ReadTimeoutException` and closes the channel by default | Does not bound request processing time while the channel still receives data |
| `WriteTimeoutHandler` | **Per individual write operation** pending completion | Starts when a `write(...)` passes through the handler; tracks the corresponding `ChannelPromise` | Emits `WriteTimeoutException` and closes the channel by default | Does not measure silence when **there are no writes**; does not prove peer received data |
| `IdleStateHandler` | No inbound, outbound, or both depending on config | Idle counters reset on read/write events observed by the handler | Emits `IdleStateEvent` for the application to decide | Does not close the channel by default; not a per-request deadline |
| Application deadline | A single request, business operation, or workflow | Starts when accepting responsibility for processing; measured from a fixed cutoff | Application returns timeout, cancels/rejects, releases resources | Does not replace disconnect detection or queue limits |

**Two critical points:** `ReadTimeoutHandler` measures **intervals without incoming data at its position in the pipeline**, whereas `WriteTimeoutHandler` measures **the time a single write remains incomplete**. Neither handler automatically sets a deadline for the entire "receive request → wait in queue → process → receive response" cycle.

### 2.1. Timeline Illustration

```text
T0       T1              T2                  T3              T4
|--------|---------------|-------------------|---------------|
connect  request         enters worker       result ready    send response
         complete        [business / DB]                     [write]
         [queue wait]
         <---------------- request deadline ----------------->

ReadTimeoutHandler: measures inbound-event silence on the Channel.
WriteTimeoutHandler: measures each pending write promise from T4 onward.
Request deadline: measured from T1 (or when gateway receives request) to completion;
                  NOT reset merely because more bytes arrived, a retry ran, or a write occurred.
```

For protocols allowing multiple requests to share one channel, T1/T2/T3/T4 occur **concurrently for multiple requests**. A single Channel-wide read-idle counter must not be used to infer per-request deadlines.

## 3. ReadTimeoutHandler: No Read Activity for an Interval

`ReadTimeoutHandler` belongs to `io.netty.handler.timeout` and inherits reader-idle tracking behavior from `IdleStateHandler`. When no inbound read event passes through the handler within the configured interval, it fires `ReadTimeoutException` through the pipeline and, by default, **closes the Channel**. Its semantics are **inbound inactivity**, not "the whole request read too slowly".

Setting `ReadTimeoutHandler(15, TimeUnit.SECONDS)` means that when the channel has no read activity recognized by the handler for 15 seconds, the channel is considered read-timed-out. The timer runs on Netty's scheduler; firing times can be slightly delayed due to scheduling and `EventLoop` load, rather than offering hard real-time guarantees.

### 3.1. Pipeline Placement Determines What Counts as "Read"

The Netty pipeline processes inbound events from head to tail. Because a handler only sees events **reaching it**, its placement matters:

```text
TCP inbound ByteBuf
       |
       v
[LineBasedFrameDecoder] -- forwards only complete frames
       |
       v
[ReadTimeoutHandler]   -- counts read activity of complete frames
       |
       v
[StringDecoder] -> [BusinessHandler]
```

If `ReadTimeoutHandler` is placed **before** the frame decoder, steady byte fragments can keep the connection "active" even though the client has not sent a complete frame. Placing it **after** the frame decoder measures intervals between complete frames passing through, curbing trickle-send patterns that never finish a frame. Even so, you still need limits on frame size, header/body assembly time, and minimum protocol read rate; one handler cannot replace a complete slow-client defense.

With `SslHandler`, TLS handshake events and application data also have different scopes. For instance, a read timeout placed after the application decoder might fire while TLS is active if no valid application request has arrived yet. Bound **TLS handshake duration** using `SslHandler`'s own configuration, and only measure application silence at the appropriate stage.

### 3.2. Commonly Misunderstood Scenarios

- **Unidirectional push applications:** the server regularly writes events to the client while the client never sends requests. A read timeout can still close a valid connection; use protocol ping/pong, heartbeats, or an idle policy accounting for data direction.
- **Request received, worker runs for 30 seconds:** if no more inbound events arrive, a 10-second read timeout can close the connection while the worker is still computing. Business deadlines and request state must coordinate this behavior.
- **HTTP keep-alive:** idle time between two uses of a connection does not mean a request is hung. Idle connection retention policy must be separated from active request serving deadlines.
- **HTTP/2/WebSocket:** a frame/ping on the channel can reset read-idle state even while another stream/request has timed out; per-stream/per-request timeouts are needed.
- **TCP link loss:** when there is no data, read timeout/heartbeat detects silence per policy; it does not immediately prove the other side is dead.

### 3.3. When Should You Use IdleStateHandler Instead?

`ReadTimeoutHandler` fits a simple policy: "after N seconds without needed data, close the channel." If multiple steps are required—such as **sending a ping after 20 seconds of reader-idle, waiting another 5 seconds for pong, and only then closing**—`IdleStateHandler` paired with a heartbeat-tracking handler is usually clearer. `IdleStateHandler` emits `IdleStateEvent`, while the application handles writing pings, tracking missed counts, and closing the channel if needed.

Do not send pings indefinitely without receiving pongs: heartbeats also consume write buffers and bandwidth. Limit the number of in-flight heartbeats and total wait time for a response.

## 4. WriteTimeoutHandler: A Single Write Not Completing on Time

`WriteTimeoutHandler` is an outbound handler; for each `write(...)` passing through it, Netty tracks the corresponding `ChannelPromise`. If the write has not completed after the configured interval, it emits `WriteTimeoutException` and closes the `Channel` by default. Once the promise completes, that write's timer is cancelled.

For example: the server calls `ctx.writeAndFlush(response)` but the outbound socket is slow and pending writes do not drain. `WriteTimeoutHandler(3, TimeUnit.SECONDS)` can detect a write stalled for over 3 seconds.

**A successful write in Netty does not mean the remote application has read or processed the response.** Completion of `ChannelFuture`/`ChannelPromise` is a guarantee at the pipeline/transport write layer; TCP/TLS, OS buffers, and the peer have further steps. Knowing whether the other side finished processing requires an appropriate application acknowledgement.

### 4.1. Distinguishing Writer Idle from Write Timeout

| Situation | `WriteTimeoutHandler` | `IdleStateHandler` with writer idle |
| --- | --- | --- |
| 30 seconds without calling write | No pending write to time out | Can emit `WRITER_IDLE` |
| A write pending for over 5 seconds | Can emit `WriteTimeoutException` if limit is 5 seconds | Only evaluates write/idle activity; does not replace promise deadline |
| Calling write very frequently while client reads slowly | Tracks the pending promises | Write events may continue refreshing the writer idle timestamp |
| Need to proactively send periodic heartbeats | Not its responsibility | Suitable when combined with application logic |

### 4.2. Relationship with Write Buffer and Backpressure

`Channel.isWritable()` reflects sending pressure based on the write buffer watermark and other writability limits. When outbound queues grow too large, Netty may transition the state to non-writable. `WriteTimeoutHandler` **does not replace** these measures:

1. Stop generating/forwarding more responses when `isWritable() == false`; resume on `channelWritabilityChanged` if the source still has demand.
2. Bound in-flight requests/responses, response size, write backlog, and how long a slow-reading client is tolerated.
3. Use `ChannelFutureListener` to handle per-write success/failure; manage `ByteBuf` via reference counting when transferring ownership.
4. Set the write timeout appropriately for payload size, bandwidth, and real traffic; too small a timeout wrongly disconnects valid slow-link clients.

Do not "fix" a slow client by continuing to call `writeAndFlush` unboundedly. As the write buffer grows unchecked, out-of-memory can occur before any timeout helps.

## 5. Java/Netty 4.x Example: Line-Based Response Server

The example below uses text-based TCP: each request ends with a newline, and responses are `PONG` or `OK`. The pipeline places `ReadTimeoutHandler` **after the frame decoder** so a complete line counts as read activity. `WriteTimeoutHandler` sits on the outbound path to monitor response write promises. Both handlers close the connection on timeout by default.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutException;
import io.netty.handler.timeout.ReadTimeoutHandler;
import io.netty.handler.timeout.WriteTimeoutException;
import io.netty.handler.timeout.WriteTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TimeoutLineServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        p.addLast("frame", new LineBasedFrameDecoder(4096));
                        p.addLast("readTimeout",
                            new ReadTimeoutHandler(20, TimeUnit.SECONDS));
                        p.addLast("decoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("writeTimeout",
                            new WriteTimeoutHandler(4, TimeUnit.SECONDS));
                        p.addLast("business", new CommandHandler());
                    }
                })
                .bind(8080).sync().channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            io.shutdownGracefully().sync();
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Very lightweight example; heavy work must move to a bounded executor.
            String reply = "PING".equalsIgnoreCase(line.trim())
                ? "PONG\n" : "OK\n";

            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            if (cause instanceof ReadTimeoutException) {
                System.err.println("No complete inbound line before read timeout");
            } else if (cause instanceof WriteTimeoutException) {
                System.err.println("A pending write exceeded write timeout");
            } else {
                System.err.println("Channel error: " + cause);
            }
            // Read/WriteTimeoutHandler already has a default close policy;
            // closing again here is idempotent in this example.
            ctx.close();
        }
    }
}
```

Key points to understand clearly:

- The read flow goes `frame → readTimeout → decoder → business`. At this placement, arriving bytes that do not yet form a complete line **do not** reset `readTimeout`'s clock.
- The outbound flow goes from `business` back through `writeTimeout → encoder → head`. The write timer applies to the promise of the written response.
- `channelRead0` performs only trivial work—no `Thread.sleep`, no synchronous DB/HTTP calls, no `sync()/await()` on the `EventLoop`.
- `SimpleChannelInboundHandler<String>` does not retain `ByteBuf`; the `ByteBuf` instances received by the decoder have their own lifecycle. If passing a `ByteBuf` to an async executor, transfer ownership properly with `retain()`/copy and `release()` on all completion/cancellation paths.
- The example omits TLS, authentication, per-request deadlines, quotas, and reconnects; those are additional responsibilities in real systems.

**Expected manual test behavior:** a client that connects without sending a complete line will be closed after about 20 seconds from the last read observed by `ReadTimeoutHandler`. A client continuously sending `PING\n` will receive `PONG\n`; normal response writes do not themselves reset the read timeout clock.

### 5.1. Choosing Placement by Protocol

- **HTTP/1.1:** if measuring gaps between parts of a request, understand the events emitted by `HttpServerCodec`/`HttpObjectAggregator`. Placing after the aggregator sees only `FullHttpRequest`, which can enforce receiving the complete request before expiration; separate header/body limits are still necessary.
- **HTTP/2:** each connection carries multiple streams. A channel read timeout cannot distinguish stream A stalled for 20 seconds from active stream B; deadlines must reside at the request/stream level. Mind HTTP/2 flow control when handling write timeouts.
- **WebSocket:** connections can stay open long without business messages. Use ping/pong and idle policies tailored to application behavior; separate heartbeats from per-command WebSocket deadlines.
- **TLS:** place `SslHandler` in the pipeline in the proper order; handshake timeout belongs to `SslHandler`. Avoid letting an application-layer read timeout close the channel during a handshake phase allowed to take longer than that policy.

## 6. Deadline Scope: Connection, Request, and Individual Operation

A **timeout** is typically phrased as "if operation X takes longer than N seconds, fail." A **deadline** is a fixed cutoff point for the entire piece of work. Each sub-step must use the **remaining time**, never restarting a fresh N-second clock at every step.

Consider a total request budget of 2,000 ms:

```text
Request accepted ────────────────────────────────────────────────── Deadline
      0 ms            250 ms       750 ms        1,600 ms         2,000 ms
       |--- queue ------|--- service ---|------ downstream ------|--- write ---|
       |<---------------------- total <= 2,000 ms ----------------------------->|
```

Suppose the queue already waited 600 ms; the handler cannot grant **another** 2,000 ms to the DB and 2,000 ms to writing the response while still honoring a 2,000 ms deadline. The downstream limit must be `min(configuredDownstreamTimeout, remainingBudget)`. If `remainingBudget <= 0`, stop before doing expensive work.

### 6.1. Computing Deadlines with a Monotonic Clock

Within a single JVM process, use `System.nanoTime()` to measure durations, because this clock is designed for elapsed-time measurement and is unaffected by system time adjustments like a wall-clock. The following code is a simple budget object:

```java
import java.util.concurrent.TimeUnit;

final class RequestDeadline {
    private final long deadlineNanos;

    private RequestDeadline(long timeoutNanos) {
        this.deadlineNanos = System.nanoTime() + timeoutNanos;
    }

    static RequestDeadline after(long timeout, TimeUnit unit) {
        if (timeout <= 0) {
            throw new IllegalArgumentException("timeout must be > 0");
        }
        return new RequestDeadline(unit.toNanos(timeout));
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }

    long capTo(long localLimit, TimeUnit unit) {
        return Math.min(unit.toNanos(localLimit), remainingNanos());
    }
}
```

This pattern suits practical timeout durations nowhere near `long` limits (e.g., milliseconds/seconds, not centuries). Do not send machine A's `System.nanoTime()` value to machine B: different processes/machines have different origins. When propagating deadlines over the network, transmit **remaining duration** (after subtracting gateway time), or a wall-clock deadline paired with clock-skew and network-delay handling policies.

### 6.2. Lifecycle of an Asynchronous Request

Each request needs a single completion state so races between success, timeout, cancellation, and channel close resolve exactly once:

```text
onRequest(req):
    validate(req)
    deadline = nowMonotonic() + requestBudget
    if noCapacityOrDeadlineExpired:
        reject(req); return

    acquire bounded permit
    schedule deadline callback on EventLoop
    dispatch async work with remaining budget (no blocking EventLoop)

    onSuccess(result):
        if completeExactlyOnce():
            cancel deadline callback
            if channel/stream still valid and remaining budget > 0:
                write response; handle ChannelFuture
            else:
                discard late result
            release permits/resources

    onTimeout / onCancellation / onChannelClose:
        if completeExactlyOnce():
            prevent stale response
            cancel/abort work if supported
            release permits/resources
            return protocol error only if safe and channel still writable
```

In Java, `AtomicBoolean.compareAndSet(false, true)` or a request state coordinated strictly on the `EventLoop` ensures two callbacks never both send responses or release permits twice. A timeout callback running on the EventLoop must be very brief; downstream cancellation may be asynchronous and may not stop running work immediately. When using `ScheduledFuture`, cancel the scheduled timer upon request completion; remove the request from tracking maps to avoid retaining memory until the deadline.

**Distinguish three completion milestones:** (1) business logic produces a result, (2) pipeline completes the write promise, (3) peer acknowledges processing. Depending on the protocol and SLO, the deadline may end at one of these three points; define it clearly in contracts and metrics.

## 7. Interaction with Connection Recovery and Retries

Read/write timeouts often trigger channel closure, but **they do not automatically create a new connection**. The client must observe connect results, `exceptionCaught`, and `closeFuture()`, then choose retry/reconnect per application policy.

A safe client workflow may look like:

1. Start an **overall deadline** for the request before the first connect attempt.
2. Each connect attempt has its own `CONNECT_TIMEOUT_MILLIS`; TLS has its own handshake timeout; total time across all steps is capped by the remaining budget.
3. If the connection fails, decide whether to retry based on error category and operation idempotency. For commands the server may have executed while the response was lost, do not resend blindly: use `request-id` and server-side idempotency/deduplication.
4. Reconnect using exponential backoff with jitter and a retry limit; use a non-blocking scheduler, never `Thread.sleep` on the `EventLoop`.
5. Obtaining a new channel does not **reset** the old request's overall deadline. If 80 ms remain, retry only if enough time exists to be genuinely useful.
6. Cancel timeouts/watchdogs bound to the old channel and exclude late callbacks from new requests using request-id/generation id; avoid double-completion and writing to the wrong channel.

Specific configuration examples for client and TLS:

```java
// Configured when the client Bootstrap is created:
bootstrap.option(io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000);

// When adding TLS to the pipeline:
io.netty.handler.ssl.SslHandler ssl =
    sslContext.newHandler(channel.alloc());
ssl.setHandshakeTimeout(2, java.util.concurrent.TimeUnit.SECONDS);
channel.pipeline().addFirst("ssl", ssl);

// The limits above are local to each stage.
// Request deadlines must be managed separately and bound remaining time.
```

The configuration snippet assumes `bootstrap`, `sslContext`, and `channel` already exist and is not a standalone program. If the application mandates a 1.5-second deadline, a 2-second handshake timeout must not stretch the request beyond 1.5 seconds; track remaining budget and cancel/close when the overall deadline expires.

### 7.1. Special Cases

| Scenario | What to Do |
| --- | --- |
| HTTP client waiting for response headers | Use a per-request or per-header deadline; inbound traffic from other requests must not extend that deadline |
| Long polling / streaming intentionally waiting long | Allow application read inactivity per protocol; still apply appropriate deadlines/heartbeats |
| Multiple HTTP/2 streams sharing one channel | Track deadlines per stream; only close the entire connection on connection-level errors |
| Systems using TLS | Separate handshake, application read, write promise, and TLS close deadlines; handle `SslHandshakeTimeoutException` |
| Server waiting for business ACK | Add a separate deadline for the ACK; write promise success does not replace ACK |
| Client stops reading | Combine `WriteTimeoutHandler` with write buffer watermarks, pending work limits, and slow-consumer policy |
| Peer sends byte-by-byte to hold connection open | Limit frame/header size, minimum rate, and completion time; do not measure only raw byte chunks |
| Server loses CPU due to blocked EventLoop | Move heavy work to a bounded executor; timeout scheduling can also lag when EventLoop is blocked |

## 8. Handling Timeouts Properly with Backpressure and Resources

When a timeout occurs, calling `ctx.close()` alone is insufficient for systems with running workers, `ByteBuf`, queues, and downstream calls. Those objects can outlive the channel and keep consuming resources.

- **Release capacity:** an accepted request must return its permit or decrement `inFlight` exactly once, including on timeout, cancellation, channel close, or write failure.
- **Release data:** when moving `ByteBuf` to an async task, consider `retain()`/copy; every termination path must `release()` per ownership. Netty auto-releases buffers in certain handlers; do not double-release.
- **Do not cancel tasks mistakenly:** cancel a request only if the protocol and business logic permit. Once the server has accepted a durable commitment, a client timeout does not mean the transaction never finished.
- **Do not write late responses:** once a request has timed out or the channel is closed, late completion callbacks must be discarded; never return an old request's success onto a newly reused channel.
- **Do not stall the EventLoop:** timeout callbacks, exception handlers, and reconnect logic must all be non-blocking; avoid waiting on `Future.sync()` or doing synchronous I/O on the EventLoop.
- **Do not spam logs/exceptions:** expected timeouts under high load should emit metrics tagged by timeout type, channel state, stage, and count instead of logging full stack traces every time.

Tie deadlines to admission control: if a request has only 50 ms remaining while the average queue wait is 300 ms, reject or fail-fast immediately. Enqueuing it anyway increases load and leads to cascading late timeouts.

## 9. Measurement and Testing

To evaluate timeout policies, track at least the following metrics:

| Metric Group | Meaning |
| --- | --- |
| `connect_timeout_total`, `tls_handshake_timeout_total` | Failures during connect/handshake stages |
| `read_timeout_total`, `write_timeout_total` | Classification of inbound silence vs. pending writes |
| `request_deadline_exceeded_total`, `request_cancelled_total` | Requests exceeding total budget or cancelled |
| `request_elapsed_ms` (p50/p95/p99), `remaining_budget_ms` | Actual duration and remaining budget across stages |
| `queue_wait_ms`, `downstream_wait_ms`, `write_pending_ms` | Where most of the deadline is spent |
| `inflight`, `writable_channels`, `write_buffer_bytes` | Internal load and outbound pressure |
| `late_result_discarded_total`, `retry_attempts_total` | Late callbacks and recovery activity |

Use labels like `operation`/`stage`/`timeout_reason` at controlled cardinality; avoid using request-id as a metric label.

### 9.1. Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Channel receives no inbound event longer than read timeout | A `ReadTimeoutException` is observed; channel closes per policy |
| Client sends bytes without completing a frame | Read timeout **after frame decoder** still fires; frame size is bounded |
| Client sends requests steadily | Read timeout does not fire as long as valid inbound events keep reaching the handler |
| A write stalls past the limit | `WriteTimeoutException` occurs; promise is not interpreted as remote ACK |
| 30 seconds with no `write` calls at all | `WriteTimeoutHandler` does not replace writer-idle; test `IdleStateHandler` separately |
| Business logic runs long while channel reads from another stream | Per-request deadline expires properly without waiting for channel-wide read-idle |
| Worker finishes after deadline | Late callback sends no response; permits and buffers are released |
| Timeout races with success or channel close | Single final outcome, single release; no double write/double free |
| Client reconnects after read/write timeout | Uses backoff + jitter; old request's overall deadline is not reset |
| Downstream slow while event loop stays idle | `inFlight`/request deadline catches expiration; read/write timeouts are not misused instead |

Use `EmbeddedChannel` to test pipelines, inbound/outbound events, exceptions, and lifecycles; use schedulers/fake clocks or scheduled-task execution hooks supported by your Netty version to verify timing paths deterministically. For write timeouts tied to socket state, add **integration tests over real connections**, creating a slow-reading client and large enough payloads to actually produce pending writes. Do not claim write timeouts are tested just because `writeAndFlush` was called once.

During load tests, monitor p99 latency, requests completed within deadline, unexpected channel closures, direct memory, and write backlogs. Increase traffic, inject downstream lag, and pause client reads to verify both deadlines and backpressure protect the service.

## 10. Common Mistakes and Fixes

1. **Calling `ReadTimeoutHandler(5)` a "5-second request timeout."** It is a channel-level read timeout, easily missing hung requests or wrongly dropping connections with no inbound traffic.
2. **Using `WriteTimeoutHandler` to trigger heartbeats when idle.** It tracks pending writes; use `IdleStateHandler` to detect writer idle.
3. **Placing read timeout before the decoder and forgetting trickle-sending clients.** Steady bytes with incomplete requests can keep the channel alive.
4. **Granting another 2 seconds on every retry/downstream hop.** Total duration exceeds the deadline; propagate remaining budget across all attempts.
5. **Leaving workers and buffers alive after timeout.** Closing a channel does not automatically cancel all application tasks; explicit lifecycle cleanup is needed.
6. **Equating `ChannelFuture` write success with peer processing.** TCP/TLS/application layers have distinct acknowledgement levels.
7. **Calling `Thread.sleep` inside the `EventLoop` to wait before reconnecting.** Slows every channel on that EventLoop, delaying timer triggers.
8. **Applying a short read timeout to WebSocket/HTTP2 streaming.** Long-lived and multiplexed protocols require heartbeats or per-request/stream deadlines.

## 11. Practice Exercise

A Netty server uses TLS, allows multiple requests over the same connection, and calls a downstream service taking between 100 ms and 5 seconds. The interactive request SLO is 1.2 seconds; clients may hold idle connections for 60 seconds, and some clients read responses very slowly.

Design the pipeline, connection/TLS timeouts, idle policy, and request deadlines. Explain what happens if:

1. A connection just exchanged a heartbeat, yet request #17 has already been running over 1.2 seconds.
2. A worker finishes at 1.25 seconds and attempts to write to the already-closed old channel.
3. A write promise waits 4 seconds while other requests continue arriving.
4. A client retries an important request after receiving a timeout without knowing whether the server executed the command.

An appropriate design uses a **1.2-second per-request deadline**, propagating remaining budget to queues/downstream calls, a **60-second idle policy per connection type** with heartbeats as needed; TLS handshake gets its own timeout; write timeout guards pending writes without replacing backpressure. When the deadline expires, the request completes exactly once, late results are discarded, resources are freed, and retries occur only when the operation has proper idempotency/deduplication.
