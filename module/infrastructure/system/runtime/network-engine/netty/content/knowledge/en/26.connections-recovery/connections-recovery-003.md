# How Heartbeat Differs from TCP Keepalive at the Protocol Layer

## 1. Why Does an Open TCP Connection Not Mean the Application Is Alive?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients/servers with Netty, handling EventLoop, Channel, pipelines, codecs, and safe connection operations. A particularly important problem when deploying long-running systems is **detecting connections that have lost their ability to serve in order to recover in time**.

Imagine a client holding a TCP connection to a server to receive order updates. A network cable is unplugged, a network switch fails, or a firewall silently clears the connection state. The client may still see `channel.isActive() == true` for some time. In another case, the server still sends TCP ACKs, yet its business worker is stuck, leaving the application unresponsive to requests. No single signal at the TCP layer guarantees that the service on the other side is processing properly.

Two mechanisms commonly mentioned for failure detection are:

- **TCP keepalive:** the operating system sends probes at the TCP layer and processes ACKs to evaluate the reachability of the **transport connection** while idle.
- **Application heartbeat:** the application protocol defines check messages, such as `PING 42` and `PONG 42`, to confirm the other side **processed the message at the application layer**.

They complement each other and should be chosen based on failure detection requirements, traffic overhead, NAT/proxy environments, and business characteristics.

## 2. Where Does TCP Keepalive Operate?

TCP keepalive is a feature of the **kernel's TCP stack**. When the `SO_KEEPALIVE` socket option is enabled, the operating system can send a series of probes after the connection has had no relevant TCP activity for a period of time. If no response arrives after the configured attempts, the OS considers the path unusable and reports an error/closes the connection via its own mechanism.

In Netty, TCP socket configuration typically uses:

~~~java
// TCP Client:
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_KEEPALIVE, true);

// TCP Server: configured on accepted socket Channels.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.SO_KEEPALIVE, true);
~~~

This is an **illustrative configuration snippet**, assuming the EventLoopGroups are already initialized and other handlers/bootstrap options will be added. `SO_KEEPALIVE` has no meaning for UDP because UDP has no TCP connection to probe.

Points to understand:

1. Netty only requests enabling the feature on the socket; the **kernel** decides the wait time, probe interval, and retry count. Default parameters vary by operating system and can often be as long as hours, so never assume enabling `SO_KEEPALIVE` will detect failures within seconds.
2. Certain TCP keepalive parameters can be tuned at the OS level or via transport/OS-specific socket options. Not all such options share a portable API in Netty.
3. TCP ACKs for probes are answered by the TCP stack; **the application server does not necessarily read requests or run business handlers**. A process with an open socket whose EventLoop or business logic is stuck may still not be marked as failed by TCP keepalive.
4. TCP keepalive does not replace tracking request/response timeouts and does not prove business data has been committed.
5. When there is steady TCP traffic, keepalive usually does not emit probes because the connection is not "idle" enough; this may not match the need to check business processing progress.

In addition to keepalive, TCP can also detect certain failures through send results, retransmission timeouts, FIN/RST, or socket errors. Even so, a "blackholed" link while idle can still take a long time to detect without network activity or an additional check mechanism.

## 3. Where Does Application Heartbeat Operate?

**Application heartbeat** is a protocol convention: both sides exchange signals periodically or when idle. For example, a simple line protocol specifies:

~~~text
Client --> Server: PING 42
Server --> Client: PONG 42
~~~

The server must **receive, decode, and process** `PING` in the application pipeline before producing `PONG`. The client only accepts a `PONG` whose code `42` matches the pending check. On TLS connections, these heartbeat messages are normally transmitted inside the encrypted application stream.

~~~mermaid
sequenceDiagram
    participant CA as Client application
    participant CK as Client TCP stack
    participant SK as Server TCP stack
    participant SA as Server application
    CA->>SA: PING 42 (application payload)
    SA-->>CA: PONG 42 (application processes and replies)
    Note over CK,SK: TCP keepalive handled by kernel
    CK->>SK: TCP keepalive probe
    SK-->>CK: TCP ACK
    Note over SK,SA: TCP ACK does not require business handler to run
~~~

Heartbeats can help:

- Detect when the application side stops responding to the protocol, even if the TCP connection has not reported closed.
- Proactively generate traffic across NAT paths or load balancers with idle timeouts, provided **that exact connection path** is being monitored. Heartbeats should not be treated as a guarantee that NAT will never drop a connection.
- Measure RTT at the application layer, pinpoint when signal loss occurred, and trigger reconnects/health state transitions per policy.
- Supplement liveness checking when the OS TCP keepalive cycle is too long.

However, a `PONG` only proves that the component answering the heartbeat was operational enough to send a reply at that moment; it **does not prove** that the database is healthy, an order has finished processing, or downstream business systems are ready. If readiness or business correctness is needed, design dedicated health checks or business-acknowledged requests.

## 4. Comparison of the Two Mechanisms

| Criterion | TCP keepalive | Application heartbeat |
|---|---|---|
| Operating layer | TCP transport, handled by kernel | Application/protocol layer |
| How to enable | `SO_KEEPALIVE` socket option, OS parameters | Define PING/PONG, timers, timeouts, state |
| Who generates the reply | Opposite TCP stack sends ACK | Application protocol logic sends PONG/ACK |
| Detects hung application while kernel still ACKs | Unreliable | Possible, if the heartbeat processing path is also affected |
| Detection speed | Depends on OS config; can be very slow | Tunable to SLA and load characteristics |
| Overhead | Small probes at TCP layer when idle | Framing, decode/encode, handler processing, timers |
| Dependency on application protocol type | Needs no payload awareness | Must allocate room in protocol and handle at both ends |
| Measures application RTT? | Does not directly provide app PING/PONG measurement | Can be measured from sending PING to valid PONG |
| Traverses proxy/termination | Only checks each individual physical TCP connection | Can test the corresponding application path; must know if proxy auto-replies to heartbeats |
| Applicable to UDP | No | Custom heartbeat possible over UDP, paired with timeouts and packet loss handling |

**Illustrative scenario:** a client sends a heartbeat every 20 seconds with a 10-second `PONG` timeout; when no response arrives, the client considers the session unhealthy and closes the connection to initiate recovery. This is an example policy, not a universal tuning. On mobile networks, battery-saving devices, or systems with long pauses, these thresholds could cause many false detections.

## 5. Netty IdleStateHandler: Detects Idleness, Does Not Ping Automatically

`IdleStateHandler` is a Netty handler that detects when a Channel has had no **read**, **write**, or both activities for a period of time. It fires `IdleStateEvent` through `userEventTriggered`.

~~~java
pipeline.addLast("idle", new IdleStateHandler(
    45,  // reader idle: 45 seconds without inbound read
    20,  // writer idle: 20 seconds without outbound write
    0,   // disable all-idle
    TimeUnit.SECONDS
));
pipeline.addLast("heartbeat", new HeartbeatHandler());
~~~

`IdleStateHandler` **does not automatically generate PING, validate PONG, or reconnect**. The application must decide what action to take when `IdleStateEvent` arrives. Brief illustrative snippet:

~~~java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt instanceof IdleStateEvent) {
        IdleState state = ((IdleStateEvent) evt).state();
        if (state == IdleState.WRITER_IDLE) {
            // Application can initiate a PING check here.
            // Send only if no heartbeat is already pending.
        } else if (state == IdleState.READER_IDLE) {
            // No inbound read; check heartbeat state
            // and timeout policy before deciding to close.
        }
    }
    super.userEventTriggered(ctx, evt);
}
~~~

Reading an inbound frame is not synonymous with receiving a PONG: the server may continuously send unrelated data, preventing `READER_IDLE` from firing even though the PING handling path is broken. Conversely, a connection sending data in only one direction can hit `READER_IDLE` at the threshold even while the write direction is active. `WRITER_IDLE` also will not trigger when outbound writes happen steadily. Therefore, **if you need to verify that a specific PING attempt was answered, use a correlation ID and a deadline for that specific attempt**.

Where `IdleStateHandler` is placed in the pipeline determines which context's activity it observes. When codecs, TLS, and other handlers coexist, choose a logical position and test whether the expected frame types actually pass through the observation point.

## 6. Example Implementation of Application-Layer Heartbeat in Netty

The example below uses a line-based TCP protocol where `PING <id>\n` and `PONG <id>\n` are **application frames**. In a real system, use the codec matching your protocol (binary frames, WebSocket, HTTP/2, etc.). The example does not assume outbound traffic proves the server is processing requests, so it uses a **periodic PING schedule** and a **per-PING deadline**, independent of `WRITER_IDLE`.

Rules:

1. Each Channel has **one** `HeartbeatHandler` and its own `pendingId` state; the handler is not marked `@Sharable`.
2. Every 20 seconds, attempt to send PING; if the previous PING has no PONG yet, do not create a new PING.
3. After the PING write succeeds on Netty's side, start a 10-second PONG deadline.
4. When receiving a PONG with the matching ID, cancel the timeout. Old or mismatched PONGs must not "revive" the session.
5. Timers run on the Channel's EventLoop—no `Thread.sleep`, `Future.get`, or blocking I/O.
6. When the Channel becomes inactive, cancel remaining tasks to avoid leaks and late callbacks.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Create one HeartbeatHandler instance per connection.
final class HeartbeatHandler extends SimpleChannelInboundHandler<String> {
    private static final int PERIOD_SECONDS = 20;
    private static final int PONG_TIMEOUT_SECONDS = 10;

    private long sequence = 0;
    private long pendingId = -1;
    private ScheduledFuture<?> periodicTask;
    private ScheduledFuture<?> deadlineTask;

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        periodicTask = ctx.executor().scheduleWithFixedDelay(
            () -> sendPingIfReady(ctx),
            PERIOD_SECONDS,
            PERIOD_SECONDS,
            TimeUnit.SECONDS
        );
        super.channelActive(ctx);
    }

    private void sendPingIfReady(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive() || pendingId != -1) {
            return;
        }

        final long id = ++sequence;
        pendingId = id;

        ctx.writeAndFlush("PING " + id + "\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                    return;
                }
                // Write completed at Netty transport; this does not
                // guarantee the peer has read the frame.
                if (pendingId == id && ctx.channel().isActive()) {
                    deadlineTask = ctx.executor().schedule(() -> {
                        if (pendingId == id && ctx.channel().isActive()) {
                            // Timed out without PONG of matching ID.
                            ctx.close();
                        }
                    }, PONG_TIMEOUT_SECONDS, TimeUnit.SECONDS);
                }
            });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String frame) {
        if (frame.startsWith("PING ")) {
            long id = parsePositiveId(frame.substring(5));
            if (id <= 0) {
                ctx.close(); // Malformed heartbeat frame.
                return;
            }
            ctx.writeAndFlush("PONG " + id + "\n");
            return;
        }

        if (frame.startsWith("PONG ")) {
            long id = parsePositiveId(frame.substring(5));
            if (id <= 0) {
                ctx.close();
                return;
            }
            if (id == pendingId) {
                pendingId = -1;
                if (deadlineTask != null) {
                    deadlineTask.cancel(false);
                    deadlineTask = null;
                }
            }
            // Out-of-sync / non-matching PONG ID is ignored.
            return;
        }

        // Business frame: forward to downstream handler.
        // String is immutable, not a reference-counted ByteBuf.
        ctx.fireChannelRead(frame);
    }

    private static long parsePositiveId(String raw) {
        try {
            return Long.parseLong(raw);
        } catch (NumberFormatException invalid) {
            return -1;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        if (periodicTask != null) {
            periodicTask.cancel(false);
            periodicTask = null;
        }
        if (deadlineTask != null) {
            deadlineTask.cancel(false);
            deadlineTask = null;
        }
        pendingId = -1;
        super.channelInactive(ctx);
    }
}
~~~

Simple TCP pipeline configuration to read matching UTF-8 lines:

~~~java
pipeline.addLast(new LineBasedFrameDecoder(256));
pipeline.addLast(new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast(new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast(new HeartbeatHandler());
// Add handlers processing business frames after HeartbeatHandler.
~~~

With this setup, `LineBasedFrameDecoder` limits frames to 256 bytes and strips newlines, so the handler receives `"PING 42"` instead of `"PING 42\n"`. `StringEncoder` encodes the reply string including the trailing newline. You can keep `SO_KEEPALIVE=true` simultaneously; that acts as a complementary transport-layer check.

**Limitations to address before production:** the example closes the connection immediately after a single PONG timeout, does not tolerate multiple missed heartbeats, clock stalls, mobile networks, duplicate messages, or connection changes after reconnect. The 20/10-second values are illustrative only. Sending periodically regardless of traffic adds overhead; if using writer-idle to save resources, you must accept or compensate for reduced checking during continuous outbound traffic. When `channel.isWritable() == false` persists, dedicated backpressure and write-timeout policies are required because PINGs may queue up in the outbound buffer. Never use `isActive()` or "write future succeeded" as proof that the peer responded.

### Why Must Callbacks Run on the Right EventLoop?

`periodicTask`, `deadlineTask`, and inbound callbacks in the example all execute via `ctx.executor()`, ensuring `pendingId` state is mutated sequentially by the Channel's event executor. If a developer uses an external thread pool to create PINGs or process PONGs, state updates must be handed back to the EventLoop to avoid race conditions and late results from an old Channel.

With `ByteBuf` instead of `String`, **reference counting** must be followed: `SimpleChannelInboundHandler<ByteBuf>` auto-releases by default after `channelRead0`. If data is handed to an async worker, copy it or manage `retain()/release()` strictly by owner. Do not keep an already-released `ByteBuf` to send a heartbeat later.

## 7. Coordinating Heartbeats with Connection Recovery

Heartbeats only perform **suspected failure detection** and emit signals to the connection management layer. A safe client-side recovery flow:

~~~mermaid
flowchart TD
    A[Channel active] --> B[Send PING with request ID]
    B --> C{Valid PONG received before deadline?}
    C -->|Yes| A
    C -->|No| D[Mark connection unhealthy]
    D --> E[Close Channel / emit channelInactive]
    E --> F[Reconnect with backoff and jitter]
    F --> G{TCP and handshake succeeded?}
    G -->|No| F
    G -->|Yes| H[Restore auth / subscriptions / session state]
    H --> A
~~~

The reconnect layer typically needs:

- **One coordinator per logical client:** prevent `channelInactive`, heartbeat timeout, and write error from simultaneously spawning three parallel reconnect attempts.
- **Exponential backoff + jitter:** for example, wait times increasing 1, 2, 4, 8 seconds up to a cap, plus randomness so many clients do not reconnect simultaneously. Use `EventLoop.schedule`, never `Thread.sleep`.
- **Proper lifecycle handling:** cancel timers of the old Channel; when a new connection is established, create fresh state and heartbeats. Callbacks from an old Channel must never accidentally close the new Channel.
- **Restoring application semantics:** after TCP/TLS handshake, it may be necessary to re-authenticate, resubscribe to topics, load snapshots, and synchronize offsets. Operations with side effects should carry a request ID or idempotency mechanism to avoid double execution.
- **In-flight management:** when a connection drops, distinguish requests not yet sent, sent without response, and confirmed. Do not automatically replay every write command; the server may have already processed it before the link dropped.

For the server, a heartbeat timeout does not mean immediately opening a new connection; the server usually closes the unhealthy Channel and cleans up subscriptions, buffers, and related state. The client initiates reconnect if the protocol requires it.

## 8. Special Scenarios and Limits of Liveness Signals

### 8.1. Half-Open, NAT, and Proxies

- **Half-open:** one side loses TCP state or the link breaks without the other side knowing. Heartbeats or TCP keepalive can detect this after a timeout.
- **NAT/firewall idle timeout:** some devices purge mappings after an idle period. Heartbeat traffic along the route can keep activity alive, though actual idle windows and network policies vary.
- **Proxy/LB TCP termination:** each connection segment has its own TCP keepalive. A proxy may keep the client-side connection alive even when upstream is failing. Know which endpoint receives and answers PONG—proxy, gateway, or backend—to interpret the signal correctly.
- **Partially hung application:** the heartbeat handler keeps running while the business worker pool is congested. PONGs still return; monitor queues, business timeouts, readiness, and end-to-end latency independently.

### 8.2. "False-Dead" Heartbeats and False Positives

Causes of delayed PONGs include GC pauses, blocked EventLoops, overloaded schedulers, congested outbound write buffers, transient packet loss, mobile radio sleep, or flaky networks. Closing the connection on the very first delay can trigger a reconnect storm.

To reduce false positives, depending on the environment you can require 2–3 consecutive missed heartbeats, use tolerant deadlines, space schedules based on p99 RTT metrics, and track both timeout and reconnect counts. However, increasing tolerance also **delays real failure detection**. The choice is a trade-off against SLA, with no single universally right number of seconds.

### 8.3. Protocol-Native Heartbeat Mechanisms

| Protocol | Mechanism to Note |
|---|---|
| Custom TCP | Define PING/PONG/ACK and framing yourself; use matching codecs |
| WebSocket | Has dedicated Ping/Pong control frames; do not confuse with plain text `"PING"` |
| HTTP/2 | Has PING frames and ACKs at the HTTP/2 layer; receiving an ACK does not prove backend business logic succeeded |
| UDP | No TCP keepalive; application heartbeats/timeouts can be used, accounting for packet loss and reordering |

With WebSocket or HTTP/2, prefer Netty's protocol-native handlers/frames and test interactions among TLS, codecs, and idle timeouts. Avoid injecting malformed text heartbeats that the peer treats as business data or protocol violations.

### 8.4. Heartbeat Security

PING/PONG messages are also untrusted input: limit frame size, validate ID syntax, avoid unbounded allocations or logging per request, rate-limit if a peer sends excessive PINGs, and bind heartbeats to the exact Channel/session. TLS protects content and integrity on each TLS connection, but does not replace business authentication when needed. An old PONG from another session must never count as a reply for the current check.

## 9. Testing with `EmbeddedChannel` and Network Fault Injection

`EmbeddedChannel` is useful for testing handler behavior without real sockets:

1. Feed a `"PING 7"` frame inbound and verify the handler emits `"PONG 7\n"` outbound after the appropriate codec.
2. Let the timer emit a PING; feed a PONG with a different ID and verify the check remains pending.
3. Feed a PONG with the matching ID and advance time to verify the old timeout was cancelled.
4. Do not return PONG; trigger scheduled tasks up to the deadline to verify the Channel closes.
5. Close the Channel before the deadline; verify periodic and timeout tasks are cancelled.
6. Test malformed and oversized frames to verify errors are handled without stalling the EventLoop.

When testing time with `EmbeddedChannel`, use the scheduled/pending task APIs appropriate to your Netty version and test clock mechanism; do not use `Thread.sleep` to replace schedule control in unit tests.

After unit tests, run integration tests with a proxy or fault-injecting network to simulate **packet loss, latency, TCP blackholes, resets, NAT timeouts, and an application server that stops processing**. Measure actual detection times, reconnect counts, false positives, PING/PONG latency, and EventLoop CPU impact. `EmbeddedChannel` cannot replace testing kernel TCP keepalive behavior.

## 10. Common Mistakes

| Misconception or Faulty Implementation | Consequence | Fix |
|---|---|---|
| Enabling `SO_KEEPALIVE` means the server replies PONG every 5 seconds | Confusing kernel mechanism with protocol | Configure application-layer heartbeats and measure deadlines |
| `channel.isActive()` proves the peer is healthy | Misses half-open or blackholed links | Check heartbeats/request timeouts |
| Any inbound message counts as a valid PONG | Misses failures in heartbeat processing | Match PONG to specific request ID |
| Using `IdleStateHandler` auto-closes the socket and reconnects | Fails to handle `IdleStateEvent` | Write handler, timers, and lifecycle management |
| Sending consecutive PINGs without receiving PONG | Queues, traffic, and memory grow unchecked | Limit to 1 or a few in-flight PINGs |
| Reconnecting immediately from every error callback | Causes storms and duplicate connections | Single scheduler managing backoff and jitter |
| Sending PONG immediately upon receiving any bytes | Frame, ordering, and ID unverified | Decode frames and validate protocol |
| Assuming heartbeats prove the database committed | Equating liveness with business logic | Use business ACKs/idempotency and dedicated health checks |

## 11. Applied Exercise

**Scenario:** 5,000 IoT devices maintain TCP/TLS connections to a Netty server. Devices can lose signal for tens of seconds; the LB drops idle connections after a configured interval; the server must detect unreachable devices quickly enough to raise alerts.

Design and explain:

1. Should `SO_KEEPALIVE` be enabled or not, and why are application heartbeat checks still necessary?
2. How should the PING interval, PONG deadline, and tolerated missed counts be chosen based on alerting SLA, LB idle timeout, p99 latency, and battery/traffic cost?
3. When receiving `PONG 102` while waiting for `PONG 103`, should the server mark the connection healthy?
4. When a client reconnects after a timeout while a previous device-control command lacks a business ACK, may it immediately resend the command?
5. Which metrics belong on a dashboard to distinguish network failure, EventLoop overload, and congested business workers?

**Hints:** enable TCP keepalive if suitable for the OS as a supplementary transport check, but observing application liveness requires ID-tagged PING/PONG with deadlines. An old PONG does not confirm the current check. Only retry commands with side effects once idempotency/state recovery is established. Combine heartbeat RTT, timeouts, reconnects, worker queues, EventLoop lag, channel writability, and request latency metrics for diagnosis.

## 12. Key Takeaways for Designing Connection Recovery

**TCP keepalive answers whether the TCP path still responds to kernel-level probes; application heartbeat answers whether the component receiving PING still processes that protocol step.** Neither replaces business success confirmation. When implementing in Netty, define frames and IDs, place non-blocking timers on the EventLoop, control queues/`ByteBuf`, separate idleness from PONG timeouts, and wire disconnection signals into a backoff reconnect flow that restores state and handles unconfirmed requests.
