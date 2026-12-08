# closeFuture and Tracking Connection Termination

## 1. Why Must You Know Exactly When a Channel Terminates?

In Netty, creating a `Channel`, successfully sending data, and **knowing that the connection has closed** are three different events. A TCP server may remain listening while thousands of child connections arrive and depart. If the application does not properly track each channel's lifecycle, it easily leaves behind stale session state, resources, timers, `ByteBuf` buffers, or incorrect connection counts.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients/servers and understand `EventLoop`, `ChannelPipeline`, handlers, codecs, TCP/UDP, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. The topic of **`closeFuture()`** is the bridge between asynchronous architecture and the responsibility of cleaning up resources when a connection ends.

Three questions must be kept separate:

1. **Who requested closing?** The client, server, handler, timeout, I/O error, or service shutdown?
2. **When has Netty finished closing the channel?** Observable via `Channel.closeFuture()`.
3. **What must the application do after closing?** Cancel tasks bound to the connection, discard session state, update metrics, release application-owned resources, and handle unfinished requests.

**Core definition:** `closeFuture()` is a `ChannelFuture` provided by Netty to **notify when a Channel closes**. Calling `closeFuture()` **does not command the channel to close**. To request closing, call `channel.close()` or `ctx.close()`; to track termination, attach a listener to `closeFuture()` or await the future on an appropriate thread.

## 2. Distinguishing close(), closeFuture(), and Closing on a Write Operation

Three similar-looking snippets carry different meanings:

~~~java
// 1. REQUEST closing the Channel asynchronously.
ChannelFuture closeOperation = channel.close();

// 2. OBSERVE when the Channel closes, regardless of who initiated it.
ChannelFuture closed = channel.closeFuture();

// 3. SEND a final reply, then request closing the Channel.
channel.writeAndFlush("BYE\n")
    .addListener(ChannelFutureListener.CLOSE);
~~~

| API or event | Meaning | When to use |
| --- | --- | --- |
| `channel.close()` | Requests closing the channel; returns a `ChannelFuture` tracking the requested close operation | Server proactively disconnects, shutdown, or error handling |
| `ctx.close()` | Emits an outbound close event from the current handler's position in the pipeline | A handler wants to request closing through the pipeline |
| `channel.closeFuture()` | Future reporting **when this specific channel terminates** | Lifecycle management, tracking disconnects, waiting for server shutdown |
| `channelInactive()` | Inbound callback when the channel transitions to inactive state | Clean up per-connection state inside the pipeline |
| `channelUnregistered()` | Callback when the channel is no longer registered with an event loop | Track registration changes; do not automatically equate with closing |
| `ChannelFutureListener.CLOSE` | Closes the channel after the attached operation completes, even if it failed | Send a final answer and then close |
| `ChannelFutureListener.CLOSE_ON_FAILURE` | Closes the channel only when the attached operation fails | Ordinary reply writes, disconnecting on write errors |

### closeFuture Is Not a Command

~~~java
ChannelFuture observed = channel.closeFuture();

// Only registers an observer; the connection may still be open.
observed.addListener((ChannelFutureListener) future -> {
    onConnectionClosed(future.channel());
});
~~~

In the snippet above, `onConnectionClosed(...)` is an application-defined function. If no one calls close and the connection stays healthy, the listener has no reason to run yet.

**A single close future is shared across the channel's lifecycle:** multiple components can attach listeners to `channel.closeFuture()` to learn when the channel ends. There is no need to spawn a waiting thread per connection; Netty triggers listeners via its future/executor mechanism upon channel closure.

### Result of a Write Differs from Result of a Close

A `writeAndFlush()` call returns the future of **a write operation**, whereas `closeFuture()` reports **the channel lifecycle**. A write operation can succeed while the connection remains open for hours. Conversely, a channel can close due to a network error even if the application never called `close()`.

Even when a write future succeeds, that **does not prove** the client received, decoded, or processed the business reply. When guarantees are needed, the application protocol must include responses, acknowledgments, request IDs, and appropriate retry/idempotency handling.

## 3. Channel Lifecycle: registered, active, inactive, closed

Picture a TCP child channel created after the server accepts a client:

~~~text
Channel created
      |
      v
Registered with EventLoop
      |           channelRegistered()
      v
TCP connection active
      |           channelActive()
      |
      +---- receive data -> channelRead() / channelReadComplete()
      |                       |
      |                    decoder / handler / outbound write
      |
      +---- proactive close / peer close / error / timeout
      |
      v
No longer active
      |           channelInactive() when active state ends
      v
Channel closed, closeFuture completes
      |
      v
No longer registered
                  channelUnregistered() on deregister
~~~

This diagram provides orientation, **not a guarantee of absolute ordering across every callback and listener in every transport**. Active conditions, registration, closing, and notification order also depend on `Channel` type, state when closing, and internal execution paths. Do not build logic assuming `channelInactive()`, `closeFuture()` listeners, and `channelUnregistered()` always fire in one fixed sequence.

### Meaning of the States

| State / API | How to interpret |
| --- | --- |
| `channel.isOpen()` | Channel is still open at Netty's abstraction level; becomes false once fully closed |
| `channel.isRegistered()` | Channel is currently registered with an EventLoop |
| `channel.isActive()` | Channel is in an operational state per transport semantics; for TCP typically connected |
| `channel.closeFuture().isDone()` | Channel has reported completion of its close lifecycle; suitable signal for observing termination |
| `channel.isWritable()` | Writability signal affected by outbound queue and other conditions; **does not** mean the channel is still connected |
| `channel.id()` | Netty identifier of the channel, useful for per-connection logs/metrics |

Never continuously poll `isActive()` in a loop to detect client disconnects. Tracking lifecycle events and `closeFuture()` is far easier to control and much cheaper.

### Closing the Read Side Is Not Always Closing the Entire Connection

TCP permits **half-close**: one side stops sending while still able to receive bytes in the opposite direction. When configured to allow half-closure, Netty can emit an input-shutdown event instead of immediately treating the whole channel as closed. Therefore:

- Do not equate "peer stops sending bytes" with "entire channel closed."
- `closeFuture()` completes only when **the channel is truly closed**, not merely because one TCP direction shut down.
- If the protocol requires supporting half-close, design the reply/close flow for the remaining direction, configure appropriately, and test with real sockets.

For UDP, a channel bound to a port does not represent a handshaked TCP connection per peer. `NioDatagramChannel.closeFuture()` notifies when **the datagram channel** closes, not "sender A just left the session."

## 4. Distinguishing Server Channel and Child Channel

A Netty server using `ServerBootstrap` typically has two lifecycle levels:

~~~text
ServerBootstrap.bind(9000)
          |
          v
Server Channel (NioServerSocketChannel)
          |           closeFuture: server stopped listening
          |
          +-- Child A (NioSocketChannel)
          |      closeFuture: A closed
          |
          +-- Child B (NioSocketChannel)
          |      closeFuture: B closed
          |
          +-- Child C (NioSocketChannel)
                 closeFuture: C closed
~~~

**Waiting on `serverChannel.closeFuture()` does not mean waiting for all accepted child channels to close.** Closing the listening channel stops accepting new connections, yet already-accepted child connections can remain active. For controlled service shutdown, track/coordinate the lifecycle of both the server channel and child channels.

Example on the `main` thread:

~~~java
Channel server = bootstrap.bind(9000).sync().channel();

// Wait until the listening channel is closed by someone.
// This is a blocking operation, suitable on the main lifecycle-management thread.
server.closeFuture().sync();
~~~

`sync()` here does not "close the server"; it **waits** for `closeFuture`. If nothing ever calls `server.close()` (such as a shutdown hook or admin command), `main` may wait indefinitely while the server runs—which is typically expected for a long-running server.

**Strictly avoid** waiting on `closeFuture().sync()` directly on the channel's I/O `EventLoop`: the thread driving I/O is blocked, risking deadlock or Netty throwing `BlockingOperationException`.

## 5. Tracking Closure with Asynchronous Listeners

For child connections, listeners can be attached right when `ChannelInitializer` builds the pipeline:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.closeFuture().addListener((ChannelFutureListener) future -> {
        // This callback triggers when the child channel has closed.
        closedConnectionCounter.incrementAndGet();
    });

    ch.pipeline()
        .addLast(new LineBasedFrameDecoder(1024))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new StringEncoder(StandardCharsets.UTF_8))
        .addLast(new BusinessHandler());
}
~~~

This is an illustrative skeleton: `closedConnectionCounter`, `BusinessHandler`, and bootstrap initialization are application-defined. The counter can be an `AtomicLong` or a lightweight, thread-safe metric recorder.

### Which Thread Does the Listener Run On?

Netty normally executes `ChannelFuture` callbacks on the executor bound to the channel, typically the event loop; if the future is already complete when registering the listener, Netty may invoke the callback immediately or schedule notification depending on executor/context.

Therefore, treat the callback as **short, non-blocking work**:

- Update counters, remove an entry from a thread-safe map, or signal cleanup.
- Never invoke synchronous JDBC, blocking HTTP clients, `Thread.sleep()`, `Future.get()`, or heavy synchronous logging directly inside the callback.
- If cleanup must wait on external services, offload to a bounded executor and track results separately.
- Assume the callback may run concurrently with work on other threads; protect shared state or dispatch operations onto the proper executor.

**Do not let listeners hold unnecessary large references** (e.g., payload collections or `ByteBuf`s). Listeners are retained until the channel lifecycle ends; uncleaned references extend resource lifetimes.

## 6. How to Combine channelInactive and closeFuture?

Both are useful, serving slightly different viewpoints:

| Signal | Best suited for |
| --- | --- |
| `channelInactive(ChannelHandlerContext)` | Reacting **inside the pipeline**: stop connection-scoped work, clear state, notify downstream handlers |
| `channelUnregistered(ChannelHandlerContext)` | Tracking departure from the event loop; distinguish from close if the app manages registration manually |
| `channel.closeFuture().addListener(...)` | Tracking termination **from outside handlers**: registries, metrics, supervisors, or lifecycle managers |
| `closeFuture().sync()` | Waiting for a channel to end on a **management thread, never the event loop** |
| `ChannelGroup` | Grouping multiple channels, managing membership, and issuing bulk shutdown actions |

Example handler holding session state:

~~~java
final class SessionHandler extends ChannelInboundHandlerAdapter {
    private SessionState state;

    @Override
    public void channelActive(ChannelHandlerContext ctx)
            throws Exception {
        state = new SessionState(ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (state != null) {
            state.cancelOutstandingTasks();
            state.releaseOwnedResources();
            state = null;
        }
        ctx.fireChannelInactive();
    }
}
~~~

This is a code skeleton: `SessionState`, `cancelOutstandingTasks()`, and `releaseOwnedResources()` are application-provided components. The handler above does not magically force running async work into "already canceled." If tasks or callbacks were dispatched to other executors, they must check cancellation state and resource ownership.

**Do not clean up the same resource twice** when using both `channelInactive()` and `closeFuture()`. For example, let the handler release per-connection `ByteBuf`s/sessions while the supervisor's listener only decrements metrics or updates a registry. If both sides can trigger cleanup, make operations idempotent or guard with a safe state flag.

## 7. Netty 4.x Example: Server Tracking Connections and Closing After Final Reply

The example below is a line-based TCP server. When the client sends `PING\n`, the server replies `PONG\n` and **keeps the connection open**. When the client sends `QUIT\n`, the server sends `BYE\n` and **closes once the write operation finishes**. Each child channel has a `closeFuture()` listener to update metrics. `ChannelGroup` tracks live connections and aids cleanup on server shutdown.

Requires the corresponding **Netty 4.x** modules on the classpath.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;

public final class ConnectionLifecycleServer {
    private static final ChannelGroup CLIENTS =
        new DefaultChannelGroup("tcp-clients", GlobalEventExecutor.INSTANCE);
    private static final AtomicLong CLOSED_TOTAL = new AtomicLong();

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel server = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // Group automatically removes child channel when closed.
                        CLIENTS.add(ch);

                        // Observe termination of THIS child channel.
                        ch.closeFuture().addListener(
                            (ChannelFutureListener) future ->
                                CLOSED_TOTAL.incrementAndGet()
                        );

                        ch.pipeline()
                            .addLast("idle", new IdleStateHandler(90, 0, 0))
                            .addLast("frame", new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new RequestHandler());
                    }
                });

            // Wait for bind on main, never inside an EventLoop.
            server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on " + server.localAddress());

            // Server keeps running until the listener is closed.
            server.closeFuture().sync();
        } finally {
            if (server != null && server.isOpen()) {
                server.close().sync();
            }

            // Demo: close all remaining child connections.
            // This is a "force close", NOT a full business drain.
            CLIENTS.close().awaitUninterruptibly();

            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();

            System.out.println(
                "Observed child closures: " + CLOSED_TOTAL.get());
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            if ("QUIT".equals(request)) {
                // Wait for final write to complete, then close channel.
                ctx.writeAndFlush("BYE\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            String response = "PING".equals(request)
                ? "PONG\n" : "UNKNOWN\n";

            // Close on write error; keep connection open if write succeeds.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) throws Exception {
            if (evt instanceof IdleStateEvent
                    && ((IdleStateEvent) evt).state()
                        == IdleState.READER_IDLE) {
                // Demo policy: disconnect after 90 seconds with no reads.
                ctx.close();
                return;
            }
            super.userEventTriggered(ctx, evt);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: structured logging without blocking EventLoop.
            ctx.close();
        }
    }
}
~~~

### Tracing Both Scenarios

**Scenario A — Client sends PING:**

~~~text
Client                  Netty child Channel
  |                            |
  |------ PING\n ------------->| LineBasedFrameDecoder -> StringDecoder
  |                            | RequestHandler receives "PING"
  |<----- PONG\n --------------| writeAndFlush + CLOSE_ON_FAILURE
  |                            |
  |                            | Channel remains active if write succeeds
  |------ PING\n ------------->| Can continue exchanging messages
~~~

**Scenario B — Client sends QUIT:**

~~~text
Client                  Netty child Channel
  |                            |
  |------ QUIT\n ------------->| RequestHandler
  |                            | writeAndFlush("BYE\n")
  |<----- BYE\n ---------------| write operation completes
  |                            | ChannelFutureListener.CLOSE
  |                            v
  |                        channel closes
  |                            |
  |                    closeFuture completes
  |                            |
  |                    CLIENTS auto-removes child
  |                    CLOSED_TOTAL increments
~~~

Note: Netty reporting the write succeeded and calling close **does not guarantee** the client application read or processed `BYE`. If the protocol requires final business confirmation, design a dedicated ACK exchange, timeouts, and appropriate processing states.

### Technical Points to Read Carefully

1. `CLIENTS` holds **child channels**, not the server listening channel. When a child closes, `ChannelGroup` automatically removes it from the tracked set.
2. The `closeFuture()` listener updates the total count of closed child channels; it does not run DB cleanup or heavy synchronous logging on the event loop.
3. `IdleStateHandler` emits idle events. `RequestHandler.userEventTriggered()` decides to close; **`IdleStateHandler` does not automatically close connections merely for emitting idle events**.
4. `LineBasedFrameDecoder` handles message boundaries of the TCP stream. One socket read does not equal one complete request.
5. `SimpleChannelInboundHandler<String>` receives decoded strings; there is no need to manually release an inbound `ByteBuf`.
6. `server.closeFuture().sync()` runs on the `main` thread. Never move this blocking wait into an event loop callback.
7. The `finally` block closes remaining children via `CLIENTS.close()`, then stops groups. This is an example of **shutdown resource cleanup**, not a workflow for draining requests, awaiting ACKs, or finishing transactions.

## 8. When Should You Close, and When Should You Only Observe?

Closing a connection is a **protocol and operational decision**, not something to do unconditionally after every request:

| Situation | Potentially appropriate action |
| --- | --- |
| Client sends protocol session-end command | Send final message (if needed), attach close listener after write completion |
| Parser receives oversized frame | Report error or close per protocol rules; do not hold unbounded data |
| No data for an extended period | Use heartbeat/idle policy; decide to close past appropriate threshold |
| Unrecoverable transport error | Log error, close channel, and clean up state |
| Server preparing for shutdown | Stop accepting, drain work, close children, and stop EventLoopGroups |
| Normal request on long-lived TCP connection | Return response and keep accepting requests, do not auto-close |
| Client temporarily slow to read | Apply backpressure; not necessarily close immediately |
| TLS exchanging over connection | Follow security lifecycle and appropriate TLS close policy |

**`ChannelFutureListener.CLOSE_ON_FAILURE` differs from `CLOSE`:** the former only requests closing when the write future fails; the latter requests closing once the operation finishes whether it succeeded or failed. Never use `CLOSE` on every response in a protocol allowing multiple requests over the same connection.

## 9. Detecting Disappeared Clients: closeFuture Is Not Enough for Silent Connections

A common problem: a device suddenly loses power or the network partitions without sending FIN/RST to the server. The server's TCP stack may **not know yet** that the peer vanished. Meanwhile:

- `channel.isActive()` may remain `true`.
- `closeFuture()` has not completed yet.
- No `channelInactive()` may have fired.
- A `writeAndFlush()` does not necessarily fail immediately; data may sit in buffers.

**Therefore, `closeFuture()` is a signal emitted when Netty/transport already knows the channel closed, not a network probe guaranteeing instant detection of every failure.**

### IdleStateHandler and Application-Level Decisions

For connections requiring a heartbeat every 30 seconds, you can configure `IdleStateHandler(readerIdleTimeSeconds, writerIdleTimeSeconds, allIdleTimeSeconds)`. Example:

~~~java
pipeline.addLast(new IdleStateHandler(60, 0, 0));
pipeline.addLast(new ChannelInboundHandlerAdapter() {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {
        if (evt instanceof IdleStateEvent
                && ((IdleStateEvent) evt).state()
                    == IdleState.READER_IDLE) {
            ctx.close(); // App policy: no data received for 60 seconds.
            return;
        }
        super.userEventTriggered(ctx, evt);
    }
});
~~~

If the protocol uses active heartbeats, the server can send `PING` and close only when no valid `PONG` arrives by a deadline, rather than closing purely for a single read-idle period. Heartbeats should also catch cases where a client sends arbitrary noise yet stopped responding to handshake/application pings.

### TCP Keepalive Does Not Replace Business Timeouts

`ChannelOption.SO_KEEPALIVE` can be enabled on accepted child channels. However, detection thresholds are normally dictated by the OS and can be very long, differing from application heartbeat goals. Do not expect default keepalive settings to detect all dead peers within seconds.

### When You Must Distinguish Network Loss from Client-Initiated Close

Applications usually infer from a set of signals:

- Client proactively sent `QUIT`: server observed a termination request in the **application protocol**.
- Server received FIN: peer closed its TCP send stream; not necessarily that the client application finished all work.
- Socket reset: a connection error / abnormal close occurred.
- Idle timeout: **no activity observed** within the configured window; not yet proof the client crashed.
- Connection close future completed: Netty closed the channel; does not automatically specify "who caused the fault" or a business reason code.

To record clear reason statistics, store an **application-determined close reason** in per-channel state or an attribute before proactively closing, while also recording observed exceptions/idle events. Never guess the cause solely from `closeFuture()` completing.

## 10. Proper Resource Cleanup After Connection Closure

When a channel ends, the application must distinguish resources **owned by that connection** from resources **shared across the server**.

| Resource | Needs per-connection cleanup? | Notes |
| --- | --- | --- |
| Per-channel session state / attributes | Yes, if holding resources/large references | Never leave expired state in external registries |
| Session-specific timers | Yes | Cancel scheduled tasks and handle races with already-running callbacks |
| Requests awaiting business results | Yes | Mark canceled/timed out, avoid replying to closed channel |
| `ByteBuf` retained via `retain()` for later work | Yes | `release()` exact number of retains, no double-release |
| Active connection metrics | Yes | Increment/decrement at a unified point, avoid double decrement |
| Shared `EventLoopGroup` | **Do not** close when just one child closes | Only shut down according to server lifecycle |
| Shared DB connection pool / HTTP client | **Do not** close on a single child disconnect | Only close per service lifecycle, except session-dedicated resources |
| Shared pipeline handler with mutable state | Redesign | Avoid holding per-client state in unsafe singleton handlers |

### ByteBuf and Reference Counting

An inbound `ByteBuf` can be a reference-counted object. If a handler hands it to a worker for later processing, ownership must be clear:

~~~java
// Illustrative skeleton inside a handler receiving ByteBuf:
ByteBuf retained = incoming.retainedDuplicate();

try {
    workerExecutor.execute(() -> {
        try {
            processOnWorker(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException e) {
    retained.release();
    ctx.close();
}
~~~

`incoming`, `workerExecutor`, and `processOnWorker` are defined by the application. Since `SimpleChannelInboundHandler<ByteBuf>` auto-releases the original message after the callback by default, holding `retainedDuplicate()` for the worker transfers ownership; **avoid multiple threads concurrently modifying shared memory**. Even if the client closes before the worker finishes, the worker must still release its own buffer in `finally`.

Closing a channel **does not automatically make every `ByteBuf` held separately by the application vanish**. Cleanup must remain guaranteed regardless of whether the network channel is still alive.

### Idempotent Cleanup

An atomic flag can be used if the same resource set may be cleaned up from multiple callbacks:

~~~java
private final AtomicBoolean cleaned = new AtomicBoolean();

void cleanupOnce() {
    if (!cleaned.compareAndSet(false, true)) {
        return;
    }
    // Clean up resources genuinely owned by this object.
    cancelTimers();
    releaseOwnedBuffers();
    removeSessionMapping();
}
~~~

This is a code skeleton; cleanup method names are provided by the application. Cleanup must follow exact ownership, independent of whether the channel's `isActive()` flips before or after another callback.

## 11. Controlled Shutdown: Send Last Response, Drain, and Shut Down

A production server typically needs a clearer shutdown workflow than calling `clients.close()` immediately.

### 11.1. Stop Accepting New Connections

First, close the **server listening channel** to stop accepting new clients:

~~~java
serverChannel.close().addListener(
    (ChannelFutureListener) f -> {
        // Signal: listener has stopped. Do not block inside this callback.
    }
);
~~~

Closing the listener **does not force** every child channel to stop immediately; already-accepted clients may still need to finish work.

### 11.2. Stop Accepting More Requests or Announce Service Shutdown

Depending on application contracts, you can:

- Set a server draining flag; reject or stop accepting new requests.
- Send notices like `SERVER_SHUTTING_DOWN` if the protocol supports it.
- Bound the drain window and in-flight request count.
- Pause reads on certain channels under a conditional backpressure strategy; never turn off `AUTO_READ` without a path to resume or terminate.

### 11.3. Wait for Essential Work, Handle Timeouts

Wait **outside the I/O EventLoop** or use asynchronous callbacks. When a deadline is configured, define an explicit policy for unfinished requests upon expiration. Never wait forever on an external task whose connection is lost.

### 11.4. Close Children and Release Event Loops

After draining or hitting the deadline, request closing remaining children. Use `ChannelGroup` to manage the set and close as a group:

~~~java
// Execute on the shutdown-coordinator thread, never on an I/O EventLoop:
ChannelGroupFuture result = clients.close();
result.awaitUninterruptibly();

// Only after channel lifecycles have been handled:
workerGroup.shutdownGracefully().sync();
bossGroup.shutdownGracefully().sync();
~~~

This snippet assumes `clients`, `workerGroup`, and `bossGroup` were created by the application; `ChannelGroupFuture` must be imported. Note that **`clients.close()` is a close request, not an automatic drain of all business work**; draining must happen beforehand if required.

`EventLoopGroup.shutdownGracefully()` shuts down Netty's executors/tasks, yet does not replace defining when business work is finished, which data must be persisted, or whether clients received final responses.

### TLS and close_notify

With TLS, beyond the TCP lifecycle there is also the encrypted session lifecycle and secure close rules. `SslHandler` manages TLS in the pipeline; closing a connection may require exchanging TLS `close_notify` depending on how closure is initiated and protocol requirements. **`closeFuture()` only reports that the Netty Channel closed**, not proof that the peer read the final application message or properly handled TLS close_notify.

When specific TLS behavior must be guaranteed, test handshakes, TLS termination, and network errors on real channels; never rely solely on `isDone()`.

## 12. Testing closeFuture with EmbeddedChannel

`EmbeddedChannel` is well suited to testing close logic, listeners, and pipeline callbacks without real TCP sockets.

Netty 4.x example:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.embedded.EmbeddedChannel;

import java.util.concurrent.atomic.AtomicInteger;

public final class CloseFutureCheck {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notifications = new AtomicInteger();

        try {
            ChannelFuture observedClose = channel.closeFuture();
            observedClose.addListener(
                (ChannelFutureListener) f ->
                    notifications.incrementAndGet());

            // Simply retrieving closeFuture does not close the channel.
            if (observedClose.isDone()) {
                throw new AssertionError("Already closed unexpectedly");
            }

            // Request closing once.
            ChannelFuture closeOperation = channel.close();
            channel.runPendingTasks();

            if (!closeOperation.isSuccess()) {
                throw new AssertionError("Close operation failed");
            }
            if (!observedClose.isDone()) {
                throw new AssertionError("closeFuture not completed");
            }
            if (notifications.get() != 1) {
                throw new AssertionError("Close listener not observed");
            }

            System.out.println("PASS: closeFuture completed");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies that **registering a listener does not automatically close the channel**, whereas calling `close()` causes `closeFuture()` to complete inside the EmbeddedChannel environment. It **does not simulate** exact FIN/RST, TCP half-close, TLS close_notify, or a silently dropped peer.

Another test should verify a handler using `writeAndFlush("BYE\n").addListener(CLOSE)`: the outbound reply must be accurate, and the channel must close upon completion. When inspecting outbound `ByteBuf`s obtained from `EmbeddedChannel.readOutbound()`, the test must `release()` each retrieved buffer.

### Testing with Real TCP Sockets

To verify real disconnects, write integration tests:

1. Start the server on an OS-assigned ephemeral port, e.g., bind `127.0.0.1:0`.
2. Connect using a JDK `Socket` or Netty client; receive and verify responses.
3. Close the client socket normally; confirm the server child's `closeFuture()` completes within a controlled timeout.
4. Trigger abnormal disconnect/RST in a separate test if the environment permits; compare error causes observed by the handler.
5. Verify the server listener stays active when one child closes.
6. Close the listener; confirm the listener closeFuture is observed, child channels follow the shutdown policy, and event loop groups shut down.
7. Include idle-policy tests on real sockets; do not expect every network drop to be detected instantly.

**Avoid writing tests that simply sleep and assert.** Use timeout-bounded futures/latches **on the test thread**, paired with conditions and connection counts; never call `sync()` from the I/O thread serving that channel.

## 13. Metrics and Diagnostics

If a service suffers session leaks or "connections remain active even though clients vanished," record these metrics:

| Metric / event | Purpose |
| --- | --- |
| Accepted child channels count | Measure rate of new connections |
| Active child channels count | Track total active connections |
| Total completed child closeFutures | Count finished connection lifecycles |
| Application-tagged close reasons | Distinguish QUIT, idle, parser error, shutdown, write failure |
| Per-connection lifetime | Spot connections closing too fast or hanging too long |
| Retained pending requests / session state | Find uncleaned resources after disconnect |
| `Channel.isWritable()` and write queues | Detect slow clients and outbound pressure |
| Event-loop lag and worker queues | Diagnose blocking cleanup/handler callbacks |
| TLS handshake/close errors | Inspect security errors and session teardown |

**Pick one unified point to increment/decrement the connection gauge.** If incremented in `channelActive()`, decrement correspondingly in `channelInactive()` with state protection, or use a registry with clear add/remove rules. Never decrement the gauge in both `channelInactive()` and a `closeFuture()` listener and accidentally double-count.

Another pitfall is tagging metric labels with each `channel.id()`: high connection counts cause metric cardinality explosions. Use IDs in logs/traces where needed, and aggregate metrics by transport, server/client role, close reason, or service group.

## 14. Common Misunderstandings

| Misunderstanding | Truth to remember |
| --- | --- |
| "Calling `channel.closeFuture()` closes the channel." | Only fetches the observer future; to close, call `close()` or an equivalent action |
| "`channel.close()` always closes immediately before returning." | It is an asynchronous API; observe its future when confirmation is needed |
| "A `closeFuture` listener can perform synchronous JDBC." | Callbacks can run on the event loop; keep short and offload blocking work |
| "`closeFuture().sync()` is fine inside any handler." | Never wait synchronously on the channel's I/O event loop |
| "Server `closeFuture` completing means all clients closed." | Listener and accepted children have independent lifecycles |
| "`channelInactive()` and `channelUnregistered()` are one event." | Inactive reflects active status; unregistered reflects leaving the event loop |
| "If a TCP client goes silent, `closeFuture` must complete instantly." | A silently dead peer may not be detected by TCP yet |
| "`IdleStateHandler` automatically closes idle clients." | It emits idle events; the application decides how to react |
| "`CLOSE` and `CLOSE_ON_FAILURE` are the same." | CLOSE closes upon write completion; CLOSE_ON_FAILURE closes only on failure |
| "Writing the response and closing means the client processed it." | Write futures do not confirm peer processing |
| "Closing the channel auto-releases every ByteBuf held on workers." | Buffers retained by the app still require explicit release per ownership |
| "`EmbeddedChannel` suffices to test network loss and TLS `close_notify`." | Integration tests on real sockets/TLS are needed for transport behavior |
| "A UDP channel's `closeFuture` notifies when one device stops sending." | It reports the UDP channel itself closing, not individual peers |

## 15. Scenario Exercises

**Scenario 1.** A server calls `channel.closeFuture().addListener(...)` to monitor a client, yet never calls `close()`. A client keeps sending requests steadily.

**Conclusion:** the listener keeps waiting until the channel actually closes. Attaching a listener does not interfere with the connection.

**Scenario 2.** A server replies `PONG\n` via `ctx.writeAndFlush(response).addListener(CLOSE)`. The client wants to send multiple `PING`s over the same TCP connection.

**Problem:** every reply closes the channel. If the protocol expects a long-lived connection, perform a normal write and use only `CLOSE_ON_FAILURE` to close on write errors.

**Scenario 3.** While closing the listening channel for a rolling deployment, some clients keep sending data. Why?

**Explanation:** the server channel is not the child channels. A separate drain/close procedure for accepted connections is needed.

**Scenario 4.** An IoT device loses power without sending FIN/RST; the server has no idle timeout. After 10 seconds, `isActive()` is still true.

**Explanation:** TCP has not detected the peer vanished. Use heartbeats/idle policies, application deadlines, and, if appropriate, TCP keepalive. Never rely on `closeFuture` as an instant network-loss detector.

**Scenario 5.** A `closeFuture` listener decrements the active connection gauge, while `channelInactive()` also decrements it.

**Problem:** double counting. Choose a single accounting mechanism or protect cleanup idempotently.

**Scenario 6.** A worker receives `ByteBuf.retain()`, and then the channel closes before the worker finishes. Who releases the buffer?

**Answer:** whichever party owns the retained reference must release it when finishing/canceling work; `closeFuture` does not replace that responsibility.

**Scenario 7.** A UDP server bound to port 9999 receives datagrams from two devices. Device A stops sending; does `NioDatagramChannel.closeFuture()` complete?

**No.** The UDP channel stays open to receive from B; per-peer timeout/session logic is needed to track device state.

### Implementation Checklist

- [ ] Distinguish the `close()` operation future from the `closeFuture()` lifecycle future.
- [ ] Know that the server listener and each child channel must be tracked separately.
- [ ] Attach brief listeners that do not block the event loop; use `channelInactive()` for pipeline cleanup.
- [ ] Send final responses with `writeAndFlush(...).addListener(CLOSE)` when the protocol requires closing after replying.
- [ ] Do not automatically close every connection simply because one request finished.
- [ ] Use idle/heartbeats to detect silent peers per SLA rather than waiting forever on `closeFuture`.
- [ ] Clean up sessions, timers, pending tasks, and `ByteBuf`s by ownership, avoiding double cleanup.
- [ ] Follow the sequence: stop accepting, drain, close children, then shut down EventLoopGroups.
- [ ] Test callback logic with `EmbeddedChannel` and FIN/RST, timeouts, and TLS with real sockets.
- [ ] Record active/closed connection counts and close reasons from one consistent location.

**Takeaway:** `close()` **requests closing**, `closeFuture()` **notifies when the channel closed**, and `channelInactive()` is **a lifecycle event inside the pipeline**. The three tools complement one another. To properly track connection termination in Netty, separate server/child channels, avoid blocking the event loop, establish idle/timeout policies, and clean up resources by ownership; during shutdown, decide explicitly how unfinished requests are handled rather than just awaiting a single future.
