# Detecting Half-Open Connections and Network Loss

## 1. Why Can a TCP Connection Look Alive?

In long-running Netty applications—especially TCP clients/servers, gateways, IoT devices, or mobile connections—it is possible for **one side to keep a `Channel` in an active state while the network path or the remote peer is no longer functioning**. For example:

- A laptop loses Wi-Fi, a phone switches from Wi-Fi to 4G, or a router loses power without sending a TCP close signal.
- NAT/firewalls drop mappings for an idle connection; both processes retain their stale TCP state.
- The server suddenly loses network connectivity; the client receives neither a `FIN` nor an `RST` packet.
- The remote application hangs and stops replying while its machine's TCP stack remains alive.

When one side still believes a connection exists while the other has lost state, it is commonly called a **half-open / stale TCP connection** in the context of disconnect detection. This must be distinguished from **TCP half-close**, a *valid* state where one side has closed only its send direction with `FIN` while still able to receive data on the other direction. Netty offers `ChannelOption.ALLOW_HALF_CLOSURE` for protocols that genuinely need to handle half-close.

Calling:

```java
channel.isActive()
```

only reports the state **observed locally by Netty and the OS**. It is not a check that the remote peer recently responded. Similarly, a successful write `ChannelFuture` only confirms the write operation was processed by Netty/transport according to the operation's semantics; it **does not prove the remote application received and processed the message**.

### How to Recognize These Situations

| Symptom | Typical Netty Signal | Sufficient to Conclude Remote Is Active? |
| --- | --- | --- |
| Peer closes TCP normally with `FIN` | `channelInactive()`; with half-closure enabled, an input-shutdown event may fire | Detects state change when packet arrives |
| Peer sends `RST` or local socket errors | `exceptionCaught()` and/or `channelInactive()` depending on case | Indicates the connection broke; not proactive detection |
| Silent network drop, device powered off, NAT expired | No events may fire for a long time | **No**; requires timeouts or check exchanges |
| No application data | `IdleStateEvent` if `IdleStateHandler` is used | Only means no activity in the measured window, not necessarily network failure |
| Sends heartbeat and receives matching reply on time | Application verifies `PING/PONG` itself | Confirms peer processed the heartbeat recently |

To detect a half-open connection early, applications commonly combine **idle detection + verified heartbeats + timeouts + controlled reconnects**.

## 2. Three Levels of "Aliveness" to Distinguish

1. **Local TCP state:** the socket is not closed, so `Channel.isActive()` can still be `true`.
2. **Data exchange capability:** sending a probe request and receiving a valid response within an acceptable deadline.
3. **Business responsiveness:** the partner can process real requests, reach databases, or access required dependencies.

A heartbeat proves the second level at the moment the response arrives. It **does not prove** the entire business system is healthy. For example, the server's EventLoop can reply `PONG` quickly while a worker accessing the database is hung. If SLAs require business readiness, add timeouts and health checks at the business layer.

## 3. TCP and Netty Timeout Mechanisms

| Mechanism | Purpose | Limitation to Remember |
| --- | --- | --- |
| `ChannelOption.SO_KEEPALIVE` | Enables kernel-managed TCP keepalive | Default OS intervals can be very long; does not replace app heartbeats |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Limits time to **establish** a TCP connection | Does not detect network loss after connection succeeds |
| `IdleStateHandler` | Fires events when there is no inbound, outbound, or either activity for a period | Only emits events; **does not auto-close** the channel by default |
| `ReadTimeoutHandler` | Detects prolonged lack of read data and closes the connection | Suitable when the protocol promises periodic inbound data |
| `WriteTimeoutHandler` | Bounds how long a write operation can remain incomplete | Does not confirm the peer read or replied |
| Request/heartbeat timeout | Requires a reply matching request ID/nonce before deadline | Must be defined and handled in the protocol itself |
| OS TCP retransmission timeout | Detects some un-ACKed send failures after multiple retries | Timing depends on OS/network; cannot be precisely controlled via `isActive()` |

`IdleStateHandler` accepts reader, writer, and all-idle intervals:

```java
pipeline.addLast("idle",
    new IdleStateHandler(45, 15, 0, TimeUnit.SECONDS));
```

In this example:

- `READER_IDLE`: 45 seconds without data reaching the handler; the application may treat the connection as unverified for too long.
- `WRITER_IDLE`: 15 seconds without observed write operations; the application may emit `PING`.
- `ALL_IDLE`: set to `0`, so this event type is disabled.

Timers measure against the **event stream that `IdleStateHandler` actually observes**. Placed after a frame decoder, it tracks decoded messages; placed before, bytes of an incomplete frame can still refresh read activity. Furthermore, `IdleStateEvent` can fire repeatedly while idleness continues; design idempotent handling logic.

```mermaid
sequenceDiagram
    participant C as Netty client
    participant N as Network / NAT
    participant S as Netty server
    C->>N: TCP ESTABLISHED
    N->>S: Normal data exchange
    Note over N,S: Link silently severed
    Note over C: Channel may still report isActive() == true
    C->>N: PING id=42
    Note over C: No PONG id=42 received before deadline
    C->>C: close() and channelInactive()
    C->>C: Backoff + jitter then reconnect
```

## 4. Designing Heartbeats Properly

Example simple probe protocol over TCP:

```text
PING 42\n
PONG 42\n
```

In this protocol, each message is a UTF-8 line terminated by a newline character. The number `42` is the **ID of the probe**; only a `PONG` with the matching ID counts as confirmation for the pending `PING`.

Design decisions:

1. After 15 seconds without writing, send **at most one pending `PING`**. Do not burst multiple PINGs while waiting for PONG.
2. Set a 10-second deadline from when PING is sent; if no PONG with the matching ID arrives, close the connection and trigger recovery.
3. If no decoded message is received for 45 seconds, close the connection even if the application keeps sending outbound data and `WRITER_IDLE` does not occur.
4. If the peer sends `PING`, reply `PONG` with the exact same ID. Both sides must agree on the protocol; implementing PING only on the client without server support causes self-inflicted timeouts.
5. Use a dedicated deadline for **valid responses**: relying solely on reader idle can be stretched out by unrelated data, wrong-ID heartbeats, or background traffic.

The values 15/10/45 seconds are **illustrative**. Real systems must choose values based on p95/p99 RTT, GC/CPU pauses, NAT behavior, device battery, traffic frequency, and SLAs. Too short a timeout easily drops healthy connections during transient network congestion.

## 5. Netty 4.1 Example: Client Detecting Network Loss and Reconnecting

The example below uses `NioSocketChannel`, `IdleStateHandler`, and `PING/PONG` heartbeats; when a heartbeat expires or the socket closes, the client attempts to reconnect with exponential backoff and jitter. It reuses one `EventLoopGroup` and one `Bootstrap` across reconnection attempts.

**Server requirement:** The server must support the line protocol and reply `PONG n` to `PING n`. If your system uses length-fields, protobuf, MQTT, or WebSocket, keep the same principle while swapping in the appropriate frame decoder and message types.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RecoveringClient {
    private final EventLoopGroup ioGroup = new NioEventLoopGroup(1);
    private final Bootstrap bootstrap = new Bootstrap();
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final String host;
    private final int port;
    private int failedAttempts; // updated only inside EventLoop callbacks
    private volatile Channel currentChannel;
    private volatile ScheduledFuture<?> reconnectTimer;

    public RecoveringClient(String host, int port) {
        this.host = host;
        this.port = port;

        bootstrap.group(ioGroup)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .option(ChannelOption.SO_KEEPALIVE, true)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast("frame",
                        new LineBasedFrameDecoder(1024));
                    ch.pipeline().addLast("decode",
                        new StringDecoder(StandardCharsets.UTF_8));

                    // Reader idle based on decoded lines.
                    ch.pipeline().addLast("idle",
                        new IdleStateHandler(45, 15, 0, TimeUnit.SECONDS));

                    // When writing String, encoder converts to UTF-8 bytes;
                    // callers below append '\n' themselves.
                    ch.pipeline().addLast("encode",
                        new StringEncoder(StandardCharsets.UTF_8));
                    ch.pipeline().addLast("heartbeat", new HeartbeatHandler());
                    ch.pipeline().addLast("application",
                        new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String msg) {
                                System.out.println("Application data: " + msg);
                            }
                        });
                }
            });
    }

    public void start() {
        connect();
    }

    private void connect() {
        if (!running.get()) {
            return;
        }

        bootstrap.connect(host, port).addListener(
            (ChannelFutureListener) future -> {
                if (!running.get()) {
                    if (future.isSuccess()) {
                        future.channel().close();
                    }
                    return;
                }

                if (future.isSuccess()) {
                    currentChannel = future.channel();
                    failedAttempts = 0;
                    System.out.println("Connected: " + currentChannel.remoteAddress());

                    // Register a single place to schedule reconnect when channel closes.
                    future.channel().closeFuture().addListener(
                        (ChannelFutureListener) closed -> {
                            currentChannel = null;
                            scheduleReconnect();
                        });
                } else {
                    System.err.println("Connect failed: " + future.cause());
                    scheduleReconnect();
                }
            });
    }

    private void scheduleReconnect() {
        if (!running.get() || ioGroup.isShuttingDown()) {
            return;
        }

        // 1 s, 2 s, 4 s, ... max 30 s; 50-100% jitter.
        int step = Math.min(failedAttempts, 5);
        failedAttempts = Math.min(failedAttempts + 1, 5);
        long baseMs = Math.min(30_000L, 1_000L << step);
        long delayMs = ThreadLocalRandom.current()
            .nextLong(baseMs / 2, baseMs + 1);

        System.out.println("Reconnect after " + delayMs + " ms");
        reconnectTimer = ioGroup.next().schedule(
            this::connect, delayMs, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        running.set(false); // prevent any new reconnects
        ScheduledFuture<?> timer = reconnectTimer;
        if (timer != null) {
            timer.cancel(false);
        }
        Channel ch = currentChannel;
        if (ch != null) {
            ch.close();
        }
        // Call stop() only from management/main thread, never block EventLoop.
        ioGroup.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) throws IOException {
        RecoveringClient client = new RecoveringClient("127.0.0.1", 9000);
        try {
            client.start();
            System.out.println("Press Enter to stop.");
            System.in.read(); // blocks main thread, not EventLoop
        } finally {
            client.stop();
        }
    }

    private static final class HeartbeatHandler
            extends ChannelInboundHandlerAdapter {
        private long nextId;
        private long waitingForId = -1;
        private ScheduledFuture<?> pongDeadline;

        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent) {
                IdleState state = ((IdleStateEvent) evt).state();
                if (state == IdleState.WRITER_IDLE) {
                    if (waitingForId == -1) {
                        sendPing(ctx);
                    }
                    return;
                }
                if (state == IdleState.READER_IDLE) {
                    System.err.println("No inbound frames for 45 s");
                    ctx.close();
                    return;
                }
            }
            ctx.fireUserEventTriggered(evt);
        }

        private void sendPing(ChannelHandlerContext ctx) {
            final long id = ++nextId;
            waitingForId = id;
            pongDeadline = ctx.executor().schedule(() -> {
                if (waitingForId == id) {
                    System.err.println("PONG timeout for id=" + id);
                    ctx.close();
                }
            }, 10, TimeUnit.SECONDS);

            // Successful write does not prove peer received; must wait for PONG.
            ctx.writeAndFlush("PING " + id + "\n")
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        future.channel().close();
                    }
                });
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof String)) {
                ctx.fireChannelRead(msg);
                return;
            }

            String line = (String) msg;
            if (line.startsWith("PING ")) {
                String id = line.substring(5);
                if (!id.matches("[0-9]{1,18}")) {
                    ctx.close();
                    return;
                }
                ctx.writeAndFlush("PONG " + id + "\n");
                return;
            }
            if (line.startsWith("PONG ")) {
                String id = line.substring(5);
                if (waitingForId != -1
                        && id.equals(Long.toString(waitingForId))) {
                    waitingForId = -1;
                    if (pongDeadline != null) {
                        pongDeadline.cancel(false);
                        pongDeadline = null;
                    }
                }
                // Wrong-ID PONG does not confirm the pending heartbeat.
                return;
            }

            // Forward business message to the next handler.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (pongDeadline != null) {
                pongDeadline.cancel(false);
                pongDeadline = null;
            }
            waitingForId = -1;
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel error: " + cause);
            ctx.close();
        }
    }
}
```

Key details of the example:

- **Per-connection handler:** Each time a new channel is created, `ChannelInitializer` creates a fresh `HeartbeatHandler`. `waitingForId` and `pongDeadline` are per-connection state, preventing a PONG from an old connection from mixing with a new one.
- **Serialized on the executor:** `userEventTriggered()`, `channelRead()`, the deadline, and write listeners of the handler are all dispatched on the channel's executor in this setup. No `Thread.sleep()` on the EventLoop.
- **Encoder order:** `ctx.writeAndFlush("PING ...\n")` from `HeartbeatHandler` travels backward outbound through `StringEncoder` and `IdleStateHandler` before hitting the socket. `LineBasedFrameDecoder` only processes inbound data and strips newlines.
- **Meaningful close:** The timeout timer calls `ctx.close()`; the channel's `closeFuture` is then where reconnect is scheduled. Heartbeat logic **does not** call `connect()` directly, avoiding duplicate connection attempts.
- **Jitter:** Many clients may lose connectivity at the same time. Randomized backoff reduces the risk of all reconnecting simultaneously and causing a load spike.
- **Intentional stop:** `stop()` sets `running=false` before closing the channel; the close callback will not initiate a new connection.

This snippet is a minimal connection example and does not include authentication, TLS, session state persistence, offline outbound queuing, or delivery guarantees. Those must be designed per application protocol.

## 6. Error-Handling Flow

```mermaid
flowchart TD
    A["TCP connect succeeds"] --> B["Monitor idle + read frames"]
    B --> C{"Received FIN/RST<br/>or socket error?"}
    C -->|Yes| G["Close / channelInactive"]
    C -->|No| D{"15 s without write?"}
    D -->|Yes| E["Send PING with ID;<br/>set 10 s deadline"]
    D -->|No| B
    E --> F{"Matching-ID PONG<br/>before deadline?"}
    F -->|Yes| B
    F -->|No| G
    B --> H{"45 s without<br/>inbound frame?"}
    H -->|Yes| G
    G --> I{"Application still running?"}
    I -->|Yes| J["Backoff + jitter"] --> K["reconnect"] --> A
    I -->|No| L["Shutdown EventLoopGroup"]
```

In real execution, these checks run concurrently; the diagram illustrates decision branches rather than a fixed sequential execution order. A write error can close the connection immediately, before the PONG deadline expires.

## 7. Recovery After Detecting Disconnection

**A new TCP connection does not continue the old TCP session.** Upon reconnecting, session-dependent state must be reconsidered:

| Concern | Handling Rule |
| --- | --- |
| Old socket closed | Do not continue writing to the old channel; all sends must check the current channel |
| Auth/TLS | Re-run handshake and appropriate authentication; never send sensitive data before completion |
| Request without response | Do not assume failed or succeeded: the peer may have processed it while the ACK/response was lost |
| Business retry | Use a request ID or idempotency key; bound retry count and avoid duplicate transactions |
| Subscriptions or streams | Re-establish subscriptions and cursors/offsets when supported by the protocol |
| Offline queue | Bound item count and retention duration; avoid unbounded buffering in RAM |
| Reconnect load | Backoff, jitter, concurrency caps; never loop `connect().sync()` on the EventLoop |

Especially for payments, orders, or resource-creation commands, **disconnecting does not tell you whether the previous request was executed**. For example, after `POST/CREATE`, the peer may have written to the database right before the network dropped. Retries should rely on idempotency keys and transaction status lookups rather than unconditional resending.

Applications must also separate transient errors (network drops, server restarts) from errors requiring intervention (wrong credentials, misconfigured TLS, incompatible protocol versions). Reconnect policies should stop or back off sharply on unrecoverable errors.

## 8. Guarding Against False Positives and Resource Exhaustion

Heartbeats are deadline-based checks, introducing a trade-off between **detection speed** and **sensitivity to transient glitches**:

- If the EventLoop is blocked by synchronous JDBC, `Thread.sleep()`, or heavy CPU work, both heartbeats and timers will lag. Before blaming the network, measure event-loop lag and move blocking work to an appropriate executor.
- GC pauses, packet loss, fluctuating mobile networks, or server overload can delay PONGs. Monitor RTT and timeout rates before tightening timeouts.
- When `AUTO_READ` is disabled for backpressure, the handler may not see PONGs even though bytes arrived at the socket; heartbeat design and read throttling must align.
- Arbitrary data must not be treated as a valid PONG. Only a reply with the right ID, on the right channel, matching protocol semantics confirms connection health. On untrusted links, heartbeats must reside inside an authenticated protocol layer.
- Do not emit PINGs unboundedly: accumulating timeouts and futures can grow memory. Cancel deadlines on PONG receipt, channel close, and application shutdown.
- With TLS, place `SslHandler` properly in the pipeline so heartbeats are also encrypted; TLS itself does not create application heartbeats. With WebSocket, consider protocol `PingWebSocketFrame/PongWebSocketFrame` instead of custom text messages.

Tune OS-level keepalive or advanced socket options only when you understand the deployment platform, permissions, and operational requirements. Kernel keepalive is useful as a supplementary layer, but usually cannot satisfy multi-second detection SLAs.

## 9. Scenario-Based Testing

A solid test suite should independently verify **clean TCP close**, **silent packet loss**, and **application-layer unresponsiveness**:

| Scenario | Expectation |
| --- | --- |
| Server closes socket normally | Client receives `channelInactive()` and schedules reconnect |
| Server not listening on port | Connect fails with error/timeout; retry schedule uses backoff and jitter, no busy-loop |
| Blackhole network (drops packets, sends no RST) | `isActive()` may remain true for a while; heartbeat hits deadline and closes |
| Server receives PING but sends no PONG | Write success is not treated as liveness; timeout closes connection |
| Server returns PONG with wrong ID | Does not clear pending PING deadline |
| PONG with matching ID arrives before deadline | Cancels timer, keeps connection, continues monitoring |
| 100 clients lose connectivity simultaneously | Reconnect timestamps are spread out, avoiding a synchronized spike |
| `stop()` called while waiting to retry | Cancels retry, closes channel, releases EventLoopGroup |

`EmbeddedChannel` is useful for testing `IdleStateEvent` dispatch, `PING/PONG` handling, and message forwarding. You can fire an event directly in a test:

```java
// channel is an EmbeddedChannel configured with the appropriate handlers.
channel.pipeline().fireUserEventTriggered(IdleStateEvent.WRITER_IDLE_STATE_EVENT);
channel.runPendingTasks();
```

That snippet only demonstrates **triggering the event**; it does not prove a 15-second timeout or real network failure. To test timers, use appropriate time-control mechanisms or deterministic integration tests; to test blackholes/NATs, use a controlled-network integration environment. Never use arbitrary `Thread.sleep()` on an EventLoop to simulate stalls.

Useful diagnostic metrics: active channel count, `channelInactive` by observed cause, PINGs sent, on-time PONG rate, heartbeat p95/p99 RTT, timeouts, reconnect count, offline duration, unconfirmed requests, event-loop lag, and outbound queue size. Include correlation IDs in logs while keeping tokens and sensitive data out of logs.

## 10. Self-Assessment Questions

1. Why does `Channel.isActive() == true` not prove the other side is still active?
2. Distinguish a half-open TCP connection caused by network loss from an intentional TCP half-close using `FIN`.
3. How does `IdleStateHandler` differ from `ReadTimeoutHandler`? Which mechanism closes the socket automatically?
4. Why must you wait for a `PONG` with the matching ID even after `writeAndFlush()` succeeds?
5. If a device switches networks repeatedly, how should retries and offline queue limits be designed?
6. After reconnecting, why cannot an order-creation command without a response be retried blindly?

**Key takeaway:** Netty handles local connection events efficiently, but when the network drops silently, the application must **proactively verify liveness with acknowledged heartbeats and timeouts**. Once a connection is deemed unusable, close the channel, recover via backed-off retries, and restore business state according to explicit delivery rules.
