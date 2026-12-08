# ChannelId, Attributes, and Connection Session State

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we build asynchronous network clients/servers with Netty: exploring `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding blocking the event loop. In the **Channel and Lifecycle** chapter, a key question when a system handles thousands of connections is: **how do you accurately identify a Channel, store per-connection state, and clean up that state when the Channel closes?**

Netty provides `Channel.id()` to identify a Channel object and `Channel.attr(AttributeKey<T>)` to attach typed metadata onto a Channel. However, **ChannelId is not user identity, an Attribute is not a durable login session, and a TCP connection is not automatically synonymous with a business session**. This lesson puts these three concepts in their proper lifecycles, preventing cross-client state mixing or stale data surviving reconnects.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `ChannelId` represents and distinguish `asShortText()` from `asLongText()`.
2. Use `AttributeKey<T>` and `Attribute<T>` to read/write per-Channel metadata.
3. Determine the scope of state on listening Channels, accepted TCP child Channels, TCP client Channels, and UDP endpoints.
4. Design state machines for **connections** and **business sessions**, especially before/after authentication.
5. Understand why a single EventLoop owns most mutable state of a Channel and when races can still occur.
6. Clean up attributes, timers, queues, `ByteBuf`s, and registries when `channelInactive`/`closeFuture` occur.
7. Build a TCP client/server example using `ChannelId`, attributes, and per-connection message counters.
8. Test per-Channel state isolation with `EmbeddedChannel`; distinguish in-memory tests from real TCP/TLS.

## 2. Three Concepts to Separate: Channel, Connection, Session

| Concept | Question it answers | Typical lifecycle |
|---|---|---|
| **`Channel`** | Which I/O endpoint in Netty is being used? | From creation/registration until closure and dereferencing |
| **`ChannelId`** | Which Channel object is this for log correlation and connection management? | Bound to one Channel, **does not persist across creating a new Channel** |
| **Connection state** | Which phase is this Channel in, how many messages received, what is pending? | Per Channel or per connection attempt |
| **Business session (application session)** | Which user/device was authenticated, what permissions, is session still valid? | May equal, be shorter than, or outlive one TCP connection depending on protocol |
| **TCP connection** | Which endpoint pair is exchanging an ordered byte stream? | From successful connect until terminated/closed per TCP semantics |

Chat application example:

- A browser opens TCP/TLS connection A; Netty creates a `NioSocketChannel` and a `ChannelId`.
- Once the TLS handshake and **genuine authentication** succeed, the application attaches a verified `principal` and permissions to connection A's context.
- The network drops, and Channel A closes. The browser reconnects via Channel B with a **different** `ChannelId`.
- If the system supports session resumption, the application must re-verify the token/cookie/session ticket per protocol; it cannot treat the old `ChannelId` as proof of login.

**Rule:** connection identifiers are for observability/lifecycle; session identity is defined by **the application layer and authentication mechanism**.

## 3. What Is ChannelId?

`io.netty.channel.ChannelId` is the interface representing **the identifier of a Channel**. Across standard Channels, `channel.id()` returns an object usable for equality, lookup, and logging. Common APIs:

```java
Channel channel = ctx.channel();

ChannelId id = channel.id();
String shortId = id.asShortText();
String longId = id.asLongText();

System.out.println("channel.shortId=" + shortId);
System.out.println("channel.longId=" + longId);
System.out.println("channel.type=" +
    channel.getClass().getSimpleName());
```

This snippet sits inside a handler with `ChannelHandlerContext ctx`, requiring imports for `io.netty.channel.Channel` and `io.netty.channel.ChannelId` in a standalone Java class.

### `asShortText()` and `asLongText()`

| API | Purpose | Limitations |
|---|---|---|
| `channel.id()` | Identifier of the Channel object in question | Not a user ID; does not represent logical session across reconnects |
| `id.asShortText()` | Shortened string convenient for reading in logs | May lack sufficient uniqueness when aggregating logs at large scale |
| `id.asLongText()` | Full string provided by the ID implementation | Do not build parsers depending on the string format |
| `id.equals(otherId)` | Compares two IDs per `ChannelId` contract | Cannot infer two connections share a user or business session |

Netty's `DefaultChannelId` typically constructs IDs from multiple environment/process-related components and additional tie-breakers. **Never rely on its byte layout or string format as an application contract**: implementations may change, and special transports/channels may use different ID schemes. Short text is not guaranteed globally unique; even the full form is neither a cryptographic identifier nor an application-issued durable session key.

### Using ChannelId Properly

```text
[service=chat-gateway] [channel=12ab34cd] accepted connection
[service=chat-gateway] [channel=12ab34cd] authentication succeeded
[service=chat-gateway] [channel=12ab34cd] connection closed
```

You can supplement logs with `remoteAddress()`, Channel type, trace ID, phase, and attempt count for analysis. When aggregating logs across multiple processes/servers, include **instance/service identifier** and timestamp rather than assuming short IDs alone are unique.

**Do not:**

- Use `ChannelId` as a session cookie, bearer token, password, API key, or proof that the client logged in.
- Store only `ChannelId` in a database and try to re-link it to a user after Channel close/reconnect.
- Compare prefixes of `asLongText()` directly to infer IP, process, security, or connection priority.
- Assume two Channels sharing `remoteAddress()` belong to the same user; NAT/proxies and ephemeral ports make that unreliable.

## 4. Relationship of ChannelId to Parent Channel and Addresses

For a TCP server:

```mermaid
flowchart TB
    L["TCP listening Channel<br/>id=L<br/>local=127.0.0.1:8080<br/>parent=null"]
    A["Accepted Channel A<br/>id=A<br/>local=:8080, remote=clientA:port"]
    B["Accepted Channel B<br/>id=B<br/>local=:8080, remote=clientB:port"]
    L -. "accept" .-> A
    L -. "accept" .-> B
    A --> SA["Connection state A<br/>Dedicated attributes"]
    B --> SB["Connection state B<br/>Dedicated attributes"]
```

- The **listening** `NioServerSocketChannel` has the **listener's** `ChannelId` and attributes. It normally has `parent() == null` and `remoteAddress() == null`.
- Each accepted `NioSocketChannel` has **its own ID, pipeline, attribute storage, and state**. `child.parent()` normally points to the listener.
- Two children can share the server's `localAddress()` while having different `remoteAddress()`es. Sharing a local IP-port **does not make them the same Channel**.
- On a TCP client, `Bootstrap.connect(...)` creates a new Channel per connection attempt; a reconnect creates a new ID.
- On a `NioDatagramChannel` (UDP), a single Channel bound to a local port can receive packets from **many remote senders**. Attributes on a UDP Channel represent **shared endpoint state**, not automatically isolated per-peer state.

The UDP point is especially important: if an application stores `currentUser` in `udpChannel.attr(KEY)` and overwrites it as each packet arrives, **all UDP peers share that attribute**, easily mixing data. To manage per-peer state, use an application-protocol identifier/session mechanism and a bounded registry rather than assuming "one UDP peer = one Netty Channel."

## 5. AttributeKey, Attribute, and Per-Channel State Storage

Netty provides these APIs:

```java
import io.netty.util.Attribute;
import io.netty.util.AttributeKey;

static final AttributeKey<String> CLIENT_LABEL =
    AttributeKey.valueOf("demo.channel-lifecycle.client-label");

// Attach to the CURRENT CHANNEL.
channel.attr(CLIENT_LABEL).set("client-A");

// Read the same value from another handler on the same Channel.
String label = channel.attr(CLIENT_LABEL).get();
```

`AttributeKey<T>` is a **typed key** for accessing a storage slot on a Channel. `Attribute<T>` is the handle manipulating that slot. Notably: **the key is shared; the value is stored separately per Channel**.

Suppose:

```text
static final AttributeKey<String> KEY = ...;

Channel A: A.attr(KEY).get() -> "alice"
Channel B: B.attr(KEY).get() -> "bob"
Channel C: C.attr(KEY).get() -> null
```

You do not create a fresh `AttributeKey` for every Channel; normally an application defines a `static final AttributeKey<T>` and reuses it across all Channels needing that kind of metadata.

### Basic Methods

| Method | Meaning |
|---|---|
| `channel.attr(KEY)` | Returns the `Attribute<T>` handle for the key on that Channel |
| `attribute.get()` | Reads current value, may be `null` |
| `attribute.set(value)` | Assigns a new value to the slot |
| `attribute.getAndSet(value)` | Atomically reads the old value and replaces it in the slot |
| `attribute.setIfAbsent(value)` | Sets value if slot is `null`; returns previous value if present, or `null` on success |
| `attribute.compareAndSet(expect, update)` | Replaces value if current value matches expectation |
| `channel.hasAttr(KEY)` | Checks whether the channel has an attribute slot for the key; **not** session authentication |

For session state, it is usually cleaner to use **one grouped state object** instead of dozens of scattered keys:

```java
final class ConnectionState {
    final long startedNanos = System.nanoTime();
    String label;    // Display label only, unauthenticated.
    long messages;
}

static final AttributeKey<ConnectionState> STATE_KEY =
    AttributeKey.valueOf("demo.channel-lifecycle.connection-state");
```

This makes the lifecycle explicit: create state when the Channel becomes active, read/update in handlers, record authentication phase and request counts, and clean up when the Channel closes.

### Notes on Key Naming and Types

`AttributeKey.valueOf(name)` registers key names in Netty's pool/registry mechanism. Give names an **application-specific namespace** to avoid collisions, e.g., `"com.example.gateway.connection-context"`. Avoid reusing the same string name once as `AttributeKey<String>` and elsewhere as `AttributeKey<UserSession>`: Java generics do not provide runtime checks against misinterpreting a mistyped value.

Declaring keys as `static final` for repeated access also avoids scattering string names throughout code. Never put secrets inside key names; key names are not a security mechanism.

### Attributes Do Not Automatically Manage Resources

`attribute.set(null)` or `getAndSet(null)` removes the slot's reference to an object, yet **does not automatically close database cursors, cancel timers, or release `ByteBuf`s owned by that object**. If state holds external resources, the application author must clean them up properly.

## 6. How Do Attributes Differ from State Inside ChannelHandler?

Both can represent **per-connection state**, yet differ in access scope.

| Where state lives | Good fit for | What to avoid |
|---|---|---|
| Instance fields of a handler **instantiated per child** | Counters, parser state, session logic used only by that handler | Never share one handler with mutable state across multiple Channels |
| `channel.attr(KEY)` | Metadata shared across multiple handlers in the same pipeline or a manager | Do not use as a system-wide cache; still requires cleanup |
| External registry keyed by session ID / principal | Managing sessions across Channels/reconnects, cross-node lookups | Needs TTL, synchronization, authentication, cleanup, and quotas |
| `ChannelGroup` | Tracking/operating on a **set of open Channels** | Not a session store and does not prove user identity |

If only one handler uses a `messages` counter, a field in the per-channel handler instance may be simplest. If `AuthHandler`, `BusinessHandler`, and `LoggingHandler` all need to read the Channel's context, attributes are a convenient internal sharing mechanism.

**Never confuse "sharing an attribute key" with "sharing an attribute value."** When multiple Channels use `STATE_KEY`, each Channel still gets its own slot. Conversely, attaching **the exact same mutable object** into attributes of two Channels shares data again and requires thread safety.

## 7. Active Channel Does Not Mean Authenticated User

A common design bug is assigning `userId` right in `channelActive` and trusting it.

Distinguish these milestones:

```text
Channel created / registered
             |
             v
TCP channelActive (transport can send/receive)
             |
             v
TLS handshake succeeded (if used)
             |
             v
Application authentication protocol (token/mTLS/session...) succeeded
             |
             v
Application permits actions per principal/permissions
             |
             v
Timeout, logout, reconnect, or close -> cleanup
```

`channelActive` describes **transport state**, not access rights. With TLS, TCP active also **does not mean** the TLS handshake has authenticated yet. With `SslHandler`, track the handshake future or corresponding event and verify certificates/hostnames/trust according to client/server role.

An application state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> AUTHENTICATING: start authentication
    AUTHENTICATING --> AUTHENTICATED: credentials verified
    AUTHENTICATING --> REJECTED: auth failed / expired
    AUTHENTICATED --> CLOSING: logout / idle / network error
    CONNECTED --> CLOSING: closed before login
    REJECTED --> CLOSING: close Channel
    CLOSING --> CLOSED: cleanup complete
    CLOSED --> [*]
```

Principles:

- Prior to `AUTHENTICATED`, allow only operations the protocol **permits when unauthenticated**.
- `principalId`/roles/permissions in the context must come from a **trusted authentication and authorization process**; never accept a client-supplied name directly as logged in.
- On authentication failure, close the Channel or permit retries within strict limits to prevent brute force and unbounded state retention.
- Session tokens, cookies, and refresh tokens need expiration, revocation, and replay-protection policies independent of `ChannelId`.
- Sessions surviving reconnects must be restored/re-verified by business logic; never copy the closed Channel's `ConnectionState` verbatim onto a new Channel.

## 8. Attaching State to the Right Lifecycle Events

### Common Lifecycle of a TCP Accepted Child

| Event / API | Common purpose with state |
|---|---|
| `handlerAdded(ctx)` | Prepare handler-local resources; cannot assume Channel is active yet |
| `channelRegistered(ctx)` | Know Channel was attached to an EventLoop |
| `channelActive(ctx)` | Initialize connection state, log ID/endpoint, start idle/handshake per design |
| `channelRead(ctx, msg)` | Read/update state, validate messages, enforce permissions and limits |
| `channelWritabilityChanged(ctx)` | Pause/resume producers if outbound congests |
| `userEventTriggered(ctx, event)` | Handle idle, TLS handshake, or application events |
| `channelInactive(ctx)` | Destroy connection-scoped state, stop timers, fail pending requests |
| `channelUnregistered(ctx)` | Track deregistration; not always equivalent to logout |
| `channel.closeFuture()` | Observe full Channel closure in managers outside the pipeline |

**Do not wait for `channelUnregistered` to free resources of a session that stopped operating** if the application specifies cleanup in `channelInactive`. However, callbacks must match the actual lifecycle: a Channel may never have become active if connect failed; startup errors must be handled on the corresponding `ChannelFuture` and still trigger cleanup.

### Closing the Channel vs. Closing the Business Session

`channel.close()` asks Netty to close the Channel asynchronously, returning a `ChannelFuture`. `closeFuture()` lets you observe when the Channel closed. Calling `close` multiple times is handled safely by Netty at the Channel layer, yet **application state cleanup logic must itself be idempotent**, because timeouts, write failures, and close callbacks can all trigger cleanup.

If the application has sessions spanning multiple connections, `channelInactive` should only **unlink connection <-> session**; never unconditionally revoke the entire account or delete durable sessions unless the protocol truly requires it.

## 9. One EventLoop, One Owner of Mutable State

In standard Netty NIO, after registration a Channel is bound to one `EventLoop`. Each EventLoop can serve many Channels, yet callbacks on that EventLoop execute sequentially.

This enables clean code like:

```java
// Inside a handler invoked only on the chosen EventLoop/ctx executor:
ConnectionState state = ctx.channel().attr(STATE_KEY).get();
if (state != null) {
    state.messages++; // No synchronized needed if only one executor mutates it.
}
```

**Crucial condition:** no other thread mutates `state.messages` concurrently. Some `Attribute<T>` APIs perform atomic operations **on the slot reference** (`getAndSet`, `compareAndSet`), yet they **do not make mutable fields inside the stored object thread-safe**.

Wrong example when using a worker pool:

```java
// Pseudocode: an EventLoop handler and another thread mutate together.
state.messages++;                  // EventLoop
workerPool.submit(() -> state.messages++);  // Worker thread: data race
```

An easier-to-reason-about pattern is returning results to the state-owning executor:

```java
workerPool.submit(() -> {
    Result result = performBlockingWork(); // Offload off EventLoop

    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Channel may have closed while work ran.
        }
        ConnectionState current =
            ctx.channel().attr(STATE_KEY).get();

        if (current == null) {
            return;
        }

        // Update state on the designated owner executor.
        current.messages++;
        handleResult(ctx, result);
    });
});
```

`Result`, `performBlockingWork`, `workerPool`, and `handleResult` are illustrative **application-defined** components. In real systems, also bound task counts, queues, timeouts, cancellation, and submission errors.

Note that `ctx.executor()` can **differ** from `ctx.channel().eventLoop()` when a handler is attached to a dedicated `EventExecutorGroup`. Never scatter mutations to the same object across multiple executors; designate one clear owner and maintain that rule consistently.

### Late Callbacks After Reconnect

Suppose connection A closes and connection B is created for the same user/session; a task from A finishes late. Relying solely on `userId` to write back could accidentally deliver A's result onto B.

Attach a **generation/connection instance ID** to in-flight work and verify it still belongs to the current Channel:

```text
task = (sessionId, connectionGeneration, requestId, work)

onTaskCompleted(task):
    if session.currentGeneration != task.connectionGeneration:
        ignore or handle as stale
    else:
        deliver according to protocol and deadline
```

`ChannelId` helps log the connection, yet by itself does not replace generation checks, deadlines, and business-layer duplicate handling.

## 10. Complete Example: Storing Per-Child State on a TCP Server

The program below uses **Netty 4.1.x**. It opens a TCP server on IPv4 loopback on an OS-chosen port (`0`), launches a TCP client in the same process, and illustrates:

1. Accepted children receive a `ChannelId` and a `ConnectionState` via `AttributeKey`.
2. The client sends three lines: `NAME demo`, `PING`, and `PING`.
3. The server stores a **display label** and increments a per-child message counter, replying `NAME-OK` and then two `PONG`s.
4. When the Channel closes, the server fetches state via `getAndSet(null)` to clean up and log connection duration.
5. Logs include `asShortText()`, `asLongText()`, and addresses; **NAME is only a label, strictly not authentication**.

Self-contained Java code in a project declaring compatible Netty dependencies. Place in `ChannelSessionStateDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ChannelSessionStateDemo {
    private static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("lesson.netty.channel.session-state");

    private static final class ConnectionState {
        final long startedNanos = System.nanoTime();
        String label = "unset"; // Unauthenticated label.
        long pingCount;
    }

    private static void addLinePipeline(SocketChannel channel,
                                        boolean server,
                                        CountDownLatch replies) {
        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(256))
            .addLast(new StringDecoder(CharsetUtil.UTF_8))
            .addLast(new StringEncoder(CharsetUtil.UTF_8));

        if (server) {
            channel.pipeline().addLast(new ServerSessionHandler());
        } else {
            channel.pipeline().addLast(new ClientHandler(replies));
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);
        CountDownLatch replies = new CountDownLatch(3);

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        addLinePipeline(channel, true, replies);
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // Wait only in main, NEVER in handlers.
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();
            System.out.println("Server listening on port " + port);

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        addLinePipeline(channel, false, replies);
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            // Wait for three replies on main; never block EventLoop.
            if (!replies.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive all replies in time"
                );
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ServerSessionHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            channel.attr(STATE_KEY).set(new ConnectionState());

            System.out.println("Accepted channel.shortId=" +
                channel.id().asShortText());
            System.out.println("Accepted channel.longId=" +
                channel.id().asLongText());
            System.out.println("Client endpoint=" +
                channel.remoteAddress());
            System.out.println("Parent channel id=" +
                (channel.parent() == null ? "none" :
                    channel.parent().id().asShortText()));

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            ConnectionState state = ctx.channel()
                .attr(STATE_KEY).get();

            if (state == null) {
                ctx.close();
                return;
            }

            if (message.startsWith("NAME ")) {
                String newLabel = message.substring(5);

                if (!newLabel.matches("[A-Za-z0-9_-]{1,16}")) {
                    ctx.writeAndFlush("ERR invalid label\n");
                    return;
                }

                // Illustrative metadata only. Never treat this as login.
                state.label = newLabel;
                ctx.writeAndFlush("NAME-OK " + newLabel + "\n")
                    .addListener(
                        ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                    );
            } else if ("PING".equals(message)) {
                state.pingCount++;
                ctx.writeAndFlush(
                    "PONG " + state.pingCount +
                    " label=" + state.label + "\n"
                ).addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
            } else {
                ctx.writeAndFlush("ERR unknown command\n");
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            ConnectionState oldState =
                ctx.channel().attr(STATE_KEY).getAndSet(null);

            if (oldState != null) {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - oldState.startedNanos
                );
                System.out.printf(
                    "Closed channel=%s label=%s pings=%d ageMs=%d%n",
                    ctx.channel().id().asShortText(),
                    oldState.label, oldState.pingCount, durationMs
                );
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server child error: " + cause);
            ctx.close();
        }
    }

    private static final class ClientHandler
            extends SimpleChannelInboundHandler<String> {
        private final CountDownLatch replies;

        ClientHandler(CountDownLatch replies) {
            this.replies = replies;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // TCP preserves byte order; decoder splits exact three lines.
            ctx.writeAndFlush("NAME demo\nPING\nPING\n")
                .addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Client received: " + response);
            replies.countDown();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

**Illustrative** output (ChannelId, ports, and cross-thread log ordering may vary):

```text
Server listening on port 45213
Accepted channel.shortId=8d71ab0c
Accepted channel.longId=...
Client endpoint=/127.0.0.1:53011
Parent channel id=6f19ccae
Client received: NAME-OK demo
Client received: PONG 1 label=demo
Client received: PONG 2 label=demo
Closed channel=8d71ab0c label=demo pings=2 ageMs=...
```

Things to verify:

- `STATE_KEY` is declared **once**, yet `channel.attr(STATE_KEY)` reads/writes **on the specific child Channel receiving the message**.
- `ServerSessionHandler` gets a fresh instance per accepted child because it is created inside `ChannelInitializer`.
- `channelActive` initializes state before the server processes incoming lines; `channelInactive` clears state so closed connections do not retain private data.
- `pingCount` increments in inbound frame order on the handler's executor. The `demo` label sent by the client **is not an authentication result**.
- TCP does not split three `read`s into three lines automatically; `LineBasedFrameDecoder` preserves logical boundaries for the handler.
- `StringEncoder` sits ahead of the business handler, so `ctx.writeAndFlush(String)` traverses backward through the encoder.
- `.sync()` and `CountDownLatch.await(...)` appear only in the demo's `main`. Never put blocking waits in `channelRead0` or event loop callbacks.

When running multiple clients concurrently, each child gets its own `ChannelId`, `ConnectionState`, `pingCount`, and lifecycle. Two clients using the same `demo` label still **do not prove they are the same authenticated account**.

## 11. Designing Real Sessions: Requires Authentication and Quotas

The demo uses `NAME` to observe attributes. In production systems, trustworthy state must come from a verified source. Example model:

```java
enum AuthPhase {
    CONNECTED,
    AUTHENTICATING,
    AUTHENTICATED,
    CLOSING
}

final class SecurityContext {
    AuthPhase phase = AuthPhase.CONNECTED;
    String authenticatedPrincipalId; // Set ONLY after SUCCESSFUL authentication.
    long authDeadlineNanos;
    long lastActivityNanos;
}
```

No Netty API authenticates usernames merely because you used `attr`. An `AuthHandler` component must validate certificates/tokens/credentials per protocol, apply rate limits and timeouts, and only then set `phase=AUTHENTICATED`, `authenticatedPrincipalId`, and access permissions.

Necessary decisions:

| Issue | Policy to define |
|---|---|
| Can one user hold multiple connections? | Allow multiple devices/tabs, or restrict per user/session |
| Logged in upon opening Channel? | Cannot infer authenticated from `channelActive` alone |
| Does session survive reconnects? | Tokens, TTL, re-verifying identity, and new generation |
| Does logout close all connections? | Per user, per session, or only current Channel |
| What is idle timeout? | Time without network activity vs. without business requests |
| Permissions change while Channel is open? | Refresh authorization/epoch or force re-auth |
| Metadata contains PII/secrets? | Minimize data; never print tokens or sensitive state into logs |

**Never store plaintext tokens or passwords in `ChannelId`/logs.** If forced to keep sensitive info in state, restrict retention duration, access scope, and cleanup workflows.

## 12. Reconnecting and Mapping Channel <-> Session

Suppose business session `S` is linked to Channel A; after a network drop, Channel B arrives with a valid token for the same session `S`:

```text
Session S (application-level, authenticated)
      |
      +-- generation 12 -> Channel A, id=A (closed)
      |
      +-- generation 13 -> Channel B, id=B (currently active)
```

The application may maintain a registry like `sessionId -> currentConnection`, following strict rules:

1. **Register mappings only after authentication**: never accept a client-supplied session ID without verifying authorization.
2. **Replace generations in a controlled manner**: when B replaces A, a late close callback from A must not delete the mapping pointing to B. Use compare-and-remove, epochs, or verify exact current Channel/reference.
3. **Bound resources**: connection limits per principal/session, TTLs, and queue/attribute sizes.
4. **Handle stale messages**: late-completing requests/timers from Channel A must not automatically write onto Channel B; use request IDs, deadlines, and idempotency.
5. **Service shutdown**: clean up mappings and Channels idempotently on close, shutdown, timeout, or revocation.

Conceptually sound cleanup pseudocode:

```text
onAuthenticated(channel, session):
    generation = session.nextGeneration()
    registry.put(session.id, (generation, channel))

onChannelInactive(channel, generation):
    if registry.get(session.id) == (generation, channel):
        registry.remove(session.id, (generation, channel))
    cleanup connection-owned resources
```

In multi-node systems, an in-JVM registry is insufficient for cluster-wide session decisions. You also need storage/synchronization, routing, and consistency suited to actual requirements.

## 13. Cleanup: Clearing the Attribute Is Not Finished Cleaning Up

A production `ConnectionState` may hold items absent from the demo:

- `ScheduledFuture<?>` for heartbeats, idle timeouts, or authentication deadlines.
- Futures/request trackers for in-flight requests awaiting replies.
- Message queues holding `ByteBuf`s or heavy objects.
- Subscriptions, listeners, reservations, registry entries.
- References to principals/sessions or contexts holding sensitive info.

When stored in an attribute, upon Channel closure release each category **by ownership**:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    ConnectionContext context =
        ctx.channel().attr(CONTEXT_KEY).getAndSet(null);

    if (context != null) {
        context.cancelTimers();
        context.failPendingRequests();
        context.releaseOwnedBuffers();
        context.unregisterIfCurrent(ctx.channel());
    }

    ctx.fireChannelInactive();
}
```

`ConnectionContext`, `CONTEXT_KEY`, and the cleanup methods are **pseudocode of application APIs**, not built-in Netty classes.

Also handle **failure paths before active**: a connect future can fail without `channelActive` ever running, so state initialized early in `handlerAdded`/managers must still be cleaned up if registration/connect fails. On servers, bind future failures must be handled at startup without advertising readiness.

### ByteBuf and Reference Counting

- If a `ByteBuf` already transferred ownership to the outbound pipeline via `write`/`writeAndFlush`, do not release that same ownership again.
- If `ConnectionContext` **itself retains** unsubmitted `ByteBuf`s, it must release them when the queue is canceled/closed. `set(null)` does not automatically release buffers.
- `SimpleChannelInboundHandler<ByteBuf>` auto-releases handled inbound messages after `channelRead0` by default. To use a message in an async task past the callback, `retain()` or copy first and balance `release()`.
- Even a reference-count-correct queue holding `ByteBuf`s can consume unbounded memory without **item/byte caps and timeouts**.

## 14. Backpressure and Per-Channel State

Each TCP child has its own send/receive pace. A slow-reading client can increase pending outbound data; Netty provides `channel.isWritable()` and `channelWritabilityChanged(...)`.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    ConnectionContext state = ctx.channel().attr(CONTEXT_KEY).get();

    if (state != null) {
        if (ctx.channel().isWritable()) {
            state.resumeProducer();
        } else {
            state.pauseProducer();
        }
    }
    ctx.fireChannelWritabilityChanged();
}
```

This is an **architectural example**; `ConnectionContext` and `pauseProducer`/`resumeProducer` must be implemented by the application. When handlers offload work, state updates and producer signals must be serialized via the chosen owning executor.

Distinguish:

- `isWritable() == false` **does not automatically reject new writes**. Producers must stop/throttle.
- `WRITE_BUFFER_WATER_MARK` is Netty's pending outbound throttling threshold, not a hard memory cap for the whole connection.
- Never use a server-wide `paused` flag when only one child is slow; keep flags **per Channel** or per specific data source.
- TLS/codecs, application queues, and kernel sockets have separate buffers; never evaluate total resources from one metric alone.
- A successful write `ChannelFuture` does not prove the client processed the message. If business guarantees are required, enforce application-level ACKs.

## 15. UDP Has No "Per-Channel Session" for Individual Peers

With UDP, `NioDatagramChannel` binds one local endpoint and normally receives datagrams from multiple remotes. Read `DatagramPacket.sender()` to learn the sender of **the current packet**, instead of trying to get a fixed remote from `channel.remoteAddress()` when unconnected.

Suppose two devices send datagrams to a UDP server:

```text
UDP Channel U (local=0.0.0.0:9000)
    attr(CONNECTION_STATE) -> U's state, NOT specifically device A
    packet A.sender()      -> remote A
    packet B.sender()      -> remote B
```

If per-device/peer state is needed, the application must design a **session key** and authenticate data at the application layer. Relying purely on source IP:port fails when NAT rewrites ports or sources are spoofed in certain contexts; plain UDP offers neither TCP connection handshakes nor peer authentication.

A registry keyed by peer/session needs TTLs, quotas, stale-entry eviction, and spoofed-datagram protections. Calling `udpChannel.attr(KEY)` does not automatically create per-peer state.

## 16. Testing with EmbeddedChannel: State Must Be Isolated

`EmbeddedChannel` tests pipelines without opening TCP sockets, ideal for verifying each Channel keeps separate attributes and cleans up state upon closing.

Java example:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;

public final class ChannelAttributeCheck {
    private static final AttributeKey<Integer> COUNT =
        AttributeKey.valueOf("lesson.netty.channel.attribute-count");

    private static final class CountHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.channel().attr(COUNT).set(0);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String msg) {
            Integer previous = ctx.channel().attr(COUNT).get();
            ctx.channel().attr(COUNT).set(previous + 1);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            ctx.channel().attr(COUNT).getAndSet(null);
            ctx.fireChannelInactive();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel first = new EmbeddedChannel(new CountHandler());
        EmbeddedChannel second = new EmbeddedChannel(new CountHandler());

        try {
            first.writeInbound("a", "b");
            second.writeInbound("x");

            if (!Integer.valueOf(2).equals(first.attr(COUNT).get())
                    || !Integer.valueOf(1).equals(second.attr(COUNT).get())) {
                throw new AssertionError(
                    "Attribute state leaked across channels"
                );
            }

            first.close();
            first.runPendingTasks();

            if (first.attr(COUNT).get() != null) {
                throw new AssertionError("State not cleared on close");
            }

            if (!Integer.valueOf(1).equals(second.attr(COUNT).get())) {
                throw new AssertionError(
                    "Closing first affected second channel"
                );
            }
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
```

The test proves **in the illustrative run** that two `EmbeddedChannel`s maintain isolated state, update independently, and closing one does not alter the other's state.

Important limitations:

- `EmbeddedChannel` creates no real TCP connection; this test does not prove `accept`, ports, kernel sockets, NAT, DNS, or TLS handshakes. Test instances may use special `ChannelId` generation (even the same `EmbeddedChannelId`); **do not assert ID inequality** in this test.
- The test verifies pipeline callback/attribute behavior; confirming cleanup on actual connect/bind failures requires integration tests with `Bootstrap`/`ServerBootstrap` and sockets.
- Never write tests assuming `ChannelId.asShortText()` has a specific format or gets reused after some number of Channels.

If tests involve `ByteBuf`s, track ownership and release all buffers remaining in inbound/outbound queues; `finishAndReleaseAll()` cleans up messages left in `EmbeddedChannel`.

## 17. Observability: Logging ID, State, and Sessions Safely

A useful connection-lifecycle log entry:

```text
timestamp=... service=netty-gateway instance=gw-02
event=channel_active channelId=8d71ab0c transport=TCP
local=10.0.0.5:8080 remote=10.0.0.42:51121

timestamp=... service=netty-gateway instance=gw-02
event=session_authenticated channelId=8d71ab0c
principalRef=user-123 sessionRef=session-789

timestamp=... service=netty-gateway instance=gw-02
event=channel_inactive channelId=8d71ab0c
durationMs=42000 pendingRequests=0
```

IDs, addresses, and parameters in the example are **illustrative values**. In production, restrict logging PII, raw tokens, or sensitive data; `principalRef`/`sessionRef` should be safe internal identifiers per data-protection policies.

Commonly needed metrics:

| Metric | Purpose |
|---|---|
| Active / accepted Channels per listener | Assess connection scale |
| Channel opens / closes / errors over time | Detect reconnect storms |
| Connection duration | Analyze flaky connections |
| Unauthenticated vs. authenticated Channels | Control resources and connection-flood attacks |
| Auth success/failure and timeouts | Monitor authentication policies |
| In-flight requests and pending bytes per connection | Spot slow clients and backpressure |
| Remaining timers/queues after close | Detect application leaks |
| Stale completions dropped after reconnect | Verify generation/epoch handling |

**Never attach dynamic `ChannelId` metric labels per connection** in high-connection systems: this creates **high cardinality** and can blow up time-series counts. Use ChannelId in logs/traces; aggregate metrics by service, instance, state, and bounded categories.

## 18. Common Mistakes and Diagnostics

| Symptom / wrong practice | Why it is wrong | Right approach |
|---|---|---|
| Using `ChannelId` as an access token | ID only identifies the Channel, not the authenticated principal | Use auth/session tokens with proper signature/expiry/permission checks |
| Using `asShortText()` as a durable session key | ID is bound to Channel; short text is not meant for persistent identity | Use designed business session IDs with TTLs |
| Sharing one mutable handler across all children | Can mix state/race across connections | Create per-child handlers or thread-safe `@Sharable` |
| Sharing one `AttributeKey` and expecting global shared state | Values live per Channel | Use a dedicated registry if shared data is needed |
| Storing a shared mutable object in multiple Channels' attrs | Still races despite separate attr slots | Create per-Channel state or synchronize properly |
| Treating `channelActive` as logged in | TCP active does not prove TLS/auth | Implement an explicit authentication state machine |
| Trusting client-sent user IDs without verification | Easy identity spoofing | Set principal only after validating credentials/tokens |
| Not cleaning up on `channelInactive` | Timers, queues, registries, ByteBufs leak resources | Idempotent cleanup also covering connect-failure paths |
| Putting `ByteBuf` in attribute then calling `set(null)` | Dropping reference does not release | Manage ref counts by ownership |
| Writing state from worker threads and EventLoop concurrently | Mutable objects are not thread-safe by themselves | Unify on a state-owning executor |
| Reconnect lets A's callback delete B's registry entry | Late callback skipped generation check | Compare-and-remove / epoch |
| UDP storing one user in shared endpoint attr | Multiple peers share one UDP Channel | Maintain per-peer sessions in application protocol |
| Using ChannelId as a metric label | Extremely high cardinality | Put IDs in logs/traces, aggregate metrics |
| Closing one Channel and shutting down shared EventLoopGroup | Breaks all other connections | Owner manages and closes group when entire component stops |

## 19. Practice Exercises and Quick Questions

**Exercise 1 — Observe ChannelId:** Run `ChannelSessionStateDemo` twice. Record `asShortText()`, `asLongText()`, `localAddress()`, and `remoteAddress()`. Prove client port and ID belong to the current Channel, not a user ID.

**Exercise 2 — Two Independent Connections:** Create two clients using the same `demo` label. On each child, send different numbers of `PING`s, then close one Channel. Verify `pingCount`, attributes, and cleanup callbacks of the remaining connection are unaffected.

**Exercise 3 — Simulate Authentication:** Build `AuthPhase` with `CONNECTED`, `AUTHENTICATING`, `AUTHENTICATED`. Allow `BUSINESS_REQUEST` only after a token check simulated with a test double. Explain why `NAME demo` is not a valid login.

**Exercise 4 — Timers and Cleanup:** Add a `ScheduledFuture` sending periodic heartbeats per Channel; cancel the timer on `channelInactive`. Verify no tasks emit messages after close. Never use `Thread.sleep` inside the EventLoop to wait.

**Exercise 5 — Reconnect Race:** In a session registry, have A close and B register a new generation before A's cleanup callback runs. Write a removal check verifying identity/generation, proving A does not remove B.

**Exercise 6 — Reference Counting:** Keep a `ByteBuf` inside queued state for delayed sending. Enforce a queue cap and implement cleanup across send success, timeout, cancellation, and close paths. Use a leak detector/test if supported in the environment.

**Exercise 7 — EmbeddedChannel:** Run `ChannelAttributeCheck`, replace `CountHandler` with a handler intentionally using a shared `static` field. Observe how values mix between two Channels, then fix using per-instance fields or `AttributeKey`.

**Quick Questions:**

1. **Can `ChannelId` be used for authentication?** No; it only identifies a Channel per Netty's contract.
2. **Does a static `AttributeKey` make all Channels share the same value?** No; slots and values are per Channel.
3. **Does `getAndSet(null)` release a `ByteBuf` inside state?** No; ownership and cleanup must be managed explicitly.
4. **Are two handlers from different executors mutating the same object inside an attribute thread-safe?** No; atomic slot access does not mean atomic access to the object's fields.
5. **On reconnect, does the new Channel keep the old ID?** Never rely on that; every new Channel has its own identity.
6. **Does TCP active mean authenticated?** No; application authentication (and TLS handshake if required) is needed.
7. **Does a UDP DatagramChannel keep separate attrs per sender?** No; attributes belong to the Channel, and multiple senders share one endpoint.
8. **Why avoid using ChannelId as a label on all metrics?** Because cardinality explodes when connection counts grow large.

## 20. Summary

**`ChannelId` identifies a Channel; `AttributeKey<T>` accesses typed metadata belonging to a Channel; and business sessions are defined and authenticated by the application.** Properly separating these three layers lets you log and investigate connection issues, organize per-client state, handle reconnects, and reclaim resources without leaking information or mixing data.

In Netty, always define **who owns state, which event creates it, which executor may mutate it, when it expires, and who cleans it up**. In TCP, each accepted child has its own identity and state; in UDP, an endpoint may serve many peers. Combining these principles with codecs, TLS, `ByteBuf`/reference counting, backpressure, and `EmbeddedChannel` testing enables building asynchronous clients/servers with clear lifecycles and controlled correctness and resources.
