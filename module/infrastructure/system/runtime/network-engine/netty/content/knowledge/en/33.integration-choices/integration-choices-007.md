# Managing Netty Lifecycle in Spring Boot

Netty provides an asynchronous I/O model built around `EventLoop`, `Channel`, and handler pipelines. Spring Boot provides the application lifecycle, dependency injection, configuration, health indicators, and application shutdown mechanisms. When combining the two platforms, the application must clearly define who creates, who uses, and who closes each Netty resource. Otherwise, the application may bind a port successfully yet fail to release the port on shutdown, keep threads alive after the context closes, spawn unintended `EventLoopGroup` instances, or continue accepting connections while dependencies have already stopped.

This lesson builds a long-lived, production-operable integration approach: Spring manages a lifecycle component that owns the Netty server; that component creates and closes `EventLoopGroup`, the listener `Channel`, and child connections in order. The same pattern extends to Netty clients, multiple listeners, TLS, readiness, and integration testing.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain the relationship between `ApplicationContext`, Spring bean lifecycles, and `Channel`/`EventLoopGroup` lifecycles.
- Choose the right place to initialize a Netty server or client inside a Spring Boot application.
- Manage bind, connect, startup failures, and asynchronous shutdown.
- Close listeners, active connections, timers, and `EventLoopGroup` instances in the proper order.
- Organize handlers with Spring dependencies while preserving thread-safety and reference counting.
- Distinguish application-owned Netty resources from resources owned by WebFlux/Reactor Netty.
- Write tests for Spring configuration, real port binding, context shutdown, and port release.
- Observe operational status, errors, and resource usage in deployment environments.

Examples target Java 17+, Spring Boot 3.x, and Netty 4.1.x. Specific APIs may differ across versions; use the Netty version managed by Spring Boot dependency management or the project's BOM unless there is a verified compatibility reason to override it.

## 2. Three Lifecycles to Distinguish

A Spring-integrated Netty application typically has at least three lifecycle layers:

1. **Application lifecycle:** Spring creates `ApplicationContext`, initializes beans, starts lifecycle components, emits readiness events, and closes the context.
2. **Netty infrastructure lifecycle:** `EventLoopGroup`, `Bootstrap`, server listeners, client connection pools, schedulers, and executors.
3. **Connection lifecycle:** each `Channel`, pipeline, per-connection stateful handlers, scheduled tasks, and retained `ByteBuf` data.

These layers are related but do not synchronize automatically. Closing `ApplicationContext` does not automatically locate every `EventLoopGroup` instantiated with `new`. Conversely, calling `shutdownGracefully` on a group does not automatically guarantee the listener stopped accepting connections or in-flight requests finished.

| Resource | Appropriate Creation Time | Owner | Close Timing |
|---|---|---|---|
| `ApplicationContext` | When Spring Boot starts | Spring Boot | When the application stops |
| `EventLoopGroup` | When the Netty lifecycle bean starts | A designated lifecycle manager or bean factory | After dependent Channels and tasks have stopped |
| Server listener `Channel` | Upon successful bind | Server lifecycle manager | At the start of shutdown |
| Accepted child `Channel` | When a client connects | Channel registry / `ChannelGroup` | After the drain window or when forced close is required |
| Client `Channel` | Upon successful connect | Client manager or connection pool | When the pool stops or the connection expires |
| `ScheduledFuture` | When registering periodic tasks | Component that created the task | When the Channel or application stops |
| `ByteBuf` | During decode, encode, or payload creation | Handler currently holding ownership | After processing or ownership transfer |
| Non-EventLoop executor | When configuring worker pools | Component managing the executor | After stopping new task intake and draining remaining work |

A testable rule is: **every resource has one owner responsible for closing it**. Other beans may use the resource via constructor injection, but must never arbitrarily call `shutdown` or `close` unless they own it.

## 3. How Does Spring Manage Lifecycles?

Spring instantiates singleton beans during `ApplicationContext` refresh. Once required singletons are created, Spring starts beans implementing `Lifecycle` and `SmartLifecycle` in phase order. When the context closes, Spring stops lifecycle components in reverse phase order, then executes bean destruction callbacks.

Common callbacks:

| Mechanism | When to Use | Characteristics |
|---|---|---|
| `@PostConstruct` | Simple bean state validation or preparation | Unsuitable for coordinating asynchronous shutdown |
| `@PreDestroy` | Simple, synchronous resource cleanup | Has no completion callback for Spring to await an async Netty chain |
| `DisposableBean.destroy` | Similar to `@PreDestroy`, when Spring API is preferred | Still must avoid long blocks or wrong close order |
| Bean `destroyMethod` | Declaring a bean's cleanup method | Useful for resources with a simple close method |
| `Lifecycle` | Components with start/stop semantics | Fits components tracking running state |
| `SmartLifecycle` | Components needing phase ordering, auto-start, and async stop callbacks | Usually the right choice for Netty servers/clients |

With Netty, closing `Channel` and `EventLoopGroup` returns `Future` instances. `SmartLifecycle` provides a `stop(Runnable callback)` method so Spring knows when stopping completes. This lets the manager kick off the resource-closing chain and invoke the callback once all required steps finish.

Do not place the entire server bind process inside `@PostConstruct`. Doing so causes bind failures during bean creation, makes ordering across multiple lifecycle components hard to express, and lacks a matching asynchronous stop mechanism. Also avoid creating an `EventLoopGroup` per request or per client connection.

### 3.1. Phases and Startup Ordering

`SmartLifecycle` supports `getPhase`. On startup, lower phases run first; on shutdown, higher phases stop first. Thus, a listener needing background services ready can use a higher phase than those services. On shutdown, the listener stops before dependencies at lower phases.

Do not arbitrarily set `Integer.MAX_VALUE` on every bean. Choose phases intentionally and document dependencies. If a component only needs to start after Spring emits `ApplicationReadyEvent`, consider `ApplicationListener` or `ApplicationRunner`; do not abuse phases to simulate a different event milestone.

### 3.2. `SmartLifecycle` Does Not Replace Readiness

`SmartLifecycle.start` typically executes during context refresh, before `ApplicationReadyEvent`. A successful bind only shows the socket is open; it does not prove databases, caches, business configuration, or other dependencies are ready.

Readiness signals orchestrators or load balancers whether an instance should receive traffic. In multi-component systems, explicitly define when the Netty listener is allowed to serve business requests and when readiness transitions to `ACCEPTING_TRAFFIC`.

## 4. Choosing an Integration Pattern

Three common patterns exist.

### 4.1. One Manager Owns the Entire Netty Server

A single bean implementing `SmartLifecycle` creates `EventLoopGroup`, configures `ServerBootstrap`, binds the listener, tracks child Channels, and closes everything when Spring stops.

Advantages:

- Clear ownership boundaries.
- Easy to enforce shutdown order across listener, child Channels, and `EventLoopGroup`.
- Bind failures fail startup cleanly.
- Easy to test by starting and closing an `ApplicationContext`.

This is a strong default pattern for a standalone Netty server inside a Spring Boot application.

### 4.2. `EventLoopGroup` as a Separate Bean

One or more `EventLoopGroup` beans are defined in `@Configuration`. Server managers receive groups via constructor injection and close only listeners and connections; the group bean handles group shutdown.

This pattern helps when multiple listeners or clients genuinely need to share a group. However, specify clearly:

- Which bean owns the group.
- All listeners/clients using the group must stop before the group shuts down.
- No other bean calls `shutdownGracefully`.
- Spring knows the dependency relationships so dependent beans destroy before the group bean.

If dependencies are not captured in the bean graph, relying merely on `@Bean` declaration order is insufficient.

### 4.3. Using Framework-Managed Resources

Spring WebFlux normally runs on Reactor Netty. If the application only builds HTTP APIs via WebFlux, let Spring Boot and Reactor manage their server resources. Do not create another `EventLoopGroup` set merely to replace internal mechanisms without need.

If the application needs a custom TCP protocol alongside WebFlux, treat the custom Netty server as its own resource subsystem. Only share event loops when framework APIs and ownership models permit it and you have verified that behavior on your exact version. Never shut down global or shared resources the application does not own.

## 5. Configuration and Dependencies

Use Spring Boot's dependency management to avoid accidentally mixing incompatible Netty versions. When using Netty directly, declare the exact artifacts required. The Maven snippet below illustrates dependencies; versions are managed by the project BOM.

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport</artifactId>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec</artifactId>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
</dependency>
~~~

Do not hardcode separate Netty versions on individual dependencies if the project already imports the Spring Boot BOM. If upgrading Netty for security fixes or feature needs, use centralized overrides and run the application's compatibility tests.

### 5.1. Externalizing Configuration

Ports, bind addresses, thread counts, and shutdown durations should be externalized configuration. For example:

~~~yaml
app:
  netty:
    host: 0.0.0.0
    port: 9000
    boss-threads: 1
    worker-threads: 0
    quiet-period: 2s
    shutdown-timeout: 10s

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

In this example, `worker-threads` set to `0` instructs Netty to use its runtime default thread count. This is a starting point, not optimal for every workload. Measure CPU load, Channel counts, I/O wait, and handler execution times before tuning.

`spring.lifecycle.timeout-per-shutdown-phase` caps how long Spring waits for one shutdown phase. This value must exceed or align with the stop budgets of components in that phase. It does not automatically make a hung shutdown safe; managers must still enforce timeouts and error handling.

### 5.2. Explicit Bind Addresses

Bind `0.0.0.0` when the server needs to listen across IPv4 interfaces. Bind loopback when only local machine access is allowed. In multi-NIC or IPv6 environments, configure explicit addresses and test inside real containers/VMs.

Never default to binding DNS-resolved addresses if interface stability is required. Never hardcode production ports in tests; use port `0` and read the actual bound port from the server `Channel`.

## 6. Creating Spring Configuration for Netty

YAML configuration can be mapped into a record:

~~~java
@ConfigurationProperties(prefix = "app.netty")
public record NettyServerProperties(
        String host,
        int port,
        int bossThreads,
        int workerThreads,
        Duration quietPeriod,
        Duration shutdownTimeout) {
}
~~~

Register the record via `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(NettyServerProperties.class)` in the Netty configuration class.

Example configuration:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(NettyServerProperties.class)
public class NettyConfiguration {
}
~~~

Do not read `System.getenv` or `application.yml` manually inside handlers. Spring already handles binding, validation, and profiles. Add Jakarta Bean Validation to reject out-of-range ports, negative thread counts, or invalid timeouts before creating resources.

Example invariants to validate:

- Port is in range 0 to 65535; production normally uses a fixed port, tests can use 0.
- Boss threads >= 1.
- Worker threads non-negative; 0 means Netty default in this example config.
- Quiet period non-negative and <= shutdown timeout.
- Host is non-empty.

## 7. Building the Netty Server Lifecycle Manager

The manager below demonstrates a TCP server with a single owner for `EventLoopGroup`, the listener, and child Channels. The example uses a length-prefixed frame decoder to illustrate the pipeline; production protocols need decoders/encoders matching the system wire format.

### 7.1. Per-Connection Handler Factory

~~~java
@FunctionalInterface
public interface RequestHandlerFactory {
    ChannelHandler create();
}
~~~

A factory allows each connection to receive its own handler when handlers hold per-Channel state. If a handler is completely stateless and thread-safe, the factory may return a shared instance annotated with `@ChannelHandler.Sharable`.

Never create a stateful singleton handler and add that instance to multiple pipelines. Netty rejects adding non-sharable handlers to multiple pipelines in several cases; even when permitted, shared mutable state corrupts data across connections.

### 7.2. Lifecycle Manager

~~~java
@Component
public final class NettyServerLifecycle implements SmartLifecycle {

    private static final Logger log =
            LoggerFactory.getLogger(NettyServerLifecycle.class);

    private final NettyServerProperties properties;
    private final RequestHandlerFactory handlerFactory;

    private final ChannelGroup childChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE, true);

    private final AtomicBoolean running = new AtomicBoolean();

    private volatile EventLoopGroup bossGroup;
    private volatile EventLoopGroup workerGroup;
    private volatile Channel serverChannel;

    public NettyServerLifecycle(
            NettyServerProperties properties,
            RequestHandlerFactory handlerFactory) {
        this.properties = properties;
        this.handlerFactory = handlerFactory;
    }

    @Override
    public synchronized void start() {
        if (running.get()) {
            return;
        }

        ChannelFuture bindFuture = null;

        try {
            EventLoopGroup boss = new NioEventLoopGroup(properties.bossThreads());
            bossGroup = boss;

            EventLoopGroup workers = new NioEventLoopGroup(properties.workerThreads());
            workerGroup = workers;

            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .option(ChannelOption.SO_BACKLOG, 256)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            childChannels.add(channel);

                            channel.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            1_048_576, 0, 4, 0, 4));

                            channel.pipeline().addLast(
                                    "requestHandler",
                                    handlerFactory.create());
                        }
                    });

            InetSocketAddress address =
                    new InetSocketAddress(properties.host(), properties.port());

            bindFuture = bootstrap.bind(address);
            bindFuture.sync();

            serverChannel = bindFuture.channel();
            running.set(true);

            log.info("Netty server bound to {}",
                    serverChannel.localAddress());

        } catch (InterruptedException e) {
            if (bindFuture != null) {
                bindFuture.channel().close().syncUninterruptibly();
            }
            Thread.currentThread().interrupt();
            shutdownGroupsAfterFailedStart();
            throw new IllegalStateException(
                    "Interrupted while binding Netty server", e);

        } catch (RuntimeException e) {
            if (bindFuture != null) {
                bindFuture.channel().close().syncUninterruptibly();
            }
            shutdownGroupsAfterFailedStart();
            throw e;
        }
    }

    @Override
    public void stop() {
        closeResourcesAsync().join();
        running.set(false);
    }

    @Override
    public void stop(Runnable callback) {
        closeResourcesAsync().whenComplete((ignored, error) -> {
            running.set(false);

            if (error != null) {
                log.error("Error while stopping Netty server", error);
            }

            callback.run();
        });
    }

    private CompletableFuture<Void> closeResourcesAsync() {
        Channel listener = serverChannel;

        CompletableFuture<Void> listenerClosed =
                listener == null
                        ? CompletableFuture.completedFuture(null)
                        : toCompletableFuture(listener.close());

        return listenerClosed
                .handle((ignored, error) -> null)
                .thenCompose(ignored ->
                        toCompletableFuture(childChannels.close())
                                .handle((value, error) -> null))
                .thenCompose(ignored -> shutdownGroupsAsync());
    }

    private CompletableFuture<Void> shutdownGroupsAsync() {
        List<CompletableFuture<Void>> shutdowns = new ArrayList<>();

        EventLoopGroup workers = workerGroup;
        EventLoopGroup boss = bossGroup;

        if (workers != null) {
            shutdowns.add(toCompletableFuture(
                    workers.shutdownGracefully(
                            properties.quietPeriod().toMillis(),
                            properties.shutdownTimeout().toMillis(),
                            TimeUnit.MILLISECONDS)));
        }

        if (boss != null) {
            shutdowns.add(toCompletableFuture(
                    boss.shutdownGracefully(
                            properties.quietPeriod().toMillis(),
                            properties.shutdownTimeout().toMillis(),
                            TimeUnit.MILLISECONDS)));
        }

        return CompletableFuture.allOf(
                shutdowns.toArray(new CompletableFuture[0]));
    }

    private void shutdownGroupsAfterFailedStart() {
        shutdownGroupsAsync().join();
        running.set(false);
    }

    private static CompletableFuture<Void> toCompletableFuture(
            io.netty.util.concurrent.Future<?> nettyFuture) {

        CompletableFuture<Void> result = new CompletableFuture<>();

        nettyFuture.addListener(future -> {
            if (future.isSuccess()) {
                result.complete(null);
            } else {
                result.completeExceptionally(future.cause());
            }
        });

        return result;
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return 100;
    }
}
~~~

This is an illustrative integration skeleton; production projects must add imports, logging conventions, validation, and internal error-handling policies. Key decisions in the example:

- `EventLoopGroup` instances are created in `start` and only this manager shuts them down.
- `bind` is awaited on Spring's startup thread, not on an EventLoop. This surfaces port conflicts immediately during startup.
- The listener closes before child Channels to stop accepting new connections.
- Child Channels close before `EventLoopGroup` because they depend on the groups to process I/O and callbacks.
- `stop(Runnable)` invokes the callback only after the resource-closing chain finishes.
- Listener/child close errors are handled so group shutdown still proceeds; in production, log each failure in detail rather than ignoring it silently.
- `stop()` blocks synchronously until completion, so only call it from standard lifecycle threads. Never call `stop()` from the server's own EventLoop.

If the manager needs to support restarts within the same `ApplicationContext`, explicitly model states (`NEW`/`STARTING`/`RUNNING`/`STOPPING`/`STOPPED`) and recreate groups after each stop. The example above targets one start/stop cycle per Spring `ApplicationContext` lifetime.

### 7.3. Why Is `ChannelGroup` Needed?

The server listener is the `Channel` representing the accepting socket. Each accepted client creates a separate child `Channel`. Closing the listener only stops new accepts; it does not automatically close already-accepted connections.

`ChannelGroup` tracks the set of child Channels and performs bulk operations on them. `DefaultChannelGroup` automatically removes closed Channels from the group. A similar group can track client connections, though separate groups by role when close policies differ.

`stayClosed` is enabled in the example so a Channel added to the group after shutdown starts is closed immediately. This guards against the race where a connection is accepted right as the listener stops and `ChannelInitializer` completes after the group close call.

`GlobalEventExecutor.INSTANCE` in the example is Netty's shared executor for managing `ChannelGroup` operations. The application does not own this global executor and must never shut it down. If passing a custom executor to `ChannelGroup`, that executor must have its own owner and lifecycle.

## 8. Binding and Startup Failures

Binding is asynchronous. Waiting for bind completion inside `SmartLifecycle.start` is helpful because:

- Spring considers startup successful only once the listener is bound.
- Port conflicts fail fast.
- Readiness cannot report success before the server is listening.
- The actual OS-assigned address can be logged.

Never call `sync` or `await` from a handler running on an EventLoop. An EventLoop cannot simultaneously block waiting on a Future that needs that same EventLoop to run and continue processing I/O; this is a classic cause of deadlocks or blocking-operation warnings.

When bind fails:

1. Log the address and root cause.
2. Shut down all created `EventLoopGroup` instances.
3. Do not mark the manager as running.
4. Rethrow startup failure so Spring does not treat initialization as successful.
5. Let supervision/monitoring detect process failure and apply restart policies.

Do not catch a bind error, log a mere warning, and let Spring Boot keep serving HTTP APIs while a mandatory protocol listener is dead. If the Netty listener is optional, represent that degraded state and readiness explicitly.

## 9. Managing Pipelines and Spring Handlers

A pipeline is created per Channel. Handlers inside the pipeline can be singleton Spring beans, prototype beans, or objects created by a factory. Choose scope based on the state the handler holds.

| Handler Kind | Suitable Registration | Conditions |
|---|---|---|
| Stateless, thread-safe handler | Can use singleton and `@Sharable` | Holds no per-Channel state; all dependencies are also thread-safe |
| Per-connection stateful handler | Create a separate instance per Channel | Never share mutable state across Channels |
| Handler needing Spring dependencies | Use factory/`ObjectProvider` or manager constructor | Clarify scope and who instantiates instances |
| Handler with timers or private buffers | Per-Channel instance, cleanup in `channelInactive`/`handlerRemoved` | Cancel timers and release buffers when the connection ends |

Example using `ObjectProvider` to instantiate prototype handlers:

~~~java
@Component
public final class SpringRequestHandlerFactory
        implements RequestHandlerFactory {

    private final ObjectProvider<RequestHandler> provider;

    public SpringRequestHandlerFactory(
            ObjectProvider<RequestHandler> provider) {
        this.provider = provider;
    }

    @Override
    public ChannelHandler create() {
        return provider.getObject();
    }
}
~~~

The `RequestHandler` bean can be declared prototype if it holds per-Channel state:

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class RequestHandler extends SimpleChannelInboundHandler<ByteBuf> {

    private final RequestService requestService;

    public RequestHandler(RequestService requestService) {
        this.requestService = requestService;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context,
            ByteBuf message) {
        // Decode fast, validate size, and dispatch valid requests
        // to the appropriate business layer.
    }
}
~~~

Do not store an inbound `ByteBuf` in a field and access it after `channelRead0` returns without retaining or copying the data per ownership rules. `SimpleChannelInboundHandler` automatically releases the message once the callback ends.

## 10. Netty Clients Also Need Lifecycle Managers

A Netty client has an `EventLoopGroup`, `Bootstrap`, active Channels, reconnect tasks, and potentially a connection pool. Never create a `NioEventLoopGroup` per outbound request. Normally a client manager owns one group shared across many Channels.

Client startup typically involves:

1. Creating `EventLoopGroup`.
2. Configuring `Bootstrap`, channel type, options, and pipeline.
3. Connecting to target endpoints or awaiting first connection demand.
4. Registering successful Channels in a registry/`ChannelGroup`.
5. Updating connection state and dependency readiness if required by the protocol.

Shutdown sequence:

1. Stop accepting new connection requests.
2. Cancel reconnect tasks and scheduled tasks.
3. Close active Channels.
4. Complete or fail pending requests.
5. Shut down `EventLoopGroup`.
6. Complete the `SmartLifecycle` callback.

Asynchronous connect pattern:

~~~java
public CompletableFuture<Channel> connect(
        Bootstrap bootstrap,
        SocketAddress address) {

    CompletableFuture<Channel> result = new CompletableFuture<>();

    bootstrap.connect(address).addListener(future -> {
        if (future.isSuccess()) {
            Channel channel = ((ChannelFuture) future).channel();
            connections.add(channel);
            result.complete(channel);
        } else {
            result.completeExceptionally(future.cause());
        }
    });

    return result;
}
~~~

In a real client manager, synchronize connect operations with shutdown state. If `stop` begins while a connect is in flight, a Channel that finishes connecting afterward must be closed or rejected from the registry. Never allow late connections to survive after the group starts shutting down.

### 10.1. Bounded Reconnection

Reconnection should use exponential backoff, jitter, attempt or time caps, and cancellation support. Schedule via `EventLoop.schedule` or a managed scheduler; never call `Thread.sleep` inside handlers.

A reconnect loop must verify:

- The application is still `RUNNING`.
- The endpoint has not been disabled by configuration.
- Another connection has not just succeeded.
- Backoff has not exceeded caps.
- Any older `ScheduledFuture` is canceled when a connection succeeds or the manager stops.

If using a dedicated scheduler, that scheduler is also a resource requiring shutdown. If scheduling on an `EventLoop`, cancel tasks before group shutdown.

## 11. Orderly Shutdown

Shutdown is the most commonly overlooked part. A realistic sequence typically follows these steps:

| Step | Action | Goal |
|---|---|---|
| 1 | Transition readiness to `REFUSING_TRAFFIC` | Load balancers stop sending new traffic |
| 2 | Stop accepting new business requests | Avoid creating new work during drain |
| 3 | Close server listener | Stop accepting new TCP connections |
| 4 | Drain in-flight requests within allowed deadline | Safely finish responses that can finish |
| 5 | Close remaining child Channels | Release still-open connections |
| 6 | Cancel timers, reconnects, and periodic tasks | Prevent new tasks from appearing during shutdown |
| 7 | Shut down auxiliary executors | Reclaim worker threads |
| 8 | `shutdownGracefully` on `EventLoopGroup` | Stop event loops after Channels are closed |
| 9 | Complete `SmartLifecycle` callback | Inform Spring the phase has stopped |

The lifecycle manager example earlier closes child Channels right after the listener. That is a fast-stop policy suitable for protocols without application-level draining or when shutdown budgets are tiny. For transactional systems, add a drain stage before closing child Channels.

### 11.1. Draining In-Flight Requests

Closing the listener does not automatically finish running requests. To drain, the application must track active request counts or per-Channel task state.

A simple design:

- When a valid request starts processing, increment an in-flight counter.
- When the response is written or the request finishes, decrement the counter.
- When shutdown begins, reject new requests.
- Wait for the counter to reach 0 or until the deadline expires.
- After the deadline, cancel remaining work according to protocol policy.
- Close Channels and shut down groups.

The counter must handle all error, timeout, and cancellation paths accurately; if one path fails to decrement, shutdown hangs indefinitely. Trackers can be per-Channel or server-wide depending on semantics.

Never use `Thread.sleep` to wait for draining. Use `CompletableFuture`, conditions/async signals, or deadline-bounded schedulers. Never await drain on an EventLoop. If business logic needs transaction rollback or idempotency upon interruption, define that behavior explicitly in the service layer.

### 11.2. Quiet Period and Timeout

`shutdownGracefully` accepts a quiet period and a timeout. The quiet period lets already-submitted tasks finish when no new tasks arrive. The timeout caps total wait time before Netty forces shutdown completion.

These two parameters do not replace application-level draining. If handlers continually schedule new tasks, the quiet period keeps resetting. Therefore, stop task-producing sources and cancel scheduled tasks before shutting down groups.

Shutdown budgets must be divided across:

- Stopping new traffic and draining.
- Closing Channels.
- Shutting down `EventLoopGroup`.
- Time other beans need to stop.
- Orchestrator grace period before forcing process exit.

For example, Kubernetes sends `SIGTERM` and waits `terminationGracePeriodSeconds`. The total time Spring needs to stop all phases must fit inside that budget, leaving margin for log flushing and process exit.

### 11.3. Avoiding Double Shutdown

Do not let both a lifecycle manager and a bean `destroyMethod` shut down the same `EventLoopGroup` under the assumption each owns it. Choose one closing site per group.

Netty's close/shutdown operations have some API-level idempotency, but relying on that to mask unclear ownership makes race conditions hard to diagnose. Document ownership in constructors, bean names, and operational docs.

## 12. Readiness, Liveness, and Server State

These three concepts answer three distinct questions:

- **Liveness:** Is the process alive and capable of continuing execution?
- **Readiness:** Can this instance accept new traffic?
- **Netty listener state:** Is the socket bound and listening?

A listener may bind successfully while the application is not ready because the database is unavailable. Conversely, an HTTP health endpoint may still respond even after a custom Netty listener crashed. Never use a single signal to represent every subsystem.

Guiding principles:

- Liveness should not fail just because a downstream dependency temporarily disconnects if restarting the process will not fix it.
- Readiness should reflect dependencies genuinely required to serve requests.
- A Netty health indicator must check the real state of the manager and listener, not merely bean presence.
- When shutdown begins, flip readiness to `REFUSING_TRAFFIC` before draining.
- Only transition to `ACCEPTING_TRAFFIC` once mandatory dependencies and the listener are both ready.

Spring Boot provides `ApplicationAvailability` and `AvailabilityChangeEvent` to manage readiness/liveness states. Emit events from the lifecycle manager or an application coordinator. Avoid letting multiple beans emit conflicting states without a single source of truth.

For custom TCP servers, load balancers or orchestrators need matching health probes. A probe checking only an HTTP management endpoint does not prove the TCP listener is working.

## 13. EventLoop and Spring Threads

An EventLoop usually serves multiple Channels. Handlers executing on an EventLoop must finish fast and never block.

Never perform these operations directly inside handlers:

- Calling JDBC or synchronous filesystem I/O.
- Calling blocking HTTP clients.
- Calling `Future.get`, `sync`, `await`, or `CompletableFuture.join` when the result depends on the same EventLoop.
- `Thread.sleep`.
- Waiting on semaphores or locks that may be held by other threads.
- Unbounded large payload serialization or CPU-intensive work.

If blocking work is required, offload to a bounded executor. The executor must bound both thread count and queue depth; an unbounded queue turns overload into memory growth and latency spikes.

Pattern example:

~~~java
public final class RequestHandler extends SimpleChannelInboundHandler<ByteBuf> {

    private final ExecutorService businessExecutor;

    public RequestHandler(ExecutorService businessExecutor) {
        this.businessExecutor = businessExecutor;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context,
            ByteBuf message) {

        byte[] requestBytes = new byte[message.readableBytes()];
        message.readBytes(requestBytes);

        businessExecutor.execute(() -> {
            byte[] responseBytes = processBlockingRequest(requestBytes);

            context.executor().execute(() -> {
                if (context.channel().isActive()) {
                    context.writeAndFlush(
                            Unpooled.wrappedBuffer(responseBytes));
                }
            });
        });
    }
}
~~~

This example copies the payload to a byte array before returning from `channelRead0` because `SimpleChannelInboundHandler` releases `ByteBuf` after the callback. If transferring a `ByteBuf` to another executor, retain it properly and release it on every exit branch. Copying also carries memory overhead; enforce frame size and concurrency limits.

The executor needs a task-rejection policy. When the queue is full, handlers should return an overload response, pause reading, or close the connection per protocol. Never silently spawn unbounded threads.

## 14. `ByteBuf` and Per-Connection Resources

`ByteBuf` lifecycles are independent of Spring bean lifecycles. A manager can shut down cleanly while still leaking memory if handlers hold buffers after Channels close.

Rules to uphold:

- `ByteBuf` is reference-counted; recipients must know whether they borrow or own it.
- `SimpleChannelInboundHandler` automatically releases messages after callbacks by default.
- `ChannelInboundHandlerAdapter` does not auto-release every message; handlers must forward or release per ownership.
- When transferring messages to another executor, retain before handing off and release after processing.
- On outbound writes, verify which APIs transfer buffer ownership to the pipeline.
- Clean up accumulated buffers in `channelInactive`, `handlerRemoved`, and `exceptionCaught`.
- Never store `ByteBuf` instances in caches or singleton Spring beans without an explicit retain/release contract.

Example passing a buffer across an executor:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext context,
        Object message) {

    ByteBuf retained = ((ByteBuf) message).retain();
    // Handler consumes initial ownership; background task holds the retained reference.
    ReferenceCountUtil.release(message);

    try {
        businessExecutor.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        retained.release();
        context.close();
    }
}
~~~

This snippet illustrates ownership transfer across tasks. In real pipelines, decide whether to forward the message to the next handler or consume it here; never both forward and release the same ownership slice. If the executor rejects the task, the buffer must still be released.

Enable `ResourceLeakDetector` at an appropriate level in tests or debugging environments. `PARANOID` carries high overhead; avoid enabling it casually in high-load production. Leak logs are evidence requiring investigation, not a substitute for cleanup.

## 15. TLS and Certificate Lifecycle

When a Netty server uses TLS, `SslContext` is normally built from certificates/keys or trust material. Determine who builds `SslContext`, where secrets are stored, how certificates rotate, and what policy applies to existing connections.

Options include:

- Build `SslContext` at startup and share it if immutable/thread-safe per API.
- When certificates rotate, build a new context and apply it to new connections.
- If swapping TLS handlers on active connections is required, design an explicit renegotiation/re-authentication protocol; never swap handlers mid-stream arbitrarily.
- Never log private keys, passwords, or secret contents.
- Never read certificate files synchronously on the EventLoop.
- Stop file watchers or scheduled reload tasks when the context closes.

With Netty, `SslContext` typically creates an `SslHandler` per Channel. TLS handlers carry per-connection state, so never share one `SslHandler` instance across multiple Channels.

Asynchronous TLS handshakes can fail after TCP connect succeeds. Client readiness depends on TLS/handshake completion and peer verification when mandatory; checking `Channel.isActive` alone is insufficient.

## 16. Transport Configuration and Resource Limits

Transport settings must match the runtime environment. Common `ChannelOption` values:

| Option | Meaning | Notes |
|---|---|---|
| `SO_BACKLOG` | Pending accept connection queue | Effective cap depends on OS settings |
| `TCP_NODELAY` | Disables Nagle to lower small-packet latency | Can increase packet count; measure per workload |
| `SO_KEEPALIVE` | Enables OS-level TCP keepalive | Dead-peer detection delay depends on OS |
| `CONNECT_TIMEOUT_MILLIS` | Limits connect duration | Tune to latency and topology |
| `SO_RCVBUF` / `SO_SNDBUF` | Socket buffer sizes | Tune based on measurements |
| `WRITE_BUFFER_WATER_MARK` | Outbound writability thresholds | Coordinate with application-level backpressure |

Do not confuse TCP keepalive with business heartbeats. OS keepalives can take a long time to detect dead peers; application-level heartbeats detect protocol health faster but require timeouts and false-positive handling.

Enforce resource limits across multiple layers:

- Maximum frame length.
- Maximum concurrent connections.
- Maximum in-flight requests per connection.
- Worker concurrency and queue depth.
- Maximum reconnect attempts.
- Timeouts for handshakes, requests, and idle connections.
- Outbound buffer limits and behavior when a Channel becomes non-writable.

Never treat adding EventLoop threads as a cure-all for performance issues. If handlers are blocking, adding EventLoops simply increases the number of stalled threads.

## 17. Backpressure and Writability State

`Channel.isWritable` reflects outbound buffer status relative to `WriteBufferWaterMark`. When a Channel becomes non-writable, applications should throttle or pause generating outbound data. Continuing unbounded writes causes memory to surge whenever a network peer reads slowly.

Listen to `channelWritabilityChanged` events to update producer state. For inbound traffic, combine `AUTO_READ` or demand-driven reads to cap receive rates.

During shutdown:

- Stop generating new responses beyond those completing inside the drain window.
- Do not keep enqueuing large payloads onto already non-writable Channels.
- Cancel data-producing tasks and timers.
- Close remaining Channels when the deadline expires.

Backpressure must propagate upstream to data producers. Checking `isWritable` just to log warnings is useless if upstream keeps emitting payloads.

## 18. Multiple Servers or Clients in the Same Application

When an application has multiple listeners, decide whether to share or split `EventLoopGroup` based on load and failure domains.

**Sharing groups** reduces thread and memory counts, yet an overloaded listener or blocking handler can impact other Channels in the same group.

**Splitting groups** increases isolation and enables independent tuning, at the cost of more threads and operational overhead.

A manageable architecture:

- One `NettyRuntime` bean owns one or more `EventLoopGroup` instances.
- Each listener manager owns its server `Channel` and child `ChannelGroup`.
- The runtime shuts down groups only after every listener/client confirms it has stopped.
- Each client manager owns its connection registry and reconnect policy.
- A coordinator orchestrates shutdown if component dependencies are complex.

When sharing groups, express dependencies via constructor injection so Spring knows which managers depend on the runtime. Never use static singletons creating groups, because static resources are hard to bind to `ApplicationContext` and leak across test contexts.

## 19. Integrating with Spring WebFlux and Spring MVC

Spring MVC typically runs on servlet containers like Tomcat or Jetty, while a custom Netty server opens its own socket. Both servers can run inside one process with separate ports, thread pools, health checks, and shutdown flows.

Spring WebFlux can run on Reactor Netty. Keep distinct:

- WebFlux HTTP server configured by Spring Boot.
- Custom Netty TCP/UDP server created by the application.
- Netty clients or Reactor Netty clients managed by frameworks.
- Application-owned `EventLoopGroup` instances.

Never assume WebFlux's HTTP server and a custom TCP server share the same `EventLoopGroup`. Never shut down Reactor global resources the application does not own. To customize WebFlux resources, use integration hooks supported by your running Spring Boot/Reactor Netty version.

Spring Boot's `server.shutdown=graceful` property applies to the Boot-managed embedded web server. It does not automatically drain a custom TCP `ServerBootstrap`. Custom servers still need their own lifecycle manager and shutdown policy.

## 20. Lifecycle Testing

A test suite should cover both handlers and Spring integration. `EmbeddedChannel` is great for verifying pipelines, but it does not verify real socket binding or Spring context shutdown.

| Test Layer | Tool | What to Prove |
|---|---|---|
| Handler | `EmbeddedChannel` | Decode/encode, exceptions, state, and buffer release |
| Spring configuration | `ApplicationContextRunner` or context tests | Properties bind cleanly and beans wire properly |
| Real bind | `NioServerSocketChannel` on port `0` | Listener binds successfully and real address is recorded |
| Real connection | Socket client or Netty `Bootstrap` | Accept, request handling, and close |
| Shutdown | Closing `ApplicationContext` | Listener and child Channels close; `EventLoopGroup` terminates |
| Startup failure | Intentionally occupy port beforehand | Context does not report startup success and groups are cleaned up |
| Readiness | `ApplicationAvailability`/health tests | State transitions properly across startup and shutdown |

### 20.1. Testing Bind and Port Release

Allow configuring port `0` in tests. After context refresh, read the address from the lifecycle manager or a test-only accessor. Connect to the real port, send a valid frame, and assert the response.

After closing the context, verify:

- The listener Channel is inactive.
- Child Channels have closed.
- The `EventLoopGroup` termination future completed.
- Another server can bind the exact same port again.
- No leftover Netty threads created by the test context remain.

Never use fixed sleeps to wait for the server. Await `Future`s, latches, or bounded-timeout conditions.

### 20.2. Testing Bind Failures

Pre-occupy a port using `ServerSocket` or another test server, then configure Netty to bind that port. Verify that context refresh fails and any previously created `EventLoopGroup` instances shut down cleanly.

This test catches a common bug: bind fails yet groups remain alive, preventing JVM exit or polluting subsequent tests.

### 20.3. Testing Asynchronous Shutdown

Close the context and wait for the lifecycle stop callback to complete. Do not check `isRunning == false` alone; verify the group shutdown `Future`s completed. If draining is implemented, add tests for both requests finishing before the deadline and forced closes after the deadline.

Tests must not depend on arbitrary thread scheduling order. Use latches or `CompletableFuture` with explicit timeouts.

## 21. Observability and Operations

A Netty server needs metrics and logs capable of answering: is the server bound, how many connections are open, are EventLoops stalled, are outbound queues growing, are active requests hanging, and does shutdown finish within budget?

Useful metrics:

- Listener status and bind timestamp.
- Active child Channel count.
- Accepted, closed, timed-out, and rejected connections.
- In-flight request counts and processing durations.
- Connect/reconnect attempts and failure rates.
- Non-writable Channel counts and duration spent non-writable.
- Business executor queue depth and rejected task counts.
- Per-phase shutdown duration.
- TLS handshake errors and protocol errors.
- `ByteBuf` leaks detected in test environments.

Never attach unbounded-cardinality labels like connection IDs or remote ports to metrics. Use bounded labels such as listener name, protocol, outcome, and error category.

Lifecycle logs should record milestones:

- Starting `EventLoopGroup` creation.
- Starting bind and target address.
- Successful bind with actual address.
- Starting traffic refusal.
- Closing listener.
- Starting drain with active request count.
- Closing child Channels.
- `EventLoopGroup` terminated.
- Total shutdown duration and any errors.

Never log payloads, tokens, private keys, or personal data in these logs.

## 22. Common Design Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| JVM does not exit after context closes | `EventLoopGroup` or executor not shut down | Identify owner, close Channels first, then shut down groups |
| Port remains occupied | Listener Channel not closed or shutdown not awaited | Track close `ChannelFuture` and test re-binding |
| Requests hang on shutdown | Waiting on Futures on EventLoop or unbounded drain | Await on lifecycle thread, enforce deadlines, never block EventLoop |
| High CPU after disconnect | Reconnect loop lacks backoff/jitter | Use bounded backoff and cancel tasks on stop |
| Handler sees state from another connection | Mutable handler shared across Channels | Use per-Channel handler instances or stateless `@Sharable` |
| Memory climbs with slow peers | Outbound writes lack backpressure | Monitor `isWritable` and bound queues |
| `ByteBuf` leaks | Wrong retain/release or keeping buffers past callbacks | Define ownership on every branch and test for leaks |
| App reports healthy while TCP listener is dead | Health checks only HTTP or bean presence | Health indicator checks real listener state |
| Tests pass alone but suite hangs | Test contexts fail to close groups or tasks | Close contexts, await termination, and use port `0` |
| Shutdown exceeds orchestrator budget | Quiet period, drain, and phase timeouts misaligned | Budget phases explicitly and measure real shutdown |

## 23. Pre-Deployment Checklist

**Resource Ownership**

- Each `EventLoopGroup` has exactly one owner.
- Listener Channels and child Channels are managed separately.
- Client Channels and reconnect tasks have a registry.
- Auxiliary executors have bounds and lifecycles.
- Global resources not owned by the application are never shut down.

**Startup**

- Bind configuration is validated.
- Bind failure fails startup if the listener is mandatory.
- `EventLoopGroup` instances clean up if startup fails mid-way.
- Readiness transitions to traffic-accepting only when required dependencies are ready.
- Handlers never block EventLoops.

**Shutdown**

- Readiness transitions to `REFUSING_TRAFFIC`.
- New connection accepts stop.
- Drain policy and deadline exist.
- Scheduled/reconnect tasks are canceled.
- Child Channels close before `EventLoopGroup`.
- `stop` callback completes only after shutdown finishes.
- Stop duration fits within Spring and orchestrator budgets.

**Pipeline and Data**

- Stateful handlers are never shared across Channels.
- `@Sharable` handlers are genuinely stateless and thread-safe.
- Every `ByteBuf` has explicit ownership.
- Frame sizes and request concurrency are bounded.
- Backpressure propagates back to data producers.

**Testing and Observability**

- `EmbeddedChannel` tests cover pipelines.
- Real bind/connect tests exist.
- Port-conflict and cleanup tests exist.
- Context-close and termination tests exist.
- Metrics cover connections, in-flight work, writability, and shutdown.
- Logs contain no secrets or sensitive payloads.

## 24. Hands-on Exercises

1. Build a Spring Boot application with a Netty TCP server binding to a configured port. Use port `0` in tests and verify the actual assigned port.
2. Move the server into `SmartLifecycle`. When closing `ApplicationContext`, prove the listener, child Channels, and `EventLoopGroup` all terminate.
3. Deliberately occupy the port before context startup. Verify startup fails and no leftover Netty threads remain.
4. Add a handler holding per-connection state. Open two concurrent clients and prove state never leaks between the two Channels.
5. Add a business-processing executor with a bounded queue. When full, specify protocol responses or connection-close behavior.
6. Add readiness state. When shutdown begins, verify the app stops accepting new traffic before closing active connections.
7. Add a drain counter with a deadline. Test both requests finishing on time and requests canceled after the deadline.
8. Add TLS with `SslContext` and `SslHandler`. Test successful handshakes, invalid certificates, and shutdown occurring mid-handshake.
9. Add metrics for connection counts, in-flight requests, and shutdown time. Generate load to observe metric changes.
10. Write a test proving the server can re-bind the exact same port after the old context closes.

## 25. Evaluation Criteria

An implementation meets standards when:

- Spring starts and stops Netty through a lifecycle manager with clear ownership.
- Bind failures surface during startup and already-created resources clean up cleanly.
- The listener stops accepting new connections before child Channels and `EventLoopGroup` close.
- No blocking operations run on EventLoops.
- Handlers and `ByteBuf` follow thread-safety and reference-counting rules.
- Shutdown has a deadline, logs milestones, and fits within process budgets.
- Readiness reflects actual serving ability.
- Tests prove real bind, bind failure, context close, and resource release.

A well-integrated Netty server does not just run after Spring Boot boots. It also shuts down cleanly, releases every application-owned resource, and emits enough signals for operators to know its exact state.

## 26. References

- Spring Framework — Bean lifecycle and callbacks: https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html
- Spring Framework — `Lifecycle` and `SmartLifecycle`: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html
- Spring Boot — Graceful shutdown: https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html
- Spring Boot — Application availability: https://docs.spring.io/spring-boot/reference/features/spring-application.html
- Netty — `EventLoopGroup` API: https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html
- Netty — `Channel` API: https://netty.io/4.1/api/io/netty/channel/Channel.html
- Netty — `ChannelGroup` API: https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html
- Netty — Reference counted objects: https://netty.io/wiki/reference-counted-objects.html
