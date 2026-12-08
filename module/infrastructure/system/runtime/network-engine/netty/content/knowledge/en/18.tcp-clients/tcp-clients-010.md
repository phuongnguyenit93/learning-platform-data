# SimpleChannelPool, FixedChannelPool, and Returning Channels to the Pool

> **Chapter:** TCP client  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty; understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports. Hands-on topics cover ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding EventLoop blocking.

A TCP client making repeated calls to the same backend incurs high cost when opening a fresh connection every time: TCP handshakes, TLS handshakes, authentication/application handshakes, Channel allocation, and pipeline initialization. A **Channel pool** allows reusing already-connected Channels instead of creating a new socket for every request.

However, reuse is safe only under a strict ownership rule: **a successful `acquire()` creates a lease on a Channel; the borrower must return that exact Channel to the exact same pool via `release(channel)` once and only once when the transaction finishes using it.** This remains true **even if the Channel has already closed**. If you forget to return it, `FixedChannelPool` can exhaust its slots even though the socket is dead; if you return it too early, the old request's reply can bleed into a new request.

This lesson analyzes Netty 4.1.x's `SimpleChannelPool` and `FixedChannelPool`, comparing resource bounds, callback lifecycles, ownership, and failure paths. It then builds a pooled client and tests it with Netty's in-process transport.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP Channels are reused and what protocol assumptions are required.
2. Distinguish `SimpleChannelPool` (no cap on concurrent Channels) from `FixedChannelPool` (caps concurrently borrowed Channels).
3. Understand `ChannelPool`, `ChannelPoolHandler`, and `ChannelHealthChecker`.
4. Implement asynchronous `acquire()`/`release()` using `FutureListener`.
5. Identify who owns a Channel in available, acquired, in-flight, unhealthy, and closed states.
6. Always return an acquired Channel to the right pool, even after `channel.close()`.
7. Never call `release()` while a response is unfinished, state is dirty, or the pipeline still holds an in-flight request.
8. Handle acquire failure, timeout, caller cancellation, write failure, Channel inactive, and shutdown.
9. Configure `FixedChannelPool` with `maxConnections`, `maxPendingAcquires`, and `AcquireTimeoutAction.FAIL`.
10. Distinguish pool backpressure from application in-flight/memory budgets and `Channel.isWritable()`.
11. Install codecs/pipelines in `channelCreated` and clean per-lease state in `channelReleased`.
12. Test pool behavior using `LocalChannel`/`LocalServerChannel`, and use `EmbeddedChannel` for isolated pipeline logic.
13. Recognize when pooling is unsuitable: stateful protocols, server push, sub-Channel multiplexing, or non-shareable TLS sessions.
14. Design shutdown, observability metrics, and avoid socket/ByteBuf leaks.

## 2. One Channel Differs from One Request

`Channel` in Netty is the abstraction for a connection or transport endpoint. For a TCP client, an `NioSocketChannel` represents one TCP connection carrying:

- Local/remote addresses;
- An EventLoop bound to the Channel;
- Inbound/outbound pipelines;
- ByteBuf/codec buffers;
- Handler state;
- Outbound buffer and pending writes;
- TLS/session/authentication state if configured.

**Reusing a Channel does not mean reusing a request.** A Channel can survive across many borrows, while each request needs its own data, promise, and timeout.

```mermaid
sequenceDiagram
    participant A as Caller A
    participant P as Channel pool
    participant C as TCP Channel
    participant S as Server
    A->>P: acquire()
    P-->>A: Channel X
    A->>C: write request A
    C->>S: TCP bytes
    S-->>C: response A
    C-->>A: Complete response A
    A->>P: release(Channel X)
    Note over P,C: Channel X still open, returns to idle pool
    participant B as Caller B
    B->>P: acquire()
    P-->>B: Channel X reused
    B->>C: write request B
```

Benefits appear only when the backend supports persistent connections. If the server always closes after each response, the pool still functions yet constantly discards dead Channels and opens new connections, saving little overhead.

## 3. Core APIs

```java
import io.netty.channel.pool.ChannelPool;
import io.netty.channel.pool.SimpleChannelPool;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.pool.ChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
```

| API | Responsibility |
| --- | --- |
| `ChannelPool.acquire()` | Returns `Future<Channel>`, succeeding when a Channel is leased |
| `ChannelPool.release(channel)` | Returns `Future<Void>`, completing when Channel return finishes |
| `ChannelPool.close()` | Closes the pool per application lifecycle |
| `SimpleChannelPool.closeAsync()` | Closes the pool asynchronously with an observable future |
| `SimpleChannelPool` | Borrows a healthy idle Channel or opens a new connection if none idle; no max concurrent Channel cap |
| `FixedChannelPool` | Extends `SimpleChannelPool`, adding acquired connection limits and acquire wait queues |
| `ChannelPoolHandler` | Callbacks `channelCreated`, `channelAcquired`, `channelReleased` |
| `ChannelHealthChecker` | Checks whether a Channel can be reused; can be asynchronous |
| `AbstractChannelPoolHandler` | Convenience base with no-op acquired/released; still override `channelCreated` |

**Two critical events never to conflate:** the `ChannelFuture` of a write reports transport write status per Netty contract, whereas the `Future<Void>` of `pool.release(ch)` reports that the lease was handed back to the pool. Those are two different futures.

## 4. SimpleChannelPool: Simple Yet Self-Unbounded Under Load

A `SimpleChannelPool` creates a new Channel whenever no healthy idle Channel is available. Netty 4.1 explicitly documents that this implementation **imposes no limit on concurrent Channels**. By default it uses LIFO ordering for idle Channels (some constructors allow FIFO).

```java
SimpleChannelPool pool =
    new SimpleChannelPool(bootstrap, poolHandler);
```

Suppose 100 concurrent requests all call `acquire()` before any request releases: `SimpleChannelPool` can open many Channels to the backend rather than making later requests wait for a slot.

**Appropriate when** load is already throttled at a higher layer or connection counts are controlled elsewhere.

**Unsuitable when** the primary requirement is capping connections to a backend at most N, because the simple API enforces no such limit.

### LIFO Does Not Guarantee "Always Getting the Freshest Channel"

Idle pool ordering merely chooses candidate order. Channels still undergo health checks; if dead, the pool may close them and look up/create another Channel. Never rely on LIFO/FIFO to enforce application-level fairness or freshness policies.

## 5. FixedChannelPool: Connection Caps and Acquire Queues

`FixedChannelPool` extends `SimpleChannelPool`, capping concurrently leased Channels (`maxConnections`) and waiting callers (`maxPendingAcquires`).

```java
FixedChannelPool pool = new FixedChannelPool(
    bootstrap,
    poolHandler,
    8,   // maxConnections
    64   // maxPendingAcquires
);
```

Once 8 Channels are borrowed and none returned, the next `acquire()` waits. If pending acquires exceed 64, new acquires fail per pool policy.

| Feature | SimpleChannelPool | FixedChannelPool |
| --- | --- | --- |
| Reuses idle Channels | Yes | Yes |
| Opens new connection when none idle | Yes | Yes, until limit is reached |
| Caps concurrent acquired Channels | No | Yes |
| Pending acquire queue | Not a primary bounded mechanism | Yes |
| Max pending acquires | No corresponding option | Yes |
| Acquire timeout policy | No fixed corresponding policy | Configurable via constructors |
| Limits upstream overload | Needs separate mechanism | Bounds leases; still needs app backpressure |

### Two Constructors Easily Confused

```java
new FixedChannelPool(bootstrap, handler, 8);
```

The three-argument constructor sets `maxConnections = 8`, yet leaves pending acquires at a very large limit per Netty 4.1 implementation (unsuitable if you need a bounded wait queue). When you want bounded pending requests, use the constructor taking `maxPendingAcquires` explicitly.

```java
new FixedChannelPool(bootstrap, handler, 8, 64);
```

The limit 64 bounds **waiting acquire requests**, not ByteBuf messages queued inside pipelines or worker queues. Bound those layers separately.

## 6. Acquire Timeout: How Do FAIL and NEW Differ?

`FixedChannelPool.AcquireTimeoutAction` offers two choices:

- `FAIL`: a pending acquire waiting too long fails with a timeout.
- `NEW`: upon timeout, opens a new connection via the pool **even if the normal limit has already been reached**.

This difference directly affects capacity. If "at most eight connections to backend" is a **hard cap**, `NEW` is unsuitable because it can exceed the cap under contention.

Configuring to fail when waiting too long:

```java
FixedChannelPool pool = new FixedChannelPool(
    bootstrap,
    handler,
    ChannelHealthChecker.ACTIVE,
    FixedChannelPool.AcquireTimeoutAction.FAIL,
    1_000L, // acquire timeout ms
    8,      // maxConnections
    64      // maxPendingAcquires
);
```

### Acquire Timeout Is Not Connect Timeout

| Deadline | When Applied |
| --- | --- |
| Acquire timeout | Time spent in the pool's pending-acquire queue |
| TCP connect timeout | When opening a new TCP socket |
| TLS handshake timeout | When establishing the TLS session |
| Request/response timeout | After sending a request and waiting for the reply |
| End-to-end deadline | Full acquire + connect + TLS + request + response per SLA |

Even with a 1-second acquire timeout, you still need the remaining deadlines. Never rely on one `FixedChannelPool` setting as the sole bound for every wait.

## 7. Ownership: Successful Acquire Creates a Lease

We call a **lease** the exclusive right to use a Channel borrowed from the pool.

```mermaid
flowchart TD
    I["Idle Channel in pool"] --> A["acquire() succeeds"]
    A --> L["Caller owns lease"]
    L --> D{"Transaction finished?"}
    D -->|No| L
    D -->|Yes, clean Channel| R["pool.release(channel)"]
    D -->|Error / timeout / dirty Channel| C["Close Channel"]
    C --> R
    R --> H{"Health check / pool policy"}
    H -->|Healthy| I
    H -->|Unhealthy| X["Discard/close Channel"]
```

**Rule number one:** every successful `acquire()` must pair with **one** `release(channel)` back to **that exact pool**, even if the Channel was closed or is no longer usable.

This is `ChannelPool`'s public contract. With `FixedChannelPool`, skipping `release` prevents the acquired counter from decrementing, stalling subsequent borrowers until timeout even though the prior socket is already dead.

### Rule Number Two: Never Return Twice

If the same Channel is `release`d twice, you violated ownership. The second call may fail because the Channel no longer belongs to a valid lease; worse, application logic can corrupt lifecycles if the second release fires after a new lease was already granted.

Maintain a `returned` flag/token guarded by an executor or `AtomicBoolean` per design, allowing only one terminal branch to return the Channel.

### Rule Number Three: Never Use a Channel After Releasing It

Once `pool.release(channel)` is called, the pool may hand that same Channel to another caller. Never continue:

- Writing new requests using the returned Channel reference;
- Reading or mutating handler state from the old lease;
- Cancelling timers belonging to the new lease;
- Closing the Channel because an uncancelled old timeout fired.

The socket may still be active, yet it **no longer belongs to the old caller**.

## 8. Releasing a Channel Differs from Releasing a ByteBuf

Both APIs use the word "release", yet mean entirely different things:

| Call | Resource Managed | Why Used? |
| --- | --- | --- |
| `pool.release(channel)` | Lease/pool bookkeeping for a TCP Channel | Return connection to pool for reuse/discard |
| `channel.close()` | Socket/Channel transport | Close connection; **does not return the lease** |
| `byteBuf.release()` | Reference count of a `ByteBuf` | Release ownership of byte buffer |
| `ReferenceCountUtil.release(msg)` | `ReferenceCounted` message | Clean up input/output per pipeline contract |

Never write `channel.release()` as though a Channel were a `ByteBuf`. And never imagine `pool.release(channel)` frees any ByteBufs retained by business workers.

A response ByteBuf received by a handler obeys handler ownership rules; a pooled Channel obeys **lease ownership**. The two lifecycles intersect yet remain independent.

## 9. ChannelPoolHandler: created, acquired, released

`ChannelPoolHandler` defines three callbacks:

```java
public interface ChannelPoolHandler {
    void channelCreated(Channel ch) throws Exception;
    void channelAcquired(Channel ch) throws Exception;
    void channelReleased(Channel ch) throws Exception;
}
```

Netty invokes these callbacks on the Channel's EventLoop.

| Callback | When? | Purpose |
| --- | --- | --- |
| `channelCreated` | A new physical Channel is created by the pool | Install framing/codecs, TLS, business handlers, and per-Channel state |
| `channelAcquired` | Channel is handed to a borrower | Check/reset lease state; metrics, timestamps |
| `channelReleased` | Pool processes Channel return | Clean up per-lease state; metrics; never close the group here |

### Install the Pipeline in channelCreated

`SimpleChannelPool` clones the Bootstrap and replaces its initializer with one calling `handler.channelCreated(ch)`. Therefore, when pooling, **install the pipeline inside `channelCreated`** rather than assuming a prior `Bootstrap.handler(...)` stays intact.

```java
ChannelPoolHandler handler = new AbstractChannelPoolHandler() {
    @Override
    public void channelCreated(Channel ch) {
        ch.pipeline()
          .addLast("frame", new LineBasedFrameDecoder(4096))
          .addLast("decoder", new StringDecoder(StandardCharsets.UTF_8))
          .addLast("encoder", new StringEncoder(StandardCharsets.UTF_8))
          .addLast("inbound", new ReplyHandler());
    }

    @Override
    public void channelAcquired(Channel ch) {
        // Per-lease hook. Never perform blocking work here.
    }

    @Override
    public void channelReleased(Channel ch) {
        // Clean per-lease state, after ensuring no request or
        // response is still using this Channel.
    }
};
```

`AbstractChannelPoolHandler` provides no-op `acquired`/`released` implementations; override only the hooks you need.

### Never Reuse One Stateful Decoder Across Multiple Channels

`ByteToMessageDecoder` holds per-Channel cumulation state. Every newly created Channel must get its own stateful decoder/handler instances. When a physical Channel is reused by the pool, **that Channel's own pipeline** stays alive; `channelCreated` does not re-run on each acquire.

## 10. Health Checks: Active Channel Does Not Mean Ready

`ChannelHealthChecker.ACTIVE` only checks `channel.isActive()`. It cannot tell whether:

- TLS handshake completed;
- Authentication token/session is still valid;
- The backend entered draining mode;
- Unread stale response bytes remain on the socket;
- The pipeline still holds timers, request IDs, or pending promises from a prior borrower;
- The application protocol flagged the connection unusable.

Hence **active is often necessary, never sufficient for safe reuse**.

### Writing a Custom Health Checker

```java
ChannelHealthChecker checker = channel -> {
    boolean active = channel.isActive();
    boolean ready = Boolean.TRUE.equals(
        channel.attr(READY_KEY).get());
    return channel.eventLoop().newSucceededFuture(active && ready);
};
```

`READY_KEY` is an application-defined `AttributeKey<Boolean>`. This snippet is illustrative: the ready flag must be updated accurately when TLS/auth succeeds or the session fails. If a health probe requires network I/O, return an async future with a timeout—never block the EventLoop.

### Health Checks on Release

Some `SimpleChannelPool`/`FixedChannelPool` constructors take `releaseHealthCheck` to decide whether health is checked on release or only on acquire. Weigh the cost of checking, latency, and risk of placing a broken connection back into the idle pool. When a Channel suffers framing errors or request timeouts, **explicitly closing the Channel before still releasing the lease** is clean and decisive.

## 11. When Is Returning a Channel Permitted?

Never return a Channel merely because `writeAndFlush` reported success if the application is still **awaiting a response** on that socket.

| Transaction Type | Valid Moment to Return Lease |
| --- | --- |
| Protocol one-way write with no response | After write completes and outbound state is safe |
| Sequential request–response | After reading the **entire** response and clearing pending state |
| Streaming response | After `END` marker/cancellation settles with zero pending chunks |
| Protocol with server push | Only with clear multiplexing/routing; never return arbitrarily |
| TLS connection pre-handshake | Never ready to lend for normal requests |
| Framing/timeout error | Close/mark unusable then release lease so pool discards it |
| Caller cancels after request sent | Usually close before releasing unless old response can be cleanly drained |

### A Dangerous Scenario

```text
A acquires(Channel X)
A writes(request A)       → write future succeeds
A releases(Channel X)     → TOO EARLY
B acquires(Channel X)
server replies A          → B can mistakenly receive A's reply
server replies B
```

**Write success is not an application response.** A TCP write future does not prove the server received/processed the message or sent a reply.

For protocols permitting multiple concurrent requests on one Channel, build a request-ID correlation layer managing ownership at the multiplexed stream level rather than treating each Channel lease like an HTTP/2 stream.

## 12. Minimal Asynchronous Acquire/Release Pattern

An example when a service sends a **one-way message** (expecting no reply):

```java
Future<Channel> acquired = pool.acquire();

acquired.addListener((FutureListener<Channel>) f -> {
    if (!f.isSuccess()) {
        notifyAcquireFailure(f.cause());
        return;
    }

    Channel ch = f.getNow();
    ChannelFuture write = ch.writeAndFlush(message);

    write.addListener((ChannelFutureListener) written -> {
        if (written.isSuccess()) {
            // Valid ONLY if protocol expects no inbound response.
            pool.release(ch).addListener(released -> {
                if (!released.isSuccess()) {
                    recordReleaseFailure(released.cause());
                }
            });
        } else {
            // Never return a broken connection as healthy.
            ch.close().addListener(closed ->
                pool.release(ch).addListener(released ->
                    recordWriteFailure(written.cause())));
        }
    });
});
```

`notifyAcquireFailure`, `recordReleaseFailure`, and `recordWriteFailure` are application-defined callbacks, not Netty APIs. Never block the EventLoop waiting for release to finish; chain future listeners.

**Important:** In the error branch, even after calling `ch.close()`, you must still call `pool.release(ch)` exactly once. If the caller received no Channel because acquire failed, **there is no Channel to release**.

## 13. Netty 4.x Client Example Using FixedChannelPool

The complete example below sends one-way line commands: the client sends `EVENT:<text>\n` and the server **sends no application response**. This makes the lease-return point explicit: after Netty finishes the write with no inbound response expected.

The main goal is showing **acquire → write → release** across every branch where a Channel was borrowed. For request–response, hold the lease until the response arrives; see Section 15.

**File:** `PooledOneWayClient.java`; requires Java 8+ and Netty 4.1.x.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.pool.AbstractChannelPoolHandler;
import io.netty.channel.pool.ChannelHealthChecker;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;
import io.netty.util.concurrent.Promise;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PooledOneWayClient implements AutoCloseable {
    private final EventLoopGroup group = new NioEventLoopGroup(2);
    private final FixedChannelPool pool;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public PooledOneWayClient(String host, int port) {
        Bootstrap bs = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .remoteAddress(InetSocketAddress.createUnresolved(host, port))
            .option(ChannelOption.TCP_NODELAY, true)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000);

        // The pool installs its own ChannelInitializer. Pipelines
        // are configured inside channelCreated.
        AbstractChannelPoolHandler poolHandler =
            new AbstractChannelPoolHandler() {
                @Override
                public void channelCreated(Channel ch) {
                    ch.pipeline()
                      .addLast("encoder",
                          new StringEncoder(StandardCharsets.UTF_8))
                      .addLast("unexpectedInbound",
                          new ChannelInboundHandlerAdapter() {
                              @Override
                              public void channelRead(
                                  ChannelHandlerContext ctx, Object msg) {
                                  // Example protocol expects no inbound.
                                  ReferenceCountUtil.release(msg);
                                  ctx.close();
                              }
                          });
                }
            };

        pool = new FixedChannelPool(
            bs, poolHandler,
            ChannelHealthChecker.ACTIVE,
            FixedChannelPool.AcquireTimeoutAction.FAIL,
            1000,  // max 1 second in pending acquire queue
            4,     // 4 concurrently leased Channels
            32     // max 32 pending acquires
        );
    }

    // API returns a Netty Future; callers do not block the I/O EventLoop.
    public Future<Void> send(String text) {
        Promise<Void> result = group.next().newPromise();

        if (text == null || text.indexOf('\n') >= 0
                         || text.indexOf('\r') >= 0) {
            result.tryFailure(new IllegalArgumentException(
                "Invalid one-line event"));
            return result;
        }
        if (stopping.get()) {
            result.tryFailure(new IllegalStateException("Client stopping"));
            return result;
        }

        pool.acquire().addListener((FutureListener<Channel>) acquired -> {
            if (!acquired.isSuccess()) {
                result.tryFailure(acquired.cause());
                return; // Acquire failed: no lease to release.
            }

            Channel ch = acquired.getNow();

            // Caller cancelled or client stopping while acquiring?
            // Do not send; still return the borrowed Channel.
            if (result.isCancelled() || stopping.get()) {
                pool.release(ch).addListener((FutureListener<Void>) released -> {
                    if (!result.isDone()) {
                        result.tryFailure(new IllegalStateException(
                            "Client stopping"));
                    }
                });
                return;
            }

            final ChannelFuture written;
            try {
                written = ch.writeAndFlush("EVENT:" + text + "\n");
            } catch (RuntimeException unexpected) {
                // Still clean up the lease if write itself throws.
                ch.close().addListener((ChannelFutureListener) closed ->
                    finishLease(ch, unexpected, result));
                return;
            }

            written.addListener((ChannelFutureListener) write -> {
                if (write.isSuccess()) {
                    finishLease(ch, null, result);
                } else {
                    // Close broken Channel before returning to pool.
                    // channel.close() DOES NOT return the lease.
                    ch.close().addListener((ChannelFutureListener) closed ->
                        finishLease(ch, write.cause(), result));
                }
            });
        });

        return result;
    }

    private void finishLease(Channel ch,
                             Throwable writeFailure,
                             Promise<Void> result) {
        pool.release(ch).addListener((FutureListener<Void>) released -> {
            if (writeFailure != null) {
                result.tryFailure(writeFailure);
            } else if (!released.isSuccess()) {
                result.tryFailure(released.cause());
            } else {
                result.trySuccess(null);
            }
        });
    }

    // Call only after stopping producers and draining/cancelling
    // in-flight sends. Never call blocking close from a Netty EventLoop.
    @Override
    public void close() {
        stopping.set(true);
        pool.closeAsync().syncUninterruptibly();
        group.shutdownGracefully().syncUninterruptibly();
    }

    public static void main(String[] args) {
        try (PooledOneWayClient client =
                 new PooledOneWayClient("127.0.0.1", 9000)) {
            // Block only the demo main thread, never the EventLoop.
            client.send("hello").syncUninterruptibly();
            client.send("world").syncUninterruptibly();
        }
    }
}
```

### What the Example Guarantees

1. The pool is created once alongside `EventLoopGroup`; all sends share it.
2. `FixedChannelPool` bounds 4 leased connections and 32 pending acquires.
3. `channelCreated` runs only when the pool opens a new connection, not on every send.
4. After every successful acquire, there is exactly one `pool.release(ch)` path.
5. If acquire fails, the caller receives the failure without releasing a non-existent Channel.
6. When the caller cancels before receiving the Channel, code skips writing yet still releases the received Channel.
7. When write fails, code closes the Channel and still releases the lease.
8. `result` reports success only after the release future succeeds.
9. `close()` closes the pool before `EventLoopGroup` per owner lifecycle.

### Limitations to Note Explicitly

- This is a **one-way** protocol; if the server sends ACKs/responses, never release the Channel immediately after write.
- `syncUninterruptibly()` is called only from `main`/lifecycle threads, **never** from an EventLoop.
- `close()` assumes the caller already **stopped producers and waited for leased sends to settle**. Production must track active leases/in-flight futures and drain them within a deadline instead of abruptly closing the pool with active borrowers.
- `ChannelFuture` write success does not confirm the peer processed the event. At-least-once delivery/ACKs require an explicit protocol.
- Caller cancellation after write begins **does not recall** sent bytes; the lease still returns when the write callback fires.
- If unexpected inbound arrives, the handler releases `msg` and closes the Channel. If a lease is active, the send's final callback still returns the lease; the closed Channel is discarded by health policy.
- To prevent blocking DNS resolution on the connect path when using hostnames, configure a dedicated async DNS resolver such as `DnsAddressResolverGroup` on the client service; this lesson focuses on pooling.

## 14. Why Not Use Synchronous try/finally for Async Sends?

Broken code:

```java
Channel ch = pool.acquire().sync().getNow();

try {
    ch.writeAndFlush(request);
} finally {
    pool.release(ch); // May return far too early.
}
```

There are two flaws:

1. `sync()` blocks the EventLoop if invoked inside a handler.
2. `writeAndFlush` is asynchronous; `finally` executes before the write even finishes. For request–response, it guarantees premature return since the business reply hasn't even arrived yet.

In future-based code, a method's `finally` block cannot substitute for lifecycle callbacks. Instead of tying lease lifetime to lexical scope, tie cleanup to **transaction completion**, funneling through a single release path.

### When Does try-with-resources Fit?

You can wrap a Channel lease in a custom `AutoCloseable` wrapper and `close()` it only once the transaction finishes—never wrap an incomplete async call in try-with-resources. `Channel` itself is not a "pool borrow scope" that `close()` returns to a pool.

## 15. Request–Response: Release Only After Receiving the Full Response

For simple TCP RPC, one lease typically represents **one in-flight request–response**. State table:

| State | Action | Safe to Release? |
| --- | --- | --- |
| `ACQUIRING` | Waiting on `pool.acquire()` | No Channel yet |
| `ACQUIRED` | Setting up request ID/promise/timer | No |
| `WRITING` | Sending request | No |
| `WAITING_RESPONSE` | Written, full frame not yet received | **No** |
| `COMPLETED` | Response decoded and pending state cleaned | Yes |
| `FAILED/TIMED_OUT` | Cannot guarantee no stale reply remains | Close/discard, **still release lease** |
| `RETURNING` | Awaiting `pool.release(ch)` | Must not touch Channel anymore |
| `RETURNED` | Release future complete | Must never touch Channel |

### Asynchronous Ownership Pattern

```java
pool.acquire().addListener((FutureListener<Channel>) acquired -> {
    if (!acquired.isSuccess()) {
        callerPromise.tryFailure(acquired.cause());
        return;
    }

    Channel ch = acquired.getNow();
    OneResponseHandler handler =
        ch.pipeline().get(OneResponseHandler.class);

    // At most one request per borrowed Channel in this pattern.
    // Handler completes Promise<Response> once full frame arrives.
    Future<Response> reply = handler.sendAndAwait(ch, request);

    reply.addListener((FutureListener<Response>) completed -> {
        if (!completed.isSuccess()) {
            // Stale reply / partial frame may remain in TCP stream.
            ch.close().addListener(closed ->
                releaseAndComplete(pool, ch, completed, callerPromise));
        } else {
            // Handler must have cleared per-request state and ensured
            // protocol allows no unsolicited responses.
            releaseAndComplete(pool, ch, completed, callerPromise);
        }
    });
});
```

`OneResponseHandler.sendAndAwait` and `releaseAndComplete` are **pseudocode**: the application implements the contract, timeouts, cleanup, and completion. The key point is that **release follows the response future**, not the write future.

### Why Should Timeouts Close the Channel?

If request A times out while the server delivers response A 100 ms later, returning the Channel for request B risks B reading A's response. On a sequential protocol **without correlation IDs**, closing an errored/timed-out Channel and then releasing the lease so the pool discards it and opens a fresh Channel for later requests is far simpler than attempting to resynchronize the stream.

If the protocol carries request IDs, the response parser can filter late replies, though you still need state machines, timeouts, and stale-reply policies. Never rely on the pool to magically "scrub" unread frames sitting in a socket.

## 16. ChannelPoolHandler Does Not Clear Business Pending Requests

`channelReleased` is handy for observing/resetting lease state, yet **must not be treated as the final checkpoint deciding whether the Channel enters the idle pool**. In Netty 4.1's `SimpleChannelPool`, the healthy return path may call `offerChannel(channel)` **before** `handler.channelReleased(channel)`. Therefore, state cleanliness must be guaranteed **before calling `pool.release(ch)`**; the release hook serves only as an observational/defensive layer.

Example at the *borrower* transaction completion site:

```java
ReplyHandler h = ch.pipeline().get(ReplyHandler.class);
boolean clean = h != null && !h.hasInFlightRequest();

if (!clean) {
    // Cannot prove clean state: discard socket first.
    ch.close().addListener(closed -> pool.release(ch));
} else {
    pool.release(ch); // In real code, observe the release Future.
}
```

`ReplyHandler` is illustrative with an application-defined `hasInFlightRequest()`; production code tracks the release future and enforces exactly-once return. Handlers are installed in `channelCreated`. If dirty state is detected inside `channelReleased`, log metrics/close the Channel defensively, yet never rely on throwing from that hook to stop another borrower from grabbing an already-offered Channel.

### What Exactly Needs Resetting?

- Finished pending request promise/timeout: must be removed before release.
- Connection-scoped authentication context may remain valid; do not wipe it if the backend relies on the session.
- Per-request state (request IDs, response aggregators, tracing scopes) must be terminated.
- Read/write watermarks or `AUTO_READ` if altered by the app must be restored to normal policy.
- Incomplete decoder cumulation bytes can corrupt reuse; never call `clear()` on a `ByteBuf` to "patch" a protocol mid-response.

**Pooling requires classifying which state belongs to the Channel's lifetime versus a single lease.** If state cannot be reset safely, close the Channel and release the lease instead of reusing it.

## 17. Acquire Failures, Cancellation, and Double Release

### Acquire Failures

`pool.acquire()` returns a failed `Future<Channel>` due to:

- Pool closed or shutting down;
- TCP connect failure;
- Health check failure;
- `maxPendingAcquires` exhausted;
- Waiting past acquire timeout.

With no Channel granted, **do not release**. Inspect the failure cause, propagate a meaningful error to the caller, and never retry endlessly on the EventLoop.

### Caller Cancels While Still Waiting to Acquire

This can happen:

```text
t=0     Caller requests acquire
t=1     Caller cancels request
t=2     Acquire finishes, returning Channel X
```

If code ignores the acquire future once the user cancels, Channel X leaks its lease. **Keep listening to the acquire result**, and if it succeeds after cancellation, release that Channel immediately without sending a request.

### Caller Cancels After Request Was Sent

You cannot guarantee the request didn't reach the server. In a request–response protocol lacking correlation, close the Channel to avoid misrouting a late reply, then release the lease. Never release immediately on caller cancel while workers/handlers are still actively reading or writing on that Channel.

### Double Release

Timeout and response callbacks can fire nearly simultaneously. Enforce an exactly-once return guard:

```java
final class LeaseGuard {
    private final AtomicBoolean returned = new AtomicBoolean();

    boolean claimReturn() {
        return returned.compareAndSet(false, true);
    }
}
```

`AtomicBoolean` only prevents calling the return path twice; it does not fix application protocol bugs by itself. When all callbacks are serialized on a single EventLoop, a plain boolean confined to that executor can also suffice.

## 18. Unhealthy Channel: Close First, Then Return the Lease

When a Channel breaks, `close()` does not replace `pool.release(channel)`. Proper contract:

```java
Channel ch = leasedChannel;

ch.close().addListener((ChannelFutureListener) closed -> {
    pool.release(ch).addListener(released -> {
        if (!released.isSuccess()) {
            recordReleaseFailure(released.cause());
        }
    });
});
```

Waiting for `closeFuture` to complete before calling release ensures the Channel is already inactive when the pool decides whether to keep it. The default `ACTIVE` health checker will never put a closed Channel back into reuse.

### Reasons to Discard a Channel

- Framing decoder error or invalid wire protocol;
- Application timeout when late responses cannot be distinguished;
- Untrusted TLS session/certificate/authentication state;
- Backend closed the socket;
- Partial write / indeterminate protocol state;
- Uncleaned state left over from a prior lease.

Never call `pool.release(ch)` expecting it to "repair" a broken Channel. The pool discards unhealthy Channels, while business logic remains responsible for cleaning up that request's promises and ByteBufs.

## 19. FixedChannelPool Does Not Solve All Backpressure

Suppose `maxConnections = 8` and `maxPendingAcquires = 64`. The client may still experience:

- 8 requests actively holding Channels;
- 64 callers waiting to acquire;
- Thousands of tasks sitting in upstream producer queues;
- Many pending ByteBufs held outside the pool;
- Full outbound buffers due to a slow-reading peer.

The pool caps **acquired Channels** and one wait queue layer, not total application memory or business request volume.

### Complementary Limits

1. Service-wide total in-flight request limit.
2. Cap on pending bytes/payloads.
3. Overall deadline covering acquire + connect + request + response.
4. Bounded upstream producer queues / fast rejection.
5. `Channel.isWritable()` and `WRITE_BUFFER_WATER_MARK` for outbound flow.
6. Max frame length and response size bounds.
7. Bounded worker executors; never block EventLoops.
8. Metrics for latency, acquire wait, pending queues, unhealthy Channels, connect failures, and release errors.

### AcquireTimeoutAction.NEW Is Dangerous When a Hard Cap Is Required

`NEW` can open connections past `maxConnections` when waits expire. If the backend enforces a strict connection cap, pick `FAIL` and shed overload cleanly rather than using `NEW` to "clear" a queue and unintentionally triggering a connection storm.

## 20. Testing Pooling with LocalChannel / LocalServerChannel

`EmbeddedChannel` works well for unit testing handler and codec logic, yet **cannot fully substitute for pool integration tests** that exercise connect/close/reuse lifecycles.

Netty provides `LocalServerChannel` and `LocalChannel` for in-process transport connections without real TCP sockets. This lets you test `FixedChannelPool` without depending on DNS, TCP ports, or OS networking.

### JUnit Jupiter: Two Acquires, Only One Lease Granted Immediately

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.DefaultEventLoopGroup;
import io.netty.channel.pool.AbstractChannelPoolHandler;
import io.netty.channel.pool.FixedChannelPool;
import io.netty.channel.local.LocalAddress;
import io.netty.channel.local.LocalChannel;
import io.netty.channel.local.LocalServerChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FixedChannelPoolTest {
    @Test
    void nextAcquireWaitsUntilFirstChannelIsReleased() {
        DefaultEventLoopGroup loops = new DefaultEventLoopGroup(2);
        LocalAddress address = new LocalAddress(
            "pool-test-" + System.nanoTime());

        Channel server = null;
        FixedChannelPool pool = null;

        try {
            server = new ServerBootstrap()
                .group(loops)
                .channel(LocalServerChannel.class)
                .childHandler(new ChannelInboundHandlerAdapter())
                .bind(address)
                .syncUninterruptibly()
                .channel();

            Bootstrap client = new Bootstrap()
                .group(loops)
                .channel(LocalChannel.class)
                .remoteAddress(address);

            pool = new FixedChannelPool(
                client,
                new AbstractChannelPoolHandler() {
                    @Override
                    public void channelCreated(Channel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                },
                1, // maxConnections
                1  // maxPendingAcquires
            );

            Channel first =
                pool.acquire().syncUninterruptibly().getNow();
            Future<Channel> second = pool.acquire();

            // Pool currently has one borrowed Channel.
            assertFalse(second.isDone());

            // Key: return the lease, do not just close the Channel.
            pool.release(first).syncUninterruptibly();

            Channel next = second.syncUninterruptibly().getNow();
            assertSame(first, next); // Active idle Channel is reused.
            pool.release(next).syncUninterruptibly();
        } finally {
            if (pool != null) {
                pool.closeAsync().syncUninterruptibly();
            }
            if (server != null) {
                server.close().syncUninterruptibly();
            }
            loops.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

**Note:** This test invokes `syncUninterruptibly()` on the JUnit thread, not an EventLoop. Never copy this blocking pattern into `channelRead0`/`channelActive`. The test demonstrates borrow/return ordering; real test suites should add timeouts to protect test runners from hanging and test network failures separately.

### Testing That a Closed Channel Still Must Be Released

```java
Channel leased = pool.acquire().syncUninterruptibly().getNow();

// Closing the connection does not automatically return the acquired lease.
leased.close().syncUninterruptibly();

// Pool contract still requires releasing even a closed Channel.
pool.release(leased).syncUninterruptibly();

// Subsequent acquire can now open another healthy Channel.
Channel replacement =
    pool.acquire().syncUninterruptibly().getNow();
pool.release(replacement).syncUninterruptibly();
```

This second snippet assumes the same `LocalChannel` test fixture `pool` running on the test thread. After closing, the old Channel is discarded; never assert a specific replacement Channel identity if other idle Channels may exist in the pool.

## 21. What Does EmbeddedChannel Test for Pooling?

`EmbeddedChannel` executes handlers in memory, yet does not simulate a `FixedChannelPool` with real socket/transport lifecycles.

Use it for:

- `LineBasedFrameDecoder` handling partial frames and coalesced frames;
- Response handlers completing promises only upon full messages;
- Request handler state being cleared before release;
- Unsolicited/late responses being dropped/closed per policy;
- Error/timeout paths releasing ByteBufs;
- Outbound encoders producing expected bytes.

A frame test example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class PooledProtocolFramingTest {
    @Test
    void waitsForCompleteReplyBeforeBusinessCanFinish() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LineBasedFrameDecoder(4096));

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PO", StandardCharsets.UTF_8));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.copiedBuffer(
                "NG\n", StandardCharsets.UTF_8));

            ByteBuf frame = ch.readInbound();
            try {
                assertNotNull(frame);
                assertEquals("PONG",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                if (frame != null) frame.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test shows why you cannot release a request–response lease as soon as the first few bytes arrive: the decoder is still waiting for the delimiter. It does **not** prove the pool releases exactly once; that requires real pool tests or a test double tracking lease state.

## 22. Pooling with HTTP/1.1, HTTP/2, WebSocket, and TLS

### HTTP/1.1 Keep-Alive

One TCP Channel can serve sequential requests. When leasing a Channel for one request, **consume the entire HTTP response**—including body per `Content-Length`, chunked transfer, and protocol state—before returning the Channel. An unfinished response corrupts the next request's stream.

HTTP pipelining/multiplexing requires a separate design; never return a Channel right after header completion while the body is still arriving.

### HTTP/2

One TCP/TLS Channel carries multiple concurrent streams. Holding an entire Channel lease for **one** request with `maxConnections = 8` wastes HTTP/2's multiplexing. Manage concurrency at the stream level within negotiated `MAX_CONCURRENT_STREAMS`, while keeping connection-level state in the connection pool.

### WebSocket or Custom Stateful Sessions

An upgraded WebSocket is typically a long-lived bidirectional session unsuited to short per-message borrow/return cycles under `ChannelPool`. Protocols with server push or subscriptions need long-lived owners or routers with explicit correlation.

### TLS and Authentication

TLS handshakes normally occur when opening a new Channel; reusing Channels avoids repeating handshakes per request. Still:

- `Channel.isActive()` does not prove TLS `handshakeFuture` succeeded;
- Pools should not hand out Channels that haven't passed handshake/authentication if business traffic requires readiness;
- Sessions/tokens can expire while a connection sits idle;
- TLS SNI/hostnames and certificate policies must match the right endpoint;
- Never pool Channels across hosts/ports/tenants with distinct authentication unless the protocol supports it.

A pool is a transport mechanism; it does not enforce identity/session security by itself.

## 23. ChannelPoolMap: Multiple Endpoints Require Multiple Pools

When calling multiple backends, never keep a single pool and send requests for different hostnames over one already-connected socket. One TCP Channel has a fixed remote endpoint.

A key typically comprises:

```text
(hostname, port, TLS policy, proxy config, tenant/session scope)
```

Netty provides `AbstractChannelPoolMap` to manage pools per key. You can also maintain a service-owned `Map<EndpointKey, FixedChannelPool>` for custom policies, ensuring you close **every pool** when an endpoint or service stops.

DNS IP changes do not migrate old Channels; when a hostname/backend moves, pools need max connection age, health checks, and reconnect policies. Under TLS, never reuse a Channel verified for hostname A to serve hostname B merely because both resolve to the same IP.

### Responsibilities Outside the Pool

- Selecting backends via service discovery;
- Idempotent request retries;
- Distributed load balancing across hosts;
- Application-level correlation IDs;
- Circuit breakers;
- Per-user rate limiting.

These mechanisms integrate alongside a pool, rather than expecting `FixedChannelPool` to handle everything.

## 24. Shutdown: Stop, Drain, Close

A pool lives for the duration of the TCP client service. An operational shutdown sequence:

1. Mark service **stopping**, rejecting new requests/borrows.
2. Stop retries/reconnects and request-generating producers.
3. Await or cancel in-flight requests within a deadline; never return a Channel while stale callbacks can still touch it.
4. For timed-out/cancelled requests with dirty protocol state, close the Channel and **release the lease**.
5. Wait for release futures to finish so pool counters and queues settle cleanly.
6. Call `pool.closeAsync()` or `pool.close()` per API/shutdown plan; close idle Channels and settle pending acquisitions per contract.
7. Close the resolver group (if service-owned), then shut down `EventLoopGroup`.
8. Clean up remaining worker executors, byte buffers, and application pending state.

**Never execute blocking close/waits inside the EventLoop.** `pool.closeAsync()` returns a future for a lifecycle manager on another thread to await.

### Closing the Pool Does Not Replace Releasing Leases

Even if you plan to call `pool.close()` immediately afterward, having called `acquire()` still obligates you to release that Channel once. When shutting down with borrowed Channels active, coordinate client-owned cancellation/cleanup rather than expecting the pool to know which business requests remain unfinished.

## 25. Metrics and Troubleshooting

| Metric / Symptom | Likely Explanation | Where to Inspect |
| --- | --- | --- |
| `acquiredChannelCount` climbs to max and stays stuck | Forgotten release or overly long leases | Completion/`finally` paths, timeouts/cancellations |
| High acquire wait p99 | Slow backend, undersized pool, slow responses | SLAs, `maxConnections`, response latencies |
| Too many pending acquires | Producer outpaces capacity | Bounded upstream, `maxPendingAcquires`, fail-fast |
| High rate of new connections | Pool not reusing, unhealthy Channels, server closes | Health checks, TCP keepalive, idle timeouts |
| Response for A delivered to B | Channel returned before full reply | Framing, protocol state, request IDs |
| `IllegalReferenceCountException` | ByteBuf released by wrong owner | `SimpleChannelInboundHandler`/decoders, ByteBuf refCnt |
| Double release of Channel | Multiple callbacks cleaning up the same lease | Single-completion guard |
| Memory grows despite small `maxConnections` | Unbounded queues/upstream ByteBufs/pending messages | Bound bytes/requests, not just sockets |
| TCP active yet app unready | TLS/authentication incomplete | Application health checker |
| Acquires keep arriving after pool close | Producers/retries not stopped | Lifecycle gate / stop flags |
| TLS errors only on Channel reuse | Session/hostname/tenant mismatch | Pool keys, TLS state, app auth |
| High latency during pool handler callbacks | Blocking work inside EventLoop | Remove I/O/blocking calls from callbacks |

### Step-by-Step Debugging Order

1. For every successful `acquire()`, log an internal lease ID and timestamp.
2. Verify exactly one `pool.release(channel)` goes to the right owning pool.
3. Distinguish `channel.close()` from `pool.release()`.
4. Confirm the exact transaction completion point: write or full response?
5. Verify per-Channel state is clean at `channelReleased`.
6. Measure acquire wait, TCP connect, TLS handshake, and request latency separately.
7. Count pending acquires, rejections, and timeouts.
8. Verify Channel inactive, timeout, and cancel paths all clean up properly.
9. Check whether the server closes idle sockets or enforces heartbeat/keepalive policies.
10. Test adverse callback orderings, not just the happy path.

Never log raw sensitive payloads to debug pooling. Log anonymized lease IDs, Channel IDs, endpoints, durations, and health states per policy.

## 26. Common Mental Errors

1. **"The socket closed, so I don't need to return it to the pool."** Wrong: `ChannelPool` requires releasing even closed Channels.
2. **"SimpleChannelPool caps connections automatically."** Wrong: it enforces no hard concurrency cap.
3. **"FixedChannelPool(maxConnections=8) caps the wait queue at 8 too."** Wrong: configure `maxPendingAcquires` explicitly.
4. **"AcquireTimeoutAction.NEW respects the hard cap."** Wrong: it can allocate extra Channels upon timeout.
5. **"Write future success means the request finished."** Wrong when a response is expected.
6. **"Pool release frees ByteBufs and pending promises."** Wrong: those have separate ownership.
7. **"Active Channel means TLS/auth ready."** Wrong: that checks only basic transport health.
8. **"channelCreated runs on every acquire."** Wrong: it runs only when creating a new physical Channel.
9. **"channelReleased automatically cancels running requests."** Wrong: the borrower must finish/abort properly beforehand.
10. **"Calling pool.close replaces borrower releases."** Wrong: coordinate draining and releases cleanly.
11. **"If caller cancels acquire, ignore its callback."** Wrong: a Channel may already have been leased and needs returning.
12. **"One pool can share Channels across hosts if DNS resolves to the same IP."** Wrong: endpoints, TLS, and session policies differ.
13. **"One leased Channel supports unlimited concurrent responses without request IDs."** Wrong: multiplexing requires correlation.
14. **"maxConnections bounds pending ByteBufs too."** Wrong: bound bytes and queues explicitly.
15. **"Waiting with `sync()` in `channelRead0` simplifies code."** Wrong: blocks the EventLoop and risks deadlock.
16. **"Health checker catches every protocol bug."** Wrong: `ACTIVE` checks only `isActive`.
17. **"After returning a Channel to the pool, an old timeout can still close it."** Wrong: lease ownership already moved on.
18. **"EmbeddedChannel proves pooling opens real TCP connections properly."** Wrong: use `LocalChannel` or TCP integration tests.
19. **"With a pool, DNS TTL/reconnect no longer matters."** Wrong: existing sockets stay pinned to their initial IP.
20. **"Release success means the server processed the request."** Wrong: it reflects only pool bookkeeping.

## 27. Hands-on Exercises

### Exercise A — Drawing the Lease State Machine

Draw the diagram from `acquire pending` to `acquired`, `writing`, `waiting response`, `returning`, and `returned`. Mark error/timeout/cancel branches and verify every path hits exactly one `release`.

### Exercise B — Simple vs. Fixed Under Load

Trigger 20 concurrent acquires before any release. Compare `SimpleChannelPool` and `FixedChannelPool(maxConnections=4, maxPendingAcquires=8)`. Count new Channels created, pending entries, and failed acquires without blocking the EventLoop.

### Exercise C — Closing Without Releasing

With `FixedChannelPool` (`maxConnections = 1`), acquire a Channel and close it **without releasing**. Observe the second acquire waiting or rejecting per pool policy. Then release the closed Channel and confirm a subsequent acquire creates a new connection.

### Exercise D — Preventing Double Release

Simulate timeout and response events firing close together. Guard with a completion token and assert `pool.release(ch)` runs exactly once.

### Exercise E — Returning the Channel at the Right Moment

Implement a request–response handler using `LineBasedFrameDecoder`. Feed a `PONG` frame split as `"PO"` and `"NG\n"`. Complete the response future and release the Channel only after the second chunk.

### Exercise F — Dirty Channel

Trigger a request timeout where the server sends a delayed response. Try returning the Channel immediately to see the mismatch risk; fix it by closing before release or adding correlation IDs with late-response handling.

### Exercise G — Custom Health Checker

Add attribute `READY_KEY` and set it only after application handshake. Verify an active yet unready Channel is discarded or withheld from business callers.

### Exercise H — Shutdown with In-Flight Requests

Set up two borrowed Channels, one idle Channel, and three pending acquires. Stop producers, drain/cancel requests within a deadline, return leases, call `closeAsync`, and shut down `EventLoopGroup`. Verify zero Channel or ByteBuf ownership leaks.

### Self-Assessment Questions

1. Does `SimpleChannelPool` limit concurrent Channels?
2. What does `FixedChannelPool` limit, and how does `maxPendingAcquires` differ from `maxConnections`?
3. What are the consequences of `AcquireTimeoutAction.FAIL` vs. `NEW`?
4. Why must even a closed Channel be released?
5. May you release a Channel once write future succeeds if the response hasn't arrived?
6. How do `pool.release(channel)` and `byteBuf.release()` differ?
7. When does `ChannelPoolHandler.channelCreated` run?
8. Why must pipelines be installed in `channelCreated` when using `SimpleChannelPool`?
9. What does `ChannelHealthChecker.ACTIVE` inspect?
10. Why is TLS handshake completion a separate readiness requirement?
11. If a caller cancels an acquire that later succeeds, what must happen?
12. When a response arrives late after timeout, why might the Channel hold corrupted state?
13. How do you prevent double release when timeout and response race?
14. Even when `FixedChannelPool` caps at eight Channels, how can OOM still occur?
15. What does `LocalChannel` test that `EmbeddedChannel` cannot?
16. During service shutdown, can `pool.close()` replace releasing active leases?
17. Why should HTTP/2 normally manage concurrency per stream?
18. Why shouldn't one Channel be shared between two hosts with different TLS identities?
19. Can `channelReleased` automatically be assumed to have cancelled all running requests?
20. What does release future success prove, and what does it not prove?

## 28. Key Takeaways

**Channel pools save connection setup costs, yet create a strict ownership contract.** `SimpleChannelPool` reuses idle Channels without limiting concurrent Channels; `FixedChannelPool` adds borrowed-connection caps, a pending acquire queue, and timeout policies. Every successful `acquire()` must pair with **exactly one** `pool.release(channel)` back to the **same pool**, **even when the Channel has closed**. A Channel may be returned only once protocol state is clean and its request has finished; on timeouts or errors risking late replies, **close and still release** so the pool discards it.

Use `ChannelPoolHandler.channelCreated` to set up pipelines and `channelAcquired`/`channelReleased` to monitor and verify state. `ChannelHealthChecker.ACTIVE` does not verify TLS/authentication or absence of pending replies. Bound queues and bytes, monitor acquire waits, close pools after draining leases, avoid blocking the EventLoop, and test both handler behavior with `EmbeddedChannel` and pool behavior with `LocalChannel` or real TCP.

## 29. Netty API References

Official Netty 4.1 contracts for verification:

- `ChannelPool`: https://netty.io/4.1/api/io/netty/channel/pool/ChannelPool.html
- `ChannelPoolHandler`: https://netty.io/4.1/api/io/netty/channel/pool/ChannelPoolHandler.html
- `ChannelHealthChecker`: https://netty.io/4.1/api/io/netty/channel/pool/ChannelHealthChecker.html
- `SimpleChannelPool`: https://netty.io/4.1/api/io/netty/channel/pool/SimpleChannelPool.html
- `FixedChannelPool`: https://netty.io/4.1/api/io/netty/channel/pool/FixedChannelPool.html
- `FixedChannelPool.AcquireTimeoutAction`: https://netty.io/4.1/api/io/netty/channel/pool/FixedChannelPool.AcquireTimeoutAction.html

Note that constructor signatures/details can vary slightly across Netty 4.1.x versions. For production systems, pin your dependency version, check its matching JavaDocs, and add application-level networking and shutdown tests.
