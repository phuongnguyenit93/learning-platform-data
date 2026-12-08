# Connection Reuse and Connection Pool Design

## 1. The Problem: Why Shouldn't a TCP Client Open a Socket for Every Request?

Imagine a Java service calling a TCP backend 2,000 times per second. If every request followed the cycle `connect → send → receive → close`, the service would constantly create sockets, execute TCP handshakes, allocate ephemeral ports, instantiate `Channel`/`ChannelPipeline` objects, and tear down resources.

With TLS, each new connection may also incur a TLS handshake and peer verification. Even with TLS session resumption, reopening connections still carries overhead and is not equivalent to keeping a persistent TCP connection open.

**Connection reuse** means keeping a live TCP connection open across multiple message exchanges according to the application protocol contract. A **connection pool** manages a collection of connections, leases them to callers, and enforces resource caps—typically via three operations: `acquire → use → release`.

The lesson **"Connection Reuse and Connection Pool Design"** belongs to the **TCP client** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**. The goal of module `RUNTIME_NETWORK_ENGINE_NETTY` is to build asynchronous network clients/servers with Netty; understand `EventLoop`, `Channel`, handler pipelines, codecs, TCP/UDP, `ByteBuf`/reference counting, backpressure, and TLS; test with `EmbeddedChannel`; and avoid blocking the EventLoop.

After studying this lesson, you should be able to:

- Distinguish a single persistent TCP Channel from a pool of multiple Channels.
- Distinguish an active `Channel`, a truly usable Channel, and an **idle** connection.
- Configure `maxConnections`, `maxPendingAcquires`, timeouts, and work queues.
- Understand that pool leasing is safe only when the protocol defines **when an exchange finishes**.
- Use `Bootstrap`, `FixedChannelPool`, `ChannelPoolHandler`, `Future`s, and listeners without blocking the EventLoop.
- Handle stale connections, TLS/auth state, backpressure, retries, and shutdown.
- Test state isolation with `EmbeddedChannel` and pool behavior with loopback integration tests.

## 2. One TCP Connection Does Not Mean One Request

### 2.1. TCP Is a Byte Stream with No Message Boundaries

An `NioSocketChannel` represents one TCP connection. It can carry many requests and responses, yet TCP itself does not tell you where a request ends, which response matches which request, or when the connection can be reused.

Simple protocol example:

```text
Client                                  Server
   |--- TCP connect ---------------------->|
   |<-- TCP established -------------------|
   |--- frame REQUEST#1 ------------------>|
   |<-- frame RESPONSE#1 ------------------|
   |--- frame REQUEST#2 ------------------>|
   |<-- frame RESPONSE#2 ------------------|
   |--- frame REQUEST#3 ------------------>|
   |<-- frame RESPONSE#3 ------------------|
   |--- TCP close ------------------------>|
```

All three transactions travel over **one** Channel. That works only when both the protocol and server support consecutive exchanges on the same connection.

To reuse safely, both sides must agree on:

- Framing: length-field, fixed-length, or delimiter-based.
- Response completion: does one complete response end the request, or do more parts follow?
- In-flight concurrency: can multiple requests await responses simultaneously?
- Correlation: is there a request ID to match responses back to callers?
- Error/close semantics: after a timeout, parse error, or auth failure, is the connection still reusable?
- Session semantics: does the connection carry per-user, per-tenant, per-transaction, or authentication state?

### 2.2. Active Channel Does Not Mean Reusable

A Channel can have `isActive() == true` yet still be unready to serve a new exchange:

| State | Can `isActive()` be true? | Can it be leased to a new request? |
| --- | --- | --- |
| TCP connected, TLS handshake unfinished | Yes | Not yet, if the app requires TLS. |
| TLS ready, authenticating | Yes | Not yet, if protocol requires auth before business traffic. |
| Awaiting prior request's response | Yes | Only if protocol supports multiplexing/concurrent in-flight. |
| Holding an exclusive transaction/session | Yes | No, not for a different caller. |
| Outbound buffer non-writable | Yes | Throttle/pause producers; do not blindly treat as usable. |
| Response decoded completely, zero in-flight | Yes | Yes, if state is clean. |
| Draining prior to shutdown | Yes | Do not grant new leases. |

`Channel.isWritable()` signals outbound backpressure, not proof that an application exchange completed. Nor does `Channel.isActive()` replace protocol-level health checks.

### 2.3. Reuse vs. Reconnect

- **Reuse:** using an existing usable socket/Channel again without a new TCP handshake.
- **Reconnect:** opening a fresh socket/Channel after an old one died or was evicted from the pool.
- **Retry:** re-executing an operation; may run on a different connection and risks duplicate execution.
- **Pool warm-up:** pre-opening connections before callers arrive; requires bounds and readiness checks.

Reconnecting never revives a closed Channel; you must allocate a new Channel with a fresh pipeline. Retrying is not automatically safe unless requests are idempotent.

## 3. Two Reuse Models: Sequential and Multiplexed

### 3.1. Single-Flight / Exclusive Lease

One connection carries **at most one in-flight request** at a time:

```mermaid
sequenceDiagram
    participant A as Caller A
    participant P as ConnectionPool
    participant C as TCP Channel X
    participant S as Server
    A->>P: acquire()
    P-->>A: lease Channel X
    A->>C: REQUEST A
    C->>S: frame A
    S-->>C: frame RESPONSE A
    C-->>A: decoded response
    A->>P: release(Channel X)
    Note over P,C: Return only once exchange truly finishes
```

This is easy to reason about: the pool never lends the same Channel to two callers concurrently. It fits protocols lacking request IDs, disallowing out-of-order replies, or requiring sequential state.

**Critical point:** `ChannelFuture` completion from `writeAndFlush` only confirms Netty/transport processed the write per contract; **it does not prove the server received, processed, or replied**. For request–response protocols, **never release the lease right after write future success**. Release only after the complete response arrives or the exchange concludes per protocol.

### 3.2. Multiplexing / Multiple Concurrent Requests

One Channel carries multiple in-flight requests. Messages typically include a request ID or stream ID:

```text
REQUEST id=100  ───────────────>
REQUEST id=101  ───────────────>
               <─────────────── RESPONSE id=101
               <─────────────── RESPONSE id=100
```

Here, two responses may arrive out of order if the protocol permits. The client maintains `pendingById` to match each response to its promise. When supporting multiplexing, **the Channel ownership model differs from an exclusive connection pool**:

- One Channel can serve multiple callers simultaneously.
- Enforce `maxInFlightPerChannel` and client-wide total in-flight limits.
- Each response needs a correlation ID or stream ID.
- Timeouts/cancellations must evict only that specific request without releasing the Channel prematurely.
- Framing, flow control, server push, and unsolicited messages need explicit policies.

Do not mechanically stretch an exclusive `FixedChannelPool` to represent multiplexing. For example, HTTP/2 multiplexes streams at the protocol layer; pooling connections and streams works differently than non-pipelined HTTP/1.1 one-request-per-connection pools.

### 3.3. Pipelining Is Not Multiplexing

A protocol may allow sending requests A and B back-to-back before receiving replies, while requiring responses to return strictly in order. That is ordered pipelining, not out-of-order multiplexing. If request B is fast while response A is slow, B suffers **head-of-line blocking** at the application layer.

Pick your model based on the protocol spec and server behavior, not simply because Netty lets you call `writeAndFlush` repeatedly.

## 4. A Pool Operates as a Lease Manager

### 4.1. Basic Lifecycle

```mermaid
flowchart TD
    A["Caller requests connection"] --> B{"Healthy idle Channel available?"}
    B -->|Yes| C["Acquire lease"]
    B -->|No| D{"Connections below max?"}
    D -->|Yes| E["Connect + TLS/auth readiness"]
    E -->|Success| C
    E -->|Failure| F["Fail request / retry per policy"]
    D -->|No| G{"Pending acquires within quota?"}
    G -->|Yes| H["Queue acquire with timeout"]
    H --> B
    G -->|No| I["Reject overload early"]
    C --> J["Send request, await full exchange"]
    J --> K{"Channel still usable?"}
    K -->|Yes| L["Release back to idle pool"]
    K -->|No| M["Close and discard Channel"]
    L --> B
```

This diagram shows general logic. Concrete implementations may choose different connection policies, waiter ordering, and health checks. Never spin-poll when no connection is free: use `Future`s and callbacks.

### 4.2. Distinguish acquire, release, and close

| Operation | Meaning | Common Mistake |
| --- | --- | --- |
| `acquire()` | Borrow exclusive use of a Channel from pool | Unbounded requests without acquire timeout |
| `release(ch)` | Return Channel after a clean exchange | Releasing right on write, routing late reply to next caller |
| `ch.close()` | Close the socket/Channel | Confusing close with releasing back to the pool |
| `pool.close()` | Stop pool, clean up connections per API | Closing while in-flight without a drain policy |
| Reconnect | Open a new Channel to replace a dead one | Trying to reuse a closed Channel |

Callers must never grab an arbitrary Channel from the pool without acquiring it. Once released, a Channel no longer belongs to the prior caller; guard all late async callbacks against writing onto a lease already granted to someone else.

### 4.3. Resources Managed by a Pool

Each TCP Channel consumes:

- Socket/file descriptor and kernel buffers.
- Heap/native buffers and `ByteBuf` allocator state.
- `ChannelPipeline` with decoder cumulation buffers.
- TLS handshake/session state and crypto buffers.
- Timers, idle handlers, and application session state.
- Pending writes/responses and request deadlines.
- Connection-specific metrics and listener references.

Thus `maxConnections` is a real resource bound, not merely a throughput knob. `maxPendingAcquires` is equally vital because every waiter holds request payloads, callbacks, and promise objects.

## 5. Single Persistent Channel: A Simpler Step Before Pooling

### 5.1. Client Bootstrap Opening One Channel

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

import java.net.InetSocketAddress;

public final class PersistentTcpClient {
    private final EventLoopGroup group = new NioEventLoopGroup(1);

    public ChannelFuture connect(String host, int port) {
        Bootstrap bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.TCP_NODELAY, true)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    // Framing + message decoder + encoder + client handler.
                    ch.pipeline().addLast(new ClientProtocolHandler());
                }
            });

        return bootstrap.connect(new InetSocketAddress(host, port));
    }

    public void close() {
        group.shutdownGracefully();
    }
}
```

`ClientProtocolHandler` is an application-written handler. This example highlights async connect and Channel reuse; in real systems, add framing/TLS/heartbeats and close/reconnect handling.

`connect()` returns a `ChannelFuture` immediately. Attach a listener:

```java
ChannelFuture connecting = client.connect("127.0.0.1", 9000);
connecting.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        onConnectFailed(f.cause());
        return;
    }

    Channel channel = f.channel();
    // Retain Channel in an owner with clear lifecycle.
    // Send business requests only after TLS/auth readiness if required.
});
```

`onConnectFailed` is an application error handler. Never call `sync()`, `await()`, or `Future.get()` inside the EventLoop to wait for connection completion.

### 5.2. When One Connection Is Enough

A single long-lived Channel can be the right choice when:

- Transactions occur strictly sequentially on one stream.
- Throughput is modest and the backend keeps connections stable.
- The protocol/session requires one dedicated connection.
- The app has a single coordinating writer and a decoder with clear request correlation.

However, a single Channel becomes a bottleneck when concurrent in-flight requests serialize, a slow peer/client stalls reads, head-of-line blocking occurs, or one socket error disrupts all traffic.

**A pool is not a mandatory upgrade.** Before adding a pool, measure request latency, handshake cost, saturation, and throughput on a single Channel.

## 6. Parameters Driving Pool Configuration

| Parameter | Purpose | Consequence of Misconfiguration |
| --- | --- | --- |
| `maxConnections` | Caps concurrent Channels open to one origin/pool key | Too low: lease contention; too high: FD, TLS, memory, backend overload |
| `minIdle`/warm connections | Keeps idle connections ready if supported | Too large: wasted idle resources; too small: cold-start latency |
| `maxPendingAcquires` | Caps callers waiting for connections | Unbounded queue risks memory exhaustion |
| `acquireTimeout` | Caps time queued waiting for a lease | Missing timeout yields unbounded tail latency |
| `connectTimeout` | Caps TCP connect | Does not cover TLS/auth/request timeouts |
| `handshakeTimeout` | Caps TLS handshake | Hung handshakes pin connection slots |
| `requestDeadline` | End-to-end time from request start to final result | Must cover queue, connect, handshake, write, and response |
| `maxIdleTime` | Max idle time before eviction if implemented | Stale idle sockets may get leased |
| `maxConnectionLifetime` | Max age if policy rotates connections | Must drain rather than closing mid-exchange |
| Health check | Verifies Channel usability on acquire/release | `isActive()` misses half-open TCP sockets |
| `maxInFlightPerChannel` | Concurrent requests per Channel for multiplexed protocols | Unbounded in-flight grows backlogs/direct memory |

Not all of these are constructor parameters on `FixedChannelPool`. Several require logic in a client manager: idle eviction, TLS readiness, max lifetime, request deadlines, and multiplex scheduling.

### 6.1. Pool Keys Must Not Be Shared Arbitrarily

A pool usually maps to an **exact endpoint and connection context**:

- Host/IP, port, transport/proxy route.
- TLS server name (SNI), expected hostname, ALPN, and trust/auth policy.
- Client certificate/identity, tenant, or authorization scope if connections hold such state.
- Protocol version/codec profile and compression settings.
- Connection-scoped credentials/sessions if required by the protocol.

Never share a Channel authenticated under tenant A's identity with tenant B just because both share `host:port`. Even if the transport protocol carries no connection-scoped identity, prove complete per-request isolation before reusing across tenants.

### 6.2. One Pool per Origin or One System-Wide Pool?

Separate pools per origin simplify connection caps and keep one slow backend from starving others. Yet with thousands of origins/tenants, one pool per key causes **pool explosion**: thousands of pools × several idle connections = huge socket/FD/thread/timer counts.

Manage pool lifecycles by key using bounded caches, idle eviction, closing unused pools, and enforcing process-wide caps.

## 7. Netty FixedChannelPool and ChannelPoolHandler

### 7.1. Core APIs

Netty 4.1.x provides standard abstractions:

- `SimpleChannelPool`: manages Channel reuse without enforcing a fixed cap on concurrent connections.
- `FixedChannelPool`: extends `SimpleChannelPool` with connection limits and pending acquire management.
- `ChannelPoolHandler`: callbacks when Channels are created, acquired, or released.
- `Future<Channel>` from `acquire()`; `Future<Void>` from `release(channel)`.
- `ChannelHealthChecker`: evaluates whether a Channel is reusable; can be asynchronous.

Pools **do not write decoders, correlate request IDs, or ensure idempotent retries**. They handle connection leasing and reclamation, not full RPC client semantics.

### 7.2. Minimal Pool Initialization

Illustrative protocol: each request is `[4-byte unsigned length][payload]`, and each response uses the same big-endian framing, capped at 64 KiB response payloads. The backend returns **exactly one response per request**, with no server push or pipelining. One Channel carries **one in-flight request** while leased.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.pool.ChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;

final class PooledClientFactory {
    static final int MAX_PAYLOAD = 64 * 1024;

    static FixedChannelPool create(
            EventLoopGroup group, String host, int port) {
        Bootstrap bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .remoteAddress(new InetSocketAddress(host, port))
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
            .option(ChannelOption.TCP_NODELAY, true);

        ChannelPoolHandler initializer = new ChannelPoolHandler() {
            @Override
            public void channelCreated(Channel ch) {
                ch.pipeline().addLast("frameDecoder",
                    new LengthFieldBasedFrameDecoder(
                        MAX_PAYLOAD + 4, 0, 4, 0, 4));
                ch.pipeline().addLast("lengthPrepender",
                    new LengthFieldPrepender(4));
                ch.pipeline().addLast("singleFlight",
                    new SingleFlightHandler());
            }

            @Override
            public void channelAcquired(Channel ch) {
                // Record metrics / attach lease metadata if needed.
            }

            @Override
            public void channelReleased(Channel ch) {
                // Record metrics; do not manually release request ByteBufs.
            }
        };

        return new FixedChannelPool(
            bootstrap, initializer,
            ChannelHealthChecker.ACTIVE,
            FixedChannelPool.AcquireTimeoutAction.FAIL,
            500L, // Wait at most 500 ms to acquire.
            8,    // Max 8 connections.
            64    // Max 64 pending acquires.
        );
    }
}
```

`SingleFlightHandler` is the per-Channel handler defined in the next section. Here:

- The frame decoder strips the 4-byte length, delivering pure response payloads to the handler.
- `MAX_PAYLOAD + 4` caps header + payload in the decoder.
- Outbound `LengthFieldPrepender` runs from `SingleFlightHandler` back toward HEAD when writing `ByteBuf`s.
- `channelCreated` builds fresh handlers whenever the pool opens a new Channel.
- 8, 64, and 500 ms are illustrative max connections, max pending acquires, and acquire timeout; tune for traffic, SLA, and backend limits.
- Each Channel keeps its own pipeline/decoder state; never share `SingleFlightHandler` across Channels.

`FixedChannelPool(bootstrap, handler, maxConnections)` is a simpler overload using Netty defaults. The example uses the overload specifying an explicit health checker, `AcquireTimeoutAction.FAIL`, timeout, and pending acquire cap (standard in Netty 4.1.x; verify your exact version). `ACTIVE` health checking checks only Channel status—not TLS/auth readiness or leftover stale responses. Production also needs global request quotas outside the pool.

### 7.3. A Connection Pool Is Not Just a Map of Channels

A `Map<Host, Channel>` cannot safely substitute for a pool under concurrent callers: you must manage busy/idle states, waiters, health, lifecycles, timeouts, failures, cleanup, and ownership. A pool is a **lease state machine**, not a mere collection.

## 8. Example: Single-Flight Request–Response on a Leased Channel

In this example, the backend receives `[4-byte length][payload]` and returns **exactly one** response frame per request. The pool lets only one caller own a Channel per lease. The protocol has no server push or multiplexing.

### 8.1. Handler Holding One Pending Response per Channel

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Promise;
import java.nio.channels.ClosedChannelException;

public final class SingleFlightHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private ChannelHandlerContext context;
    private Promise<byte[]> pending;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    // Call on the acquired Channel's EventLoop.
    public void send(byte[] request, Promise<byte[]> response) {
        if (!context.executor().inEventLoop()) {
            throw new IllegalStateException("Wrong EventLoop");
        }
        if (pending != null) {
            response.tryFailure(new IllegalStateException(
                "Another request is in flight"));
            return;
        }
        if (!context.channel().isActive()) {
            response.tryFailure(new ClosedChannelException());
            return;
        }

        pending = response;
        ByteBuf outbound = Unpooled.wrappedBuffer(request.clone());
        context.writeAndFlush(outbound).addListener(
            (ChannelFutureListener) written -> {
                if (!written.isSuccess() && pending == response) {
                    abort(written.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        Promise<byte[]> result = pending;
        if (result == null) {
            ctx.close(); // Example protocol forbids unsolicited replies.
            return;
        }
        byte[] payload = new byte[frame.readableBytes()];
        frame.getBytes(frame.readerIndex(), payload);
        pending = null;
        result.trySuccess(payload);
        // SimpleChannelInboundHandler auto-releases frame.
    }

    public void abort(Throwable cause) {
        Promise<byte[]> result = pending;
        pending = null;
        // Close before failing promise so the release listener
        // does not return an active-looking broken socket.
        context.close().addListener((ChannelFutureListener) closed -> {
            if (result != null) {
                result.tryFailure(cause);
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        Promise<byte[]> result = pending;
        pending = null;
        if (result != null) {
            result.tryFailure(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        abort(cause);
    }
}
```

Key properties to note:

- `pending` is a **per-Channel** field, so the handler must not be `@Sharable`.
- `send()`, response callbacks, and timeouts/aborts all run on the Channel's EventLoop.
- Request `byte[]` is cloned before writing; responses are copied before the inbound `ByteBuf` auto-releases.
- `writeAndFlush` transfers outbound `ByteBuf` ownership to the pipeline. Never manually release it right after write.
- Write failures, timeouts, unsolicited responses, and closed Channels all need failure handling.
- When `abort` closes the connection, in-flight requests never leak over to another caller.

### 8.2. Client Wrapper: acquire → send → response → release

```java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PooledRequestClient implements AutoCloseable {
    private final EventLoopGroup group = new NioEventLoopGroup();
    private final FixedChannelPool pool;

    public PooledRequestClient(String host, int port) {
        pool = PooledClientFactory.create(group, host, port);
    }

    public Future<byte[]> request(byte[] requestBytes) {
        Promise<byte[]> caller = group.next().newPromise();
        if (requestBytes == null
                || requestBytes.length > PooledClientFactory.MAX_PAYLOAD) {
            caller.tryFailure(new IllegalArgumentException("Invalid request"));
            return caller;
        }

        byte[] snapshot = requestBytes.clone();
        pool.acquire().addListener(acquired -> {
            if (!acquired.isSuccess()) {
                caller.tryFailure(acquired.cause());
                return;
            }

            Channel ch = (Channel) acquired.getNow();
            try {
                ch.eventLoop().execute(
                    () -> startOnChannel(ch, snapshot, caller));
            } catch (RejectedExecutionException stopping) {
                ch.close();
                pool.release(ch);
                caller.tryFailure(stopping);
            }
        });
        return caller;
    }

    private void startOnChannel(
            Channel ch, byte[] request, Promise<byte[]> caller) {
        SingleFlightHandler handler =
            ch.pipeline().get(SingleFlightHandler.class);

        if (!ch.isActive() || handler == null) {
            ch.close();
            pool.release(ch).addListener(ignored ->
                caller.tryFailure(new ClosedChannelException()));
            return;
        }

        Promise<byte[]> response = ch.eventLoop().newPromise();
        io.netty.util.concurrent.ScheduledFuture<?> timeout =
            ch.eventLoop().schedule(
                () -> handler.abort(new TimeoutException(
                    "Response deadline exceeded")),
                3, TimeUnit.SECONDS);

        // Promise finishes only when response frame arrives or fails.
        response.addListener(done -> {
            timeout.cancel(false);
            if (!done.isSuccess()) {
                ch.close();
            }

            pool.release(ch).addListener(released -> {
                if (!done.isSuccess()) {
                    caller.tryFailure(done.cause());
                } else if (!released.isSuccess()) {
                    caller.tryFailure(released.cause());
                } else {
                    caller.trySuccess((byte[]) done.getNow());
                }
            });
        });

        handler.send(request, response);
    }

    @Override
    public void close() {
        // Before closing, stop admitting new requests and drain/abort
        // in-flight requests per shutdown policy.
        pool.close();
        group.shutdownGracefully();
    }
}
```

The flow is `acquire → send → response → release`, completely asynchronous. `response` succeeds only when the decoder receives the **full response frame**, not when TCP write completes.

**Example limitations:** the 3-second timeout starts only after acquire; it omits queue/connect/TLS/auth time, cancellation propagation, graceful shutdown races, server push, request IDs, and retries. Production requires an absolute deadline from caller start, rejecting new requests after close, queue caps, and handling every branch when EventLoop/pool is shutting down. Even after closing a broken Channel, still release the lease so the pool evicts it per API; that does not mean the dead Channel gets reused.

### 8.3. Mistake: Releasing Right After Write Future Success

**Wrong for non-multiplexed request–response:**

```java
Channel ch = acquiredChannel;
ch.writeAndFlush(requestBuffer).addListener(written -> {
    pool.release(ch); // Wrong: full response has not arrived yet.
});
```

If the pool leases the Channel to caller B before response A arrives, a handler without request IDs can hand response A to B. This is a **correctness bug**, not merely a performance issue.

**Right:** lease ownership ends only after receiving the full response or after the operation fails and connection state is safely handled (closed if ambiguous).

### 8.4. Behavior When a Handler Receives a Late Response

In single-flight mode, timing out after sending leaves the Channel's stream state uncertain. Never return a Channel expecting a late response to the next caller. Closing the Channel, failing the promise, and letting a later acquire open a fresh Channel is far cleaner than trying to resynchronize an ID-less stream.

If a protocol has response chunks or streaming responses, define `isExchangeComplete` by the protocol's end marker or frame count; receiving only the first chunk does not permit release.

## 9. Timeouts, Cancellation, Stale Connections, and Retries

### 9.1. Overall Deadline Instead of Disconnected Timeouts

```mermaid
flowchart LR
    A["Caller starts"] --> B["Pending acquire"]
    B --> C["Connect / TLS / auth"]
    C --> D["Send request"]
    D --> E["Await full response"]
    E --> F["Release lease"]
    B -. "Acquire timeout" .-> X["Fail"]
    C -. "Connect/handshake timeout" .-> X
    E -. "Response timeout" .-> X
```

An overall deadline must account for total elapsed time:

\[
T_{\text{total}} = T_{\text{queue}} + T_{\text{connect}} +
T_{\text{TLS/auth}} + T_{\text{response}} + T_{\text{overhead}}
\]

When reusing a ready connection, an operation skips connect/TLS time. Even so, if the SLA is 2 seconds, you cannot allow 2 seconds for acquire plus another 2 seconds for response. Pass **remaining deadline** to each stage rather than resetting fresh budgets.

### 9.2. Cancellation Before Acquire

If the caller cancels while `pool.acquire()` is still pending:

1. Mark the operation cancelled per caller contract.
2. If pending acquire cancellation is supported, use the right API and understand race semantics.
3. If the acquire callback still succeeds after caller cancellation, **do not send the request** and release the Channel immediately.
4. Clear references/queued payloads upon completion and record canceled-acquire metrics.

Never assume `Future.cancel()` rolls back TCP connects/writes or automatically resolves pool races. The wrapper in Section 8 omits full cancellation handling; implement it whenever callers are allowed to cancel.

### 9.3. Cancellation After Request Was Sent

Once a request is sent without a reply yet, a single-flight protocol lacking a cancel command or request ID cannot tell if a stale reply will arrive late. **Closing the Channel** is safer than returning it to the pool.

In multiplexed protocols with request/stream IDs, you can send a cancel frame or mark the request cancelled and ignore late replies, provided the protocol specifies correlation, response ordering, cleanup, and deadlines. Cancelled ID records must never accumulate unboundedly.

### 9.4. Retries Do Not Guarantee Zero Side Effects

`Connection reset`, `writeAndFlush` failures, or client response timeouts can happen **after the server received and executed the request**. You cannot assume the operation didn't commit merely because the client missed the reply.

| Operation | Auto-Retry? | Condition |
| --- | --- | --- |
| Read-only idempotent | Possible | Remaining deadline/retry budget available. |
| Update with expected version | Possible | Conditional update prevents duplicate mutations. |
| Create order/payment | Not by default | Needs idempotency key, server dedup/result lookup. |
| Multi-step streaming/transactions | Needs dedicated state machine | Distinguish commit/rollback/unknown outcomes. |
| Authentication failure | Never retry indefinitely | Inspect policy/credentials. |

Use exponential backoff with jitter, max retry counts, and total timeouts. When many callers reconnect/retry simultaneously after an outage, a pool can easily trigger a **retry storm**.

### 9.5. Half-Open TCP and Stale Channels

`Channel.isActive() == true` does not prove the peer is alive. When one side silently drops off the network, the OS may not notice until the next I/O attempt. Heartbeats, idle timeouts, and health checks reduce stale connection exposure without eliminating all races.

`SO_KEEPALIVE` works at the TCP layer; OS default timers typically far exceed application SLAs. Application heartbeats need timeouts, rate limits, non-blocking execution, and protocol safety (especially in single-flight connections lacking a separate control channel).

## 10. TLS, Authentication, and Pool Isolation

### 10.1. Shared SslContext, Per-Channel SslHandler

In Netty, `SslContext` can be shared per its contract, whereas each `SslHandler` must belong to **one Channel**:

```java
p.addFirst("tls", sslContext.newHandler(
    ch.alloc(), expectedHost, expectedPort));
```

For TLS clients, configure SNI, trust policies, and hostname verification appropriately for your JDK/provider; creating an `SslHandler` alone does not verify certificates/hostnames properly. Wait for `handshakeFuture()` to succeed and application auth to reach ready before sending business requests if the protocol demands it.

`FixedChannelPool` manages connections, not full TLS/auth readiness. Some applications attach a dedicated readiness promise per Channel and permit requests only once it completes.

### 10.2. Never Mix Tenant Sessions

If a protocol uses a `LOGIN` command over a TCP socket, the server may bind session identity to the **entire connection**. Giving tenant A's Channel to B can execute B's request with A's privileges. That is a security breach even though the TCP connection is healthy.

Proper approaches:

- Include tenant/credential scope in the pool key whenever authentication is connection-scoped.
- Dedicate connections per identity.
- Authenticate per request if the protocol supports it and proves zero cross-request state.
- If cross-identity reuse is permitted, reset the session via a **protocol-level operation** and wait for ACK before releasing.

Clearing a Java attribute on the Channel does not clear `LOGIN` state stored on the server. A Channel is reusable only when both security context and protocol state are valid.

### 10.3. Endpoints/Routes and DNS Changes

A TCP Channel is bound to a specific remote host/port/route. Changing `Bootstrap.remoteAddress` does not migrate already-open Channels to a new backend. Pool keys should reflect endpoint, proxy route, TLS server identity, ALPN, client certificate, codec/protocol version, and connection-scoped credentials.

When DNS rotates IPs, existing connections continue pointing at old backends. Use draining policies, max connection lifetimes, or rotation on discovery events. Never close connections mid-exchange.

### 10.4. Pool Explosion with Many Origins

One pool per tenant/host isolates cleanly, yet thousands of pools keeping several idle connections each can exhaust file descriptors or native memory. Use bounded pool caches, idle eviction, global total connection caps, per-origin quotas, and lifecycle cleanup. A per-pool `maxConnections` alone does not cap the sum across 1,000 pools.

## 11. Pool Sizing and Throughput

### 11.1. Little's Law as an Initial Estimate

For single-flight under relatively steady load:

\[
L \approx \lambda W
\]

- `L`: average number of leased Channels.
- `λ`: request completions/s.
- `W`: average duration each operation holds a Channel (s).

Hypothetical example: 400 requests/s, each holding a lease for 40 ms:

\[
400 \times 0.040 = 16\ \text{average leased Channels}
\]

This **does not** prove `maxConnections = 16` suffices for bursts, variance, p99 tail latency, or backend throttling. Measure busy Channels, acquire wait times, p95/p99, and rejection rates under real workloads.

### 11.2. Illustrative Calculations

| Hypothetical Workload | Throughput | Lease Duration | Avg Busy Channels |
| --- | ---: | ---: | ---: |
| Light | 100 req/s | 20 ms | 2 |
| Medium | 400 req/s | 40 ms | 16 |
| Slow downstream | 400 req/s | 250 ms | 100 |
| Peak burst | 1,200 req/s | 80 ms | 96 |

In the slow-downstream row, a pool capped at 16 connections will build acquire queues or reject requests rather than sustaining 400 req/s. Never blindly inflate pool size to mask a downstream bottleneck.

### 11.3. Memory Budgets and Connection Caps

Each Channel can consume:

- Socket/file descriptor and kernel buffers.
- Handlers, decoder cumulation, and outbound pending buffers.
- TLS native/direct memory and handshake objects.
- Timers, session state, request references, and caches.

A pool's `maxConnections` is a real resource bound, yet **not an overall memory cap**. Monitor heap, direct allocators, RSS/cgroup usage, file descriptors, active/idle Channels, pending waiters, and in-flight payloads.

### 11.4. Exclusive Leases vs. Multiplex Caps

In single-flight, request concurrency roughly equals leased Channels. In multiplexing, one Channel carries many requests, requiring `maxInFlightPerChannel` and `maxGlobalInFlight`. Never treat pool size as a request rate limit or hard memory cap.

### 11.5. Fairness Across Tenants and Backends

One high-volume caller can monopolize all pending slots. Enforce per-tenant quotas, priority queues, or isolated pools for distinct SLA tiers. Note that strict priorities risk starvation; pair with fairness policies and deadlines. Track saturation per backend, pool key, and tenant rather than only global totals.

## 12. Multi-Layer Backpressure

### 12.1. Pool Pending Queue and Outbound Queue Are Distinct

```mermaid
flowchart LR
    A["Operations"] --> B["Admission control"]
    B --> C["Pending acquire"]
    C --> D["Leased Channels"]
    D --> E["App in-flight"]
    E --> F["Netty outbound buffer"]
    F --> G["TCP peer"]
    B -. "Reject overload" .-> X["Fast failure"]
    C -. "Timeout" .-> Y["Fail waiting caller"]
    F -. "Non-writable" .-> Z["Pause producer"]
```

A pool does not stop callers from creating unbounded request objects **prior to** `acquire`. Beyond the pool's pending limit, enforce application-layer quotas because each waiter can hold `byte[]`, callbacks, and user metadata.

### 12.2. WriteBufferWaterMark

If a peer reads slowly, `channel.isWritable()` flips false when pending outbound bytes cross watermarks. Yet writable **does not mean** the connection answered prior requests; non-writable does not directly mean the pool ran out of idle Channels either.

Throttle producers via `channelWritabilityChanged()` and `isWritable()`, bounded queues, and per-channel byte budgets. Watermarks are signals rather than hard write blockers.

### 12.3. Never Block the EventLoop to Acquire

**Wrong:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Channel leased = pool.acquire().syncUninterruptibly().getNow();
    // Blocks the EventLoop, stalling all other Channels too.
}
```

**Right:** call `pool.acquire().addListener(...)` and handle the remainder asynchronously. Never use `Thread.sleep()`, busy-waits, or `Future.get()` inside handlers to wait for returned connections.

### 12.4. ByteBuf Ownership Across Async Boundaries

If a caller extracts a request inside `SimpleChannelInboundHandler<ByteBuf>` and passes it to a pool, the input auto-releases right after the callback. Copy or retain before the callback exits.

```java
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

pooledClient.request(snapshot).addListener(result -> {
    // snapshot is independent of the inbound ByteBuf.
});
```

If retaining `ByteBuf` to avoid copying, every timeout, cancelled acquire, write failure, close, and shutdown path must execute a balanced release. With many operations queued for acquire, retained buffers can consume substantial direct memory.

## 13. Health Checks, Idle Eviction, and Connection Lifecycles

### 13.1. Health Checkers Are Not Unconstrained PINGs

A `ChannelHealthChecker` can inspect `isActive()` or application state. If a health check sends `PING`, coordinate it with the single-flight handler, timeouts, and pending requests; never run `PING` simultaneously while leasing the Channel to another caller on a non-multiplexed protocol.

Health checks on acquire/release avoid reusing known-dead Channels, yet races remain between check pass and actual request. Always handle read/write failures and response timeouts.

### 13.2. Idle Timeouts and Max Lifetimes

- `maxIdleTime`: close connections idle too long if supported by implementation/policy.
- `maxLifetime`: rotate connections after an age limit or DNS/cert changes.
- `minIdle`: keep connections warm if needed, at the cost of file descriptors and TLS state.
- `server idle close`: servers can close idle sockets silently; clients must detect and reconnect.

Never close a leased Channel mid-transaction merely because it reached max lifetime. Mark it draining; wait for release or deadline before closing.

### 13.3. Pool States to Track

A realistic state machine:

```text
CREATING → CONNECTING → TLS_READY → IDLE → LEASED
                           ↑          ↓        |
                           |          └────────┘
                           |              release
                           |
                          (new connection)
Any state → CLOSING → CLOSED
```

Distinguish idle from leased; never lease connections in `CLOSING`. Inactive Channels must be closed/discarded and replaced when quota and demand warrant.

### 13.4. Graceful Shutdown

Standard sequence:

1. Transition client manager to `DRAINING`, rejecting new operations.
2. Cancel/complete pending acquires within a deadline.
3. Wait for in-flight responses within a bounded grace period.
4. Past deadline, fail remaining operations and close Channels to prevent stray replies.
5. `pool.close()`, clean up timers/metrics and listeners.
6. `EventLoopGroup.shutdownGracefully()` once I/O callbacks are no longer needed.
7. Await futures and shut down application executors.

Never perform blocking waits on an EventLoop. A `close()` calling only `pool.close()` and `group.shutdownGracefully()` is **minimal** and does not replace protocol draining.

## 14. Observability: Measuring the Pool and Every Operation

### 14.1. Baseline Metrics

| Metric | Meaning | When to Worry? |
| --- | --- | --- |
| Active/open connections | Open TCP Channels | Approaching FD/backend caps persistently |
| Leased/busy connections | Channels currently held by callers | Near `maxConnections`, queues growing |
| Idle/available connections | Channels retained for reuse | Sustained high counts wasting idle resources |
| Pending acquires | Callers waiting for leases | Growing steadily, risking queue overload |
| Acquire wait p50/p95/p99 | Wait duration to obtain a Channel | Exceeding latency budget |
| New connects/s and connect failures | Channel creation rate / reachability | Reconnect storms, DNS/TLS/backend issues |
| TLS handshake p99/failures | Cost and errors of secure connections | Pool churn, cert/hostname issues |
| Request latency and timeouts | End-to-end SLA after arrival | Slow backend, pool saturation |
| Response protocol errors | Bad frames/correlation/unsolicited replies | Premature release or protocol mismatch |
| Channel close reasons | Idle, remote close, reset, timeout, draining | Spikes tied to specific hosts/versions |
| Pending outbound bytes / writable | Per-Channel backpressure | Slow readers / large payloads |
| Direct/heap/RSS/FD counts | Process resource usage | Approaching memory or FD exhaustion |

`FixedChannelPool` does not expose all these metrics out of the box under these exact names. The client manager can instrument acquisition duration, leased counts, and pending operations directly, plus handlers/metrics per Netty version. Avoid double-counting leased Channels, in-flight requests, and pending acquires.

### 14.2. Context and Request Correlation

Each operation should track:

- Logical request ID / trace ID.
- Pool key/origin and connection ID (no secrets in logs).
- Start timestamp, acquire wait, connect/TLS time if newly opened, response time.
- Attempt/retry number, timeout stage, and outcome.
- Error classification: DNS, connect, TLS, acquire saturation, protocol, remote close, application.

Even without wire request IDs, client-side tracing aids observability—though it **never creates out-of-order wire correlation**. Never confuse log trace IDs with protocol message IDs.

### 14.3. Signs of Effective Reuse

Under steady request traffic on a healthy pool, you see far fewer new connections than requests, low acquire latency, stable idle/busy counts, and minimal repeated connect/TLS handshakes.

Conversely, active connections churning up and down under steady load suggests server idle timeouts, overly strict health checks, auth errors, improper releases, short max lifetimes, or backends/OS closing sockets. Diagnose the cause before raising max pool size.

## 15. Testing with EmbeddedChannel and Loopback Integration

### 15.1. What EmbeddedChannel Can Verify

`EmbeddedChannel` is well-suited to test:

- `SingleFlightHandler` accepts only one in-flight request per Channel.
- Length-field decoders reassemble fragmented responses.
- Outbound headers/payloads encode in the right order.
- Handlers copy inbound payloads and auto-release `ByteBuf`s.
- Closing a Channel fails pending responses.
- State/promises of two Channels never cross-contaminate.

**`EmbeddedChannel` does not directly test real pool acquisition**, because `FixedChannelPool` creates and manages real socket Channels. Pool acquire/release, TCP connects, TLS handshakes, server closes, and `maxConnections`/pending quotas require loopback/integration tests.

### 15.2. JUnit 5: One Request, One Response on EmbeddedChannel

This example assumes `SingleFlightHandler` from Section 8 and the 4-byte length-prefix protocol. Place imports and test class in a separate test source:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SingleFlightEmbeddedTest {
    private static EmbeddedChannel newClientChannel() {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new SingleFlightHandler()
        );
    }

    private static void releaseOutbound(EmbeddedChannel ch) {
        Object msg;
        while ((msg = ch.readOutbound()) != null) {
            ReferenceCountUtil.release(msg);
        }
    }

    @Test
    void waitsForFullResponseBeforeCompleting() {
        EmbeddedChannel ch = newClientChannel();
        try {
            SingleFlightHandler handler =
                ch.pipeline().get(SingleFlightHandler.class);
            Promise<byte[]> result = ch.eventLoop().newPromise();

            handler.send(new byte[] {1, 2, 3}, result);
            assertFalse(result.isDone());

            // LengthFieldPrepender emits outbound header/payload.
            ByteBuf lengthPrefix = ch.readOutbound();
            ByteBuf requestPayload = ch.readOutbound();
            try {
                assertNotNull(lengthPrefix);
                assertNotNull(requestPayload);
                assertEquals(3, lengthPrefix.readInt());
                assertEquals(3, requestPayload.readableBytes());
                assertEquals(1, requestPayload.readUnsignedByte());
            } finally {
                if (lengthPrefix != null) lengthPrefix.release();
                if (requestPayload != null) requestPayload.release();
            }

            // Receive 4-byte header and 1 payload byte so far.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 2, 7}));
            assertFalse(result.isDone());

            // Final payload byte completes the response.
            ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {8}));
            assertTrue(result.isSuccess());
            assertArrayEquals(new byte[] {7, 8}, result.getNow());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void refusesSecondInFlightRequestOnSameChannel() {
        EmbeddedChannel ch = newClientChannel();
        try {
            SingleFlightHandler handler =
                ch.pipeline().get(SingleFlightHandler.class);
            Promise<byte[]> first = ch.eventLoop().newPromise();
            Promise<byte[]> second = ch.eventLoop().newPromise();

            handler.send(new byte[] {1}, first);
            handler.send(new byte[] {2}, second);

            assertFalse(first.isDone());
            assertTrue(second.isDone());
            assertFalse(second.isSuccess());
            releaseOutbound(ch);

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 1, 9}));
            assertArrayEquals(new byte[] {9}, first.getNow());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closingChannelFailsItsPendingRequest() {
        EmbeddedChannel ch = newClientChannel();
        Promise<byte[]> result = ch.eventLoop().newPromise();
        try {
            ch.pipeline().get(SingleFlightHandler.class)
                .send(new byte[] {3}, result);
            releaseOutbound(ch);
            ch.close();

            assertTrue(result.isDone());
            assertFalse(result.isSuccess());
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Note: `LengthFieldPrepender` may produce separate outbound `ByteBuf`s for header and data; test consumers must release every object read from the queue. Tests must not infer that `writeAndFlush` reached a server or produced a response.

### 15.3. Testing State Isolation Between Two Channels

Create two `EmbeddedChannel`s via `newClientChannel()`, send one distinct request on each, and deliver a response only to Channel A. Verify Promise A succeeds while Promise B remains pending; then close B and confirm Promise B fails. The two Channels hold distinct `SingleFlightHandler` instances and must never share `pending`.

You can assert:

```java
EmbeddedChannel a = newClientChannel();
EmbeddedChannel b = newClientChannel();
try {
    assertNotSame(
        a.pipeline().get(SingleFlightHandler.class),
        b.pipeline().get(SingleFlightHandler.class));
} finally {
    a.finishAndReleaseAll();
    b.finishAndReleaseAll();
}
```

### 15.4. Integration Tests for FixedChannelPool

Against a loopback TCP test server, verify at least:

1. **Reuse:** send 100 sequential operations and assert fewer than 100 socket accepts when the backend keeps connections open.
2. **Max connections:** set `maxConnections = 2`, run concurrent operations, and measure open sockets.
3. **Acquire timeout:** exhaust leases; next operation fails at the acquire timeout.
4. **Pending quota:** exceed `maxPendingAcquires`; excess waiters reject without unbounded memory growth.
5. **Delayed response:** verify a Channel is never leased again until its full response arrives.
6. **Remote close:** server closes socket right after request; client fails and does not return the dead Channel as healthy idle.
7. **Timeout after send:** backend returns a late response; client closes the Channel and never hands the stale reply to a new request.
8. **TLS:** multiple Channels share `SslContext` with separate `SslHandler`/handshake states; check certs, hostnames, and timeouts.
9. **Saturation:** client keeps queues bounded when backend slows down; measure heap/direct/RSS, p99, success/error.
10. **Drain:** when the client manager closes, new requests reject, in-flight requests finish or fail within deadline, and zero FDs/timers leak.

To verify pool caps against a specific API, match the constructors and health checkers of your pinned Netty version. Never mock `FixedChannelPool` with `EmbeddedChannel` and call it a real socket pooling test.

## 16. Anti-Patterns and Diagnostics

| Anti-pattern / Symptom | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Calling `Bootstrap.connect()` and close per request | Handshake/socket churn, TLS overhead | Reuse Channels where protocol allows |
| Sharing one global Channel directly across requests | Responses/state can interleave | Single-flight queue or request-ID multiplexing |
| Releasing Channel right after `writeAndFlush` | Prior response hasn't arrived yet | Release after full response/app completion |
| Sharing one `SingleFlightHandler` across Channels | Shared mutable `pending`, races/leaks | Handler per Channel; share only stateless pieces |
| Calling `pool.acquire().sync()` on EventLoop | Blocks I/O for many Channels | Use Future listeners |
| Unbounded pending acquires | Heap/retained buffers grow | Bounded pending + admission control |
| Growing pool connections when backend is slow | Overloads backend and inflates FD/TLS | Measure bottleneck, enforce quotas/backpressure |
| Treating `isActive()` as healthy/ready | Ignores TLS/auth and half-open sockets | Track readiness state + handle failures |
| Reusing tenant A's connection for B | Leaks sessions/privileges | Include identity in pool key, or reset with ACK |
| Retrying timeouts indiscriminately | May re-execute side effects | Idempotency keys / retry budgets |
| Simply releasing Channel on timeout | Late reply corrupts next request | Close Channel when state is uncertain |
| Setting only connect timeout | Acquire queue/response can hang forever | Overall deadline and per-stage limits |
| Sending health-check PING on a leased Channel | PING/response collides with business traffic | Check health only while idle or with explicit mux |
| Using `isWritable()` to decide request completion | Reflects only outbound buffer pressure | Rely on protocol response completion |
| Not closing pools for expired DNS/tenant keys | FD/socket/heap retention | Bounded-lifecycle pool registry |
| Closing pool before draining in-flight | Requests fail or mix lifecycles | Shutdown orchestration and deadlines |

## 17. Hands-on Exercises

### 17.1. Exercise A — Persistent Connection

Use `Bootstrap` to open one Channel to an echo server. Send 10 sequential frames over the same socket; count TCP accepts on the server. Compare against opening/closing a socket per request under identical payload, TLS settings, and offered load. Never guess performance numbers without measuring p95/p99 and successful throughput.

### 17.2. Exercise B — Exclusive FixedChannelPool

Use `FixedChannelPool` with max 4 connections, one in-flight request per Channel. Build a wrapper returning `Future<Response>` with acquire timeout, overall deadline, and max pending waiters. Every post-acquire branch must execute exactly one `release` or `close + release` per contract.

### 17.3. Exercise C — Timeout After Send

Have the server accept a request and deliberately respond past the request deadline. Prove the client fails the request, closes the non-reusable Channel, and ensures the next request never receives the old response. Enforce bounded reconnect attempts.

### 17.4. Exercise D — Request-ID Multiplexing

Design a header with request ID, pending map, per-Channel in-flight cap, and timeouts. Make the server reply out of order; verify promises match exact IDs. Then account for server push, cancelled IDs, duplicate IDs, and unknown response IDs. Contrast with Section 8's exclusive lease.

### 17.5. Exercise E — Overload and Pool Explosion

Simulate 20 origins and hundreds of tenants; each origin allows max 8 connections, each tenant generates bursts. Design a pool registry with bounded key counts, per-tenant pending quotas, a global open-socket cap, idle eviction, and fairness. Observe memory, FDs, acquire p99, rejection counts, and request success rates.

### 17.6. Exercise F — TLS Security Isolation

Set up two test identities with distinct authorization scopes. Prove pool keys prevent identity B from borrowing a Channel logged in as identity A. Under TLS, verify each Channel keeps independent handshake state and failed verification never allows a connection into reusable state.

## 18. Self-Assessment Questions

1. How does connection reuse differ from reconnect and retry?
2. Why can a TCP Channel carry many requests while TCP does not define response boundaries?
3. Is `isActive()` enough to prove a Channel is reusable?
4. When is single in-flight per Channel required?
5. How does pipelining differ from multiplexing?
6. Why can releasing right after `writeAndFlush` cause response misrouting?
7. What parts of an RPC client does `FixedChannelPool` handle, and what does it not handle?
8. How should `ChannelPoolHandler.channelCreated` install per-Channel handlers?
9. What resource does `maxPendingAcquires` protect?
10. How does acquire timeout differ from connect timeout and response timeout?
11. Why must overall deadlines cover queue time and TLS handshake time?
12. When a caller cancels after a request was sent without request IDs, what should happen to the Channel?
13. Why don't write failures/timeouts prove the server did not execute the request?
14. What conditions make retrying side-effecting operations safe?
15. Do `SslContext` and `SslHandler` share the same lifecycle?
16. Why are connection-scoped `LOGIN` sessions dangerous to reuse across tenants?
17. Which attributes belong in a pool key besides host and port?
18. How do `isWritable()` and response completion answer different questions?
19. Why isn't `maxConnections` a memory cap or requests-per-second cap?
20. How does Little's Law help estimate pool size, and why is it insufficient alone?
21. Which mechanisms detect half-open TCP connections?
22. What can `EmbeddedChannel` test vs. what can it not prove about `FixedChannelPool`?
23. Which paths must clean up pending promises, buffers, or leases?
24. During client manager shutdown, what is the proper order for draining the pool and EventLoops?

**Conclusion:** A connection pool in Netty is not merely a bucket of sockets. It is a mechanism for **managing ownership and concurrency limits** over `Channel`s with distinct lifecycles, TLS/session state, decoders, outbound buffers, and requests. Reuse Channels only when protocol and state allow; for single-flight, follow `acquire → send → receive full response → release`, never releasing on write future completion. Bound pending acquires, enforce overall deadlines, handle stale/failed connections and idempotent retries, use future listeners instead of blocking the EventLoop, isolate identities, and verify with both `EmbeddedChannel` and real TCP integration tests.
