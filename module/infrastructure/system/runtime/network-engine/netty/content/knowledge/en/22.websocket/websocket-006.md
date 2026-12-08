# Ping, Pong, and Detecting Unresponsive Connections

> **Chapter:** WebSocket  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; practicing ByteBuf management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

A WebSocket connection successfully upgraded from HTTP can stay open for minutes or hours carrying bidirectional data. However, `Channel.isActive()` returning `true` **does not prove the remote peer is still alive or processing data**. The client may turn off Wi-Fi, NAT mappings may expire, a proxy may half-close, the network path may blackhole packets, or an EventLoop may stall before TCP detects an error.

WebSocket defines **Ping (opcode 0x9)** and **Pong (opcode 0xA)** as *control frames* to check responsiveness and help keep connections alive. After sending a Ping carrying a specific payload, the sender can wait for a **Pong with the identical payload** within a bounded time window. If no reply arrives, the application marks the connection unresponsive and proactively cleans up.

This lesson designs a **WebSocket protocol-scoped** heartbeat in Netty 4.1.x: starting only after the handshake, letting Netty auto-handle inbound Pings, enabling Pong forwarding via `dropPongFrames(false)`, periodically sending a Ping with a nonce, tracking a single outstanding challenge, enforcing a bounded timeout, and releasing timers/`ByteBuf`s when the connection closes. Examples use `EmbeddedChannel` to test without waiting in real time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Ping, Pong, application heartbeats, TCP keepalive, and `IdleStateHandler`.
2. Explain why `Channel.isActive()`, TCP write success, and recent inbound data do not by themselves prove a Ping was answered.
3. Describe RFC 6455 rules: opcodes, FIN, payload limits, masking, Pong obligation, and unsolicited Pongs.
4. Understand that Ping/Pong can interleave between frames of a fragmented message.
5. Explain why a Pong reply must carry the **exact payload** of the Ping.
6. Distinguish protocol-level liveness from business readiness/health.
7. Know when Netty handles Ping automatically and why `dropPongFrames(false)` matters for heartbeats.
8. Choose where to place `WebSocketServerProtocolHandler` and the heartbeat handler in the pipeline.
9. Never send Ping before the WebSocket handshake completes.
10. Design the state machine: IDLE → WAITING_PONG → ALIVE/TIMED_OUT → CLOSED.
11. Use a nonce/challenge to ignore stray, late, or mismatched Pongs.
12. Bound outstanding Pings to one, as well as interval, timeout, and held resources.
13. Implement heartbeats using EventLoop scheduling without `Thread.sleep` or `Future.sync` in handlers.
14. Cancel scheduled tasks in `channelInactive` and `handlerRemoved`.
15. Maintain proper ownership of `PingWebSocketFrame`/`PongWebSocketFrame` and `ByteBuf`.
16. Distinguish silent close on an unresponsive peer from a normal close handshake.
17. Use `EmbeddedChannel.freezeTime`/`advanceTimeBy`/`runScheduledPendingTasks` to test Ping/Pong/timeouts.
18. Design metrics, alerts, proxy idle timeouts, and backoff reconnect strategies.
19. Recognize browser WebSocket API limitations, TLS, masking, rate limiting, and authentication.
20. Decide when an application needs a business heartbeat in addition to transport-level Ping/Pong.

## 2. Why Can a WebSocket "Look Alive" Even After the Peer Vanishes?

A TCP connection is an abstraction between two endpoints. The kernel may not detect a vanished peer unless traffic occurs that exposes the failure. When NATs, firewalls, or load balancers silently drop a session, the application can still see an `active` Channel while subsequent packets never reach the peer.

Several scenarios:

| Phenomenon | What can `Channel.isActive()` be? | Risk |
| --- | --- | --- |
| Client switches to another network | Remains `true` for a while | Server keeps the old session |
| Proxy closes idle mapping | Remains `true` without FIN/RST to server | Newly sent messages get no reply |
| Client process crashes | May receive close/reset quickly or slowly | Pending requests/notifications hang |
| EventLoop blocked for 20 seconds | Channel can stay active | Ping/Pong handled late despite healthy network |
| Peer reads TCP but application logic hangs | WebSocket stack may still reply Pong | Protocol alive while business logic is unready |
| TCP socket locally writable | Write future can succeed | Does not prove peer received/processed data |

**Timeout-based failure detectors make policy decisions**—they do not mathematically prove a peer is dead. Networks can lag, schedulers can stall, or a peer may be running yet fail to respond within the SLA.

### Three Different Questions

- **Is the socket/transport still usable?** TCP and Netty Channel lifecycle partly answer this.
- **Does the WebSocket endpoint still handle control frames?** Ping → matching Pong within deadline.
- **Is the business application doing work on time?** Requires request deadlines, application ACKs, or dedicated health checks.

Do not use a single signal to answer all three questions.

## 3. Ping/Pong Are WebSocket Control Frames

Per RFC 6455, the defined control frames are:

| Frame | Opcode | Purpose |
| --- | --- | --- |
| Close | `0x8` | Initiate/complete closing a WebSocket connection |
| Ping | `0x9` | Check responsiveness, keepalive |
| Pong | `0xA` | Reply to Ping or unsolicited one-way heartbeat |

Control frames have strict constraints:

- **FIN must equal 1**: control frames **must not be fragmented**.
- Payload length is **at most 125 bytes**, including Ping/Pong data.
- Control frames **may interleave** between fragments of a data message.
- Upon receiving Ping, an endpoint **must** send Pong unless it has already received Close; RFC recommends replying promptly.
- A Pong replying to Ping **must echo the identical application data** of the Ping, without changing encoding or bytes.
- Endpoints may send **unsolicited Pongs** (Pongs with no corresponding Ping); recipients **must not** reply with Pong to them.

### Example

```text
Client → Server: Ping payload = [0x01, 0x02, 0x03]
Server → Client: Pong payload = [0x01, 0x02, 0x03]
```

A Pong carrying `[0x03,0x02,0x01]` does not match the challenge and **must not complete** the outstanding heartbeat.

### Is an "Empty" Pong Valid?

Yes. A Ping with no payload can be answered by a Pong with no payload. However, if the application wants to correlate a specific Pong to a specific Ping and reject stale replies, **use a distinct challenge payload** rather than waiting for "any Pong."

## 4. Ping and Pong on the Wire: FIN, Opcode, Masking

A WebSocket frame header starts with FIN/RSV/opcode, MASK bit, payload length, and optional masking key. For small frames, payload length fits in the lower 7 bits of the second byte.

```text
Byte 0: FIN | RSV1 RSV2 RSV3 | opcode
Byte 1: MASK | payload length (7 bits)
[Extended length if needed, though control <=125]
[4-byte masking key if MASK=1]
[Payload bytes]
```

For a server → client Ping carrying 8 payload bytes (server does not mask):

```text
89 08 <8 payload bytes>
│  │
│  └─ MASK=0, payload length=8
└──── FIN=1, opcode=9 (Ping)
```

For a client → server Ping, **the client must mask the frame**:

```text
89 88 [4-byte masking key] [8 masked payload bytes]
│  │
│  └─ MASK=1, payload length=8
└──── FIN=1, opcode=9
```

Client WebSocket masking is **not encryption or authentication**. Servers send **unmasked** frames; TLS via `wss://` provides confidentiality/integrity per TLS configuration.

### Fragmented Control Frames Are Forbidden

A long Text/Binary message may use Continuation frames. Ping/Pong remain standalone frames with `FIN=1`, max 125 bytes; you cannot split a 200-byte Ping into multiple control fragments.

## 5. Ping/Pong Can Interleave Between Fragmented Messages

Suppose a client sends a large text message as:

```text
TextWebSocketFrame(FIN=false, "Hello ")
PingWebSocketFrame(FIN=true, 8-byte nonce)
ContinuationWebSocketFrame(FIN=true, "world")
```

The server must return Pong with the matching nonce **without waiting for the entire text message to finish**. If the WebSocket protocol only handled Ping after assembling the entire large message, heartbeat latency could spike and defeat the purpose of control frames.

### Netty Boundary

`WebSocketFrameAggregator` (if used) combines data frames per policy, while protocol control frames must still be processed per rule. Never write a custom decoder that "buffers all frames until the final FIN" while ignoring a Ping sitting mid-fragmented message.

## 6. When Is Sending Ping Allowed?

The RFC allows sending Ping **after the WebSocket connection is established** and before it closes. For a server using HTTP/1.1 Upgrade:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server
    C->>S: GET /ws + Upgrade: websocket
    S-->>C: HTTP 101 Switching Protocols
    Note over S: WebSocket handshake complete
    S-->>C: Ping(nonce=42)
    C-->>S: Pong(nonce=42)
    C->>S: Text/Binary data
    Note over S: Periodic Ping / response deadline
```

**Do not send Ping in `channelActive()`** of `NioSocketChannel`, because TCP active does not mean the HTTP Upgrade is complete. Sending WebSocket control bytes before the HTTP 101 response reaches a client still reading HTTP headers can cause the client to treat the connection as malformed.

### Start After Netty's Handshake Event

The server protocol handler provides:

```java
if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
    // HTTP Upgrade succeeded; now start the heartbeat.
}
```

The older `ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` may still appear, though Netty 4.1 APIs recommend the newer `HandshakeComplete` object for extra metadata. The demo below uses the newer type.

## 7. Netty Handles Ping Automatically, but Pong May Be Hidden

`WebSocketServerProtocolHandler` handles the HTTP handshake and control frames. In Netty 4.1's `WebSocketProtocolHandler` implementation:

- Receiving `PingWebSocketFrame` → retains payload and sends the corresponding `PongWebSocketFrame`.
- Receiving `PongWebSocketFrame` → may **drop** (not forward) it depending on configuration.
- `TextWebSocketFrame`/`BinaryWebSocketFrame` are passed down to the application handler.

Therefore, when placing a custom heartbeat **after** `WebSocketServerProtocolHandler`:

```java
WebSocketServerProtocolConfig config =
    WebSocketServerProtocolConfig.newBuilder()
        .websocketPath("/ws")
        .dropPongFrames(false) // VERY IMPORTANT
        .build();

ch.pipeline()
  .addLast("http", new HttpServerCodec())
  .addLast("aggregator", new HttpObjectAggregator(65536))
  .addLast("websocket", new WebSocketServerProtocolHandler(config))
  .addLast("heartbeat", new WsHeartbeatHandler())
  .addLast("business", new MyBusinessHandler());
```

If you omit `dropPongFrames(false)` in standard configurations, the protocol handler may consume the Pong before the custom handler ever sees it. Result: the client replies with a valid Pong, yet the server **triggers false timeouts**.

### Who Replies to Inbound Pings?

**Only one layer should do it.** When using `WebSocketServerProtocolHandler`, do not place a downstream handler that sends Pong for every Ping; the protocol handler already handles Ping. If you build a lower-level pipeline with only WebSocket frame encoder/decoder and **without** the protocol handler, then the application is responsible for replying Pong per RFC.

### Watch Out for Pipeline Order

A handler receiving `channelRead` ahead of `WebSocketServerProtocolHandler` can see Ping/Pong, but must respect ownership/forwarding; accidentally releasing the frame or swallowing the event prevents the protocol handler from replying Pong. The clearest teaching layout is **protocol handler first, heartbeat second**, with `dropPongFrames(false)`.

## 8. `IdleStateHandler` Helps Detect Idle, Not the Ping Protocol

`IdleStateHandler` emits `IdleStateEvent` based on Channel read/write activity. It neither creates `PingWebSocketFrame` nor validates Pong.

| Idle state | Event triggered when | Meaning |
| --- | --- | --- |
| `READER_IDLE` | No read for configured duration | No inbound data observed |
| `WRITER_IDLE` | No write for configured duration | No outbound writes observed |
| `ALL_IDLE` | Neither read nor write | No traffic observed by handler |

Example sending Ping only when there is no outbound traffic:

```java
ch.pipeline()
  .addLast("ws", new WebSocketServerProtocolHandler(config))
  .addLast("idle", new IdleStateHandler(0, 30, 0))
  .addLast("heartbeat", new WsIdleHeartbeatHandler());
```

In the custom handler's `userEventTriggered`, handle `IdleStateEvent` for `IdleState.WRITER_IDLE` and send Ping. If also enforcing a reader-idle policy, remember that inbound text frames and Pongs can both reset read-idle depending on where `IdleStateHandler` sits in the pipeline.

### Two Different Designs

- **Idle-triggered heartbeat:** Sends Ping when no writes occur for too long. Good for idle keepalive.
- **Periodic challenge heartbeat:** Sends Ping on a schedule, **even during active text/binary traffic**. Better when the goal is proving the peer still answers control frames.

If the server sends messages continuously, `WRITER_IDLE` may **never fire**. That is not a Netty bug, yet it means an idle-triggered heartbeat **does not verify Pong during heavy outbound traffic**. The demo uses a periodic challenge, while `IdleStateHandler` is explained as a complementary tool.

## 9. Do Not Equate Reader Idle with Missing Pong

If you install `ReadTimeoutHandler(60)` or `IdleStateHandler(60,0,0)`, any inbound data at the observed layer can reset the read-idle timer.

Example:

```text
t=0     Server sends Ping(42)
t=1     Client sends Text("hello"), sends no Pong
t=20    Client sends Binary(...)
t=40    Client sends Text("still here")
t=61    Still no Pong(42)
```

Relying solely on `READER_IDLE`, regular inbound data keeps the connection marked active. Yet the Ping challenge **was never answered**. If you need to detect Ping/Pong responsiveness, maintain a **per-challenge deadline**.

Conversely, an application might treat any valid authenticated traffic as sufficient liveness without needing separate Pings. Pick the policy based on requirements rather than turning every `READER_IDLE` into `ctx.close()` regardless of actual load/latency.

## 10. Single-Outstanding-Ping Heartbeat State Machine

A simple, verifiable state machine:

```mermaid
flowchart TD
    H["HTTP Upgrade succeeded"] --> R["READY: no Ping pending"]
    R --> T["Heartbeat interval tick"]
    T --> W["WAITING_PONG: generate nonce, send Ping, arm deadline"]
    W --> V{"Matching nonce Pong before deadline?"}
    V -->|Yes| A["ALIVE: cancel deadline, record RTT"]
    A --> R
    V -->|Wrong/unsolicited Pong| W
    V -->|Deadline expired or write failed| C["TIMEOUT / CLOSING"]
    C --> D["Close Channel, cancel timers, cleanup"]
    R -->|Channel inactive| D
    W -->|Channel inactive| D
```

### Key Invariants

1. No Ping before `HandshakeComplete`.
2. At most **one** Ping waiting for a Pong.
3. Each Ping has its own nonce; never let a late Pong satisfy a newer challenge.
4. Only a **matching Pong** within the deadline completes the liveness challenge.
5. If writing Ping fails, close the connection/record failure per policy.
6. If Pong times out, stop sending further Pings forever on the same connection.
7. Timers are cancelled on receiving matching Pong, Channel close, or handler removal.
8. All mutable state belongs to **one EventLoop**; no `synchronized` needed when adhering to thread confinement.
9. Once in a terminal state, old callbacks must not generate new Pings.
10. A Pong does not cancel business request deadlines for in-flight requests.

## 11. Building the Ping Payload with an 8-Byte Nonce

A 64-bit nonce/challenge is small enough to fit well within the control-frame payload (8 bytes vs. the 125-byte limit). Example:

```java
long nonce = ThreadLocalRandom.current().nextLong();

ByteBuf bytes = ctx.alloc().buffer(8);
bytes.writeLong(nonce);

ctx.writeAndFlush(new PingWebSocketFrame(bytes));
```

The replying Pong must contain **the same eight bytes**. On receipt:

```java
ByteBuf content = pong.content();

if (content.readableBytes() == 8 &&
    content.getLong(content.readerIndex()) == expectedNonce) {
    // Challenge matched.
}
```

Use `getLong` instead of `readLong` when there is no need to advance the reader index. Never decode the nonce using `toString(UTF_8)` because Ping/Pong payloads are **arbitrary binary**, not text.

### Nonce Does Not Replace Authentication

`ThreadLocalRandom` is suitable for generating a simple challenge and distinguishing late Pongs within a connection, **not a cryptographic auth secret**. If the threat model includes attackers able to forge traffic, use `wss://`, proper authentication, and replay protection; never rely on a 64-bit number as a login token.

## 12. Choosing the Interval and Response Deadline

An illustrative configuration:

| Parameter | Example value | Purpose |
| --- | --- | --- |
| Ping interval | 30 seconds | Issue a challenge roughly every 30 seconds |
| Pong timeout | 10 seconds | Time limit from send start to matching Pong |
| Outstanding Pings | 1 | Avoid memory/races and overlapping challenges |
| Payload | 8 bytes | Nonce for correlation |
| Max WebSocket frame payload | 64 KiB | Protect against huge data frames |
| Handshake timeout | 10 seconds | Do not hold incomplete Upgrade connections forever |
| Forced close after timeout | Immediate per demo policy | Prevent keeping "zombie" sockets |

These numbers **are not mandatory defaults of the RFC or Netty**. Measure p95/p99 RTT, GC/EventLoop lag, NAT/proxy idle timeouts, mobile network behavior, and battery impact before applying them.

### Two Time Bounds

- **Interval:** How often to initiate a new Ping while healthy.
- **Deadline:** How long a Ping may wait for Pong before action is taken.

Setting a 30-second interval with no deadline is **sending keepalives with no failure detection**.

## 13. When Does the Timeout Clock Start?

There are two policies:

1. Start the deadline when **enqueuing Ping into the outbound pipeline**; this also bounds cases where outbound is congested. This is the demo policy.
2. Start measuring Pong RTT after the Ping write future completes; this requires a **separate write timeout** for the earlier stage, otherwise a stalled write could wait forever.

Crucially, `ChannelFuture` write success **does not prove the peer received the Ping**—it is only a local Netty/transport milestone. If timing from the write callback, describe it as observed ACK/Pong time after local write rather than claiming it is pure peer latency.

### What If the EventLoop Stalls?

Timers and inbound events run on the EventLoop. If the EventLoop is blocked for 15 seconds, timeout callbacks and Pong callbacks can be delayed and observed ordering may shift. Use `System.nanoTime()` for monotonic wall-clock elapsed measurement and track EventLoop lag. A timeout is a policy decision based on a deadline, not absolute proof the peer died.

## 14. Complete Example: WsHeartbeatHandler with Nonce, Deadline, and Cleanup

**File:** `WsHeartbeatHandler.java`. This is a custom stateful handler per **each WebSocket Channel**, not annotated `@Sharable`. Place it **after** `WebSocketServerProtocolHandler` configured with `dropPongFrames(false)`.

Design: every 30 seconds send a Ping if none is waiting; if a matching Pong arrives within 10 seconds, record RTT and cancel the deadline; if the write fails or the deadline expires, close the Channel. Other inbound Ping/Pong frames are handled by the upstream WebSocket protocol handler.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class WsHeartbeatHandler
        extends ChannelInboundHandlerAdapter {

    private static final long INTERVAL_SECONDS = 30;
    private static final long PONG_TIMEOUT_SECONDS = 10;
    private static final long TIMEOUT_NANOS =
        TimeUnit.SECONDS.toNanos(PONG_TIMEOUT_SECONDS);

    private boolean upgraded;  // Only after WebSocket handshake.
    private boolean waiting;   // A Ping is awaiting a matching Pong.
    private boolean stopped;
    private long outstandingNonce;
    private long pingStartNanos;
    private long lastRttNanos = -1;

    private ScheduledFuture<?> periodicTask;
    private ScheduledFuture<?> timeoutTask;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete
                && !upgraded && !stopped) {
            upgraded = true;
            try {
                periodicTask = ctx.executor().scheduleAtFixedRate(
                    () -> tick(ctx),
                    INTERVAL_SECONDS,
                    INTERVAL_SECONDS,
                    TimeUnit.SECONDS);
            } catch (RejectedExecutionException rejected) {
                stopAndClose(ctx);
            }
        }

        // Let business/observability handlers continue seeing the event.
        ctx.fireUserEventTriggered(evt);
    }

    private void tick(ChannelHandlerContext ctx) {
        if (!upgraded || stopped || !ctx.channel().isActive()) {
            return;
        }
        if (waiting) {
            return; // Do not overlap Pings; deadline will decide.
        }

        long nonce = ThreadLocalRandom.current().nextLong();
        ByteBuf payload = ctx.alloc().buffer(Long.BYTES);
        payload.writeLong(nonce);

        waiting = true;
        outstandingNonce = nonce;
        pingStartNanos = System.nanoTime();

        try {
            timeoutTask = ctx.executor().schedule(() -> {
                if (waiting && !stopped &&
                        outstandingNonce == nonce) {
                    stopAndClose(ctx);
                }
            }, PONG_TIMEOUT_SECONDS, TimeUnit.SECONDS);
        } catch (RejectedExecutionException rejected) {
            // Payload not yet handed to Netty: we still own it.
            payload.release();
            stopAndClose(ctx);
            return;
        }

        // From here outbound Netty owns frame/payload.
        ChannelFuture write = ctx.writeAndFlush(
            new PingWebSocketFrame(payload));

        write.addListener((ChannelFutureListener) result -> {
            // Prevent an old write callback from closing after a valid Pong.
            if (!result.isSuccess() && waiting && !stopped &&
                    outstandingNonce == nonce) {
                stopAndClose(ctx);
            }
        });
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof PongWebSocketFrame) {
            try {
                receivePong(ctx, (PongWebSocketFrame) msg);
            } finally {
                // Terminal consumer of Pong; do not forward.
                ReferenceCountUtil.release(msg);
            }
            return;
        }

        // Transfer ownership of text/binary/other frames downstream.
        ctx.fireChannelRead(msg);
    }

    private void receivePong(ChannelHandlerContext ctx,
                             PongWebSocketFrame pong) {
        if (!upgraded || stopped || !waiting) {
            return; // Unsolicited/late Pong does not prove liveness.
        }

        ByteBuf content = pong.content();
        if (content.readableBytes() != Long.BYTES ||
                content.getLong(content.readerIndex()) !=
                    outstandingNonce) {
            return; // Stray payload: do not cancel timeout.
        }

        long elapsed = System.nanoTime() - pingStartNanos;
        if (elapsed >= TIMEOUT_NANOS) {
            // Deadline callback may be delayed by EventLoop stall.
            stopAndClose(ctx);
            return;
        }

        waiting = false;
        lastRttNanos = elapsed;
        cancelTimeout();
        // Metrics: heartbeat.rtt, heartbeat.matched_pong.
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    private void cleanup() {
        stopped = true;
        upgraded = false;
        waiting = false;
        cancelTimeout();
        if (periodicTask != null) {
            periodicTask.cancel(false);
            periodicTask = null;
        }
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        if (stopped) return;
        cleanup();
        // Peer unresponsive or local write failed:
        // close transport to stop holding a zombie session.
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        stopAndClose(ctx);
    }

    // For observation/testing when run on the owning EventLoop.
    public boolean isWaitingForPong() {
        return waiting;
    }

    public long lastRttNanos() {
        return lastRttNanos;
    }
}
```

### Guarantees of This Example

1. Does not start scheduled tasks when the socket merely becomes active; waits for `HandshakeComplete`.
2. One Channel gets one handler/state; never shared across Channels.
3. At most one Ping outstanding.
4. Ping payload is 8 bytes; compared intact rather than accepting arbitrary Pongs.
5. Each challenge has a 10-second timeout; never hangs forever on a silent peer.
6. Outbound Ping uses a fresh `ByteBuf`; never manually released after handing off to Netty.
7. Inbound Pong is consumed and released exactly once.
8. Non-Pong frames are forwarded rather than accidentally swallowing text/binary data.
9. Timeout and periodic tasks are cancelled in `channelInactive` and `handlerRemoved`.
10. No `Thread.sleep`, `sync`, or blocking I/O on the EventLoop.

### Known Limitations

- `System.nanoTime()` measures from when Ping is enqueued, not a packet-capture RTT.
- The code closes the Channel directly on timeout. Production may log a reason, emit a Close frame with a bounded deadline, and then force-close; never wait indefinitely for a close handshake with an unresponsive peer.
- No adaptive timeouts/jitter, multi-region network policies, or application-level readiness probes.
- `scheduleAtFixedRate` is simple, yet can produce back-to-back runs after a long EventLoop stall; production may prefer one-shot rescheduling with jitter/lag awareness.
- `isWaitingForPong()`/`lastRttNanos()` **must not be called arbitrarily from foreign threads**; for production metrics, publish a thread-safe snapshot or query on the EventLoop.
- If the application must close via a proper close handshake, coordinate with `WebSocketServerProtocolHandler` and the bounded force-close timeout of your Netty version.

## 15. Why Use ChannelInboundHandlerAdapter Instead of SimpleChannelInboundHandler Here?

`ChannelInboundHandlerAdapter` lets the heartbeat handler explicitly **consume only Pong**:

```java
if (msg instanceof PongWebSocketFrame) {
    try {
        handlePong((PongWebSocketFrame) msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
    return;
}
ctx.fireChannelRead(msg);
```

If using `SimpleChannelInboundHandler<WebSocketFrame>` and forgetting to forward `TextWebSocketFrame`/`BinaryWebSocketFrame` with `retain()`, the handler would auto-release and **swallow every business message**.

### When Is SimpleChannelInboundHandler Suitable?

A terminal handler handling only `PongWebSocketFrame` can use `SimpleChannelInboundHandler<PongWebSocketFrame>`; other `WebSocketFrame` subclasses are forwarded automatically when the type does not match. Still, for an example meant to show ownership explicitly on each branch, `ChannelInboundHandlerAdapter` is easier to audit.

### Why Copy/Retain When Processing Asynchronously?

Inbound `PongWebSocketFrame.content()` is reference-counted. If logging/metrics run off the EventLoop, copy primitive values `long nonce` and RTT rather than passing the `ByteBuf` to a worker without proper `retain()`/release lifecycle handling.

## 16. Wiring the Heartbeat into a Netty 4.1 WebSocket Server

**File:** `WsHeartbeatServer.java`. The server serves `ws://127.0.0.1:8080/ws`, receives text and echoes it back; protocol Ping/Pong is handled by Netty while the application tracks matching Pongs. Java 8+ and Netty 4.1.x.

```java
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
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WsHeartbeatServer {

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            WebSocketServerProtocolConfig wsConfig =
                WebSocketServerProtocolConfig.newBuilder()
                    .websocketPath("/ws")
                    .dropPongFrames(false)
                    .maxFramePayloadLength(64 * 1024)
                    .handshakeTimeoutMillis(10_000)
                    .build();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("http", new HttpServerCodec())
                          .addLast("httpAggregator",
                              new HttpObjectAggregator(65536))
                          .addLast("websocket",
                              new WebSocketServerProtocolHandler(wsConfig))
                          .addLast("heartbeat",
                              new WsHeartbeatHandler())
                          .addLast("business", new EchoHandler());
                    }
                });

            Channel server = bootstrap.bind(8080)
                .sync() // Main thread, not EventLoop.
                .channel();

            System.out.println("WebSocket ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<WebSocketFrame> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    WebSocketFrame frame) {
            if (frame instanceof TextWebSocketFrame) {
                String text = ((TextWebSocketFrame) frame).text();
                ctx.writeAndFlush(new TextWebSocketFrame(text))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
            // Example provides no binary application protocol.
            // Base handler auto-releases inbound frame.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Checking the Inbound Path

```text
TCP bytes
  → HttpServerCodec
  → HttpObjectAggregator (for HTTP Upgrade request)
  → WebSocketServerProtocolHandler
       ├─ HTTP Upgrade/Close
       ├─ Ping: auto-Pong with matching payload
       └─ Pong: forwarded because dropPongFrames(false)
  → WsHeartbeatHandler
       ├─ matching Pong: cancel timer
       └─ Text/Binary: forward
  → EchoHandler
```

### Checking the Outbound Path

`ctx.writeAndFlush(new PingWebSocketFrame(...))` from the heartbeat traverses outbound handlers backward up the pipeline, gets encoded by the WebSocket encoder/transport, and is sent. Do not write raw bytes `89 08` into a `ByteBuf` body when the WebSocket codec is already present.

### Limitations of the Demo Server

This is a `ws://` server for localhost/testing. For Internet production, use `wss://` with `SslHandler`, authentication/origin policies, per-user limits, session/queue management, and Ping-flood protection. The text echo demo does not implement a business message protocol, authorization, broadcasting, or persistence.

## 17. Testing with a Client: Ping/Pong May Be Handled Under the Hood by the WebSocket Library

To connect and test, you can use any RFC 6455-compliant WebSocket client. For instance, in a browser:

```javascript
const ws = new WebSocket("ws://127.0.0.1:8080/ws");

ws.onopen = () => ws.send("hello");
ws.onmessage = event => console.log("message:", event.data);
ws.onclose = event => console.log("closed:", event.code, event.reason);
ws.onerror = error => console.error("websocket error", error);
```

The standard browser WebSocket API **does not expose methods to send/receive Ping/Pong control frames directly to JavaScript**. The browser's WebSocket stack handles protocol control frames automatically, so JS never sees an `onpong` event.

To test challenge contents byte-for-byte, use a Netty client / WebSocket library with a low-level Ping/Pong API or an integration fixture that controls control frames.

### What If the Server Receives No Pong Even Though the Browser Works?

Check `dropPongFrames(false)` and pipeline order. A WebSocket library may reply with a compliant Pong, yet the custom Netty heartbeat handler misses it because the protocol layer dropped it upstream. Do not jump to concluding the browser failed to respond.

## 18. Netty Clients Also Have Ping/Pong, but a Different Handshake Event

With Netty's `WebSocketClientProtocolHandler`, the client can also run a challenge heartbeat. However:

- The client protocol handler emits `WebSocketClientProtocolHandler.ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
- To allow a downstream custom handler to receive Pongs, configure `WebSocketClientProtocolConfig.newBuilder().dropPongFrames(false)`.
- Outbound client control frames **must be masked** per RFC; Netty's WebSocket encoder handles this when configured in the client role.
- The client must not send Ping before the upgrade handshake succeeds.
- `wss://` requires proper SNI, hostname verification, and TLS trust policy.

Client pseudocode:

```java
WebSocketClientProtocolConfig wsConfig =
    WebSocketClientProtocolConfig.newBuilder()
        .webSocketUri("wss://example.net/ws")
        .dropPongFrames(false)
        .build();

pipeline.addLast("wsClient",
    new WebSocketClientProtocolHandler(wsConfig));
pipeline.addLast("heartbeat", new ClientHeartbeatHandler());
```

`ClientHeartbeatHandler` is an application component implemented similarly to the server handler, except listening for the **client handshake event**; do not reuse `WsHeartbeatHandler` from Section 14 verbatim since it waits for `WebSocketServerProtocolHandler.HandshakeComplete`.

## 19. Matching Pong: Late, Unsolicited, and Duplicate

Three types of Pongs must be distinguished:

```text
Ping(101) → Pong(101)       Matches current challenge.
Ping(102) → Pong(101)       Stale Pong; does not complete challenge 102.
No Ping sent → Pong(7)      Unsolicited Pong; proves no challenge.
```

A Pong with a random or empty payload is not inherently a protocol violation, because the RFC allows unsolicited Pongs. However, **it is not proof** that the current challenge was answered.

### Why Keep Only One Outstanding Ping?

The RFC allows multiple Pings, and a peer may reply only to the **most recent Ping** if multiple earlier Pings remain unanswered. If a client sends multiple challenges and demands a Pong for every single one, it can falsely time out even though the peer obeys the RFC.

Hence, a single outstanding Ping with a clear deadline is a simple model that avoids overlapping challenges and reduces state skew. If the application deliberately sends another Ping, redefine the deadline/matching for the new challenge rather than treating a missing old Pong as a mandatory failure.

### Replay/Challenge Collision

A 64-bit nonce has a tiny collision probability, though non-zero; do not rely on it as a system-wide identity. In production, also match against a local **connection/session generation** so stale callbacks cannot affect a new Channel after reconnect.

## 20. When to Send a Close Frame vs. Closing TCP Immediately?

WebSocket defines the **Close control frame** and close handshake. For graceful shutdown when the peer is still responsive, normally:

1. Stop generating new business messages.
2. Send `CloseWebSocketFrame` with an appropriate code/reason.
3. Wait for the peer's Close reply within a **bounded deadline**.
4. Close TCP/TLS transport and clean up resources.

If the peer has **failed to return a Pong** for many seconds or the local write is stalled, waiting indefinitely for a close handshake is pointless. The demo calls `ctx.close()` directly to avoid zombie sessions. You can use `forceCloseTimeoutMillis` in Netty's protocol config or a corresponding application shutdown policy so sockets are never held forever.

### Close Codes Do Not Replace Business Errors

`1000 NORMAL_CLOSURE` is normal termination; `1001 GOING_AWAY` fits server restarts/away events. Codes like `1006` are **reserved/not to be sent** in a Close frame, though the WebSocket API can report them to the application upon abnormal transport closure.

Never emit a Close control frame with an invalid status code just to report "Pong timeout." In metrics, record an internal reason such as `heartbeat_timeout` and how the transport terminated rather than relying solely on the WebSocket close code.

## 21. Heartbeat Timeout Differs from TCP Keepalive and Application ACK

| Mechanism | Layer | What does it detect? | What does it NOT prove? |
| --- | --- | --- | --- |
| TCP keepalive | OS/TCP | Peer TCP/socket still answers per transport policy | WebSocket handler/business logic is healthy |
| WebSocket Ping/Pong | WebSocket protocol | WebSocket endpoint processes control frames | Business request completed |
| `IdleStateHandler` | Netty event timing | No read/write observed by handler | Peer is definitely dead |
| Application `{"type":"PING"}` | Business protocol | Client/server app event loop can process messages | Network/DB/transactions are always healthy |
| Request/response ACK | Business protocol | Specific contract satisfied | Future operations will succeed |

TCP keepalive typically relies on OS defaults with long intervals unsuitable for 10–30 second SLAs. WebSocket Ping/Pong is portable across WebSocket implementations, yet does not replace TLS, auth, or business health checks.

### If You Need to Prove Database/Service Dependencies Are Healthy

Add an **application heartbeat** processed by the business handler:

```json
{"type":"PING","requestId":"r-1234"}
{"type":"PONG","requestId":"r-1234","status":"ready"}
```

This is a **`TextWebSocketFrame` containing JSON defined by the application protocol**, not an RFC Ping/Pong control frame. Business PONG may be delayed by queues, authentication, or workers, giving semantics better suited for assessing application readiness.

## 22. WebSocket Heartbeats Across Proxies, Load Balancers, and NATs

Real network path:

```text
Mobile/Browser WebSocket
   ↕
NAT / firewall
   ↕
Reverse proxy / load balancer
   ↕
Netty WebSocket backend
```

Intermediary layers may enforce their own **idle timeouts** and do not always send TCP FIN/RST to every side when dropping a connection.

### How to Choose the Ping Interval?

- Check the actual proxy/LB idle timeouts.
- Pick a Ping interval shorter than the idle threshold, with safety margin.
- Set Pong timeout based on tail RTT and EventLoop/GC pauses.
- Consider battery/bandwidth on mobile clients.
- With millions of connections, add jitter to Ping schedules so peers do not fire simultaneously.
- Check proxy keepalive features and agree on which side sends Ping to avoid redundant heartbeats.

For example, with a 60-second proxy idle timeout, a 30-second Ping interval works well in many environments, yet **there is no universal guarantee**: some proxies count traffic only in one direction, enforce other limits, or drop long-lived connections regardless of traffic.

### Recovery Time

Setting the timeout too low causes false positives and reconnect storms. Measure and balance **time to detect an unresponsive peer** against **false timeout rate** under load.

## 23. Backpressure: Pings Must Not Trigger Write Storms

A single Ping carries only 8 payload bytes, yet across 200,000 active connections, one Ping every 30 seconds still produces roughly 6,667 Pings/second—before counting HTTP/TCP/TLS overhead and Pong replies.

Considerations:

- Never allow multiple outstanding Pings per Channel.
- Cap connections per user/IP/tenant.
- Monitor `Channel.isWritable()`, write queues, and `WRITE_BUFFER_WATER_MARK`.
- If outbound is congested, enforce a write deadline or close the connection per policy; never queue Pings unboundedly.
- Do not schedule a new `ScheduledFuture` on every tick if the prior challenge is still pending.
- Clean up timers on `channelInactive` to prevent task retention.
- Size EventLoopGroups and monitoring properly; never share a stateful handler across multiple Channels.
- Avoid other blocking handlers: a stalled EventLoop degrades heartbeats for every Channel on that loop.

### `isWritable()` Is Not a Liveness Check

`isWritable()` only reflects Netty's outbound buffer state; it does not prove the peer received Pong. Conversely, a temporarily non-writable Channel does not mean the peer is dead; it may just be experiencing normal backpressure. Timeout policies must distinguish causes and metrics.

## 24. EventLoop Stalls, GC Pauses, and False Timeouts

Heartbeats rely on timers inside the EventLoop. If the EventLoop is blocked by:

- `Thread.sleep` in a handler;
- Blocking JDBC/HTTP calls;
- Huge JSON parses;
- Unoffloaded crypto/CPU-heavy work;
- Long stop-the-world GC pauses;
- Worker queue contention;

then Ping sends, Pong receives, and timeout callbacks can all be delayed. As a result, the system may drop thousands of healthy connections because it could not process Pongs on time.

### How to Reduce False Timeouts

1. Measure `eventloop.lag` separately.
2. Offload blocking/CPU-heavy tasks to a proper bounded executor.
3. Choose deadlines based on p99 RTT plus scheduler pause budget.
4. Never set timeouts shorter than reasonable environment pause times.
5. If EventLoop lag spikes, increase observability before blaming "dead clients."
6. Only use adaptive deadlines for specialized workloads; never turn timeouts into infinite waits.

**Unavoidable reality:** If the EventLoop is blocked, the heartbeat handler itself cannot run on time. Monitoring must observe both network and runtime health.

## 25. JUnit EmbeddedChannel: Simulating Time to Test Ping/Pong

`EmbeddedChannel` runs handlers in memory. Netty 4.1 provides `freezeTime()`, `advanceTimeBy(duration, unit)`, and `runScheduledPendingTasks()` to drive scheduled tasks without calling `Thread.sleep(30000)`.

We test `WsHeartbeatHandler` in isolation by firing the handshake event directly rather than performing a real HTTP Upgrade. Since `WebSocketServerProtocolHandler` is not in this test, test Pongs are injected straight into the heartbeat handler; integration tests with the real pipeline verify `dropPongFrames(false)`.

**File:** `WsHeartbeatHandlerTest.java`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class WsHeartbeatHandlerTest {

    private static void handshake(EmbeddedChannel ch) {
        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws", new DefaultHttpHeaders(), null));
    }

    @Test
    void matchingPongCancelsDeadline() {
        WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
        EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
        ch.freezeTime();

        try {
            handshake(ch);
            ch.advanceTimeBy(30, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            PingWebSocketFrame ping = ch.readOutbound();
            assertNotNull(ping);
            assertEquals(8, ping.content().readableBytes());
            assertTrue(heartbeat.isWaitingForPong());

            // Test owns outbound Ping after readOutbound().
            ByteBuf echo = ping.content().copy();
            ping.release();

            // Simulate peer returning Pong with identical payload.
            ch.writeInbound(new PongWebSocketFrame(echo));
            assertFalse(heartbeat.isWaitingForPong());
            assertTrue(ch.isActive());

            // Advance past 10s of prior Ping; deadline was cancelled.
            ch.advanceTimeBy(10, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            assertTrue(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void noPongClosesChannelAfterDeadline() {
        WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
        EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
        ch.freezeTime();

        try {
            handshake(ch);
            ch.advanceTimeBy(30, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            PingWebSocketFrame ping = ch.readOutbound();
            assertNotNull(ping);
            ping.release();

            assertTrue(ch.isActive());
            ch.advanceTimeBy(10, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            assertFalse(ch.isActive());
            assertFalse(heartbeat.isWaitingForPong());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### Why Doesn't the Test Take 40 Seconds?

`advanceTimeBy` shifts the **clock of `EmbeddedEventLoop`**, and `runScheduledPendingTasks()` executes tasks whose time has come. Hence the test does not wait in real time. `System.nanoTime()` inside the handler remains the real monotonic clock for elapsed measurement, while the deadline closure in the test is triggered by the virtual scheduler.

### Asynchronous Note

`EmbeddedChannel` outbound `ChannelFuture`s normally succeed immediately in tests; on real TCP, writes can wait or fail. Therefore supplement with integration tests covering write stalls, TCP close, TLS, and large outbound buffers. `EmbeddedChannel` does not simulate kernel sockets or proxies.

## 26. Testing Wrong-Nonce Pong, Unsolicited Pong, and Cleanup

Extending the same test class; verify that uncorrelated Pongs **do not** cancel the timeout.

```java
@Test
void wrongPongDoesNotProveLiveness() {
    WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
    EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
    ch.freezeTime();

    try {
        // Unsolicited Pong before handshake must not arm timers.
        ByteBuf unsolicited = ch.alloc().buffer(8).writeLong(123);
        ch.writeInbound(new PongWebSocketFrame(unsolicited));
        assertNull(ch.readInbound());

        handshake(ch);
        ch.advanceTimeBy(30, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();

        PingWebSocketFrame ping = ch.readOutbound();
        assertNotNull(ping);
        long token = ping.content().getLong(
            ping.content().readerIndex());
        ping.release();

        // Ensure payload differs from sent token.
        ByteBuf wrong = ch.alloc().buffer(8).writeLong(token ^ 1L);
        ch.writeInbound(new PongWebSocketFrame(wrong));

        assertTrue(heartbeat.isWaitingForPong());

        ch.advanceTimeBy(10, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}

@Test
void noPingBeforeHandshakeAndNoTimerAfterClose() {
    WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
    EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
    ch.freezeTime();

    try {
        ch.advanceTimeBy(60, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertNull(ch.readOutbound()); // Not yet WebSocket handshake.

        handshake(ch);
        ch.close(); // Cancel periodic task and outstanding state.

        ch.advanceTimeBy(120, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertNull(ch.readOutbound());
        assertFalse(heartbeat.isWaitingForPong());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

**Important:** `finishAndReleaseAll()` must be called inside `finally` to release any Ping/Pong/`ByteBuf` remaining in `EmbeddedChannel` queues. These tests do not prove the server protocol handler forwarded Pong—that requires a real pipeline test with `dropPongFrames(false)`.

## 27. Testing HTTP Upgrade, Masking, and Real Control Frames

An integration test should open a TCP/WebSocket connection via a Netty client or real WebSocket library rather than only injecting `PongWebSocketFrame` objects:

| Scenario | Setup | Expected result |
| --- | --- | --- |
| HTTP Upgrade succeeds | GET /ws + Upgrade | Heartbeat starts **after** 101 |
| No Upgrade | Regular HTTP request | No WebSocket Ping sent on HTTP |
| Client auto-replies Pong | Standard RFC 6455 client | Server receives matching Pong with `dropPongFrames(false)` |
| Ping from client | Client sends 8-byte Ping | Netty auto-sends Pong with identical payload |
| Unsolicited Pong | Client sends Pong without Ping | Does not complete outstanding challenge |
| Wrong-payload Pong | Flip one byte | Does not cancel deadline |
| Late Pong | Delay past deadline | Connection times out per policy |
| No Ping response | Drop Pong | Channel closes after timeout |
| Continuous text traffic | Non-stop outbound writes | Periodic challenge still operates |
| Fragmented text + interleaved Ping | Split data message | Pong handled promptly |
| Masked client Ping | Client → server | Valid RFC masking |
| Unmasked server Ping | Server → client | Client decodes normally |
| 126-byte control frame | Malformed frame | Protocol decoder rejects |
| `FIN=0` control frame | Fragmented control | Protocol decoder rejects |
| Channel closes mid-timeout | TCP close before deadline | Tasks cancelled, no leaks |
| WebSocket Close handshake | Peer sends Close | No further Pings generated |
| TLS `wss://` | ALPN/TLS policy, auth | Do not use heartbeat instead of verification |
| Proxy idle timeout | LB closes idle connection | Heartbeat/cleanup/reconnect behave properly |
| EventLoop stall | Controlled block in load test | Observe lag/false positives |
| Ping flood | Client floods Pings | Bounded resources/rate policy |
| 10,000 idle connections | Load test | No abnormal CPU/memory spikes |

When testing masking, never enable `allowMaskMismatch` or relax strict validation just to make tests "pass"; production must comply with RFC 6455.

## 28. Liveness Checks and Application Timeouts Do Not Replace Each Other

A WebSocket server may have healthy heartbeats while a business request hangs:

```text
t=0  Client sends SUBSCRIBE /prices
t=1  Server parses, backend stream unready
t=2  Server sends Ping → client replies Pong
t=12 Client still has no price data
t=32 Ping/Pong keeps succeeding
```

Heartbeats only prove the WebSocket stack can respond. They **do not** solve:

- Request acknowledgments;
- Business backpressure;
- Command deadlines;
- Authorization/session refresh;
- Exactly-once delivery;
- Business data consistency;
- Commits/persistence;
- Re-subscription/replay after reconnect.

Each business request needs its own correlation ID, promise/deadline, and retry/idempotency policy. Upon reconnecting, the application must resume/reconcile subscriptions and data per protocol; a new Pong does not "resurrect" requests from an old Channel.

## 29. Reconnecting After a Heartbeat Timeout

When server or client closes a WebSocket due to a liveness timeout, reconnecting is a **brand-new procedure**:

1. Stop sending on the old Channel and fail pending tasks.
2. Clean up request promises, retained `ByteBuf`s, timeout tasks, and per-session state.
3. Close the socket/TLS and remove the connection from the registry.
4. Establish a new connection using exponential backoff with jitter.
5. Re-authenticate/negotiate the session; do not assume the old context is still valid.
6. Replay/resubscribe using idempotency and last-processed sequence if the protocol supports it.
7. Assign a new connection generation; ignore callbacks/ACKs from the old session.
8. Monitor reconnect rates to avoid retry storms.

### Do Not Reconnect in a Tight Loop

```java
// WRONG on the EventLoop:
while (!connected) {
    bootstrap.connect(remote).sync();
}
```

Use scheduled reconnects with bounded attempts/deadlines, never blocking the EventLoop. Network loss for a group of mobile users can cause thousands of clients to reconnect at once; jitter protects the system from a thundering herd.

## 30. Security: Ping/Pong Still Needs TLS, Authentication, and Quotas

Ping/Pong has no built-in authentication beyond the existing transport/session. In untrusted environments:

- Use `wss://` and validate certificates/hostnames on the client;
- Enforce authentication/origin/cookie/session per handshake policy;
- Cap active sessions per principal/IP;
- Validate WebSocket control frame payload length ≤ 125 and role-appropriate masking;
- Prevent peers from flooding Pings to make the server emit Pongs continuously;
- Never put sensitive data into Ping payloads; use small nonces instead of tokens;
- Rate-limit logs for invalid/unsolicited Pongs to prevent log flooding;
- If application heartbeats carry auth data, verify it inside the business handler;
- Never treat Pong payloads as authorization proof;
- Clean up revoked/expired session state rather than letting a connection with healthy Pongs bypass auth policy.

### Browser Keepalive Limitations

The browser WebSocket API does not give JavaScript control over native Ping/Pong; web apps need app-level heartbeats over text/binary messages if JS itself must verify response deadlines. The server can still send native Pings and rely on the browser's WebSocket stack to reply Pong per RFC.

## 31. Metrics and Alerting

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| `ws.connection.active` | Active WebSocket Channel count | Abnormal growth, missing cleanup |
| `ws.handshake.duration` | Upgrade duration | Increases from auth/proxy/load |
| `ws.ping.sent` | Outbound Ping frames | Mismatch with schedule/active count |
| `ws.pong.matched` | Matching Pongs | Drop in match rate |
| `ws.pong.unexpected` | Wrong/late/unsolicited Pongs | Protocol bug, late callbacks, abuse |
| `ws.heartbeat.timeout` | Deadline expired without Pong | Network, EventLoop lag, backpressure |
| `ws.heartbeat.rtt` | Elapsed from Ping enqueue to Pong | Rising p99 |
| `ws.channel.write_failure` | Outbound frame write failures | Slow clients/network/close |
| `ws.channel.inactive` | Connection closures | Breakdown by reason/close path |
| `ws.eventloop.lag` | Scheduler delay | Distinguish false timeouts |
| `ws.reconnect.attempt` | Reconnects per session | Storm after deploy/outage |
| `ws.outbound.pending_bytes` | Queued bytes | Backpressure |
| `ws.app.request.timeout` | Business timeouts | Can occur even when Pongs are healthy |

### Avoid High Cardinality

Never attach raw nonces, user IDs, IPs, or Channel IDs as unbounded metric labels. Place controlled IDs only in traces/logs with redaction and sampling. RTT metrics should be segmented by datacenter/network class where sufficient data exists, rather than relying solely on a global average.

## 32. Troubleshooting by Symptom

**Symptom: browser receives messages normally, yet server keeps closing after 10 seconds waiting for Pong.** Check `dropPongFrames(false)`, placement of the heartbeat handler after the protocol handler, and whether the handshake event reached the custom handler.

**Symptom: server sends Ping before HTTP 101; client reports handshake error.** You started the timer in `channelActive` instead of `HandshakeComplete`.

**Symptom: heartbeats succeed, yet subscriptions receive no data.** The WebSocket protocol is alive, while the business dependency or subscription processor may be failing; separate application-level status/timeouts are needed.

**Symptom: mass timeouts during CPU/GC spikes.** Inspect EventLoop lag, blocking handlers, and overly tight timer deadlines before blaming the network.

**Symptom: Pongs occasionally fail to match.** Check nonce payload, `ByteBuf` `readerIndex`, duplicate/late Pongs, handler order, and whether two heartbeat implementations are both sending Pings.

**Symptom: many `ScheduledFuture`s remain after disconnect.** Check `channelInactive`/`handlerRemoved`, cancel both periodic and outstanding deadline tasks, and stop retaining closed Channels in registries.

**Symptom: server generates continuous Pongs when a client floods Pings.** Enforce per-connection/global rate limits, strict decoder config, authentication, and abuse monitoring.

**Symptom: client reconnects and sees responses from the previous session.** Use explicit generation/session IDs, fail pending work on the old Channel, and reject callbacks/ACKs from old sessions on new requests.

## 33. Common Mistakes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| `Channel.isActive() == true` means peer is healthy | Kernel may not have detected peer loss yet | Matching Pong within deadline |
| TCP write future success = peer received Ping | Only local write semantics | Wait for matching Pong |
| Starting Ping in `channelActive` | TCP has not upgraded HTTP yet | Wait for WebSocket handshake complete |
| Omitting `dropPongFrames(false)` | Protocol handler may swallow Pong | Forward Pong to custom handler |
| Replying Pong when protocol handler already does | Causes duplicate control replies | Let exactly one layer handle it |
| Sending Pings continuously while waiting | Multiple outstanding challenges/races | Keep only one challenge |
| Accepting any Pong as success | Unsolicited/late Pongs can fool check | Match nonce payload |
| Relying only on `WRITER_IDLE` for liveness | Continuous outbound prevents Pings | Use periodic challenge when needed |
| Relying only on `READER_IDLE` to verify Pong | Text traffic masks missing Pongs | Enforce per-challenge deadline |
| Sending Ping payload >125 bytes | Violates RFC 6455 | Cap control payloads |
| Fragmenting Ping/Pong | Violates control-frame FIN rule | Single frame with `FIN=1` |
| Using String to match binary nonces | Encoding alters bytes | `ByteBuf.getLong`/byte comparison |
| Sending unmasked client Ping | Violates RFC role | Use Netty client encoder properly |
| Masking server frames | Violates RFC role | Servers must not mask |
| Treating masking as encryption | Does not protect payload confidentiality | Use TLS `wss://` |
| Releasing outbound Ping ByteBuf right after write | Double release/use-after-release | Transfer ownership to Netty |
| Holding inbound Pong ByteBuf past callback | Dangling reference | Copy/retain with cleanup |
| `SimpleChannelInboundHandler<WebSocketFrame>` swallows data | Matched frame auto-releases | Forward with retain or use adapter |
| Timeout task not cancelled after Pong | Falsely closes healthy Channel | Cancel deadline |
| Forgetting to cancel periodic task after close | Leaks/retries on dead Channel | Clean up on inactive/removed |
| Treating Pong timeout as absolute proof peer died | Network/runtime causes false positives | Metrics/RTT/lag-aware policy |
| Healthy heartbeat = healthy business logic | Only proves control-frame response | App-level health and request SLAs |
| Calling `Thread.sleep` in EventLoop | Blocks all Channels in the group | Use scheduled tasks |
| Reusing stateful handler across Channels | Mixes nonces/timers | One instance per Channel |
| Not rate-limiting peer Pings | Amplification/CPU overhead | Rate limits/abuse policy |
| Missing retry jitter | Reconnect storm | Exponential backoff + jitter |
| Testing only with `Thread.sleep(30000)` | Slow/flaky CI | `EmbeddedChannel.advanceTimeBy` |
| Treating EmbeddedChannel as proxy/TLS test | No real network | Write integration tests |

## 34. Hands-On Exercises

### Exercise A — Draw the State Machine

Diagram the states `NOT_UPGRADED`, `READY`, `WAITING_PONG`, `CLOSING`, and `CLOSED`. Clearly mark events for handshake success, interval tick, matching Pong, unexpected Pong, timeout, and Channel inactive.

### Exercise B — Explain Ping/Pong on the Wire

Given a server → client Ping with an 8-byte nonce, write the first two header bytes; compare with the equivalent client → server frame with `MASK=1` and a 4-byte masking key. Explain why masking does not replace TLS.

### Exercise C — Test dropPongFrames

Toggle `dropPongFrames(false)` in the full pipeline of `WsHeartbeatServer`. Using a compliant client, observe whether the handler receives Pong and measure the false-timeout rate.

### Exercise D — Single Outstanding Challenge

Simulate a 5-second interval and a 20-second timeout. Run three consecutive ticks with no Pong; verify only one Ping goes outbound. Explain why overlapping Pings can break when a peer replies only to the latest Ping.

### Exercise E — Nonce and Late Pong

Send Ping A, receive matching Pong A, then send Ping B. Inject Pong A again before Pong B arrives. Prove that timeout B is cancelled only upon receiving the exact B.

### Exercise F — EventLoop Stall

Run a bounded load test where one handler slows down the EventLoop; measure heartbeat RTT and lag. Fix the blocking code with a bounded worker executor and compare false timeouts.

### Exercise G — Keepalive Across a Proxy

Simulate a 45-second proxy idle timeout; test Ping intervals of 60, 30, and 15 seconds. Analyze overhead, mapping retention, and choose a suitable margin.

### Exercise H — Application Heartbeat

Design JSON messages `APP_PING(requestId)`/`APP_PONG(requestId,ready)` with a business deadline. Compare detecting "client JS event loop is still responsive" against native WebSocket Ping/Pong.

### Exercise I — Graceful Close

During a service deploy: stop new business messages, send Close 1001, wait for a bounded close handshake, force-close silent peers, and clean up periodic/timeout tasks. Distinguish graceful close from heartbeat timeout.

### Exercise J — Reconnect/Backoff

Simulate 5,000 clients timing out simultaneously. Design exponential backoff + jitter, max concurrent reconnects, and session generations to prevent stale callbacks and traffic spikes.

### Exercise K — ByteBuf Ownership

With a pipeline containing the protocol handler, heartbeat adapter, and text handler, identify who owns/releases inbound Pong, outbound Ping, inbound Text, and outbound Text. Prove there are no double releases using `EmbeddedChannel.finishAndReleaseAll()` and the leak detector in integration tests.

### Self-Assessment Questions

1. What are the Ping and Pong opcodes in WebSocket?
2. Can control frames be fragmented?
3. What is the maximum Ping/Pong payload in bytes?
4. Can Ping and Pong interleave within a fragmented text message?
5. Which data must a Pong replying to a Ping preserve?
6. Are unsolicited Pongs valid?
7. Must an endpoint reply Pong to an unsolicited Pong?
8. Why is `Channel.isActive()` not enough to prove liveness?
9. Why not send Ping in `channelActive` before the HTTP Upgrade?
10. How do you know the server WebSocket handshake completed in Netty?
11. Does `WebSocketServerProtocolHandler` auto-reply Pong upon receiving Ping?
12. What is the effect of `dropPongFrames(false)`?
13. Why keep only one outstanding Ping in the demo?
14. How do you distinguish a matching Pong from a late Pong?
15. Does `IdleStateHandler` automatically send a WebSocket Ping?
16. Does `WRITER_IDLE` fire if the server sends text every second?
17. Does `READER_IDLE` prove a Ping has not received a Pong?
18. How do heartbeat interval and Pong timeout differ?
19. Does `ChannelFuture` Ping write success mean the peer read it?
20. When Pong times out, what must the code clean up?
21. Why must `PongWebSocketFrame.content()` not be passed to a worker without retaining?
22. Does browser JavaScript have a native WebSocket Ping API?
23. How does TCP keepalive differ from WebSocket heartbeats?
24. Does a WebSocket Pong prove the database is ready?
25. Why is TLS still required even though Ping/Pong carries a nonce?
26. Must client → server WebSocket Pings be masked?
27. Which metrics help distinguish network loss from EventLoop lag?
28. Why does `advanceTimeBy` test timeouts faster than sleeping?
29. On reconnect, do old pending requests automatically run on the new Channel?
30. Why must a heartbeat handler not be `@Sharable` if it holds per-Channel state?

## 35. Takeaway

**WebSocket Ping/Pong is a protocol-level liveness check, not an application ACK.** Per RFC 6455, Ping is opcode `0x9`, Pong is opcode `0xA`, control frames have `FIN=1` and payload ≤ 125 bytes, and a replying Pong must contain the exact Ping payload. Unsolicited Pongs are valid, so never treat every Pong as an ACK for the pending challenge.

In Netty 4.1, `WebSocketServerProtocolHandler` handles Ping automatically; to let a custom handler **downstream** of it observe Pong, configure `dropPongFrames(false)`. Start the heartbeat after `HandshakeComplete`, keep **one Ping outstanding**, match nonces, and enforce an explicit timeout. On timeout or `channelInactive`, stop schedulers, fail related work, release `ByteBuf`s, and close the Channel per policy without blocking the EventLoop.

`IdleStateHandler` emits idle events but does not replace Ping/Pong matching. A connection with healthy Pongs can still have broken business logic, so request deadlines and application health must be designed separately. Test the state machine with `EmbeddedChannel` using simulated time, then verify in real environments across WebSocket clients, TLS, proxies, load balancers, NATs, and fault injection.

## 36. References

- RFC 6455 — The WebSocket Protocol, Section 5.5 Control Frames and Sections 5.5.2–5.5.3 Ping/Pong: https://www.rfc-editor.org/rfc/rfc6455.html
- Netty 4.1 `WebSocketServerProtocolHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html
- Netty 4.1 `WebSocketServerProtocolConfig`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html
- Netty 4.1 `WebSocketClientProtocolConfig`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolConfig.html
- Netty 4.1 `PingWebSocketFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/PingWebSocketFrame.html
- Netty 4.1 `PongWebSocketFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/PongWebSocketFrame.html
- Netty 4.1 `IdleStateHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Netty 4.1 `EmbeddedChannel` (`freezeTime`/`advanceTimeBy`): https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html
- Netty 4.1 source `WebSocketProtocolHandler` (Ping/Pong mechanism): https://netty.io/4.1/xref/io/netty/handler/codec/http/websocketx/WebSocketProtocolHandler.html

Examples use the **Netty 4.1.x** API family. Before production deployment, lock dependency versions, verify control-frame behavior and TLS/authentication settings, set resource quotas, monitor EventLoop lag, and run integration tests under realistic network conditions. This lesson is training material and does not replace dedicated STEP 6 specialist QA or security review processes.
