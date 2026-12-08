# Distinguishing a Healthy Connection from a Protocol-Responsive Connection

In a Netty TCP client, `Channel.isActive() == true` is a useful signal, yet **insufficient to conclude the server application is answering requests**. The socket can stay open while the peer is stuck in a handler, the backend ran out of connections, TLS or application handshake hasn't finished, or a sent request receives no reply. Conversely, missing a single `PONG` may stem from network jitter, EventLoop saturation, full outbound queues, or server overload rather than the server process actually crashing.

This lesson separates three questions:

- **Does the connection still exist?** — TCP/Channel state, read/write errors, FIN/RST, and transport signals.
- **Is the peer responding per protocol?** — receiving valid `READY`, `PONG`, or valid messages within an application deadline.
- **Is the service executing business work?** — real requests meeting SLAs with verifiable backend results per application semantics.

This topic belongs to the **TCP client** chapter in module `RUNTIME_NETWORK_ENGINE_NETTY`. The module teaches building asynchronous network clients/servers with Netty; understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf/reference counting, backpressure, TLS, and EmbeddedChannel testing; and never blocking the EventLoop. This lesson focuses on **distinguishing a healthy transport connection from a protocol-responsive connection** instead of relying on a single boolean `connected` flag.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Channel.isOpen()`, `isActive()`, `isRegistered()`, and `isWritable()`.
2. Explain why TCP keepalive, TCP ACK, and write future success are not application-level health checks.
3. Separate transport connectivity, TLS handshake, application readiness, protocol responsiveness, and business responsiveness.
4. Design a `PING <id>` / `PONG <id>` heartbeat with correlation IDs, deadlines, and exact response validation.
5. Measure response latency with `System.nanoTime()` and understand RTT measurement limits.
6. Schedule heartbeats using `EventLoop.schedule(...)`, never `Thread.sleep()` on the EventLoop.
7. Choose actions when heartbeats expire: `SUSPECT`/`UNRESPONSIVE`, close Channel, bounded reconnect, and fail pending requests.
8. Distinguish liveness heartbeats from end-to-end business/health-endpoint validation.
9. Tune timeout thresholds under EventLoop lag, client/peer backpressure, or network jitter.
10. Test handshakes, matching/mismatched `PONG` sequences, timeouts, and cleanup with `EmbeddedChannel`.
11. Understand limits of heartbeats, TCP keepalive, and TLS in production systems.

**Prerequisites:** `Bootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ChannelHandler`, TCP framing, `ChannelFuture`, and reference counting. Illustrative code uses Netty 4.x, Java 11+, and JUnit 5.

## 2. Four Levels of "Healthy Connection" to Separate

An application sees various signals, yet they are not equivalent:

| Level | Observed Signal | Valid Conclusion | What Cannot Be Concluded Yet |
| --- | --- | --- | --- |
| **Transport exists** | `channel.isOpen()`, `isActive()` | Channel/socket is active per Netty's local view | Peer application is still processing |
| **Transport writable** | `channel.isWritable()` | Outbound buffer is writable per watermarks | Peer received/read the request |
| **Secure session ready** | `SslHandler.handshakeFuture()` succeeds | TLS handshake passed verification/config | Business backend is healthy |
| **Application protocol responsive** | Valid `READY`, timely `PONG(id)` | Peer handles at least that protocol path | Every business function works |
| **Business operation responsive** | Response with matching correlation ID within SLA | Tested business flow completed | All future requests will succeed |

A check can affirm only **the layer it directly observes**. For instance, a fast `PONG` proves the server handled the heartbeat right then—not that its database or queue remains healthy.

### 2.1. Diagram From Connect to Business Operations

~~~mermaid
flowchart LR
    TCP["TCP connect succeeded"] --> TLS["TLS handshake<br/>if enabled"]
    TLS --> Ready["Application READY"]
    Ready --> Probe["PING id → PONG id"]
    Probe --> Business["Business request → response"]
    TCP -. "does not prove" .-> Business
~~~

Each arrow adds another precondition. If a protocol omits TLS or `READY`, skip those steps; never invent handshakes the server doesn't support.

## 3. Meaning of isOpen, isActive, isRegistered, isWritable

A `Channel` exposes several distinct flags:

~~~java
Channel channel = ...;

boolean open = channel.isOpen();
boolean active = channel.isActive();
boolean registered = channel.isRegistered();
boolean writable = channel.isWritable();
~~~

| API | Primary Meaning | Common Misconception |
| --- | --- | --- |
| `isOpen()` | Channel has not been closed | "The server is still alive" |
| `isActive()` | Channel is active per transport implementation | "The server received and processed requests" |
| `isRegistered()` | Channel is registered with an EventLoop | "TCP connect finished" |
| `isWritable()` | Netty permits more writes under outbound buffering thresholds | "Peer is reading rapidly" |
| `closeFuture()` | Future completing when Channel closes | "Application finished all pending requests" |

These APIs reflect **local state known to Netty**. They do not probe the peer or replace application deadlines.

### 3.1. Half-Open Connections

A client socket can remain locally `ESTABLISHED`/`active` even if the peer lost power or an intermediate network device dropped the path without sending FIN/RST. Until the transport attempts reads/writes and triggers an error/timeout, the client remains unaware.

~~~text
Netty Client                 Network                    Server
  isActive=true               X link severed             powered off
  no FIN/RST received         X
  write() queued              X
  |                           X
  +-- timeout/keepalive/probe --> eventually detects failure
~~~

Sending a `PING` with an application deadline is one way to **detect unresponsiveness**. It does not prove the peer died; network partitions, backpressure, or EventLoop starvation produce the exact same symptom.

## 4. TCP Keepalive, TCP ACK, and Application Heartbeats

**TCP keepalive** and **application-protocol heartbeats** solve different problems.

| Mechanism | Layer | Strength | Limitation |
| --- | --- | --- | --- |
| TCP keepalive | OS/transport | Detects some dead peers/idle paths | OS intervals are usually long / need tuning; never queries app logic |
| TCP ACK | TCP transport | Confirms TCP bytes reached TCP stack per TCP semantics | Does not prove server handler processed request |
| Write `ChannelFuture` | Netty local write | Reports local write completed per Netty contract | Not an ACK or RPC response |
| `IdleStateHandler` | Netty I/O activity | Detects intervals with no reads/writes | Arbitrary bytes reset idle; checks no semantics |
| `PING(id)/PONG(id)` | Application protocol | Verifies peer parses messages and matches IDs | Doesn't exercise every backend/business path |
| Synthetic/health request | Business | Exercises client-to-dependency path end-to-end | Heavier; can add load or side effects if poorly designed |

### 4.1. Configuring TCP Keepalive

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_KEEPALIVE, true);
~~~

`SO_KEEPALIVE` enables OS keepalive probes; exact intervals depend on OS and transport tuning. **This is not a 5-second request deadline.** Never rely on default TCP keepalive to catch a busy service or hung handler.

### 4.2. Write Success Does Not Mean Peer Processed It

~~~java
channel.writeAndFlush(request)
    .addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // Write finished per Netty's local contract.
            // Still no business response/ACK from peer.
        } else {
            // Handle write failure.
        }
    });
~~~

With TCP, data may sit in socket send buffers or in transit even after the write future completes. Proving the peer processed a request requires a **response message carrying a correlation ID**, and for side-effecting operations, application-level commit/ACK semantics.

## 5. TLS Handshake and Application Readiness

When TLS is enabled, TCP connect can succeed while the TLS handshake is still running. Even after TLS finishes, the peer may require version negotiation or authentication.

~~~text
CONNECTING
   |
   v
TCP_CONNECTED
   |
   v
TLS_HANDSHAKING    (if TLS enabled)
   |
   v
WAIT_APP_READY     (send HELLO, await READY)
   |
   v
APP_READY
   |
   v
PROBE_PENDING      (send PING id, await PONG id)
   |
   +--> valid PONG: APP_READY
   |
   +--> deadline/error: UNRESPONSIVE -> close
~~~

**TLS certificate/hostname validation:** TLS handshake success carries security meaning only when the client enforces proper trust stores/certificates and server identity verification. Never use trust-all managers or skip hostname validation in production to dodge config errors. Nor does a valid server certificate **prove the application is READY**.

### 5.1. Readiness Future Is Not a Continuous Health Metric

A `CompletableFuture<Void> applicationReady` completing upon `READY` only states that *readiness was reached at that moment*. The Channel may stop responding later while that future stays completed. Connection pools or long-lived clients also need ongoing **liveness / last-good-probe** tracking, request deadlines, and time-stamped health snapshots.

## 6. Illustrative Protocol: HELLO, READY, PING, and PONG

We define a UTF-8 line protocol over TCP (`\r\n`-terminated frames):

~~~text
Client → Server: HELLO 1\r\n
Server → Client: READY\r\n

Client → Server: PING 1\r\n
Server → Client: PONG 1\r\n

Client → Server: PING 2\r\n
Server → Client: PONG 2\r\n
~~~

Constraints:

1. Send `PING` only after receiving a valid `READY`.
2. Each Channel has at most **one unanswered probe** in this demo.
3. `id` increases monotonically within the Channel's lifetime to correlate replies; it is not a credential.
4. `PONG id` is valid only for the active probe carrying that exact `id`.
5. Late, duplicate, or unsolicited `PONG`s must not count as fresh proof of health.
6. Upon expiration, the handler marks the Channel unresponsive, fails appropriate futures, and closes the Channel.
7. Bound line length and handshake/probe timeouts; never retain unbounded buffers.
8. Each new Channel gets fresh state/sequence numbers; never mix `PONG`s from old connections.

### 6.1. Validating the Correlation ID

Never blindly accept any line starting with `PONG`:

~~~text
Outstanding PING 42
Received PONG 41  -> stale response, DO NOT reset deadline for PING 42
Received PONG 999 -> mismatch, DO NOT mark healthy
Received PONG 42  -> valid probe, may update lastSuccess
~~~

Mismatched `PONG`s are dropped and counted via a bounded metric in the demo; production protocols may choose to close the Channel if wrong-sequence responses indicate a serious violation.

## 7. Heartbeat State Machine and Timeouts

Define the phases:

| Phase | Condition | Action |
| --- | --- | --- |
| `WAIT_READY` | Connected, negotiating | Send HELLO and await READY with timeout |
| `READY` | Received READY or matching PONG in previous cycle | Allow requests/probes per policy |
| `PROBING` | Sent PING with specific ID | Await matching PONG, send no second probe |
| `UNRESPONSIVE` | READY timeout, PONG timeout, or protocol error | Complete failures, close Channel |
| `CLOSED` | Channel inactive | Cancel timers, clean up |

~~~mermaid
stateDiagram-v2
    [*] --> WAIT_READY
    WAIT_READY --> READY: READY validated
    WAIT_READY --> UNRESPONSIVE: timeout / wrong message
    READY --> PROBING: send PING id
    PROBING --> READY: PONG matching id
    PROBING --> UNRESPONSIVE: timeout / write failure
    READY --> CLOSED: connection lost
    PROBING --> CLOSED: connection lost
    UNRESPONSIVE --> CLOSED: close / inactive
    WAIT_READY --> CLOSED: connection lost
~~~

### 7.1. Measuring RTT with a Monotonic Clock

~~~java
long sentAtNanos = System.nanoTime();
// ... after receiving matching PONG:
long elapsedNanos = System.nanoTime() - sentAtNanos;
double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

`System.nanoTime()` measures *elapsed time*, not wall-clock log timestamps. Clarify the start point: starting when **enqueuing the write** captures queueing time, transport, server processing, and return path—it is **not pure network RTT**.

### 7.2. One Timeout Can Have Many Causes

Missing `PONG` before deadline can result from:

- Dead peer/service.
- Incomplete TLS/application handshake.
- Network partition/jitter.
- Write stuck in outbound queue because Channel is non-writable.
- Blocked server EventLoop.
- Blocked client EventLoop delaying PONG processing.
- Broken frame decoder or ID mismatch.
- Server intentionally rate-limiting heartbeats.

Therefore record `NO_PONG_WITHIN_DEADLINE` rather than logging definitively "server dead". It is an **observation of missing reply within budget**, not a root-cause diagnosis.

## 8. Configuring the TCP Client Pipeline

Use `LineBasedFrameDecoder` so TCP splits/coalescing never break message boundaries:

~~~java
ch.pipeline()
    .addLast("line",
        new LineBasedFrameDecoder(128, true, true))
    .addLast("decode",
        new StringDecoder(StandardCharsets.US_ASCII))
    .addLast("encode",
        new StringEncoder(StandardCharsets.US_ASCII))
    .addLast("health",
        new ProtocolHealthHandler(
            Duration.ofSeconds(3),  // READY timeout
            Duration.ofSeconds(5),  // probe interval
            Duration.ofSeconds(2)   // PONG deadline
        ));
~~~

Inbound flows frame decoder → `StringDecoder` → health handler. Outbound from the health handler flows backward through `StringEncoder` → socket. Placing `StringEncoder` **after** the health handler prevents `ctx.writeAndFlush("PING 1\r\n")` from being encoded.

With TLS, place `SslHandler` first on inbound before framing, and wait for `handshakeFuture()` to succeed before sending `HELLO`.

## 9. Complete Code: ProtocolHealthHandler

The handler below demonstrates a client verifying protocol responsiveness. This demo covers one connection with one probe at a time. Data reaching the handler is already a **framed** `String` produced by the pipeline.

### 9.1. ProtocolHealthHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ProtocolHealthHandler
        extends SimpleChannelInboundHandler<String> {

    public enum State {
        WAIT_READY, READY, PROBING, UNRESPONSIVE, CLOSED
    }

    private final long readyTimeoutMs;
    private final long probeIntervalMs;
    private final long pongTimeoutMs;
    private final CompletableFuture<Void> readyFuture =
        new CompletableFuture<>();

    // All mutable state below is accessed only on the EventLoop.
    private State state = State.WAIT_READY;
    private boolean helloQueued;
    private long nextProbeId;
    private long awaitingId = -1;
    private long sentAtNanos;
    private long lastGoodAtNanos = -1;
    private long lastRttNanos = -1;
    private String lastFailureReason;

    private ScheduledFuture<?> readyTimer;
    private ScheduledFuture<?> nextProbeTimer;
    private ScheduledFuture<?> pongTimer;

    public ProtocolHealthHandler(
            Duration readyTimeout,
            Duration probeInterval,
            Duration pongTimeout) {

        this.readyTimeoutMs = positiveMillis(
            readyTimeout, "readyTimeout");
        this.probeIntervalMs = positiveMillis(
            probeInterval, "probeInterval");
        this.pongTimeoutMs = positiveMillis(
            pongTimeout, "pongTimeout");
    }

    private static long positiveMillis(
            Duration value, String name) {
        if (value == null || value.isNegative() || value.isZero()
                || value.toMillis() == 0) {
            throw new IllegalArgumentException(name + " must be > 0ms");
        }
        return value.toMillis();
    }

    public CompletableFuture<Void> readyFuture() {
        return readyFuture;
    }

    // Call these getters on the EventLoop or in synchronous unit tests.
    State state() {
        return state;
    }

    long lastRttNanos() {
        return lastRttNanos;
    }

    String lastFailureReason() {
        return lastFailureReason;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SslHandler ssl = ctx.pipeline().get(SslHandler.class);

        if (ssl == null) {
            sendHello(ctx);
        } else {
            ssl.handshakeFuture().addListener(future -> {
                Runnable afterHandshake = () -> {
                    if (!future.isSuccess()) {
                        fail(ctx, "TLS_HANDSHAKE_FAILED", future.cause());
                    } else {
                        sendHello(ctx);
                    }
                };

                if (ctx.executor().inEventLoop()) {
                    afterHandshake.run();
                } else {
                    ctx.executor().execute(afterHandshake);
                }
            });
        }

        ctx.fireChannelActive();
    }

    private void sendHello(ChannelHandlerContext ctx) {
        if (helloQueued || state != State.WAIT_READY
                || !ctx.channel().isActive()) {
            return;
        }

        helloQueued = true;
        readyTimer = ctx.executor().schedule(
            () -> {
                if (state == State.WAIT_READY) {
                    fail(ctx, "READY_TIMEOUT",
                        new IOException("No READY within deadline"));
                }
            },
            readyTimeoutMs, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush("HELLO 1\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, "HELLO_WRITE_FAILED", future.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (state == State.WAIT_READY) {
            if (!"READY".equals(line)) {
                fail(ctx, "UNEXPECTED_GREETING",
                    new IOException("Expected READY"));
                return;
            }

            cancel(readyTimer);
            readyTimer = null;

            lastGoodAtNanos = System.nanoTime();
            state = State.READY;
            readyFuture.complete(null);
            scheduleNextProbe(ctx);
            return;
        }

        if (line.startsWith("PONG ")) {
            final long receivedId;
            try {
                receivedId = Long.parseLong(line.substring(5));
            } catch (NumberFormatException malformed) {
                fail(ctx, "MALFORMED_PONG", malformed);
                return;
            }

            // Unsolicited or stale PONG does not prove the
            // outstanding probe succeeded.
            if (state != State.PROBING
                    || receivedId != awaitingId) {
                // Production: increment stale_or_unsolicited_pong metric.
                return;
            }

            cancel(pongTimer);
            pongTimer = null;

            lastRttNanos = System.nanoTime() - sentAtNanos;
            lastGoodAtNanos = System.nanoTime();
            awaitingId = -1;

            state = State.READY;
            scheduleNextProbe(ctx);
            return;
        }

        // Demo accepts only READY and PONG per phase.
        fail(ctx, "UNEXPECTED_PROTOCOL_MESSAGE",
            new IOException("Unexpected message in " + state));
    }

    private void scheduleNextProbe(ChannelHandlerContext ctx) {
        cancel(nextProbeTimer);
        nextProbeTimer = null;

        if (state != State.READY || !ctx.channel().isActive()) {
            return;
        }

        nextProbeTimer = ctx.executor().schedule(
            () -> sendProbe(ctx),
            probeIntervalMs, TimeUnit.MILLISECONDS);
    }

    // package-private so unit tests trigger probes directly
    // without sleeping to wait for timers.
    void sendProbe(ChannelHandlerContext ctx) {
        if (state != State.READY || !ctx.channel().isActive()) {
            return;
        }

        cancel(nextProbeTimer);
        nextProbeTimer = null;

        if (!ctx.channel().isWritable()) {
            // Outbound pressure does not prove peer is dead.
            // Demo defers probe; production also needs an overall
            // writable-stall deadline and corresponding metrics.
            scheduleNextProbe(ctx);
            return;
        }

        state = State.PROBING;
        awaitingId = ++nextProbeId;
        long id = awaitingId;
        sentAtNanos = System.nanoTime();

        // Deadline from enqueue time, including queueing/wire delay.
        pongTimer = ctx.executor().schedule(
            () -> onProbeTimeout(ctx, id),
            pongTimeoutMs, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush("PING " + id + "\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, "PING_WRITE_FAILED", future.cause());
                }
            });
    }

    // package-private so tests trigger timeout deterministically without sleep.
    void onProbeTimeout(ChannelHandlerContext ctx, long id) {
        if (state == State.PROBING && awaitingId == id) {
            fail(ctx, "PONG_TIMEOUT",
                new IOException("No matching PONG before deadline"));
        }
    }

    private static void cancel(ScheduledFuture<?> timer) {
        if (timer != null) {
            timer.cancel(false);
        }
    }

    private void cancelAllTimers() {
        cancel(readyTimer);
        cancel(nextProbeTimer);
        cancel(pongTimer);
        readyTimer = null;
        nextProbeTimer = null;
        pongTimer = null;
    }

    private void fail(
            ChannelHandlerContext ctx,
            String reason,
            Throwable cause) {
        if (state == State.UNRESPONSIVE || state == State.CLOSED) {
            return;
        }

        lastFailureReason = reason;
        state = State.UNRESPONSIVE;
        cancelAllTimers();

        if (!readyFuture.isDone()) {
            readyFuture.completeExceptionally(
                cause == null
                    ? new IOException(reason)
                    : cause);
        }

        // Other business requests belong to their own owner:
        // production must fail all pending futures here.
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelAllTimers();

        if (!readyFuture.isDone()) {
            lastFailureReason = "CLOSED_BEFORE_READY";
            readyFuture.completeExceptionally(
                new ClosedChannelException());
        }

        state = State.CLOSED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, "PIPELINE_EXCEPTION", cause);
    }
}
~~~

### 9.2. Intentional Design Points in the Code

1. `State.WAIT_READY` does not mean TCP isn't connected; it indicates **application negotiation** isn't finished yet.
2. `sendHello` runs after `channelActive` for plaintext; with `SslHandler`, code waits for `handshakeFuture` first.
3. `readyFuture` completes after `READY`; never treat it as a permanent health state.
4. `PING` is sent only after valid `READY`, and a new probe never starts while one is already awaiting reply.
5. `awaitingId` must match `PONG id`; duplicate/late responses never reset deadlines.
6. `sentAtNanos` is captured when enqueueing the write, making RTT **elapsed application probe latency** inclusive of outbound waiting.
7. `onProbeTimeout` validates ID and state before failing so an old timer never closes a newer probe.
8. `fail` records the reason and closes the Channel. On `channelInactive`, state moves to `CLOSED` while `lastFailureReason` remains preserved for diagnostics.
9. All mutable handler state is modified solely on the EventLoop. Callbacks running on other threads dispatch back to `ctx.executor()`.
10. Timers are cancelled on transitions/termination. When closing a real connection, pending business futures must also be failed/cancelled by their owner.

### 9.3. Why Not Use a Single "healthy" Boolean?

A single boolean cannot express:

- TCP connected, READY not yet received.
- READY received, awaiting PONG.
- Recent PONG received, yet business RPCs timing out.
- Channel active, yet writes hitting backpressure.
- Channel closed due to protocol error vs. normal shutdown.

Explicit states paired with **a timestamped snapshot** are far easier to monitor and diagnose.

## 10. Practical TCP Client with Bootstrap

### 10.1. ProtocolProbeClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class ProtocolProbeClient {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);

        ProtocolHealthHandler health =
            new ProtocolHealthHandler(
                Duration.ofSeconds(3),
                Duration.ofSeconds(5),
                Duration.ofSeconds(2));

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(
                                    128, true, true))
                            .addLast("decoder",
                                new StringDecoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("encoder",
                                new StringEncoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("health", health);
                    }
                });

            ChannelFuture connected =
                bootstrap.connect("127.0.0.1", 9000);

            connected.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    // channelActive never ran:
                    // fail future for callers awaiting READY.
                    health.readyFuture().completeExceptionally(
                        future.cause());
                }
            });

            Channel channel = connected.channel();

            try {
                // Wait ONLY on MAIN, never on EventLoop.
                health.readyFuture().get(8, TimeUnit.SECONDS);
                System.out.println(
                    "Application READY. Probe scheduled.");

                // Demo stays alive 20 seconds to observe probes.
                // Never use Thread.sleep on EventLoop.
                channel.closeFuture().await(20, TimeUnit.SECONDS);
            } finally {
                channel.close();
            }
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Example limitations:** for simplicity, one `ProtocolHealthHandler` instance is created for a single Channel. When implementing reconnects or connection pools, **instantiate a fresh handler per Channel** rather than sharing a stateful handler with mutable fields across Channels. `health.readyFuture()` here is one-shot readiness; read RTT/status snapshots on the EventLoop or via safe immutable copies.

### 10.2. Connect Failure Is Not Protocol Failure

When connect fails, `channelActive` may never execute; therefore the connect future listener must propagate failure to callers. If TCP connect succeeds yet `READY` never arrives, the handler timer reports `READY_TIMEOUT`. These two differ in root cause and retry policy.

### 10.3. Minimal Test Server Program

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ProbeProtocolServer {

    static final class Handler
            extends SimpleChannelInboundHandler<String> {
        private boolean negotiated;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (!negotiated) {
                if (!"HELLO 1".equals(line)) {
                    ctx.writeAndFlush("ERR PROTOCOL\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                negotiated = true;
                ctx.writeAndFlush("READY\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            if (line.startsWith("PING ")) {
                String id = line.substring(5);

                // Accept unsigned decimal ID in demo.
                if (!id.matches("[0-9]{1,18}")) {
                    ctx.writeAndFlush("ERR ID\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                ctx.writeAndFlush("PONG " + id + "\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            ctx.writeAndFlush("ERR COMMAND\r\n")
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(
                                    128, true, true))
                            .addLast("decoder",
                                new StringDecoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("encoder",
                                new StringEncoder(
                                    StandardCharsets.US_ASCII))
                            .addLast("protocol", new Handler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync() // Main thread, not EventLoop.
                .channel();

            System.out.println("Probe server on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

This server only answers line-protocol heartbeats. In real applications, backend, auth, DB, and circuit-breaker handlers live in other layers; **this server returning PONG does not prove any business dependency is healthy**.

## 11. Readiness, Liveness, and Business Responsiveness

A client can receive `PONG` on time even while database queries hang. Hence health checks should target different levels:

~~~mermaid
flowchart TD
    Connected["Transport connected?"] -->|"No"| Reconnect["Reconnect per policy"]
    Connected -->|"Yes"| Negotiated{"Application READY?"}
    Negotiated -->|"No"| Handshake["Wait / timeout / fail"]
    Negotiated -->|"Yes"| Heartbeat{"Matching PONG on time?"}
    Heartbeat -->|"No"| Degraded["Mark UNRESPONSIVE"]
    Heartbeat -->|"Yes"| Rpc{"Business request within SLA?"}
    Rpc -->|"No"| BusinessDegraded["Dependency / business degraded"]
    Rpc -->|"Yes"| Usable["Connection usable for tested operation"]
~~~

### 11.1. "Event-Loop Ping" Heartbeats Can Be Too Easy

If a server handles `PING` via a lightweight handler on the EventLoop, `PONG` keeps flowing even when the worker pool running real requests is saturated. It proves the network path and part of the application pipeline work, yet **does not verify backend execution**.

A multi-tier strategy:

1. **Transport health:** connect failures, closes/resets, writes, and TCP keepalive.
2. **Protocol health:** READY / ID-matched `PING-PONG` heartbeats, deadlines.
3. **Business health:** real requests or safe synthetic checks exercising permitted dependencies.
4. **SLO health:** timeout rates, p95/p99, error rates, queue depths, saturation over rolling windows.

Never turn every heartbeat into an expensive DB query; doing so can amplify load and degrade the system. Pick probes matching their goal with rate limits and bounded cost.

### 11.2. Do Not Confuse "Ready for Work" with "Alive"

- **Liveness:** does the process/connection answer a basic signal?
- **Readiness:** should the instance/connection accept new requests given negotiation, auth, overload, and draining?
- **Business responsiveness:** does a specific operation return valid results within its deadline?

For instance, during graceful shutdown, a server may still reply `PONG` while its readiness is already false and it rejects new business work.

## 12. Timeouts, Jitter, EventLoop Lag, and False Positives

Too short a heartbeat timeout causes **false positives**: repeatedly closing healthy connections due to brief hiccups. Too long a timeout slows down failure detection.

### 12.1. Budget Allocation

| Deadline | Protects Against | Illustrative Duration |
| --- | --- | --- |
| TCP connect | Cannot establish connection | 3 s |
| TLS handshake | TCP established yet TLS stalls | 5 s |
| Application READY | Server not protocol-ready | 3 s |
| Probe interval | Delay between healthy checks | 5 s |
| PONG deadline | Max wait for one probe reply | 2 s |
| Business request | Specific operation | Per SLA, e.g., 8 s |
| Overall operation | Whole connect/handshake/request chain | Per caller / total deadline |

These values are **illustrative only**, not universal defaults. Measure RTT distributions, jitter, expected GC pauses, EventLoop lag, and backend load before choosing thresholds.

### 12.2. Measuring EventLoop Lag

If the EventLoop is blocked for 3 seconds by a synchronous DB call or `Thread.sleep`, a 2-second PONG timer may fire before the handler even reads the response already sitting on the socket. That indicates a need to **fix the blocking/lag**, not merely keep raising timeouts.

To diagnose, observe simultaneously:

- Last PONG age and probe round-trip latency.
- EventLoop scheduling lag.
- Outbound pending bytes / `Channel.isWritable()`.
- TCP retransmission/reset metrics if available.
- Server request queue / worker pool saturation.
- TLS handshake duration and errors.

### 12.3. Timeout From Enqueue vs. From Write Completed

The demo starts the `PONG deadline` when **enqueuing PING**. This bounds the total time the request occupies resources, including outbound queueing delay. To measure server reply time solely after local write completes, attach a write future listener and arm a separate timer:

- **Write deadline:** outbound message must finish writing per Netty contract.
- **Response deadline:** from write completion to matching `PONG`.
- **Overall probe deadline:** from start until `PONG` completes.

Regardless of breakdown, write futures are not server ACKs and every timeout needs cleanup.

## 13. Backpressure and Connection Health Are Two Orthogonal Axes

`Channel.isWritable() == false` usually means Netty's outbound buffer crossed the high watermark or the Channel was marked non-writable. Never jump immediately to concluding the peer application died. However, if this persists, the service may still fail to **meet its SLA**.

~~~text
Channel transport active
       |
       +---- writable=true, valid PONG received: protocol responsive
       |
       +---- writable=false: outbound pressure
                        |
                        +---- short-lived: wait / bounded retry
                        |
                        +---- prolonged: degraded / timeout per policy
~~~

In the illustrative code, `sendProbe` defers probing when the Channel is non-writable. **Production must add a cap on total deferral time**: deferring forever lets a connection appear "healthy" based on a stale last PONG timestamp. Track `lastGoodAtNanos`, non-writable duration, and total silence budget, then fail/reconnect per policy.

### 13.1. Writing Requests Is Non-Blocking Yet Still Needs Queue Bounds

Even while a Channel is active, `writeAndFlush` can keep enqueueing outbound bytes. Clients need:

- Request size limits and in-flight request caps.
- Bounded pending queues by **both item count and byte count**.
- Producer throttling when `channelWritabilityChanged` reports non-writable.
- Per-request timeouts/cancellations.
- Cleanup of queued `ByteBuf`s on close/retry.

Never spin-wait inside the EventLoop until `isWritable()` turns true.

## 14. Reconnects and Circuit Breakers

When protocol health fails, the client may close the Channel and open a new connection. Retry design must account for:

- **Transient failures:** resets, timeouts caused by jitter/overload.
- **Persistent misconfigurations:** invalid TLS certificates, unsupported protocol versions, bad auth.
- **Business failures:** backend timing out while heartbeats stay healthy.
- **Overload:** synchronized reconnects causing a **reconnect storm**.

### 14.1. Retrying with Bounded Backoff

~~~text
attempt 1: connect + handshake + READY
  failure: network reset
attempt 2 after 200ms ± jitter
attempt 3 after 400ms ± jitter
attempt 4 after 800ms ± jitter
...
maxDelay and maxAttempts enforced
~~~

Never loop reconnects synchronously on the EventLoop. Each attempt should get fresh Channel/handler state. Reusing one stateful handler holding mutable fields/`ScheduledFuture`/`awaitingId` across two Channels is wrong; Netty also prohibits adding a non-`@Sharable` handler instance across multiple pipelines as if it were stateless.

### 14.2. Circuit Breakers Differ from Socket Checks

A circuit breaker tracks business request error rates and timeouts across a sliding window rather than merely watching socket `isActive`. It sheds load when upstream is degraded; health probes may assist half-open recovery per policy. Never let a fast `PONG` blindly reset all business-failure circuit breakers.

### 14.3. Retries Must Never Duplicate Side Effects

If the client sent a DB-write request and lost the connection before receiving the reply, the server may have committed already. Never retry blindly just because a heartbeat failed. Use idempotency keys, correlation IDs, and server-side deduplication.

## 15. TCP/TLS, Proxies, Load Balancers, and Intermediaries

A connection may pass through a load balancer or proxy. When it does:

- TCP may terminate at the proxy rather than directly at the backend service.
- The proxy may answer health checks/keepalives locally, masking backend failures.
- TLS may terminate at the proxy or end-to-end depending on architecture.
- Application `PONG` is meaningful only when you know **which hop** generated it.
- A health endpoint may not traverse the same worker/DB path as business requests.

To interpret probes accurately, document the path:

~~~text
Client → TCP/TLS endpoint → proxy/LB → app server → backend
          ^                  ^          ^         ^
          transport check    route      protocol  business
~~~

### 15.1. TLS Handshake Success Does Not Prove Backend Health

TLS verifies only one step in securing the channel. A TLS-terminating proxy with a valid certificate can still route into a failing backend. When checking business health, run real requests or synthetic probes through that exact path.

### 15.2. Health Checks Must Not Exceed Least Privilege

Business probes need minimal permissions and must cause no hazardous side effects. Never use a "create real order" call as a probe. Design read-only or isolated synthetic operations with rate limits and error tracking.

## 16. Reference Counting and Lifecycle When Probing with ByteBuf

The demo uses Strings, so `StringEncoder` creates `ByteBuf`s and the outbound pipeline owns them. For binary protocols, heartbeats may be reference-counted `ByteBuf`s:

~~~java
ByteBuf probe = ctx.alloc().buffer(12);
probe.writeInt(0x50494E47); // Magic "PING"
probe.writeLong(sequenceId);

ctx.writeAndFlush(probe)
    .addListener((ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            // Record metric / fail request.
            // Never release the same probe handed to outbound.
        }
    });
~~~

**Ownership:** once handed off to the outbound pipeline, the sender must never release that reference again. If a heartbeat `ByteBuf` sits in an application queue awaiting READY/writable, the queue is the owner and must release it on timeout/cancel/close, or transfer ownership once upon writing.

### 16.1. A Timeout Can Leak Memory If Cleanup Is Wrong

Suppose a client holds 1,000 request `ByteBuf`s in a pending queue, and a heartbeat timeout merely calls `channel.close()`. Netty does not automatically release ByteBufs sitting **outside the pipeline** in application queues. You must fail request futures, cancel timers, and release queued buffers. Similarly, an async task cancelled before running may never enter a `finally` block inside its Runnable.

### 16.2. Never Reuse Released Buffers on Reconnect

Each reconnect attempt has its own lifetime. When retrying requests, reconstruct from canonical/snapshot representations or retain independent ownership per contract. Never reuse a ByteBuf already transferred to an old connection's outbound pipeline.

## 17. Testing with EmbeddedChannel

`EmbeddedChannel` verifies state machines and inbound/outbound logic without real sockets. Because timers are asynchronous, tests can call package-private helpers `sendProbe` and `onProbeTimeout` directly to verify transitions/effects; keep separate integration tests for real timer scheduling, sockets, and TLS.

### 17.1. JUnit 5: Test Helpers and Baseline

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProtocolHealthHandlerTest {

    private static ProtocolHealthHandler handler() {
        return new ProtocolHealthHandler(
            Duration.ofSeconds(3),
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));
    }

    private static EmbeddedChannel channel(
            ProtocolHealthHandler handler) {
        return new EmbeddedChannel(
            new StringEncoder(StandardCharsets.US_ASCII),
            handler);
    }

    private static String takeOutbound(EmbeddedChannel ch) {
        ByteBuf bytes = ch.readOutbound();
        assertNotNull(bytes);
        try {
            return bytes.toString(StandardCharsets.US_ASCII);
        } finally {
            bytes.release();
        }
    }

    @Test
    void transportActiveDoesNotMeanProtocolReady() {
        ProtocolHealthHandler h = handler();
        EmbeddedChannel ch = channel(h);

        try {
            assertTrue(ch.isActive());
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertEquals(ProtocolHealthHandler.State.WAIT_READY,
                h.state());
            assertFalse(h.readyFuture().isDone());
            assertNull(ch.readOutbound()); // No PING yet.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void readyFrameAllowsFirstProbe() {
        ProtocolHealthHandler h = handler();
        EmbeddedChannel ch = channel(h);

        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertFalse(ch.writeInbound("READY"));
            assertTrue(h.readyFuture().isDone());
            assertFalse(h.readyFuture().isCompletedExceptionally());
            assertEquals(ProtocolHealthHandler.State.READY, h.state());

            ChannelHandlerContext ctx = ch.pipeline().context(h);
            h.sendProbe(ctx);

            assertEquals("PING 1\r\n", takeOutbound(ch));
            assertEquals(ProtocolHealthHandler.State.PROBING, h.state());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

`writeInbound("READY")` returns `false` because the handler consumed the message rather than forwarding it into the inbound queue. That is not a socket rejection by Netty.

### 17.2. Only Matching PONG ID Counts as a Valid Reply

Add these tests **inside the same `ProtocolHealthHandlerTest` class** to reuse the helpers from Section 17.1:

~~~java
@Test
void stalePongDoesNotCompleteOutstandingProbe() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        // Mismatched ID: must keep waiting for PONG 1.
        assertFalse(ch.writeInbound("PONG 999"));
        assertEquals(ProtocolHealthHandler.State.PROBING, h.state());

        // Matching ID PONG updates state.
        assertFalse(ch.writeInbound("PONG 1"));
        assertEquals(ProtocolHealthHandler.State.READY, h.state());
        assertTrue(h.lastRttNanos() >= 0);
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.3. Timeout Transitions Client to Unresponsive

~~~java
@Test
void pongTimeoutClosesChannelWithoutBlockingEventLoop() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        // Trigger timeout handler directly without sleeping 2 seconds.
        h.onProbeTimeout(ctx, 1);

        assertFalse(ch.isActive());
        assertEquals("PONG_TIMEOUT", h.lastFailureReason());
        assertEquals(ProtocolHealthHandler.State.CLOSED, h.state());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.4. Bad READY or Early Close Disallows Probing

~~~java
@Test
void unexpectedReadyMessageFailsNegotiation() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(ch));

        assertFalse(ch.writeInbound("PONG 1"));

        assertTrue(h.readyFuture().isCompletedExceptionally());
        assertFalse(ch.isActive());
        assertNull(ch.readOutbound()); // Never sent PING.
    } finally {
        ch.finishAndReleaseAll();
    }
}

@Test
void closeBeforeReadyFailsReadyFuture() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(ch));
        ch.close();

        assertTrue(h.readyFuture().isCompletedExceptionally());
        assertEquals("CLOSED_BEFORE_READY",
            h.lastFailureReason());
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.5. Testing Single-Probe Invariant per Connection

~~~java
@Test
void secondProbeIsNotSentWhileFirstIsPending() {
    ProtocolHealthHandler h = handler();
    EmbeddedChannel ch = channel(h);

    try {
        takeOutbound(ch); // HELLO
        ch.writeInbound("READY");

        ChannelHandlerContext ctx = ch.pipeline().context(h);
        h.sendProbe(ctx);
        assertEquals("PING 1\r\n", takeOutbound(ch));

        h.sendProbe(ctx);
        assertNull(ch.readOutbound());

        ch.writeInbound("PONG 1");
        assertEquals(ProtocolHealthHandler.State.READY, h.state());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 17.6. EmbeddedChannel Does Not Prove Real-World TCP Health

| What Unit Tests Verify | Needs Socket / Integration / Observability |
| --- | --- |
| HELLO before READY and PING | Real TCP connection establishment |
| PONG sequence ID matching | Network delay/loss, retransmissions |
| Timeouts and state transitions called properly | Timer scheduling under real EventLoop lag |
| Channel closes on timeout | `SO_KEEPALIVE` and TCP half-open behavior |
| No second probe while one is pending | Backpressure under real load |
| Outbound ByteBufs released | TLS handshake and certificate verification |
| Inbound frames handled properly | Load balancer/proxy/backend availability |

Real tests should cover silent TCP peers, slow-reading servers, wrong PONG IDs, overloaded client EventLoops, servers answering heartbeats while backends hang, TLS failures, and reconnect storms.

## 18. Observing and Alerting on Health in Production

A useful metrics table:

| Metric | Interpretation |
| --- | --- |
| `tcp_client_active_channels` | Local active Channels |
| `connect_failures_total` | Transport-level connect failures |
| `tls_handshake_failures_total` | TLS failures or verification mismatches |
| `app_ready_time_seconds` | Application negotiation duration |
| `heartbeat_sent_total` | Enqueued probes |
| `heartbeat_pong_total` | `PONG`s with **matching IDs** |
| `heartbeat_timeout_total` | Probes missing PONG before deadline |
| `heartbeat_stale_pong_total` | Late/mismatched `PONG`s |
| `heartbeat_rtt_seconds` | Time from enqueue to matching `PONG` |
| `time_since_last_good_pong` | Age of most recent valid reply |
| `non_writable_duration_seconds` | Duration under outbound backpressure |
| `event_loop_lag_seconds` | Callback/timer scheduling delay on EventLoop |
| `business_rpc_latency_seconds` | Actual business request latency |
| `business_rpc_timeout_total` | Business errors even while socket may stay active |
| `reconnect_attempts_total` | Reconnect attempts by cause |
| `pending_request_count/bytes` | Load waiting in app queues |

Never place arbitrary remote addresses, user IDs, or request IDs into **high-cardinality metric labels**. Log/sample sanitized metadata for investigation without recording raw payloads, credentials, or tokens.

### 18.1. When Should You Alert?

No single threshold fits all services. Combine signals:

- No matching PONG received past a **responsiveness budget**.
- Business error rate breaching SLO in a rolling window.
- READY handshake p99 spiking.
- EventLoop lag climbing alongside heartbeat timeouts.
- Outbound pending bytes staying elevated.
- Sudden surge in reconnect rates.

**A single timeout is insufficient to diagnose the root cause**, even if policy triggers closing the Channel for a fast retry. Production alerts should focus on trends and user impact rather than paging on minor jitter.

## 19. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `isActive() == true` yet requests hang | TCP active checks nothing at app layer | Request deadlines, ID-matched `PING/PONG` |
| `SO_KEEPALIVE` enabled yet slow detection | OS keepalive does not match SLA | Application heartbeats/timeouts |
| Write future succeeds yet server never replies | Confused local write with business ACK | Await matching request response |
| READY succeeds yet backend errors | Probe checks protocol path only | Separate business health/SLOs |
| Old PONG accepted as healthy | Correlation ID not verified | Accept only PONG matching outstanding probe |
| PONG delayed by blocked EventLoop | Blocking handler/GC/event loop starvation | Profile event loop, offload blocking work |
| Repeated timeouts when client non-writable | Outbound queue pressure | Dedicated metrics/deadlines, bounded queues |
| Heartbeats pile up under load | Too short interval or concurrent probes | One outstanding probe, rate limits, jitter |
| Reconnect storm | Unbounded/backoff-free retries | Exponential backoff + jitter + max attempts |
| TLS handshake succeeds yet server not READY | TLS and app readiness differ | Enforce READY timeout |
| PONG comes from proxy while DB backend is dead | Probe bypasses backend | Selective synthetic business checks |
| Channel closed yet pending futures still hang | Missing cleanup in `channelInactive` | Fail all pending promises and release buffers |
| Heartbeat ByteBuf double-released | Sender released after handing outbound | Follow ownership contract |
| One handler reused across multiple Channels | Shared mutable state / non-`@Sharable` | Separate handler instance per Channel |
| `ReadTimeoutHandler` misses hangs | Peer sends bytes without valid replies | Absolute per-request/per-phase deadlines |
| Tuning timeouts from a single localhost run | Ignores production jitter | Measure real latency distributions |

## 20. Hands-on Exercises

**Exercise A — Classifying signals.** A Channel has `isOpen=true`, `isActive=true`, `isWritable=true`, yet `PING 42` goes unanswered. What do those properties actually prove? Which metrics/timeouts detect the issue?

**Exercise B — Stale PONG.** Client sends `PING 7`, then receives `PONG 6` followed by `PONG 7`. Design the state machine and tests so only `PONG 7` updates `lastGoodAtNanos`.

**Exercise C — READY gate.** Server hasn't sent `READY`, yet TCP connect and TLS handshake succeeded. May the client send a business request? What if the protocol doesn't use `READY`?

**Exercise D — Half-open.** Describe a network cut without FIN/RST. Compare detection times across TCP keepalive, request timeouts, and heartbeats.

**Exercise E — RTT.** Measure from `PING` enqueue to `PONG`. When `Channel.isWritable = false` for 1 second before the write, what does the measurement reflect? How can you separate queueing time from response time?

**Exercise F — False positives.** EventLoop blocks for 3 seconds while the PONG deadline is 2 seconds. Explain why the timeout fires even if the server already sent the response, and write a plan to measure event-loop lag.

**Exercise G — Business probe.** Server returns `PONG` instantly while database queries fail. Design a synthetic read-only operation reflecting DB health without heavy load or side effects.

**Exercise H — Reconnects.** Implement retries with `maxAttempts`/backoff/jitter. After a timeout where a payment request may have committed, how do you prevent duplicate transactions?

**Exercise I — ByteBuf.** A pending queue holds binary requests prior to READY. Identify buffer ownership in each state and cleanup across timeout, cancel, close, and retry.

**Exercise J — Tests.** Expand `EmbeddedChannel` tests for: unsolicited PONG, wrong ID, old timeout not disrupting a new probe, protocol error, close before READY, two independent Channels, and `writable = false`.

## 21. Review Checklist for TCP Client Protocol Health

- [ ] Never use `isActive()` as sole proof of application responsiveness.
- [ ] Distinguish `isOpen`, `isRegistered`, `isActive`, and `isWritable`.
- [ ] Never confuse TCP keepalive or write success with application ACKs.
- [ ] Handle TLS handshakes and hostname/certificate validation separately.
- [ ] Define application `READY` per protocol with a timeout.
- [ ] Heartbeats use explicit message formats, sequence/correlation IDs, and response deadlines.
- [ ] Channels never issue multiple concurrent outstanding probes unintentionally.
- [ ] Stale/unsolicited PONGs never update `lastGoodAt` or clear newer timers.
- [ ] Last-good elapsed times rely on monotonic clocks.
- [ ] Never block EventLoops with `sync/get/await/sleep`.
- [ ] Track EventLoop lag and outbound backpressure metrics.
- [ ] Deferring probes while non-writable never continues indefinitely without a deadline.
- [ ] Heartbeat health and business responsiveness are monitored independently.
- [ ] Timeouts/closes fail pending futures and release owned ByteBufs.
- [ ] Reconnects include backoff, jitter, deadlines, and attempt limits.
- [ ] Never blindly retry side-effecting operations.
- [ ] Instantiate stateful handlers per Channel and clean up timers/state.
- [ ] `EmbeddedChannel` verifies READY/PING/PONG/timeout/close/wrong-ID paths.
- [ ] Integration tests verify half-open sockets, TCP/TLS, slow peers, and proxies.
- [ ] Logs/metrics omit sensitive data and avoid high cardinality.

## 22. References

- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `isOpen`, `isActive`, `isRegistered`, `isWritable`, `closeFuture`.
- [Netty Bootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html) — creating TCP clients, connect, and options.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — async connect/write outcomes.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — handler callbacks and executor.
- [Netty IdleStateHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — I/O idle events.
- [Netty ReadTimeoutHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html) — timeouts on missing inbound reads.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS `handshakeFuture` and lifecycle.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — TCP line framing.
- [Netty StringDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) — decoding bytes to String.
- [Netty StringEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — encoding String to bytes.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing pipelines/handlers.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — retain/release and ownership.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293) — TCP semantics.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake and record protection.

**Conclusion:** **A locally healthy TCP connection does not imply the peer application is responsive at the protocol or business layers.** `isActive`, `isWritable`, and TCP keepalive reveal fragments of transport state; timely `READY` and `PONG(id)` verify one specific protocol path is alive; real requests and SLOs reflect actual business capability. In Netty, rely on state machines, monotonic timing, deadlines, correlation IDs, backpressure, and ownership-safe cleanup; never block the EventLoop, retry endlessly, or interpret a single timeout as certainty that the server died. Examples illustrate Netty 4.x; specialist Content QA and real integration tests follow in later workflow stages.
