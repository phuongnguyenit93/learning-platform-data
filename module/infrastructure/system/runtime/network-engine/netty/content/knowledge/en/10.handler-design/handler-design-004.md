# @Sharable and Safety Conditions for Sharing One Handler Across Pipelines

> **Chapter:** Handler Design  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

A TCP server can serve thousands of Channels, each with its own `ChannelPipeline`. Netty allows **the same `ChannelHandler` instance to be attached to multiple pipelines** when that handler is designed for safe reuse. The mechanism expressing this intent is the **`@ChannelHandler.Sharable`** annotation, commonly abbreviated **`@Sharable`**.

However, `@Sharable` **does not turn code with race conditions into thread-safe code**. It is a contract owned by the developer: a shared handler must preserve per-connection state isolation, maintain event ordering, avoid accessing buffers after release, and withstand callbacks from different EventLoops. This lesson explains when to share, when to instantiate fresh handlers, and how to validate that choice with tests.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sharing a single handler instance** from **creating a dedicated handler per Channel**.
2. Explain the meaning of `@ChannelHandler.Sharable`, `ChannelHandlerAdapter.isSharable()`, and the limits of the annotation.
3. Recognize unsafe state: mutable per-connection fields, reused `ByteBuf`s, shared `ChannelHandlerContext` fields, and non-thread-safe collaborators.
4. Apply three safe design patterns: **stateless**, **thread-safe shared state**, and **per-Channel state**.
5. Understand why `ChannelInitializer` can be shared, whereas stateful decoders like `ByteToMessageDecoder` must be instantiated per pipeline.
6. Design `handlerAdded`/`handlerRemoved` lifecycles, event forwarding, and `ByteBuf` ownership inside a shared handler.
7. Write `EmbeddedChannel` tests using the same handler across two pipelines, and know why those tests do not replace multi-threaded stress tests.

## 2. What Does @Sharable Mean?

In Netty 4.x, the annotation is declared as `ChannelHandler.Sharable`. It indicates that **the same handler instance** can be added to one or more `ChannelPipeline`s without introducing race conditions caused by sharing.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable
final class TraceHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Active channel: " + ctx.channel().id());
        ctx.fireChannelActive();
    }
}
~~~

The handler above **stores no per-Channel state in fields**. Each callback receives the `ctx` of the exact Channel being processed. Thus, the same `TraceHandler` can be added to multiple Channel pipelines when logging is used appropriately for application requirements.

**Three concepts to distinguish:**

| Concept | Meaning | What must not be inferred |
| --- | --- | --- |
| `@Sharable` | Developer declares the handler instance can safely be used across pipelines. | The annotation **does not synchronize** fields or protect referenced objects automatically. |
| `handler.isSharable()` (on `ChannelHandlerAdapter`) | Returns sharable status based on the class annotation. | `true` **is not proof** that the code has no race conditions. |
| `ChannelHandlerContext` | Context representing **one handler position in one pipeline**. | You cannot store one `ctx` in a shared field and assume it represents every Channel. |

Javadoc describes this annotation as a **marker/documentation contract**. Netty also checks repeated additions on certain handler adapter types: adding the same instance **not marked sharable** to multiple pipelines may be rejected. Passing Netty's check only confirms you declared sharing; it does **not** mean the runtime proved thread safety.

### Why Share a Handler?

Good candidates include **stateless loggers**, **thread-safe aggregate metrics**, **read-only rule validators**, or **pure business handlers** using immutable/thread-safe dependencies. Sharing can reduce object counts and simplify configuration on servers with many connections.

Still, allocating a small handler per Channel is usually cheap compared to connection and buffer overhead. **Do not choose `@Sharable` for premature allocation optimization before measuring.** If a handler owns per-connection state, creating a fresh instance is generally simpler and safer.

## 3. Why Can a Handler Be Invoked Concurrently?

An `EventLoop` normally processes I/O callbacks sequentially for the Channels assigned to it, but **multiple EventLoops run concurrently on multiple threads**. When one handler instance is attached to multiple pipelines, those threads can invoke **the same object** almost simultaneously.

~~~mermaid
flowchart TB
    S["SharedHandler instance<br/>@Sharable"]
    E1["EventLoop thread A"] --> C1["Channel A / Pipeline A"]
    E2["EventLoop thread B"] --> C2["Channel B / Pipeline B"]
    E3["EventLoop thread C"] --> C3["Channel C / Pipeline C"]
    C1 --> S
    C2 --> S
    C3 --> S
    S --> X["Any shared fields and collaborators<br/>may be touched by multiple threads"]
~~~

**Bottom line:** `EventLoop` serializes events **within the scope of a Channel/handler executor**; it does **not** guarantee that callbacks across all Channels sharing a handler run on the same thread. In addition, a handler may be assigned to a dedicated `EventExecutorGroup`, or async callbacks may run in an application executor.

| Situation | Risk |
| --- | --- |
| Two Channels sharing a handler on **two different EventLoops** | Two threads may concurrently read/write the handler's fields. |
| Two Channels on the same EventLoop | May not run in parallel on the same thread, yet **their two states still mix** if stored in a shared field. |
| Handler callbacks offloaded to `EventExecutorGroup` | Must inspect the actual executor and which threads access state. |
| Worker thread runs async work then updates handler field | Concurrent access with the EventLoop without proper protection. |
| Handler field references a shared cache or service | Collaborating objects must also be safe under concurrent calls. |

Failures can include **data races** (unsafe reads/writes), **logical races** (A's request uses B's state), lost ordering, `ByteBuf` leaks, or responses sent to the wrong Channel. Simply adding `volatile` or `AtomicInteger` cannot fix all of these logical bugs.

## 4. Anti-Pattern: One Field Storing State for All Connections

Dangerous example:

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@ChannelHandler.Sharable // WRONG: this class is not truly sharable.
final class UnsafeAuthHandler extends ChannelInboundHandlerAdapter {
    private String currentUser; // Which Channel does this state belong to?

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        currentUser = resolveUser(msg); // Assumes an app-supplied helper.
        ctx.fireChannelRead(msg);
    }
}
~~~

Suppose Channel A sends Alice's message, then Channel B sends Bob's message. `currentUser` is overwritten with Bob; a subsequent callback for A may see Bob even without an obvious runtime data race. If two EventLoops run in parallel, reading/writing `currentUser` also races.

**Similar mistakes:**

~~~java
@ChannelHandler.Sharable
final class UnsafeStatefulHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf pendingFrame;       // Which client's buffer?
    private ChannelHandlerContext ctx;  // Which Channel's context?
    private int requestSequence;        // Which connection's sequence?
    private boolean authenticated;      // Whose auth status?
}
~~~

This snippet illustrates **flawed design**, not production code. `ByteBuf`, `ctx`, sequence, and auth state should all belong to **each Channel** or **each request** when their semantics are per-connection/per-request.

### Simple Fix: One Instance Per Channel

~~~java
final class PerChannelAuthHandler extends ChannelInboundHandlerAdapter {
    private boolean authenticated;
    private String currentUser;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Check message, update state belonging only to this Channel.
        // Real applications must implement proper validation/authorization.
        ctx.fireChannelRead(msg);
    }
}

// Inside ChannelInitializer for EACH child Channel:
ch.pipeline().addLast("auth", new PerChannelAuthHandler());
~~~

The class above is **not** marked `@Sharable`; each pipeline gets its own instance, so fields can hold connection state provided they are updated on the proper executor and lifecycle. If external workers also mutate fields, you must still synchronize or dispatch updates back to `ctx.executor()`.

## 5. Three Safe Sharing Design Patterns

| Pattern | Example | Condition |
| --- | --- | --- |
| **Stateless / immutable handler** | Read-only header validator, `String` uppercase handler, router using immutable config. | No request/channel state stored in fields; all dependencies safely shareable. |
| **Thread-safe shared aggregate state** | Server-wide message total with `LongAdder`; error counter with `AtomicLong`. | Data is genuinely **global** and updates use proper concurrency semantics. |
| **Per-Channel state separated from shared instance** | `Channel.attr(AttributeKey<T>)`, state in per-Channel objects. | Each Channel has isolated state, clear cleanup lifecycle, no session mixing. |

**There is no pattern where "you slap on the annotation and Netty locks it for you."** Unless you can prove one of the three patterns above, creating a new handler per pipeline carries far less risk.

### Pattern A — A Shared Stateless Handler

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.Locale;

@ChannelHandler.Sharable
final class SharedUppercaseHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        // Uses only local variables and the current callback's ctx.
        String response = "ACK:" + line.toUpperCase(Locale.ROOT) + "\n";
        ctx.writeAndFlush(response);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Channel " + ctx.channel().id()
                + " failed: " + cause);
        ctx.close();
    }
}
~~~

`String` is immutable; `line` and `response` exist only within the callback, and `ctx` is the current context parameter. The handler holds no shared mutable fields. Thus, the same `SharedUppercaseHandler` instance can serve multiple Channels concurrently.

Note that `SimpleChannelInboundHandler<I>` **auto-releases accepted inbound messages by default** after the callback; for `String`, release is a no-op because `String` is not reference-counted. If you change `I` to `ByteBuf`, revisit ownership before forwarding or writing.

### Pattern B — Application-Wide Total Message Count

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
final class SharedMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder messages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages.increment();
        ctx.fireChannelRead(msg);
    }

    long totalMessages() {
        return messages.sum();
    }
}
~~~

`LongAdder` supports high-throughput concurrent updates under contention. However, `sum()` is an **approximate statistical snapshot during concurrent updates**, not a transactionally linearizable view across running callbacks. If exact point-in-time synchronization with business operations is needed, use appropriate coordination.

This handler counts **messages at its pipeline position**, not raw wire bytes; upstream codecs may split or coalesce messages. Never use a plain `long` with `++` if the handler is shared across EventLoops.

### Pattern C — Per-Channel State via AttributeKey

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;

import java.util.concurrent.atomic.AtomicLong;

@ChannelHandler.Sharable
final class SharedPerChannelBytes extends ChannelInboundHandlerAdapter {
    private static final AttributeKey<AtomicLong> RECEIVED_BYTES =
        AttributeKey.valueOf(SharedPerChannelBytes.class, "receivedBytes");

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        // Each Channel has its own Attribute map.
        ctx.channel().attr(RECEIVED_BYTES).set(new AtomicLong());
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            AtomicLong count = ctx.channel().attr(RECEIVED_BYTES).get();
            if (count != null) {
                count.addAndGet(((ByteBuf) msg).readableBytes());
            }
        }
        ctx.fireChannelRead(msg); // Do not consume or release msg.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        AtomicLong count = ctx.channel().attr(RECEIVED_BYTES).get();
        System.out.println("Channel " + ctx.channel().id()
            + " received bytes = " + (count == null ? 0 : count.get()));
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        ctx.channel().attr(RECEIVED_BYTES).set(null);
    }
}
~~~

Here **`RECEIVED_BYTES` is the shared key**, while **the `AtomicLong` value lives on each Channel**. Two different Channels never share the counter object. `handlerAdded` and `handlerRemoved` run per context position, making them convenient places to allocate and clean up state tied to the handler.

**Example condition:** place `SharedPerChannelBytes` at **only one position per Channel**. If the same handler appears twice in **the same Channel** using the same `AttributeKey`, both contexts will collide and overwrite each other's state; in that case you need context-scoped state or two distinct handlers.

`Attribute` provides a thread-safe API for the reference slot, but **mutable objects stored inside** still require their own concurrency policy. The example uses `AtomicLong` so updates from different threads stay safe; storing a `HashMap` in `Channel.attr(...)` and accessing it concurrently does not make the `HashMap` thread-safe.

## 6. Watch Out for Shared State Passed via Constructor

A handler can have **no direct mutable fields** yet still be non-sharable if a dependency it holds is unsafe:

~~~java
// Unsafe if cache is a java.util.HashMap written to by multiple threads.
@ChannelHandler.Sharable
final class UnsafeCacheHandler extends ChannelInboundHandlerAdapter {
    private final Map<String, Session> cache;

    UnsafeCacheHandler(Map<String, Session> cache) {
        this.cache = cache;
    }

    // Callbacks calling cache.put(...) from multiple EventLoops are unsafe.
}
~~~

**`final` only prevents reassigning the reference**; it does not make `cache` immutable. Valid choices for shared dependencies include:

- Truly **immutable** dependencies, read-only after initialization completes.
- Containers/services documented as **thread-safe** whose contracts match the usage.
- Concurrent structures such as `ConcurrentHashMap` combined with appropriate atomic operations.
- A single owning actor/executor that receives messages and manages shared state, rather than handlers mutating it directly.

Even with `ConcurrentHashMap`, a `get → check → put` sequence is not atomic by itself; you may need `computeIfAbsent` or locking when multiple fields must change together.

## 7. @Sharable Is Not a Pipeline Property

Each `Channel` normally owns a separate `ChannelPipeline`. When reusing a handler, only the **handler instance** is shared; `ChannelPipeline` and `ChannelHandlerContext` remain distinct per Channel.

~~~text
Channel A -> Pipeline A -> Context A1 -> SharedHandler instance X
                         Context A2 -> A's dedicated Decoder

Channel B -> Pipeline B -> Context B1 -> SharedHandler instance X
                         Context B2 -> B's dedicated Decoder
~~~

**Three practical rules:**

1. Never store the last Channel's `ctx` in a shared handler field. Every callback must use the `ctx` passed as its parameter.
2. Never store a `ByteBuf`, partially decoded request string, auth state, or pending outbound data for one Channel in a shared field.
3. Never use the same handler instance without `@Sharable` across multiple pipelines, even if the class looks simple: reusing it violates Netty's published contract and can trigger multiplicity checks.

### Placing the Same Instance Multiple Times in One Pipeline

`@Sharable` permits instance reuse, yet **does not guarantee** that placing the same handler multiple times in **one pipeline** makes sense semantically: two contexts could observe the same event twice or contend on per-Channel state. Such cases require explicit positioning, ordering, and ownership design; by default, keep **one handler role at one position per Channel**.

## 8. ChannelInitializer Is an Important Exception

`ChannelInitializer<C>` in Netty is annotated **`@Sharable`** by the framework and is commonly passed to `ServerBootstrap.childHandler(...)` to build pipelines for accepted Channels. **Sharing the initializer** does not mean every handler it adds is also sharable.

~~~java
// Create ONE stateless business handler annotated @Sharable.
final SharedUppercaseHandler sharedBusiness = new SharedUppercaseHandler();

ChannelInitializer<SocketChannel> initializer =
    new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                // Frame decoder accumulates bytes => NEW per Channel.
                .addLast("frame", new LineBasedFrameDecoder(4096))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                // Same business instance on EVERY Channel.
                .addLast("business", sharedBusiness);
        }
    };

ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(initializer);
~~~

This snippet covers configuration: import the Netty classes and `StandardCharsets`, instantiate transport-appropriate `bossGroup`/`workerGroup`, and bind in your application. The `initializer` itself is shared, yet each time `initChannel` runs, **a new `LineBasedFrameDecoder`** and other codecs are created for the new Channel; only the stateless `sharedBusiness` is reused.

**Danger:** storing a `currentChannel` or `currentPipeline` field on a `ChannelInitializer` subclass and referencing it across initializations. The initializer is invoked for multiple Channels; any custom mutable fields inside it must also be concurrency-safe.

## 9. Handlers/Codecs That Should Not Be Shared

Do not decide based on whether a handler is inbound or outbound. Inspect **what state it stores** and **the specific class's Javadoc**.

| Component | Should one instance be shared across Channels? | Explanation |
| --- | --- | --- |
| `SharedUppercaseHandler` in this lesson | **Yes** | Stateless, handles immutable `String`, uses only local variables and current `ctx`. |
| `SharedMetricsHandler` in this lesson | **Yes** | Total message count is a shared aggregate; uses thread-safe `LongAdder`. |
| `SharedPerChannelBytes` in this lesson | **Yes, under stated condition** | Handler is stateless per connection; state lives on each Channel. |
| `ChannelInitializer` | **Yes**, by Netty contract | Framework designs initializers to serve multiple Channels; `initChannel` must still be safe. |
| `ByteToMessageDecoder` and subclasses like `LineBasedFrameDecoder` | **No** | Holds cumulation buffer and per-byte-stream decoding state; Javadoc explicitly **forbids marking subclasses `@Sharable`**. |
| `ReplayingDecoder` | **No** | Stateful replay/cumulation decoder; never share across separate byte streams. |
| `SslHandler` | **Do not share across connections** | TLS handshake/engine state, session, and I/O belong to a single Channel; create via `SslContext` per Channel. |
| Auth handler storing `currentUser` field | **No** | Session/auth state belongs to each connection. |
| Handler holding `ByteBuf` waiting for a complete frame | **No**, unless rewritten to isolate per-Channel state and proven safe | Easy to mix A/B bytes and corrupt reference counts. |
| Any third-party handler | **Only if docs/design confirm** | Never guess from class names, interfaces, or passing a single test. |

Specifically, `ByteToMessageDecoder`'s constructor in Netty enforces protection against subclasses being marked sharable. **Do not add the annotation to work around a "not sharable" error**; instead **create a new decoder per Channel** as shown earlier.

For TLS, what is normally shared is **`SslContext`** or immutable TLS configuration, while `SslHandler`/`SSLEngine` is created per connection per server/client policy. Never confuse the TLS context factory with the stateful handshake handler.

## 10. ByteBuf, Reference Counting, and Async Callbacks

`@Sharable` does not alter `ByteBuf` ownership contracts. A shared handler can still leak or access freed buffers if it mishandles references.

| Situation | Correct handling |
| --- | --- |
| Handler only inspects and forwards `ByteBuf` | `ctx.fireChannelRead(msg)`; do not release after handing off to the next handler. |
| Handler consumes `ByteBuf` without forwarding | Release exactly once in `finally` or use an appropriate auto-releasing handler. |
| `SimpleChannelInboundHandler<ByteBuf>` echoes the same buffer | `ctx.writeAndFlush(msg.retain())` so outbound holds a reference when inbound auto-releases. |
| Async worker needs data after callback | Copy data or explicitly `retain`, and release on all success/error/cancel branches. |
| Outbound handler rejects a message | Release the owned message and fail the `ChannelPromise` so futures never hang. |

Example shared handler echoing `ByteBuf` with proper ownership:

~~~java
@ChannelHandler.Sharable
final class SharedByteBufEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Receives a ByteBuf belonging to this Channel; do not store in a field.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

`SimpleChannelInboundHandler` auto-releases accepted inbound messages by default after `channelRead0`. `retain()` provides a reference for the outbound path. Because the handler stores no `msg` in fields, processing multiple Channels on the same instance does not mix ownership, though you still must handle error paths and check write failures.

**Async anti-pattern:**

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> process(msg)); // WRONG without retain/copy.
    // After callback, auto-release may leave the worker reading freed memory.
}
~~~

**Safer version for small, size-bounded data:**

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 8192) {
        ctx.close();
        return;
    }
    byte[] input = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), input); // Independent copy.

    try {
        workerPool.execute(() -> {
            String answer = calculate(input); // App-implemented.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(answer); // Needs outbound StringEncoder.
                }
            });
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.fireExceptionCaught(rejected);
    }
}
~~~

This is an **illustrative callback snippet**, with `workerPool`, `calculate(...)`, encoder, and queue limits supplied by the application. Copying removes the need to hold a `ByteBuf` reference on the worker, **not** the risk of unbounded task queues. When async callbacks finish, check that the Channel is still valid, handle errors, and respect outbound/backpressure limits.

## 11. Never Cache ChannelHandlerContext Globally as "last ctx"

Broken example when sharing a handler:

~~~java
@ChannelHandler.Sharable
final class UnsafeBroadcastHandler extends ChannelInboundHandlerAdapter {
    private ChannelHandlerContext lastCtx;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        lastCtx = ctx; // Every new client overwrites the previous context.
        ctx.fireChannelActive();
    }

    void sendToLast(String text) {
        lastCtx.writeAndFlush(text); // Sends to the wrong Channel, possibly closed.
    }
}
~~~

In a shared handler, `lastCtx` has no stable meaning: if client B arrives after client A, A's response may be sent to B. Choose the appropriate pattern instead:

- **Per-request responses:** use the `ctx` passed to the callback; if async, capture `ctx` **in that request's closure**, not in a singleton field, and check lifecycle on completion.
- **Intentional broadcast:** manage a `ChannelGroup` containing registered in-scope Channels, write to valid Channels, and handle write failures.
- **Session routing:** manage a registry using concurrent/actor structures keyed by session with explicit lifecycle cleanup, never a "last ctx" field.

Holding a `ChannelHandlerContext` reference is not inherently wrong; the issue is **ownership scope and lifetime**. A request closure can hold the right `ctx` until completion, provided it cancels or drops work when the Channel closes rather than pinning thousands of dead Channels in queues.

## 12. handlerAdded and handlerRemoved Lifecycles When Shared

`handlerAdded(ctx)` and `handlerRemoved(ctx)` fire for **each handler position in each pipeline**, not as constructor/destructor for the shared handler instance. One shared instance can receive `handlerAdded` many times across Channels over its lifetime.

~~~mermaid
flowchart LR
    S["One SharedHandler instance"]
    S --> A["Pipeline A: handlerAdded(ctxA)"]
    S --> B["Pipeline B: handlerAdded(ctxB)"]
    A --> AC["A receives events"]
    B --> BC["B receives events"]
    AC --> AR["Pipeline A: handlerRemoved(ctxA)"]
    BC --> BR["Pipeline B: handlerRemoved(ctxB)"]
    AR --> R["SharedHandler instance stays alive<br/>for other pipelines"]
    BR --> R
~~~

**Do not do the following in `handlerRemoved(ctxA)`:** close a shared database client, close a global metrics exporter, shut down a scheduler shared by all Channels, or flip `closed=true` causing callbacks from B to be rejected. If a resource belongs to the **shared instance**, manage it through an application owner and shut it down only after all consumers stop using it.

Conversely, if the handler created state/timers **specifically for `ctxA`**, clean up only that portion when `ctxA` is removed or its Channel closes. Cleanup should be **idempotent** so `channelInactive` and `handlerRemoved` never double-release a `ByteBuf` or cancel a non-idempotent resource twice.

For `channelRegistered`, `channelUnregistered`, `channelActive`, `channelInactive`, `userEventTriggered`, and `channelWritabilityChanged`, adapter-based handlers should forward via `ctx.fire...` when not terminating the event. Adding `@Sharable` **does not change** inbound/outbound directions.

## 13. Handler Sharing and Backpressure

When multiple clients share one business handler, **each client still has its own outbound buffer and writability status**. Never put a `private boolean paused` field on a singleton to throttle all connections if the policy is **per-Channel**.

~~~java
@ChannelHandler.Sharable
final class PerChannelFlowGate extends ChannelInboundHandlerAdapter {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        boolean writable = ctx.channel().isWritable();
        ctx.channel().config().setAutoRead(writable);
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

This is an **illustrative policy**, not complete backpressure: disabling all reads can prevent a protocol from receiving necessary ACKs/control messages and deadlock at the application layer. Real systems need thresholds, control-frame prioritization, bounded business queues, timeouts, and reliable re-enabling.

**Do not share pending buffers across Channels.** `Channel.isWritable()` describes **the corresponding Channel's** writability, not the aggregate load of a shared handler. Global limits (memory budget, active request counts) can exist in a shared component, but must be thread-safe with fair policies.

## 14. Complete Example: One Business Handler Across Multiple TCP Pipelines

The following uses **Netty 4.2, Java 17, and NIO transport**. It creates exactly one `Business` instance, while giving each accepted Channel a fresh `LineBasedFrameDecoder` to keep framing state isolated.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class SharableTcpServer {
    @ChannelHandler.Sharable
    static final class Business extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK:" + line.toUpperCase(Locale.ROOT) + "\n");
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel failed: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) {
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());
        Business sharedBusiness = new Business(); // CREATED ONCE.

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", sharedBusiness);
                    }
                });

            // Wait only on main/lifecycle thread, never in EventLoop callbacks.
            Channel listener = bootstrap.bind(9003)
                .syncUninterruptibly().channel();
            System.out.println("TCP server listening on :9003");
            listener.closeFuture().syncUninterruptibly();
        } finally {
            io.netty.util.concurrent.Future<?> workerDone =
                workers.shutdownGracefully();
            io.netty.util.concurrent.Future<?> bossDone =
                boss.shutdownGracefully();
            try {
                workerDone.syncUninterruptibly();
            } finally {
                bossDone.syncUninterruptibly();
            }
        }
    }
}
~~~

**Testing with a TCP client:**

~~~bash
# Run the server after configuring appropriate Netty dependencies.
# In another terminal:
printf 'alice\n' | nc 127.0.0.1 9003
# Expected output: ACK:ALICE
~~~

Depending on the `nc` version, the client may keep waiting after printing the response. Real applications need timeouts, connection management, TLS, and graceful draining before shutting down groups. Sharing a handler does **not** alter those requirements.

### Explaining Why This Code Is Safe to Share

1. `Business` holds no shared mutable fields; each callback uses only `String line`, local Strings, and the current Channel's `ctx`.
2. `sharedBusiness` is added to multiple child pipelines yet always receives **a separate context** per Channel.
3. `LineBasedFrameDecoder` is created **fresh per Channel**, because it accumulates bytes waiting for line delimiters and cannot be shared.
4. `StringEncoder` sits **before business** so outbound from `ctx.writeAndFlush(String)` travels backward through the encoder; each child gets its own codecs for simplicity.
5. `SimpleChannelInboundHandler<String>` consumes inbound Strings; no `ByteBuf` reference needs to be held past the callback because the decoder handled conversion.
6. The application owner shuts down the `EventLoopGroup`s after the listener closes; the business handler never shuts down shared groups itself.

## 15. Testing Two Pipelines Sharing One Handler via EmbeddedChannel

`EmbeddedChannel` is suited for proving that **one handler instance can be attached and process data independently on two pipelines** without opening TCP sockets. It also catches misordered encoders or reference-counting errors.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class SharableHandlerSmokeTest {
    @ChannelHandler.Sharable
    static final class Uppercase extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK:" + line.toUpperCase(Locale.ROOT) + "\n");
        }
    }

    static EmbeddedChannel newChannel(Uppercase shared) {
        return new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            shared // THE EXACT SAME INSTANCE in both pipelines.
        );
    }

    static void send(EmbeddedChannel ch, String text) {
        ch.writeInbound(Unpooled.copiedBuffer(text, StandardCharsets.UTF_8));
    }

    static void expect(EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        if (out == null) throw new AssertionError("Missing outbound");
        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError("Expected " + expected + ", got " + actual);
            }
        } finally {
            out.release(); // Test owns the ByteBuf returned by readOutbound().
        }
    }

    public static void main(String[] args) {
        Uppercase shared = new Uppercase();
        EmbeddedChannel a = newChannel(shared);
        EmbeddedChannel b = newChannel(shared);

        try {
            send(a, "al");     // A's frame is incomplete.
            send(b, "bob\n");  // B has a complete frame.
            expect(b, "ACK:BOB\n");

            Object premature = a.readOutbound();
            if (premature != null) {
                ReferenceCountUtil.release(premature);
                throw new AssertionError("A responded before complete frame");
            }
            send(a, "ice\n");  // A finishes now.
            expect(a, "ACK:ALICE\n");

            send(b, "carol\n");
            expect(b, "ACK:CAROL\n");
            System.out.println("Two Pipelines sharing handler: PASS");
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

**Test takeaway:** the two Channels have dedicated decoders and a shared business handler; B sends complete data while A has only sent half a frame, yet outputs remain isolated per Channel. Each outbound `ByteBuf` is `release()`d by the test in `finally`.

**Limitation:** `EmbeddedChannel` tests pipeline behavior in memory and **does not generate real multi-EventLoop-thread concurrency**. Passing tests prove logic does not mix state in simulated scenarios; they do not prove every dependency is safe under concurrent access.

## 16. Testing Thread Safety and Lifecycle Beyond EmbeddedChannel

To use `@Sharable` confidently in production, combine:

| Test group | How to run | Outcomes to verify |
| --- | --- | --- |
| **Pipeline behavior** | Two or more `EmbeddedChannel`s sharing one handler instance. | Independent messages/responses, no framing errors, proper releases. |
| **Concurrent live channels** | Real TCP server with multi-EventLoop worker group; many parallel clients sending requests. | No mixed sessions, no misrouted responses, no races on shared state. |
| **Stress / load tests** | Increase Channel count and request rate, churn connections continuously. | Stable throughput/p99, bounded CPU and memory. |
| **Handler removal** | Remove handler from Channel A while B keeps running. | B does not lose shared resources; A's state cleans up properly. |
| **Reconnect / shutdown** | Failed connects, network drops, Channel closes, EventLoopGroup shutdown. | Old Channel tasks stop running; shared components stop only when owner instructs. |
| **Leak detection** | Run Netty leak detector in tests alongside `refCnt` assertions. | No `ByteBuf` leaks or double-releases across forward/async/close paths. |
| **Fault injection** | Throw exceptions in handlers, reject tasks, slow-reading clients. | Promises/futures fail cleanly, no hangs, bounded queues. |

### Why Concurrency Tests Easily Miss Bugs

Race conditions often depend on scheduling timing. A sequential test suite may never trigger them. Log Channel IDs alongside thread names, increase EventLoop counts, drive concurrent sends across Channels, and match response IDs against request IDs. Also perform code review on **every mutable field**, collaborator, offloaded callback, `ChannelFuture` listener, and async closure.

A `ConcurrentHashMap` or `AtomicLong` solves only one class of race; invariants spanning multiple fields or Channels may still require serialization via an executor, locking, or data-flow redesign.

## 17. Decision Checklist for Using @Sharable

Before annotating a handler, answer:

| Question | Passing criterion |
| --- | --- |
| Does the handler store `ByteBuf`, incomplete frames, user/session, or request IDs in fields? | **No**, unless state is already isolated per Channel/request. |
| Does the handler store `ctx` or `Channel` in a shared field? | **No**, except in a dedicated, thread-safe registry with proper lifecycle cleanup. |
| Are shared mutable fields genuinely **global** in meaning? | Yes, and read/write operations have explicit concurrency semantics. |
| Are injected dependencies safe when invoked concurrently by multiple EventLoops? | Yes, verified inside the dependencies as well. |
| Do callbacks call blocking JDBC/HTTP, `sync()`, or sleep on the EventLoop? | **No**; offloaded or async with bounded queues. |
| Are `ByteBuf` and outbound promise handling accurate? | Yes, explicit forward/consume/release and future success/failure paths. |
| Does per-Channel state have proper setup/cleanup lifecycles? | Yes, `handlerAdded/Removed`, `channelInactive`, or timeouts are idempotently coordinated. |
| Does closing one Channel affect shared resources of another Channel? | No; shared owner manages shared resources. |
| Has the code been tested with two or more Channels under concurrent load? | Yes, including errors, reconnects, and shutdowns. |
| Does the base class Javadoc permit sharing? | Yes; **`ByteToMessageDecoder` is an example where sharing is forbidden**. |

**Conservative rule:** if any critical row fails or remains unverified, **do not add `@Sharable`**; create a dedicated handler per pipeline and measure before optimizing.

## 18. Common Errors and Diagnostics

| Symptom | Possible cause | Fix direction |
| --- | --- | --- |
| `ChannelPipelineException`: handler is not sharable | Reusing same instance without `@Sharable`. | Create new instance per pipeline or prove handler is truly stateless/thread-safe before annotating. |
| Channel A receives Channel B's response | Shared handler stores `ctx`, `Channel`, or user/session in a shared field. | Use current callback's `ctx`; store state per Channel or per request. |
| Corrupted decoding when two clients interleave sends | Sharing an accumulating decoder, e.g., `ByteToMessageDecoder`. | Create a fresh decoder per Channel. |
| Races / lost message counts | Using `int++` on a shared handler across EventLoops. | Use `LongAdder`/`AtomicLong` or proper serialization architecture. |
| `ConcurrentModificationException`, inconsistent state | Using mutable shared `HashMap`/`ArrayList` across callbacks. | Use immutable data, concurrent collections, and atomic operations. |
| `ByteBuf` leaks | Handler retains buffer without releasing, or async task gets canceled. | Enforce ownership, release in `finally`, test with leak detector. |
| `IllegalReferenceCountException` | Using buffer after auto-release or double-releasing after forward. | Copy/retain properly; never release messages handed downstream. |
| Handler B stops working after A is removed | `handlerRemoved(ctxA)` shuts down a resource shared by B. | Separate per-context cleanup from owner-managed shared shutdown. |
| Broken TLS sessions or mixed state | Sharing `SslHandler` instead of creating one per connection. | Share `SslContext`; create dedicated `SslHandler` per Channel. |
| High CPU/latency despite low request count | Shared handler makes blocking calls on EventLoop. | Offload blocking work to bounded executor with backpressure. |
| B's `isWritable()` affected by A | Storing a shared `paused` field for per-Channel flow control. | Use `ctx.channel().isWritable()` and per-Channel state. |
| `EmbeddedChannel` tests pass but production fails | Tests do not trigger concurrent scheduling or error paths. | Add multi-EventLoop integration/stress tests and inspect threads/races. |
| `@Sharable` on an unsafe subclass | Annotation is inherited; subclass added mutable state without revisiting contract. | Review full inheritance hierarchy/base class and new fields; never assume subtypes stay safe. |

## 19. Scenarios and Practice Exercises

**Scenario A — API gateway with 100,000 connections:** A routing handler evaluates an immutable rule table and stores no session fields. It is a candidate for `@Sharable`, whereas decoders, SSL, and auth-state handlers should still be created per Channel. Sharing one handler does not mean one thread serves all Channels.

**Scenario B — Chat server storing current user:** A `@Sharable` handler holds `String currentUser`. When Alice and Bob send interleaved messages, auth/routing logic can bind the wrong session. Fix by creating a handler per Channel or using `Channel.attr(AttributeKey<UserSession>)`, clearing state on Channel close.

**Scenario C — Global telemetry counter:** A handler counts total requests across all Channels. A shared `LongAdder` works well, but define what the metric actually measures: before/after codec, per frame, per request, or per byte are different numbers.

**Scenario D — TLS server:** Share the preconfigured `SslContext`, while creating `SslHandler`/TLS engine per Channel. On handshake failure, close only that Channel; never shut down the shared `EventLoopGroup` or server-wide TLS context inside the handler.

**Scenario E — Slow handler and growing queues:** Marking `@Sharable` does not shorten execution time in `channelRead`. If offloading is needed, cap tasks and memory, apply timeouts and backpressure, and maintain per-Channel response ordering when required by the protocol.

### Exercises

1. Write a `@Sharable` `StatelessValidationHandler` that validates a `String` against an immutable config; use the same instance across three `EmbeddedChannel`s and compare results.
2. Write a handler with `private int counter` and try attaching the same instance to two pipelines. Observe Netty rejecting it without `@Sharable`; then **do not** fix it by adding the annotation—instead switch to a per-channel counter or a `LongAdder` for global counts.
3. Use `Channel.attr(...)` to store per-Channel authenticated state, interleave two clients, and verify an unauthenticated client cannot access the authenticated client's state.
4. Use two `EmbeddedChannel`s and one `SharedUppercaseHandler`; send half a frame on A, two full frames on B, and then the rest of A's frame. Verify messages never mix and release every outbound `ByteBuf`.
5. Try creating a `ByteToMessageDecoder` subclass annotated `@Sharable`; read the Javadoc and explain why doing so violates the contract even if only one Channel runs in a test.
6. Design a handler using an async worker pool without holding auto-released `ByteBuf`s. Add task rejection policies, cancellation on Channel close, and never keep a request's `ctx` in a singleton field.
7. Build a real TCP test with a multi-EventLoop worker group, run 100 parallel clients verifying every request/response ID, and measure p95 latency and pending bytes before/after handler sharing.

### Quick Quiz

1. **Does `@Sharable` automatically make code thread-safe?** No; the author must ensure safety when the same instance spans multiple pipelines.
2. **If one EventLoop serializes callbacks, is a shared handler safe?** That cannot be inferred; Channels can run on multiple EventLoops and state can still mix even on one thread.
3. **Does `private final HashMap` mean the handler is immutable?** No; only the reference is constant, while the `HashMap` contents remain mutable.
4. **Can one `ByteToMessageDecoder` be shared across multiple TCP Channels?** No; the decoder keeps stream-accumulation state and Javadoc forbids `@Sharable`.
5. **Why is `ChannelInitializer` different from a decoder?** The framework designs initializers to be shared across Channels and instantiate fresh child handlers on every `initChannel`.
6. **How do you store per-connection byte counts in a shared handler?** Use per-Channel state, such as `Channel.attr(...)` with a static key and per-Channel value objects.
7. **When a shared handler receives a `ByteBuf` and forwards it, should it release immediately?** No, because ownership transferred to the next handler.
8. **Is using one shared `SslHandler` across TLS clients correct?** No; create a dedicated TLS handler per Channel, while optionally sharing the `SslContext` configuration.
9. **Does `EmbeddedChannel` prove a handler is safe under multi-threaded parallel execution?** No; concurrent integration/stress tests and code reviews are required.
10. **If a handler is sharable, may A's `handlerRemoved` close a global service?** No; global services have their own owner and lifecycle independent of context A.

**Completion criteria:** You can accurately explain `@Sharable`, point out risks of mutable fields and shared dependencies, choose among stateless, global-thread-safe, and per-Channel state, manage decoder/SSL handler lifecycles properly, and test two pipelines sharing one business handler without data corruption or `ByteBuf` leaks.

## 20. Official References

- [Netty 4.2 — `ChannelHandler.Sharable`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.Sharable.html): contract for sharing an instance across pipelines.
- [Netty 4.2 — `ChannelHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerAdapter.html): `isSharable()` and `ensureNotSharable()`.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html): initializer marked sharable and `initChannel` execution per Channel.
- [Netty 4.2 — `ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): stream decoder, cumulation, and warning forbidding `@Sharable`.
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html), [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html): ownership and auto-release.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html), [`ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): per-pipeline context and event propagation.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html) and [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): building and testing handlers.

> **Core principle:** Add `@Sharable` only after proving **the handler instance has no state mixed across Channels and all shared resources are accessed safely**. For accumulating decoders, TLS sessions, authentication state, and per-connection buffers, choose dedicated handlers per pipeline or per-Channel state; correctness matters more than saving an object allocation.
