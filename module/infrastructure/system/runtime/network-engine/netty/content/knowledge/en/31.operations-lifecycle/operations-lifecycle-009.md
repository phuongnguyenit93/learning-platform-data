# Readiness, Liveness, and Traffic-Drain Ordering

A Netty service may already have an open TCP port yet still not be ready to process requests. It may also temporarily stop accepting additional traffic during a new deployment while the process remains healthy and must keep serving active connections. Therefore, service operations must distinguish readiness to accept work, process liveness, and draining from the system.

Within the scope of RUNTIME_NETWORK_ENGINE_NETTY, this lesson applies to asynchronous clients/servers using EventLoops, Channels, pipeline handlers, and codecs over TCP/UDP. Readiness conditions must account for transport configuration, TLS contexts, and constructed pipelines; draining must coordinate with backpressure and long-lived connections. Handlers must still respect ByteBuf ownership and reference counting when requests complete or channels close. Lifecycle decisions must never stall the EventLoop.

This lesson covers designing readiness, liveness, and startup probes; coordinating with load balancers or Kubernetes; and ordering traffic transitions when starting, deploying, or stopping a Netty server. The goal is to avoid sending requests to unready instances, avoid restarting instances merely due to a transient dependency failure, and minimize errors during drain.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish readiness, liveness, and startup by the action the orchestrator takes.
- Define practical conditions for a Netty server to be considered ready.
- Design cheap, stable health endpoints that do not block the EventLoop.
- Explain why an instance must be removed from endpoint routing before closing its listener.
- Organize graceful shutdown so running requests have time to complete.
- Test state transitions and observe the drain process.

## 1. Three States Serving Three Different Decisions

Readiness, liveness, and startup are commonly exposed via health probes. They may all return HTTP status codes, yet their meanings and failure consequences differ.

| Probe | Question Answered | On Failure |
|---|---|---|
| Readiness | Can the instance accept new requests right now? | Orchestrator stops routing new traffic to the instance; process keeps running |
| Liveness | Can the process still make progress and self-recover? | Orchestrator may restart the container or process |
| Startup | Has initial startup completed? | Liveness and readiness are not evaluated yet; if startup fails past threshold, instance is restarted |

Think of the three probes as three operational decisions:

- **Startup** protects initialization time. An application loading configuration, building pipelines, loading TLS certificates, or warming caches may need extra time before serving requests.
- **Readiness** controls traffic distribution. An unready or draining instance must leave the pool of endpoints receiving new traffic.
- **Liveness** detects hung processes or inability to serve due to unrecoverable internal errors.

A misconfigured probe can have wide impact. If readiness always returns success, load balancers may route requests to a server that has not bound its port or loaded config. If liveness directly queries a shared database, a database outage can trigger simultaneous restarts of every replica even though the processes and EventLoops are still healthy.

Do not merge all three semantics into a single endpoint merely for implementation convenience.

## 2. Defining Readiness for a Netty Service

With Netty, a successful `bind()` call only proves the listening socket was created. It does not prove the application can process a business request properly.

An instance should usually transition to ready only once essential conditions are met:

1. Required configuration has been read and validated.
2. Foundational resources are initialized, including EventLoopGroups, decoders, encoders, and handlers.
3. The listener has successfully bound to the expected address and port.
4. Local components needed for request handling are ready, such as routing tables, registries, or mandatory caches.
5. Mandatory dependencies per service policy are usable, or the application has an acceptable degradation fallback.
6. The instance has not entered draining state and has not crossed overload thresholds preventing additional work.

Not every dependency must be probed synchronously on every health check. A health endpoint calling databases, brokers, and external services every few seconds can add load right when the system is already degraded. Instead, maintain dependency state from background checks, health signals, or circuit breakers, and let readiness read that updated state.

Decide clearly which dependencies are truly mandatory. For example, if the service can still handle read requests while the email system is down, an email outage need not fail overall instance readiness. If every request requires a disconnected datastore, readiness may flip to false to stop taking more work. Either way, liveness should still reflect the internal health of the process, not the state of every external service.

### State Should Be Represented Explicitly

A simple state model can include:

- **STARTING**: initializing, not yet receiving traffic.
- **READY**: meets conditions to accept new requests.
- **NOT_READY**: temporarily not accepting additional new requests.
- **DRAINING**: withdrawing from the system and waiting for current requests to finish.
- **STOPPED**: serving resources closed.

State transitions must be ordered and observable:

~~~text
STARTING -> READY -> NOT_READY -> READY
                    |
                    v
                 DRAINING -> STOPPED
~~~

NOT_READY can be temporary, such as while a mandatory cache rebuilds. DRAINING is normally a one-way transition within a single instance-stop lifecycle. Do not automatically move an instance from DRAINING back to READY, as listeners and resources may already have begun closing.

In Java, an atomic reference can publish state to health handlers and business handlers:

~~~java
enum ServiceState {
    STARTING,
    READY,
    NOT_READY,
    DRAINING,
    STOPPED
}

private final AtomicReference<ServiceState> state =
        new AtomicReference<>(ServiceState.STARTING);

boolean isReady() {
    return state.get() == ServiceState.READY;
}
~~~

In real systems, readiness may be computed from multiple signals. Update them at explicit lifecycle transition points rather than having every health request run a chain of I/O operations.

## 3. Designing Health Endpoints Without Blocking the EventLoop

Netty processes I/O using EventLoops. A handler running on an EventLoop must not wait on a database, make synchronous HTTP calls, read large files, or perform long computations. Health endpoints must follow the same rule.

A suitable health handler usually just reads in-memory state and writes the response:

~~~java
final class ReadinessHandler extends SimpleChannelInboundHandler<FullHttpRequest> {
    private final Supplier<Boolean> ready;

    ReadinessHandler(Supplier<Boolean> ready) {
        this.ready = ready;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpRequest request) {

        boolean available = ready.get();
        HttpResponseStatus status = available
                ? HttpResponseStatus.OK
                : HttpResponseStatus.SERVICE_UNAVAILABLE;

        FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                status,
                Unpooled.EMPTY_BUFFER);

        response.headers().set(
                HttpHeaderNames.CONTENT_LENGTH, 0);
        ctx.writeAndFlush(response);
    }
}
~~~

This illustrates returning a result based on local state. In applications with multiple routes, check method and path, manage keep-alive, bound request size, and follow the server's response-writing policy.

Design guidelines:

- Readiness and liveness should have separate handling paths so each endpoint expresses its exact meaning.
- Probes should respond quickly without deep queries across all downstream dependencies.
- Do not run health handlers on a task queue that can be saturated by long business jobs.
- If using a separate management port, still maintain a signal showing business EventLoops are making progress. A responsive admin port does not prove the business server is not hung.
- Overload states need clear thresholds and hysteresis. If readiness flaps on brief load spikes, endpoint routing may continuously add and remove the instance, destabilizing the system.

One way to detect stuck EventLoops is scheduling heartbeat tasks on each EventLoop group and recording when tasks actually execute. Liveness can factor in heartbeat delay alongside other internal signals. Set thresholds wide enough to avoid restarts triggered by a GC pause or brief traffic burst.

Health probes should return fast, stable statuses. Deep diagnostics such as per-dependency checks, connection counts, EventLoop latency, and queue depths belong in metrics or protected diagnostic endpoints.

## 4. Coordinating Readiness with Load Balancers and Kubernetes

When readiness flips from success to failure, orchestrators generally need time to update endpoint lists and propagate changes to routing layers. Therefore, changing an in-process flag does not mean every load balancer stops sending traffic instantaneously.

In Kubernetes, failing readiness marks the Pod no longer a ready endpoint for the Service. This stops new connections from being routed through the Service once endpoint updates propagate. It does not automatically close previously established TCP connections. Keep-alive, WebSocket, or HTTP/2 connections can persist if the application and proxy layers allow them.

Startup probes are helpful when initialization takes a long time or varies by environment. When a startup probe is configured, Kubernetes delays liveness and readiness checks until the startup probe succeeds. Set startup thresholds based on initialization times observed in realistic deployment conditions.

Illustrative configuration example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8081
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8081
  periodSeconds: 3
  timeoutSeconds: 1
  failureThreshold: 2

livenessProbe:
  httpGet:
    path: /health/live
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

These numbers are starting points only. Tune them to startup times, endpoint propagation times, load, timeouts, and recovery targets. Overly sensitive probes cause flapping; overly slow probes delay fault detection.

During deployment, account for deregistration times of load balancers, service meshes, or ingress controllers. If a sidecar proxy is present, termination order between proxy and application must also be coordinated. A fixed wait in `preStop` can assist propagation, but does not replace measuring and configuring proper drain times.

## 5. Traffic-Transition Order When Stopping an Instance

This is the most critical part of graceful shutdown. The goal is to stop accepting new work, allow current work to complete within a time limit, and only then close Netty resources.

Reference sequence:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant S as Netty service
    participant LB as Load balancer
    participant C as Existing clients

    O->>S: Send stop signal
    S->>S: Set readiness to false
    S-->>LB: Health probe reports NOT_READY
    LB->>LB: Update endpoints and stop routing new connections
    S->>S: Wait propagation window
    S->>S: Close ServerChannel
    C->>S: Finish requests on existing connections
    S->>S: Wait in-flight until drain deadline
    S->>S: Close remaining child Channels
    S->>S: Shutdown EventLoopGroup
    S-->>O: Shutdown complete
~~~

### Step 1: Switch Readiness to False

Immediately upon receiving the stop signal, transition state to DRAINING or set the readiness flag to false. The health endpoint must reflect this change even while the business listener remains open.

This signals the orchestrator to begin removing the instance from endpoint routing. It is the opening signal for drain, not the socket-closing step.

### Step 2: Wait for Routing Changes to Propagate

Wait long enough for Service, ingress, load balancer, or service mesh to update endpoints. The duration must reflect infrastructure mechanics and be configured per environment.

During this window, the listener may still receive connections from components that have not yet updated. The application should check the draining flag at the admission layer to limit accepting further business work on existing connections.

### Step 3: Stop Accepting New Connections

Once the endpoint is removed from routing, close the listening ServerChannel:

~~~java
ChannelFuture closeListener = serverChannel.close();
~~~

Closing the server listener stops accepting new TCP connections on that socket. Previously accepted child channels are separate channels; they do not disappear automatically just because the listener closed. This is a prerequisite for draining existing connections cleanly.

### Step 4: Stop Accepting New Requests on Still-Open Connections

Closing the listener is not enough for protocols with persistent connections. A client may send the next request over a keep-alive connection, or open another stream on HTTP/2 or WebSocket.

The application layer should check draining state before accepting new work. Depending on the protocol, the application can:

- Return a retryable error for new requests and close the connection per policy.
- Send HTTP/2 GOAWAY to tell the client not to open new streams on that connection.
- Send a WebSocket close handshake message.
- Emit a protocol-specific drain signal for long-lived custom TCP connections.
- Let already-accepted requests keep running until completion or expiration.

Do not return a fake success response for unexecuted work. For operations with side effects, retries require idempotency keys or deduplication mechanisms.

### Step 5: Wait for In-Flight Requests to Complete

Track in-flight requests, active streams, or business tasks bound to the instance. Wait until the counter reaches 0 or the drain deadline expires.

Set a clear time bound. A WebSocket connection can stay open for hours; waiting for every connection to close naturally can prevent deployments from ever finishing. On expiration, close remaining connections and let clients reconnect to another instance.

### Step 6: Close Child Channels and Netty Resources

After the drain window, close active child channels, and only then shut down EventLoopGroups:

~~~java
childChannels.close().awaitUninterruptibly();

Future<?> bossShutdown = bossGroup.shutdownGracefully();
Future<?> workerShutdown = workerGroup.shutdownGracefully();
~~~

Blocking waits for completion must run on a lifecycle/control thread, never inside an EventLoop that needs to perform the channel-closing tasks. Never call sync() or await a Future on the very EventLoop responsible for completing that Future.

If shutdown exceeds the orchestrator's deadline, include a final force-close step. The application's maximum drain time must be shorter than the Pod/container grace period granted by the infrastructure, leaving room to close resources and flush final logs.

## 6. Example of Organizing Lifecycle in Netty

The snippet below illustrates the components requiring coordination. This is an implementation skeleton; counting in-flight requests, health routes, and deregistration waits must be wired to the application's actual protocol and infrastructure.

~~~java
final class NettyLifecycle {
    private final AtomicReference<ServiceState> state =
            new AtomicReference<>(ServiceState.STARTING);

    private final EventLoopGroup bossGroup;
    private final EventLoopGroup workerGroup;
    private final ChannelGroup childChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private volatile Channel serverChannel;

    NettyLifecycle(
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup) {
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
    }

    boolean isReady() {
        return state.get() == ServiceState.READY;
    }

    void markReadyAfterStartup(Channel listener, boolean dependenciesReady) {
        this.serverChannel = listener;

        if (listener.isActive() && dependenciesReady) {
            state.compareAndSet(
                    ServiceState.STARTING,
                    ServiceState.READY);
        }
    }

    void registerChild(Channel channel) {
        childChannels.add(channel);
    }

    void beginDraining() {
        state.compareAndSet(ServiceState.READY, ServiceState.DRAINING);
        state.compareAndSet(ServiceState.NOT_READY, ServiceState.DRAINING);
    }

    void stopAcceptingConnections() {
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close();
        }
    }

    void closeRemainingConnections() {
        childChannels.close();
    }

    void shutdownEventLoops() {
        state.set(ServiceState.STOPPED);
        bossGroup.shutdownGracefully();
        workerGroup.shutdownGracefully();
    }
}
~~~

In ChannelInitializer, register each child channel once created:

~~~java
@Override
protected void initChannel(SocketChannel channel) {
    lifecycle.registerChild(channel);

    channel.pipeline()
            .addLast(new HttpServerCodec())
            .addLast(new HttpObjectAggregator(16 * 1024))
            .addLast(applicationHandler);
}
~~~

During startup, call markReadyAfterStartup only after listener binding succeeds and necessary warm-up steps finish. In asynchronous applications, ChannelFutures and CompletionStages can be combined to determine this moment without blocking the EventLoop.

When stopping, a dedicated lifecycle executor or shutdown coordinator runs the following sequence:

~~~text
beginDraining();

awaitEndpointRemovalPropagation();

stopAcceptingConnections();

awaitInflightRequestsUntil(drainDeadline);

closeRemainingConnections();

awaitChannelClosureUntil(shutdownDeadline);

shutdownEventLoops();

awaitEventLoopTerminationUntil(shutdownDeadline);
~~~

The await... functions are integration points with the application's coordinator and in-flight tracker. They must enforce deadlines, handle interruption, and run off the EventLoop. Never use Thread.sleep, blocking Future waits, or synchronous I/O inside a Netty handler.

Make stopping idempotent. Multiple sources can trigger shutdown, such as OS signals, admin commands, or fatal errors. Only one state transition may initiate the drain workflow; subsequent calls should observe the same in-progress shutdown outcome.

## 7. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Readiness always returns success right after process start | Traffic hits an instance before binding or warm-up finishes | Report ready only when serving conditions are satisfied |
| Liveness checks every dependency directly | Dependency outage triggers fleet-wide restarts | Keep liveness focused on process and internal progress |
| Closing listener immediately upon SIGTERM | Stale routing may keep sending connections to the instance | Drop readiness, wait for deregistration, then close listener |
| Shutting down EventLoops before draining | Running requests and callbacks are interrupted | Finish drain and close channels before shutting down EventLoops |
| Waiting forever for all connections to close on their own | Deployments or scale-in hang | Enforce deadlines and policies for closing long-lived connections |
| Health handler blocks on DB or synchronous HTTP | EventLoop stalls, probes time out, compounding failures | Read state updated asynchronously |
| Closing only ServerChannel | Child channels remain open holding resources | Track child channels with ChannelGroup or equivalent registry |
| Readiness flaps with instantaneous load | Endpoint routing churns continuously | Use thresholds, hysteresis, and stabilization windows before switching state |

A notable pitfall is equating "not accepting new requests" with "no requests still running." Those two conditions are distinct. Readiness controls routing; the in-flight counter and drain state control when resources can be safely closed.

## 8. Testing Lifecycle and Traffic Transition Order

Do not test only that health endpoints return the right status codes. Test the impact of each state transition on connections and requests.

An integration scenario can proceed as follows:

1. Start the Netty server and confirm the startup probe succeeds.
2. Confirm readiness flips to success after listener bind and warm-up complete.
3. Open a keep-alive connection, send a slow-processing request, and hold it incomplete.
4. Trigger draining; confirm readiness fails immediately.
5. Confirm the load balancer or test router stops selecting the instance for new connections after the update window.
6. Confirm the listener stops accepting new connections after the deregistration step.
7. Confirm the already-accepted request completes within the drain window.
8. Confirm remaining connections close when the deadline expires.
9. Confirm child channels and EventLoopGroups terminate with no leaked threads or sockets.

Also include failure scenarios:

- Listener bind fails: the instance never becomes ready.
- Warm-up fails: readiness stays false; liveness does not automatically fail if the process remains healthy.
- An optional dependency fails: readiness still reflects serving capability per policy.
- EventLoop is blocked: heartbeat delays and the system detects loss of progress.
- Shutdown called multiple times: only one drain procedure actually runs.
- Drain hits deadline: server closes remaining connections and explicitly reports forced-terminated requests or channels.

For pure handler logic, EmbeddedChannel can verify how handlers respond when state switches from ready to draining. For socket binding, listener closing, and concurrent connections, integration tests using real channels or a deployment-like test environment are needed.

## 9. Observing Drain in Production

Metrics and logs should answer three questions: has the instance left routing, how much work is still running, and did resource closure finish on time.

Monitor at a minimum:

- Current lifecycle state and transition timestamps.
- Readiness probe success/failure and elapsed time from false until endpoint removal.
- Open child channel count, broken down by protocol if needed.
- In-flight requests, streams, or tasks count.
- Actual drain duration and count of drains exceeding the deadline.
- New requests rejected during draining.
- Channels force-closed and close reasons.
- Shutdown duration of each EventLoopGroup.

State transition logs should include instance ID, stop reason, deadline, and remaining work counts. Avoid logging sensitive data or request contents in health logs. On alerts, distinguish readiness failures, liveness failures, and shutdown drain timeouts because they require different responses.

## 10. Pre-Deployment Checklist

- [ ] Startup succeeds only after initialization and listener binding complete.
- [ ] Readiness reflects capacity to accept additional workload per chosen policy.
- [ ] Liveness detects process or EventLoop loss of progress.
- [ ] Health endpoints perform no synchronous I/O or deep dependency queries on the EventLoop.
- [ ] Readiness transitions to false before the listener closes.
- [ ] Time is allowed for load balancers, ingress, or service mesh to update endpoints.
- [ ] Application stops accepting new requests even over existing connections.
- [ ] In-flight requests have a drain deadline and expiration handling policy.
- [ ] Child channels are tracked and closed before EventLoopGroups terminate.
- [ ] Shutdown runs off-EventLoop, is idempotent, and enforces a deadline.
- [ ] Drain duration fits within the environment's termination grace period.
- [ ] Metrics and logs suffice to confirm whether the instance exited routing and stopped completely.

Readiness, liveness, and shutdown are parts of a single serving lifecycle. Readiness controls when an instance takes on more work; liveness protects the process from unrecoverable stalls; drain ensures the instance leaves the system in order. When these three parts work together properly, a Netty service can start, deploy, and stop while greatly reducing connection errors and abandoned requests.
