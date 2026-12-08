# Managing Multiple Channels with ChannelGroup

A Netty TCP server typically has **one listening `Channel`** and many **child `Channel`s**, each representing a client connection. When you need to broadcast a notice to all clients, disconnect a group of sessions, or clean up thousands of connections during shutdown, manually maintaining a `Channel` list and iterating over it easily causes concurrency bugs, forgotten closed connections, and improper `ByteBuf` handling.

Netty provides `ChannelGroup` (commonly implemented by `DefaultChannelGroup`) to **manage a collection of Channels**, perform bulk operations across multiple Channels, and track results with `ChannelGroupFuture`. This lesson belongs to the **Channel and Lifecycle** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module: building asynchronous clients/servers, understanding `EventLoop` and pipelines, managing buffers and reference counting, handling backpressure, and testing with `EmbeddedChannel` without blocking the event loop.

> **Core Idea:** `ChannelGroup` manages **membership and bulk operations** over `Channel`s. It **does not** define who is authorized to receive data, does not solve rate limiting on its own, does not guarantee clients processed messages, and does not replace managing business session state.

## 1. Why Not Maintain Your Own Channel List?

An initial approach might add each `Channel` to an `ArrayList<Channel>` on connect and loop over it to broadcast. That approach has several problems:

- Clients can disconnect abruptly; without timely removal, the list retains dead channels.
- Multiple worker `EventLoop`s may add/remove/iterate concurrently; `ArrayList` provides no thread safety.
- Sending to one client may succeed while failing for another; individual results must be tracked.
- Broadcasting a reference-counted `ByteBuf` is not as simple as passing one object to many connections.
- On shutdown, the server must stop accepting, close child channels in bulk, and handle connections arriving mid-shutdown.
- One slow-reading client can inflate outbound queues even while other connections remain healthy.

`DefaultChannelGroup` solves **thread-safe collection management, automatic removal of closed channels, and bulk command dispatch**. **Resource caps, access permissions, send/error policies, and graceful shutdown** still belong to the application.

## 2. Where Does ChannelGroup Sit in Netty's Architecture?

~~~text
                         ServerBootstrap
                                |
                       listening Channel
                        boss EventLoop
                             accept
                                |
                 +--------------+--------------+
                 |              |              |
             Child A         Child B        Child C
           worker loop 1   worker loop 2  worker loop 1
                 |              |              |
            pipeline A     pipeline B     pipeline C
                 |              |              |
                 +--------------+--------------+
                                |
                    DefaultChannelGroup
                    ("connected-clients")
                       /       |       \
                 Channel A  Channel B  Channel C
                                |
                         writeAndFlush(...)
                         close() / disconnect()
~~~

`ChannelGroup` **is not an `EventLoopGroup`**:

| Concept | Responsibility | Example |
| --- | --- | --- |
| `EventLoopGroup` | Provides event loops and assigns threads to drive I/O | `new NioEventLoopGroup()` |
| `EventLoop` | Drives I/O and callbacks for multiple channels | Worker EventLoop of children A and C |
| `Channel` | One connection or transport endpoint | Client A's `SocketChannel` |
| `ChannelPipeline` | Handler chain dedicated to one channel | Frame decoder -> business handler |
| `ChannelGroup` | Collection of multiple `Channel`s for bulk actions | Broadcast notice to A/B/C |
| `ChannelGroupFuture` | Aggregate future for bulk group operation results | Inspect which children succeeded/failed writing or closing |

A `ChannelGroup` can hold channels driven by **different EventLoops**. It creates no I/O threads and does not collapse all channel callbacks into one callback. `writeAndFlush` operations still traverse **each channel's own pipeline and outbound mechanism**.

### Which Group Holds the Parent, and Which Holds Children?

It is possible to put both `ServerChannel` (listening channel) and non-server `Channel`s into one `ChannelGroup`. However, for business broadcast operations, it is usually better to:

- Hold the **listening channel** in a dedicated server-management variable/component.
- Use a `ChannelGroup` for active **child TCP channels**.
- If separate groups are needed per tenant/chat room/connection type, let the application manage membership after authentication; never treat a socket connecting successfully as proof of authorization.

`ChannelGroup` write/broadcast operations target **non-server channels**. Closing a `ChannelGroup` containing the parent server channel also affects the listening socket; avoid mixing them if you want to stop accepting connections and drain clients in **two independent phases**.

## 3. Creating DefaultChannelGroup and Managing Membership

A common group setup:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients = new DefaultChannelGroup(
        "connected-clients",
        GlobalEventExecutor.INSTANCE,
        true); // stayClosed: once group closes, newly added children are closed
~~~

Three constructor arguments:

- `"connected-clients"` is a name distinguishing the group for observation and debugging; it does not automatically become a metric or policy.
- `GlobalEventExecutor.INSTANCE` is an `EventExecutor` used to notify results of certain group operations. **It does not replace worker EventLoops used to read/write TCP.** If you prefer not to rely on the global executor, pass an appropriate application-managed executor.
- `stayClosed = true` is a useful shutdown policy: after the group has `close()`d, any channel added to it gets closed instead of slipping past connection cleanup. This option **does not** automatically stop accepting on the listening socket; you still need to close the parent.

### Adding a Child in channelActive

When a connection starts, you can register it into the group inside a handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.group.ChannelGroup;

final class MembershipHandler extends ChannelInboundHandlerAdapter {
    private final ChannelGroup clients;

    MembershipHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        clients.add(ctx.channel());
        ctx.fireChannelActive(); // Keep event flowing to downstream inbound handlers.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        // DefaultChannelGroup auto-removes channel when closeFuture completes.
        ctx.fireChannelInactive();
    }
}
~~~

`DefaultChannelGroup` registers a listener on `Channel.closeFuture()` and **automatically removes the channel from the group when it closes**. Thus there is no need to maintain a second `HashSet` just to purge dead channels. You can still call `clients.remove(channel)` whenever business logic wants to remove membership **before the connection closes** (e.g., a user leaves a chat room while keeping the TCP connection open).

Important distinctions:

- `clients.add(channel)`: adds membership; **does not** send notifications or authenticate the user.
- `clients.remove(channel)`: removes membership; **not** equivalent to `channel.close()`.
- `channel.close()`: closes the connection; `DefaultChannelGroup` auto-removes membership when the close future completes.
- `clients.close()`: requests **closing the channels in the group**, returning an aggregate future to track.

A group modified concurrently by multiple EventLoops should treat `size()` and iterations as **point-in-time observations**, not consistent transactional snapshots. If exact per-tenant statistics or quotas are required, the application needs synchronization matching business rules.

## 4. Key ChannelGroup Operations

| API | Meaning | Things to remember |
| --- | --- | --- |
| `add(channel)` | Adds a channel to the group | Closed channels are auto-removed via close future |
| `remove(channel)` | Removes one channel from the group | Does not automatically close the connection |
| `contains(channel)` / `size()` | Membership check / current element count | Does not replace authorization checks or consistent snapshots |
| `write(message)` | Writes data to non-server channels without flushing yet | Use only with a matching flush strategy |
| `flush()` | Requests flushing queued writes on non-server channels | Does not mean peers processed them |
| `writeAndFlush(message)` | Writes and flushes on non-server channels | Returns `ChannelGroupFuture` wrapping individual write futures |
| `writeAndFlush(msg, matcher)` | Writes to channels matching condition | `ChannelMatcher` selects recipients; does not provide authorization |
| `close()` | Closes channels in the group | Typically used in the child-closing phase of shutdown |
| `disconnect()` / `deregister()` | Bulk transport/lifecycle operations | Never substitute mechanically for `close()` |
| `newCloseFuture()` | Tracks when channels currently in the group close | Does not command closing; understand which channels are tracked |

`ChannelGroupFuture` is an **aggregate result**, not a single shared connection. The inner `ChannelFuture`s belong to individual channels and can succeed or fail independently.

### Broadcasting to All Clients

With `StringEncoder` installed in each child's pipeline, the application can broadcast the same string to the whole group:

~~~java
ChannelGroupFuture writes =
        clients.writeAndFlush("SERVER: Hello everyone!\n");

// Non-blocking send; writes will complete after corresponding write futures
// finish within Netty's scope.
~~~

`String` is a non-reference-counted object, and each child's `StringEncoder` encodes it into an outbound `ByteBuf`. The string needs the `\n` delimiter because the example protocol uses line-delimited messages. If the protocol uses length-prefixing, an appropriate encoder must sit in **each client's** pipeline.

**Never infer that `writeAndFlush` sent a "single TCP packet."** TCP is a byte stream; the receiving decoder still splits messages. A successful `ChannelGroupFuture` also does not prove every client displayed or processed the message: that requires an application-protocol ACK.

### Selective Broadcast: ChannelMatcher

A chat room use case is **sending to all clients except the sender**:

~~~java
import io.netty.channel.group.ChannelMatchers;

clients.writeAndFlush(
        "USER_A: hello\n",
        ChannelMatchers.isNot(senderChannel));
~~~

`ChannelMatchers.isNot(...)` filters by **Channel object**. It does not verify whether the sender has broadcast permission. When sending by authorization, maintain authenticated identity state and construct a `ChannelMatcher` enforcing your authorization rules.

Example selecting connections that are active and currently able to accept more outbound data at check time:

~~~java
import io.netty.channel.group.ChannelMatcher;

ChannelMatcher currentlyWritable =
        ch -> ch.isActive() && ch.isWritable();

clients.writeAndFlush(
        "METRIC: sample\n",
        currentlyWritable);
~~~

This is strictly a **best-effort** policy: non-writable clients are **skipped**, so data may be lost from a business standpoint. `isWritable()` status can also flip immediately after selection. For notifications requiring guaranteed delivery, use bounded queues, application ACK/retry mechanisms, and resumption when writable returns; never treat a matcher as a reliable delivery protocol.

## 5. Tracking Bulk Results with ChannelGroupFuture

Broadcasts can partially fail: client A succeeds, B already closed, C hit an I/O error. `ChannelGroupFuture` lets you inspect **individual Channel futures**, rather than collapsing all errors into vague info.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

ChannelGroupFuture broadcast =
        clients.writeAndFlush("SERVER: Maintenance soon\n");

broadcast.addListener((ChannelGroupFutureListener) result -> {
    if (!result.isSuccess()) {
        for (ChannelFuture one : result) {
            if (!one.isSuccess()) {
                // Example: count error only, avoid printing payloads or tokens.
                recordWriteFailure(one.channel(), one.cause());
            }
        }
    }
});
~~~

`recordWriteFailure` is an application-written observation function; the snippet illustrates reading the future. When the group has no matching recipients, the future set may be empty, so never conclude "sent successfully to at least one recipient" from overall status alone.

**Note on callbacks and threads:** a group listener can run on the executor configured for the group, **not necessarily the EventLoop of every channel**. If the listener updates per-channel state, dispatch that work back to `channel.eventLoop().execute(...)` or use appropriate thread-safe mechanisms. Never block the callback with `await()`, `sync()`, blocking JDBC, or long CPU loops.

`isPartialSuccess()` and `isPartialFailure()` can describe mixed success/failure results. Even so, business criteria must evaluate per recipient: a "partially successful" broadcast must decide whether to retry, skip, or mark the recipient offline, while avoiding uncontrolled duplicate sends.

## 6. Complete Example: TCP Broadcast Server with ChannelGroup

The example below builds a Netty 4.x server serving multiple TCP clients on `127.0.0.1:9000`, using a **UTF-8 one-command-per-line** protocol:

- `MSG <text>`: broadcasts to all clients **except the sender**; the sender receives `QUEUED` (meaning the server accepted processing the command, not that every recipient ACKed).
- `QUIT`: returns `BYE` and closes that connection.
- Other commands: replies `ERR:UNKNOWN_COMMAND`.

The server uses one `ChannelGroup` for child channels, `LineBasedFrameDecoder` to split line boundaries accurately, and `StringDecoder`/`StringEncoder` to convert bytes <-> text. Each connection has its own pipeline.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelMatchers;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class GroupBroadcastServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // stayClosed=true guards race between close() and newly added child.
        ChannelGroup clients = new DefaultChannelGroup(
                "active-clients", GlobalEventExecutor.INSTANCE, true);

        Channel listening = null;
        try {
            listening = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast("frame",
                                    new LineBasedFrameDecoder(4096));
                            ch.pipeline().addLast("textIn",
                                    new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("textOut",
                                    new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("chat",
                                    new BroadcastHandler(clients));
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Main thread, not an EventLoop callback.
                    .channel();

            Channel server = listening;
            Runtime.getRuntime().addShutdownHook(
                    new Thread(server::close, "stop-listening"));

            System.out.println("Broadcast server at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }

            // Demo closes all children immediately on server stop.
            // Production must drain critical messages before close.
            clients.close().awaitUninterruptibly();

            bosses.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }

    static final class BroadcastHandler
            extends SimpleChannelInboundHandler<String> {

        private final ChannelGroup clients;

        BroadcastHandler(ChannelGroup clients) {
            this.clients = clients;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            clients.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if ("QUIT".equals(command)) {
                ctx.writeAndFlush("BYE\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            if (command.startsWith("MSG ")) {
                // Demo only: production needs auth, quotas,
                // send rate limiting, and content validation.
                String text = command.substring(4);
                String from = ctx.channel().id().asShortText();
                String message = from + ": " + text + "\n";

                clients.writeAndFlush(
                        message, ChannelMatchers.isNot(ctx.channel()));
                ctx.writeAndFlush("QUEUED\n");
                return;
            }

            ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: controlled logging, record metrics.
            ctx.close();
        }
    }
}
~~~

### Why Does the Example Avoid Manually Iterating a Set?

- When a client connects, `channelActive` adds the child to `clients`. Other workers can add children simultaneously; `DefaultChannelGroup` is built for concurrent membership operations.
- `clients.writeAndFlush(...)` selects matching children and dispatches outbound events through each child's own pipeline. `StringEncoder` is present in every pipeline, so `String` messages are converted to bytes.
- When a client sends `QUIT`, `ChannelFutureListener.CLOSE` closes the channel after the reply write completes. `DefaultChannelGroup` automatically removes the closed channel from the group.
- When the listening channel closes, the demo enters `finally`, closes remaining children, and shuts down `EventLoopGroup`s. No `sync()`/`await()` is called inside handlers.
- `ChannelGroup` holds only children in the example; the listening channel cannot be mistakenly broadcast to or closed via a business group.

**Note on broadcasts and races:** a channel can leave the group right after the matcher checks it, so an individual write future can still fail. Moreover, `QUEUED` only confirms the server's processing branch queued the sends; reporting "all members received" requires an application-protocol delivery/ACK mechanism.

## 7. ByteBuf, Reference Counting, and Broadcasting

Sending `String` via `StringEncoder` as above avoids making handler authors manage `ByteBuf` per recipient. However, binary protocols often send `ByteBuf` directly. **A reference-counted `ByteBuf` must never be naively written as the same instance to multiple Channels and released arbitrarily.**

In Netty 4.x's `DefaultChannelGroup` implementation, `write(...)`/`writeAndFlush(...)` handle creating appropriate duplicates per recipient and releasing the message's original reference. Therefore, once handing a `ByteBuf` to the group, **do not manually release** the original object afterward:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf payload = Unpooled.copiedBuffer(
        "BROADCAST\n", StandardCharsets.UTF_8);

// Channels receiving ByteBuf must have compatible outbound pipelines.
clients.writeAndFlush(payload);

// Do NOT call payload.release() here: ownership moved into the group.
// Do NOT modify/write to payload after handing it to the group.
~~~

If **different bytes** must be sent to each client, create separate messages or manage `retainedDuplicate()/retain()/release()` strictly per ownership contracts. If you need to reuse the data after broadcasting, copy the data or retain a separate reference **before** transferring ownership; never keep reading/writing a handed-over buffer without lifecycle control.

On inbound, `SimpleChannelInboundHandler<ByteBuf>` auto-releases messages after `channelRead0()` by default. If a handler keeps the buffer for async sending or longer than the callback, retain/copy appropriately. When using `ChannelInboundHandlerAdapter` and **consuming** a `ByteBuf` without forwarding, release it yourself. Leaks and double-releases can grow direct memory or throw `IllegalReferenceCountException`.

## 8. Broadcasting Does Not Mean Backpressure Is Solved

A ChannelGroup facilitates **one-to-many sending**, yet does not cap total pending data. Suppose a server has 5,000 clients, each reading slowly while the server broadcasts continuously:

- Each client has its own outbound buffer; writes not yet pushed to sockets can pile up.
- `Channel.isWritable()` and `WriteBufferWaterMark` detect pending outbound thresholds; they do not automatically force an upstream message producer to stop emitting.
- A single `clients.writeAndFlush(...)` call can queue operations across thousands of channels, generating heavy CPU/memory load.
- `isWritable()` is a signal of outbound capacity, **not** an ACK that clients processed the message.

Policies often need to be combined:

| Delivery requirement | Policy to consider |
| --- | --- |
| Best-effort notices | Send only to active/writable channels; accept drops and count skipped sends |
| Must-deliver notices | Message IDs, application ACKs, durable/bounded queues, and idempotent retries |
| Very slow receiver | Pause producer, cap queues, or proactively close policy-violating peers |
| Tenant-sensitive data | Partition groups / check permissions before sending; never broadcast globally |
| Too many connections | Connection quotas, admission control, and monitoring group size/traffic |
| Graceful shutdown | Stop accepting, stop producers, drain bounded in-flight, close children, shut down groups |

Example reacting to writability changes inside **each child handler**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean canAcceptMore = ctx.channel().isWritable();

    // Application implements producer throttling logic.
    updateSubscriptionProducer(ctx.channel(), canAcceptMore);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateSubscriptionProducer` is an illustrative function, not a Netty API. Turning off `AUTO_READ` on a child alone still leaves data in kernel buffers; managing inbound flow and outbound congestion must be designed per protocol rather than relying on a single operation.

**Do not run heavy bulk-sending work inside an EventLoop:** encoding per-recipient messages for thousands of recipients, running synchronous queries to filter recipients, or heavy stats can stall the I/O thread. Reduce per-loop work, consider recipient partitioning, batching/cadence, and bounded executors. Also never dump every channel's `writeAndFlush` into an unbounded application queue.

## 9. ChannelGroup Does Not Replace Authentication, TLS, and Session Management

`ChannelGroup` knows only about `Channel` objects, not user identities or roles.

- **Add to privileged groups only after authentication.** `channelActive()` confirms the TCP channel works, not that TLS handshakes or login succeeded.
- With TLS, `SslHandler` must sit at the right place in the pipeline; only after handshake and application authentication does the application grant membership authorized to receive data.
- A user may hold **multiple connections** (multiple devices) or reconnect and receive a new `ChannelId`. Thus `ChannelId` is not a durable user ID.
- When groups manage tenant/room membership, verify permissions on both join and publish. Prevent clients from picking arbitrary tenant IDs without authentication.
- If enforcing "one session per user," the application needs a registry/session-replacement logic and race handling; `ChannelGroup` does not enforce this rule automatically.

Example sensible event sequence:

~~~text
TCP accept
  ↓
child pipeline + SslHandler (if using TLS)
  ↓
TLS handshake OK
  ↓
authenticate application user
  ↓
authorize room / tenant
  ↓
ChannelGroup.add(channel) into authorized group
  ↓
receive and broadcast bounded messages
  ↓
channelInactive / closeFuture → auto-leave group
~~~

**Avoid mixing up the order:** the `BroadcastHandler` sample above adds the channel right on active **solely to teach membership**. It is **not** a secure pattern for public servers because authentication is absent. Production must move join logic downstream of valid identity and permissions.

## 10. Graceful Shutdown with Parent, Child, and ChannelGroup

Lifecycle management normally requires a clearer **order** than a single `clients.close()` call:

1. **Mark server as shutting down** to reject new connections/requests per policy.
2. **Close the listening channel** to stop accepting; new children may still appear from nearly simultaneous accepts.
3. **Stop upstream producers**, send session-termination notices if protocol requires and while writable.
4. **Wait with a deadline** for critical messages/ACKs; never wait indefinitely on an EventLoop.
5. **Close all children** via `ChannelGroup.close()` (or grouped by policy), observing failed futures.
6. **Shut down EventLoopGroups** and business executors once no work depends on them.

`DefaultChannelGroup(..., true)` helps handle races when a channel arrives after the group's `close()`: newly added channels get closed. However, it **does not close the parent socket** and does not automatically drain business requests.

Example closing the group **asynchronously** without blocking the EventLoop:

~~~java
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

// Assume parent is closed and producers stopped.
// Never conclude peers processed messages merely because future succeeded.
ChannelGroupFuture closing = clients.close();
closing.addListener((ChannelGroupFutureListener) result -> {
    if (!result.isSuccess()) {
        recordCloseFailures(result); // Application-written observation function.
    }
    // Continue shutdown lifecycle on the appropriate coordinator.
});
~~~

In the full server example earlier, `clients.close().awaitUninterruptibly()` ran on the **main thread inside `finally`**, never inside `channelRead0()`. For graceful draining with deadlines, build a dedicated lifecycle coordinator rather than turning listeners into `sync()` loops blocking the EventLoop.

The difference between `newCloseFuture()` and `close()` also matters: `newCloseFuture()` lets you observe **currently present channels** closing, whereas `close()` proactively sends close commands. Neither automatically solves "a new client just joined the group" or "requests are still in flight" unless the application closes admission and coordinates lifecycles properly.

## 11. Testing ChannelGroup with EmbeddedChannel

`EmbeddedChannel` lets you verify membership, outbound codecs, broadcasts, and cleanup **without opening real TCP sockets**. JUnit 5 and Netty 4.x example:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ChannelGroupTest {

    @Test
    void broadcastAndAutoRemoveClosedChannel() {
        ChannelGroup clients = new DefaultChannelGroup(
                "test-clients", GlobalEventExecutor.INSTANCE, true);

        EmbeddedChannel alice = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8));
        EmbeddedChannel bob = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8));

        try {
            assertTrue(clients.add(alice));
            assertTrue(clients.add(bob));
            assertEquals(2, clients.size());

            clients.writeAndFlush("HELLO\n");
            alice.runPendingTasks();
            bob.runPendingTasks();

            ByteBuf first = alice.readOutbound();
            ByteBuf second = bob.readOutbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("HELLO\n",
                        first.toString(StandardCharsets.UTF_8));
                assertEquals("HELLO\n",
                        second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }

            alice.close();
            alice.runPendingTasks();
            assertFalse(clients.contains(alice));

            clients.writeAndFlush("NEXT\n");
            bob.runPendingTasks();

            ByteBuf onlyBob = bob.readOutbound();
            assertNotNull(onlyBob);
            try {
                assertEquals("NEXT\n",
                        onlyBob.toString(StandardCharsets.UTF_8));
            } finally {
                onlyBob.release();
            }
            assertNull(alice.readOutbound());
        } finally {
            clients.close().awaitUninterruptibly();
            alice.finishAndReleaseAll();
            bob.finishAndReleaseAll();
        }
    }
}
~~~

The test above demonstrates three contracts: **adding two channels to the group**, **broadcasting to each outbound pipeline**, and **automatically removing closed channels**. `ByteBuf`s retrieved from `readOutbound()` belong to the test and must be `release()`d after assertions. `finishAndReleaseAll()` cleans up remaining messages inside `EmbeddedChannel`.

**Testing limitations:** `EmbeddedChannel` does not run a real TCP `Selector`, does not prove `ChannelGroupFuture` means a peer received data, and does not measure broadcast performance to thousands of clients. Integration tests must cover client disconnect/reconnect, server-shutdown races, write failures, slow-reading clients, TLS handshakes, and permissions over real networks.

### Additional Scenarios to Test

| Test | What to confirm |
| --- | --- |
| Send to empty group | No buffer leaks and do not treat as "delivered to recipients" |
| Client closes mid-broadcast | Failed future / valid cleanup path without crashing the loop |
| Add channel after `close()` with `stayClosed=true` | Late-added channel closes, does not outlive shutdown |
| `ChannelMatchers.isNot(sender)` | Sender does not receive its own broadcast if contract specifies |
| Close 1 child | Other children and listening server continue running |
| Broadcast `ByteBuf` | No leaks or double releases on any recipient |
| Very slow receiving client | Bounded queues and proper pause/drop/close policy |
| Reconnect with authenticated identity | Old membership cleared and new group permissions properly granted |

## 12. Real-World Scenario: Maintenance Notice to Multiple Sessions

Suppose a platform has 12,000 WebSocket/TCP connections using Netty, partitioned by tenant. Operations needs to send a "maintenance in 5 minutes" notice to **authorized sessions**.

Sensible design:

1. Clients finish TLS and authentication; the application resolves tenant/role and adds the `Channel` to the appropriate group or stores attached metadata for filtering.
2. When publishing, verify the **publisher's** permissions, normalize the message, and bound recipient count/size.
3. Broadcast via `ChannelGroup.writeAndFlush(...)` or send in backpressure-aware batches; each child uses its own codec/protocol.
4. Monitor `ChannelGroupFuture` and failures; if delivery is mandatory, use application-layer message IDs/ACKs and controlled storage/retries.
5. When clients disconnect, `DefaultChannelGroup` auto-removes channels. When the server stops, stop accepting, drain critical messages, close children, then shut down EventLoops.

If a tenant has 10,000 connections yet only 5,000 `Channel`s are writable, **never** claim "10,000 devices received the notice" just because `writeAndFlush` was called once. Socket state, write futures, and business confirmations are **three distinct levels**.

### Self-Check Questions

1. **Does `ChannelGroup` create a separate EventLoop per client?** No. It manages membership sets, while `EventLoopGroup` drives I/O.
2. **Does `DefaultChannelGroup` automatically remove closed children?** Yes; it watches `closeFuture()` to auto-remove membership.
3. **Does `remove(channel)` close the socket?** No; it only removes the channel from the group.
4. **Does `ChannelGroupFuture.isSuccess()` prove all clients processed the message?** No; business confirmation requires application ACKs.
5. **Can you broadcast a `ByteBuf` and always call `release()` on the original buffer afterward?** No; once passing the message to `DefaultChannelGroup.writeAndFlush`, ownership is transferred per the API contract.
6. **Does `isWritable()` false automatically stop an external producer outside Netty?** No. The application must throttle the source and bound queues.
7. **Should you add a channel to an authorized group directly inside `channelActive()`?** Only if policy already ensures authorization; public services must wait for required authentication/TLS.
8. **Does `clients.close()` replace closing the listening channel?** No, unless the listening channel was placed in `clients`.
9. **Can you call `ChannelGroupFuture.await()` inside `channelRead0()`?** No: blocking the EventLoop can stall the very writes/closes it needs to finish.

**Takeaway:** `ChannelGroup` is a convenient and safer tool for **tracking Channel sets, broadcasting, applying matchers, and bulk closing**. `DefaultChannelGroup` automatically purges closed channels; `ChannelGroupFuture` aids inspecting per-recipient outcomes. Applications still must define authentication, business membership, resource limits, `ByteBuf` ownership, backpressure, ACKs, and shutdown sequencing—never blocking the `EventLoop` just to wait on group operations.
