# Per-Channel State vs. Shared State

> **Chapter: Handler Design**  
> **Context:** Module `RUNTIME_NETWORK_ENGINE_NETTY` builds asynchronous TCP/UDP clients and servers using `EventLoop`, `ChannelPipeline`, codecs, `ByteBuf`, TLS, and backpressure. This lesson answers a foundational design question: **which data belongs to a single connection, which data belongs to the whole application, and from which threads are Handlers allowed to access them?**

## 1. Why Must We Distinguish Between the Two Types of State?

A TCP server can serve thousands of devices. Each connection has its own message counter, authentication state, parsing buffer, and last active timestamp. At the same time, the server also maintains shared information such as total connections, system-wide rate limits, an online device registry, or a metadata cache.

Placing these two kinds of data indiscriminately into the same `ChannelHandler` object can cause:

- **Cross-client state leakage:** client B accidentally uses client A's identity, token, or partial frame.
- **Race conditions:** multiple `EventLoop`s concurrently mutate a field in a shared handler.
- **Resource leaks:** holding onto `Channel`, timers, or `ByteBuf` instances after a connection has closed.
- **Performance degradation:** shared locks or blocking operations slow down many clients.
- **Incorrect processing order:** offloaded work returns on another thread and mutates state owned by the event loop.

Distinguish the scopes:

| State type | Ownership scope | Examples | Common management mechanisms |
|---|---|---|---|
| **Per-Channel state** | One specific connection/`Channel` | Session, frame counter, auth state, parser, timer | Dedicated handler instance, `Channel.attr(AttributeKey)`, private state inside decoder |
| **Shared state** | Multiple Channels or whole service | Total requests, connection quota, online registry, cache | `AtomicInteger`, `LongAdder`, `ConcurrentHashMap`, immutable objects, a single state-owning executor |
| **Per-request state** | One request, possibly shorter-lived than the connection | Correlation ID, timeout, result promise | Request context/ID, bounded queue, cleanup on completion or disconnect |

One object can hold multiple kinds of state, but every field must have **clear ownership and access rules**.

## 2. Foundation: Channel, Pipeline, Handler, and EventLoop

Each `Channel` has one `ChannelPipeline`. The pipeline holds `ChannelHandlerContext` instances bound to handlers and directs inbound/outbound processing. A TCP server normally creates a dedicated child `SocketChannel` for each client.

~~~mermaid
flowchart TB
    E1["Worker EventLoop 1"] --> A["Channel A / Pipeline A"]
    E1 --> B["Channel B / Pipeline B"]
    E2["Worker EventLoop 2"] --> C["Channel C / Pipeline C"]
    A --> PA["State A: session, auth, counter"]
    B --> PB["State B: session, auth, counter"]
    C --> PC["State C: session, auth, counter"]
    A --> S["Shared: metrics, registry, limits"]
    B --> S
    C --> S
~~~

Key facts to grasp:

1. **One EventLoop serves multiple Channels.** This does not mean the state of those Channels should be mixed together.
2. **A Channel normally stays pinned to one EventLoop while registered.** Its default I/O callbacks are serialized on that loop.
3. **Channels on different EventLoops can be processed concurrently.** Any field shared across them must be concurrency-safe.
4. **Handlers do not always map 1:1 to a Channel.** You can create a new handler per pipeline, or reuse a `@Sharable` handler across pipelines.
5. **Executor exception:** if a handler is added with a dedicated `EventExecutorGroup`, that handler's callbacks can run on an executor different from `channel.eventLoop()`. You must identify the exact thread owning the state.

EventLoop serialization protects state only when **all reads and writes to that state actually execute through the same serialized mechanism**. It does not automatically make any object attached to a Channel thread-safe.

## 3. Pattern 1: One Dedicated Handler Instance Per Channel

A straightforward approach is creating fresh handlers in `ChannelInitializer` for each incoming client:

~~~java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(4096))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new PerConnectionHandler()); // Fresh per child.
    }
});
~~~

`PerConnectionHandler` can directly hold fields belonging to that connection:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PerConnectionHandler
        extends SimpleChannelInboundHandler<String> {

    private long receivedMessages;
    private long connectedAtNanos;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        connectedAtNanos = System.nanoTime();
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        receivedMessages++;
        ctx.writeAndFlush("received=" + receivedMessages + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        try {
            long livedNanos = System.nanoTime() - connectedAtNanos;
            // Record lightweight metric without blocking EventLoop.
            // Guard state if channel never became active.
        } finally {
            ctx.fireChannelInactive();
        }
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

**Why does `long receivedMessages` not need `AtomicLong` in this example?** Because this instance is attached to only one child, its callbacks execute on the same I/O EventLoop, and no external thread accesses the field, increments are serialized. The crucial condition is **never accessing the field from another executor**.

### 3.1. When Is This Pattern Appropriate?

- The handler has rich per-connection state and logic, such as a state-machine parser, authentication flow, or session protocol.
- You want readable code: state sits right next to the callbacks operating on it.
- There is no need to share the same instance across clients.
- You want to avoid managing `AttributeKey` lookups for every field.

### 3.2. Drawbacks

If each connection creates many handlers or large state objects, object counts grow with the client count. This is **not automatically a problem**: prioritize correctness first, then profile heap/direct memory and live objects. Do not reuse a stateful parser just to save a tiny allocation.

**Warning:** never create a single `PerConnectionHandler` instance and attach it to every client. Handlers not marked `@Sharable` are normally rejected when added to multiple pipelines; even apart from registration errors, `receivedMessages` would mix across connections if sharing were forced.

## 4. Pattern 2: Per-Channel State via AttributeKey

Netty provides a per-`Channel` attribute storage area:

~~~java
private static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf("demo.handler-design.session");
~~~

Setting state:

~~~java
Session session = new Session(System.nanoTime());
ctx.channel().attr(SESSION_KEY).set(session);
~~~

Accessing state:

~~~java
Session session = ctx.channel().attr(SESSION_KEY).get();
if (session != null) {
    session.recordMessage();
}
~~~

Removing and cleaning up when the connection closes:

~~~java
Session session = ctx.channel().attr(SESSION_KEY).getAndSet(null);
if (session != null) {
    session.cleanup();
}
~~~

These attributes are bound to **the specific Channel**, even if the same handler instance is used across many Channels.

### 4.1. AttributeKey Is a Shared Key, Not Shared Data

~~~java
static final AttributeKey<Session> SESSION_KEY = ...;
~~~

`static final` here only means multiple Channels share **the key definition**. `channelA.attr(SESSION_KEY).get()` and `channelB.attr(SESSION_KEY).get()` still return distinct objects when initialized separately.

Choose stable, well-namespaced `AttributeKey` names to avoid collisions with other modules. Do not create a new key with a random name per message; keys identify fields, not field contents.

### 4.2. Attributes Have Atomic References, But Session Is Not Automatically Thread-Safe

Attribute operations like `getAndSet(null)` manage the reference atomically. However:

~~~java
final class Session {
    long messages;
}
~~~

`session.messages++` **does not become concurrency-safe** just because `session` was retrieved from `Channel.attr(...)`. If a worker thread and an EventLoop both mutate `messages`, data races or visibility issues still occur.

Choose explicitly for each field:

- All updates run on **one EventLoop/serialized executor**: plain fields are fine.
- Multiple threads update it: route mutations back to an owner executor or use appropriate concurrent primitives.
- Only sharing immutable snapshots: construct immutable objects and publish safely.
- Multi-field compound invariants: a single `AtomicInteger` cannot guarantee session-wide consistency on its own.

### 4.3. When Should You Use Channel.attr?

`Channel.attr(...)` fits well when you want handlers to **share one instance** while keeping per-Channel sessions, or when multiple handlers in the same pipeline need to reference a shared session.

For instance, an authentication handler, command handler, and metrics handler in one pipeline can all access connection state via one `AttributeKey<Session>`. Maintain module boundaries: do not turn a catch-all `Session` into a dumping ground for every request-related field, or complex state transitions will become hard to maintain.

## 5. Pattern 3: Sharing a Handler Instance with @Sharable

Netty allows a `ChannelHandler` to be added to multiple pipelines if it is designed to be shared and annotated with `@ChannelHandler.Sharable`.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class SharedCountingHandler
        extends SimpleChannelInboundHandler<String> {

    private final LongAdder globalMessageCount = new LongAdder();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        globalMessageCount.increment();
        ctx.writeAndFlush("OK\n");
    }

    public long messagesObserved() {
        return globalMessageCount.sum();
    }
}
~~~

You can create **one instance**:

~~~java
SharedCountingHandler shared = new SharedCountingHandler();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(4096))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(shared);
    }
});
~~~

Here the shared handler has no mutable per-channel fields. `LongAdder` is a shared accumulator designed for concurrent updates. Calling `sum()` provides an approximate statistical reading near the time of observation, **not** a strictly linearizable snapshot across concurrent updates.

### 5.1. @Sharable Is a Design Commitment, Not Magic

**Annotating `@Sharable` does not make a handler thread-safe.** It expresses the author's commitment that the instance can be added to multiple pipelines without corrupting state or concurrency.

Dangerous example:

~~~java
@ChannelHandler.Sharable
public final class WrongHandler
        extends SimpleChannelInboundHandler<String> {

    private long messagesOfCurrentClient; // Does not belong to any specific client!
    private String currentUserId;         // Can mix identities across clients.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {
        messagesOfCurrentClient++;
        currentUserId = request;
        ctx.writeAndFlush(currentUserId + "\n");
    }
}
~~~

Suppose Channel A runs on EventLoop E1, and Channel B runs on EventLoop E2. Both callbacks can execute concurrently:

~~~text
E1 / Channel A: currentUserId = "alice"
E2 / Channel B: currentUserId = "bob"
E1 / Channel A: write(currentUserId)  → may send "bob"
~~~

This is an **identity-linked state mix-up**, more severe than miscounting. Adding `volatile` to `currentUserId` does not fix the fact that there is only **one slot for all clients**. Using a `ConcurrentHashMap` does not automatically fix it either if business logic fails to key entries by channel/session.

### 5.2. What About Handlers Without @Sharable?

A `ChannelHandlerAdapter` not designed for sharing should not have the same instance added to multiple pipelines; Netty checks many cases of reusing non-`@Sharable` handlers and throws an error. Do not fix this by **merely adding the annotation** if the handler holds per-channel state internally.

The right fix is one of two options:

1. Create a new handler per Channel; or
2. Move per-Channel state into `Channel.attr(...)`, keep only immutable config and thread-safe shared state in the shared instance, and only then mark it `@Sharable`.

### 5.3. Stateful Codecs Must Not Be Shared Arbitrarily

Even if a codec declares few fields in your own code, its superclass may hold state such as:

- Accumulated bytes of an incomplete frame;
- Intermediate parsing results;
- Pending buffers;
- Connection context.

For example, `ByteToMessageDecoder` is inherently stateful per channel and not designed to be shared. In `ChannelInitializer`, create a new decoder for each Channel. `SslHandler` is also TLS-session-specific: create one per connection via `SslContext.newHandler(...)`; never share one `SslHandler` across multiple clients.

Do not infer that a handler is share-safe purely from its class name or from not seeing mutable fields in your subclass.

## 6. EventLoop Thread Confinement: Conditions for Using Plain State

Common Netty model:

~~~mermaid
flowchart LR
    A["Channel A"] --> E1["EventLoop 1"]
    B["Channel B"] --> E1
    C["Channel C"] --> E2["EventLoop 2"]
    E1 --> HA["Callbacks for A and B serialized on E1"]
    E2 --> HC["Callbacks for C on E2"]
    HA --> SH["Shared metrics / registry"]
    HC --> SH
~~~

For **a single Channel** whose handler runs on the default EventLoop, callbacks are serialized; the handler can keep a `long sequence` in plain private state without locks as long as no other thread touches it.

However:

- Other Channels on other EventLoops can execute in parallel.
- Even on the same loop, a blocking handler on A will stall B.
- Accessing `Session` from a pool outside the event loop breaks thread-confinement assumptions.
- If `DefaultEventExecutorGroup` is used for a handler, its callbacks may run on the assigned executor rather than the I/O EventLoop. You must redefine which thread owns the state and how handlers/executors communicate.

### 6.1. Returning State Updates to the Right Owner

When state is owned by the I/O EventLoop, code running in a worker pool can dispatch tasks back to `channel.eventLoop()`:

~~~java
Channel channel = ctx.channel();
Session expected = channel.attr(SESSION_KEY).get();

// A callback running outside the I/O EventLoop:
try {
    channel.eventLoop().execute(() -> {
        Session current = channel.attr(SESSION_KEY).get();

        // Do not update a stale session after the connection closed.
        if (channel.isActive() && current == expected && current != null) {
            current.recordResult();
            channel.writeAndFlush("DONE\n");
        }
    });
} catch (RejectedExecutionException shuttingDown) {
    // EventLoop rejected task: clean up off-loop results.
}
~~~

`Session` and `SESSION_KEY` are application components. Import `RejectedExecutionException` from `java.util.concurrent`. This snippet demonstrates **routing mutations back to the proper owner**; it does not imply every arbitrary cross-thread call is safe for every field.

If the handler itself is registered with a dedicated executor, consider using `ctx.executor().execute(...)` to continue manipulating state owned by **that handler's executor**. Do not pick randomly between `ctx.executor()` and `channel.eventLoop()`; consistency of the owning thread provides the actual safety guarantee.

### 6.2. Do Not Use synchronized to Mask Blocking I/O

Wrapping `channelRead` of a shared handler in `synchronized` may prevent certain races, yet forces other EventLoops to wait on the lock. If the handler also performs blocking JDBC/HTTP calls inside, other Channels stall en masse.

Prefer:

- Per-Channel state → brief operations on the owner EventLoop;
- Aggregate counters → `LongAdder` or `AtomicInteger`;
- Shared registries → concurrent collections and atomic operations;
- Blocking work → bounded-queue executors with timeouts and rejection policies;
- Post-processing session updates → dispatch back to the owner executor and verify session validity.

Do not spawn a new thread per request or per Channel if your goal is a high-connection server with bounded overhead.

## 7. Shared State: Choosing the Right Primitive for the Operation

| Need | Common choice | Limitations to remember |
|---|---|---|
| Total requests/bytes updated by many threads | `LongAdder` | `sum()` is a statistical snapshot, not a linearizable synchronization point |
| Exact active connection count for single-variable updates | `AtomicInteger` | Separate read-compare-increment steps still race |
| `deviceId → Channel` registry | `ConcurrentHashMap` | Stored `Channel`/`Session` values are not automatically thread-safe |
| Immutable shared configuration | `final` + immutable objects | Must not hold mutable objects mutated behind the scenes |
| Fixed quota under contention | CAS/atomic update or semaphore | Must release exactly once; handle timeouts/failed registration |
| Shared metadata cache | Concurrent cache with expiry/size policy | Must not become an unbounded cache |
| Multiple fields requiring consistent updates | Owner executor or suitable atomic operations | Merely adding `volatile` does not enforce multi-field invariants |

### 7.1. Example of a Correct Shared Counter

~~~java
final class GlobalStats {
    final LongAdder totalMessages = new LongAdder();
    final AtomicInteger activeConnections = new AtomicInteger();
}

GlobalStats stats = new GlobalStats();

// Each active Channel (counted exactly once):
stats.activeConnections.incrementAndGet();

// Each processed message:
stats.totalMessages.increment();

// Each counted Channel becoming inactive:
stats.activeConnections.decrementAndGet();
~~~

Both counters are **service-wide state**; multiple EventLoops can update them safely. Still, you must track **which Channels were counted**, otherwise firing teardown across multiple branches could drive the active counter negative.

### 7.2. Shared Registry and Reconnects: Avoid Deleting the New Session

Suppose only one active TCP connection is allowed per `deviceId`:

~~~java
ConcurrentMap<String, Channel> online = new ConcurrentHashMap<>();

// After deviceId has been authenticated:
Channel newChannel = ctx.channel();
Channel oldChannel = online.put(deviceId, newChannel);

if (oldChannel != null && oldChannel != newChannel) {
    oldChannel.close(); // Policy: close the old connection.
}

// When this Channel closes:
online.remove(deviceId, ctx.channel());
~~~

`remove(deviceId, channel)` removes the entry only if the key **still maps to this exact Channel**. If a device reconnects on a new Channel before the old Channel receives `channelInactive`, an unconditional `online.remove(deviceId)` from the old Channel could accidentally remove the **new connection's** entry.

The example illustrates a registry policy, not a complete login protocol. You must verify `deviceId` authentication, handle races between concurrent logins/closes, and define ordering when two attempts arrive together. If business rules allow multiple concurrent sessions per user, the data structure must differ.

### 7.3. A Shared Map Does Not Make Compound Operations Atomic

~~~java
if (!online.containsKey(deviceId)) {
    online.put(deviceId, channel);
}
~~~

Two threads can both observe absence and both call `put`. For "insert only if absent" conditions, use `putIfAbsent` or `compute` appropriately and handle the returned result. For quota rules spanning multiple variables, you may need a state machine or owner executor; a lone `ConcurrentHashMap` may not suffice.

## 8. Complete Example: Shared Handler, Per-Channel Session, and Shared Metrics

This example uses Netty 4.1.x, Java 11+, and TCP NIO. The server:

- Creates **one `@Sharable` handler instance** for all connections;
- Stores a dedicated `Session` inside `Channel.attr(...)`;
- Counts per-session requests on the owner EventLoop;
- Updates shared metrics using `AtomicInteger` and `LongAdder`;
- Performs idempotent session cleanup on `channelInactive`;
- Uses fresh `LineBasedFrameDecoder` and String codecs **per Channel**;
- Avoids blocking work inside callbacks;
- Echoes text along with the request count of **that specific connection**.

Save as `SharedStateEchoServer.java`:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandler;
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
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class SharedStateEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    private static final class Session {
        final long createdAtNanos = System.nanoTime();

        // Only the handler on the owner EventLoop may mutate this field.
        long requests;

        void recordRequest() {
            requests++;
        }

        void cleanup() {
            // Cancel timers / release owned state if any.
            // Never perform synchronous database calls here.
        }
    }

    private static final class Stats {
        final AtomicInteger active = new AtomicInteger();
        final LongAdder opened = new LongAdder();
        final LongAdder closed = new LongAdder();
        final LongAdder messages = new LongAdder();
    }

    @ChannelHandler.Sharable
    private static final class SharedSessionHandler
            extends SimpleChannelInboundHandler<String> {

        private static final AttributeKey<Session> SESSION_KEY =
            AttributeKey.valueOf("demo.shared-state.session");

        // Holds only shared metrics with concurrent primitives.
        private final Stats stats;

        SharedSessionHandler(Stats stats) {
            this.stats = stats;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // In this demo, each Channel adds this handler once,
            // and callbacks run sequentially on the worker EventLoop.
            Session old = ctx.channel()
                .attr(SESSION_KEY).get();

            if (old == null) {
                ctx.channel().attr(SESSION_KEY).set(new Session());
                stats.active.incrementAndGet();
                stats.opened.increment();
            }

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            Session session = ctx.channel()
                .attr(SESSION_KEY).get();

            if (session == null) {
                // Without a valid session, do not process business logic.
                ctx.close();
                return;
            }

            // This field is updated only on the owner EventLoop.
            session.recordRequest();
            stats.messages.increment();

            String reply = "echo #" + session.requests + ": "
                + request + "\n";

            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            try {
                // Only the path that retrieves the Session performs cleanup/decrement.
                Session removed = ctx.channel()
                    .attr(SESSION_KEY).getAndSet(null);

                if (removed != null) {
                    removed.cleanup();
                    stats.active.decrementAndGet();
                    stats.closed.increment();
                }
            } finally {
                ctx.fireChannelInactive();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: bounded logs/metrics, never log tokens.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Stats stats = new Stats();
        SharedSessionHandler shared =
            new SharedSessionHandler(stats); // Single shared instance.

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("shared", shared);
                    }
                });

            Channel listening = server.bind("127.0.0.1", PORT)
                .sync().channel();

            // Print only from main thread, never block worker EventLoops.
            System.out.println("Listening: " + listening.localAddress());

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            System.out.println(
                "opened=" + stats.opened.sum()
                + ", active=" + stats.active.get()
                + ", closed=" + stats.closed.sum()
                + ", messages=" + stats.messages.sum()
            );
        }
    }
}
~~~

### 8.1. Reading the Example by Scope

**Per-Channel scope:**

~~~java
Session session = ctx.channel().attr(SESSION_KEY).get();
session.recordRequest();
~~~

Channel A has `Session A` and Channel B has `Session B`, even though both Channels share one `SharedSessionHandler` instance. Because `Session` is updated only within callbacks of this handler on the owner EventLoop, the `requests` field can be a plain `long` in this design.

**Server-wide scope:**

~~~java
stats.messages.increment();
stats.active.incrementAndGet();
stats.opened.increment();
~~~

The counters reside in a single `Stats` shared across all Channels; `AtomicInteger` and `LongAdder` handle concurrent updates across multiple EventLoops. Do not place each client's `requests` count inside `Stats` merely for sharing convenience.

**Lifecycle scope:**

~~~java
Session removed = ctx.channel()
    .attr(SESSION_KEY).getAndSet(null);

if (removed != null) {
    removed.cleanup();
    stats.active.decrementAndGet();
    stats.closed.increment();
}
~~~

Clearing the attribute before cleanup avoids retaining a `Session` through an old Channel. In the example, `active` is incremented only when a session is actually created; the close path decrements only if a session existed. If initialization fails **before `channelActive`**, `active` is not erroneously decremented.

### 8.2. Testing with Two Clients

Two clients open independent TCP connections to `127.0.0.1:9000`:

~~~text
Client A sends:
hello\n
again\n

Client A receives:
echo #1: hello\n
echo #2: again\n

Client B sends:
world\n

Client B receives:
echo #1: world\n
~~~

This is **expected output derived from the code logic**, not a recorded execution log. Each Channel maintains its own request count; total `stats.messages` increments for all three messages. Replacing `Session.requests` with a `long requests` field inside the shared handler would mix the results.

### 8.3. Limitations of the Demo

This example does not implement:

- TLS/`SslHandler` and client authentication;
- Idle timeouts, connection quotas, backpressure, and business queues;
- Tracking/closing all accepted children during graceful draining;
- Metrics exporters or structured logging;
- Policies for handler errors or exceptions thrown during session cleanup.

`listening.closeFuture().sync()` on the main thread is not a blocking call inside an I/O EventLoop. During production shutdown, stop accepting new connections, drain/close accepted children, shut down worker/business executors, and release buffers/timers. This demo illustrates state ownership, not a complete production gateway.

## 9. Lifecycle Management and Cleanup

Per-Channel state lives alongside the connection, whereas not **every request** lives for the exact lifetime of the Channel. When a Channel closes, resources attached to the session must be actively cleaned up:

| Resource | Appropriate cleanup |
|---|---|
| `Channel.attr(SESSION_KEY)` | `getAndSet(null)` and single-shot cleanup |
| Timer/heartbeat | Cancel scheduled task; avoid callbacks touching a closed Channel |
| Pending application requests | Cancel or mark late results invalid |
| Application-held queue of `ByteBuf`s | Release/cancel strictly per ownership |
| `deviceId → Channel` registry | `remove(deviceId, channel)` to avoid deleting a new session |
| Active connections gauge | Decrement only if the Channel was counted on activation |
| TLS/auth state | Never reuse security sessions from an old connection |
| Running executor tasks | Do not block EventLoop waiting; apply cancellation/timeout policy |

### 9.1. Cleanup Must Be Idempotent

A connection can encounter multiple closing causes concurrently: timeout, write failure, peer disconnect, and server shutdown. Never decrement counters in all of `exceptionCaught`, timeout, and `channelInactive` independently.

A unified approach:

~~~java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    ctx.close(); // Do not decrement active here.
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    try {
        Session session = ctx.channel()
            .attr(SESSION_KEY).getAndSet(null);

        if (session != null) {
            cleanupOwnedResources(session);
        }
    } finally {
        ctx.fireChannelInactive();
    }
}
~~~

`cleanupOwnedResources` is application-defined and should be brief, fault-tolerant, and non-blocking on I/O. `channelInactive` is the right cleanup path when a connection **became active and then went inactive**; failures occurring prior to activation must still be handled along bootstrap/connect futures or resource-creation callbacks.

### 9.2. Session Closed While an Async Task Is Still Running

~~~text
T0: Channel A active, Session A created
T1: channelRead → submits heavy work to worker pool
T2: Channel A inactive, Session A removed from attribute
T3: Worker pool finishes, tries to write to Channel A or mutate Session A
~~~

When offloading, copy inputs or retain valid references, and verify **session identity** before applying results:

~~~java
Channel channel = ctx.channel();
Session expected = channel.attr(SESSION_KEY).get();
String safeInput = request; // Decoded, immutable String.

try {
    workerPool.execute(() -> {
        Result result = runBlockingTask(safeInput);

        channel.eventLoop().execute(() -> {
            Session current = channel.attr(SESSION_KEY).get();

            if (!channel.isActive()
                    || current == null
                    || current != expected) {
                return; // Discard result of a closed/replaced session.
            }

            current.recordResult();
            channel.writeAndFlush(encode(result));
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Queue full: reject/shed load according to protocol.
}
~~~

`workerPool`, `Result`, `runBlockingTask`, and `encode` are application placeholders; real code must add exception handling, timeouts, cancellation, rejected tasks during event loop shutdown, and response ordering. If offloaded work uses a `ByteBuf`, do not retain direct use of the input past `SimpleChannelInboundHandler<ByteBuf>`'s callback without `retain()` or copying.

## 10. ByteBuf and Codecs: Separating State from Reference-Counted Resources

`ByteBuf` typically uses reference counting. Incoming data can also be part of pending state. Distinguish:

- **Session metadata:** identity/request counts, timestamps, auth; typically plain Java objects.
- **Parser state:** buffers/indices accumulating a frame; typically owned by **per-Channel decoders**.
- **Inbound `ByteBuf` message:** payload passed through the pipeline with a release contract.
- **Outbound `ByteBuf`:** message handed over to Netty on write; do not release immediately after `writeAndFlush`.

Example with `SimpleChannelInboundHandler<ByteBuf>`:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    // If payload is needed beyond the callback, create an independent copy
    // or retain with an explicit ownership contract.
    byte[] payload = ByteBufUtil.getBytes(msg);
    submitWork(payload);

    // Do not manually release msg:
    // SimpleChannelInboundHandler auto-releases by default.
}
~~~

`submitWork` is an application method. With `ChannelInboundHandlerAdapter.channelRead(...)`, if the handler **consumes** the message it must release appropriately, or if forwarding it calls `ctx.fireChannelRead(msg)` to transfer ownership along the pipeline.

### 10.1. Why Not Share Decoder State Across Channels?

Suppose a length-prefixed protocol decoder holds 2 header bytes from client A while waiting for the remaining 2 bytes. Using the same mutable buffer for clients A and B could concatenate A's header with B's payload. Therefore, decoders with cumulation/state such as `ByteToMessageDecoder` require per-Channel instances; never annotate them `@Sharable` carelessly.

Even with native transports other than NIO, the rules for state/`ByteBuf` ownership and reference counting remain the same.

## 11. Shared Registries, Quotas, and Backpressure

Shared state often includes quotas or congestion signals, not just counters.

### 11.1. Connection Limits

If using `AtomicInteger active` to cap total connections:

~~~java
// Example atomic reservation capping MAX_CONNECTIONS.
// Alternatively use a Semaphore or an appropriate CAS loop.
while (true) {
    int current = active.get();

    if (current >= MAX_CONNECTIONS) {
        ctx.close();
        return;
    }

    if (active.compareAndSet(current, current + 1)) {
        break; // Reserved a quota slot.
    }
}
~~~

On close or initialization failure, you must **release the slot exactly once**. Do not write:

~~~java
if (active.get() < MAX_CONNECTIONS) {
    active.incrementAndGet();
}
~~~

to enforce a quota, because two EventLoops can both observe a count below the limit and both increment past it.

In real systems, distinguish a **reserved slot** from an **active/authenticated Channel**, managing pending registration and unauthenticated clients as well. Very short-lived connections or mid-handshake errors must never leak slots.

### 11.2. Backpressure: Per-Channel vs. System-Wide

`Channel.isWritable()` and `channelWritabilityChanged(...)` reflect outbound status via watermarks. This is **per-Channel state**, not a global "whole server can send" flag.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Update producer policy for this Channel.
    updateProducerForChannel(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerForChannel` is an application method. Beyond per-channel signals, the overall system needs limits on queues, memory, CPU, connections, and database load. One slow-reading client should never cause unbounded application queue growth or stall other Channels.

### 11.3. Shared Caches Need Expiration and Access Control

If using a shared cache to reduce device metadata lookups, do not place mutable tokens/session secrets in a map where clients might look up the wrong key. Caches should enforce size limits, TTLs, clear access boundaries, and avoid storing state valid only for a single TCP/TLS connection unless explicitly modeled.

## 12. Testing with EmbeddedChannel

`EmbeddedChannel` tests handlers and state without real sockets. A key goal here is proving that **a shared handler does not mix state across Channels**, while shared counters receive every update.

JUnit 5 example:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.LongAdder;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class SharedHandlerStateTest {
    @ChannelHandler.Sharable
    static final class CountingHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        static final AttributeKey<Integer> PER_CHANNEL =
            AttributeKey.valueOf("test.shared-handler.per-channel-count");

        final LongAdder total = new LongAdder();

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.channel().attr(PER_CHANNEL).set(0);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            Integer previous = ctx.channel().attr(PER_CHANNEL).get();
            ctx.channel().attr(PER_CHANNEL).set(previous + 1);
            total.increment();

            // Input ByteBuf auto-releases when channelRead0 returns.
        }
    }

    @Test
    void oneSharedHandlerKeepsIndependentChannelState() {
        CountingHandler shared = new CountingHandler();

        EmbeddedChannel first = new EmbeddedChannel(shared);
        EmbeddedChannel second = new EmbeddedChannel(shared);

        try {
            first.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {1})
            );
            first.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {2})
            );
            second.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {3})
            );

            assertEquals(
                2,
                first.attr(CountingHandler.PER_CHANNEL).get()
            );
            assertEquals(
                1,
                second.attr(CountingHandler.PER_CHANNEL).get()
            );
            assertEquals(3, shared.total.sum());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
~~~

In this test:

- `CountingHandler shared` is a **single instance**, allowed in two pipelines thanks to `@Sharable`.
- `PER_CHANNEL` is a shared key whose value is stored independently on each `EmbeddedChannel`.
- `LongAdder total` is shared state, so the total updates across all three messages.
- Input is `ByteBuf`, and `SimpleChannelInboundHandler<ByteBuf>` auto-releases by default; do not add `msg.release()` inside `channelRead0`.
- The test uses `EmbeddedChannel` to check logic; it does **not** claim to test real multi-threaded concurrency across I/O threads.

### 12.1. Concurrency and Lifecycle Tests to Add

A thorough test suite should also include:

1. **Two Channels sharing a handler:** verify per-channel state never mixes.
2. **Multiple EventLoops:** integration test with many concurrent TCP clients checking shared counters and races.
3. **Closing one Channel:** removes that Channel's state without affecting other Channels.
4. **Task completing after disconnect:** discards late results without writing to a closed Channel.
5. **Quota rejection:** never exceeds connection limits and never leaks slots on bind/registration/auth failure.
6. **Codecs/ByteBuf:** fragmented frames, decode errors, reference counts, and leak checks on exception paths.
7. **TLS:** do not treat TCP active as authenticated; state advances only after successful handshake and authentication.

`EmbeddedChannel` fits handler logic tests. To prove thread affinity, registration, accept, TCP half-close, or end-to-end TLS, add integration tests over real sockets.

## 13. State Model Selection Matrix

| Scenario | Good starting approach | Reason |
|---|---|---|
| TCP protocol with complex parser/session | New handler per Channel | Clear state, lifecycle tightly bound to connection |
| Stateless handler processing common messages | `@Sharable` handler | Fewer redundant instances, centralized configuration |
| Multiple handlers sharing one session | `Channel.attr(AttributeKey<Session>)` | Shares state **within one Channel**, isolated across Channels |
| Server-wide total request count | `LongAdder` | Updated concurrently by multiple EventLoops |
| Active connection count | `AtomicInteger` + lifecycle marker | Concurrent increments/decrements without double cleanup |
| Online device registry | `ConcurrentHashMap` + conditional remove | Cross-Channel lookup while preventing reconnect races |
| Single online session per device | Atomic map operations + policy | Consistent semantics under concurrent logins |
| Blocking DB query task | Bounded worker pool, return results to owner | Avoids blocking EventLoop; bounds queues |
| Byte-accumulating parser | Dedicated decoder instance per Channel | Prevents mixing partial frames across clients |
| Buffer outliving callback | `retain/release` or copy | Preserves ownership and prevents leaks |

## 14. Mistakes to Avoid

| Mistake | Consequence | Required change |
|---|---|---|
| Shared handler holding `String currentUserId` | Identity mix-up across clients, races | Move user ID into per-Channel `Session` |
| Adding `@Sharable` to force handler reuse | Does not fix non-thread-safe state logic | Redesign state/ownership before annotating |
| Sharing one `ByteToMessageDecoder` across Channels | Mixed parsing state, broken framing | Create new decoder per Channel in `ChannelInitializer` |
| Assuming `Session` in `AttributeKey` makes all fields thread-safe | Data races when worker pools mutate concurrently | Enforce owner executor or proper synchronization |
| Unprotected shared `HashMap` | Concurrent modification/lost updates | Use `ConcurrentHashMap` and atomic operations |
| `check-then-increment` on quotas | Exceeds limits under concurrent load | CAS loop/semaphore with single-shot release |
| Calling `active.decrementAndGet()` in every error branch | Negative counters/double cleanup | Lifecycle marker, idempotent cleanup |
| Calling `remove(deviceId)` when old Channel closes | Deletes new session entry | Use `remove(deviceId, oldChannel)` |
| `synchronized` around JDBC in a shared handler | Cross-EventLoop lock contention, high p99 | Offload to bounded queue |
| Worker callback writing to stale Session | Races, use-after-close, business errors | Verify session identity on owner executor |
| Holding `ByteBuf` past callback without retain | `IllegalReferenceCountException` or leaks | Copy/retain/release per contract |
| Sharing one TLS handler across Channels | Broken handshake state | Create separate `SslHandler` per Channel |
| Using `volatile` for multi-field invariants | Cannot enforce cross-field atomicity | State machine/owner executor/atomic compound updates |

## 15. Practice Exercises

### Exercise 1 — Classify State

A TCP gateway maintains: authenticated `deviceId`, per-connection heartbeat count, total request count, online registry, sensor config cache, request timeout, and length-prefix decoder. Classify each item as per-Channel, per-request, or shared; choose where to store it and how to clean it up.

### Exercise 2 — Fix @Sharable Bug

Given:

~~~java
@ChannelHandler.Sharable
final class BrokenHandler extends SimpleChannelInboundHandler<String> {
    String currentDevice;
    long requests;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        currentDevice = msg;
        requests++;
    }
}
~~~

Propose two fixes:

1. **Unshared handler:** create fresh per Channel, keep state in instance fields;
2. **Keep handler shared:** move `currentDevice` and per-Channel `requests` to `Channel.attr(...)`, keeping only shared metrics in `LongAdder` if actually needed.

Explain why `volatile` does not solve sharing a single field across multiple devices.

### Exercise 3 — Reconnect Race

An old client of device X has not yet processed `channelInactive` when a new client logs in and overwrites the registry. Analyze the bug in `online.remove("X")` and fix it with `online.remove("X", oldChannel)`. State additional requirements around authentication and single- vs. multi-connection policy per device.

### Exercise 4 — Safe Offload

A handler receives a `ByteBuf` and dispatches a database query to a worker pool. The client closes the connection before the DB responds. Write pseudocode ensuring:

- Payload is properly copied or retained;
- DB queue is bounded with timeouts;
- Results return to the owner executor;
- Session identity is verified before updating;
- All references are released and pending requests cleaned up.

### Exercise 5 — Multi-Channel Testing

Extend `SharedHandlerStateTest` to add 10 `EmbeddedChannel` instances, each receiving a different number of messages. Verify the shared total equals the sum of per-channel counters; when one Channel closes, the data of other Channels remains unchanged.

### Exercise 6 — Server-Wide Quota

Design a cap of 1,000 active connections that withstands concurrent updates from multiple boss/worker EventLoops. Compare a CAS-based counter with a semaphore; show how reserved slots are marked and guaranteed to be released exactly once on connect rejection, auth timeout, Channel inactive, or shutdown.

## 16. Design Checklist and Summary

- [ ] Identified which fields belong to per-Channel, per-request, and shared state.
- [ ] Handlers with mutable per-Channel fields are instantiated fresh per Channel, unless state is explicitly moved elsewhere.
- [ ] `@Sharable` is applied only to handlers genuinely safe to share across pipelines.
- [ ] Stateful decoders/parsers/`SslHandler` are never shared across connections.
- [ ] `Channel.attr(AttributeKey)` is used when sharing a handler with per-Channel sessions or sharing state across handlers within one Channel.
- [ ] Understood that atomic attribute references do not automatically make `Session` fields thread-safe.
- [ ] Identified the owning EventLoop/executor for every mutable piece of state.
- [ ] Shared counters/maps/quotas use proper concurrent primitives; no non-atomic check-then-act.
- [ ] Cleanup of state, timers, queues, registries, and connection slots is idempotent.
- [ ] Late async results are discarded if the Channel/session is inactive or replaced.
- [ ] `ByteBuf` ownership and `retain()`/`release()` are managed on both success and failure paths.
- [ ] Multi-Channel behavior tested with `EmbeddedChannel`, and races/lifecycle tested with integration tests.
- [ ] No blocking I/O on `EventLoop`; bounded queues, timeouts, and backpressure are in place.

**Conclusion:** In Netty, **each Channel has its own state** even when multiple Channels share an `EventLoop` or even a `@Sharable` handler. Place session state in dedicated handler instances or `Channel.attr(...)`, place application-wide state in suitable concurrent structures, and explicitly define owning threads and cleanup lifecycles. `@Sharable` is valid only when the design is already safe; it does not protect state for you. Following these rules prevents client data mix-ups, race conditions, `ByteBuf` leaks, and `EventLoop` stalls as the system scales.
