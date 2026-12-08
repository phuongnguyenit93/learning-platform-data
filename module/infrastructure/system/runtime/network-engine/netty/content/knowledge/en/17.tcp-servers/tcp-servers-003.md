# Sending a Greeting and Initializing Connection State

When a TCP server accepts a new client, Netty creates a **child Channel** representing that connection. This is the right moment to initialize per-connection state, prepare necessary metadata, and send a greeting according to the application protocol. Done properly at the lifecycle event, the server ensures every connection has explicit state, the greeting is sent in the right order, and resources are cleaned up when the connection ends.

In Netty, the event commonly used to kick off this work is `channelActive`. It signals that the Channel is active at the transport layer; for a TCP server, the child Channel's handler receives this event after the socket is accepted and the connection is ready. The handler can store state in `Channel.attr`, then call `writeAndFlush` to send the greeting. When the connection closes, `channelInactive` is the proper place to record session termination and remove state attached to the Channel.

This lesson belongs to the **TCP server** chapter in module `RUNTIME_NETWORK_ENGINE_NETTY`. The module focuses on building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The lesson focuses on **sending a greeting and initializing connection state**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the server listener Channel from child Channels representing individual TCP clients.
2. Explain the roles of `channelRegistered`, `channelActive`, `channelInactive`, and `channelUnregistered`.
3. Initialize per-connection state in `channelActive`.
4. Store state with `AttributeKey`/`Channel.attr` and understand data lifetime.
5. Send a greeting with `writeAndFlush`, handle `ChannelFuture`, and close the Channel when writes fail.
6. Order the pipeline properly so the greeting String passes through the encoder before reaching the socket.
7. Understand that outbound events traverse backward through the pipeline and choose the right `ChannelHandlerContext` when writing.
8. Keep mutable connection state on the Channel's EventLoop, avoiding races when accessed by other threads.
9. Clean up state in `channelInactive` and avoid holding ByteBuf/resources beyond the connection lifetime.
10. Handle cases where the greeting must wait for the TLS handshake.
11. Test greeting, state isolation, and cleanup using `EmbeddedChannel`.

**Prerequisites:** Basic Java, `ServerBootstrap`, `EventLoopGroup`, `ChannelPipeline`, inbound/outbound handlers, and `ChannelFuture`. Examples use Netty 4.x and JUnit 5.

## 2. Server Listener and Child Channels

A TCP server typically has two different groups of Channels:

- **Server Channel** (parent/listener): binds an address and port, receives new connection requests.
- **Child Channel**: represents a specific TCP connection after the server accepts a client.

~~~mermaid
flowchart TD
    ClientA["TCP client A"] --> Listener["Server Channel<br/>bind host:port"]
    ClientB["TCP client B"] --> Listener
    Listener --> ChildA["Child Channel A<br/>EventLoop + Pipeline A"]
    Listener --> ChildB["Child Channel B<br/>EventLoop + Pipeline B"]
    ChildA --> StateA["ConnectionState A"]
    ChildB --> StateB["ConnectionState B"]
~~~

In `ServerBootstrap`, `childHandler` configures the pipeline for each child Channel. Therefore, greetings and session state are normally installed in the child Channel's handlers, not the parent listener's handlers.

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Separate pipeline for each accepted TCP connection.
        }
    });
~~~

`ChannelInitializer` is used by Netty to configure the pipeline for a new Channel. Each child Channel has its own pipeline, so a separate handler instance can be created for each connection if the handler holds local state.

### 2.1. Do Not Store Client State in a Shared Field

Incorrect example:

~~~java
final class BadConnectionHandler extends ChannelInboundHandlerAdapter {
    private String currentClientId;

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        currentClientId = ctx.channel().id().asLongText();
    }
}
~~~

If this handler is shared across multiple Channels, one client's `currentClientId` value can overwrite another's. Even when a separate handler instance is created per Channel, using a handler field ties state lifecycle to the handler instance lifecycle. For connection-scoped state, `Channel.attr` expresses that relationship more clearly.

**Do not annotate a handler with `@Sharable` if it has mutable per-connection fields.** A sharable handler must be safe when invoked concurrently by multiple Channels; never place per-client session state in fields of a shared handler.

## 3. Lifecycle Events to Know

A TCP child Channel goes through a sequence of lifecycle events. Exact ordering may depend on transport and registration state, but the following meanings must be distinguished:

| Event | Meaning | Use for greeting/state? |
| --- | --- | --- |
| `channelRegistered` | Channel is registered with an EventLoop | Usually not the time to send a greeting; socket may not be active yet |
| `channelActive` | Channel is active at the transport layer | Common point to initialize connection state and start the protocol |
| `channelRead` | Inbound data available | Process request/message after framing/decoding |
| `channelWritabilityChanged` | Writable status changed according to outbound watermarks | Throttle producer/backpressure |
| `channelInactive` | Channel is no longer active | End session, clean up state |
| `channelUnregistered` | Channel is no longer registered with the EventLoop | Registration lifecycle ends; not a substitute for cleanup logic |

### 3.1. Why Not Send the Greeting in channelRegistered?

`channelRegistered` signals that the Channel has been attached to an EventLoop. It does not mean the socket is active and ready to transmit application data. For TCP, `channelActive` is the more appropriate signal to begin communication.

### 3.2. channelActive Does Not Mean TLS Handshake Is Complete

When using TLS, the TCP socket may become active before the TLS handshake finishes. Sending a plaintext greeting or application data before the handshake may cause the pipeline to encrypt/buffer it in a way inconsistent with the intended protocol. With TLS, wait for `SslHandler.handshakeFuture()` to succeed before sending the application greeting; Section 12 shows how.

### 3.3. channelInactive Is the Connection Termination Boundary

When the peer closes the connection or the server actively closes, the Channel emits `channelInactive` if it was previously active. This is the moment to record session duration, request counts, termination reason if any, and remove state attached to the Channel. `channelUnregistered` may arrive afterward; do not rely on it to keep state alive for an already inactive connection.

## 4. Storing Per-Connection State with Channel.attr

Netty provides `AttributeKey<T>` and `Channel.attr(key)` to attach a value to each Channel. The key should be declared `static final`, while values are created separately per connection.

~~~java
import io.netty.util.AttributeKey;

static final AttributeKey<ConnectionState> CONNECTION_STATE =
    AttributeKey.valueOf("runtime.netty.connectionState");
~~~

Each Channel has an attribute map. The same key is used across multiple Channels, yet each Channel's value is independent:

~~~text
AttributeKey CONNECTION_STATE (one shared key)
       |
       +---- Channel A.attr(key) -> ConnectionState A
       |
       +---- Channel B.attr(key) -> ConnectionState B
       |
       +---- Channel C.attr(key) -> ConnectionState C
~~~

### 4.1. A Small ConnectionState

~~~java
final class ConnectionState {
    final long connectionId;
    final long openedAtNanos;

    long lastActivityNanos;
    long requestsReceived;

    boolean greetingQueued;
    boolean greetingWriteSucceeded;

    ConnectionState(long connectionId, long nowNanos) {
        this.connectionId = connectionId;
        this.openedAtNanos = nowNanos;
        this.lastActivityNanos = nowNanos;
    }
}
~~~

In the example:

- `connectionId` is an internal ID for correlation/logging; it is **not a credential** and does not authenticate the client.
- `openedAtNanos` uses a monotonic clock to compute duration.
- `lastActivityNanos` and `requestsReceived` are per-connection metrics.
- `greetingQueued` prevents sending duplicate greetings.
- `greetingWriteSucceeded` records the local write result.

Use `System.nanoTime()` to measure duration because a monotonic clock is immune to system wall-clock adjustments. If timestamps are needed for logs, store `Instant.now()` additionally; do not use a wall clock to measure elapsed time.

### 4.2. AttributeKey Must Be Created Once

Do not create a new key on every request:

~~~java
// Avoid: dynamically creating a key per message.
AttributeKey<ConnectionState> key =
    AttributeKey.valueOf("connection-" + requestId);
~~~

Use a single `static final AttributeKey` for the state type and a separate value per Channel. This avoids unnecessary dynamic key creation and keeps the attribute schema controllable.

### 4.3. Channel.attr Does Not Automatically Make Mutable Objects Thread-Safe

The attribute map attaches data to a Channel; that **does not make fields inside ConnectionState automatically safe when mutated concurrently by multiple threads**. A simple convention is:

- A Channel's handlers process events sequentially on the EventLoop bound to the Channel.
- Mutable state is only read/written on that EventLoop.
- If an external thread needs to mutate state or issue commands, dispatch the work onto the EventLoop via `ctx.executor().execute(...)`.
- If metrics need to be shared externally, export immutable snapshots or use appropriate synchronization/atomics.

Do not place a `ByteBuf` inside ConnectionState without clear need and ownership; a buffer held long-term in an attribute can keep memory alive longer than necessary.

## 5. Sending the Greeting in channelActive

A handler can create state and then send a greeting to the client:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;

import java.util.concurrent.atomic.AtomicLong;

final class GreetingHandler extends ChannelInboundHandlerAdapter {

    private static final AtomicLong NEXT_ID = new AtomicLong();

    static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("runtime.netty.connectionState");

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        ConnectionState state = ctx.channel().attr(STATE_KEY).get();

        if (state == null) {
            state = new ConnectionState(
                NEXT_ID.incrementAndGet(),
                System.nanoTime());
            ctx.channel().attr(STATE_KEY).set(state);
        }

        if (!state.greetingQueued) {
            state.greetingQueued = true;

            ConnectionState capturedState = state;
            ctx.writeAndFlush(
                    "WELCOME " + state.connectionId + "\r\n")
                .addListener((ChannelFutureListener) future -> {
                    capturedState.greetingWriteSucceeded =
                        future.isSuccess();

                    if (!future.isSuccess()) {
                        // Can record metric/filtered cause log.
                        ctx.close();
                    }
                });
        }

        // Downstream handlers receive channelActive after state is ready
        // and the greeting has been queued into the outbound pipeline.
        ctx.fireChannelActive();
    }
}
~~~

### 5.1. Why Initialize State Before Sending?

The order is intentional:

1. Read the attribute to see if state already exists.
2. Create state if absent.
3. Mark that the greeting has been placed into the outbound pipeline.
4. Call `writeAndFlush`.
5. Register a listener to handle the write result.
6. Propagate `channelActive` to downstream handlers.

Thus, downstream handlers receiving the lifecycle event can read the initialized state. The `greetingQueued` flag also prevents the handler from enqueueing the greeting again if logic is re-invoked in a special scenario or a test replays events.

### 5.2. What Does WriteFuture Report?

`writeAndFlush` returns a `ChannelFuture`. When the future succeeds, the write operation has completed per Netty/transport's local contract. That **does not prove the client application has read or processed the greeting**. If the protocol needs confirmation that the client received and is ready, define an application-layer ACK message.

### 5.3. Do Not Call sync/await Inside the EventLoop

Do not write:

~~~java
ctx.writeAndFlush("WELCOME\r\n").sync();
~~~

`channelActive` runs on the EventLoop. Calling `sync()`/`await()` here can block the EventLoop, delay processing of other Channels bound to the same loop, and risk deadlock. Use listeners to handle success/failure asynchronously.

## 6. Outbound Pipeline Flows Backward

Pipeline handler order:

~~~text
HEAD
  |
  v
LineBasedFrameDecoder
StringDecoder
StringEncoder
GreetingHandler
CommandHandler
ProtocolErrorHandler
  |
TAIL
~~~

Inbound events flow from HEAD to TAIL. Outbound writes flow from the current context backward toward HEAD:

~~~mermaid
flowchart TD
    App["GreetingHandler / CommandHandler"] --> Enc["StringEncoder"]
    Enc --> Frame["Preceding outbound handlers"]
    Frame --> Socket["Socket transport"]
~~~

In the pipeline above, `StringEncoder` sits **before** `GreetingHandler`. When GreetingHandler calls `ctx.writeAndFlush(String)`, outbound traversal moves toward HEAD and hits StringEncoder to convert the String into a ByteBuf.

If the encoder were placed after GreetingHandler, `ctx.writeAndFlush` called from GreetingHandler's context would not travel backward through that encoder. This is a common reason an outbound String fails to get encoded as expected.

### 6.1. Where Do ctx.write and channel.write Start?

- `ctx.write(msg)` starts outbound traversal from the current handler context, moving toward HEAD.
- `ctx.channel().write(msg)` starts from the end of the pipeline (TAIL), moving backward toward HEAD.
- `ctx.writeAndFlush(msg)` combines write and flush from the current context.
- `channel.writeAndFlush(msg)` starts from the Channel pipeline.

Choosing the right API controls which handlers are traversed. In the GreetingHandler example, the encoder is before the handler, so `ctx.writeAndFlush` is the appropriate choice.

## 7. Complete TCP Server Pipeline

We use a simple line protocol:

- Client connects.
- Server sends `WELCOME <connectionId>\r\n`.
- Client sends `PING\r\n`.
- Server replies `PONG\r\n`.
- Client sends `QUIT\r\n`.
- Server replies `BYE\r\n` and then closes the Channel.

The pipeline uses `LineBasedFrameDecoder` to split lines, `StringDecoder` to decode inbound bytes, and `StringEncoder` to encode outbound Strings.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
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
import java.util.concurrent.atomic.AtomicLong;

public final class GreetingTcpServer {

    static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("runtime.netty.connectionState");

    private static final AtomicLong NEXT_ID = new AtomicLong();

    static final class ConnectionState {
        final long connectionId;
        final long openedAtNanos;

        long lastActivityNanos;
        long requestsReceived;
        boolean greetingQueued;
        boolean greetingWriteSucceeded;

        ConnectionState(long connectionId, long nowNanos) {
            this.connectionId = connectionId;
            this.openedAtNanos = nowNanos;
            this.lastActivityNanos = nowNanos;
        }
    }

    static final class GreetingHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ConnectionState state =
                ctx.channel().attr(STATE_KEY).get();

            if (state == null) {
                state = new ConnectionState(
                    NEXT_ID.incrementAndGet(),
                    System.nanoTime());
                ctx.channel().attr(STATE_KEY).set(state);
            }

            if (!state.greetingQueued) {
                state.greetingQueued = true;
                ConnectionState captured = state;

                ctx.writeAndFlush(
                        "WELCOME " + state.connectionId + "\r\n")
                    .addListener((ChannelFutureListener) future -> {
                        captured.greetingWriteSucceeded =
                            future.isSuccess();

                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
            }

            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Let downstream handlers observe the event before removing state.
            ctx.fireChannelInactive();

            ConnectionState state =
                ctx.channel().attr(STATE_KEY).getAndSet(null);

            if (state != null) {
                long lifetimeNanos =
                    System.nanoTime() - state.openedAtNanos;

                // Record metrics: requestsReceived, lifetimeNanos,
                // greetingWriteSucceeded. Do not log payloads/secrets.
            }
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            ConnectionState state =
                ctx.channel().attr(STATE_KEY).get();

            if (state == null) {
                // Missing state means lifecycle is not ready.
                ctx.close();
                return;
            }

            state.lastActivityNanos = System.nanoTime();
            state.requestsReceived++;

            String command = line.trim();

            if ("PING".equalsIgnoreCase(command)) {
                ctx.writeAndFlush("PONG\r\n");
            } else if ("QUIT".equalsIgnoreCase(command)) {
                ctx.writeAndFlush("BYE\r\n")
                    .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush("ERR unknown command\r\n");
            }
        }
    }

    static final class ProtocolErrorHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Classify/record bounded metrics in real applications.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("lineFrame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("stringDecoder",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("greeting",
                                new GreetingHandler())
                            .addLast("commands",
                                new CommandHandler())
                            .addLast("errors",
                                new ProtocolErrorHandler());
                    }
                });

            // Wait for bind on the main thread, not an EventLoop.
            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync()
                .channel();

            System.out.println(
                "Greeting TCP server listening on 127.0.0.1:9000");

            server.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.1. Path of a Connection

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server listener
    participant H as GreetingHandler
    participant A as Channel attributes
    participant B as CommandHandler

    C->>S: TCP connect
    S->>H: child Channel channelActive
    H->>A: create ConnectionState
    H->>C: WELCOME id
    H->>B: fireChannelActive
    C->>B: PING
    B->>A: read state, increment request count
    B->>C: PONG
    C->>B: QUIT
    B->>C: BYE
    B->>S: close Channel
    S->>A: channelInactive, clear state
~~~

### 7.2. Why Place GreetingHandler Before CommandHandler?

Inbound events flow from HEAD to TAIL, so GreetingHandler receives `channelActive` before CommandHandler. It initializes state and queues the greeting outbound before propagating the active event. When CommandHandler later receives events or requests, the state already exists.

Outbound events travel in reverse. From either GreetingHandler or CommandHandler, writes pass through `StringEncoder` located upstream before reaching the transport.

### 7.3. Limitations of the Line Protocol Example

The example uses `LineBasedFrameDecoder(1024, true, true)` to cap a line at 1024 bytes and strip delimiters. `StringDecoder` demonstrates UTF-8 conveniently; production protocols requiring strict malformed UTF-8 rejection should use a decoder configured with `CodingErrorAction.REPORT`. The server also needs idle timeouts, connection/request limits, and backpressure under real load.

## 8. Initializing State Exactly Once

`channelActive` normally fires once in a Channel's lifecycle. Still, handlers should be idempotent in case they are reused, tests replay events, or multiple components participate in initialization.

One way is checking the attribute before creating:

~~~java
ConnectionState state = channel.attr(STATE_KEY).get();

if (state == null) {
    state = new ConnectionState(nextId(), System.nanoTime());
    channel.attr(STATE_KEY).set(state);
}
~~~

Another option is `Attribute.setIfAbsent`:

~~~java
ConnectionState candidate =
    new ConnectionState(nextId(), System.nanoTime());

ConnectionState existing =
    channel.attr(STATE_KEY).setIfAbsent(candidate);

ConnectionState state =
    existing == null ? candidate : existing;
~~~

`setIfAbsent` returns the old value if already present; otherwise it sets `candidate` and returns `null`. Note that `candidate` may be instantiated and discarded under a race; in normal per-Channel EventLoop designs, handler initialization is sequential, but this API is helpful when multiple sources may initialize the same attribute.

**Do not create multiple disparate states for the same connection** because each handler thinks it owns a separate session. Have one key, one lifecycle owner, and one update convention.

## 9. State Belonging to the Channel vs. Belonging to the Handler

There are two common approaches:

| Storage approach | Advantages | Risks/limitations |
| --- | --- | --- |
| Field in a handler instance dedicated per Channel | Concise code, state close to processing logic | Easy to accidentally share handler; cleanup depends on handler instance |
| `Channel.attr` | State tied directly to Channel, accessible across multiple handlers | Requires managing types/keys and thread confinement |
| External map keyed by ChannelId | Easy integration with centralized management | Must clean up map on all inactive/close paths; easy to leak keys/values |
| Session store keyed by user ID | Fits authenticated business logic | One user may have multiple Channels; needs multi-session policy |

For connection-level state needed by multiple handlers in the pipeline, `Channel.attr` is usually the clearest option. For business state such as user profile, permissions, or authenticated sessions, use an appropriate service/session store and only keep the needed reference/ID in the Channel attribute.

### 9.1. Do Not Equate Connection State with Authenticated Session

An active TCP connection only proves the socket is connected. It **does not prove the client has logged in or is authorized to perform business actions**. Two phases can be modeled:

~~~text
CONNECTED
   |
   v
GREETING_SENT
   |
   v
AUTHENTICATING
   |
   +---- failure ----> CLOSING
   |
   v
AUTHENTICATED
   |
   v
CLOSING
~~~

Do not populate trusted user ID, roles, or access permissions into state before authentication succeeds. A server-generated connection ID is merely correlation metadata, not an identity.

## 10. EventLoop Confinement and Accessing State from Other Threads

Netty guarantees that events for a Channel are processed sequentially on that Channel's EventLoop in the standard model. Therefore, mutable fields like `requestsReceived` can be updated directly in the handler if all accesses stay on the EventLoop.

If an external worker thread needs to update state, submit the work back to the right executor:

~~~java
ctx.executor().execute(() -> {
    ConnectionState state =
        ctx.channel().attr(STATE_KEY).get();

    if (state != null && ctx.channel().isActive()) {
        state.lastActivityNanos = System.nanoTime();
        ctx.writeAndFlush("ASYNC-RESULT\r\n");
    }
});
~~~

Do not read and mutate mutable fields from arbitrary thread pools. If a metrics thread needs to read them, produce an immutable snapshot on the EventLoop or use appropriate counters/atomics.

### 10.1. Avoid Holding State After the Channel Closes

Async tasks can run after the Channel has become inactive. Before writing a response, check that the Channel is still active and handle stale results:

~~~java
ctx.executor().execute(() -> {
    if (!ctx.channel().isActive()) {
        return;
    }

    ConnectionState state =
        ctx.channel().attr(STATE_KEY).get();

    if (state == null) {
        return;
    }

    ctx.writeAndFlush("RESULT\r\n");
});
~~~

For tasks holding their own resources (retained ByteBuf, file handle, DB cursor), checking Channel active **does not replace cleanup**. The task must still free resources it owns when canceled, timed out, or when no recipient remains.

## 11. Cleaning Up State in channelInactive

The handler can record metrics and remove the attribute:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    ctx.fireChannelInactive();

    ConnectionState state =
        ctx.channel().attr(STATE_KEY).getAndSet(null);

    if (state != null) {
        long durationNanos =
            System.nanoTime() - state.openedAtNanos;

        // Record metrics:
        // connection lifetime, requestsReceived,
        // greetingWriteSucceeded.
    }
}
~~~

`getAndSet(null)` retrieves the current state and clears the attribute in one operation. Calling cleanup again when state is absent produces no extra side effects. In the example, `fireChannelInactive` is called before clearing so downstream handlers can still synchronously observe the state during the inactive callback.

### 11.1. What Needs Cleanup?

- Attributes holding connection state.
- Timers/scheduled tasks bound to the connection.
- Subscriptions/listeners registered by the connection.
- Pending request queues and tasks needing cancel/drain.
- Retained ByteBufs or reference-counted resources held by the application.
- Entries in external registries if the application registered the Channel.

Do not merely close the socket and assume all application state vanishes automatically. In particular, Netty cannot release a `ByteBuf` on your behalf if your code retained and stored it in a custom collection.

### 11.2. Should Cleanup Live in channelUnregistered?

Normally, connection-bound session cleanup should happen in `channelInactive` because it indicates the Channel is no longer active. `channelUnregistered` signals the end of EventLoop registration lifecycle and can be useful for registration-dependent resources. If the application must handle Channels that never became active, add idempotent cleanup at the appropriate lifecycle point rather than moving all cleanup into a single event.

## 12. Sending the Greeting After TLS Handshake

In a TLS pipeline, `SslHandler` is usually placed before the frame decoder and application codecs:

~~~text
Inbound:
Socket ciphertext
  -> SslHandler decrypt
  -> frame decoder
  -> String decoder
  -> greeting/business handlers

Outbound:
Greeting/business handlers
  -> String encoder
  -> frame encoder
  -> SslHandler encrypt
  -> Socket ciphertext
~~~

`channelActive` is still an event of the TCP Channel; it can occur before the TLS handshake completes. If the greeting is application plaintext that must be protected by TLS, wait for `handshakeFuture` to succeed:

~~~java
import io.netty.handler.ssl.SslHandler;

private void startGreeting(
        ChannelHandlerContext ctx, ConnectionState state) {

    SslHandler sslHandler =
        ctx.pipeline().get(SslHandler.class);

    if (sslHandler == null) {
        sendGreeting(ctx, state);
        return;
    }

    sslHandler.handshakeFuture().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
            return;
        }

        // Dispatch callback back to the Channel's EventLoop.
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                sendGreeting(ctx, state);
            }
        });
    });
}
~~~

`sendGreeting` still needs to check `greetingQueued` and Channel active, just like the earlier handler. If the handshake fails, close the connection and clean up state via lifecycle.

**Do not only delay the greeting while neglecting other application writes.** Business handlers must also wait for TLS/protocol negotiation readiness before sending application data. If downstream writes data in `channelActive` before the handshake, it may be buffered by SslHandler and encrypted once the handshake completes according to pipeline mechanics; however, the protocol should still maintain an explicit readiness state to enforce ordering and policy.

## 13. Greeting Failure, Close, and Backpressure

The greeting is usually small, yet it is still an outbound write. It can fail because the Channel closed, the transport errored, or the outbound buffer ran into issues. Always observe the `ChannelFuture` if subsequent steps depend on the write result.

~~~java
ChannelFuture future =
    ctx.writeAndFlush("WELCOME\r\n");

future.addListener(result -> {
    if (result.isSuccess()) {
        // Greeting was written per local transport contract.
    } else {
        // Record metric/filtered error and close Channel.
        ctx.close();
    }
});
~~~

Do not mark state as "successfully sent" before the future succeeds. States can be separated:

| State flag | Meaning |
| --- | --- |
| `greetingQueued` | Greeting has been submitted to the outbound pipeline |
| `greetingWriteSucceeded` | Write future completed successfully on local transport |
| `clientReady` | True only after receiving a protocol ACK/ready message |
| `authenticated` | True only after authentication succeeds |

### 13.1. Write Success Is Not an Application ACK

`ChannelFuture.isSuccess()` does not prove the peer application parsed the greeting. If the server needs to know the client is ready, the protocol needs a reply message such as `READY <version>` and a corresponding timeout. TCP ACK is also transport-layer information and does not replace business confirmation.

### 13.2. Greeting Must Not Create an Unbounded Queue

A single greeting per connection is usually small, but if the server also sends large metadata/configuration, size limits and `Channel.isWritable()` must be checked. Do not enqueue many initialization messages when the Channel is not writable. Use `WriteBufferWaterMark`, bounded queues, and timeouts per load design.

## 14. Idle Timeout and Connection Lifecycle

A server can use `IdleStateHandler` to emit an event when a connection has no inbound/outbound activity for a configured duration:

~~~java
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.handler.timeout.IdleState;
import java.util.concurrent.TimeUnit;

ch.pipeline()
    .addLast("idle",
        new IdleStateHandler(60, 0, 0, TimeUnit.SECONDS))
    .addLast("greeting", new GreetingHandler());
~~~

In the example, 60 seconds of reader idleness emits an `IdleStateEvent`. A handler can override `userEventTriggered` to close the Channel or send a ping according to protocol:

~~~java
import io.netty.handler.timeout.IdleStateEvent;

@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) {
    if (event instanceof IdleStateEvent idle
            && idle.state() == IdleState.READER_IDLE) {
        ctx.close();
        return;
    }
    ctx.fireUserEventTriggered(event);
}
~~~

Idle timeouts protect against connections holding state too long without activity, but values must match realistic network/latency conditions. Do not use overly short timeouts that disconnect valid clients. If the protocol uses heartbeats, distinguish TCP-level idleness from application-level heartbeats/ACKs.

## 15. Testing Greeting and Connection State with EmbeddedChannel

`EmbeddedChannel` can trigger lifecycle events and verify outbound greetings without opening a real TCP socket. Place `StringEncoder` before GreetingHandler so outbound Strings are encoded into ByteBufs as in the production pipeline.

### 15.1. Test Greeting Is Sent When Channel Becomes Active

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GreetingHandlerTest {

    @Test
    void sendsGreetingAndCreatesConnectionState() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new GreetingTcpServer.GreetingHandler());

        try {
            GreetingTcpServer.ConnectionState state =
                ch.attr(GreetingTcpServer.STATE_KEY).get();

            assertNotNull(state);
            assertTrue(state.connectionId > 0);
            assertTrue(state.greetingQueued);

            ch.runPendingTasks();

            ByteBuf greeting = ch.readOutbound();
            assertNotNull(greeting);
            try {
                String text = greeting.toString(
                    StandardCharsets.UTF_8);
                assertTrue(text.startsWith("WELCOME "));
                assertTrue(text.endsWith("\r\n"));
            } finally {
                greeting.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 15.2. Test State Is Isolated Between Two Channels

Test methods from this section onward are placed inside the same `GreetingHandlerTest` class in the same package as `GreetingTcpServer`, so they can access the nested types and package-private fields in the example.

~~~java
@Test
void eachChannelGetsItsOwnConnectionState() {
    EmbeddedChannel first = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());
    EmbeddedChannel second = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        GreetingTcpServer.ConnectionState a =
            first.attr(GreetingTcpServer.STATE_KEY).get();
        GreetingTcpServer.ConnectionState b =
            second.attr(GreetingTcpServer.STATE_KEY).get();

        assertNotNull(a);
        assertNotNull(b);
        assertNotSame(a, b);
        assertNotEquals(a.connectionId, b.connectionId);
    } finally {
        first.finishAndReleaseAll();
        second.finishAndReleaseAll();
    }
}
~~~

### 15.3. Test channelInactive Clears State

~~~java
@Test
void channelInactiveClearsConnectionState() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        assertNotNull(ch.attr(GreetingTcpServer.STATE_KEY).get());

        // Greeting was created; release outbound before closing.
        ByteBuf greeting = ch.readOutbound();
        assertNotNull(greeting);
        greeting.release();

        ch.close();

        assertNull(ch.attr(GreetingTcpServer.STATE_KEY).get());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.4. Test Command Handler Updates State

~~~java
@Test
void pingUpdatesConnectionStateAndWritesPong() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.CommandHandler());

    try {
        GreetingTcpServer.ConnectionState state =
            new GreetingTcpServer.ConnectionState(99, System.nanoTime());
        ch.attr(GreetingTcpServer.STATE_KEY).set(state);

        assertFalse(ch.writeInbound("PING"));

        assertEquals(1, state.requestsReceived);

        ByteBuf response = ch.readOutbound();
        assertNotNull(response);
        try {
            assertEquals("PONG\r\n",
                response.toString(StandardCharsets.UTF_8));
        } finally {
            response.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.5. Test Greeting Is Not Sent Repeatedly

~~~java
@Test
void repeatedActiveEventDoesNotQueueAnotherGreeting() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new GreetingTcpServer.GreetingHandler());

    try {
        ByteBuf first = ch.readOutbound();
        assertNotNull(first);
        first.release();

        // Simulate duplicate event to verify idempotent guard.
        ch.pipeline().fireChannelActive();
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 15.6. Ownership in Tests

- String is not a reference-counted object; however, the outbound encoder produces a ByteBuf.
- A ByteBuf retrieved from `readOutbound` becomes the test's responsibility and must be released.
- `finishAndReleaseAll()` cleans up messages remaining in the queues, not replacing release of buffers already pulled out.
- `EmbeddedChannel` tests lifecycle/pipeline logic; it does not prove the greeting reached the client over a NIC or that TLS handshake works on real sockets.
- To test real TLS, write an integration test with TLS client/server and proper certificate/trust configuration.

## 16. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Greeting not sent | Handler installed on parent server Channel instead of child | Install via `childHandler` |
| Greeting sent before socket is active | Sent in `channelRegistered` | Send in `channelActive` |
| Outbound String not encoded | Encoder placed after the context calling `ctx.write` | Place encoder before the writer handler |
| Client receives duplicate greetings | Missing idempotent flag or multiple handlers sending | Single owner, `greetingQueued` |
| Client A receives B's state | Mutable field in a shared handler | `Channel.attr` or per-Channel handler |
| State lingers after close | Not cleaning up on inactive | `getAndSet(null)` in cleanup |
| State race condition | Thread pool mutates field alongside EventLoop | Marshal onto `ctx.executor()` |
| TLS greeting sent too early | TCP active but TLS handshake unfinished | Wait for `handshakeFuture` |
| Write future errors yet connection stays alive | Not handling future failure | Listener and close/policy |
| Thinking write success means client read it | Confusing local write completion with ACK | Define application READY/ACK |
| Channel closed yet task still holds buffer | Async task lacks cancellation cleanup | Cancel/drain/release per ownership |
| Idle clients hold sessions forever | Missing timeout/quota | IdleStateHandler and connection policy |
| Large greeting grows queue | Unbounded outbound writes | Bounded queue and watermarks |

## 17. TCP Greeting and Connection State Review Checklist

- [ ] Greeting is sent on the child Channel after the TCP Channel becomes active.
- [ ] State is created before downstream handlers process lifecycle/requests.
- [ ] Each Channel has its own state; no shared mutable fields.
- [ ] `AttributeKey` is `static final` and explicitly typed.
- [ ] State has a lifetime bound to the connection and is removed on inactive.
- [ ] Mutable state is accessed only on the EventLoop or with explicit synchronization.
- [ ] Greeting is enqueued only once per protocol.
- [ ] Encoder sits on the proper outbound traversal side of the handler calling write.
- [ ] Write Future is checked; failures have cleanup/close policy.
- [ ] No `sync`/`await`/blocking I/O inside the EventLoop.
- [ ] With TLS, application greeting waits for handshake success.
- [ ] Write success is not mistaken for an application ACK.
- [ ] Connection state does not hold unnecessary ByteBufs or resources.
- [ ] Async tasks are cleaned up on Channel close/cancel/timeout.
- [ ] Appropriate idle timeouts, connection quotas, and backpressure are in place.
- [ ] Tests cover greeting, state isolation, commands, inactive cleanup, and outbound ByteBuf release.
- [ ] Separate integration tests verify real sockets/TLS when needed.

## 18. Practical Exercises

**Exercise A — Lifecycle.** Draw the order of `channelRegistered`, `channelActive`, `channelInactive`, and `channelUnregistered` for a child Channel. Why does sending a greeting in `channelActive` make more sense than `channelRegistered`?

**Exercise B — State isolation.** Create two EmbeddedChannels, each with its own ConnectionState. Prove that incrementing A's `requestsReceived` does not affect B.

**Exercise C — Outbound pipeline.** Place `StringEncoder` after GreetingHandler and call `ctx.writeAndFlush(String)`. Predict which handlers are invoked and fix the ordering so the String gets encoded.

**Exercise D — Idempotent greeting.** Replay `channelActive` in a test and verify only one greeting is sent. Give an example of when a protocol actually needs to resend a greeting.

**Exercise E — Write failure.** Create an outbound handler that deliberately rejects writes and fails the promise. Verify GreetingHandler/connection policy closes the Channel and does not mark the greeting as succeeded.

**Exercise F — TLS.** Replace the plaintext pipeline with `SslHandler`. Write logic that sends the greeting only after `handshakeFuture` succeeds; test that handshake failure leads to closing.

**Exercise G — Async access.** A worker thread needs to update last activity and send a response. Dispatch the work to the EventLoop, check Channel active, and handle already-cleaned-up state.

**Exercise H — Inactive cleanup.** Create a task/timer attached to a connection and then close the Channel. Design idempotent cleanup for timers, queues, retained ByteBufs, and attributes.

**Exercise I — Heartbeat.** Use `IdleStateHandler` to detect reader idleness. Design a heartbeat request/ACK and distinguish transport timeout from application timeout.

## 19. References

- [Netty ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — parent/child groups and childHandler.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — lifecycle, attributes, write, and close.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — propagation, executor, outbound operations.
- [Netty ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — ordering of inbound/outbound handlers.
- [Netty AttributeKey API](https://netty.io/4.1/api/io/netty/util/AttributeKey.html) — keys for attaching metadata to a Channel.
- [Netty Attribute API](https://netty.io/4.1/api/io/netty/util/Attribute.html) — get/set/setIfAbsent/getAndSet.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — tracking asynchronous I/O results.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — callbacks when futures complete.
- [Netty IdleStateHandler API](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html) — idle events.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS handshake and record processing.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing handlers and lifecycle.

**Conclusion:** A TCP greeting should be sent on the **child Channel when the connection becomes active**, after creating per-Channel state and before application handlers begin processing requests. `Channel.attr` allows multiple handlers to share connection metadata, while `channelInactive` serves as the boundary for cleanup. Send with `writeAndFlush` and handle `ChannelFuture` asynchronously; with TLS, wait for the handshake before greeting. Keep state on the EventLoop, do not mistake write success for an application ACK, and test lifecycle/state isolation using `EmbeddedChannel`. Examples illustrate Netty 4.x APIs; subject-matter Content QA and real integration testing belong to the next step in the workflow.
