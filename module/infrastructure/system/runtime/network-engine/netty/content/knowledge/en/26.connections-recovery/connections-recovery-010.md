# Connection Storms When Many Clients Recover Together in Netty

## 1. Context: The System Recovers, Then Reconnecting Traffic Crashes It Again

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, `ByteBuf`, reference counting, backpressure, TLS, and testing with `EmbeddedChannel` without blocking the EventLoop.

A system serving 100,000 clients may run steadily when only a few hundred new connections arrive per second. However, if a server, load balancer, DNS, network link, or service cluster goes down briefly, tens of thousands of clients can lose connectivity almost simultaneously. When the endpoint comes back, those clients all try to connect immediately, and then keep retrying at fixed intervals. This phenomenon is commonly called a **connection storm**, **reconnect storm**, or a form of **thundering herd**.

The problem does not lie solely in TCP. A reconnecting client typically performs many stages:

```text
DNS / endpoint selection
  → TCP connect
  → TLS handshake and certificate verification
  → authentication / session restoration
  → WebSocket Upgrade or custom protocol handshake
  → re-subscribing to topics/rooms/subscriptions
  → backlog sync / replaying missed messages
  → returning to normal operation
```

Each stage consumes resources across one or more dependent systems. A Netty cluster may accept TCP quickly yet still overload CPU on TLS, exhaust DB connections on auth, bottleneck message brokers during subscription recovery, or run out of memory pushing unacknowledged history to too many clients at once.

**Goal:** design clients whose recovery spreads retry timing out, servers with per-layer admission limits, and safe data-sync mechanisms so that when large numbers of clients return, the system **recovers gradually** instead of repeating the outage.

After this lesson, you can:

- Recognize causes and symptoms of a reconnect storm.
- Explain why fixed retries produce synchronized load spikes and how to resolve them with exponential backoff and jitter.
- Build an asynchronous Netty reconnect controller with a single scheduling source, timer cancellation, and error classification.
- Protect servers by limiting handshakes, authentication, session resumption, and replay.
- Distinguish TCP connect success from a client genuinely being **READY** to exchange data.
- Test using controllable clocks/transports and monitor metrics to tune policies.

## 2. How Does a Thundering Herd Form?

Suppose 40,000 clients disconnect at the same moment and each retries after exactly 5 seconds:

```text
t = 0 s      Server or load balancer goes down.
t = 5 s      40,000 TCP connect attempts almost simultaneously.
t = 10 s     40,000 next retries if still failing.
t = 15 s     40,000 next retries.
             ...
```

When the server cluster recovers at t = 15 seconds, it suddenly faces a huge spike of TCP handshakes, TLS handshakes, auth, session restores, and subscriptions. If overload causes many connect attempts to fail, clients synchronize retries into subsequent spikes.

```mermaid
flowchart TD
    F["Outage: many Channels close together"] --> C["Clients detect disconnect nearly simultaneously"]
    C --> R["Retry with same fixed delay"]
    R --> T["TCP/TLS/auth/replay spike when endpoint revives"]
    T --> O{"Server has capacity?"}
    O -->|No| E["Timeouts, resets, reject more connections"]
    E --> R
    O -->|Yes| S["Gradual recovery and stabilization"]
```

**Connections are not the only unit of load.** If every new connection must subscribe to 20 topics and fetch 100 pending messages, 40,000 clients can generate 800,000 subscribe requests and replay millions of messages. Limiting TCP accepts while ignoring subscriptions/replay can still cause an outage.

### 2.1. Synchronization Sources Beyond Fixed Retries

- All devices reboot after a power outage; application startup tasks run around the same time.
- Many clients run the same cron or have heartbeat timers with identical intervals.
- A deployment or load balancer actively closes many connections at once.
- DHCP, DNS, cellular network, VPN, or NAT in a region recovers simultaneously.
- Many clients share the same reconnect schedule "0 ms, 1 s, 2 s, 4 s".
- Circuit breakers or retry policies across multiple layers (mobile app, SDK, proxy, service) reopen in lockstep.

Therefore, a solid strategy must **spread out the very first connection at startup**, not only subsequent failures.

## 3. Which Resources Are Hit by a Connection Storm?

| Layer | Resource / Latency | Risk When Many Clients Return |
| --- | --- | --- |
| DNS and discovery | DNS queries, caches, endpoint selection | DNS congested or all clients pick the same node |
| TCP kernel | SYN backlog, file descriptors, accept queue, socket memory | Timeouts/resets, rising connection-setup overhead |
| Netty EventLoop | Channel registration tasks, I/O, scheduled tasks | Event-loop lag, handshake timeouts even while server is alive |
| TLS | Crypto CPU, certificates, native/JDK TLS buffers | CPU, direct memory, and handshake latency spike |
| Authentication | Token verification, session store, cache, database | Dependencies overloaded by simultaneous logins |
| WebSocket / protocol handshake | HTTP Upgrade, parsers, pipeline state | Unready channels accumulate, consuming memory |
| Subscription restore | Broker RPCs, topic metadata, room membership | Broker bottlenecks |
| Data replay | Disk/DB reads, outbound network, `ChannelOutboundBuffer` | Massive fan-out and backpressure from slow clients |

Do not use `channelActive()` count alone to measure successful client recovery. Track how many clients complete TLS, authentication, subscriptions, and become ready to receive data.

## 4. Retry Policy: Exponential Backoff and Jitter

### 4.1. Why Are Fixed Retries Usually Insufficient?

A "retry every 2 seconds" policy is simple to code, yet keeps simultaneously disconnected clients locked in phase. Exponential backoff lowers retry frequency when failures persist:

```text
baseDelay = 500 ms
cap       = 30 s

Failure 1: up to 0.5 s
Failure 2: up to 1 s
Failure 3: up to 2 s
Failure 4: up to 4 s
...
Upper cap: 30 s
```

However, if every client still waits exact marks of 500 ms, 1 s, 2 s, 4 s, load spikes still occur. **Jitter** must be added: per-client/per-attempt randomness.

### 4.2. Full Jitter

A simple approach:

```text
upperBound(attempt) = min(cap, base × 2^(attempt - 1))
retryDelay          = random(0, upperBound)
```

For instance, on the 4th failure, clients randomly pick a delay between 0 and 4 seconds instead of all retrying right at the 4-second mark.

```java
import java.util.concurrent.ThreadLocalRandom;

public final class ReconnectDelay {
    private static final long BASE_MS = 500;
    private static final long CAP_MS = 30_000;

    private ReconnectDelay() {}

    // failedAttempts >= 1. Cap shift to avoid overflow.
    public static long fullJitterMillis(int failedAttempts) {
        int exponent = Math.min(Math.max(failedAttempts - 1, 0), 6);
        long maxDelay = Math.min(CAP_MS, BASE_MS << exponent);
        return ThreadLocalRandom.current().nextLong(maxDelay + 1);
    }

    // Spread out initial connections at startup as well.
    public static long startupJitterMillis() {
        return ThreadLocalRandom.current().nextLong(0, 2_001);
    }
}
```

**Note:** `ThreadLocalRandom` is for spreading retry timings, not for cryptographic keys. Never create a generator with the same fixed seed across all clients. The 30-second max and 2-second startup spread are illustrative values, not mandatory standards.

Some systems use *equal jitter* or *decorrelated jitter* instead of full jitter. They have different distributions; what matters is avoiding synchronization, capping delays, being observable, and avoiding endless retries on unrecoverable errors.

### 4.3. Jitter Must Pair with Deadlines and Retry Budgets

A client must not retry every error indefinitely:

- **Transient:** connect timeout, reset, endpoint unavailable, overload may retry with backoff/jitter.
- **Non-transient:** untrusted certificate, hostname mismatch, permanently rejected token, incompatible protocol version; requires fixing config or issuing new credentials.
- **Shutting down:** must not keep scheduling reconnects.
- **Budget reached:** cap retries within a time window or transition to stopped, awaiting operator action.

A **retry budget** limits the ratio of retries to useful traffic or total retries over time. Never allow retry traffic to multiply normal traffic manyfold. Mobile clients can also add battery-saving modes and wake up when network connectivity genuinely changes.

### 4.4. Connect Timeout Is Not the Full Recovery Time

`ChannelOption.CONNECT_TIMEOUT_MILLIS` only bounds the TCP connection-opening phase, not TLS, authentication, subscriptions, and replay. Each phase needs its own deadline; an overall recovery timeout prevents holding half-initialized state forever.

## 5. State Machine of a Reconnecting Netty Client

A clean design needs **one single coordinator** responsible for calling `connect()` and scheduling retries. Never let `channelInactive()`, `exceptionCaught()`, connect failure callbacks, and heartbeat timeouts each spawn separate timers.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> WAITING: start + startup jitter
    WAITING --> CONNECTING: timer fires
    CONNECTING --> HANDSHAKING: TCP connect succeeds
    CONNECTING --> WAITING: TCP connect fails + backoff
    HANDSHAKING --> RESTORING: TLS / protocol auth succeeds
    HANDSHAKING --> WAITING: transient error + close + backoff
    RESTORING --> READY: session/subscription restore done
    RESTORING --> WAITING: transient error + close + backoff
    READY --> WAITING: channelInactive + backoff
    IDLE --> STOPPED: shutdown
    WAITING --> STOPPED: shutdown
    CONNECTING --> STOPPED: shutdown
    HANDSHAKING --> STOPPED: shutdown
    RESTORING --> STOPPED: shutdown
    READY --> STOPPED: shutdown
```

Invariants to preserve:

1. At any time, the client has at most **one opening connection** and **one reconnect timer**.
2. Callbacks from an older connect attempt must never overwrite the newer session's state.
3. On application stop, cancel timers, close the channel, and discard old completions.
4. Reset the backoff counter only after the client genuinely reaches **READY**, never right at `channelActive()` if TLS/auth keeps failing.
5. All reconnect state updates happen on one coordinating `EventLoop`, never mutated directly from arbitrary workers.
6. The `RESTORING` phase and replay calls have their own quotas; connecting successfully does not allow flooding the broker.

## 6. Example: Asynchronous `ReconnectController` with Netty 4.1

The snippet below illustrates **connection and retry coordination**, not replacing the application's TLS/protocol pipeline. `Bootstrap` must be configured with `group(...)`, `channel(...)`, `handler(...)`, and required options **before** `start()`. One `EventLoop` is designated as the single owner managing controller state.

### 6.1. Controller with Startup Jitter, Backoff, Deadlines, and Shutdown

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.ScheduledFuture;

import java.net.SocketAddress;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class ReconnectController {
    private static final long READY_TIMEOUT_MS = 12_000;

    private final EventLoop control;
    private final Bootstrap bootstrap;
    private final SocketAddress remote;

    // Accessed only on the "control" EventLoop.
    private ScheduledFuture<?> retryTimer;
    private ScheduledFuture<?> readyTimer;
    private ChannelFuture pendingDial;
    private Channel current;
    private long epoch;
    private int failedAttempts;
    private boolean started;
    private boolean connecting;
    private boolean ready;
    private boolean stopped;

    public ReconnectController(
            EventLoop control, Bootstrap bootstrap, SocketAddress remote) {
        this.control = Objects.requireNonNull(control);
        this.bootstrap = Objects.requireNonNull(bootstrap);
        this.remote = Objects.requireNonNull(remote);
    }

    public void start() {
        onControl(() -> {
            if (started || stopped) return;
            started = true;
            scheduleConnect(ReconnectDelay.startupJitterMillis());
        });
    }

    public void stop() {
        onControl(() -> {
            if (stopped) return;
            stopped = true;
            epoch++; // Invalidate old connect callbacks.
            cancelRetryTimer();
            cancelReadyTimer();
            if (pendingDial != null) {
                pendingDial.cancel(false);
                pendingDial.channel().close();
                pendingDial = null;
            }
            if (current != null) {
                current.close();
                current = null;
            }
            connecting = false;
            ready = false;
        });
    }

    // Called from handler once the Channel closes.
    public void onChannelInactive(Channel closedChannel) {
        onControl(() -> {
            if (stopped || current != closedChannel) return;
            current = null;
            ready = false;
            cancelReadyTimer();
            scheduleRetry();
        });
    }

    // Called only after TLS + authentication + subscription restore succeed.
    public void onReady(Channel establishedChannel) {
        onControl(() -> {
            if (stopped || current != establishedChannel
                    || !establishedChannel.isActive()) return;
            ready = true;
            failedAttempts = 0;
            cancelReadyTimer();
        });
    }

    // Unrecoverable config/cert/token failure:
    // apply stop policy instead of looping retries.
    public void onPermanentFailure() {
        stop();
    }

    private void scheduleConnect(long delayMillis) {
        if (stopped || retryTimer != null || connecting
                || current != null) return;

        retryTimer = control.schedule(() -> {
            retryTimer = null;
            connectNow();
        }, delayMillis, TimeUnit.MILLISECONDS);
    }

    private void connectNow() {
        if (stopped || connecting || current != null) return;
        connecting = true;
        long attemptId = ++epoch;

        ChannelFuture connectFuture;
        try {
            connectFuture = bootstrap.connect(remote);
            pendingDial = connectFuture;
        } catch (RuntimeException failure) {
            connecting = false;
            scheduleRetry();
            return;
        }

        connectFuture.addListener((ChannelFutureListener) future -> {
            onControl(() -> onConnectResult(attemptId, future));
        });
    }

    private void onConnectResult(
            long attemptId, ChannelFuture result) {
        if (stopped || attemptId != epoch) {
            result.channel().close();
            return; // Stale completion must not change current session state.
        }
        connecting = false;
        pendingDial = null;

        Channel ch = result.channel();
        if (!result.isSuccess() || !ch.isActive()) {
            ch.close();
            scheduleRetry();
            return;
        }

        // TCP connected; still awaiting TLS/auth/restore.
        current = ch;
        ready = false;
        readyTimer = control.schedule(() -> {
            if (!stopped && current == ch && !ready) {
                ch.close(); // channelInactive will decide retry.
            }
        }, READY_TIMEOUT_MS, TimeUnit.MILLISECONDS);
    }

    private void scheduleRetry() {
        if (stopped || !started) return;
        failedAttempts = Math.min(failedAttempts + 1, 1000);
        scheduleConnect(ReconnectDelay.fullJitterMillis(failedAttempts));
    }

    private void cancelRetryTimer() {
        if (retryTimer != null) {
            retryTimer.cancel(false);
            retryTimer = null;
        }
    }

    private void cancelReadyTimer() {
        if (readyTimer != null) {
            readyTimer.cancel(false);
            readyTimer = null;
        }
    }

    private void onControl(Runnable action) {
        try {
            if (control.inEventLoop()) {
                action.run();
            } else {
                control.execute(action);
            }
        } catch (RejectedExecutionException stopping) {
            // Once EventLoopGroup has shut down, create no more retries.
            // Shutdown owner must also close remaining resources.
        }
    }
}
```

### 6.2. Wiring the Controller with `Bootstrap` and Pipeline

Initialization example using `NioEventLoopGroup` and `NioSocketChannel` for a TCP client:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoop;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.net.InetSocketAddress;

NioEventLoopGroup group = new NioEventLoopGroup(2);
EventLoop coordinator = group.next();

Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 4_000);

ReconnectController reconnect = new ReconnectController(
        coordinator,
        bootstrap,
        new InetSocketAddress("gateway.example.com", 443));

bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast("lifecycle", new ChannelInboundHandlerAdapter() {
            @Override
            public void channelInactive(ChannelHandlerContext ctx)
                    throws Exception {
                reconnect.onChannelInactive(ctx.channel());
                super.channelInactive(ctx);
            }
        });
        // In a real application, add SslHandler/HTTP/WebSocket or codecs
        // in proper order; after TLS + auth + restore succeed, call:
        // reconnect.onReady(ch).
    }
});

reconnect.start();

// During intentional shutdown:
// reconnect.stop();
// Then close Channels and shut down the group per application lifecycle.
```

The example uses port 443 to illustrate an endpoint that may enable TLS; the initializer above **does not yet add `SslHandler`**, so it is not a complete HTTPS/WSS client. Never connect plaintext to a TLS port in production. In a real integration, configure TLS trust store, hostname verification, SNI, handshake deadlines, codecs, and protocol handlers before letting the client mark READY.

### 6.3. Limitations of the Example to Understand

- `ReconnectController` coordinates connections on **one control EventLoop**, while Channels register with EventLoops from the group. Channel callbacks marshal back to control to update state.
- A failed TCP connect is handled in the connect future; an accepted connection that later closes is handled in `onChannelInactive()`. Checking `current == closedChannel` prevents an old Channel's inactive event from scheduling overlapping retries.
- `epoch` invalidates completions of superseded attempts or after stop. Never use system wall-clock timestamps as generation IDs.
- `readyTimer` ensures a Channel stuck at TCP connected without finishing TLS/auth/restore does not linger forever. The 12-second mark is illustrative; large replay operations often need separate post-READY deadlines.
- Reset `failedAttempts` only on a trustworthy READY signal. If TLS certificates are repeatedly rejected, transition to a non-retryable config error or wait for credential replacement.
- Do not let `ChannelInboundHandlerAdapter` inside the initializer open another connection itself. It only **reports events**; one single controller decides retries.
- This is an educational sample for lifecycle and backoff. Production needs metrics, endpoint failover, handshake error classification, retry budgets, timeouts/tracing, and shutdown ordering; do not deploy the sample as-is without those policies.

## 7. Synchronized Retries Can Also Come from Heartbeats

Some clients detect "disconnection" via Ping/Pong or idle timers. If every client sets its heartbeat to exactly 30 seconds from a server broadcast, they can all close and retry together in a new spike.

Sound design requires:

1. Tuning heartbeat deadlines to RTT, network conditions, and TCP characteristics; do not close immediately on a single delayed beat unless policy requires it.
2. Spreading Ping/health-check schedules across clients when appropriate.
3. On heartbeat timeout, routing through the **single** reconnect controller rather than starting a second retry loop.
4. Cancelling old timers when a Channel closes or the controller advances generations; old callbacks must never close the new Channel.
5. On the server, avoiding large synchronized bursts of Pings/Pongs or application heartbeats.

With Netty's `IdleStateHandler`, idle events only indicate no read/write in the configured window—they **do not prove the peer is dead**. WebSocket Ping/Pong and business heartbeats must operate alongside timeout, backpressure, and lifecycle policies.

## 8. Server-Side Admission: Do Not Let All Clients Rush Into TLS/Auth Together

Client backoff is the first line of defense; the server must also reject or slow down recovery when over capacity.

A staged model:

```mermaid
flowchart TD
    TCP["TCP accepted"] --> G1{"Connection rate /<br/>FD budget left?"}
    G1 -->|No| D1["Close early or shed at LB"]
    G1 -->|Yes| TLS["TLS handshake"]
    TLS --> G2{"Concurrent TLS<br/>handshake quota?"}
    G2 -->|No| D2["Close, overload metric"]
    G2 -->|Yes| AUTH["Authentication"]
    AUTH --> G3{"Auth / session store<br/>quota?"}
    G3 -->|No| D3["Reject per protocol"]
    G3 -->|Yes| RESYNC["Subscription restore / replay"]
    RESYNC --> G4{"Replay and outbound<br/>quota?"}
    G4 -->|No| WAIT["Bounded queue / credit<br/>or defer restore"]
    G4 -->|Yes| READY["READY"]
```

Limits to design separately:

- **TCP accept rate / connection cap:** enforce at load balancers, proxies, network policies, or the server accordingly. `SO_BACKLOG` only governs the kernel listen queue, not admission rate limiting.
- **TLS handshake concurrency:** cap simultaneous handshakes to protect CPU, memory, and the TLS provider.
- **Authentication concurrency:** cap calls to DBs, keyed JWT verifiers/remote introspection, session stores, or token services.
- **Session restore rate:** sessions allowed to re-subscribe topics/rooms per second, bounding in-flight work.
- **Replay throughput:** budgets for bytes/second, message counts, and `Channel`s streaming history; use `Channel.isWritable()`, queue quotas, and checkpoints.

Local JVM limits are **not** cluster-wide limits. Divide capacity per node or pair with limiters at load balancers/discovery when a backend has fixed total capacity.

### 8.1. Example Limiting Concurrent TLS Handshakes

Use a semaphore shared across Channels in a server process; guarantee permits are returned whether the handshake finishes **or** the Channel closes prematurely:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicBoolean;

public final class HandshakeLimitedInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext sslContext;
    private final Semaphore handshakeSlots;

    public HandshakeLimitedInitializer(
            SslContext sslContext, Semaphore handshakeSlots) {
        this.sslContext = sslContext;
        this.handshakeSlots = handshakeSlots;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        if (!handshakeSlots.tryAcquire()) {
            ch.close();
            return;
        }

        AtomicBoolean released = new AtomicBoolean(false);
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                handshakeSlots.release();
            }
        };

        try {
            SslHandler tls = sslContext.newHandler(ch.alloc());
            tls.setHandshakeTimeoutMillis(8_000);
            ch.pipeline().addLast("tls", tls);

            tls.handshakeFuture().addListener(f -> {
                releaseOnce.run();
                if (!f.isSuccess()) {
                    ch.close();
                }
            });
            ch.closeFuture().addListener(f -> releaseOnce.run());

            // Add authentication/business codecs after TLS.
            // Each of those stages needs its own admission policy.
        } catch (RuntimeException unexpected) {
            releaseOnce.run();
            ch.close();
            throw unexpected;
        }
    }
}
```

**Why is `AtomicBoolean` needed?** The handshake can fail at the exact same time the Channel closes. Both futures can complete, yet one request may return only **one** permit. Releasing twice corrupts the semaphore limit.

This bounds **concurrency** at the TLS step, not directly **handshakes started per second**. Depending on CPU and memory usage, the server may also need a token bucket or LB limiter. If quota runs out before TLS, the server cannot send a valid HTTP 503 over an unestablished TLS session; early closes must be interpreted by clients via backed-off retry policies.

### 8.2. Never Call `semaphore.acquire()` on the EventLoop

```java
// DO NOT do this inside initChannel/channelRead:
handshakeSlots.acquire(); // Blocks EventLoop when permits run out.
```

In Netty, use non-blocking `tryAcquire()`; when quota is exhausted, close or route to another bounded admission path. Never use `Future.sync()`, `Thread.sleep()`, or busy-wait loops to "wait for a slot" on the EventLoop.

## 9. Session Recovery Must Not Turn Into a Replay Storm

After TLS and authentication succeed, clients may need to restore:

- Access permissions / login session.
- Subscription lists or room memberships.
- Messages missed since the last confirmation.
- Latest state snapshots for UIs or per-session caches.

**Mistake:** immediately dumping the entire history for tens of thousands of clients as soon as connections open. Each Channel can build huge pending outbound buffers while clients are still stabilizing connectivity, spiking `ChannelOutboundBuffer`, TLS buffers, and broker/DB reads.

### 9.1. Use Checkpoints and Incremental Replay

An application protocol can exchange:

```json
{"type":"resume","session":"s-42","lastAckedSequence":1370}
```

Server replies:

```json
{"type":"resumeAccepted","nextSequence":1371}
```

The server then emits bounded batches and the client ACKs sequences **processed**:

```json
{"type":"ack","lastProcessedSequence":1395}
```

Principles:

1. **Checkpoints must be reliable and properly scoped:** per stream/partition/room or session; never use a single global sequence if the protocol lacks total ordering.
2. **Application ACKs differ from write futures:** `ChannelFuture` success does not prove the client processed the data; avoid deleting durable data based solely on TCP writes.
3. **Bound the replay window:** max N in-flight messages and M pending bytes; fetch the next batch only when ACK/credit arrives.
4. **Idempotency:** a reconnecting client may re-receive messages already processed if an ACK was lost; messages need IDs/sequences for deduplication.
5. **Retention:** if old data expired, send a snapshot or require a full resync per protocol rather than looping replay forever.
6. **Recovery prioritization:** under overload, prioritize among new connections, active users, and history replay according to fairness/SLA policies.

### 9.2. Slow Receivers After Reconnecting

Freshly reconnected clients are not guaranteed to read fast. The backpressure map must cover:

| Layer | Limit |
| --- | --- |
| Replay DB/broker | Concurrent queries and bytes/second |
| Per-session queue | Max message count + max total bytes |
| Netty Channel | `WriteBufferWaterMark` and `Channel.isWritable()` |
| TLS/codecs | Framing and TLS record overhead; do not pre-encode unboundedly |
| Client application | ACK / credit window for processed message count |

When a Channel is unwritable, pause outbound draining; resume batches when writable again. Never blindly call `writeAndFlush()` hoping Netty caps memory automatically: watermarks signal pressure rather than imposing a hard cap on applications.

## 10. Curbing Auth Storms and Dependency Overload

Every reconnect commonly hits DB/Redis/session stores, JWT verification, token introspection, and broker metadata. These services have different capacity profiles from TCP.

For instance, a server may handle 500 concurrent TCP handshakes while the auth store safely handles only 50 concurrent requests. Letting all 500 clients hit the auth store directly can topple downstream, triggering client retries and a loop.

Measures:

1. Use a separate `Semaphore.tryAcquire()` for authentication without blocking the EventLoop.
2. Use async HTTP/DB clients with real connection pools and timeouts; for blocking SDKs, offload to a bounded worker pool.
3. When out of quota, reject or return a protocol overload error **once the secure channel is ready**, instead of queuing unboundedly.
4. Prevent one client from holding too many in-flight auth/restoration calls; enforce per-client and per-tenant quotas.
5. Cache with appropriate security policies to cut identity-service calls; never skip token or hostname verification just to recover faster.
6. Distinguish permanent credential errors from transient backend failures so clients do not retry improperly.

**A circuit breaker does not replace concurrency limits.** Circuit breakers curb calls to failing dependencies; bounded semaphores/pools cap simultaneous work even before a dependency reports errors. Both can combine with retry budgets to shed outage load.

## 11. Rebalancing Traffic Across Multiple Nodes

A connection storm can concentrate on a single node even when the cluster as a whole has capacity:

- Client DNS caches hold an old endpoint.
- Load balancers use distribution algorithms poorly suited to long-lived connections.
- One node boots early while peers are not yet READY.
- Every client picks the first endpoint in a service discovery list.

Architectural measures needed:

- **Readiness gates:** admit a node to traffic only once TLS, auth dependencies, brokers, and mandatory resources are ready to serve.
- **Slow start / ramp-up:** gradually increase traffic to a newly recovered node instead of opening full capacity at once.
- **Endpoint jitter/failover:** pick fallback endpoints using distributed policies so clients do not all swarm onto one new node.
- **Connection draining:** during deployments, close connections in staggered batches over time rather than severing tens of thousands at once.
- **Retry-After/backpressure signals:** once the protocol is established and the server can signal overload, clients should honor reasonable delays. No single universal Retry-After mechanism exists for custom TCP protocols.
- **Global admission budgets:** when multiple processes share a constrained backend, partition quotas or use cluster-level coordination rather than assuming a single-JVM semaphore protects the whole cluster.

When using DNS load balancing, distinguish actual DNS TTLs from runtime/OS caches. Updating a DNS record does not guarantee every client sees the new endpoint immediately.

## 12. TCP, TLS, and WebSockets Have Different Deadlines

| Milestone | Netty / Protocol | Measure |
| --- | --- | --- |
| TCP connect | `Bootstrap.connect()` and `CONNECT_TIMEOUT_MILLIS` | Back off on failure; never launch unbounded parallel connects |
| TLS handshake | `SslHandler.handshakeFuture()` | `setHandshakeTimeoutMillis`; verify certificates/hostnames |
| HTTP/WebSocket Upgrade | HTTP codec / `WebSocketClientProtocolHandler` | Separate deadline; recognize handshake completion |
| Authentication | Handler and downstream auth | Quotas, deadlines, transient/permanent errors |
| Session restore | Subscriptions/checkpoints/replay | Rate limits, bounded queues, and deadlines |
| Liveness after READY | Read idle, Ping/Pong, app heartbeats | Controlled failure detection; single retry controller |
| Closing connection | `Channel.closeFuture()`, TLS `close_notify` | Cancel timeouts, clean up, discard old callbacks |

**Do not reset backoff when TCP connect succeeds yet TLS consistently fails.** That causes clients to reconnect rapidly and create an authentication/certificate retry storm. Consider recovery successful only after passing every step defined for READY.

With TLS, hostname verification and trust chains are security requirements; never use `InsecureTrustManagerFactory` to "fix a storm." Bad certificates are configuration bugs to fix, not reasons to increase retry rates.

## 13. Capacity Planning: Measure Recovery Rate, Not Just Connection Count

Consider a Netty node able to steadily complete 200 session restorations/second including TLS/auth/restore. If 50,000 clients must return, the ideal minimum recovery time at average capacity is roughly:

```text
50,000 sessions / 200 sessions per second = 250 seconds.
```

This figure excludes other traffic, slow client networks, retries, failovers, or large replays; real-world recovery can take longer. Thus, you cannot promise all clients reconnect in 5 seconds simply by shrinking retry delays.

Estimating concurrency via Little's Law:

```text
L ≈ λ × W

λ: steady-state arrival/completion rate
W: average resource occupancy duration
L: average concurrent tasks

If TLS handshakes sustain 150/second averaging 0.2 seconds:
L ≈ 150 × 0.2 = 30 handshakes in progress.
```

Do not use averages to ignore tail latency or traffic bursts. Derive limits from realistic load tests with headroom, especially when CPU/TLS providers and auth backends approach saturation.

### 13.1. Example Per-Stage Budget Table

| Stage | Illustrative Limit | Signals to Monitor |
| --- | --- | --- |
| New TCP accepts | 300/sec/node | Accept latency, FD usage, resets/connect timeouts |
| TLS handshake | 64 concurrent/node | p95/p99 handshake, CPU, handshake timeouts |
| Auth backend | 24 concurrent/node | Auth latency, protocol-level rejections/429/503 |
| Session restore | 40 concurrent/node | Broker calls, session READY latency |
| Replay | 16 MiB/sec/node | Pending outbound, queue memory, ACK lag |

These limits are only an example model. Every system must measure sustainable throughput, safety margins, DB/broker limits, and the impact across remaining replicas when part of the cluster fails.

## 14. Observability and Alerting During a Storm

A dashboard must distinguish **connection attempts**, **connection successes**, and **completed session recoveries**:

| Suggested Metric | Meaning |
| --- | --- |
| `reconnect_attempt_total{result}` | Total connect attempts, succeeded/failed by category |
| `reconnect_backoff_delay_seconds` | Distribution of scheduled delays, spotting synchronized clients |
| `reconnect_inflight` | TCP attempts currently in progress |
| `tcp_connected_current` | Active TCP Channels, not necessarily READY |
| `tls_handshake_inflight` | Handshakes currently consuming capacity |
| `tls_handshake_failed_total{reason}` | Handshake errors; separate timeout/cert/protocol |
| `auth_inflight` and `auth_rejected_total` | Authentication backend pressure |
| `sessions_restoring_current` | Sessions currently restoring subscriptions/checkpoints |
| `sessions_ready_current` | Clients genuinely READY |
| `session_restore_duration_seconds` | End-to-end latency from connect to READY |
| `replay_pending_bytes` | Pending sync data; memory pressure |
| `channel_unwritable_current` | Slow clients or outbound pressure |
| `event_loop_lag_seconds` | EventLoop stalls from CPU/blocking |
| `retry_budget_exhausted_total` | Clients/operations that hit retry limits |

Use low-cardinality labels such as network region, client version group, error type, and cluster. Never use raw connection IDs, user IDs, or arbitrary IP addresses as Prometheus labels.

### 14.1. Reading Graphs to Distinguish Scenarios

- **Repeated connect spikes exactly 5 seconds apart:** retries are likely using fixed delays or overly synchronized timers.
- **Connect success rises while READY stays low:** bottleneck lies in TLS, authentication, WebSocket handshake, or restore.
- **READY rises while outbound pending/memory spikes:** replay or server push lacks quotas.
- **TLS handshakes failing with the same certificate error:** fix certificate chain/SNI/trust store instead of retrying endlessly.
- **EventLoop lag rises and timers fire late:** check blocking handlers, CPU, TLS pressure, or overly large drain callbacks.
- **One node swamped while others sit idle:** check LB, discovery, endpoint affinity, and startup routing.

During investigations, record **when the outage started**, **when backend became READY**, **retry attempt rate**, and **time to READY sessions**. Never declare an incident over based solely on total active Channels.

## 15. Testing Connection Storms Layer by Layer

### 15.1. Unit Testing the Reconnect Controller

A good reconnect test controls event ordering rather than relying on `Thread.sleep()` to "wait enough seconds."

Scenarios to verify:

1. Calling `start()` multiple times still creates only **one** initial connect timer.
2. On connect failures, backoff grows up to the cap; jittered delays stay within valid bounds.
3. TCP success without READY does not reset the failure counter; when auth/TLS fails, subsequent attempts do not drop back to tiny delays.
4. When `channelInactive()` and an old connect callback collide, only **one** new retry is scheduled.
5. On `stop()`, late callbacks cannot create a new Channel.
6. After reaching READY and later disconnecting, the backoff counter resets per policy.
7. Permanent cert/token errors halt the controller or wait for config updates instead of retrying endlessly.
8. When `EventLoopGroup` shuts down, no uncleaned scheduled tasks or futures/channels remain.

`EmbeddedChannel` and your Netty version's scheduled-task execution/time-control hooks can test handlers and some timers. However, `ReconnectController` uses `Bootstrap.connect()` and real TCP, so add fake transport/clock interfaces or loopback integration tests to cover the full connect path. Never assume a standalone `EmbeddedChannel` simulates full TCP/TLS reconnection.

### 15.2. Concurrent Multi-Client Load Tests

Set up a test environment with a client simulator or fleet of Netty clients:

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Brief outage | Drop backend for 10 seconds | Retry attempts spread over time, no fixed-interval spikes |
| Backend recovery | Reopen endpoint | READY sessions ramp smoothly within quotas without crashing again |
| TLS bottleneck | Restrict CPU/handshake slots | Server rejects cleanly; clients back off |
| Slow auth backend | Add latency to session store | Auth quota protects downstream; connect success is not mistaken for READY |
| Heavy replay | Each client has hundreds of queued events | Memory/backpressure bounded; ACK/credit pacing works |
| Half-open connection | Block one network direction | Heartbeat timeout and retry share the same controller |
| Client shutdown mid-retry | Stop app during a connect attempt | Zero orphaned timers/futures/channels |
| Invalid certificate | Server sends bad chain/SAN | Verification stays enabled; no endless retries on config errors |
| Single node boots first | Start only part of the cluster | Slow-start and LB avoid slamming all traffic onto the first node |
| Repeated outages | Toggle endpoint at short intervals | No duplicate reconnect loops or memory leaks |

Measure connects/sec, handshake latency, READY sessions/sec, recovery time percentiles, active connections, CPU, FDs, direct memory, replay queues, reject rates, and retry counts. Avoid unbounded fault-injection experiments on production without rollback plans.

### 15.3. Simple Calculation Test for Backoff

The code below does not validate full statistical distribution; it asserts **range invariants** and upper bounds:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReconnectDelayTest {
    @Test
    void fullJitterNeverExceedsCapAndNeverIsNegative() {
        for (int attempt = 1; attempt <= 100; attempt++) {
            for (int sample = 0; sample < 100; sample++) {
                long delay = ReconnectDelay.fullJitterMillis(attempt);
                assertTrue(delay >= 0);
                assertTrue(delay <= 30_000);
            }
        }
    }
}
```

Never write a test asserting that two random calls **must** return different values; random outputs can collide. When deterministic retry schedules must be tested, inject a seeded random source or a mock `DelayPolicy`.

## 16. Common Mistakes

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| All clients retry after exactly 5 seconds | Produces synchronized load spikes | Exponential backoff + jitter, startup jitter |
| Retrying immediately in every error callback | One Channel gets multiple reconnect timers | Single controller owning lifecycle, timers, and generation |
| Resetting retry count on TCP connect | Repeated TLS/auth errors cause tight loops | Reset only once session is READY per contract |
| Retrying all certificate errors | Trust/hostname bugs do not self-heal | Classify permanent/transient; keep TLS checks intact |
| Using connect timeout for every timeout | TLS/auth/restore can still hang | Per-stage deadlines and end-to-end deadlines |
| Server accepts all connections before checking quotas | Wastes CPU/memory before admission | Enforce early limits at TCP/TLS/auth/replay |
| `Semaphore.acquire()` on the EventLoop | Blocks I/O for many Channels | Use `tryAcquire()`, fail-fast/bounded queues |
| Limiting Channel count without limiting replay | Memory/outbound explode after reconnect | Batch/credit/ACK pacing and bounded queues |
| Storing replay in an unbounded `ArrayDeque` | OOM on slow clients | Byte + message count quotas + retention |
| ACKing on write future to delete data | Peer may not have processed it yet | Application-layer ACKs and idempotent replay |
| Uncoordinated retries across SDK, proxy, and app | Multiplies request amplification | Layered retry policy with explicit total budget |
| Closing all sockets at once during deploy | Deploy itself triggers a storm | Graceful draining in jittered batches |
| Raising handshake slots without bounds | CPU/TLS/auth backend collapses | Tune quotas via load testing with headroom |
| Calling `Thread.sleep()` for backoff in handlers | Blocks EventLoop | Asynchronous `EventLoop.schedule()` |
| Forgetting to cancel timers on shutdown | Connections respawn after stop, task leaks | Stop state, bump epoch, cancel tasks, close channels |

## 17. Practice Exercises

**Exercise 1 — Graph analysis.** A cluster has 60,000 WebSocket clients, each retrying every 3 seconds. Sketch the connect attempts per second across a 15-second outage, then describe how the curve changes with full jitter capped at 30 seconds.

**Exercise 2 — Implement controller.** Add a `DelayPolicy` interface and mock clock to test `ReconnectController` from Section 6. Prove at most one timer and one open connection exist at any moment, and old-attempt callbacks do not affect the new session.

**Exercise 3 — Error classification.** Design a policy table covering `ConnectTimeoutException`, `SSLHandshakeException` from an untrusted chain, server overload, expired tokens, and transient DNS resolution failure. Specify when to retry, when to refresh credentials, and when operator intervention is required.

**Exercise 4 — Staged admission.** A server handles 5,000 TCP connections/sec but only 100 TLS handshakes/sec and 50 authentications/sec. Propose quotas, metrics, and overload policies so a 20,000-reconnect spike does not crash the auth store.

**Exercise 5 — Replay storm.** Each client has 1,000 unACKed messages. Write a checkpoint-based resume scheme capped at 64 in-flight messages or 256 KiB per client, honoring `Channel.isWritable()` and ACKs. Explain how to avoid duplicates when the final ACK is lost.

**Exercise 6 — Storm-free deployment.** Propose how to drain 30,000 Channels from a node before restarting using batching, readiness states, and replacement-node capacity. Explain why "closing as fast as possible" does not always shorten deployment time.

### Answer Hints

- Exercise 1: fixed retries produce in-phase spikes; jitter disperses attempts, while total attempts depend on backoff and budgets.
- Exercise 2: single state owner on the EventLoop, cancel timers, bump epoch, and discard stale results.
- Exercise 3: do not retry trust/config errors blindly; retry transient ones with deadlines and budgets; refresh tokens safely.
- Exercise 4: enforce admission before TLS and auth, keep concurrency bounded, retry with jitter, track per-stage metrics.
- Exercise 5: checkpoints and application ACKs; clients deduplicate by sequence and request the next batch only with credit.
- Exercise 6: stagger close timings and tune replacement-node intake to avoid triggering a fresh connection spike.

## 18. Conclusion

A connection storm is not merely many simultaneous TCP connects—it is a **full-session recovery wave** spanning TLS, authentication, re-subscribing, and data synchronization. Fixed-interval or immediate retries can turn a brief outage into a recurring collapse.

In Netty, use an asynchronous reconnect controller with explicit state, exponential backoff and jitter, deadlines, retry budgets, and proper `Channel` lifecycle cleanup. On the server, pair staged admission control, auth/replay concurrency limits, backpressure, and application-layer ACKs. Tracking genuinely READY sessions—not just active TCP sockets—reflects true recovery health.

When these mechanisms are tested against network faults and mass-recovery load, the system can weather large reconnect waves without unbounded buffers, blocked EventLoops, or letting recovery itself trigger the next outage.

### References

- [Netty 4.1 API — Bootstrap](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html).
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html).
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html).
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Java SE — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html).
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
