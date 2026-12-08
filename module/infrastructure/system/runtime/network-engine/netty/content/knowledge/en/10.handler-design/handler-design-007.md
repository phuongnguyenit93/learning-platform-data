# Avoiding Storing Connection Data in Static Fields

## 1. When Two Clients Accidentally Share One Login Session

Suppose a Netty TCP server serves two clients: Alice and Bob. After Alice logs in, the handler saves her account name in a `static` field so other methods can read it:

```java
public final class LoginHandler extends SimpleChannelInboundHandler<String> {
    private static String currentUser; // WRONG: shared across all connections.

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        if (msg.startsWith("LOGIN ")) {
            currentUser = msg.substring(6);
            ctx.writeAndFlush("LOGIN OK\n");
        } else if ("WHOAMI".equals(msg)) {
            ctx.writeAndFlush("USER " + currentUser + "\n");
        }
    }
}
```

When Alice sends `LOGIN alice`, `currentUser` becomes `"alice"`. Bob then sends `LOGIN bob`, overwriting the exact same variable with `"bob"`. When Alice sends `WHOAMI`, she receives `USER bob` despite being on **a separate TCP connection**. If authorization decisions rely on this variable, the bug becomes a **session isolation vulnerability and cross-user data leak**.

The root cause is neither TCP, codecs, nor Netty running multiple threads. Even on a single event loop thread, callbacks for both channels access **the same class-level `static` field**, overwriting each other's values.

In module `RUNTIME_NETWORK_ENGINE_NETTY`, this principle underpins asynchronous client/server design, managing `EventLoop`, `Channel`, and handler pipelines safely alongside TCP/UDP, TLS, `ByteBuf`, backpressure, and `EmbeddedChannel` testing. This lesson focuses on **where state lives, state lifetimes, and cleanup responsibilities**, not merely adding synchronization locks.

**Core rule:** data belonging to a specific connection or session must be **owned by that connection/session**. `static` fields are appropriate only for intentionally shared configuration or application-level services, never for a single client's `userId`, token, buffer, counter, or decoder state.

## 2. Distinguishing State Lifetimes and Scopes

In a Netty application, data belongs to one of several scopes:

| Scope | Examples | Appropriate storage |
| --- | --- | --- |
| **Application-wide** | Immutable config, aggregate metrics, shared service registry | Application-managed objects; `static final` only when genuinely appropriate |
| **EventLoop-wide** | Executor scheduling structures, loop task queues | Event loop infrastructure or clearly owned objects |
| **Channel / connection** | Authenticated user, session ID, pending request count, handshake state | Per-channel handler instance, `Channel.attr(...)`, or Channel-attached session object |
| **Message / request** | Request ID, payload, RPC deadline, processing result | Message object or pending-request entry with cleanup |
| **Handler callback** | Temporary parsing variable for a complete frame | Local variable inside callback; do not retain longer than needed |

For example, total bytes processed by the **entire server** can be a shared metric. Total bytes for **client A**, however, must belong to A. A constant like `MAX_FRAME_LENGTH=8192` may be `static final`; A's `lastPartialFrame` can never be shared with B.

### Why Does static Break Isolation?

In Java:

- An **instance** field belongs to an **object**; two `new Handler()` calls create two separate sets of instance fields.
- A **static** field belongs to the **class per class loader**; all instances of that handler class share that static field.
- `static final` prevents reassigning the **reference** after initialization, yet does not make the referenced object immutable. A `static final HashMap` still permits mutating map entries.
- `volatile`, `synchronized`, or `AtomicReference` address certain **concurrency** issues, yet **create zero per-connection data isolation**.

```java
// WRONG: synchronization does not turn shared state into per-client state.
private static final AtomicReference<String> ACTIVE_USER =
    new AtomicReference<>();

// Alice and Bob still call set(...) on the exact same AtomicReference.
```

This is the distinction between **thread safety** (concurrent access without data races) and **session isolation** (connection A never reads/writes B's state). A system can be thread-safe while completely violating session isolation.

## 3. One EventLoop Manages Many Channels

In Netty, a single `EventLoop` typically executes I/O for multiple channels. Each channel has its own pipeline; handlers inside a pipeline register under their respective `ChannelHandlerContext` instances.

```mermaid
flowchart TB
    EL["Worker EventLoop"]
    A["Channel A<br/>Alice"]
    B["Channel B<br/>Bob"]
    C["Channel C<br/>Guest"]
    PA["Pipeline A → Session A"]
    PB["Pipeline B → Session B"]
    PC["Pipeline C → Session C"]
    G["static currentUser<br/>one shared variable"]
    EL --> A
    EL --> B
    EL --> C
    A --> PA
    B --> PB
    C --> PC
    PA -.-> G
    PB -.-> G
    PC -.-> G
```

With a static field, all connections touch the same variable. Even when callbacks for A, B, and C **run sequentially on one event loop**, `LOGIN bob` still alters what A reads next. With multiple worker event loops running in parallel, the system suffers from both broken session isolation and potential data races.

**Never use `ThreadLocal` as per-connection state.** One event loop thread alternates across many channels; `ThreadLocal` stores **per thread**, not per channel. Moreover, callbacks can be offloaded to another executor, disconnecting `ThreadLocal` values from the originating session.

## 4. Approach 1: Create Stateful Handlers Per Channel

If state is used inside **only one handler**, the simplest solution is instance fields combined with `new`ing the handler for each connection inside `ChannelInitializer.initChannel`.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class PerChannelCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private long messagesSeen; // Non-static: each handler owns its counter.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        messagesSeen++;
        ctx.writeAndFlush("COUNT " + messagesSeen + "\n");
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Clean up timers, pending requests, or resources owned by this handler.
        ctx.fireChannelInactive();
    }
}
```

Assembling the pipeline:

```java
serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new PerChannelCounterHandler() // One instance PER client.
        );
    }
});
```

Here each accepted connection creates a new `SocketChannel`, and `ChannelInitializer` creates a fresh `PerChannelCounterHandler`. Thus:

```text
Channel A ── PerChannelCounterHandler@A ── messagesSeen = 3
Channel B ── PerChannelCounterHandler@B ── messagesSeen = 1
Channel C ── PerChannelCounterHandler@C ── messagesSeen = 0
```

**Warning:** never instantiate one `new PerChannelCounterHandler()` outside the initializer and pass **the same instance** to every child pipeline. Because `SimpleChannelInboundHandler` is not designed for arbitrary sharing, Netty may reject adding it to multiple pipelines; even if a custom handler allowed sharing, state would still collide.

### When Is a Per-Handler Instance Enough?

Use this approach when only one handler needs the state: counters, custom parser state, small sessions, private timers, or bytes seen by that handler. When multiple handlers in the pipeline need connection state such as `userId` and auth roles, attach a session object to the channel.

## 5. Approach 2: Channel.attr and AttributeKey

`Channel.attr(AttributeKey<T>)` attaches a value directly to **a specific Channel**. One `AttributeKey` performs the lookup, while **values** live separately on each channel.

This is the most common source of confusion in this topic:

```java
public static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf("myapp.session");

// Completely VALID: the static final key is only an identifier.
channelA.attr(SESSION_KEY).set(new Session("alice"));
channelB.attr(SESSION_KEY).set(new Session("bob"));

// Both channels share the AttributeKey, yet store DIFFERENT values.
Session alice = channelA.attr(SESSION_KEY).get();
Session bob   = channelB.attr(SESSION_KEY).get();
```

**`static final AttributeKey` is not a static field holding session data.** It acts like a shared "property name". The actual state lives inside each channel's private attribute map.

To avoid key name collisions, use clear namespaced names or class-scoped overloads:

```java
private static final AttributeKey<Session> SESSION_KEY =
    AttributeKey.valueOf(SessionHandler.class, "session");
```

Note: define **one consistent key identifier** so handlers access the same attribute. Never recreate `AttributeKey.newInstance(...)` on every callback, and never mirror the session in a `static Session` field alongside the key.

### What Should a Session Object Hold?

```java
public final class Session {
    private String userId;
    private long receivedMessages;

    public String userId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public long incrementMessages() {
        return ++receivedMessages;
    }
}
```

This example intentionally uses mutable state **only under the channel-owning executor**. Do not let arbitrary threads touch `Session` just because `Channel.attr(...)` can be read anywhere; fields inside `Session` are not automatically thread-safe.

## 6. Complete Example: Dedicated Session Per TCP Connection

Below is a Netty 4.x server implementing a line-delimited UTF-8 command protocol. Clients can send:

```text
LOGIN alice
WHOAMI
COUNT
```

Across two TCP connections, `LOGIN alice` on A **must not alter** `WHOAMI` on B.

### 6.1. Session and Properly Shared Key

```java
import io.netty.util.AttributeKey;

public final class SessionKeys {
    // Share the KEY, never share the Session value.
    public static final AttributeKey<ConnectionSession> SESSION =
        AttributeKey.valueOf(SessionKeys.class, "session");

    private SessionKeys() {}

    public static final class ConnectionSession {
        String username; // Mutate only on the handler's owning executor.
        long messageCount;
    }
}
```

### 6.2. Connection Handling Logic

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import static your.package.SessionKeys.SESSION;
import static your.package.SessionKeys.ConnectionSession;

public final class SessionHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Allocate per-CHANNEL state, never assign to a static Session.
        ctx.channel().attr(SESSION).set(new ConnectionSession());
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        ConnectionSession session = ctx.channel().attr(SESSION).get();
        if (session == null) {
            ctx.close(); // Unexpected lifecycle state.
            return;
        }

        session.messageCount++;

        if (line.startsWith("LOGIN ")) {
            String username = line.substring("LOGIN ".length()).trim();

            // Illustrative demo only, NOT real security authentication.
            if (username.isEmpty() || username.length() > 64) {
                ctx.writeAndFlush("ERR bad username\n");
                return;
            }
            session.username = username;
            ctx.writeAndFlush("OK LOGIN\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("WHOAMI".equals(line)) {
            String username = session.username != null
                ? session.username : "anonymous";
            ctx.writeAndFlush("USER " + username + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("COUNT".equals(line)) {
            ctx.writeAndFlush("COUNT " + session.messageCount + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        ctx.writeAndFlush("ERR unknown command\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // Drop reference to session when connection ends.
        ctx.channel().attr(SESSION).set(null);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        // Handler may be removed before channel closes.
        ctx.channel().attr(SESSION).set(null);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        ctx.close();
    }
}
```

**Integration note:** replace `your.package` with your actual package, or drop static imports and use `SessionKeys.SESSION`/`SessionKeys.ConnectionSession` in the same package. These two classes are illustrative Java snippets *within the lesson text*, not files to create in the workspace.

In production, `LOGIN <username>` must never pass as real authentication. Identities and session attributes must come from **verified authentication** over a secured transport (TLS where appropriate), with authorization checks and without logging secret tokens. This example only demonstrates storing state at the right scope.

### 6.3. ServerBootstrap with childHandler

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class SessionServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SessionHandler() // Per-channel instance.
                        );
                    }
                });

            Channel listener = server.bind(9000).sync().channel();
            System.out.println("Session server listening on port 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

This server snippet uses `NioEventLoopGroup`/`NioServerSocketChannel` for TCP over Java NIO. When switching to native epoll/kqueue, swap the event loop and server channel types together, **without changing the principle of isolating state per child channel**.

### 6.4. Two Independent Clients

Suppose clients A and B connect concurrently:

```text
Client A -> LOGIN alice
Server A <- OK LOGIN

Client B -> WHOAMI
Server B <- USER anonymous

Client B -> LOGIN bob
Server B <- OK LOGIN

Client A -> WHOAMI
Server A <- USER alice

Client B -> WHOAMI
Server B <- USER bob
```

The outcome does not depend on whether A and B run on different worker event loops or the same event loop. Because each `Channel.attr(SESSION)` is separate, operations on B never mutate A's session.

## 7. Two Ways to Store State: Handler Fields vs. Channel.attr

| Criterion | Per-channel handler instance field | Channel attribute |
| --- | --- | --- |
| Default scope | One handler instance | One channel |
| Requirement to stay per-channel | Create new handler in `initChannel` | Shared key, distinct value set per channel |
| Access by other handlers in same pipeline | Requires handler reference or lookup | Can share the same `AttributeKey` |
| State cleanup | In `channelInactive`/`handlerRemoved` or on handler GC | Clear attribute, release session resources |
| Risk | Reusing handler instance, misusing `@Sharable` | Exposing mutable object to multiple threads; forgetting to clear |
| Best suited for | Decoder/counter/state machine used by a single handler | Authenticated principal, correlation state, session shared across handlers |

**You do not need both approaches for every field.** Choose the simplest storage matching the owner and lifetime. You can keep state in one `ConnectionSession` attached to the channel and read it across handlers via the key, instead of duplicating the same fields in multiple handlers.

### Do Not Cache Attributes Globally

This is a bug:

```java
private static ConnectionSession lastSession;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    lastSession = ctx.channel().attr(SessionKeys.SESSION).get();
    // All connections still overwrite the single static lastSession field.
    ctx.fireChannelRead(msg);
}
```

Reading state properly from an attribute does not allow you to **copy its reference into a static field** and reuse it across requests. The scope of the new reference matters just as much as where the data originated.

## 8. @Sharable: Sharing a Handler Does Not Mean Sharing Client State

Netty permits certain `ChannelHandler`s to be shared across multiple pipelines when designed properly. Annotating `@ChannelHandler.Sharable` signals that a handler can be added to multiple pipelines. Yet it is a **design commitment** by the handler author, not a "thread-safety charm" enforced by the runtime.

### 8.1. A Stateless Handler Is Safe to Share

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable
public final class TraceTypeHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Never store userId, ByteBuf, or Channel in instance fields.
        System.out.println(msg.getClass().getSimpleName());
        ctx.fireChannelRead(msg);
    }
}
```

This handler only inspects the message type and forwards without keeping per-channel state. One instance can serve multiple channels **provided the rest of its behavior is safe under concurrency**.

### 8.2. Shared Handler with Aggregate Metrics

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
public final class GlobalMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder receivedMessages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        receivedMessages.increment(); // Total count across many connections.
        ctx.fireChannelRead(msg);
    }

    public long totalMessages() {
        return receivedMessages.sum(); // Statistical snapshot, not strictly instantaneous.
    }
}
```

This is an intentional **application-wide** state, not a single session's state. Using `LongAdder` works well for throughput metrics; never use this aggregate counter to decide a single user's permissions.

### 8.3. Handlers Must Not Be @Sharable When Holding Private State

```java
// WRONG if the same instance is added to multiple pipelines.
@ChannelHandler.Sharable
public final class BrokenUserHandler
        extends ChannelInboundHandlerAdapter {
    private String userId;         // Variable shared across connections.
    private ByteBuf partialFrame;  // Risk of mixed state + memory leak.
}
```

Remove `@Sharable` and create fresh instances in the initializer, or move per-channel data into `Channel.attr`. Specifically, decoders with accumulation state like `ByteToMessageDecoder` and `SslHandler` hold private session state; never share one instance across all channels.

**Verification rule:** for every field of a handler marked `@Sharable`, ask: "What scope does this data belong to? Is concurrent access from multiple event loops safe? Does it hold any reference to a specific channel or message?"

## 9. Never Store Channel, ChannelHandlerContext, or ByteBuf in Static Fields

Per-connection state is not limited to `userId`. The following references also cause severe bugs when stored in static fields:

```java
// Anti-patterns: NEVER declare fields like these.
private static Channel currentChannel;
private static ChannelHandlerContext lastContext;
private static ByteBuf lastPacket;
private static ScheduledFuture<?> heartbeatTask;
private static SslHandler sslHandler;
```

### 9.1. Why Is This Especially Dangerous for ByteBuf?

`ByteBuf` is normally managed via reference counting. Saving an inbound `ByteBuf` in a `static` field while another handler auto-releases it after the callback can trigger `IllegalReferenceCountException` on later access. Calling `retain()` without releasing on session close pins buffers (especially direct memory) indefinitely.

Wrong example:

```java
private static ByteBuf lastReceived;

@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    lastReceived = msg; // WRONG: shared reference, auto-released after callback.
}
```

### 9.2. If You Must Temporarily Retain a Buffer for One Channel

Prefer keeping **decoded data** or a small, bounded copy. If you genuinely need to retain a `ByteBuf`, place it in a per-channel handler field and release it across lifecycle callbacks:

```java
public final class LastPayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf lastPayload; // Instance belongs to one channel.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // copy() creates a handler-owned buffer decoupled from
        // auto-release of the inbound msg after callback.
        ByteBuf replacement = msg.copy();

        ByteBuf old = lastPayload;
        lastPayload = replacement;
        if (old != null) {
            old.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        releaseLast();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        releaseLast();
    }

    private void releaseLast() {
        if (lastPayload != null) {
            lastPayload.release();
            lastPayload = null;
        }
    }
}
```

This snippet illustrates ownership only; **retaining payloads arbitrarily is not recommended**. Production systems must cap `msg.readableBytes()`/frame sizes before copying, verify whether caching is justified, avoid retaining sensitive data, and enforce overload policies. If using `retain` instead of `copy`, watch for shared backing memory and release on every path.

**Never keep a `ByteBuf` across requests in a static field just to "save allocations."** Use allocators, pooling, and codecs properly rather than creating shared mutable messages.

## 10. Sharing Channel.attr Across Multiple Handlers

One benefit of attributes is allowing multiple handlers to access **the same channel's** session.

Example pipeline:

```text
SslHandler
   → FrameDecoder
   → AuthenticationHandler   [writes SESSION]
   → AuthorizationHandler    [reads SESSION]
   → BusinessHandler         [reads SESSION]
   → AuditHandler            [reads session metadata]
```

`AuthenticationHandler`, after successful authentication:

```java
ConnectionSession session = new ConnectionSession();
session.username = verifiedPrincipalName;
ctx.channel().attr(SessionKeys.SESSION).set(session);
ctx.fireChannelRead(authenticatedMessage);
```

`AuthorizationHandler`:

```java
ConnectionSession session =
    ctx.channel().attr(SessionKeys.SESSION).get();

if (session == null || session.username == null) {
    ReferenceCountUtil.release(msg);
    ctx.close();
    return;
}
ctx.fireChannelRead(msg);
```

Both snippets are **illustrative fragments**, not a full authentication flow: `verifiedPrincipalName` must come from real authentication; `authenticatedMessage`/`msg` must follow explicit ownership and type contracts.

Never attach the same `ConnectionSession` instance to both `channelA` and `channelB`. `Channel.attr` only provides separate storage slots; it **does not clone the object passed in**.

### A static final Key Is Valid — a static Value Is Wrong

| Declaration | Assessment | Why |
| --- | --- | --- |
| `static final AttributeKey<Session> KEY` | **Valid** | Shares identifier; values reside on each channel |
| `static final int MAX_FRAME_SIZE` | **Valid** | Immutable config, no client state |
| `static final Logger LOG` | **Valid** | Shared logging resource |
| `static Session currentSession` | **Wrong** | All clients share one session |
| `static ByteBuf currentBuffer` | **Wrong** | All clients share buffer memory/reference count |
| `static final Session SHARED_SESSION` | **Wrong if mutable/per-client** | `final` does not make `Session` immutable or per-channel |
| `static final ConcurrentHashMap<Id, Session> REGISTRY` | **Valid only with global purpose, owner, and cleanup** | Thread-safe map alone does not ensure quotas, identity, or lifecycle |

## 11. Global Registries When Cross-Connection Routing Is Truly Needed

A chat system or gateway may need to look up a channel by user ID to push notifications. That is a valid **application-wide** requirement. Instead of storing `static Channel lastChannel` or `static Session currentSession`, build a registry with explicit ownership, bounds, and deregistration rules.

For example, Netty offers `ChannelGroup` to manage a collection of channels for broadcasting:

```java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

// Example: application-level registry created once at startup.
ChannelGroup activeChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// When a child channel becomes active:
activeChannels.add(ctx.channel());

// When broadcasting, ChannelGroup writes to member channels;
// choose an appropriate message type and monitor write futures.
```

Normally, `DefaultChannelGroup` automatically removes closed channels from the group. When mapping `userId → channel` or `deviceId → multiple channels`, you must define:

- Can one user log in simultaneously on multiple devices?
- On reconnect with a new channel, how is the old mapping replaced?
- Who is authorized to register a mapping (after which auth step)?
- On `channelInactive`/error/timeout, which entry is removed and how do we prevent deleting a newer connection's mapping?
- Does the registry have size limits, TTLs, metrics, and shutdown cleanup?
- How are writes to a `Channel` on another event loop dispatched, and what happens when the channel is not writable?

**Stale mapping trap:** old A had ID `device-1`, then reconnected as new A. If old A's close callback naively calls `registry.remove("device-1")`, it can delete the new mapping. With a `ConcurrentMap<String, Channel>`, prefer `remove(deviceId, oldChannel)` so removal succeeds only if the entry still maps to the exact old channel.

Conceptual example:

```java
ConcurrentMap<String, Channel> channelsByDevice =
    new ConcurrentHashMap<>();

// After authenticating device on a Channel:
channelsByDevice.put(deviceId, ctx.channel());

// When this channel closes:
channelsByDevice.remove(deviceId, ctx.channel());
// Never deletes a mapping belonging to another connection for deviceId.
```

This is an **intentionally designed global registry**, not a dumping ground for mutable per-connection session state. In multi-instance/multi-process deployments, an in-JVM registry sees only local channels; cluster-wide routing requires distributed coordination.

## 12. EventLoop, Executors, and Concurrency Safety

### 12.1. When Are Plain Fields Safe?

In a standard Netty pipeline, callbacks for a handler on a channel execute sequentially on the context-managing executor. With per-channel handlers, code like:

```java
private long messagesSeen;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    messagesSeen++;
    ctx.fireChannelRead(msg);
}
```

is normally sound **when all state accesses happen on the handler's owning executor**. However, if an admin HTTP thread or business worker pool directly reads/writes `messagesSeen`, you need synchronization or executor dispatch.

### 12.2. Dispatching State Updates Back to the Right Executor

A safe pattern when off-thread work needs to mutate session state:

```java
// 'ctx' is the context owning SessionHandler.
// Callbacks finishing on another executor do not mutate Session directly.
externalFuture.whenComplete((userName, failure) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }

        ConnectionSession s =
            ctx.channel().attr(SessionKeys.SESSION).get();
        if (s == null) {
            return; // Channel already closed, state cleaned up.
        }

        if (failure != null) {
            ctx.close();
            return;
        }

        s.username = userName;
        ctx.writeAndFlush("PROFILE READY\n");
    });
});
```

This is an illustrative pattern; real code must also handle **executor shutdown/rejection**, timeouts, stale results from old sessions, and backpressure. If the handler is assigned to a custom `EventExecutorGroup`, use `ctx.executor()` to stay on the same owner; never assume every handler runs on `channel.eventLoop()`.

### 12.3. Never Use ThreadLocal as Session Context

```java
// WRONG: one event loop thread serves many channels.
private static final ThreadLocal<String> USER = new ThreadLocal<>();

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // USER.get() may hold a value from a previous connection's callback.
}
```

Even if you clear `ThreadLocal` in `finally`, this still fails to preserve session state across multiple callbacks because **subsequent callbacks may run in a different execution context** and clearing wipes the data. Use per-channel state and pass explicit business context.

## 13. State Lifecycle: active, inactive, and handlerRemoved

Creating state properly is not enough; it must be cleaned up on time. Per-session items can include temporary tokens, heartbeat timers, pending request lists, async results, subscriptions, and `ByteBuf`s.

```mermaid
stateDiagram-v2
    [*] --> Created: Channel created
    Created --> Active: channelActive
    Active --> Authenticated: valid authentication
    Active --> Closing: error / timeout / peer closed
    Authenticated --> Closing: logout / EOF / policy
    Closing --> Inactive: channelInactive
    Inactive --> Cleaned: cancel timers + fail pending + clear attr
    Cleaned --> [*]
```

The diagram shows **business states**; actual lifecycles can include `handlerRemoved`, `channelUnregistered`, or registration/init failures, so cleanup must be safe if invoked multiple times.

Skeleton example:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cleanup(ctx);
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cleanup(ctx);
}

private void cleanup(ChannelHandlerContext ctx) {
    ConnectionSession old =
        ctx.channel().attr(SessionKeys.SESSION).getAndSet(null);
    if (old != null) {
        // If Session holds ScheduledFuture: cancel(false).
        // If holding owned ByteBuf: release exact reference.
        // If holding pending Promises: fail with channel close cause.
        // If registered globally: conditional unregister.
    }
}
```

Using `getAndSet(null)` keeps cleanup idempotent: the first call retrieves and clears the session, and subsequent calls see `null` and do not double-release resources.

**Note:** nulling out the attribute drops only the channel's reference; if the session is still referenced by a registry, static queue, or scheduled task, it remains alive. Components that created external references and tasks are responsible for canceling and clearing them.

### Do Not Keep Sensitive Information Longer Than Necessary

If a session holds credentials, access tokens, request contents, or private data, define retention lifetimes and access boundaries. In logs and metrics, prefer masked or hashed technical IDs instead of printing tokens or secrets.

## 14. Slow Connections: State and Backpressure Are Intertwined

A connection can have hundreds of unfinished writes because a client reads slowly. If an application stores pending writes or request queues in static fields, one client's data can go to another client, or one slow client can stall everyone via an unpartitioned queue.

Instead:

- Pending outbound bytes are tracked by Netty **per channel**.
- Request correlation maps should be managed **per channel/session** or keyed distinctly by connection + request ID.
- Backpressure uses `channel.isWritable()` and `channelWritabilityChanged()` per channel.
- System-wide caps can exist at the application scope, without losing per-connection quotas.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    ConnectionSession session =
        ctx.channel().attr(SessionKeys.SESSION).get();

    if (session != null) {
        boolean canSend = ctx.channel().isWritable();
        // Throttle the producer corresponding to this channel.
        updateProducerForChannel(ctx.channel(), canSend);
    }

    ctx.fireChannelWritabilityChanged();
}
```

`updateProducerForChannel` is an application-defined method. **Do not pause a server-wide producer** simply because one client is slow, unless an explicit system policy dictates it.

Watermarks such as `WRITE_BUFFER_WATER_MARK` are advisory signals and do not prevent applications from generating data. A per-channel state object can track a client's specific quota/budget to prevent one connection from exhausting memory.

## 15. State in TCP, UDP, and TLS

### TCP

An accepted child `SocketChannel` represents one TCP connection and has its own pipeline. Login state, parsers, timeouts, and pending requests belong to that child channel. If the server listening channel uses `ServerBootstrap.handler(...)`, never store per-client state in handlers on the **server channel**.

### UDP

`NioDatagramChannel` receives datagrams from many remote peers on **a single channel**, so a channel attribute **does not automatically map 1:1 to each UDP peer session**. When a UDP protocol requires per-device state, key state by peer identity/session protocol with authentication, expiration, memory bounds, and IP/port change handling.

Example:

```text
One UDP Channel:
  Datagram A from 192.0.2.10:42000 -> PeerSession A
  Datagram B from 192.0.2.20:43000 -> PeerSession B

Do not store a static currentPeer.
Do not use a single Channel.attr(Session) if the channel serves many peers
and the protocol requires separate per-peer sessions.
```

UDP source addresses can change behind NAT or be spoofed in some environments. Never treat IP/port as authentication without proper cryptographic protection.

### TLS

Each TLS connection maintains its own handshake and cryptographic state; `SslHandler` must be configured individually per channel. Never store a single `SslHandler` instance or per-connection TLS session data in static fields. `SslContext` configurations can be created once and **shared application-wide** where appropriate; distinguish the configuration context from per-connection engines/sessions.

## 16. Testing with EmbeddedChannel: Proving Two Clients Stay Independent

`EmbeddedChannel` tests pipelines and handler lifecycles in memory without opening TCP sockets. This is ideal for catching static-state bugs because you can create **two channels in the same JVM** and interleave messages.

### 16.1. Testing Per-Instance Counter Handlers

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PerChannelCounterTest {

    private static final class Counter
            extends SimpleChannelInboundHandler<String> {
        private int count; // Instance field; each channel gets its own Handler.

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String msg) {
            count++;
            ctx.writeAndFlush("COUNT " + count);
        }
    }

    @Test
    void interleavedMessagesDoNotShareCounter() {
        EmbeddedChannel alice = new EmbeddedChannel(new Counter());
        EmbeddedChannel bob = new EmbeddedChannel(new Counter());
        try {
            alice.writeInbound("first");
            bob.writeInbound("first");
            alice.writeInbound("second");

            assertEquals("COUNT 1", alice.readOutbound());
            assertEquals("COUNT 2", alice.readOutbound());
            assertEquals("COUNT 1", bob.readOutbound());
        } finally {
            alice.finishAndReleaseAll();
            bob.finishAndReleaseAll();
        }
    }
}
```

If `count` were changed to `static int count`, within the same JVM and interleaved Alice/Bob messages, Bob's expected `COUNT 1` would fail. That simple test immediately exposes isolation bugs even without multi-threading.

### 16.2. Testing Channel.attr with Shared Key and Separate Values

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelAttributeIsolationTest {
    private static final AttributeKey<String> USER =
        AttributeKey.valueOf(
            ChannelAttributeIsolationTest.class, "user");

    @Test
    void sameStaticKeyStoresIndependentValues() {
        EmbeddedChannel first = new EmbeddedChannel();
        EmbeddedChannel second = new EmbeddedChannel();

        try {
            first.attr(USER).set("alice");
            second.attr(USER).set("bob");

            assertEquals("alice", first.attr(USER).get());
            assertEquals("bob", second.attr(USER).get());

            first.attr(USER).set(null);
            assertNull(first.attr(USER).get());
            assertEquals("bob", second.attr(USER).get());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
```

This test shows that a **static** `AttributeKey` is valid because actual state resides inside each `Channel`. That is why the true rule is not "ban all static fields", but **never store per-connection data in shared static fields**.

### 16.3. Recommended Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Two clients send different `LOGIN`s | Each client's `WHOAMI` stays isolated |
| Two channels share one static `AttributeKey` | Attribute values remain independent |
| Per-handler counters created in initializer | Each channel increments its own counter |
| Intentionally switch counter to static | Isolation test reproducibly fails |
| Channel A closes while B stays active | A's cleanup never clears B's session |
| A reconnects as a new channel | Old timers/registries never delete the new channel's state |
| `SimpleChannelInboundHandler` retains `ByteBuf` | Retain/copy/release balanced, zero leaks |
| Producer sends heavy traffic to slow client | Queues and quotas affect only that channel per policy |
| `@Sharable` handler runs from multiple event loops | Zero mutable per-channel state in shared fields |
| UDP multiple peers on one `DatagramChannel` | Peer state separated per protocol, not merged into one session |
| TLS two connections sharing `SslContext` | Each connection gets its own handler/engine/session |

**Limitations:** `EmbeddedChannel` tests pipelines, handlers, and reference counting; it does not verify real TCP packetization, TCP/UDP reachability, network TLS handshakes, or kernel behavior under load. Add socket integration tests for those layers.

## 17. A Handler Design Review Method

When reviewing a new Netty handler, check in order:

1. **Ownership:** which object owns this session, message, or timer? One channel, one request, or the whole application?
2. **Scope:** is this field static, instance, or local? If instance, is a fresh handler instantiated per channel?
3. **Sharability:** is `@Sharable` present? Are all mutable fields in a shared handler thread-safe and free of session data?
4. **Lifecycle:** when is data created; how is it cleared on `channelInactive`, `handlerRemoved`, timeouts, or shutdown?
5. **Concurrency:** who writes state? Are callbacks offloaded to other threads? Is there a dispatch rule back to the owner executor?
6. **ByteBuf:** who retains, copies, and releases? Are buffers kept past callbacks or in static maps?
7. **Security:** can client A's state affect client B's authentication or authorization decisions?
8. **Resource limits:** how many pending requests, timers, and bytes are held per connection? Are both global and per-channel quotas enforced?
9. **Testing:** is there a test sending interleaved messages across two channels and closing one while checking the other?
10. **Observability:** do logs/metrics include channel ID or request ID without leaking payloads or tokens?

### Red Flags Requiring Immediate Fixes

```java
static String userId;
static Channel currentChannel;
static ByteBuf lastFrame;
static Map<String, Session> sessions = new HashMap<>();
@Sharable
class UserHandler { String username; }
```

Not every global map is wrong, yet a real registry requires concurrency policies, registration authorization, cleanup, quotas, and multi-connection design. If the goal is merely remembering the current client's username, `Channel.attr` or a per-channel handler is far simpler and safer.

## 18. Self-Check Questions

1. Why is `static String currentUser` wrong even when all channels run on a single event loop?
2. What is the difference between **thread safety** and **session isolation**? Does using `AtomicReference<String>` fix user mix-ups?
3. Why does `ThreadLocal<User>` not represent a TCP channel's state in Netty?
4. When is putting state in handler instance fields enough? When should you use `Channel.attr`?
5. Why can `static final AttributeKey<Session>` be right while `static final Session` is usually wrong?
6. If you attach the same `Session` object to two different channels via attributes, are their states truly isolated?
7. A handler is marked `@Sharable` yet has `private String username`. How must the design change?
8. What is the difference between a shareable `SslContext` and a per-connection `SslHandler`?
9. Why should you never store an inbound `ByteBuf` in a static field past `SimpleChannelInboundHandler`'s callback?
10. When A reconnects as a new channel, why can old A's `channelInactive` callback accidentally delete new A's registry entry?
11. When is an application-wide `ConcurrentHashMap<Id, Channel>` justified? Beyond thread safety, what guarantees are needed?
12. Why is `Channel.attr` insufficient for isolating user sessions on a UDP `DatagramChannel` serving many peers?
13. When another worker thread receives an authentication result, how should it update the Netty session?
14. If a client reads slowly, should the system apply per-channel backpressure or set a static `isSlowClient` boolean?
15. To catch session-mixing bugs, why should you create two `EmbeddedChannel`s and interleave messages instead of testing each channel alone?

**Practice task:** run the `SessionServer` example, open two client connections, and test `LOGIN/WHOAMI/COUNT`. Next, intentionally change `username` to `static`, and write a two-`EmbeddedChannel` test exposing Alice receiving Bob's identity. Fix it using `Channel.attr`, add cleanup in `channelInactive`, and verify closing one connection leaves the other unaffected. Extend with a `@Sharable GlobalMetricsHandler` to compare *aggregate metrics* against *per-connection state*. Finally, experiment with reference-counted `ByteBuf`s and per-channel timers, and write tests confirming resource release on channel close.

## 19. Takeaways

**Never store connection-specific data in `static` fields.** A Java static field is shared across all instances of a class, easily mixing users, requests, buffers, channels, or timeouts across clients. Depending on requirements, create **dedicated handler instances in `ChannelInitializer`** or store sessions in **`Channel.attr(static final AttributeKey)`**; the key is shared while values bind to individual channels. Only share handlers via `@Sharable` when fields/state are truly appropriate, thread-safe, and free of session data. Clean up state, timers, buffers, and registries on channel close; coordinate executors and backpressure with clear owners. Use multi-channel `EmbeddedChannel` tests to prove isolation alongside real TCP/UDP/TLS integration tests in deployment.
