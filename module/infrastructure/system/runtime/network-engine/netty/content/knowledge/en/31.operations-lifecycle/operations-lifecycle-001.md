# Ownership of EventLoopGroup, Resolver, and Connection Pool

In a Netty application, `EventLoopGroup`, address resolver groups, and connection pools are all resources that outlive a single request. They create or manage threads, resolvers, and sockets; therefore, they need a clear owner, an appropriate sharing scope, and a consistent shutdown order. This lesson places all three components into a unified lifecycle model to avoid redundant resource creation, accidentally closing resources still in use, or exhausting the pool under load.

The scope belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module: building asynchronous clients/servers with Netty, organizing EventLoop, Channel, pipeline, and TCP/UDP transports. The focus here is managing resources throughout the application's runtime and during shutdown.

## 1. Viewing Resources by Ownership

An operationally manageable approach is to have an application-level or service-level component create and own infrastructure resources. Clients, servers, and pools use them via injected configuration. Components that use a resource must not arbitrarily close shared resources.

| Resource | Role | Appropriate Owner | Typical Scope |
|---|---|---|---|
| `EventLoopGroup` | Creates and manages `EventLoop`s; registers Channels and executes I/O tasks | Application or service runtime | Shared across multiple Channels and Bootstraps with the same lifecycle |
| `AddressResolverGroup` | Provides resolvers for `EventExecutor`s/EventLoops and manages the corresponding resolver lifecycle | Runtime or client subsystem that creates the resolver group | Shared across connections requiring the same DNS policy |
| `ChannelPool` | Manages creating, leasing, reclaiming, and reusing Channels connected to a target | Client subsystem owning connections to that endpoint | Typically one pool per endpoint or equivalent configuration group |
| `Channel` | A specific connection, along with its pipeline and protocol state | Pool manages pooled Channels; client manages standalone Channels | A single TCP connection or a specific transport connection |

Ownership means that the component is responsible for creating, configuring, closing, and tracking the resource's state. Usage rights only permit invoking appropriate operations while the resource remains active. For example, a pool may use the runtime's `EventLoopGroup` to create Channels, but it must not shut down that group if the runtime still has other servers or clients using it.

```mermaid
flowchart TD
    A[Application Runtime] --> B[EventLoopGroup]
    A --> C[AddressResolverGroup]
    A --> D[Client Subsystem]
    D --> E[Connection Pool]
    E --> F[Channel A]
    E --> G[Channel B]
    B -. registers and runs I/O .-> F
    B -. registers and runs I/O .-> G
    C -. resolves hostname .-> E
```

The diagram shows management relationships at the architectural level. The resolver is used by Bootstrap when address resolution is needed; the EventLoopGroup provides EventLoops to register Channels and handle I/O. The pool manages the Channels it leases out, while the runtime coordinates when shared resources are closed.

## 2. EventLoopGroup: Create Once, Use Throughout the Service Lifecycle

`EventLoopGroup` is a group of `EventLoop`s. Each EventLoop acts both as an executor processing tasks and as the registration and I/O processing point for Channels. When a Channel is registered, Netty assigns the Channel to an EventLoop; during that registration lifecycle, I/O events and tasks bound to the Channel are typically processed sequentially on the selected EventLoop.

This leads to two operational consequences:

- Creating a `NioEventLoopGroup` per request or per connection increases thread count and unnecessary resource management overhead. A single group can serve many Channels.
- A handler that blocks an EventLoop slows down other Channels handled on the same EventLoop. Do not run slow synchronous queries, long lock waits, `sleep`, or heavy CPU processing directly on the I/O thread.

### 2.1. Distinguishing Groups for Server and Client

For a TCP server using `ServerBootstrap`, two groups are typically configured:

- **Boss group** registers the server Channel and accepts new connections.
- **Worker group** registers client connection Channels after accept and handles their I/O.

For a client using `Bootstrap`, the group is configured via `group(...)`; client Channels are registered to that group. A single `EventLoopGroup` can be shared by multiple Bootstraps and multiple clients if they belong to the same management scope and share a lifecycle.

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap serverBootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Install decoder, encoder, and application handlers.
        }
    });
```

This configuration illustrates group ownership; the application still needs to bind the server, track child Channels, and close them upon stopping. The thread count of a group should be decided based on I/O load, processing weight inside handlers, and machine resources. Increasing the thread count does not automatically resolve blocked handlers or overloaded CPU processing.

### 2.2. Do Not Tie Group Lifecycle to a Channel

A Channel uses an EventLoop provided by the group, but the Channel does not own the entire group. Closing a Channel only terminates that connection; it does not mean shared EventLoops need to stop. Conversely, shutting down a group can leave many registered Channels unable to continue I/O.

Therefore, avoid patterns like the following:

```java
// Avoid: creating and shutting down a group for each call.
EventLoopGroup group = new NioEventLoopGroup();
try {
    new Bootstrap().group(group);
    // Perform a single connection.
} finally {
    group.shutdownGracefully();
}
```

Instead, create the group in the constructor or startup phase of the runtime/client service, pass it to Bootstrap, and only shut it down when the owner enters its stop phase. If multiple components share a group, a higher-level owner must coordinate the shutdown; individual child components must not close the shared group on their own.

## 3. Resolver: Address Resolution Policy Also Has a Lifecycle

When connecting by hostname, Netty needs to translate the hostname into an IP address before completing the connection. `AddressResolverGroup` provides a resolver matching an `EventExecutor` and manages the resolvers created for that executor group. A resolver group can be configured on `Bootstrap` using `resolver(...)`.

Netty offers multiple options. `DefaultAddressResolverGroup.INSTANCE` uses the JVM's default address resolution mechanism. When application-level DNS control is needed, such as TTL, negative cache, name servers, or preferred address types, `DnsAddressResolverGroup` from the `netty-resolver-dns` module can be used.

Do not assume all hostname resolution approaches share the same asynchronous characteristics. Resolvers based on the JVM mechanism may incur latency from the OS name service or deployment environment. If predictable DNS latency is required, cache and name server control is needed, or you want to avoid relying on the JVM's synchronous resolution path, consider Netty's DNS resolver and measure its behavior in the actual environment.

Example of creating a DNS resolver group:

```java
AddressResolverGroup<InetSocketAddress> resolverGroup =
    new DnsAddressResolverGroup(
        new DnsNameResolverBuilder()
            .channelType(NioDatagramChannel.class)
            .nameServerProvider(
                DnsServerAddressStreamProviders.platformDefault())
            .ttl(30, 300)
            .negativeTtl(5));
```

This snippet illustrates a DNS policy that caches successful results within the configured TTL range and caches negative results for a short duration. TTL values must align with the system's DNS policy and address update requirements; they are not universal optimal values for every environment. When using Netty's DNS resolver, a `netty-resolver-dns` dependency compatible with the Netty version in use is required.

Attaching the resolver group to Bootstrap:

```java
Bootstrap clientBootstrap = new Bootstrap()
    .group(ioGroup)
    .channel(NioSocketChannel.class)
    .resolver(resolverGroup)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Set up the pipeline for the client connection.
        }
    });
```

When using `connect(host, port)`, Bootstrap can use the configured resolver to handle the hostname. If the application already holds a resolved `InetSocketAddress`, you must understand whether that address remains appropriate with respect to DNS rotation, failover, and record time-to-live.

### 3.1. Choosing a Resolver Based on Requirements

| Requirement | Selection Approach | What to Verify |
|---|---|---|
| Simple application, JVM resolution mechanism is acceptable | `DefaultAddressResolverGroup.INSTANCE` | Default resolver behavior and DNS lookup impact in the deployment environment |
| Need TTL, negative cache, or custom DNS settings | `DnsAddressResolverGroup` | TTL, name servers, timeout, query count, and `netty-resolver-dns` dependency |
| Hostname has multiple addresses or IPv4/IPv6 policy needed | DNS resolver with appropriate address type configuration | Address ordering, reachability, and fallback behavior |

Do not create a new `AddressResolverGroup` for each `connect` call. Create the group at the runtime/client subsystem scope and reuse it. If using Netty's default singleton, treat it as a shared library resource; do not close the singleton from a child component. For an application-created resolver group, the owner of the group must call `close()` after the subsystem has stopped creating connections and no address resolution operations are still in progress.

A resolver group does not replace `EventLoopGroup` and is not a connection pool. It resolves address names and manages resolvers; the pool manages already-created connected Channels. Closing a resolver group too early can break subsequent hostname resolutions, even if already-connected Channels are still transferring data.

## 4. Connection Pool: Limiting and Reusing Channels

Creating a TCP connection incurs socket setup, protocol handshake, and potentially TLS overhead. For clients sending many requests to the same endpoint, a pool helps reuse active Channels and limit concurrent connections.

Netty provides `ChannelPool`, `SimpleChannelPool`, and `FixedChannelPool` in `io.netty.channel.pool`. `FixedChannelPool` allows limiting the number of concurrently acquired Channels and pending acquire requests. These limits should be configured according to server capacity, file descriptor limits, target latency, and client concurrency.

A pool typically belongs to a client subsystem connecting to one endpoint with a consistent set of configurations. For example, a pool to `orders.internal:8443` may use its own TLS, timeout, and pipeline; you should not reuse the same pool for an endpoint with a different TLS or protocol policy. If the system connects to multiple endpoints, manage pools using an explicit identifying key such as host, port, protocol, and security configuration.

```java
ChannelPool pool = new FixedChannelPool(
    clientBootstrap,
    new ChannelPoolHandler() {
        @Override
        public void channelCreated(Channel channel) {
            // Record metrics or state for the new Channel.
            // The pipeline is already configured by Bootstrap.handler(...).
        }

        @Override
        public void channelAcquired(Channel channel) {
            // Record when the Channel is leased to a task.
        }

        @Override
        public void channelReleased(Channel channel) {
            // Record when the Channel is returned to the pool.
        }
    },
    32);
```

In this example, `32` is the maximum number of Channels concurrently leased by the pool according to the constructor used; the actual number must be measured and configured. When the limit is reached, acquire requests may wait or fail depending on timeout and queue configuration. Set limits on pending acquires and wait timeouts so the queue does not grow unbounded when the server is slow.

### 4.1. Lifecycle of a Channel in the Pool

```mermaid
stateDiagram-v2
    [*] --> Creating: pool needs connection
    Creating --> Idle: connect succeeded
    Creating --> Closed: connect failed
    Idle --> Leased: acquire succeeded
    Leased --> Idle: release after completing exchange
    Leased --> Closed: error or unsafe protocol state
    Closed --> Creating: pool creates replacement connection
    Idle --> Closed: pool closes or evicts Channel
    Closed --> [*]
```

Each `acquire()` call creates a lease: the current task is responsible for completing the protocol exchange and returning the Channel to the pool exactly once. If an error leaves the Channel unsafe for reuse, close or evict the Channel according to pool/health-check policy. Do not hold a Channel indefinitely after acquiring it; doing so reduces available connections and can cause other tasks to wait forever.

### 4.2. Acquire and Release Must Span the Entire Request/Response

Pool APIs are asynchronous. `pool.acquire()` returns a Netty `Future<Channel>`; `pool.release(channel)` also returns a Future. A task may only release after the entire exchange has finished—for instance, once the corresponding response has been received and decoded.

```java
pool.acquire().addListener((Future<Channel> acquireFuture) -> {
    if (!acquireFuture.isSuccess()) {
        result.completeExceptionally(acquireFuture.cause());
        return;
    }

    Channel channel = acquireFuture.getNow();
    CompletionStage<Response> exchange = sendAndReceive(channel, request);

    exchange.whenComplete((response, error) -> {
        if (error != null) {
            // If the Channel may have leftover data or an unknown protocol
            // state, discard it according to application policy.
            channel.close().addListener(closeFuture ->
                pool.release(channel).addListener(releaseFuture ->
                    result.completeExceptionally(error)));
            return;
        }

        pool.release(channel).addListener(releaseFuture -> {
            if (!releaseFuture.isSuccess()) {
                result.completeExceptionally(releaseFuture.cause());
            } else {
                result.complete(response);
            }
        });
    });
});
```

This is a skeleton illustrating the asynchronous flow; `sendAndReceive(...)` and `result` are application-defined components. In production code, you must handle the case where release fails after a response has already been received, ensure `result` is completed exactly once, and check how the pool implementation handles closed Channels. With `FixedChannelPool`, returning the lease is necessary for the pool to update its count of leased Channels and serve pending requests.

Do not release immediately after `writeAndFlush()` if the response has not arrived yet. Write completion only proves the write operation was processed at the transport layer; it does not prove the server processed the request or the client received the response. Nor should two independent requests share one Channel in sequential request/response style if the protocol does not support safe response correlation. For multiplexing protocols such as HTTP/2, multiple streams can share a Channel, but stream management and concurrency limits must follow protocol mechanisms.

### 4.3. Backpressure and Pool Health

A pool is only useful when its limits reflect actual capacity. Monitor at least:

- Number of acquired Channels, idle Channels, and pending acquire requests.
- Acquire wait time, connect time, and request completion time.
- Rate of acquire timeouts, connect failures, closed Channels, and release failures.
- Number of newly created connections, reuses, and Channels evicted by health checks.

If acquire time increases, the wait queue grows continuously, or the timeout rate is high, the pool may be too small, leases may be held too long, the server may be responding slowly, or traffic may exceed processing capacity. Mechanically increasing `maxConnections` can shift pressure onto the server and worsen the situation. Inspect lease hold times and endpoint capacity before raising limits.

Configure timeouts for connect, acquire, and request at their respective layers. Acquire timeout protects the pool queue; connect timeout bounds connection establishment time; request timeout bounds protocol response wait time. These are distinct limits and must be measured separately. Health checks only verify certain liveness conditions of a Channel; they do not guarantee the server can still process business logic correctly.

## 5. Coordinating the Lifecycle of All Three Resources

Initialization and shutdown order must reflect dependency relationships:

1. Runtime creates `EventLoopGroup`.
2. Runtime creates the resolver group if the application owns a dedicated resolver.
3. Client subsystem configures `Bootstrap` with the group and resolver, then creates the pool.
4. Pool creates and manages Channels as connection requests arrive.
5. Upon stopping, the application stops accepting new work and stops granting new leases.
6. Wait for active leases to complete within an allowed deadline; then close or discard remaining Channels and close the pool.
7. Close the application-owned resolver group.
8. Finally shut down `EventLoopGroup` and await completion of the Future on a shutdown-coordinating thread.

If an `EventLoopGroup` is shared across multiple client subsystems or also with a server, only the top-level runtime shuts down that group after all dependent components have stopped. One pool must not close another client's group just because its own pool has closed.

### 5.1. Example of Managing Server Groups

A server must track both the server Channel and accepted connection Channels. Closing the server Channel stops accepting new connections; existing connections must be drained or closed according to application policy. `ChannelGroup` is a convenient way to collect child Channels.

```java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();
ChannelGroup childChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
Channel serverChannel = null;

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(bossGroup, workerGroup)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                childChannels.add(channel);
                // Set up the pipeline for the new connection.
            }
        });

    serverChannel = bootstrap.bind(8080).sync().channel();
    serverChannel.closeFuture().sync();
} finally {
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }
    childChannels.close().awaitUninterruptibly();
    workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();
    bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();
}
```

This snippet assumes initialization and shutdown run on the application's coordinating thread. Do not call `sync()`, `await()`, or synchronously wait for shutdown from the EventLoop handling the Channel itself, as doing so can block the EventLoop and cause deadlock or stall I/O progress. For servers requiring graceful drain, stop accepting new requests, wait for in-flight requests within a deadline, and only then close child Channels.

### 5.2. Shutdown Sequence for a Client Subsystem

For a pooled client, shutdown can be organized at a service-level interface as follows:

```java
void stopClientSubsystem() {
    acceptingRequests.set(false);  // Reject new work.
    stopNewPoolAcquires();         // Do not grant additional leases.
    awaitOutstandingLeases();      // Wait within configured deadline.

    pool.close();                  // Close the pool and pool-managed idle Channels.
    resolverGroup.close();         // Close only if the subsystem owns this group.

    ioGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
        .syncUninterruptibly();    // Performed only by the runtime owning the group.
}
```

`stopNewPoolAcquires`, `awaitOutstandingLeases`, and `acceptingRequests` are application coordination logic, not Netty APIs. Design an acquire-stopping barrier so no new leases appear during drain. If `ioGroup` is shared, its shutdown must be delegated up to the runtime; the subsystem only closes the pool and resolver group it actually owns.

`shutdownGracefully(...)` initiates an orderly stop and returns a Future. You can await the Future from an application shutdown thread to know when the group has terminated. Do not await this Future inside a handler or EventLoop. The shutdown timeout should be long enough for running tasks to finish yet bounded so the process does not hang indefinitely.

## 6. Common Lifecycle Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Creating an EventLoopGroup per request | Excess threads, higher overhead, and hard-to-control shutdown | Create the group at runtime/service level and reuse it |
| Pool shutting down a shared EventLoopGroup | Other clients or servers lose I/O capability | Separate ownership clearly; only the runtime owning the group shuts it down |
| Closing resolver before stopping connection creation | Subsequent connects requiring DNS can fail | Stop new requests/acquires, drain connections, then close resolver |
| Releasing Channel right after writing request | Response may arrive after Channel is leased to another request | Release only after the protocol exchange completes |
| Failing to release in error handling | Pool leaks leases even though Channel is no longer used | Use a single completion path ensuring proper release or Channel eviction |
| Unbounded acquire wait queue | Memory and latency grow when endpoint is overloaded | Bound pending acquires, set timeouts, and fail in a controlled manner |
| Sharing a pool across different endpoints/configs | Wrong destination or wrong security policy | Key pools by endpoint and protocol/TLS configuration |
| Synchronous waiting on an EventLoop | Blocks I/O, potential deadlock | Move waiting to a coordinating thread or chain Future/CompletionStage |
| Shutting down group before closing Channels | Channels are interrupted and close operations may not finish as expected | Close server/client Channels and pools first, group last |

An important sign is errors that appear only under high load or during deploy/restart: the pool may be holding leases too long, pending acquires may be unbounded, or shutdown may happen while Channels still have in-flight requests. Correlate pool metrics with Channel lifecycle logs and EventLoop state to pinpoint the bottleneck.

## 7. Actionable Design Principles

- Document explicitly who creates and who closes each `EventLoopGroup`, `AddressResolverGroup`, and `ChannelPool` in component diagrams or operational documentation.
- Create groups and resolvers at a level matching the service lifecycle; avoid initializing them inside handlers or request processing paths.
- Share `EventLoopGroup` when components have compatible lifecycles; do not share resources merely for convenience if their shutdown policies differ.
- Create pools per endpoint and connection configuration; set justified limits on connections, pending acquires, and timeouts.
- Treat every acquire as a lease that must be completed exactly once, including when the request fails or the Channel is closed.
- Never block an EventLoop; any waiting for shutdown or drain must be coordinated from a thread outside the EventLoop.
- On shutdown, stop new work, drain in-flight work, close pools/resolvers owned by the subsystem, and then close the EventLoopGroup at the runtime level.
- Measure acquire time, lease count, idle Channel count, connect failures, and shutdown duration to detect operational issues early.

When these principles are applied, the lifecycles of I/O threads, hostname resolution, and connections are managed along the same ownership boundaries. That enables Netty clients/servers to reuse resources reliably, bound pressure on endpoints, and stop services in a controlled manner.
