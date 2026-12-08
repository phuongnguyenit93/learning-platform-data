# ChannelOption, AttributeKey, and Per-Connection Configuration

## 1. Socket Settings and Connection State Are Two Different Things

A single Netty TCP server can serve thousands of clients using one `ServerBootstrap`. Clients share protocol-processing rules yet have separate **sockets**, **ChannelPipelines**, and **session state**. Thus, you must know which settings belong to the listener, which apply to each new connection, and which data must be stored separately per connection.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this ties directly to building asynchronous clients/servers, `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, managing `ByteBuf`, reference counting, backpressure, TLS, and avoiding blocking the event loop.

Two commonly used mechanisms are:

- **`ChannelOption<T>`:** a typed configuration key used to configure **Channel I/O behavior** via `Bootstrap`, `ServerBootstrap`, or `ChannelConfig`. Examples: TCP keepalive, TCP no-delay, auto-read, write-buffer watermark limits.
- **`AttributeKey<T>`:** a typed key allowing applications to attach **application-managed values** to a `Channel` via `channel.attr(key)`. Examples: session ID, authentication state, tenant, request counter, correlation metadata.

**Core distinction:** `ChannelOption` affects channel/transport configuration when supported; `AttributeKey` lets the application store per-channel metadata without altering how TCP/UDP operates.

For instance, setting `ChannelOption.SO_KEEPALIVE` can enable OS TCP keepalive; calling `channel.attr(SESSION_KEY).set(session)` merely stores the `session` object for other handlers to read—it does not enable keepalive, TLS, or authentication.

## 2. Scope Diagram: Server Channel and Child Channels

For a Netty TCP server using `ServerBootstrap`:

~~~text
                       ServerBootstrap
                      /       |       \
      .group(boss, worker)    |     .channel(NioServerSocketChannel)
                              |
                +-------------+------------------+
                |                                |
        .option(...) / .attr(...)     .childOption(...) / .childAttr(...)
                |                                |
                v                                v
        SERVER CHANNEL                        CHILD CHANNELS
       (listening on port)           (each TCP client has its own channel)
                |                       /           |           \
         SO_BACKLOG ...                 A            B            C
                                    Pipeline A   Pipeline B   Pipeline C
                                    State A      State B      State C
                                      |            |            |
                                  EventLoop     EventLoop    EventLoop
~~~

Important points:

1. `ServerBootstrap.option(...)` applies to the **server/listening channel**.
2. `ServerBootstrap.childOption(...)` applies to **accepted child channels**, i.e., each client's TCP socket.
3. `ServerBootstrap.attr(...)` attaches an attribute value to the **server channel**.
4. `ServerBootstrap.childAttr(...)` attaches an initial attribute value to **each child channel**.
5. `ChannelInitializer` via `childHandler(...)` builds the pipeline and can instantiate **fresh per-channel state**.

Bootstrap configuration is read during channel creation. Modifying bootstrap settings after channels already exist **does not automatically retroactively update all running channels**.

### Example of Misplaced Options

~~~java
// Wrong target: this sets the option on the server/listening channel,
// not on accepted client TCP sockets.
bootstrap.option(ChannelOption.TCP_NODELAY, true);

// Right scope: TCP_NODELAY for each accepted TCP child channel.
bootstrap.childOption(ChannelOption.TCP_NODELAY, true);
~~~

Depending on the channel class, unsupported options may be ignored with a warning during setup or reported as unsupported when applied directly. Never rely on a misplaced setting and assume the option took effect.

## 3. What Is `ChannelOption`?

`ChannelOption<T>` is a typed key used by Netty with `ChannelConfig`. Values are usually configured prior to I/O via `option(...)` or `childOption(...)`; some options can also be adjusted after channel creation through the channel's own config API.

Common options:

| Option | Meaning | Where Typically Set |
| --- | --- | --- |
| `SO_BACKLOG` | Hints length of server socket's pending-accept queue, OS-dependent | `ServerBootstrap.option(...)` |
| `SO_REUSEADDR` | Allows socket address reuse per OS rules | Appropriate server/client or UDP channel; verify support |
| `TCP_NODELAY` | Enables/disables Nagle's algorithm on TCP sockets; `true` often lowers small-packet latency | `childOption(...)` for TCP server; `Bootstrap.option(...)` for TCP client |
| `SO_KEEPALIVE` | Enables OS-level TCP keepalive | TCP child/client channel |
| `SO_RCVBUF` | Hints socket receive buffer size | Supported channel/socket |
| `SO_SNDBUF` | Hints socket send buffer size | Supported channel/socket |
| `CONNECT_TIMEOUT_MILLIS` | Timeout for Netty-managed connection establishment | `Bootstrap.option(...)` for client |
| `AUTO_READ` | Controls whether Netty automatically reads inbound data | Target channel |
| `WRITE_BUFFER_WATER_MARK` | High/low thresholds determining channel writability when outbound writes queue up | Usually `childOption(...)` for TCP server |
| `ALLOCATOR` | Channel's `ByteBuf` allocator | Channels needing custom allocation policies |

No option replaces protocol design. For example, `TCP_NODELAY` does not fix broken framing; `SO_KEEPALIVE` does not provide application heartbeats; `WRITE_BUFFER_WATER_MARK` does not limit concurrent database requests.

### 3.1. `TCP_NODELAY` and Latency

When `TCP_NODELAY=true`, TCP sockets can send small segments without waiting for Nagle's coalescing delay. This helps interactive workloads with small messages, trading off packet count and header overhead depending on workload. Never assume enabling it is universally best for every protocol.

~~~java
// Each accepted child TCP connection:
bootstrap.childOption(ChannelOption.TCP_NODELAY, true);
~~~

In high-volume apps, measure p95/p99 latency, throughput, and CPU under realistic payloads and concurrency.

### 3.2. `SO_KEEPALIVE` Does Not Equal a Business Heartbeat

`SO_KEEPALIVE=true` requests enabling TCP-stack keepalive when supported. Probe start delay, intervals, and retry counts depend on OS/system tuning; you cannot set this option and guarantee detecting dead clients within 10 seconds.

To detect idle connections or implement `PING/PONG` protocols, Netty provides `IdleStateHandler` paired with application timeout/heartbeat logic. Both mechanisms can complement each other.

### 3.3. `SO_BACKLOG` Is Not an Active-Connection Limit

`SO_BACKLOG` governs the connection queue during setup/accept per OS semantics. It **does not cap connected clients**, in-flight requests, or heap usage. Connection caps and business quotas must be enforced separately.

### 3.4. `WRITE_BUFFER_WATER_MARK` and Writable State

Example:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

With **low = 32 KiB** and **high = 64 KiB**, Netty uses pending write bytes on the channel to switch `Channel.isWritable()`: typically becoming non-writable when pending bytes exceed high watermark and writable again after dropping below low watermark, alongside other writability conditions.

This is an **outbound backpressure signal**, not an absolute hard cap guaranteeing application memory never exceeds 64 KiB. The application must react by pausing/throttling message generation or shedding load; repeatedly calling `writeAndFlush()` while unwritable will keep piling up data.

## 4. What Data Does `AttributeKey` Store?

`AttributeKey<T>` defines a typed key for handlers to read and write data attached to **a specific `Channel`**. Example:

~~~java
import io.netty.util.AttributeKey;

public final class ConnectionKeys {
    public static final AttributeKey<String> CLIENT_ZONE =
        AttributeKey.valueOf(ConnectionKeys.class, "clientZone");

    public static final AttributeKey<SessionState> SESSION =
        AttributeKey.valueOf(ConnectionKeys.class, "session");

    private ConnectionKeys() {}

    public static final class SessionState {
        private final long connectionId;
        private long requestCount;

        public SessionState(long connectionId) {
            this.connectionId = connectionId;
        }

        public long connectionId() {
            return connectionId;
        }

        public long nextRequestCount() {
            return ++requestCount;
        }
    }
}
~~~

Given a channel, handlers can access attributes:

~~~java
// Attach or replace an attribute value for THIS channel.
channel.attr(ConnectionKeys.CLIENT_ZONE).set("public");

// Read the value; may be null if unset.
String zone = channel.attr(ConnectionKeys.CLIENT_ZONE).get();

// Clear the reference when no longer needed.
channel.attr(ConnectionKeys.CLIENT_ZONE).set(null);
~~~

`AttributeKey` identifies the key, while **values** are stored separately on each channel. Two channels using `ConnectionKeys.SESSION` do not share the same session object, **provided each channel is assigned its own distinct object**.

### 4.1. Why Declare Keys `static final`?

Attribute keys should be stable and reused by purpose:

- Avoid generating keys dynamically per request, client, or tenant; keys carry identity in Netty's constant pool, and creating excessive dynamic keys wastes resources and complicates management.
- Namespace keys clearly. `AttributeKey.valueOf(MyClass.class, "session")` prevents generic name collisions across components.
- Never reuse the same key for different value types via raw types or unsafe casts.

**Distinguish key from value:** sharing a `static final` key is right; sharing a mutable state object across all connections is usually a bug.

### 4.2. Are Attributes Thread-Safe?

Single operations on an attribute reference expose atomic APIs such as `getAndSet(...)` or `compareAndSet(...)` depending on Netty version. However, **that does not make the entire `SessionState` object or an internal `requestCount++` thread-safe under concurrent access**.

Normally, a `Channel`'s callbacks run sequentially on its assigned event loop/executor. If state is touched only within that callback chain, plain per-connection fields work. But if external worker threads, scheduled tasks, or third-party client callbacks concurrently read/write state, enforce clear coordination:

- Dispatch state updates back onto `channel.eventLoop().execute(...)` when appropriate and while the channel remains active/registered.
- Or use synchronized/atomic types, proper locks, or message passing across threads.
- Never retain references to reclaimed state after the channel closes.

### 4.3. Attributes Are Not Persistent Session Stores

Data in `channel.attr(...)` lives only as long as the channel. If a TCP connection drops and the client reconnects, the new channel gets fresh attributes per configuration/initialization. Never treat attributes as the sole source of truth for data that must survive reconnects, server restarts, or multi-instance routing. Such state belongs in an external session/application store with proper TTL, security, and consistency policies.

## 5. Per-Connection Config: `childAttr` and Creating Isolated State

Suppose a server wants every new client to default to `CLIENT_ZONE = "public"`. You can write:

~~~java
bootstrap.childAttr(ConnectionKeys.CLIENT_ZONE, "public");
~~~

An immutable `String` value like `"public"` is safe to share as a default.

However, if each client needs an **independent** counter or authentication state, doing the same thing creates a bug:

~~~java
// WRONG: the same mutable instance is assigned as default to multiple children.
SessionState shared = new SessionState(0);
bootstrap.childAttr(ConnectionKeys.SESSION, shared);
~~~

Each child gets its own attribute slot, yet **all slots point to the same `shared` reference**. When one client increments `requestCount`, other clients see the change.

Solution: instantiate **`new SessionState(...)`** inside `ChannelInitializer.initChannel()` for each child:

~~~java
private static final AtomicLong NEXT_ID = new AtomicLong();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        long id = NEXT_ID.incrementAndGet();
        channel.attr(ConnectionKeys.SESSION)
            .set(new SessionState(id)); // Fresh instance for this channel.

        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(1024))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new SessionHandler());
    }
});
~~~

Full imports, `SessionHandler`, and `bootstrap` setup appear in the complete example below. `AtomicLong` generates IDs within a single JVM here; distributed systems need a proper design if IDs must be unique across processes.

### Quick Decision Table

| Data or Setting | Appropriate Placement |
| --- | --- |
| Listening socket backlog size | `ServerBootstrap.option(SO_BACKLOG, ...)` |
| `TCP_NODELAY` for every accepted client | `ServerBootstrap.childOption(TCP_NODELAY, ...)` |
| Connect timeout for a Netty TCP client | `Bootstrap.option(CONNECT_TIMEOUT_MILLIS, ...)` |
| Immutable default region for every accepted child | `ServerBootstrap.childAttr(REGION_KEY, "public")` |
| Per-TCP-connection mutable auth/session | `ChannelInitializer` creates a new object, sets `channel.attr(SESSION_KEY)` |
| Metadata for the server listening channel | `ServerBootstrap.attr(...)` |
| Toggle reading on **one** active channel | `channel.config().setAutoRead(...)` |
| Session-based authz persisting across reconnects | Business logic and dedicated session store, not just `Channel.attr` |
| TLS for connections | `SslHandler` in pipeline with matching `SslContext` config |

## 6. Complete Example: TCP Server Using Per-Connection Options and Attributes

The code below uses **Netty 4.x APIs**, with required Netty modules on the classpath. The TCP server receives line-delimited messages; each connection gets its own ID, its own request counter, and a default zone. Clients sending `PING\n` receive a response carrying **that connection's** details.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class PerConnectionServer {
    private static final AtomicLong NEXT_CONNECTION_ID =
        new AtomicLong();

    private static final AttributeKey<String> ZONE =
        AttributeKey.valueOf(PerConnectionServer.class, "zone");

    private static final AttributeKey<String> ROLE =
        AttributeKey.valueOf(PerConnectionServer.class, "role");

    private static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf(PerConnectionServer.class, "state");

    private static final class ConnectionState {
        final long connectionId;
        long requestCount;

        ConnectionState(long connectionId) {
            this.connectionId = connectionId;
        }

        long nextRequestCount() {
            return ++requestCount;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // For the server/listening channel:
                .option(ChannelOption.SO_BACKLOG, 128)
                .attr(ROLE, "listener")

                // For each accepted TCP client channel:
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childAttr(ZONE, "public")

                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        long id =
                            NEXT_CONNECTION_ID.incrementAndGet();

                        // Never share one mutable instance across clients.
                        channel.attr(STATE)
                            .set(new ConnectionState(id));

                        channel.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new RequestHandler());
                    }
                });

            // Await startup result on the main thread.
            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println(
                "TCP server listening on " +
                bound.channel().localAddress());

            bound.channel().closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            ConnectionState state = ctx.channel().attr(STATE).get();
            if (state == null) {
                ctx.close();
                return;
            }

            String zone = ctx.channel().attr(ZONE).get();
            long ordinal = state.nextRequestCount();

            String result = "PING".equals(request) ? "PONG" : "UNKNOWN";
            String response = "conn=" + state.connectionId +
                " zone=" + zone +
                " request=" + ordinal +
                " result=" + result + "\n";

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            // Clear business state reference when connection goes inactive.
            ctx.channel().attr(STATE).set(null);
            super.channelInactive(ctx);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
~~~

### Execution Flow of Two Clients

~~~text
ServerBootstrap
  |-- .option(SO_BACKLOG, 128)        -> Listening channel
  |-- .attr(ROLE, "listener")         -> Listening channel
  |-- .childOption(TCP_NODELAY, true) -> Each accepted client channel
  |-- .childAttr(ZONE, "public")      -> Each accepted client channel
  |
  +-- Client A accepted:
  |     Channel A -> State A (connId=1, requestCount=0)
  |     "PING\n" -> State A count=1 -> "conn=1 ... request=1 result=PONG\n"
  |     "PING\n" -> State A count=2 -> "conn=1 ... request=2 result=PONG\n"
  |
  +-- Client B accepted:
        Channel B -> State B (connId=2, requestCount=0)
        "PING\n" -> State B count=1 -> "conn=2 ... request=1 result=PONG\n"
~~~

Actual IDs depend on accept order; this diagram illustrates the first two connections. `ChannelPipeline`, `ConnectionState`, and attribute values are bound individually to each child channel. Both channels **may share an EventLoop**, yet remain two connections with independent state.

### Technical Details in the Example

1. `LineBasedFrameDecoder` establishes message boundaries on the TCP byte stream; `StringDecoder` and `StringEncoder` use UTF-8.
2. `SimpleChannelInboundHandler<String>` receives decoded `String`s, so there is no need to manually `release()` inbound `ByteBuf`s.
3. `RequestHandler` is instantiated per pipeline. Although it holds no counter field itself, dedicated instances prevent state-sharing mistakes as the example grows.
4. Inbound callbacks run by default on the channel's event loop/executor; incrementing the counter normally occurs sequentially unless offloaded to another executor.
5. `ctx.writeAndFlush(...)` travels outbound through `StringEncoder` because the encoder precedes the business handler in the pipeline.
6. `ChannelFutureListener.CLOSE_ON_FAILURE` handles write failures. A successful future does not mean the peer processed the message at the business layer.
7. Never run blocking JDBC, `Thread.sleep()`, or `Future.get()` inside handlers to avoid stalling the I/O EventLoop.

This example illustrates configuration and attributes; real systems must add TLS, authentication, slow-client handling, message limits, connection caps, timeouts, and controlled shutdown.

## 7. `Bootstrap` for TCP Clients: No `childOption`

For a **TCP client**, `Bootstrap` creates one outbound channel to connect to a server. There is no server channel accepting connections and no `childOption(...)`:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

try {
    Bootstrap client = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .option(ChannelOption.TCP_NODELAY, true)
        .attr(CLIENT_ID_KEY, "outbound-client")
        .handler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(new ClientMessageHandler());
            }
        });

    ChannelFuture connected = client.connect("127.0.0.1", 9000).sync();
    try {
        // Use channel, pipeline, and futures per application protocol.
    } finally {
        connected.channel().close().sync();
    }
} finally {
    group.shutdownGracefully().sync();
}
~~~

This is a **code skeleton**: declare/import `Bootstrap`, `NioSocketChannel`, `Channel`, `ChannelFuture`, `CLIENT_ID_KEY`, and `ClientMessageHandler`. `connect(...).sync()` runs on a thread outside the event loop; never synchronously await a Netty future on an event loop.

`CONNECT_TIMEOUT_MILLIS` bounds the connect phase; it **does not** automatically impose a timeout on awaiting responses after connecting. To enforce idle/read timeouts or business deadlines, add corresponding mechanisms in the pipeline and application layer.

**Rule:** on `ServerBootstrap`, use `option/attr` for the listener and `childOption/childAttr` for accepted clients; on a client `Bootstrap`, use `option/attr` for the channel created by the client.

## 8. Reading Back or Changing Configuration on a Running Channel

Not every change requires rebuilding a bootstrap. Once you have a `Channel`, the application can inspect config directly:

~~~java
// Inside ChannelHandlerContext of a TCP child channel:
Channel channel = ctx.channel();

Boolean noDelay =
    channel.config().getOption(ChannelOption.TCP_NODELAY);

boolean currentAutoRead = channel.config().isAutoRead();
boolean currentWritable = channel.isWritable();
~~~

`getOption(...)` may return `null` if an option is unsupported. Reading `isWritable()` gives the channel's current writability signal, not confirmation that requests finished processing.

To change an option for **one** connection:

~~~java
// Example: pause Netty automatically reading further from this channel.
channel.config().setAutoRead(false);

// Once pressure eases and reading can resume:
channel.config().setAutoRead(true);
~~~

`setAutoRead(false)` does not discard already-decoded frames, cancel requests submitted to worker pools, or shrink in-flight work. Backpressure design must bound **both** in-flight requests and outbound queues, and always include logic to re-enable reads so connections do not stall forever.

For generic option setting:

~~~java
boolean supported = channel.config().setOption(
    ChannelOption.TCP_NODELAY, true
);

if (!supported) {
    // Option is not supported by this channel/transport.
}
~~~

Do not assume every option can change at runtime or behaves identically across transports. Some options must be set before bind/connect, or have support and effective bounds dictated by the OS.

### Can `AttributeKey` Values Change After Handshake?

Yes. For instance, a server sets `AUTH_STATE` initially to `UNAUTHENTICATED`, and after successful authentication the handler updates that channel's attribute:

~~~java
AttributeKey<String> authKey =
    AttributeKey.valueOf(AuthHandler.class, "authState");

channel.attr(authKey).set("UNAUTHENTICATED");

// After verifying credentials/token per business rules:
channel.attr(authKey).set("AUTHENTICATED");
~~~

This snippet is illustrative: declare keys statically on the handler and use strong types/enums rather than loose strings in real programs. **Setting a flag `"AUTHENTICATED"` does not itself perform authentication**. Authorization logic must validate trusted credentials, enforce expiration, and never allow clients to arbitrarily control attributes.

## 9. Interacting with Pipeline, EventLoop, and ByteBuf

Attributes attach to the `Channel`, while code reading/writing attributes usually lives in `ChannelHandler`s. Example pipeline:

~~~text
TCP Channel A
    |
    +-- Attr: SESSION -> SessionState(A)
    +-- Attr: ZONE    -> "public"
    |
    +-- SslHandler (if TLS)
    +-- FrameDecoder
    +-- MessageDecoder
    +-- AuthHandler       --> reads/updates Channel A's SESSION
    +-- BusinessHandler   --> uses SESSION A to build response
    +-- MessageEncoder

TCP Channel B
    |
    +-- Attr: SESSION -> SessionState(B) (distinct from A)
    +-- Attr: ZONE    -> "public"
    +-- Dedicated Pipeline B
~~~

### 9.1. Do Not Use `AttributeKey` to Hold `ByteBuf` Without Clear Ownership

An inbound `ByteBuf` can use **reference counting**. If a handler stores it in an attribute for deferred processing, you must track who owns the buffer and when `retain()`/`release()` happen. Never store a buffer, let `SimpleChannelInboundHandler<ByteBuf>` auto-release it at the end of the callback, and then read the released buffer later.

Better alternatives:

- Parse needed fields into an immutable Java object and store that object.
- If retaining a `ByteBuf`, balance `retain()` and `release()` strictly across its lifecycle, cleaning up when the channel closes or the request cancels.
- Bound the size of data held in attributes so individual connections cannot retain huge memory footprints.

In this lesson's `SessionState` example, only an ID and counter are stored—never raw `ByteBuf`s.

### 9.2. Sequential EventLoop Execution Does Not Guarantee All Accesses Are Single-Threaded

Inbound handlers for a channel typically run on the channel's assigned executor, simplifying per-connection state. However, using `DefaultEventExecutorGroup`, `CompletableFuture`, JDBC workers, or third-party callbacks can shift execution onto other threads.

In such cases:

- Marshal sequential state updates back to the owning executor/`EventLoop` when appropriate.
- Or use thread-safe state structures so concurrent threads never read/write mutable objects uncoordinated.
- Never run heavy/blocking work inside `EventLoop.execute(...)` merely to avoid races; tasks dispatched onto the event loop must be brief.

### 9.3. Is TLS a `ChannelOption`?

No. In Netty, TLS is normally provided by `SslHandler` in the pipeline with a matching `SslContext`. `ChannelOption` configures transport and channel behavior; `AttributeKey` can store verified session metadata, yet cannot replace TLS handshakes, certificates, or cryptographic security.

## 10. UDP: One Channel Does Not Necessarily Equal One Peer

In a TCP server, each accepted client gets a **dedicated child channel**; storing attributes on that channel is a natural way to hold per-connection state.

In a UDP server using `Bootstrap + NioDatagramChannel`, one datagram channel bound to an address/port can receive packets from **many peer addresses**. Therefore:

- `Bootstrap.option(...)` configures the UDP datagram channel itself.
- `channel.attr(...)` attaches a value to the **UDP channel**, not a separate attribute namespace per sender.
- If the app needs per-device UDP sessions, maintain a table keyed by peer/session ID, enforce TTLs, cap table size, authenticate peers, and guard against source address spoofing.

~~~text
UDP channel bind(:9001)
    |
    +-- DatagramPacket(sender=A, payload=...)
    +-- DatagramPacket(sender=B, payload=...)
    +-- DatagramPacket(sender=C, payload=...)
    |
    +-- Channel.attr(STATE_KEY) -> shared state of the UDP channel
    |
    +-- Application-managed session table:
          A/sessionId1 -> state A
          B/sessionId2 -> state B
          C/sessionId3 -> state C
~~~

Do not apply TCP options like `TCP_NODELAY` or `SO_KEEPALIVE` to a UDP channel. UDP preserves datagram boundaries yet does not guarantee delivery, ordering, or retransmission; reliability requirements must be handled at the appropriate protocol layer.

## 11. Testing Per-Connection Configuration and State

### 11.1. `EmbeddedChannel` to Test Attribute Isolation

`EmbeddedChannel` requires no real sockets and works well for verifying handler logic, codecs, and channel-stored state. This small example tests the same key across two separate channels:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;

public final class PerChannelAttributeCheck {
    private static final AttributeKey<String> SESSION =
        AttributeKey.valueOf(
            PerChannelAttributeCheck.class, "session");

    public static void main(String[] args) {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            a.attr(SESSION).set("A");
            b.attr(SESSION).set("B");

            if (!"A".equals(a.attr(SESSION).get())) {
                throw new AssertionError("State A incorrect");
            }
            if (!"B".equals(b.attr(SESSION).get())) {
                throw new AssertionError("State B incorrect");
            }

            a.attr(SESSION).set("A-updated");

            if (!"B".equals(b.attr(SESSION).get())) {
                throw new AssertionError(
                    "Attribute leaked across channels");
            }

            System.out.println("PASS: per-channel attributes");
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
~~~

This test proves **attribute values on two channels remain independent** when each receives its own value. It does not prove `SO_KEEPALIVE` or `TCP_NODELAY` were applied by the OS, nor does it measure real EventLoop performance.

Also write a negative test passing **the same mutable object** to two channels to demonstrate the sharing bug, while keeping shared mutable state out of production code.

### 11.2. Integration Testing Real Socket Configuration

To confirm `ServerBootstrap.childOption(...)` took effect, start a real TCP server bound to `127.0.0.1:0` so the OS picks an ephemeral port, connect a client, and inspect the option on the **accepted child channel**.

Check skeleton inside `ChannelInitializer.initChannel()`:

~~~java
Boolean childNoDelay = channel.config().getOption(
    ChannelOption.TCP_NODELAY);

if (!Boolean.TRUE.equals(childNoDelay)) {
    throw new IllegalStateException(
        "Expected TCP_NODELAY=true on accepted child channel");
}
~~~

This check suits transports/sockets supporting `TCP_NODELAY` when the bootstrap configured that child option. In a full test, send a request over the socket, check the response, close client/server, and shut down event loop groups.

### 11.3. Checks to Include

| Test Case | Expected Outcome |
| --- | --- |
| Two TCP clients with per-connection request counters | Counters never cross-contaminate across clients |
| Same `AttributeKey` across two `Channel`s | Values remain isolated when fresh instances are assigned |
| `childAttr` with immutable value | Every child reads the same valid default |
| `childAttr` with shared mutable object (negative test) | Demonstrates reference sharing bug and fixes it via initializer state creation |
| Setting `TCP_NODELAY` or `SO_KEEPALIVE` | Read back config from accepted TCP channel, not only listener config |
| `setAutoRead(false)` under overload | Stops unbounded reads; re-enables reads at the right moment |
| Write buffer exceeds high watermark | Pause/shedding policy triggers properly |
| Reconnect opens a new child channel | Does not retain stale attribute state from old connection |
| Channel closes with async tasks pending | State/`ByteBuf` cleaned up; late callbacks do not touch freed resources |

Some outbound states and socket behaviors are hard to verify using `EmbeddedChannel` alone; combine real-socket integration tests with load tests featuring slow clients. Never assert a watermark "always trips at an exact instant" without testing on the actual transport.

## 12. Common Configuration Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `option(TCP_NODELAY)` on `ServerBootstrap` to configure clients | Option does not target child TCP sockets | Use `childOption(TCP_NODELAY, ...)` |
| Using `childOption(SO_BACKLOG)` | Applies accept-queue option inappropriately to children | Use `option(SO_BACKLOG, ...)` on server channel |
| Assuming listener `attr()` appears on accepted clients | Children lack expected metadata | Use `childAttr(...)` or assign in initializer |
| Using `childAttr(SESSION, new SessionState())` for mutable state | Multiple children share the same state reference | Instantiate fresh objects in `initChannel()` |
| Calling `AttributeKey.valueOf(...)` with per-request dynamic names | Creates excessive hard-to-manage keys, wastes memory | Use stable `static final` keys |
| Thinking `AttributeKey` makes objects thread-safe | Races on counters/sessions under concurrent updates | Confine to executor or synchronize properly |
| Storing `ByteBuf` in attributes without ownership tracking | Use-after-release or memory leaks | Copy/retain/release cleanly across lifecycle |
| Relying only on `SO_KEEPALIVE` instead of heartbeats | Detection timing depends on OS | Use app-level timeouts/heartbeats when needed |
| Setting `AUTO_READ=false` and never re-enabling | Connection stops receiving new requests | Design explicit resume conditions |
| Setting `WRITE_BUFFER_WATER_MARK` then writing unboundedly | Outbound queue still grows | Monitor `isWritable()` and throttle load |
| Applying TCP `ChannelOption`s to UDP | Option unsupported or meaningless | Check matching channel/transport types |
| Changing bootstrap config thinking live clients update | Running channels keep their existing config | Update per channel cleanly where runtime-supported |
| Using attributes as durable session storage | State vanishes on reconnect or restart | Build a dedicated session store if needed |

## 13. Applied Exercise

**Scenario:** A Netty gateway serves 10,000 TCP connections. Each connection needs a tenant ID, authentication state, in-flight request count, and write-queue limits. The system also has a UDP socket receiving datagrams from many devices.

1. **Where should `TCP_NODELAY` be enabled for all accepted TCP clients?** In `ServerBootstrap.childOption(ChannelOption.TCP_NODELAY, true)`, not in the listening channel's `option`.
2. **If the default tenant is an identical immutable `String` for all clients, what works?** `childAttr(TENANT_KEY, "public")` is suitable. Once the tenant authenticates, update only that channel's attribute.
3. **Should you write `childAttr(STATE_KEY, new MutableSessionState())`?** Not if isolated state is desired; the default object passed would be a single shared reference. Instantiate dedicated state inside `ChannelInitializer.initChannel()`.
4. **If two worker threads simultaneously increment a request counter inside an attribute, is it guaranteed safe?** No; atomicity on the attribute reference does not protect increments inside a mutable object. You need event-loop confinement or thread-safe primitives.
5. **What should be used to measure outbound pressure on a TCP connection?** `Channel.isWritable()`, `channelWritabilityChanged()`, and write-buffer watermarks, paired with application-layer in-flight/queue limits.
6. **Does `ChannelOption.SO_KEEPALIVE` replace authentication or application timeouts?** No. It is an OS TCP feature; authentication, idle timeouts, and business heartbeats need separate mechanisms.
7. **On a UDP socket receiving data from 500 senders, does `Channel.attr(SESSION_KEY)` create 500 separate sessions?** No. Attributes attach to the single UDP channel; you need an application-managed state table keyed by sender/session ID.
8. **Is a reconnecting client guaranteed to keep its old `AttributeKey.SESSION`?** No. A new channel has its own lifecycle and attribute state; if a session must resume, restore it from a trusted source per protocol.

### Checklist When Designing Bootstrap

- [ ] Distinguished client/UDP `Bootstrap` from TCP server `ServerBootstrap`.
- [ ] Placed `option/attr` on server channel and `childOption/childAttr` on accepted child channels.
- [ ] Verified option support on the actual channel class and transport.
- [ ] Kept `AttributeKey` definitions stable, namespaced, and strongly typed.
- [ ] Gave each TCP connection isolated mutable state, cleaned up on close.
- [ ] Planned thread-safe state access when async work runs on external executors.
- [ ] Configured frame limits, in-flight request caps, memory limits, and outbound backpressure.
- [ ] Tested handler/state logic with `EmbeddedChannel` and OS options with real sockets.
- [ ] Avoided conflating UDP channel attributes with per-peer sessions.
- [ ] Implemented TLS, authentication, and timeouts at the right layers rather than relying on attributes/options.

**Key takeaway:** `ChannelOption` governs **how a channel operates** at the I/O configuration level; `AttributeKey` **stores application data** attached to a channel. In `ServerBootstrap`, `option/attr` target the listener, `childOption/childAttr` target new TCP connections, and `ChannelInitializer` is where **truly isolated per-connection mutable state** should be created. Picking the right scope, understanding ownership, and testing against real sockets prevent hidden misconfigurations, cross-client data leaks, and bottlenecks under heavy load.
