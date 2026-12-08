# Adding, Replacing, and Removing Handlers During Connection Lifecycle

## 1. Why Does a Pipeline Need to Change While a Connection Is Active?

A TCP connection is not always handled by the exact same set of handlers from accept until close. A connection may pass through phases:

- **Newly connected:** decode bytes, negotiate protocol version, or require a handshake.
- **Authenticated / session initialized:** switch to handlers processing business commands.
- **Active:** toggle controlled instrumentation, install timeouts, rate limits, or switch codec modes per protocol specification.
- **Closing:** stop accepting new work, send a final reply, and clean up resources per ownership.

In module **RUNTIME_NETWORK_ENGINE_NETTY**, adding, replacing, and removing `ChannelHandler`s at the right moment helps separate responsibilities inside `ChannelPipeline`, organize asynchronous clients/servers, avoid blocking the `EventLoop`, and properly handle `ByteBuf`, reference counting, backpressure, TLS, and TCP/UDP protocols.

**Core question:** When calling `pipeline.addLast(...)`, `replace(...)`, or `remove(...)`, what happens to **events currently traversing the pipeline** and **data held by a handler**?

Distinguish carefully:

1. **Changing pipeline structure**: changing the list of handlers participating in subsequent events.
2. **Changing business state**: transitioning a connection from handshake to ready; this state may reside in a handler or a `Channel` attribute.
3. **Closing the channel**: ending the connection lifecycle; this is distinct from merely removing a handler.

A single `remove()` call is **not** a command to close the TCP socket, does not resolve timeouts by itself, and does not automatically release `ByteBuf`s that application code previously `retain()`ed for later use.

## 2. ChannelPipeline Is a Per-Channel Structure

Each Netty `Channel` has its own `ChannelPipeline`. When a server accepts multiple TCP clients, the child `Channel`s have independent pipelines, even if they share an `EventLoop`.

~~~text
TCP server channel (NioServerSocketChannel)
     |
     +-- TCP child A (NioSocketChannel)
     |     Pipeline A:
     |     HEAD -> frame -> decode -> encode -> handshake -> TAIL
     |
     +-- TCP child B (NioSocketChannel)
           Pipeline B:
           HEAD -> frame -> decode -> encode -> handshake -> TAIL
~~~

Once A completes its handshake successfully, we can modify only pipeline A:

~~~text
Child A: HEAD -> idle -> frame -> decode -> encode -> commands -> TAIL
Child B: HEAD -> frame -> decode -> encode -> handshake -> TAIL
~~~

**Never unconditionally reuse a mutable stateful handler instance across multiple connections.** You may share handlers designed to be thread-safe and properly annotated `@ChannelHandler.Sharable` when matching the contract; handlers that accumulate bytes, manage sessions, or track per-connection state normally require **separate instances**.

### HandlerContext: A Specific Position in the Pipeline

When a handler is added, Netty creates a `ChannelHandlerContext` bound to that handler's position in the pipeline. The context provides:

- `ctx.channel()`: the channel owning the pipeline.
- `ctx.pipeline()`: the channel's pipeline.
- `ctx.executor()`: the executor responsible for callbacks at that context.
- `ctx.fireChannelRead(msg)`: forwards an inbound event to the **next** handler.
- `ctx.writeAndFlush(msg)`: fires an outbound event toward **HEAD**, starting from this context.

The difference between `ctx.writeAndFlush(...)` and `channel.writeAndFlush(...)` matters right after replacing or removing handlers: calls on `Channel` start from the **TAIL** of the current pipeline, whereas calls on a context depend on the calling context's position.

## 3. Inbound and Outbound Directions Determine Handler Placement

Consider a TCP connection pipeline:

~~~text
               inbound:  HEAD -------------------------> TAIL
[HEAD] -> [frame] -> [decode] -> [encode] -> [commands] -> [TAIL]
                                    |
               outbound: HEAD <-----+-- ctx.writeAndFlush("PONG\n")
~~~

- `frame`: `LineBasedFrameDecoder` receives `ByteBuf` and emits only complete frames.
- `decode`: `StringDecoder` converts frame contents into `String`.
- `encode`: `StringEncoder` handles **outbound** messages; on inbound it takes no decoding responsibility.
- `commands`: business handler receiving decoded `String`s.

When `commands` calls `ctx.writeAndFlush("PONG\n")`, outbound travels backward toward HEAD and meets `StringEncoder`. If the encoder is moved **after** that context while still calling `ctx.writeAndFlush`, it will be skipped; Netty may raise an error because the outbound `String` was not converted into a `ByteBuf`.

Key reminder when modifying pipelines: **diagrams represent an ordered chain of contexts, not just a list of handler names**. After adding, replacing, or removing, trace both inbound and outbound paths for every message type.

## 4. Pipeline Modification APIs and Their Meanings

| Netty 4.x API | Effect | Example usage |
| --- | --- | --- |
| `addFirst(name, handler)` | Adds near HEAD of pipeline | Handler needing to observe inbound early |
| `addLast(name, handler)` | Adds near TAIL | New business handler after decoders |
| `addBefore(baseName, name, handler)` | Inserts before an existing named handler | Add `IdleStateHandler` before frame decoder |
| `addAfter(baseName, name, handler)` | Inserts after an existing named handler | Add validation step after decoder |
| `replace(oldName, newName, handler)` | Replaces a handler at its exact position | Swap handshake handler for command handler |
| `remove(name)` | Removes handler by name | Remove one-shot probe |
| `remove(handler)` | Removes exact instance | Handler removes itself |
| `remove(Class<? extends ChannelHandler>)` | Removes handler found by class | Use when selection is unambiguous; names are usually clearer |
| `context(name)` | Returns context if present, or `null` | Check before mutating structure |
| `get(name)` | Retrieves handler by name if present | Inspect currently installed handler |
| `names()` | Lists handler names in order | Pipeline diagnostics |

Example:

~~~java
ChannelPipeline pipeline = channel.pipeline();

pipeline.addLast("commands", new CommandHandler());
pipeline.addBefore("commands", "audit", new AuditHandler());
pipeline.addAfter("audit", "rateLimit", new RateLimitHandler());

pipeline.replace("commands", "commandsV2", new CommandV2Handler());
pipeline.remove("audit");
~~~

This is **illustrative code** with application-defined handlers. Names used in a pipeline must be **unique**. Operations referencing a nonexistent `baseName` or removing an absent handler can throw exceptions; never assume repeated `remove("name")` calls are safe indefinitely.

### Adding by Name vs. by Instance?

Names express **roles** in the pipeline such as `"tls"`, `"frame"`, `"auth"`, `"commands"`, `"idle"`. Clear names make it easy to:

- Check presence via `pipeline.context("idle") != null`.
- Replace the exact stage without depending on internal instances.
- Insert before/after a stable component.
- Log pipeline layout without relying on class names that could appear multiple times.

When no name is provided, Netty generates one automatically, but in runtime transitions driven by protocol state, **meaningful fixed names** are simpler and easier to test.

## 5. When Do handlerAdded() and handlerRemoved() Occur?

`ChannelHandler` has lifecycle callbacks:

~~~java
public void handlerAdded(ChannelHandlerContext ctx) throws Exception;
public void handlerRemoved(ChannelHandlerContext ctx) throws Exception;
~~~

- `handlerAdded()` is called when the handler is added and can complete pipeline-bound initialization.
- `handlerRemoved()` is called when the handler is removed/replaced and should clean up **resources owned by that handler**.
- `channelActive()`, `channelInactive()`, `channelRegistered()`, `channelUnregistered()` are **Channel lifecycle events**, not handler add/remove callbacks.

Example handler counting add/remove invocations:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.AtomicLong;

final class AuditHandler extends ChannelInboundHandlerAdapter {
    static final AtomicLong ADDED = new AtomicLong();
    static final AtomicLong REMOVED = new AtomicLong();

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        ADDED.incrementAndGet();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        REMOVED.incrementAndGet();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Do not take ownership if merely observing and forwarding.
        ctx.fireChannelRead(msg);
    }
}
~~~

This is a simple example; if a real handler owns timers, buffers, file handles, or per-session state, `handlerRemoved()` is the proper place to clean up **the handler's own resources**, using idempotent logic where needed.

### Do Not Assume Callbacks Always Run Synchronously on the Calling Thread

Netty dispatches lifecycle callbacks according to the context's executor and channel registration state. If a pipeline is modified from another thread while the channel is active, related tasks may be scheduled onto the appropriate executor. Therefore, never assume that “immediately after calling `addLast` from any thread, `handlerAdded` has finished running and every message sees the new handler.”

When **strict ordering between pipeline updates and message processing** is needed, coordinate modifications on the corresponding executor/event loop while managing phase-transition state. If using `DefaultEventExecutorGroup` for a handler, account for that handler's dedicated executor as well, rather than assuming all callbacks share one single event loop.

### ChannelInitializer Differs from handlerAdded

`ChannelInitializer<SocketChannel>` is commonly used as `ServerBootstrap`'s `childHandler` to configure pipelines per client. Once initialization finishes, Netty automatically removes the initializer from the pipeline.

Do not confuse **an initializer removing itself after setup** with a business handler being removed because a connection closed. The initializer's job is **setup**, not handling long-lived connection messages.

## 6. When Should You Add, Replace, or Remove During the TCP Lifecycle?

A common pattern is a **connection-state-driven pipeline**:

~~~text
TCP accepted
  |
  v
[frame] -> [decode] -> [encode] -> [handshake]
                                        |
                             valid HELLO received
                                        |
                  +---------------------+--------------------+
                  |                                          |
                  v                                          v
        addBefore("frame","idle")                  addBefore("handshake",
        to monitor raw I/O                         "firstCommandProbe")
                  |                                          |
                  +---------------------+--------------------+
                                        |
                                        v
             replace("handshake","commands", CommandHandler)
                                        |
                                        v
[ idle ] -> [ frame ] -> [ decode ] -> [ encode ] -> [ probe ] -> [ commands ]
                                                         |
                                             first command arrives
                                                         |
                                                  forward message
                                                         |
                                                  remove("probe")
                                                         |
                                        v
[ idle ] -> [ frame ] -> [ decode ] -> [ encode ] -> [ commands ]
                                        |
                                   client QUIT
                                        |
                             write BYE, then close
~~~

Each operation serves a clear purpose:

- **Add:** enable a new capability only once the session transitions state (e.g., idle detection).
- **Replace:** retire handshake responsibility and switch to command handling, preventing both handlers from competing over the same messages.
- **Remove:** drop a temporary component once its job is complete, avoiding redundant overhead on subsequent messages.

**Never replace handlers to “hide” security state bugs.** Transitioning from handshake to commands is valid only after all required checks pass. The `HELLO` example below simulates a toy session-opening step, **not real authentication**.

## 7. Complete Netty 4.x Example: HELLO → command → QUIT

The TCP server example below demonstrates all three operations:

1. After the client sends `HELLO\n`, `HandshakeHandler` adds `IdleStateHandler` and `FirstCommandProbe`.
2. Replaces itself with `CommandHandler`; replies `WELCOME\n`.
3. `FirstCommandProbe` observes only the **first command after HELLO**, forwards it, and removes itself.
4. `CommandHandler` handles `PING\n` by replying `PONG\n`; handles `QUIT\n` by replying `BYE\n` and closing the channel after the write completes.

The code uses **Netty 4.x** APIs and requires the appropriate Netty modules on the classpath. This example intentionally omits real login, TLS, or production concurrency limits.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class DynamicPipelineServer {
    static final AtomicLong FIRST_COMMAND_COUNT = new AtomicLong();

    // Reuse this exact method in EmbeddedChannel tests.
    public static void installPipeline(ChannelPipeline pipeline) {
        pipeline.addLast("frame", new LineBasedFrameDecoder(1024));
        pipeline.addLast("decode",
            new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("encode",
            new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("handshake", new HandshakeHandler());
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // Each TCP connection gets its own pipeline and handlers.
                        installPipeline(ch.pipeline());
                    }
                });

            ChannelFuture bind = bootstrap.bind(9000).sync();
            System.out.println("Listening: " + bind.channel().localAddress());

            // Wait on main thread; NEVER wait inside the EventLoop.
            bind.channel().closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class HandshakeHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {

            if (!"HELLO".equals(message)) {
                ctx.channel().writeAndFlush("ERR_EXPECT_HELLO\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            ChannelPipeline pipeline = ctx.pipeline();

            // Idle handler observes raw inbound reads before frame decoder.
            pipeline.addBefore(
                "frame", "idle", new IdleStateHandler(60, 0, 0));

            // Probe exists only until the first command is forwarded.
            pipeline.addBefore(
                "handshake", "firstCommandProbe",
                new FirstCommandProbe());

            // Transfer responsibility: from handshake to command protocol.
            pipeline.replace(this, "commands", new CommandHandler());

            // Write from Channel (TAIL) to ensure passing through StringEncoder.
            // HELLO is consumed; do not re-fire it as a command.
            ctx.channel().writeAndFlush("WELCOME\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    private static final class FirstCommandProbe
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            FIRST_COMMAND_COUNT.incrementAndGet();

            // First transfer ownership / inbound event onward.
            ctx.fireChannelRead(msg);

            // Then remove self; do not process subsequent commands.
            ctx.pipeline().remove(this);
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            if ("PING".equals(message)) {
                ctx.writeAndFlush("PONG\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else if ("QUIT".equals(message)) {
                ctx.writeAndFlush("BYE\n")
                    .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush("UNKNOWN\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event)
                throws Exception {
            if (event instanceof IdleStateEvent &&
                ((IdleStateEvent) event).state() == IdleState.READER_IDLE) {
                ctx.close(); // Demo policy: 60 seconds with no reads.
                return;
            }
            super.userEventTriggered(ctx, event);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
~~~

### Tracing Specific Messages

~~~text
Client sends "HELLO\n"
   |
   v
LineBasedFrameDecoder -> StringDecoder -> HandshakeHandler
   |
   +-- adds IdleStateHandler
   +-- adds FirstCommandProbe
   +-- replaces HandshakeHandler with CommandHandler
   +-- sends "WELCOME\n"

Client sends "PING\n"
   |
   v
IdleStateHandler -> FrameDecoder -> StringDecoder
   |
   v
FirstCommandProbe: count + forward
   |
   v
CommandHandler: sends "PONG\n"
   |
   v
FirstCommandProbe removes itself

Client sends "PING\n" again
   |
   v
IdleStateHandler -> FrameDecoder -> StringDecoder -> CommandHandler
   |
   v
Sends "PONG\n" (no longer passes through probe)

Client sends "QUIT\n"
   |
   v
CommandHandler: sends "BYE\n", attaches CLOSE listener
   |
   v
Channel closes, closeFuture completes
~~~

### Notable Points

- `LineBasedFrameDecoder` handles TCP byte splitting/coalescing: one `channelRead` does not equal one message.
- `HandshakeHandler` extends `SimpleChannelInboundHandler<String>` and therefore consumes `HELLO` at that moment; because it is a `String`, there is no application `ByteBuf` release obligation.
- `FirstCommandProbe` extends `ChannelInboundHandlerAdapter` and **forwards the message before removing itself**; it does not swallow the message meant for the next handler.
- `StringEncoder` sits ahead of the business handler. In the handshake branch, calling `ctx.channel().writeAndFlush(...)` from **TAIL** is explicit while the handler is being replaced; it does not rely on a just-removed context.
- In the example, pipeline modifications happen inside a channel's callback on the I/O event loop; another channel retains its own independent pipeline and state.
- `IdleStateHandler` is added **before the frame decoder** to observe inbound read activity even before a full line arrives. Placing it after the frame decoder yields different idle semantics.
- Attaching the `CLOSE` listener to the final reply is a decision of the demo protocol, not default behavior of `replace()` or `remove()`.

## 8. Changing the Pipeline While Data Is Still Arriving

Receiving bytes, decoding, and dispatching to handlers form **a processing chain**. When altering structure mid-chain, decide:

1. **Does the current message belong to the old or new phase?** For instance, `HELLO` is completely handled by handshake and never forwarded to the command handler.
2. **Who receives the next message?** After `replace()`, subsequent messages follow the new pipeline.
3. **Are bytes/frames already accumulated inside a decoder?** If changing framing too, handle bytes remaining in cumulation.
4. **Are async callbacks still running under the old state?** Provide transition validation or task cancellation.
5. **Who owns the ByteBuf at the moment of replacement?** Never let buffers be released prematurely or leaked.

### When One Read Contains Two Commands

Suppose a socket receives `HELLO\nPING\n` together. The frame decoder splits them into two messages and dispatches them sequentially down the pipeline. The first handler processes `HELLO` and mutates the pipeline; the second message is delivered to the new handler.

This works when **protocol boundaries are unambiguous** and transition logic runs synchronously in the same processing thread. Do not write tests asserting that two client `write()` calls always correspond to two server `channelRead()` calls: TCP is a byte stream.

### Never Arbitrarily “Replay a Message” After Replace

Confusing code snippet:

~~~java
pipeline.replace("handshake", "commands", new CommandHandler());
ctx.fireChannelRead(message); // Do you really want to re-emit message?
~~~

If `message` is `HELLO`, re-emitting it as a command can cause protocol errors. If `message` is a `ByteBuf` already auto-released or held under special decoder ownership, re-emitting can cause memory errors.

If a protocol **genuinely requires forwarding the current message to the new stage**, design an explicit API for ownership and handoff:

- Keep a single coordinating handler and dispatch the message as a value/DTO with clear ownership to the new phase's logic; or
- Schedule the state transition and fire the event from the exact right position, only while the message remains valid and unconsumed; or
- Standardize events such as `SessionReady`, `AuthenticatedUser` instead of re-sending raw `ByteBuf`s.

Never arbitrarily call `pipeline.fireChannelRead(msg)` to “rerun from HEAD”: doing so can send an already-decoded message through unexpected handlers, producing duplicate events or logic loops.

## 9. Removing a Decoder Holding Bytes: Caution with ByteToMessageDecoder

`ByteToMessageDecoder` and subclasses like `LineBasedFrameDecoder` can **accumulate bytes** across multiple reads. For example, a line protocol receives:

~~~text
read #1: "LOGIN ali"
read #2: "ce\n"
~~~

If you replace the decoder after `read #1`, no complete frame exists yet. You cannot treat `remove("frame")` as harmless and assume the bytes `"LOGIN ali"` will magically parse under a new format.

In Netty 4.x, removing `ByteToMessageDecoder` may trigger forwarding remaining buffered bytes downstream when `handlerRemoved` runs. However, **whether downstream handlers understand those raw bytes** depends entirely on configuration. If downstream expects `String` or another message type, forwarding leftover raw bytes will fail or corrupt meaning.

Safe principles when swapping codecs/framing:

- **Swap only at valid message boundaries** (do not leave partial frames behind unless the protocol specifies how to hand off remaining bytes).
- Check whether the old decoder still holds buffered bytes according to its capabilities/design.
- When changing protocol framing, prepare the new decoder before receiving frames in the new format and strictly control the very first byte of the new format.
- Bound frame sizes to guard against huge payloads spiking allocations and event-loop lag.
- Test split bytes, coalesced frames, oversized messages, and phase transitions at boundary points.

This is one reason **replacing business handlers is usually much simpler than replacing stateful decoders**.

## 10. Adding/Removing TLS Handlers: Only at Safe Protocol Boundaries

In Netty, TLS is usually implemented with `SslHandler` in the pipeline. When a TCP session uses TLS **from the start**, the pipeline typically looks like:

~~~text
[HEAD] -> [SslHandler] -> [FrameDecoder]
                   -> [MessageDecoder] -> [BusinessHandler] -> [TAIL]
~~~

Inbound, `SslHandler` decrypts TLS records before the frame decoder reads plaintext. Outbound, encoded data passes through `SslHandler` for encryption.

Some protocols support **upgrading from plaintext to TLS** upon an explicit command (e.g., STARTTLS). In that case, the application may need to **insert `SslHandler` into an active pipeline**, though this is not an arbitrary insertion:

1. Validate the exact upgrade command per protocol and send any required plaintext acknowledgment.
2. Ensure no TLS bytes enter plaintext decoders and no leftover plaintext bytes remain in decoders during the switch.
3. Install `SslHandler` in the right position **ahead of plaintext decoders** for incoming data.
4. Monitor `SslHandler.handshakeFuture()` and allow business data according to security/auth state only after handshake succeeds.
5. Enforce timeouts, handshake failure handling, and proper cleanup; guard against clients interleaving invalid plaintext/TLS bytes.

**Do not remove `SslHandler` mid-connection to “fall back to plaintext” on a standard TLS connection.** Ending TLS, `close_notify`, and TCP lifecycle must obey the designed protocol/security rules. Unless a standard upgrade requirement exists, **initializing TLS from the start** is safer.

## 11. Modifications from Other Threads and Race Conditions

On a typical child channel, inbound callbacks execute on the context's executor, usually the I/O `EventLoop`. When all phase-transition decisions run on that same event loop, ordering is straightforward to reason about.

However, admin threads, worker pools, or callbacks from HTTP/DB clients may want to toggle a handler on a connection. Distinguish **pipeline APIs supporting cross-thread calls** from **business state ordering that the application must guarantee**.

Example: adding an audit handler to an active channel:

~~~java
// Code running on an admin thread; channel is managed by the application.
// Dispatch the change onto the channel's own EventLoop to serialize it.
channel.eventLoop().execute(() -> {
    if (!channel.isActive()) {
        return;
    }

    ChannelPipeline p = channel.pipeline();
    if (p.context("commands") != null &&
        p.context("audit") == null) {
        p.addBefore("commands", "audit", new AuditHandler());
    }
});
~~~

This snippet assumes `AuditHandler` exists and `channel` is still registered to its event loop when submitted. During shutdown, the executor may reject tasks; the application must handle rejection properly. Do not put blocking work inside the lambda just because it runs on the event loop.

### Why Not Call remove() Blindly at Any Time?

If two tasks both attempt to remove `"audit"`, the first succeeds and the second throws an exception because the handler is gone. A good pattern is:

~~~java
channel.eventLoop().execute(() -> {
    ChannelPipeline p = channel.pipeline();
    if (p.context("audit") != null) {
        p.remove("audit");
    }
});
~~~

Checking and mutating on the same event loop is manageable when **all related mutations are serialized there**. If other executors concurrently modify the pipeline or state, additional coordination is required; do not assume check-then-act is globally atomic across threads.

### When Handlers Run on a Different EventExecutorGroup

Netty supports:

~~~java
pipeline.addLast(
    businessExecutors, "business", new BlockingBusinessHandler());
~~~

The business handler's callbacks can run on a dedicated executor rather than the I/O event loop. If this handler itself decides to remove/install other handlers, clearly define **which executor owns state transitions**, ordering of in-flight events, and access to shared state. Never assume all handlers in a pipeline run on the same thread merely because they belong to the same `Channel`.

The goal remains keeping I/O on the event loop **unblocked**; offload blocking JDBC/HTTP or CPU-heavy logic to a properly bounded executor without creating unbounded queues.

## 12. Message Ownership When Removing a Handler

Every inbound handler must make a clear choice for each message:

- **Consume:** process, do not forward, and release if owning a reference-counted object.
- **Forward:** call `ctx.fireChannelRead(msg)` **exactly once** and hand off responsibility downstream.
- **Retain for async processing:** copy to an immutable object or `retain()` before the callback ends, followed by a matching `release()`.

Example of a handler that observes and then removes itself:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    inspectWithoutRetaining(msg);
    ctx.fireChannelRead(msg);
    ctx.pipeline().remove(this);
}
~~~

`inspectWithoutRetaining()` is an illustrative function that only reads the message while the callback still owns access. It does not store `msg` in a map or worker. If the handler needs to process a `ByteBuf` after the callback, establish explicit ownership.

With `SimpleChannelInboundHandler<ByteBuf>`, default `autoRelease=true` releases the inbound message after `channelRead0()` finishes. If forwarding that `ByteBuf` itself, `retain()` properly or disable auto-release and manage it manually; otherwise downstream may receive a freed buffer.

### handlerRemoved() Does Not Release All Buffers Automatically

If a handler handed a `ByteBuf` to a worker via `retainedDuplicate()`, removing the handler **does not** decrement the refcount of the buffer owned by the worker. The worker must release its buffer in `finally`. The handler must also clean up any buffers it holds privately inside `handlerRemoved()` or upon state cancellation.

To prevent double-release, designate **one owner** for each reference: the pipeline, a stateful handler, a worker task, or an outbound caller.

## 13. handlerRemoved, channelInactive, and closeFuture Differ

These three signals occur at different times with different meanings:

| Signal | When relevant | Example action |
| --- | --- | --- |
| `handlerRemoved(ctx)` | Handler leaves pipeline via `remove()`, `replace()`, or teardown | Stop tasks/timers/metrics private to **the handler** |
| `channelInactive(ctx)` | Channel leaves active state; pipeline event | Clean up connection-bound session, handle outstanding requests |
| `channel.closeFuture()` | Channel reports close completion | Supervisor updates active connection registry, knows connection ended |

If you replace `"handshake"` with `"commands"` on an active connection, **the channel is not closed**; `closeFuture()` has not completed. Handshake's `handlerRemoved()` runs due to a structural change, not a client disconnect.

Do not decrement an active-connection gauge every time a handler is removed; a single connection can swap handlers multiple times. Similarly, if cleaning up the same session in both `handlerRemoved()` and `channelInactive()`, make cleanup idempotent or assign clear ownership so it does not run twice.

## 14. Testing Dynamic Pipelines with EmbeddedChannel

`EmbeddedChannel` lets you exercise a pipeline in memory without binding ports or opening TCP sockets. It is well suited to verifying:

- Which handlers are added, replaced, or removed at each stage.
- That fragmented data still passes cleanly through frame decoders.
- Response order during handshake and after session upgrade.
- That temporary handlers see only the expected message count.
- That outbound `ByteBuf`s and reference-counted messages are released when owned by the test.

The following example uses `DynamicPipelineServer.installPipeline(...)` from earlier:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;

public final class DynamicPipelineCheck {

    private static void expectText(
            EmbeddedChannel channel, String expected) {
        ByteBuf buf = channel.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing: " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected=" + expected + ", actual=" + actual);
            }
        } finally {
            buf.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel();
        DynamicPipelineServer.installPipeline(ch.pipeline());

        try {
            // TCP data can be split across multiple reads.
            ch.writeInbound(Unpooled.copiedBuffer(
                "HE", StandardCharsets.UTF_8));

            if (ch.readOutbound() != null) {
                throw new AssertionError("Responded before full HELLO");
            }

            // HELLO completes, followed by PING in the same byte batch.
            ch.writeInbound(Unpooled.copiedBuffer(
                "LLO\nPING\n", StandardCharsets.UTF_8));

            expectText(ch, "WELCOME\n");
            expectText(ch, "PONG\n");

            if (ch.pipeline().context("handshake") != null ||
                ch.pipeline().context("commands") == null ||
                ch.pipeline().context("firstCommandProbe") != null ||
                ch.pipeline().context("idle") == null) {
                throw new AssertionError("Unexpected pipeline state");
            }

            // After probe removes itself, commands continue working.
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));
            expectText(ch, "PONG\n");

            // QUIT produces final response and requests close.
            ch.writeInbound(Unpooled.copiedBuffer(
                "QUIT\n", StandardCharsets.UTF_8));
            expectText(ch, "BYE\n");
            ch.runPendingTasks();

            if (!ch.closeFuture().isDone()) {
                throw new AssertionError("Channel should be closed");
            }

            System.out.println("PASS: dynamic handler lifecycle");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

The test does not depend on how many `channelRead()` calls real TCP would emit; it intentionally splits and coalesces inputs to verify framing logic. However, **`EmbeddedChannel` does not verify** TLS handshakes with peers, kernel TCP, event-loop lag under load, or real concurrent mutations. Those require integration/load tests with real sockets and executors.

### Recommended Test Matrix

| Test case | Invariant to verify |
| --- | --- |
| Client sends `PING` before `HELLO` | Handshake rejects and closes per protocol |
| Client sends valid `HELLO` | Handler replaced once; responds `WELCOME` |
| `HELLO\nPING\n` in one inbound write | `HELLO` consumed by handshake; `PING` reaches new handler |
| `HE` then `LLO\n` | No premature response before complete frame |
| Two clients connect to same server | Only the handshaken channel mutates its pipeline |
| Probe added before command | Only receives/forwards first command, then removes itself |
| `replace()` with missing handler | Error handled or checked beforehand; no silent assumptions |
| Codec holds partial bytes on removal | No silent byte loss or misparsing |
| Admin task requests removal during close | No crash, no operations on stale context |
| ByteBuf retained for worker | Balanced reference counting on replace/close/cancel |
| Runtime TLS enablement or frame swap | Clean upgrade boundary without mixing ciphertext/plaintext |

## 15. Diagnosing Dynamic Pipelines in Real Systems

When a message “disappears” after a phase transition, instead of turning on unbounded logging, trace:

1. **Current pipeline:** `channel.pipeline().names()` at observation time; any duplicate names or missing decoders/encoders?
2. **Inbound events:** does the message enter as `ByteBuf`, `String`, or DTO? Which handler consumes, which forwards?
3. **Outbound call sites:** from which handler's `ctx` is write called? Are required encoders located toward HEAD?
4. **Lifecycle callbacks:** have `handlerAdded()`/`handlerRemoved()` actually fired? Did mutations happen off-event-loop or on another executor?
5. **ByteBuf and decoders:** any partial cumulation, `refCnt() == 0`, or unbalanced retain/release?
6. **Business ordering:** after which command did the pipeline switch state; did any async callback return late?
7. **Load and backpressure:** business executor queue, `Channel.isWritable()`, slow-reading clients, event-loop lag, and memory allocation.
8. **Channel lifecycle:** is channel still `isActive()`, has `channelInactive` fired, or has `closeFuture()` completed?

In production, aggregate metrics by handler/phase type and transition reason; avoid putting per-`channel.id()` labels on metrics to prevent cardinality explosion. Request/transition logs may include connection IDs at controlled rates, never sensitive payloads or full `ByteBuf` dumps.

## 16. Common Mistakes When Modifying Pipelines

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Adding a handler after `BusinessHandler` while business calls `ctx.writeAndFlush` | Outbound may skip the new encoder | Understand outbound direction from context and place encoders properly |
| Replacing a handler and unconditionally re-emitting old raw message | Duplicate processing or protocol error | Clearly define which phase owns the current message |
| Calling `remove()` before forwarding inbound `ByteBuf` without managing ownership | Data loss, leak, or use-after-release | Specify consume/forward/retain explicitly |
| Using auto-releasing `SimpleChannelInboundHandler<ByteBuf>` and forwarding without retain | Downstream can receive refcount 0 | Retain or manage ownership properly |
| Removing frame decoder with partial bytes pending | Remaining bytes misinterpreted | Switch phases at frame boundaries and test cumulation |
| Installing `SslHandler` after plaintext decoders on TLS upgrade | TLS bytes parsed as plaintext | Place TLS properly and control handshake |
| Adding handler with duplicate name | Pipeline throws exception | Use stable names and check presence |
| Sharing one stateful handler instance across multiple child channels | Corrupted state and race bugs | Create per-channel instances or design true `@Sharable` |
| Assuming `handlerRemoved()` means client disconnected | Wrong active-connection count or premature cleanup | Separate handler lifecycle from channel lifecycle |
| Mutating pipeline from uncoordinated executors | Nondeterministic transition order | Serialize mutations on state-owning executor |
| Running blocking JDBC/HTTP in lifecycle handlers | Stalls event loop | Keep cleanup lightweight; offload heavy work with bounded queues |
| Removing rate-limit handler under overload without a policy | Allows traffic above capacity | Keep admission control/backpressure at proper layer |
| Testing only with `EmbeddedChannel` | Does not prove real socket/TLS/load behavior | Add integration and load tests |

## 17. Applied Exercises

**Scenario:** A Netty gateway supports a line-based protocol with two phases: `HELLO` followed by `PING/QUIT` commands. Some clients send `HELLO\nPING\n` in one TCP segment. The system also needs TLS upgrade support for a subset of connections and tracking of the first message after login.

**Question 1.** Why shouldn't you just call `pipeline.addLast(new CommandHandler())` while keeping `HandshakeHandler`?

**Hint:** Both handlers would participate in inbound and share message-handling responsibility, easily causing wrong consume/forward behavior. Once handshake finishes, `replace()` expresses the state transition cleanly.

**Question 2.** With `HELLO\nPING\n` in a single TCP read, how do you ensure `PING` reaches the new handler?

**Hint:** Use a frame decoder to emit independent messages, complete the transition synchronously while processing `HELLO`; never rely on `channelRead()` count or TCP segments to separate phases.

**Question 3.** What must the handler observing the first message do so it does not lose the message?

**Hint:** Use an inbound adapter, call `fireChannelRead(msg)` once, then `remove(this)`; if keeping a `ByteBuf` for later work, manage reference counting.

**Question 4.** When is `handlerRemoved()` invoked, and should you decrement the active TCP connection count on every callback?

**Hint:** It corresponds to the handler leaving the pipeline. The connection may still be active; use `channelInactive()`/`closeFuture()` for connection lifecycle.

**Question 5.** If TLS must be enabled after a plaintext command, can you just add `SslHandler` to the end of the pipeline and consider it done?

**Hint:** No. You need a clear upgrade protocol, clean byte boundary, SSL positioned before plaintext decoders, handshake future monitoring, deadlines, and error handling.

**Question 6.** A worker pool is processing a `ByteBuf` retained with `retain()`, while the original handler gets replaced. Who releases it?

**Hint:** The worker owns the retained reference and must release it upon completion/cancellation; `replace()` does not alter that ownership.

**Question 7.** Should an admin thread call `pipeline.remove("audit")` while an event loop thread is adding the same name?

**Hint:** Serialize state transitions on a single executor and check presence. Pipeline thread-safety for structure mutation does not automatically enforce application-level ordering.

### Checklist Before Modifying a Live Pipeline

- [ ] Identify whether the handler processes inbound/outbound and trace event direction through the add/replace/remove position.
- [ ] Identify which phase owns the current message, and whether it is forwarded or consumed.
- [ ] Assign stable handler names and check presence before add/replace/remove.
- [ ] Execute phase transitions on the appropriate executor to avoid racing with async callbacks.
- [ ] Never remove a decoder/SSL mid-message or before a TLS handshake finishes.
- [ ] Clearly manage ownership of `ByteBuf`, timers, and tasks inside `handlerRemoved()`.
- [ ] Do not confuse handler lifecycle callbacks with `channelInactive()`/`closeFuture()`.
- [ ] Avoid blocking work on the event loop; maintain queue limits and backpressure.
- [ ] Test phase/framing with `EmbeddedChannel`; add socket/TLS integration tests when needed.

**Key takeaway:** `ChannelPipeline` is a **processing structure that can evolve during each Channel's lifecycle**. `add...()` installs new capabilities, `replace()` expresses responsibility handoff, and `remove()` ends a handler's role. Modifying a pipeline properly is more than calling APIs: it requires understanding **event direction, message ownership, bytes buffered by decoders, execution order, and channel lifecycle**. When all of these are controlled, Netty can upgrade sessions and change connection behavior without dropping messages, leaking `ByteBuf`s, or stalling the EventLoop.
