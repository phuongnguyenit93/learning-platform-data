# Reconnecting with Backoff, Jitter, and Limits in Netty

> **Chapter:** Connections and Recovery  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Netty clients using `Bootstrap`, `Channel`, and `EventLoop` to recover TCP/TLS connections after network errors, applying retry limits and load throttling. Examples are based on Netty 4.1 API style.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a client must not call `Bootstrap.connect()` repeatedly immediately after every error.
2. Distinguish **retry delay**, **exponential backoff**, **jitter**, **connect timeout**, **retry budget**, and **stop conditions**.
3. Build a state machine allowing **only one in-progress connection attempt** per logical endpoint.
4. Use `ChannelFuture`, `EventLoop.schedule()`, `SslHandler.handshakeFuture()`, and `closeFuture()` in a fully asynchronous manner.
5. Guard against races when an old attempt completes after stopping, switching endpoints, or starting a new attempt.
6. Design criteria to reset backoff after a stable connection, avoiding rapid *connect-success-close* loops.
7. Classify which errors should be retried and which must stop; protect executors, outbound queues, `ByteBuf`, and pending requests during disconnections.
8. Test backoff, jitter, attempt/outage-duration limits, TLS handshakes, stop/cancel, backpressure, and real recovery.

## 2. Why Is Continuous Immediate Reconnecting Dangerous?

A Netty application continuously sending data upstream can lose connectivity due to server restarts, network cuts, DNS failures, overloaded proxies, firewall blocks, or TLS handshake failures. A naive implementation immediately calls `connect()` again on every failure:

```java
// WRONG: conceptual example, not a safe reconnect mechanism.
void onConnectFailed() {
    bootstrap.connect(host, port); // retries immediately, unbounded
}
```

If upstream is not ready yet, thousands of clients retrying in unison create:

- **Retry storm / thundering herd:** SYN packets, DNS lookups, and handshakes spike just as the server is recovering.
- **CPU/TLS load:** cryptographic handshakes consume CPU and memory on both sides.
- **Task/timer leaks:** each callback schedules a new attempt without bounding live attempts.
- **Cascading instability:** an upstream that just recovered is immediately hit with a wave of concurrent connections.
- **Bloated application resources:** requests, messages, and `ByteBuf` instances keep getting allocated while no Channel is ready.

Proper reconnecting requires **spacing out attempts**, adding randomness across clients, and enforcing **explicit limits**.

### 2.1. TCP Connect Success Does Not Mean Business Readiness

The sequence may include:

```text
TCP connect succeeds
       ↓
TLS handshake succeeds (if using TLS)
       ↓
Identity verification / ALPN / matching mTLS
       ↓
Login or application protocol handshake (if needed)
       ↓
Connection READY to accept requests
```

`channelActive()` or connect future success **only reflects the TCP transport layer**. With TLS, the client must not treat the connection as ready until `SslHandler.handshakeFuture()` succeeds and required identity checks finish. With WebSocket, there is also an HTTP Upgrade handshake; with custom protocols, there may be an auth/login phase.

## 3. Important Terms and States

| Concept | Meaning | Example |
| --- | --- | --- |
| **Attempt** | One effort to establish a connection | TCP connect, possibly plus TLS/app handshake |
| **Connect timeout** | Maximum wait for TCP connect | 5 seconds |
| **Handshake timeout** | Maximum wait for TLS/app handshake | 10 seconds for TLS in example |
| **Backoff** | Increasing wait time after consecutive failures | 250 ms, 500 ms, 1 s, 2 s... |
| **Jitter** | Randomizing the wait time | Random between 0 and ceiling |
| **Backoff cap** | Maximum bound on wait duration | 30 seconds |
| **Retry budget** | Limit on failure count or outage recovery duration | Max 12 consecutive failures or 10 minutes |
| **Connection generation** | Number/identifier per attempt or session | 51, 52, 53... |
| **Stable connection** | Connection lasting long enough to reset failure history | At least 30 seconds READY |
| **Circuit breaker / terminal stop** | Stop retrying when policy demands | Bad certificate or budget exhausted |

No single set of values fits every system. IoT devices on cellular networks, desktop apps, and datacenter service-to-service links all have different SLAs and budgets.

### 3.1. State Machine

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> CONNECTING: start()
    CONNECTING --> HANDSHAKING: TCP succeeds, TLS present
    CONNECTING --> READY: TCP succeeds, no extra handshake needed
    HANDSHAKING --> READY: handshake/auth succeeds
    CONNECTING --> WAITING: retryable error
    HANDSHAKING --> WAITING: retryable error
    READY --> WAITING: Channel lost / unstable
    WAITING --> CONNECTING: delay elapsed, budget left
    CONNECTING --> STOPPED: stop()/terminal error
    HANDSHAKING --> STOPPED: stop()/terminal error
    WAITING --> STOPPED: stop()/retry budget exhausted
    READY --> STOPPED: stop()
```

**Crucial invariant:** for one logical endpoint, there is **at most one active in-progress attempt** and **at most one READY Channel**. If multiple parallel connections are needed, each connection/slot needs its own state machine and an overall limit.

## 4. Exponential Backoff and Maximum Cap

A common formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Where:

- `n` is the consecutive failure count, starting at 1.
- `d_0` is the base delay, e.g., 250 ms.
- `d_max` is the delay ceiling, e.g., 30,000 ms.

Without jitter, the wait schedule looks like:

| Consecutive Failures | Delay Without Jitter |
| ---: | ---: |
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1,000 ms |
| 4 | 2,000 ms |
| 5 | 4,000 ms |
| 6 | 8,000 ms |
| 7 | 16,000 ms |
| 8 onward | Caps and stays at 30,000 ms |

**Important:** a delay cap does not limit the **number of retries**. With only `d_max` and no retry budget, a client can still retry every few tens of seconds forever.

### 4.1. Avoiding Overflow in Exponential Multiplication

Do not do this with `int` or unguarded `long`:

```java
// WRONG for large n: bit shift can overflow or behave unexpectedly.
long delay = 250L * (1L << retries);
```

A safe approach is to **multiply and cap step by step**, or check bounds before multiplying. For example:

```java
static long cappedCeilingMillis(int consecutiveFailures) {
    long cap = 250L;
    for (int i = 1; i < consecutiveFailures; i++) {
        cap = Math.min(30_000L, cap * 2L);
    }
    return cap;
}
```

In the example, once `30_000L` is reached it stops growing, keeping multiplication controlled. For other systems with very large caps, guard against overflow generally.

## 5. Jitter: Preventing Thousands of Clients from Reconnecting Together

If all clients experience a failure at time T and apply the exact same sequence 250, 500, 1,000, 2,000 ms, they tend to retry **at the exact same instants**. Jitter spreads the schedule out.

Common variants:

| Strategy | How Delay Is Chosen | Characteristics |
| --- | --- | --- |
| No jitter | `d_n` | Easily synchronizes into a retry storm |
| Full jitter | Random from 0 to `d_n` | Strong dispersion, lower average than ceiling |
| Equal jitter | `d_n/2` plus random from 0 to `d_n/2` | Avoids too many near-zero delays |
| Decorrelated jitter | Random based on previous delay, capped | Randomized from prior delay; requires state |

Example **full jitter**:

```java
import java.util.concurrent.ThreadLocalRandom;

long ceilingMs = cappedCeilingMillis(consecutiveFailures);
long delayMs = ThreadLocalRandom.current().nextLong(ceilingMs + 1L);
```

With a 4-second ceiling, each client picks a different delay between 0 and 4 seconds. Full jitter can pick **0 ms**; therefore it must be paired with a retry budget and overall limits. If the system requires a minimum pause, add a non-zero floor per policy.

**Do not use `Thread.sleep()` inside the `EventLoop` to implement backoff.** Use Netty's asynchronous scheduler.

## 6. Retry Limits Must Be Multi-Dimensional

Set **three separate limits**:

1. **Consecutive failures or attempt count:** e.g., stop after 12 consecutive failures.
2. **Maximum outage episode duration:** e.g., 10 minutes without a stable session.
3. **Active attempts and timers:** typically one attempt and at most one retry timer per logical endpoint.

Service/cluster-wide quotas can be added when managing thousands of endpoints or devices. Per-client limits alone are insufficient if the entire fleet fails simultaneously.

### 6.1. When to Reset Failure History?

Do not **reset backoff as soon as TCP connect succeeds**. A server may accept TCP and immediately close due to overload or misconfiguration; the client would loop through tiny delays forever.

An illustrative policy:

- If the connection stayed **stably READY for at least 30 seconds** before dropping, reset the failure counter and start a new outage episode.
- If the connection became READY and closed after 100 ms, treat it as **flapping** and keep increasing backoff.
- On an intentional stop, do not treat it as a failure triggering retries.

Stability should be tied to actual application readiness. If heartbeats are required, consider the session healthy only after heartbeat/readiness checks pass, rather than merely Channel active time.

### 6.2. When the Retry Budget Is Exceeded

Choose a clear action:

- Transition the client to **OFFLINE/DEGRADED** and report health status.
- Stop the reconnect timer, release incomplete Channels, and refuse new work.
- Allow operators or a circuit breaker to reopen once conditions change.
- For devices that must stay online, longer-interval retry waves may be used, but **must be governed by a higher-level policy** and global limits; do not turn the defined cap into disguised infinite retries.

## 7. Classify Errors Before Retrying

Not every connection error can be fixed by waiting longer.

| Error Category | Examples | Appropriate Reaction |
| --- | --- | --- |
| Transient network | Connection refused during server restart, timeout, temporary route loss | Backoff + jitter and bounded retries |
| Upstream overloaded | Server signals temporary status or closes due to overload | Longer backoff, honor trusted retry signals |
| Transient DNS | Resolver timeout, temporary error | Controlled retries; watch DNS caching |
| Misconfigured DNS/host | Permanently nonexistent hostname, wrong config | Alert on configuration, curb retries |
| Invalid TLS certificate/hostname | Untrusted CA, SAN mismatch, expired cert | **Stop / fail closed**, never disable verification to connect |
| TLS protocol/cipher mismatch | No common cipher suite | Fix compatibility policy intentionally; do not re-enable weak ciphers |
| Bad credentials | Revoked credential or expired token | Refresh credentials via secure flow; avoid blind retries |
| Intentional exit | User stop, application shutdown | Close and **do not** reconnect |

If an exception cannot be classified precisely, adopt a conservative policy: allow bounded transient retries, log enough diagnostic details, and never weaken security.

## 8. Netty Example: Asynchronous `ReconnectSupervisor`

The Java example below shows **one supervisor for one endpoint**, with all state serialized on **a single controlling EventLoop** (`owner`). I/O connections may belong to other EventLoops in the same `EventLoopGroup`, so every callback from a Channel is marshaled onto `owner` before mutating state.

Illustrative parameters:

- TCP connect timeout: 5 seconds (set on Bootstrap).
- TLS handshake timeout: 10 seconds (set on `SslHandler`).
- Base delay: 250 ms, backoff cap: 30 seconds, full jitter.
- Stop after 12 consecutive failures or a 10-minute outage episode.
- Reset counters only once the Channel has been READY for at least 30 seconds.

### 8.1. `ReconnectSupervisor`: Enforcing One Attempt and One Timer

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

final class ReconnectSupervisor {
    private static final long BASE_MS = 250L;
    private static final long MAX_BACKOFF_MS = 30_000L;
    private static final int MAX_CONSECUTIVE_FAILURES = 12;
    private static final long MAX_OUTAGE_NS =
        TimeUnit.MINUTES.toNanos(10);
    private static final long STABLE_NS =
        TimeUnit.SECONDS.toNanos(30);

    private final Bootstrap bootstrap;
    private final EventLoop owner;
    private final String host;
    private final int port;

    // All fields below are read/written only on owner EventLoop.
    private boolean running;
    private boolean connecting;
    private Channel candidate;
    private Channel active;
    private ScheduledFuture<?> retryTimer;
    private long generation;
    private long readySinceNanos;
    private long outageSinceNanos;
    private int consecutiveFailures;

    ReconnectSupervisor(Bootstrap bootstrap, EventLoop owner,
                        String host, int port) {
        this.bootstrap = bootstrap;
        this.owner = owner;
        this.host = host;
        this.port = port;
    }

    void start() {
        owner.execute(() -> {
            if (running) return;
            running = true;
            connecting = false;
            consecutiveFailures = 0;
            outageSinceNanos = System.nanoTime();
            connectOnce();
        });
    }

    void stop() {
        // Must be called before shutting down EventLoopGroup.
        owner.execute(() -> {
            running = false;
            generation++; // Invalidate callbacks from old attempts.

            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }

            Channel oldActive = active;
            Channel oldCandidate = candidate;
            active = null;
            candidate = null;
            connecting = false;

            if (oldActive != null) oldActive.close();
            if (oldCandidate != null
                    && oldCandidate != oldActive) {
                oldCandidate.close();
            }
        });
    }

    // Runs only on owner EventLoop.
    private void connectOnce() {
        if (!running || connecting
                || active != null || retryTimer != null) {
            return;
        }

        connecting = true;
        long token = ++generation;
        final ChannelFuture connectFuture;

        try {
            // No sync()/await(); this is asynchronous.
            connectFuture = bootstrap.connect(host, port);
        } catch (RuntimeException setupFailure) {
            connecting = false;
            scheduleRetry();
            return;
        }

        Channel channel = connectFuture.channel();
        candidate = channel;

        channel.closeFuture().addListener(ignored ->
            owner.execute(() -> onClosed(token, channel)));

        connectFuture.addListener((ChannelFutureListener) future ->
            owner.execute(() -> onTcpConnect(token, future)));
    }

    private void onTcpConnect(long token, ChannelFuture future) {
        Channel channel = future.channel();

        if (!running || token != generation
                || candidate != channel) {
            channel.close(); // Callback from an obsolete attempt.
            return;
        }

        if (!future.isSuccess() || !channel.isActive()) {
            failedCandidate(channel);
            return;
        }

        SslHandler tls =
            channel.pipeline().get(SslHandler.class);

        if (tls == null) {
            activate(token, channel); // Plain TCP.
            return;
        }

        // TLS must complete handshake and verification before READY.
        tls.handshakeFuture().addListener(handshake ->
            owner.execute(() -> {
                if (!running || token != generation
                        || candidate != channel) {
                    channel.close();
                    return;
                }

                if (handshake.isSuccess() && channel.isActive()) {
                    activate(token, channel);
                } else {
                    failedCandidate(channel);
                }
            }));
    }

    private void activate(long token, Channel channel) {
        if (!running || token != generation
                || candidate != channel) {
            channel.close();
            return;
        }

        candidate = null;
        connecting = false;
        active = channel;
        readySinceNanos = System.nanoTime();

        // Emit READY signal to the application layer here.
        // If protocol has an extra login/handshake step,
        // activate ONLY AFTER that step succeeds.
    }

    private void onClosed(long token, Channel channel) {
        if (!running || token != generation) {
            return;
        }

        if (candidate == channel) {
            // Closed before TCP/TLS handshake finished.
            failedCandidate(channel);
            return;
        }

        if (active != channel) {
            return; // Must not close/clear a different session.
        }

        active = null;

        long readyDuration =
            System.nanoTime() - readySinceNanos;
        if (readyDuration >= STABLE_NS) {
            // Stable success: start a new failure episode.
            consecutiveFailures = 0;
            outageSinceNanos = System.nanoTime();
        }

        scheduleRetry();
    }

    private void failedCandidate(Channel channel) {
        if (candidate != channel) return;

        candidate = null;
        connecting = false;
        channel.close();
        scheduleRetry();
    }

    private void scheduleRetry() {
        if (!running) return;

        consecutiveFailures++;
        long outageNanos =
            System.nanoTime() - outageSinceNanos;

        if (consecutiveFailures
                    >= MAX_CONSECUTIVE_FAILURES
                || outageNanos >= MAX_OUTAGE_NS) {
            // Terminal: emit OFFLINE metric/alert at a higher layer.
            running = false;
            return;
        }

        long ceiling = BASE_MS;
        for (int i = 1; i < consecutiveFailures; i++) {
            ceiling = Math.min(MAX_BACKOFF_MS, ceiling * 2L);
        }

        long delayMs =
            ThreadLocalRandom.current().nextLong(ceiling + 1L);

        retryTimer = owner.schedule(() -> {
            retryTimer = null;
            connectOnce();
        }, delayMs, TimeUnit.MILLISECONDS);
    }
}
```

**Technical invariants of the example:**

- `running` distinguishes active operation from a `stop()`ped system. No reconnect after stop.
- `connecting` and `candidate` prevent multiple concurrent attempts; `retryTimer` ensures at most one scheduled retry.
- `generation` increments on every attempt and on stop. TCP/TLS/close callbacks capture the token; old callbacks cannot mutate the current attempt's state.
- `active` is assigned only after the connection meets READY conditions. With TLS, TCP connect success alone does not qualify.
- `onClosed` handles only the matching session's Channel; an old Channel's `closeFuture` cannot wipe out the new active Channel.
- `failedCandidate` clears `candidate` **before** closing the Channel, so the subsequent `closeFuture` event does not trigger a second retry.
- Retry scheduling uses `EventLoop.schedule(...)`; no `Thread.sleep()`, `sync()`, or `await()` blocks the EventLoop.
- A connection that reaches READY and drops quickly still increments `consecutiveFailures`, curbing flapping.
- Once the budget is exceeded, it transitions to terminal OFFLINE. It never silently launches more attempts.

**Sample scope:** this is educational code focused on reconnect policy. Production needs application state callbacks, classification of terminal errors like invalid TLS certs, monitoring/tracing, connection and app-handshake deadlines, node-level retry budgets, and orderly shutdown. Calls to `owner.execute(...)` can also be rejected if the EventLoopGroup has already shut down; execute `stop()` and wait for resource cleanup **before** shutting down the group, and handle lifecycle errors at the application level.

### 8.2. Initializing `Bootstrap` and TLS Client

One way to set up a Netty 4.1 pipeline for line-based TCP over TLS:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLParameters;
import java.nio.charset.StandardCharsets;

String host = "api.example.com";
int port = 443;

NioEventLoopGroup ioGroup = new NioEventLoopGroup(2);
SslContext tlsContext = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .build();

Bootstrap bootstrap = new Bootstrap()
    .group(ioGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            SslHandler ssl = tlsContext.newHandler(
                channel.alloc(), host, port);

            // JSSE: verify peer hostname/SAN.
            SSLParameters params = ssl.engine().getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            ssl.engine().setSSLParameters(params);
            ssl.setHandshakeTimeoutMillis(10_000L);

            channel.pipeline().addLast("tls", ssl);
            channel.pipeline().addLast("frame",
                new LineBasedFrameDecoder(8 * 1024));
            channel.pipeline().addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8));
            channel.pipeline().addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8));

            // Add business handlers per Channel here.
            // Handlers must not send requests immediately on channelActive;
            // wait for supervisor to emit READY after TLS handshake.
        }
    });

ReconnectSupervisor reconnect =
    new ReconnectSupervisor(bootstrap, ioGroup.next(), host, port);
reconnect.start();

// During application shutdown:
// 1. reconnect.stop();
// 2. Wait for stop/Channel close operations to complete per lifecycle;
// 3. ioGroup.shutdownGracefully() and await from a thread outside EventLoop.
```

The endpoint `api.example.com:443` is only an illustrative name; the real protocol must match the server. `LineBasedFrameDecoder` is for a **custom line protocol**, not default HTTP just because port 443 is used. For HTTP/2 or WebSocket, substitute the corresponding pipeline/handshake.

Do not use `InsecureTrustManagerFactory` or disable hostname verification to work around TLS errors. If using an internal CA, provide the proper trust store and implement identity verification policy. With providers other than JDK, verify which endpoint identification mechanism the engine actually supports.

### 8.3. Two Guarantees the Sample Code Does Not Provide

**First:** the code focuses on connectivity; it **does not provide an API for sending data while offline**. The application layer must decide to fail fast or use a bounded queue until READY. Do not push thousands of `Channel.write(...)` calls into a Channel that has not finished handshaking.

**Second:** controller state is updated on `owner`, while connect `ChannelFuture` and `SslHandler.handshakeFuture()` may complete on another EventLoop. Marshaling callbacks onto `owner` prevents data races. If the EventLoopGroup is shutting down, separate lifecycle handling is needed for rejected callbacks.

## 9. Why Are Single-Flight and Generation Guards Important?

Random delay alone is not enough. A common bug:

```text
Attempt A starts, TCP connect pending.
Application timeout triggers attempt B.
Attempt B succeeds, sets Channel B as active.
Attempt A finishes late and overwrites Channel B.
Channel A closes later, callback clears active regardless of owner.
```

This is a **stale callback** race.

### 9.1. How to Prevent It

- Every attempt gets a monotonically increasing `generation/token`.
- Only callbacks of the current attempt may mutate controller state.
- Every callback holds a reference to its **exact Channel** and never blindly accesses a global "latest channel" variable to close it.
- `stop()` increments generation, cancels the timer, and closes both candidate and active Channels.
- When a connection has a TLS/app handshake, the attempt stays in **CONNECTING/HANDSHAKING** and is not activated until ready.
- After reconnecting, pending requests from the old Channel belong to the old session; never route an old response into a new pending map merely because request IDs match.

Generation does not replace auth, sessions, or idempotency. It only protects **client-side lifecycle ownership**.

## 10. Heartbeats and Half-Open Connection Detection

When a network cable is silently cut, a Channel may still report active for a while. Reconnect only starts once the application **detects** the failure.

Detection mechanisms can include:

- TCP keepalive (usually long cycles; OS-dependent).
- Netty's `IdleStateHandler` to detect intervals without reads/writes.
- Protocol Ping/Pong (e.g., WebSocket control frames).
- Application heartbeats with explicit sequences/timeouts.
- Request deadlines, write timeouts, and health check results.

`IdleStateHandler` emits idle events over time; it **does not by itself prove the peer is dead**. You need a rule: send Ping at some point, wait for a valid Pong within a deadline, then close the Channel if no reply arrives. Once closed, `closeFuture` triggers the reconnect state machine.

Configuration skeleton example:

```java
import io.netty.handler.timeout.IdleStateHandler;
import java.util.concurrent.TimeUnit;

// Inside pipeline; business handler must handle IdleStateEvent
// and send heartbeats/close according to the protocol.
channel.pipeline().addLast(
    "idle",
    new IdleStateHandler(60, 20, 0, TimeUnit.SECONDS)
);
```

Do not keep sending Pings endlessly when upstream is overloaded. Heartbeats also need in-flight limits and timeouts; over TLS/WebSocket, use appropriate protocol control frames.

## 11. Handling In-Flight Requests and Data While Offline

The biggest challenge is not merely "reconnecting", but **what happens to requests already sent without a response**.

| Data / Request Type | Recommended Policy |
| --- | --- |
| Idempotent read query | Fail the old request and retry with limits if deadline remains |
| Order creation / money transfer | Never retry blindly; use idempotency keys, status lookups, or reconciliation |
| Best-effort telemetry | Allow dropping/coalescing with metrics; bounded queue |
| Mandatory event log delivery | Durable storage, sequences/offsets, ACKs, and replay |
| Latest-state dashboard | Keep only the latest state, replacing older updates |
| WebSocket subscriptions | Resubscribe after reconnect; reconcile offsets/snapshots to avoid gaps |

### 11.1. Do Not Confuse Three Distinct Events

- `writeAndFlush` completes successfully: Netty/transport finished that write operation; it **does not** prove the server processed business logic.
- Connection drops: does not prove the request was never executed.
- New connection reaches READY: does not mean pending requests on the old connection automatically migrate to the new one.

In RPC/clients with correlation IDs, each `ConnectionSession` needs its own pending map or a scoped correlation key `(epoch, requestId)`. When the old Channel closes, fail and clean up pending entries/timers per policy. Late responses from an old session must not complete new requests.

### 11.2. Offline Queues Must Be Bounded

If choosing to buffer while offline, enforce:

1. Max item count and max bytes, counting payloads already scheduled even before entering the queue.
2. Max age/deadline to evict expired requests.
3. Full-queue policy: reject, coalesce, drop, or store-and-forward matching business needs.
4. Ordering and retry semantics after reconnect; do not flush the entire queue in a single EventLoop turn.
5. Outbound throttling using `Channel.isWritable()`, `WriteBufferWaterMark`, and remaining quotas.

**Wrong:** allocating `ByteBuf` for 100,000 messages while offline and holding them indefinitely. Beyond heap, direct memory and reference counts can overload the node.

## 12. Combining Reconnect with Backpressure

A freshly reconnected Channel can suddenly receive a backlog of offline messages at once. If the application calls `writeAndFlush()` without checking load, the outbound buffer can balloon right after READY.

```mermaid
flowchart LR
    A[Bounded offline queue] --> B{Channel READY?}
    B -->|No| C[Fail fast or hold with TTL]
    B -->|Yes| D{isWritable + quota left?}
    D -->|Yes| E[Send a bounded batch]
    D -->|No| F[Wait for writability/credit]
    E --> G[Write futures + app ACKs]
    G --> H[Update quota, drain next]
```

- `WriteBufferWaterMark` toggles whether the channel is writable as pending outbound bytes change; it is **not** a hard memory cap.
- `channelWritabilityChanged` allows resuming queue draining in an event-driven way.
- If using `EventLoop.schedule` or `execute` to enqueue bursts of tasks, enforce quotas **before scheduling**; task queues can accumulate too.
- When the server has just recovered, avoid sending huge simultaneous retry bursts that overload it again. Throttle batches, use token buckets, or send based on ACK/credit.
- Choose a clear `ByteBuf` policy: proper `retain()/copy/release` lifecycle; never reuse a buffer whose ownership was handed to Netty.

## 13. Timeouts, Backoff, and Deadlines Must Be Independent

Three timeout concepts easily confused:

| Component | Purpose |
| --- | --- |
| Connect timeout | Prevents a single attempt from waiting forever on TCP connect |
| Handshake / app readiness timeout | Prevents hanging indefinitely when TLS/login never finishes |
| Request deadline | Prevents a business request from stretching across unlimited reconnects |

In addition, **retry backoff delay** is the wait between attempts. Never treat that delay as a substitute for timeouts.

Timeline example:

```text
T0      Start connect attempt #1
T0+5s   TCP connect timeout
        Pick full jitter from ceiling=250 ms
T0+...  Attempt #2 starts
        TCP OK, TLS handshake waits up to 10 s
        TLS fails due to transient network error
        Pick full jitter from ceiling=500 ms
...
T0+...  If 12 failures or outage >10 min: stop
```

A request with a 15-second deadline must not be kept waiting 10 minutes just because the controller has not exhausted its retry budget. **Application-level** request deadlines must be enforced independently.

If a connect handshake fails due to an untrusted certificate, do not wait through 12 attempts before acknowledging a configuration error. Error classification should allow **immediate terminal failure**, emitting diagnostic info without secrets.

## 14. Endpoint Changes and Failover

In multi-upstream environments, you can use:

- DNS/service discovery to refresh endpoints.
- A load balancer or list of fallback servers.
- Per-endpoint circuit breakers.
- Policies avoiding a recently failed endpoint while healthy endpoints exist.

Do not reset the retry budget by endlessly cycling among multiple endpoints. With an endpoint list, cap **total attempts**, concurrent connects, and client-wide outage duration.

When switching endpoints while an old attempt is still connecting:

1. Increment the generation or swap the epoch token.
2. Cancel the retry timer and close invalid candidates and active Channels if policy dictates.
3. Pick the new target and start a new attempt within budget.
4. Discard late callbacks from the old attempt.
5. With TLS, verify the hostname of the **actually selected endpoint** and its matching SNI; never use trust-all.

When multiple upstreams operate on business state, failover must account for unsynchronized replica data. A successful TCP reconnect does not guarantee consistency or data access permissions.

## 15. Monitoring and Operations

| Metric | Question to Answer |
| --- | --- |
| `reconnect_attempt_total` | Retry frequency by error category? |
| `reconnect_success_total` | How many attempts reach READY? |
| `reconnect_terminal_total` | How many clients hit budget or non-retryable errors? |
| `connect_latency_ms` | How long does TCP connect take? |
| `tls_handshake_latency_ms` | Is TLS handshake behaving abnormally? |
| `reconnect_delay_ms` histogram | How are backoff/jitter delays actually distributed? |
| `connection_uptime_ms` | Is flapping occurring? |
| `active_channels`, `connecting_channels` | Any leaked Channels or multiple concurrent attempts? |
| `offline_queue_bytes`, `offline_queue_items` | How much data builds up during outages? |
| `pending_requests` and deadline exceeded | Are old requests getting stuck? |
| `channels_unwritable` | Backpressure right after reconnect? |
| `eventloop_lag_ms`, heap/direct memory/RSS | Are retries stalling I/O or exhausting RAM? |

Log attempt category, endpoint, generation, and failure cause at an appropriate level. Avoid using attempt IDs or Channels as high-cardinality metric labels; keep fine-grained details in controlled logs/traces.

When an upstream cluster recovers simultaneously, watch TLS load, accept rate, latency, and rejection errors to assess system-wide jitter effectiveness.

## 16. Testing Reconnects with Netty

`EmbeddedChannel` is useful for testing pipeline, handler, and Channel-adjacent lifecycle logic. However, it **does not replace** real integration tests for DNS, connect timeouts, TLS handshakes, TCP half-open states, routing, and network partitions.

### 16.1. Core Test Cases

| Case | Expected Outcome |
| --- | --- |
| TCP connect fails once then succeeds | Scheduled delay occurs; no busy-loop |
| Consecutive failures | Ceiling grows exponentially without exceeding cap |
| Many clients fail simultaneously | Jitter spreads out retry schedules |
| Reaches 12 consecutive failures | Stops creating new attempts |
| Over 10 minutes without stable recovery | Transitions to OFFLINE per budget |
| Connection READY > 30 s then drops | Counter resets for a new outage episode |
| READY then closes after 100 ms repeatedly | Backoff keeps increasing, does not reset on each TCP connect |
| `start()` called twice | Still only one active attempt |
| `stop()` called while retry timer pending | Timer cancelled, no new connects |
| `stop()` called while TCP connect pending | Old callback cannot activate Channel |
| TLS handshake fails | Does not signal READY or send requests |
| TLS certificate identity mismatch | Fails closed; does not disable verification |
| Attempt A completes after attempt B | Generation guard rejects callback A |
| Old Channel closes after B is READY | Does not accidentally clear Channel B |
| Network recovers while client sends offline burst | Quotas/writability prevent unbounded backlog |
| Pending request from old session | Future times out/fails properly; never matches response to new session |

### 16.2. How to Test Time and Jitter

Do not write unit tests relying on `Thread.sleep(500)` to infer correct delays. For a production controller, extract:

- `BackoffPolicy`: pure function computing ceiling/delay from failure count.
- `RandomSource`: generator that can return fixed values in tests.
- `Clock/Ticker`: monotonic time source for deterministic time testing.
- `Scheduler`: scheduling interface capable of recording delays without waiting in real time.

Invariants to assert:

```text
0 <= delay <= cappedCeiling(failureCount)
cappedCeiling(n+1) >= cappedCeiling(n)
cappedCeiling(n) <= maxBackoff
activeAttemptCount <= 1
scheduledRetryTimerCount <= 1
stop() => no further reconnect attempts
staleGeneration => no modification of active Channel
```

`ReconnectSupervisor` above uses `System.nanoTime()`, `ThreadLocalRandom`, and the Netty scheduler directly for readability. For deterministic tests, **inject clock, jitter, and scheduler** instead of controlling time with sleep.

### 16.3. Integration Tests with Real Sockets

1. Use a test TCP/TLS server on a port that can be started and stopped.
2. Start the client while the server is down; observe attempts, delays, and limits.
3. Start the server; verify the client reaches READY once.
4. Abruptly stop the server and restart repeatedly to test flapping.
5. Simulate network packet drops instead of TCP close; verify heartbeat detection.
6. Test wrong TLS certificate / changed CA and verify fail-closed behavior.
7. Enqueue data into a bounded offline queue; verify reconnect causes no write burst leading to OOM.
8. Stop the client while connecting and while waiting on a timer; verify no unintended reconnects occur.

Test both **recovery after failure** and **systems that do not recover**. The latter is especially important for catching infinite loops, timer leaks, and unbounded queues.

## 17. Common Implementation Mistakes

| Mistake | Consequence | How to Fix? |
| --- | --- | --- |
| Retry immediately after every failure | Busy-loop and retry storm | Backoff + jitter |
| Max delay set, but no max attempt limit | Infinite retries | Failure count / outage duration budget |
| `Thread.sleep()` on the EventLoop | Blocks I/O for multiple Channels | `EventLoop.schedule()` |
| Calling `connect().sync()` inside a Netty callback | Can block or deadlock | `ChannelFutureListener` |
| No limit on concurrent attempts | Multiple live connections, races | Single-flight state machine |
| Using only a `connected` boolean | Old callback overwrites new state | Generation/token + owner Channel |
| Marking READY immediately on TCP connect | TLS/login may still be incomplete | Gate on handshake completion |
| Resetting failures immediately on TCP connect | Hot reconnect loop when server accepts then closes | Reset after healthy/stable interval |
| Bypassing untrusted CA errors with trust-all | MITM security failure | Fail closed, fix certs/trust store |
| Not cancelling timer on stop | Connections respawn after shutdown | Cancel timer, increment generation |
| Unbounded offline queue | Heap and direct memory grow | Byte/count quotas and deadlines |
| Flushing entire queue right on reconnect | Outbound buffer swells, server overloaded | Bounded batches, `isWritable()` |
| Retrying transactional requests regardless of side effects | Duplicate transactions/orders | Idempotency key, ACK/status query |
| Forgetting pending requests on the old Channel | Hung futures, stale responses | Per-Channel/epoch session, cleanup |
| Shutting down EventLoop before stop | Rejected timers/callbacks, messy cleanup | Shut down in lifecycle order |
| No flapping metrics | Hard to spot connections that "succeed" then drop immediately | Uptime, reason, delay histogram |

## 18. Implementation Checklist

Before deploying reconnects to production, ensure:

1. Each logical endpoint has one controller with a state machine and **single-flight attempts**.
2. TCP connect, TLS, and application handshakes have separate timeouts, identity verification, and readiness checks.
3. Exponential backoff is capped, has jitter, and enforces **both attempt-count and outage-duration budgets**.
4. Failure history resets after a sufficiently stable connection, not on every TCP connect.
5. Callbacks from old attempts/Channels are rejected by generation/identity guards.
6. `stop()` cancels timers, closes candidate/active Channels, and prevents post-shutdown reconnects.
7. Pending requests/offline queues are bounded, cleaned up, and retried according to business semantics.
8. Outbound draining has quotas, respects writability, and never blocks the EventLoop.
9. Logs/metrics classify connection failures, TLS issues, flapping, and exhausted retry budgets.
10. Deterministic timing unit tests and real network/TLS integration tests exist.

## 19. Self-Check Questions

1. Why is capping backoff at 30 seconds insufficient to prevent infinite retries?
2. How does full jitter differ from equal jitter? When might you add a delay floor?
3. Why must both connect timeout and handshake timeout be maintained?
4. Why is TCP connect success insufficient to transition to READY when using TLS?
5. If a Channel becomes active and immediately closes, why should backoff not be reset?
6. What is the role of `generation` when attempt A completes after attempt B has been selected?
7. When a client calls `stop()` while a timer is waiting, what must be done so an old callback cannot open a new connection?
8. Distinguish retryable network errors from invalid CA/hostname certificate errors.
9. When a money-transfer request receives no response and the client reconnects, should it be resent immediately?
10. If the offline queue is bounded yet the EventLoop task queue is unbounded, is there still memory pressure risk?
11. Does using `IdleStateHandler` by itself prove the peer is dead?
12. Why must both Channel uptime and successful connect count be measured?
13. How can you write tests for jitter and retry budgets without `Thread.sleep()`?
14. What must be added if the protocol supports multiple upstream endpoints for failover?

## 20. References

- **Netty 4.1 API:** `Bootstrap`, `ChannelFuture`, `ChannelFutureListener`, `Channel.closeFuture()`, `EventLoop.schedule()`, `ChannelOption.CONNECT_TIMEOUT_MILLIS`.
- **Netty 4.1 API:** `SslHandler.handshakeFuture()`, `IdleStateHandler`, `Channel.isWritable()`, `WriteBufferWaterMark`, `EmbeddedChannel`.
- **Java concurrency:** `ScheduledFuture`, `ThreadLocalRandom`, `TimeUnit`, and monotonic clock via `System.nanoTime()`.
- **Retry patterns:** exponential backoff, full/equal/decorrelated jitter, retry budgets, circuit breakers, single-flight, and idempotency.
- **TLS:** certificate and hostname verification principles, and never downgrading security settings to "fix" handshake errors.

> **Key takeaway:** Safe reconnecting is not just "calling `connect()` one more time." It is a **controlled asynchronous lifecycle**: timing retries properly, randomizing schedules, bounding attempts and outage duration, verifying readiness, rejecting stale callbacks, and preventing data from accumulating while the path has not yet recovered.
