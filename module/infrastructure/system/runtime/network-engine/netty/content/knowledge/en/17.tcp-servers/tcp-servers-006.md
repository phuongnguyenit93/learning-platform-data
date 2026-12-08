# Managing Connection Lists and Broadcasting Messages to Multiple Clients

## 1. The Problem: The Server Must Know Which Clients Are Connected

A Netty TCP server typically serves multiple clients concurrently. Each client has its own Channel, its own pipeline, and is handled by an EventLoop. When one client sends a notification, the server may need to broadcast that message to all other clients, a specific group of clients, or a chat room.

If you manually track the channel list using a shared `ArrayList`, the code can hit race conditions when clients connect/disconnect while the server is broadcasting. Failing to remove closed channels leaves stale connections in the list. Sending data without controlling slow-reading clients can cause outbound queues to grow until memory runs out.

In the TCP server chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`, this lesson focuses on three tasks:

- Tracking the lifecycle of connected clients.
- Broadcasting a message to multiple clients, optionally excluding the sender or scoping to a group.
- Tracking write failures and controlling slow clients so the server does not buffer data indefinitely.

Netty provides `ChannelGroup` for managing a collection of channels and executing bulk operations. This is usually a better choice than a manually synchronized list when the goal is broadcasting, closing, or performing shared operations across multiple channels.

~~~text
                         TCP Server
                             |
                      ServerChannel
                       (accept)
                             |
            +----------------+----------------+
            |                |                |
            v                v                v
         Client A         Client B         Client C
         Channel A        Channel B        Channel C
            |                |                |
            +----------------+----------------+
                             |
                       ChannelGroup
                      "all clients"
                             |
                    writeAndFlush(message)
                             |
                +------------+------------+
                |            |            |
                v            v            v
             Channel A    Channel B    Channel C
~~~

## 2. What Is ChannelGroup?

`ChannelGroup` is a collection of Channels capable of performing bulk operations. Common operations:

| API | Meaning |
| --- | --- |
| add(channel) | Adds a channel to the group |
| remove(channel) | Removes a channel from the group |
| contains(channel) | Checks membership |
| size() / isEmpty() | Counts or checks if group is empty |
| write(message) | Writes message to matching channels |
| writeAndFlush(message) | Writes and flushes to matching channels |
| writeAndFlush(message, matcher) | Writes only to channels matching the predicate |
| close() | Closes channels in the group |
| disconnect() | Disconnects channels in the group |
| newCloseFuture() | Creates a future tracking closure of channels |

A common implementation:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
~~~

`DefaultChannelGroup` is designed to support concurrent access. When a channel closes, the group automatically removes the closed channel via Netty's built-in mechanism. Lifecycle code can still call `remove()` explicitly to make clear when the connection leaves the registry; repeated `remove` calls do not revive the channel.

`GlobalEventExecutor.INSTANCE` is the executor used for the group's notifications/listeners. It is a singleton managed by Netty; the application must not shut down this global executor itself.

### ChannelGroup Is Not a Session Database

The group stores a set of channels and supports bulk operations. It does not replace a session store holding principals, permissions, protocol states, subscriptions, or pending requests.

| Component | Data it should hold |
| --- | --- |
| ChannelGroup | Set of channels currently belonging to a group |
| Channel.attr(AttributeKey) | Metadata bound to a specific channel |
| ConcurrentMap<ChannelId, Session> | Session/application state needing lookup by channel |
| ConcurrentMap<RoomId, ChannelGroup> | Membership of rooms or topics |
| Database/cache | User data, permissions, history, or state persisting after disconnect |

Do not use a single global static `ChannelGroup` if the application has multiple server instances, tenants, or distinct security boundaries. Registries should belong to the proper server/service/tenant to avoid broadcasting data across boundaries.

## 3. Adding Child Channels to the Group and Removing on Disconnect

With `ServerBootstrap`, the server channel accepts connections; each client connection creates a child channel. Normally, only child channels are added to the client group.

A handler tracking lifecycle:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.group.ChannelGroup;

public final class ConnectionRegistryHandler
        extends ChannelInboundHandlerAdapter {

    private final ChannelGroup clients;

    public ConnectionRegistryHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        clients.add(ctx.channel());
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        clients.remove(ctx.channel());
        ctx.fireChannelInactive();
    }
}
~~~

`channelActive()` fires when the child channel becomes active. `channelInactive()` signals the connection is no longer active. The group also auto-removes closed channels, but calling `remove()` in the lifecycle handler clarifies intent and ensures the registry is updated right where the application handles disconnect.

### Do Not Forget to Forward Lifecycle Events

After updating the registry, the handler must call `ctx.fireChannelActive()` or `ctx.fireChannelInactive()` if downstream pipeline handlers need to receive those events. Omitting them can leave downstream handlers unaware that the connection activated or closed.

### Should the Server Listening Channel Be Added to clients?

Usually no. `ServerChannel` only accepts child connections; it is not a client receiving broadcasts. Putting the listening channel in the same group can cause broadcasts to attempt writing messages to a channel where client writes make no sense. Use a separate group if you need to manage the server channel or multiple listeners.

## 4. Broadcasting to All Clients

When receiving a message from one client, the server can broadcast it to all channels in the group:

~~~java
clients.writeAndFlush("SERVER: maintenance starts in 5 minutes\n");
~~~

`writeAndFlush()` returns a `ChannelGroupFuture`, representing the write results across the matching channels. It does not mean every client has received or processed the message at the application layer.

Text handler example:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;

public final class BroadcastHandler
        extends SimpleChannelInboundHandler<String> {

    private final ChannelGroup clients;

    public BroadcastHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        String outbound = "MESSAGE: " + line + "\n";

        ChannelGroupFuture writes = clients.writeAndFlush(outbound);
        writes.addListener((ChannelGroupFutureListener) future -> {
            if (!future.isSuccess()) {
                // Record aggregate metric/log; do not block EventLoop.
                recordBroadcastFailure();
            }
        });
    }

    private static void recordBroadcastFailure() {
        // Replace with non-blocking application metric/logger.
    }
}
~~~

The example uses `String`, an immutable non-reference-counted type, to focus on broadcasting. Each channel's pipeline needs a `StringEncoder` to convert strings into bytes.

### Does Broadcast Include the Sender?

If the sender is also in the group, `writeAndFlush()` does not filter it out. You can pick one of two policies:

- Echo back to the sender: broadcast to the whole group.
- Send only to other clients: use a `ChannelMatcher` to exclude the sender.

~~~java
import io.netty.channel.group.ChannelMatchers;

clients.writeAndFlush(
    "MESSAGE: " + line + "\n",
    ChannelMatchers.isNot(ctx.channel())
);
~~~

`ChannelMatchers.isNot(channel)` creates a matcher that excludes the specified channel. This is useful for chat, where the server broadcasts content to everyone except the sender.

## 5. ChannelGroupFuture: One Broadcast Has Multiple Write Results

A single broadcast can succeed on some channels and fail on others. `ChannelGroupFuture` aggregates the write results into one future.

~~~text
writeAndFlush(message)
         |
         v
    ChannelGroupFuture
         |
   +-----+-------+--------+
   |             |        |
   v             v        v
Channel A     Channel B  Channel C
 success       success    failure
   |             |        |
   +-------------+--------+
                 |
          aggregate result
       success / partial / failure
~~~

States to understand:

- `isSuccess()`: all write operations in the group succeeded per future results.
- `isPartialSuccess()`: some writes succeeded and some failed.
- `isPartialFailure()`: a portion of writes failed.
- `isDone()`: all operations have completed.
- `find(channel)`: looks up the future for a specific channel.

Listeners can be used to record results:

~~~java
ChannelGroupFuture future = clients.writeAndFlush(message);

future.addListener((ChannelGroupFutureListener) result -> {
    if (result.isSuccess()) {
        recordBroadcastSuccess();
    } else if (result.isPartialSuccess()) {
        recordPartialBroadcast();
    } else {
        recordBroadcastFailure();
    }
});
~~~

The `record...()` functions are application metrics/loggers. Do not call `await()`, `sync()`, or `get()` on the I/O EventLoop to wait for a group future; use listeners.

### Broadcast Is Not an Atomic Transaction

If A succeeds while B fails, Netty does not automatically roll back the message sent to A. The group future reports aggregated results; it does not turn broadcast into an all-or-nothing transaction.

If business logic needs to know clients processed the message, you must have application-layer ACKs, correlation IDs, and timeouts. A `ChannelFuture` succeeding typically confirms only that Netty completed the write per transport contract, not that the peer application received/committed it.

## 6. Skeleton TCP Chat Server Code

The example below builds a TCP server with:

- A `ChannelGroup` holding child channels.
- Line framing with an 8 KiB limit.
- UTF-8 decoder/encoder.
- Adding clients on channel active and announcing joins.
- Broadcasting messages to other clients.
- Removing clients and announcing leaves on channel inactive.
- Bounding outbound write buffers with watermarks.

### Per-Client Handler

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelGroupFutureListener;
import io.netty.channel.group.ChannelMatchers;

public final class ChatClientHandler
        extends SimpleChannelInboundHandler<String> {

    private final ChannelGroup clients;

    public ChatClientHandler(ChannelGroup clients) {
        this.clients = clients;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        clients.add(ctx.channel());

        String joined = "SERVER: " +
            ctx.channel().remoteAddress() + " joined\n";

        clients.writeAndFlush(
            joined, ChannelMatchers.isNot(ctx.channel()));

        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        String message = line.trim();
        if (message.isEmpty()) {
            return;
        }

        // Production must attach authenticated identity,
        // check permissions, rate-limit, and bound content size.
        String outbound = "MESSAGE: " + message + "\n";

        ChannelGroupFuture writes = clients.writeAndFlush(
            outbound, ChannelMatchers.isNot(ctx.channel()));

        writes.addListener((ChannelGroupFutureListener) result -> {
            if (!result.isSuccess()) {
                recordBroadcastFailure();
            }
        });
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        clients.remove(ctx.channel());

        String left = "SERVER: " +
            ctx.channel().remoteAddress() + " left\n";

        clients.writeAndFlush(left);
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Controlled logging, avoid logging sensitive payloads.
        ctx.close();
    }

    private static void recordBroadcastFailure() {
        // Application metric/logger.
    }
}
~~~

In this example `SimpleChannelInboundHandler<String>` receives non-reference-counted strings, so manual release is unnecessary. `LineBasedFrameDecoder` strips newline delimiters by default; the server appends a newline when encoding responses.

### Server Bootstrap and Lifecycle

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class ChatServer {

    private final EventLoopGroup bossGroup =
        new NioEventLoopGroup(1);

    private final EventLoopGroup workerGroup =
        new NioEventLoopGroup();

    private final ChannelGroup clients =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap();

        bootstrap.group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childOption(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(32 * 1024, 64 * 1024))
            .childHandler(new io.netty.channel.ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast("lineFrame",
                            new LineBasedFrameDecoder(8192))
                        .addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8))
                        .addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8))
                        .addLast("chat",
                            new ChatClientHandler(clients));
                }
            });

        serverChannel = bootstrap.bind(port).sync().channel();
    }

    // Call from lifecycle management thread, never call and wait on the EventLoop.
    public void shutdown() {
        if (serverChannel != null) {
            serverChannel.close().syncUninterruptibly();
        }

        // Close child channels still in the registry.
        clients.close().awaitUninterruptibly();

        bossGroup.shutdownGracefully().syncUninterruptibly();
        workerGroup.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

This is a server skeleton for Netty 4.x. The caller invoking `start()` should keep a management thread alive for the application lifecycle and call `shutdown()` upon receiving a stop signal. In real applications, use a service lifecycle manager/framework rather than calling `shutdown()` from an I/O callback.

`SO_BACKLOG` applies to the OS-level accept queue; it is not a cap on active clients. To limit active connections, separate admission control is required.

### Pipeline Order

Inbound flows from HEAD down to TAIL:

~~~text
Socket
  -> LineBasedFrameDecoder
  -> StringDecoder
  -> ChatClientHandler
~~~

Outbound from the handler flows backward toward HEAD:

~~~text
ChatClientHandler
  -> StringEncoder
  -> Socket
~~~

`StringEncoder` is placed before `ChatClientHandler` in the pipeline list so writes from the end of the pipeline travel backward through the encoder.

## 7. Managing Lists by Room or Topic

A single group fits when all clients receive the same broadcasts. Chat rooms, tenants, or topics need multiple groups:

~~~text
Client registry
   |
   +-- allClients
   |
   +-- rooms["engineering"]
   |       +-- Channel A
   |       +-- Channel C
   |
   +-- rooms["support"]
           +-- Channel B
           +-- Channel C
~~~

A structure that can be used:

~~~java
ConcurrentMap<String, ChannelGroup> rooms =
    new ConcurrentHashMap<>();

ChannelGroup room = rooms.computeIfAbsent(
    roomId,
    id -> new DefaultChannelGroup(GlobalEventExecutor.INSTANCE));

room.add(channel);
~~~

When a client leaves a room:

~~~java
ChannelGroup room = rooms.get(roomId);
if (room != null) {
    room.remove(channel);
    if (room.isEmpty()) {
        rooms.remove(roomId, room);
    }
}
~~~

The simple cleanup snippet above illustrates the idea; in systems with concurrent joins/leaves, removing empty rooms must be serialized or use `compute()`/an appropriate membership lock to prevent races where one thread adds a client to a group while another removes the group from the map.

### Storing Per-Channel Membership

`AttributeKey` can track which room a client is currently in:

~~~java
private static final AttributeKey<String> ROOM_ID =
    AttributeKey.valueOf("chat.roomId");

ctx.channel().attr(ROOM_ID).set(roomId);
~~~

When the channel becomes inactive, read the room ID, remove the channel from the room group, and clear the attribute. If a channel can join multiple rooms, store a per-channel set of room IDs and keep updates consistent in both directions.

**Security:** only add a channel to a room after authenticating and checking join permissions. Never let clients pick arbitrary room IDs and receive private broadcasts of another tenant.

## 8. Filtering Recipients: ChannelMatcher and Broadcast Policies

`ChannelGroup` supports `ChannelMatcher` to select only matching channels. Commonly used matchers include:

- `ChannelMatchers.is(channel)`: only the specified channel.
- `ChannelMatchers.isNot(channel)`: everyone except the specified channel.
- `ChannelMatchers.isInstanceOf(type)`: filter by channel class.
- `ChannelMatchers.isNonServerChannel()`: only child/client channels.
- Custom matcher: inspects application attributes or policy.

Example excluding sender:

~~~java
clients.writeAndFlush(message, ChannelMatchers.isNot(sender));
~~~

Example broadcasting only to client channels (if the group may contain multiple channel types):

~~~java
clients.writeAndFlush(
    message, ChannelMatchers.isNonServerChannel());
~~~

For rooms or tenants, maintain separate groups so membership is explicit rather than writing matchers that query a database on every broadcast. Matchers must be fast and non-blocking because broadcasts can happen frequently.

## 9. ChannelGroup and Thread Safety: What Is Guaranteed?

A `DefaultChannelGroup` supports operations from multiple threads. Multiple EventLoops can concurrently add/remove channels or trigger broadcasts. This makes the registry safer than a self-managed `ArrayList`.

However, **a thread-safe collection does not guarantee global broadcast ordering**:

- Each channel has its own EventLoop and outbound buffer.
- Two threads may trigger two broadcasts nearly simultaneously.
- Channel A and B may observe different message orders when operations originate concurrently from multiple sources.
- The group future aggregates write results; it does not impose a global commit order across the system.

If the protocol requires identical message ordering across all clients, introduce a single broadcast stream (sequencer) or assign sequence numbers before fan-out:

~~~text
Producer A ----+
               |
Producer B ----+--> Broadcast sequencer
               |        |
Producer C ----+        +--> seq=100 -> all recipients
                        +--> seq=101 -> all recipients
                        +--> seq=102 -> all recipients
~~~

Clients can detect gaps or reorder based on sequence numbers. Define clearly what happens if a client misses a sequence or reconnects.

### Avoid Shared Mutable State in Messages

Strings and immutable DTOs are well-suited for broadcasting. If you broadcast a mutable object and continue mutating it while channels are encoding, results can vary or race. Create immutable messages or separate copies per recipient.

## 10. Reference Counting When Broadcasting ByteBuf

For Strings, there is no reference counting. For `ByteBuf` or `ByteBufHolder`, pay attention to ownership.

`ChannelGroup.write()`/`writeAndFlush()` has its own contract for reference-counted messages: Netty creates appropriate references for target channels and releases the original message after distributing the write operations per the API. Therefore, when calling the group API directly, **do not manually retain/release once per recipient**. Read the Javadoc of your exact Netty version if changing overloads or dispatch methods.

Example broadcasting a buffer:

~~~java
ByteBuf notice = ctx.alloc().buffer();
notice.writeBytes(payloadBytes);

// ChannelGroup accepts the message and manages fan-out/refcount per API contract.
clients.writeAndFlush(notice);
~~~

After passing the message to `ChannelGroup.writeAndFlush()`, the caller must no longer mutate or release that original reference. If you need to keep the payload for later use, take a separate reference/copy before handing off.

### If Iterating Manually Over Each Channel

When implementing custom fan-out to apply per-client policies, create a valid reference for each write:

~~~java
try {
    for (Channel recipient : clients) {
        if (recipient == sender || !recipient.isActive()) {
            continue;
        }

        ByteBuf perRecipient = source.retainedDuplicate();
        boolean handedOff = false;
        try {
            recipient.writeAndFlush(perRecipient);
            handedOff = true; // Outbound pipeline takes ownership.
        } finally {
            if (!handedOff) {
                perRecipient.release();
            }
        }
    }
} finally {
    // Caller releases the original reference even if fan-out fails with an error.
    source.release();
}
~~~

This skeleton illustrates ownership: each retained duplicate is transferred to one channel's outbound pipeline; the pipeline manages that write's reference. The caller releases the original reference exactly once when done. If creating a duplicate/writing throws before handoff, release the unhanded duplicate and still clean up the original reference. For small payloads, copying into an immutable DTO/String is often simpler.

Do not share a mutable `ByteBuf` across multiple channels without explicit reference counting rules. Specifically, never write additional bytes into `source` once fan-out begins.

## 11. Slow Clients and Outbound Backpressure

A client may read very slowly or stop reading. The server keeps broadcasting; data written to that client piles up in its outbound buffer.

`Channel.isWritable()` reflects the write buffer state relative to watermarks. When pending bytes exceed the high watermark, the channel becomes non-writable; when dropping below the low watermark, it becomes writable again.

~~~text
Continuous broadcast
      |
      v
Client outbound buffer
      |
      +-- pending bytes < low watermark --> writable
      |
      +-- pending bytes > high watermark -> non-writable
                                            |
                                      slow consumer
~~~

Watermarks can be configured:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
~~~

Low/high values here are just examples. Choose them based on message size, client count, per-connection memory budget, and actual read rates.

### Monitoring channelWritabilityChanged

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (!ctx.channel().isWritable()) {
        pauseProducerFor(ctx.channel());
    } else {
        resumeProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

`pauseProducerFor()` and `resumeProducerFor()` are application logic. For broadcast fan-out, producers can throttle, drop non-critical notices, or divert into a bounded per-client queue.

### Filtering Slow Clients During Broadcast

If policy allows skipping non-writable clients, check each channel individually:

~~~java
for (Channel recipient : clients) {
    if (recipient == sender || !recipient.isActive()) {
        continue;
    }

    if (!recipient.isWritable()) {
        recordSlowClient(recipient);
        continue; // Demo policy: drop this message for the slow client.
    }

    recipient.writeAndFlush(message);
}
~~~

`isWritable()` can change right after checking; it is an approximate admission signal, not a lock guaranteeing the queue will not grow. If messages must be delivered, use bounded per-client queues, retries/ACKs, and a disconnect policy when quotas are exceeded. Never buffer messages infinitely.

### Policies by Message Type

| Message type | When client is slow |
| --- | --- |
| Presence/typing indicator | Can drop or coalesce to keep only the latest state |
| Continuous telemetry updates | Can sample or batch |
| Mandatory chat/events | Bounded queue, sequence/ACK, or disconnect overly slow clients |
| Critical control commands | Needs application-layer ACK and bounded retries |
| State snapshots | Can drop old snapshots and send the latest snapshot |

Not every broadcast needs to deliver every message. Policies should match data semantics.

### `setAutoRead(false)` Is Not a Universal Cure

Pausing inbound reads can reduce incoming requests from a client, but it does not drain bytes already sitting in the outbound queue. For slow-reading clients, address write pressure directly on that channel. Only use `setAutoRead(false)` when you have an explicit read-resume mechanism and have weighed bidirectional impacts.

## 12. Broadcast Failures and Handling Inactive Channels

While a group is broadcasting, a channel may close, reset, or fail a write. That does not necessarily cause other channels to fail.

Listeners on `ChannelGroupFuture` report the aggregated result; to inspect individual channels, iterate through the component futures per your Netty version's `ChannelGroupFuture` API and log `ChannelId`, cause, and timestamp.

Do not:
- Retry infinitely on a closed channel.
- Block the EventLoop waiting for all clients.
- Shut down the entire server because one client write failed.
- Log full sensitive payloads when writes fail.

You can close an individual severely failing client or let the lifecycle handler clean it up. If broadcasts carry critical messages, design protocol-level ACKs/sequences/retries rather than inferring delivery from the group future.

## 13. Graceful Shutdown: Stop Accepting Then Close Clients

During server shutdown, distinguish:

- Listening channel: accepts new connections.
- Child channels: currently connected clients.
- Boss EventLoopGroup: handles accept.
- Worker EventLoopGroup: handles child channel I/O.
- External workers/services: may still have running requests.

Common sequence:

~~~text
Shutdown requested
       |
       v
Close server listening channel
       |
       v
Stop accepting new clients
       |
       v
Drain or reject new requests
       |
       v
Close ChannelGroup (child channels)
       |
       v
Shutdown worker services
       |
       v
Shutdown boss/worker EventLoopGroups
~~~

Example:

~~~java
public void shutdown() {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }

    clients.close().awaitUninterruptibly();

    bossGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

Invoke this method from an application management thread, never call and wait directly on an EventLoop serving channels. If graceful draining is required, before `clients.close()`, stop admission, wait for pending requests up to a finite deadline, and then close the rest.

`ChannelGroup.close()` closes channels in the group; it does not automatically cancel database transactions or worker tasks offloaded to external executors. Those tasks need separate cancellation/cleanup.

## 14. Connection Registry and Per-Client Metadata

Beyond group membership, applications often need to know who is connected and which room they belong to.

Metadata can be attached to a channel:

~~~java
import io.netty.util.AttributeKey;

public final class ChannelAttributes {
    public static final AttributeKey<String> USER_ID =
        AttributeKey.valueOf("app.userId");

    public static final AttributeKey<String> ROOM_ID =
        AttributeKey.valueOf("app.roomId");

    private ChannelAttributes() { }
}
~~~

After authentication succeeds:

~~~java
ctx.channel().attr(ChannelAttributes.USER_ID).set(principal.id());
~~~

When broadcasting, read the authenticated ID to build a prefix:

~~~java
String userId = ctx.channel().attr(ChannelAttributes.USER_ID).get();
String outbound = userId + ": " + message + "\n";
~~~

Do not take a client-supplied username string and treat it as identity. `remoteAddress()` is only a network endpoint, not an authenticated principal. If metadata changes from multiple threads, marshal updates to the EventLoop or use appropriate thread-safe structures.

A `ChannelGroup` may hold authenticated channels or all open channels. The two have different semantics:

- `allConnections`: tracks every child channel, including those still handshaking.
- `authenticatedClients`: added only after authentication succeeds.
- `roomGroup`: holds only channels authorized to receive that room's messages.

Naming groups after their policy helps prevent sending private messages to unauthenticated connections.

## 15. Room Membership: Join, Leave, and Properly Scoped Broadcasts

For chat rooms, clients should not be added to a group before checking permissions. Process:

1. Authenticate session.
2. Validate room ID.
3. Check join permissions.
4. Add channel to the room group.
5. Record room ID in per-channel metadata.
6. On leave or disconnect, remove from the room group and clear metadata.
7. Broadcast only on that room's group.

~~~text
Client A ---- join("engineering") ----+
                                      |
Client C ---- join("engineering") ----+--> rooms["engineering"]
                                      |          |
Client B ---- join("support") --------+          +--> broadcast only to A,C
                                                 |
                                      rooms["support"] --> B
~~~

A client may join multiple rooms; in that case, metadata must be a set of room IDs rather than a single value. Ensure join/leave operations synchronize the room group and metadata so disconnects do not leave orphaned memberships.

Do not use `ChannelGroup` as a replacement for authorization. Groups only represent current membership; join permissions must be verified at join time and enforced when permissions are revoked.

## 16. Testing Broadcast with EmbeddedChannel

`EmbeddedChannel` helps verify group logic and outbound messages in memory. The following test creates three channels: sender, client A, and client B. Broadcast excludes sender; the remaining two clients must receive the same content.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.ChannelMatchers;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

public final class ChannelGroupBroadcastCheck {

    private static void assertEquals(Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual);
        }
    }

    private static void assertNoOutbound(EmbeddedChannel channel) {
        Object actual = channel.readOutbound();
        if (actual != null) {
            throw new AssertionError("Expected no outbound message: " + actual);
        }
    }

    public static void main(String[] args) {
        ChannelGroup clients =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

        EmbeddedChannel sender = new EmbeddedChannel();
        EmbeddedChannel clientA = new EmbeddedChannel();
        EmbeddedChannel clientB = new EmbeddedChannel();

        try {
            clients.add(sender);
            clients.add(clientA);
            clients.add(clientB);

            ChannelGroupFuture writes = clients.writeAndFlush(
                "hello clients",
                ChannelMatchers.isNot(sender));

            sender.runPendingTasks();
            clientA.runPendingTasks();
            clientB.runPendingTasks();

            writes.syncUninterruptibly();

            assertNoOutbound(sender);
            assertEquals("hello clients", clientA.readOutbound());
            assertEquals("hello clients", clientB.readOutbound());

            System.out.println("PASS: broadcast excludes sender");
        } finally {
            clients.close().awaitUninterruptibly();
            sender.finishAndReleaseAll();
            clientA.finishAndReleaseAll();
            clientB.finishAndReleaseAll();
        }
    }
}
~~~

The test uses immutable Strings so ByteBuf reference counts need not be checked. If a test reads a `ByteBuf` via `readOutbound()`, the test takes ownership and must release that buffer.

### Testing Membership Lifecycle

Attach `ConnectionRegistryHandler` to `EmbeddedChannel` and verify:

- After channel becomes active, `clients.contains(channel)` is true.
- After closing and running pending tasks, the channel is no longer considered an active client.
- Concurrent add/remove across multiple channels does not corrupt the registry.
- The server listening channel is not added to the client group.

When testing the group's automatic removal, wait for related close futures/tasks to finish before asserting `size()` because lifecycle cleanup can happen asynchronously.

### Testing Partial Broadcast Failure

Use a channel simulating write failure or close one client before broadcasting to verify:

- The group future reports appropriate failure/partial failure.
- Healthy channels still receive the message.
- The server does not close the entire group due to one write failure.
- Write error metrics increment properly without logging sensitive payloads.

`EmbeddedChannel` checks pipeline logic; real socket tests are needed to verify TCP reset behavior, slow-reading clients, and network failures.

## 17. Observability and Metrics for the Connection Registry

A registry is useful when it exposes operational metrics:

| Metric | Meaning |
| --- | --- |
| Active child channels | Number of connected clients |
| Authenticated channels | Number of authenticated clients |
| Channels per room | Member distribution per room |
| Broadcast count | Number of broadcast dispatches |
| Broadcast recipients | Number of selected target channels |
| Broadcast success/failure | Aggregated write outcomes |
| Non-writable channels | Number of slow clients |
| Pending outbound bytes | Write pressure per channel |
| Connection duration | Connection lifetime |
| Disconnect reason | Why the channel left the system |

`ChannelGroup.size()` can provide near-real-time metrics, though metrics must treat it as a registry snapshot. Do not use it as an absolute quota mechanism when multiple channels connect/disconnect concurrently; quotas require atomic admission control.

Use `ChannelId` or authenticated IDs for traces; avoid placing sensitive IP addresses/usernames in high-cardinality metric labels.

## 18. Security When Broadcasting to Multiple Clients

Broadcasting can turn a small authorization bug into a data leak to many recipients.

Principles:

- Authenticate clients before adding them to user-facing groups.
- Partition groups by tenant, room, or topic along security boundaries.
- Verify publish and subscribe permissions independently.
- Do not treat client-supplied strings as principals.
- Bound message sizes and broadcast rates.
- Encode data per protocol; never concatenate strings blindly with input that could cause delimiter injection.
- Never broadcast tokens, credentials, or internal details.
- When permissions are revoked, remove the channel from the relevant groups immediately on the managed state thread.
- Have a policy for clients that stop reading or intentionally pin outbound buffers.

With TLS, each child channel usually has its own `SslHandler` in the pipeline. `ChannelGroup` only manages channels and writes messages; it does not replace TLS handshakes, certificate validation, or authorization.

## 19. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Sharing an unsynchronized `ArrayList<Channel>` | Races on connect/disconnect and broadcast | Use `ChannelGroup` or a concurrent registry |
| Failing to remove closed channels | List retains stale connections | Track `channelInactive` and group lifecycle |
| Adding listening `ServerChannel` to client group | Broadcasting to a non-client channel | Add only child channels |
| Sharing one group across tenants | Cross-tenant message leaks | Separate groups per security boundary |
| Accidentally including sender in broadcast | Client receives duplicate echo | Use `ChannelMatchers.isNot(sender)` |
| Ignoring `ChannelGroupFuture` | Missing partial write failures | Listener and metrics on results |
| Treating write success as client processing | Loss of business-level guarantees | Application ACK/correlation ID if needed |
| Blocking on futures with `sync` inside EventLoop | Stalls I/O | Use listeners |
| Broadcasting a shared mutable ByteBuf | Broken ownership or corrupted data | Follow ChannelGroup contract or use separate retained duplicates |
| Double-releasing ByteBuf after `ChannelGroup.writeAndFlush` | Double release | Follow group API ownership contract |
| Writing infinitely to non-writable channels | Outbound queue grows, OOM | Watermarks, queue caps, drop/coalesce/disconnect |
| Treating `isWritable` as an absolute lock | Queue can still grow right after check | Treat as admission signal; still enforce quotas |
| Using `setAutoRead(false)` to fix outbound queues | Does not clear already-queued bytes | Handle slow consumers on the outbound side |
| Sharing a mutable broadcast object across threads | Races and indeterminate ordering | Immutable messages and sequencer if needed |
| Removing empty rooms from map unsynchronized | Race with joining threads | Serialize membership updates/`compute` |
| Shutting down EventLoop before closing clients | Channels/tasks fail to clean up cleanly | Stop accept, close clients, then shut down groups |
| Assuming `ChannelGroup.close` cancels worker tasks | Off-Netty tasks keep running | Dedicated cancellation and cleanup |
| Logging full payload on write failure | Sensitive data exposure | Log metadata/correlation IDs |

## 20. Applied Exercise

**Scenario:** a chat server has 5,000 TCP clients. Each client belongs to a room; some clients read slowly. User A sends a message to room `engineering`, and the server must broadcast it to every member of the room except A.

1. **Which structure holds the client list?** One `ChannelGroup` for all child channels and one `ChannelGroup` per room needing broadcasts.
2. **When is a channel added to `allClients`?** When the child channel becomes active; for an authenticated group, add only after authentication succeeds.
3. **How is A excluded?** Use `ChannelMatchers.isNot(channelA)` when writing to the room group.
4. **What if channel B disconnects during broadcast?** B's write may fail; the group future aggregates the outcome while other clients still receive the message.
5. **What if B is non-writable?** Apply the slow-client policy: drop/coalesce messages, bounded queue, or disconnect when exceeding quota.
6. **Does `ChannelGroupFuture.isSuccess()` prove B processed the message?** No. It reflects Netty's write operation result; application-layer ACKs are needed if processing confirmation is required.
7. **If broadcasting a ByteBuf to 100 clients, who manages references?** `ChannelGroup.writeAndFlush()` has its own fan-out/refcount contract; do not retain/release repeatedly per client. If looping manually, create a separate retained view for each write.
8. **When A leaves a room, what gets updated?** Remove the channel from the room group and update per-channel metadata.
9. **On server shutdown, what closes first?** The listening channel first to stop accepting, then child channels in the group, then EventLoopGroups.
10. **What if every client must see events in the exact same order?** Use a broadcast sequencer/sequence numbers; thread-safe `ChannelGroup` alone does not guarantee global order across multiple producers.

### Implementation Checklist

- [ ] Use `ChannelGroup` or a concurrent registry suited to management goals.
- [ ] Add only child client channels, never the listening `ServerChannel`.
- [ ] Update membership on active/inactive and clean up rooms on disconnect.
- [ ] Isolate groups by tenant/room/topic and verify join/publish permissions.
- [ ] Use `ChannelMatchers` to exclude senders or filter recipients.
- [ ] Track `ChannelGroupFuture` and handle partial failures non-blockingly.
- [ ] Understand that write success differs from application ACK.
- [ ] Use immutable messages; follow reference counting when broadcasting ByteBufs.
- [ ] Configure write buffer watermarks and explicit slow-client policies.
- [ ] Prevent per-client queues or room registries from growing unbounded.
- [ ] Serialize broadcasts if the protocol needs global ordering.
- [ ] Shut down in order: stop accept, close/drain clients, shut down EventLoopGroups.
- [ ] Test broadcasts, sender exclusion, membership lifecycle, write failures, and slow consumers.

**Remember:** `ChannelGroup` helps a server manage sets of connections and broadcast messages to many clients through one API. Update membership along the child channel lifecycle, isolate groups by security boundaries, inspect outcomes via `ChannelGroupFuture`, respect ownership when broadcasting ByteBufs, and apply backpressure to slow clients. Broadcast only completes the transport write operation; if you need guarantees that clients processed messages, the protocol must provide ACKs, correlation IDs, and retry policies.
