# Shared Resources and Per-Instance Resources

A Netty application often serves multiple connections, multiple listening ports, or multiple logical clients within the same process. If every client creates its own thread pool, the application can grow its thread count very quickly. If all of them share one pool yet any client is allowed to close that pool, stopping one client can drop connections for every remaining client.

Therefore, lifecycle design must answer two separate questions: **is the resource shared**, and **which component has the authority to terminate that resource**. These two questions are related but not identical. An `EventLoopGroup` can be used by multiple instances, while only the application startup component owns shutdown authority.

In this lesson, an **instance** is an object or business unit with an independent lifecycle—for example, a client connecting to an external service, a server listening on a port, or an active connection. When reading a design, specify which meaning is intended; a single server instance may own thousands of connection instances.

## 1. Ownership Model Before Choosing a Sharing Strategy

For each resource, determine four things:

1. **Usage scope:** a single operation, a channel, a client/server instance, or the entire application.
2. **Lifecycle owner:** who creates it and ensures final cleanup.
3. **Borrowers:** who may use it without shutting it down or releasing another party's ownership.
4. **Termination conditions:** which dependent resources must stop using it before this resource is closed.

For example, the application creates an `EventLoopGroup` and passes it to two clients A and B. A and B borrow the group, while owning the channels they create. Stopping A means rejecting new requests to A, canceling A's reconnects, and closing A's channels. The group must remain active to serve B.

```mermaid
flowchart TD
    APP[Application runtime: owns lifecycle] --> ELG[Shared EventLoopGroup]
    APP --> A[Client instance A]
    APP --> B[Client instance B]
    A --> CA[Channel of A]
    B --> CB[Channel of B]
    CA -. uses .-> ELG
    CB -. uses .-> ELG
    CA --> PA[Pipeline and connection state A]
    CB --> PB[Pipeline and connection state B]
```

A usage arrow does not automatically grant closing authority. APIs and variable names should reflect this—for example, `borrowedEventLoops`, `ownedChannels`, or a `SharedTransport` class managed by the application runtime.

### Sharing, Thread Safety, and Ownership Are Three Distinct Properties

- **Sharable:** the design allows multiple objects to use the same resource.
- **Thread-safe:** concurrent operations do not corrupt state according to the resource's contract.
- **Ownership:** bears responsibility for cleanup, or holds a reference unit that must be released.

An allocator can be shared across multiple channels, but that does not turn every `ByteBuf` produced by the allocator into data safe for concurrent access. A handler annotated with `@Sharable` can still be broken if the author stores unprotected mutable state inside it.

## 2. Resource Map in a Netty Application

| Resource | Typical Scope | Termination Responsibility |
|---|---|---|
| `EventLoopGroup` | A runtime or service group sharing operational policy | Group owner calls `shutdownGracefully()` after borrowers have stopped |
| TCP server boss/acceptor group | May serve multiple listeners | Component that created the group; stopping one listener does not mean shutting down the group |
| `ByteBufAllocator` | Widely shared if configured appropriately | Allocator lifecycle managed by implementation; each buffer still carries its own release obligation |
| `Bootstrap` / `ServerBootstrap` | Initialization configuration for one type of client/server | Not a thread pool; referenced channels and groups have their own lifecycles |
| TCP or UDP `Channel` | One connection, one listener, or one datagram socket | Instance owning the channel calls `close()` and tracks completion |
| `ChannelPipeline` and stateful handlers | Per channel | Channel/pipeline manages attaching and detaching handlers; external handler resources need explicit cleanup |
| `ChannelGroup` | Set of channels belonging to a server/client instance | Instance closes channels in the set; group does not replace event loop ownership |
| `SslContext` | Usually shared among channels with the same TLS policy | Component that created the context, per TLS provider rules |
| `SslHandler` and `SSLEngine` | One TLS connection | Per connection; do not share one handler/engine across multiple channels |
| Business processing executor | Per application or an isolated domain | Executor owner stops it after dependent tasks have finished |
| Reconnect timers, heartbeats, and pending requests | Per instance or channel | Instance/channel must cancel, complete, or fail them upon stopping |

These are typical choices, not a rule that every group or executor must be a singleton. Sharing scope must match isolation requirements, transport type, and resource budget.

## 3. EventLoopGroup: Share Threads, Keep Instance Lifecycles Separate

`EventLoopGroup` manages event loops. A registered channel is bound to an event loop; one event loop can serve many channels. Opening an additional connection therefore does not require creating an additional group.

Creating a `NioEventLoopGroup` per request or per connection is usually an expensive choice. A group owns threads, task queues, and transport support structures. As the number of client instances grows, this pattern can spawn many threads, increase context switching, and make bounding total resources difficult.

### When to Share a Group

Sharing makes sense when instances:

- Use a channel type compatible with the group, e.g., `NioSocketChannel` with `NioEventLoopGroup`.
- Have sufficiently close latency and reliability requirements.
- All follow the rule of not blocking the event loop.
- Have their own work-bounding mechanisms so one instance cannot generate an unbounded number of tasks.

You cannot swap `NioEventLoopGroup` for a different transport's group while assuming the same channel class still works. For example, native epoll configuration requires a compatible channel and group pair, and the environment must support that transport.

### When to Separate Groups

Separating groups may be necessary when one set of connections requires latency isolation, has very different load characteristics, needs a different transport, or must be shut down independently. However, separate groups only isolate part of the resources. Two groups can still contend for CPU, direct memory, business executors, or database connections.

Whether sharing or separating, never perform blocking operations such as synchronous JDBC queries, large file reads, `Thread.sleep()`, or waiting on `Future.get()` on an event loop. When an event loop is blocked, many channels bound to it can be delayed together.

### Servers Have Multiple Ownership Layers

A TCP server typically has:

- A listener channel to accept new connections.
- Accepted channels to exchange data with clients.
- A boss group serving accept and a worker group serving I/O of accepted channels.

Closing the listener only stops accepting new connections; existing accepted channels have their own lifecycles. If a server instance needs to stop completely, both channel types must be managed. If boss/worker groups are shared by multiple servers, they may only be shut down once all borrowing servers have stopped.

For UDP, a datagram channel does not represent a single TCP connection. If multiple parties use the same UDP socket, closing that channel affects everyone using the socket. Peer mapping tables or logical sessions keyed by remote address need their own lifecycle and size bounds.

## 4. Bootstrap Is Configuration; Cloning Does Not Create Independent Resources

`Bootstrap` and `ServerBootstrap` describe how to create channels: channel class, group, options, handlers, addresses, and initial attributes. They are neither the connection itself nor the default owner of every resource passed into them.

`Bootstrap.clone()` can help create a separate configuration from a template. However, cloning does not create a new event loop group and does not deep-copy every handler object or referenced resource. Two bootstraps may target different destinations while still sharing the same group, allocator, and some configuration objects.

Practical rules:

- Finish configuration before putting a bootstrap into concurrent use.
- Avoid mutating a shared bootstrap to change destination, handlers, or options while other threads are connecting.
- Use separate bootstraps or clone configurations when individual instances need independent config changes.
- Create fresh stateful handlers per channel inside `ChannelInitializer`.
- When closing a channel created from a bootstrap, do not infer that the group inside the bootstrap also needs closing.

With `ServerBootstrap`, distinguish listener options/handlers from `childOption`/`childHandler` for accepted channels. Ownership must reflect that distinction as well.

## 5. Shared Handlers and Per-Connection State

A pipeline exists per channel. A handler instance may only be attached to multiple pipelines when it satisfies Netty's sharing contract; normally such a handler is annotated with `@ChannelHandler.Sharable`.

The annotation expresses the author's promise. It does not lock data, does not make mutable fields thread-safe, and does not guarantee global ordering across channels.

### Stateful Handlers Should Be Created Per Channel

```java
final class SessionHandler extends ChannelInboundHandlerAdapter {
    private boolean authenticated;
    private String userId;

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        authenticated = false;
        userId = null;
        super.channelInactive(ctx);
    }
}

// A new instance for each channel.
ChannelInitializer<SocketChannel> initializer =
        new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new SessionHandler());
    }
};
```

The fields here belong to one connection session. If a single `SessionHandler` is accidentally shared, login or disconnect on one channel can affect another channel's state.

Many codecs also hold state across reads—for example, a decoder assembling one frame from multiple TCP reads. Do not share a decoder with accumulated state across channels. Create a new decoder inside the initializer unless the specific decoder's API permits sharing.

### Shared Handlers Must Restrict State

A metrics handler can be shared if its configuration is immutable and counters use thread-safe mechanisms. Per-channel state can live in a per-channel handler or in a channel `Attribute`.

Using the same `AttributeKey` does not turn channel values into a single global variable. However, if you assign the same mutable object as the attribute value across multiple channels, that object is still shared and requires appropriate synchronization.

Similarly, do not store a single `ChannelHandlerContext` in a field of a shared handler to represent the "current connection." The handler can be invoked for many contexts belonging to different channels.

## 6. Shared Allocator; ByteBuf Has Specific Ownership

An allocator such as `PooledByteBufAllocator.DEFAULT` can serve many channels. Sharing an allocator allows reusing the allocation mechanism, but it does not mean all buffers share one owner or stay alive until application shutdown.

For reference-counted buffers, every path must identify:

- Who currently holds a valid reference.
- When ownership is transferred to the pipeline or another component.
- When `retain()` is required because an additional holder is created.
- Which success, failure, and cancellation branches perform the corresponding `release()`.

For instance, `SimpleChannelInboundHandler<ByteBuf>` automatically releases the message by default after `channelRead0()` finishes. Reading synchronously inside the callback requires no extra release. If you want to retain the buffer for processing after the callback, you must design ownership for the async work, including when the executor rejects or cancels the task.

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Used only inside the callback; handler auto-releases msg when callback returns.
    int size = msg.readableBytes();
    recordMessageSize(size);
}
```

When handing an outbound buffer to `writeAndFlush()`, treat the write as a transfer of ownership per the pipeline contract. Do not call `release()` again on the same reference just because the write future completed. If data must be kept for retries or asynchronous logging, the additional holder must acquire its own reference and release policy.

`retain()` increments the reference count; it does not lock memory and does not protect `readerIndex`, `writerIndex`, or contents against concurrent access. `slice()` and `duplicate()` can also share underlying memory with the original buffer. Variants `retainedSlice()`/`retainedDuplicate()` acquire an extra reference but still do not create an independent copy of the data.

Do not store a `ByteBuf` in an application-level cache just because the allocator is an application-level resource. Buffers have individual lifecycles, and caches must have clear eviction and release rules.

After closing channels, pool-managed direct memory may remain retained for reuse. The process memory figure not dropping immediately is insufficient to conclude a leak. Combine the leak detector, count of retained buffers, actual load, and memory usage trends across multiple operational cycles.

## 7. TLS, Executors, and Dependent Resources

### TLS

Channels sharing the same TLS policy can usually share one `SslContext`. Each connection needs its own `SslHandler` and `SSLEngine` state.

```java
// sslContext is prepared and managed at the appropriate scope.
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(
        sslContext.newHandler(ch.alloc(), remoteHost, remotePort));
    ch.pipeline().addLast(new ApplicationHandler());
}
```

Sharing a context is only appropriate when certificates, trust settings, protocols, and related policies align. Tenants with different security requirements may need separate contexts. Hostname identity verification for TLS clients must be configured properly; passing host/port to `newHandler()` does not replace full identity verification policy on its own.

Some OpenSSL implementations carry native resources and reference counting. The owner must follow the release API of the implementation in use. Do not release the ownership reference of a shared context while dependent components still need to create or use connections under the designed lifecycle.

### Business Executors

Offloading heavy work off the event loop protects I/O threads, but that executor is also a resource requiring management. If instances share an executor:

- Stopping one instance must not shut down the shared executor.
- Queues must have bounds and an overload policy.
- Tasks belonging to a stopped instance must be canceled or check state before producing new side effects.
- Tasks holding buffers or external resources must have cleanup paths on rejection, failure, and cancellation.

If a task finishes off the event loop and needs to update state accessible only on the event loop, submit the update back to the channel's executor while handling the case where the channel/runtime is closed or no longer accepts tasks.

### Timers and Reconnects

Timers can use a shared scheduler infrastructure, but each heartbeat's or reconnect's `ScheduledFuture` still belongs to the instance that created it. A stopped instance must cancel its schedules and disable further scheduling.

Simply calling `cancel()` is not enough if the callback has already begun running. The callback must check stopping state before opening a new connection or scheduling the next attempt. Operations such as checking state, initiating a connection, and registering the channel must be coordinated so no connection slips past the cleanup list.

## 8. Example: Two Clients Borrowing the Same Transport

The example below uses Netty 4.1 and Java. Each client instance owns the channels it opens. `SharedTransport` owns the event loop group. The default allocator is referenced as a shared resource, not treated as a per-client allocator requiring closing.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.ChannelGroupFuture;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.GlobalEventExecutor;
import java.util.concurrent.TimeUnit;

final class SharedTransport {
    final NioEventLoopGroup eventLoops = new NioEventLoopGroup();

    // Only called by the application owner after clients have stopped.
    Future<?> shutdown() {
        return eventLoops.shutdownGracefully(2, 15, TimeUnit.SECONDS);
    }
}

final class ClientInstance {
    private final Bootstrap bootstrap;
    private final ChannelGroup ownedChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE, true);

    private boolean stopping;
    private ChannelGroupFuture closeFuture;

    ClientInstance(SharedTransport transport) {
        bootstrap = new Bootstrap()
            .group(transport.eventLoops)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.ALLOCATOR,
                    PooledByteBufAllocator.DEFAULT)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(
                        new LengthFieldBasedFrameDecoder(
                            1024 * 1024, 0, 4, 0, 4));
                    ch.pipeline().addLast(new LengthFieldPrepender(4));
                    ch.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx,
                                    ByteBuf msg) {
                                System.out.println(
                                    "Received " + msg.readableBytes()
                                    + " bytes on " + ctx.channel().id());
                            }
                        });
                }
            });
    }

    synchronized ChannelFuture connect(String host, int port) {
        if (stopping) {
            throw new IllegalStateException("Client is stopping");
        }

        ChannelFuture attempt = bootstrap.connect(host, port);
        // Track connecting channels immediately; do not wait for connect success.
        ownedChannels.add(attempt.channel());
        return attempt;
    }

    synchronized ChannelGroupFuture close() {
        if (closeFuture != null) {
            return closeFuture;
        }

        stopping = true;
        closeFuture = ownedChannels.close();
        return closeFuture;
    }
}
```

Key design decisions in this example:

- Each `ClientInstance` has its own bootstrap and channel set, while the group is injected from outside.
- Decoder, encoder, and inbound handler are instantiated fresh for every channel.
- `connect()` and `close()` share a lock so `close()` cannot miss the window between creating a channel and recording it.
- Channels are recorded even while connecting; tracking only succeeded connections can miss pending connect attempts.
- `DefaultChannelGroup` is created with `stayClosed = true`, so channels added after the group has closed are also closed. This is an extra safeguard, not a replacement for state coordination.
- `close()` returns the same future on subsequent calls and does not shut down the shared group.
- `GlobalEventExecutor.INSTANCE` is borrowed to power `ChannelGroup`'s mechanism; the client does not shut down this shared executor.

On a management thread independent of the event loop, the cleanup sequence can be:

```java
SharedTransport transport = new SharedTransport();
ClientInstance clientA = new ClientInstance(transport);
ClientInstance clientB = new ClientInstance(transport);

try {
    clientA.connect("127.0.0.1", 9001).sync();
    clientB.connect("127.0.0.1", 9002).sync();
    // Run application; both clients share the transport.
} finally {
    ChannelGroupFuture closingA = clientA.close();
    ChannelGroupFuture closingB = clientB.close();
    try {
        closingA.sync();
        closingB.sync();
    } finally {
        transport.shutdown().sync();
    }
}
```

This `sync()` snippet only illustrates a coordinating thread that is allowed to wait. Inside Netty callbacks, coordinate via listeners or asynchronous futures; never block the event loop that executes the task the callback is waiting on.

The example focuses on channel and event loop ownership. A real client must also track request promises, business tasks, deadlines, and reconnects. A channel close future does not by itself prove that those tasks have ended. An application-level `stop()` API should signal completion only after all stopping conditions are met.

## 9. Dependency-Ordered Shutdown Sequence

Lower-level resources must stop generating new work before shared infrastructure is turned off. A generally suitable sequence is:

1. **Transition state to stopping:** reject new requests and disable reconnects/heartbeats that create more work.
2. **Stop accepting new inputs:** for servers, close listeners; for clients, block connects and new request submissions per chosen policy.
3. **Handle in-flight work:** allow completion within a deadline or actively fail requests; do not leave promises waiting indefinitely.
4. **Close channels owned by the instance:** including active connections, pending connections, and associated accepted channels.
5. **Complete instance cleanup:** cancel schedules, handle remaining tasks, release retained references, and clean up private resources.
6. **Stop shared infrastructure:** after all borrowers have stopped, the owner shuts down groups/executors and awaits termination per policy.

If connections need to be drained before closing, protocol or application-specific conditions are required. `EventLoopGroup.shutdownGracefully()` does not know which business requests are done and does not replace managing active channels.

Ordering between a business executor and an event loop also depends on callback direction. If a business task still needs to post results back to an event loop, complete or cancel it before the event loop stops accepting tasks. If a cleanup listener needs another executor, that executor must also stay alive long enough. Draw a dependency graph to determine order rather than shutting down fields in declaration order.

### Partial Initialization Failures

Ownership must still hold even when the application has not finished starting up. For example, binding server A succeeds while binding server B fails:

- If both belong to the same full-application startup, the application owner may need to close A and shut down the group it created.
- If B is an instance added to an already-running runtime, B only cleans up B's resources; A and the shared group must keep serving.

Do not place `group.shutdownGracefully()` in every error branch of a client simply because that branch has visibility of the `group` variable. Seeing a resource does not mean owning that resource.

## 10. Backpressure Must Account for Both Per-Instance and Global Scope

Channels sharing an event loop do not share a single outbound queue. Each channel has its own write state and accumulation level. However, total channels, queued write buffers, and tasks still contend for memory, CPU, and event loop time.

`WriteBufferWaterMark` together with `isWritable()` provides signals for data producers. Exceeding the high watermark does not automatically turn `write()` into a rejected operation or enforce a hard memory cap. The application must pause/throttle production or apply an appropriate bounding policy.

For example, if each client can hold thousands of queued messages, multiplying the number of clients increases total memory demand even though every client stays within its "individual limit." Therefore control both:

- Connection count and queued data volume per instance.
- In-flight request count and business queues per tenant or client.
- Total direct memory, total pending tasks, and service capacity of the shared transport.

Using separate groups per instance does not automatically solve unbounded outbound queues or buffers held too long. Sharing mechanisms must go hand-in-hand with budgets and overload responses.

## 11. Verifying Ownership and Operational Observability

A sound lifecycle design needs concrete verification scenarios:

| Scenario | Expected Outcome |
|---|---|
| Stop client A while B continues running | A's channels close; B remains connected, able to read and write; shared group has not shut down |
| Call stop multiple times | Does not trigger conflicting cleanup; completion result is consistent |
| Stop concurrent with connect | No instance channel is left outside management |
| Reconnect callback fires right around stop | No new reconnect cycle is created after the instance has stopped |
| Bind/connect fails | Resources created by that initialization attempt are cleaned up within the proper scope |
| Task holding buffer is rejected/canceled | Reference owned by that task is released exactly once |
| Full application stop | Instances terminate, then application-owned groups and executors terminate |

`EmbeddedChannel` is useful for verifying pipeline logic, codecs, and handler release paths. At the end of a test, handle remaining messages in inbound/outbound queues; `finishAndReleaseAll()` is an appropriate tool in many such tests. However, `EmbeddedChannel` does not prove that a real application's shared group has terminated or that real TCP connections were not leaked. Runtime claims require corresponding integration scenarios.

Metrics should also distinguish scope:

- **Per instance:** lifecycle state, channel count, pending connect count, in-flight request count, scheduled reconnect count, queued outbound bytes if tracked by the application.
- **Per runtime:** group and thread counts, event loop task latency, allocator memory usage, shared executor utilization, and shutdown duration.

Looking only at global metrics makes it hard to tell which instance is holding resources. Looking only at individual instances can miss aggregate overload on shared infrastructure.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `EventLoopGroup` per request | Excess threads and initialization/cleanup overhead | Create group at the appropriate runtime scope and inject it into users |
| Client closes externally passed group | Other clients lose I/O infrastructure | Clearly define borrowed resources; client closes only what it owns |
| One mutable handler serving multiple connections | Mixed sessions, races, and corrupted data | Per-channel handler or safely designed shared state |
| Cloning bootstrap and treating group as private | Accidentally shutting down a group serving elsewhere | Treat clone as config cloning; audit shared references |
| Closing only the TCP listener | Accepted channels stay alive | Manage and close the connection set per stop policy |
| Managing channels only after connect succeeds | Misses pending connects during stop | Register channel/attempt at initiation and coordinate races |
| Canceling timer without checking callback state | Reconnect reappears after stop | Callback checks state and new-work creation is coordinated |
| Calling `retain()` and assuming buffer is thread-safe | Index errors, data corruption, or races | Separate ownership from synchronization; copy or restrict access when needed |
| Shutting down event loop before dependent tasks | Rejected callbacks, incomplete promises or cleanup | Stop according to dependency graph and track completion futures |
| Waiting via `sync()` inside an event loop callback | Blocks I/O or causes deadlock | Use async listeners/futures on I/O threads |

## Self-Check

1. A client receives an `EventLoopGroup` via its constructor. What in the API contract indicates whether it borrows or owns the group? When the client stops, which resources is it allowed to close?
2. Two bootstraps are cloned from the same template. Why can you not yet conclude they have independent infrastructure lifecycles?
3. A handler is annotated `@Sharable` but keeps `currentUserId` in a field. Which channels can read or write that field, and does the annotation solve the problem?
4. A `ByteBuf` has a reference count greater than one. Why is that still not proof that two threads can modify it concurrently?
5. How do closing a listener, closing accepted channels, and shutting down a worker group differ in a runtime serving multiple servers?
6. If `stop()` has already closed all currently known channels just as a reconnect callback fires, what mechanism is needed to prove the instance does not create additional connections?
7. When stopping A, how do you verify B still works to catch ownership bugs that merely checking "A is closed" would miss?

Clear ownership boundaries allow an application to reuse Netty infrastructure efficiently while still stopping individual instances independently. Every resource needs a designated owner, every reference needs a release path, and every completion future needs a clear lifecycle meaning.
