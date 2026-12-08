# Performing Graceful Shutdown While Handling Requests

A Netty server can receive a stop signal while still processing active requests. Immediately closing all `Channel`s and `EventLoopGroup`s can lose in-flight responses, abandon asynchronous tasks, and leave clients seeing timeouts or connection resets. Graceful shutdown resolves this by stopping new work intake, giving already-accepted work a bounded window to finish, and only then closing Netty connections and resources.

This lesson focuses on the lifecycle of a Netty TCP server. The principles also apply to clients and other transports, though each protocol defines its own stream-stopping rules. Examples use Netty 4.x APIs and Java; `Request`, `Response`, `RequestService`, and `Readiness` are illustrative application-domain types.

After this lesson, you can:

- Distinguish stopping connection acceptance, stopping request intake, and closing resources.
- Track in-flight requests and define when a request is truly complete.
- Design a request admission gate that transitions to draining without race conditions.
- Coordinate `Channel`, `ChannelGroup`, and `EventLoopGroup` under a finite deadline.
- Handle requests on keep-alive connections, asynchronous tasks, and long-lived connections.
- Test draining using unit tests, `EmbeddedChannel`, and TCP integration tests.

## 1. The Problem to Solve

Suppose a server is processing three requests:

| Request | State When Stop Signal Arrives | Guarantee Needed |
|---|---|---|
| A | Querying database | Wait for result within time bound, then write response |
| B | Processing done, writing response | Wait for write operation to succeed or fail |
| C | Client sent it after shutdown started | Do not admit for new processing; return appropriate error or close connection |

Closing the server socket only stops new TCP connections from being accepted. Existing accepted child connections remain open and can continue sending data. With HTTP keep-alive, an existing connection can even send new requests after the listener closed. Therefore, graceful shutdown must guard both gates: the connection-acceptance gate and the application-layer work-admission gate.

A shutdown procedure must clearly answer four questions:

1. From what exact point does the server stop admitting new requests?
2. Which requests count as admitted and must be drained?
3. When is a request considered done: when business logic finishes, when the response is written, or when the client acknowledges receipt?
4. When the wait budget expires, does the server cancel tasks, close connections, or accept dropping responses?

Without defining these points upfront, calling a shutdown "graceful" does not guarantee safe termination behavior.

## 2. Three Different Ways to Stop

**Immediate shutdown** closes connections and executors right away. This fits a corrupted process or emergency stop, but offers no guarantee that in-flight requests complete.

**Graceful shutdown** stops accepting new work, waits a bounded time for admitted work to finish, and then closes remaining resources. Once the deadline expires, remaining work is handled according to a defined forced policy.

**Process termination** is the operating system or orchestrator terminating the process. This is the final outer boundary, not Netty's draining mechanism. The application must finish cleanup before the orchestrator sends a forced kill signal.

| Stop Mode | In-Flight Requests | New Connections | Wait Time |
|---|---|---|---|
| Immediate | May be interrupted | Rejected once listener closes | None or very brief |
| Graceful | Waited on within bounds | Rejected at listener and app layer | Bounded by deadline |
| Process killed | No guarantees left | Cannot be accepted | Decided by OS/orchestrator |

Graceful does not mean waiting forever. A hung request, a very slow-reading client, or an unresponsive downstream service could hold the server in shutdown indefinitely without a deadline.

## 3. Netty Resources to Coordinate

A TCP server typically involves the following components:

| Component | Role | Shutdown Action |
|---|---|---|
| `ServerChannel` | Socket listening for new connections | Close to stop accepting |
| Child `Channel` | Individual client connection | Let in-flight requests finish, then close |
| `ChannelPipeline` | Decoders, handlers, encoders, TLS handlers | Keep serving final responses; do not strip handlers prematurely |
| Boss `EventLoopGroup` | Accepts and registers connections | Stop after listener has closed |
| Worker `EventLoopGroup` | I/O and callbacks for child channels | Stop after work and writes have finished |
| Non-Netty executors/tasks | DB queries, RPCs, CPU tasks | Drain or cancel under their own deadlines |
| In-flight request counter | Reflects remaining admitted work | Drops to 0 only when every lease is released |

`EventLoopGroup.shutdownGracefully(...)` manages Netty's executor lifecycle. It does not replace business policies for tracking active requests, nor does it define how to answer requests arriving on existing connections. Close the listener, manage child channels, and drain application work before terminating event loops.

## 4. Defining the Boundary of an In-Flight Request

A request may pass through several stages:

```text
Inbound ByteBuf
   |
   v
Decode -> authenticate -> business logic -> call downstream service
                                      |
                                      v
                               build response
                                      |
                                      v
                           writeAndFlush(response)
                                      |
                                      v
                             ChannelFuture completes
```

If the counter decrements right after business logic finishes but before `writeAndFlush`, the server might see zero in-flight requests and close the channel before the response is sent. For a typical request/response server, a sensible completion point is when:

- Business work has succeeded or failed with a definite outcome.
- The final response has been handed to the pipeline and the write operation has completed (success or failure).
- Resources tied to the request, such as retained `ByteBuf`s or permits, have been released.

A completed `ChannelFuture` means Netty's local write completed. It does not prove the client read or processed the response. TCP provides no application-layer acknowledgement with that meaning. If business logic requires end-to-end delivery confirmation, the protocol itself must include an ACK or confirmation mechanism.

A request might trigger background work that continues running after the response is sent. In that case, define two separate counters: open request/responses and background tasks still affecting consistency. Never overload a single counter with ambiguous semantics.

## 5. Graceful Shutdown Sequence

A practical sequence for a TCP server includes these steps:

1. Receive stop signal and transition lifecycle state to `DRAINING` exactly once.
2. Mark the instance unready for traffic in readiness checks or service discovery.
3. Close the application-level request admission gate. Requests already granted admission before the transition continue running.
4. Close `ServerChannel` to stop accepting new TCP connections.
5. Wait for the in-flight counter to reach 0 within the configured drain period.
6. Once draining completes, close remaining open child channels, including idle keep-alive connections.
7. When the deadline expires, cancel cancellable work, close remaining child channels, and record forced-stopped request counts.
8. Call `shutdownGracefully` on worker and boss groups, then wait for their futures to complete on a lifecycle management thread.
9. Shut down application executors, pools, and downstream clients in dependency order.

Crucially, step 3 and incrementing the counter must be synchronized. Using a separate `AtomicBoolean` check for `draining` followed by incrementing an `AtomicInteger` introduces a race: a handler reads `false`, the shutdown thread flips to `true` and sees count `0`, and then the handler increments the count. The server begins shutting down despite just admitting a request.

## 6. Synchronized Request Admission Gate

A small `DrainGate` can use a single lock to check state and increment the counter atomically. When draining begins, the same lock closes the gate. As a result, every request falls into exactly one of two outcomes: granted a lease before the gate closed, or rejected after the gate closed.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainGate {
    private final Object lock = new Object();
    private final CompletableFuture<Void> drained = new CompletableFuture<>();
    private boolean accepting = true;
    private int inFlight;

    public Lease tryAcquire() {
        synchronized (lock) {
            if (!accepting) {
                return null;
            }
            inFlight++;
            return new Lease(this);
        }
    }

    public CompletableFuture<Void> beginDrain() {
        boolean completeNow;
        synchronized (lock) {
            accepting = false;
            completeNow = inFlight == 0;
        }
        if (completeNow) {
            drained.complete(null);
        }
        return drained;
    }

    private void releaseOne() {
        boolean completeNow;
        synchronized (lock) {
            if (inFlight <= 0) {
                throw new IllegalStateException("inFlight underflow");
            }
            inFlight--;
            completeNow = !accepting && inFlight == 0;
        }
        if (completeNow) {
            drained.complete(null);
        }
    }

    public int inFlightCount() {
        synchronized (lock) {
            return inFlight;
        }
    }

    public static final class Lease implements AutoCloseable {
        private final DrainGate owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(DrainGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.releaseOne();
            }
        }
    }
}
```

`Lease` ensures each request releases at most once. Multiple callback branches might attempt to finish the request; `AtomicBoolean` guarantees only one branch decrements the counter. `beginDrain()` can be called multiple times and always returns the same future. Once the gate is closed, `tryAcquire()` issues no new leases.

The lock protects only a few in-memory operations. Never perform I/O, wait on futures, run database queries, or invoke user callbacks inside `synchronized`. Completing `CompletableFuture` also happens outside the lock so callbacks do not run inside the critical section.

Under high contention, the synchronization mechanism can be replaced with a lock-free state machine or specialized primitive. The mandatory invariant remains that checking state and recording in-flight must share a clear linearization point.

## 7. Using Leases in Handlers

The handler must acquire a lease before starting business work. If no lease is acquired, the handler returns a protocol-appropriate rejection without calling the service.

The example below uses `SimpleChannelInboundHandler`, a `RequestService` returning `CompletionStage<Response>`, and treats a request as complete once its write future finishes:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class RequestHandler extends SimpleChannelInboundHandler<Request> {
    private final DrainGate gate;
    private final RequestService service;

    public RequestHandler(DrainGate gate, RequestService service) {
        this.gate = gate;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Request request) {
        DrainGate.Lease lease = gate.tryAcquire();
        if (lease == null) {
            ctx.writeAndFlush(Responses.unavailable())
               .addListener(future -> ctx.close());
            return;
        }

        final CompletionStage<Response> work;
        try {
            work = service.handle(request);
        } catch (RuntimeException cause) {
            writeAndRelease(ctx, Responses.internalError(), lease);
            return;
        }

        if (work == null) {
            writeAndRelease(ctx, Responses.internalError(), lease);
            return;
        }

        try {
            work.whenComplete((response, error) -> {
                Runnable finishOnEventLoop = () -> {
                    Response reply = error == null && response != null
                        ? response
                        : Responses.internalError();
                    writeAndRelease(ctx, reply, lease);
                };

                if (ctx.executor().inEventLoop()) {
                    finishOnEventLoop.run();
                } else {
                    try {
                        ctx.executor().execute(finishOnEventLoop);
                    } catch (RejectedExecutionException rejected) {
                        // EventLoop stopped accepting tasks; do not hold lease forever.
                        lease.close();
                    }
                }
            });
        } catch (RuntimeException callbackRegistrationFailure) {
            lease.close();
            ctx.close();
        }
    }

    private static void writeAndRelease(
            ChannelHandlerContext ctx,
            Response response,
            DrainGate.Lease lease) {
        try {
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(future -> {
                lease.close();
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
        } catch (RuntimeException writeFailure) {
            lease.close();
            ctx.close();
        }
    }
}
```

This is an illustrative skeleton for the completion flow; domain classes and response encoding depend on your protocol. In production code, explicitly handle `service.handle` returning `null`, callback registration failures, invalid responses, and synchronous exceptions from write calls. Every path must release the lease exactly once. `ctx.writeAndFlush` starts outbound traversal from the current context, so encoders must sit ahead of this handler in pipeline order; to traverse from the tail instead, use `ctx.channel().writeAndFlush`.

`SimpleChannelInboundHandler` auto-releases the message by default after `channelRead0` returns. Therefore, `service.handle(request)` in this example must read or copy needed data during the call and never retain references to auto-released `ByteBuf`s. If async work needs the original message or buffer, `retain()` it properly and release it after work ends. Converting decoded data into an immutable object is generally safer.

If the client closes the connection while the service is still running, the subsequent write fails; the `ChannelFuture` listener still releases the lease. If the service never completes, the lease holds the counter and the shutdown deadline triggers the timeout policy. Closing the channel alone does not automatically cancel an already-sent DB query or RPC.

## 8. Tracking Child Channels

`ChannelGroup` collects accepted connections and closes them together at the end of draining. Add child channels to the group inside `ChannelInitializer`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clientChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            clientChannels.add(channel);
            channel.pipeline().addLast(new RequestHandler(gate, service));
        }
    });

Channel serverChannel = bootstrap.bind(port).sync().channel();
```

The snippet assumes `bossGroup`, `workerGroup`, `gate`, `service`, and `port` are already initialized. `ChannelGroup` automatically removes closed channels from the set. In systems needing to distinguish internal connections, admin connections, or multiple listeners, use separate groups for clear closing policies.

Closing `ServerChannel` does not close accepted child channels. Conversely, closing `clientChannels` before draining finishes interrupts in-flight responses. Therefore, close the group only after draining finishes or when the deadline forces termination.

## 9. Coordinating Shutdown with a Deadline

The thread receiving the stop signal should coordinate the lifecycle. Never call `sync()`, `await()`, or `Future.get()` on an EventLoop serving requests. Waiting on an EventLoop can block the very callbacks needed for requests to finish, causing deadlocks or stalling I/O.

The coordinator example below illustrates ordering and timeouts. `readiness`, `cancelOutstandingWork()`, and loggers belong to the application:

```java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.group.ChannelGroup;
import io.netty.util.concurrent.Future;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class NettyLifecycle {
    private final Channel serverChannel;
    private final ChannelGroup clientChannels;
    private final EventLoopGroup bossGroup;
    private final EventLoopGroup workerGroup;
    private final DrainGate gate;
    private final Readiness readiness;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public NettyLifecycle(
            Channel serverChannel,
            ChannelGroup clientChannels,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            DrainGate gate,
            Readiness readiness) {
        this.serverChannel = serverChannel;
        this.clientChannels = clientChannels;
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
        this.gate = gate;
        this.readiness = readiness;
    }

    // Call from lifecycle thread or shutdown-hook thread, never from EventLoop.
    public void stop(Duration gracePeriod) throws InterruptedException {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        readiness.markNotReady();
        CompletableFuture<Void> drained = gate.beginDrain();

        // Stop accepting new connections; existing child channels remain active.
        boolean completed = false;
        try {
            serverChannel.close().sync();
            drained.get(gracePeriod.toMillis(), TimeUnit.MILLISECONDS);
            completed = true;
        } catch (TimeoutException timeout) {
            cancelOutstandingWork();
            logDrainTimeout(gate.inFlightCount());
        } catch (ExecutionException failure) {
            logDrainFailure(failure.getCause());
        } catch (InterruptedException interrupted) {
            cancelOutstandingWork();
            Thread.currentThread().interrupt();
            throw interrupted;
        } finally {
            // After drain or deadline, close all remaining connections.
            clientChannels.close().awaitUninterruptibly();

            Future<?> workerStop =
                workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);
            Future<?> bossStop =
                bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);

            workerStop.syncUninterruptibly();
            bossStop.syncUninterruptibly();
        }

        if (!completed) {
            logForcedShutdown();
        }
    }

    private void cancelOutstandingWork() {
        // Cancel DB/RPC/tasks if downstream APIs support cancellation.
    }

    private void logDrainTimeout(int remaining) {
        // Record metrics and logs for un-released leases.
    }

    private void logDrainFailure(Throwable cause) {
        // Record error from drain mechanism.
    }

    private void logForcedShutdown() {
        // Record that shutdown had to force-close.
    }
}
```

The logging and task-cancellation methods are application integration points, not Netty APIs. In production code, handle `InterruptedException` per application policy: preserve the interrupt flag, still execute mandatory cleanup in `finally`, and never swallow interrupts. Group shutdown can be extracted into a dedicated cleanup helper to control errors if one shutdown step fails.

`shutdownGracefully(0, 5, TimeUnit.SECONDS)` requests zero quiet period and sets a 5-second timeout for executor termination. This parameter is not the request drain duration; draining is controlled separately by `gracePeriod`. Appropriate values depend on cleanup task volume, transport, and total process termination budget.

## 10. Choosing Deadlines and Splitting the Time Budget

The application's deadline must be shorter than the maximum time the deployment environment grants the process to exit. Split the budget rather than picking one vague large timeout:

```text
Allocated process termination window
|--------------------------------------------------|
  update readiness
  |----|
       close listener and drain requests
       |------------------------------|
                                      close channels
                                      |----|
                                           stop EventLoops and executors
                                           |------|
```

For instance, if the environment grants 30 seconds to terminate, the application might allocate 1 second for readiness propagation, 20 seconds for drain, 2 seconds for closing connections, and 3 seconds for executor cleanup, leaving the rest as buffer. These are just examples; measure real service timings and configure the orchestrator accordingly.

Each request should have its own deadline shorter than or equal to the remaining drain deadline. If a request can run for 60 seconds while the server only gets 20 seconds to drain, that request cannot be guaranteed to finish. Propagate deadlines down to DB/RPC layers rather than only waiting at the Netty layer.

Do not use polling loops or `Thread.sleep` on the EventLoop to wait on counters. The `CompletableFuture` above lets the lifecycle thread await a completion signal. If waiting for readiness propagation is needed, use a scheduler or lifecycle mechanism outside the EventLoop.

## 11. Handling New Requests on Existing Connections

Closing the listener only stops new TCP connections. On an existing keep-alive connection, a client can send another request while the server is draining. `DrainGate` must check every request at the boundary before invoking business logic.

When no lease is granted:

- HTTP/1.1 can return `503 Service Unavailable` and `Connection: close`, then close the channel once the response flushes.
- A custom TCP protocol can return a `SERVER_DRAINING` code if supported by the protocol, or close the connection per published convention.
- Never submit a new request to an executor or background queue and check state afterward; doing so lets work slip past the drain gate.

If the pipeline contains multiple handlers, place the check at a point guaranteed to see every request path. Decoders may continue reading bytes during draining; what must be blocked is creating new business work. You can disable `AUTO_READ` or close connections early, but still keep the gate because bytes already buffered or decoded can continue flowing down the pipeline.

With HTTP pipelining, multiple requests may be decoded from a single socket read. The gate must be applied individually to each request. With HTTP/2, the drain unit is the stream; closing a TCP channel terminates all streams on that connection.

## 12. HTTP/1.1 Keep-Alive

HTTP/1.1 commonly reuses a connection across multiple requests. During draining, the server should:

1. Reject requests that fail to acquire a lease.
2. On the final response of an already-running request, send `Connection: close` if the protocol handler permits setting that header.
3. Close the channel after the response flushes.
4. When the deadline expires, close remaining connections.

Do not close the socket immediately upon receiving the last request if the response has not been written yet. If handlers directly manage `HttpRequest` and `FullHttpResponse`, obey `ByteBuf` ownership and release messages per rule. Attach `ChannelFutureListener.CLOSE` only after the final response write, never on an intermediate write.

## 13. HTTP/2 and Multiplexed Protocols

HTTP/2 runs multiple independent streams over one TCP connection. One stream might be active while another stream is just opening. Closing the child channel tears down every stream, including streams finishing responses.

An HTTP/2 server must coordinate at both connection and stream levels:

- Stop accepting new streams per protocol rules, typically via GOAWAY.
- Track active streams and allow accepted streams to finish.
- Handle new streams or stream IDs not accepted by the server per HTTP/2 rules.
- After streams drain or the deadline expires, close the connection.

GOAWAY carries specific semantics for last-stream-id and error codes. Use the API of the HTTP/2 codec/handler configured in your pipeline and check your specific Netty version. A request-level `DrainGate` remains helpful, yet a single connection counter cannot replace stream lifecycle management.

## 14. WebSocket and Long-Lived Connections

WebSockets, TCP tunnels, and streaming protocols can keep channels open for hours. You cannot assume a short request/response will naturally finish on its own. Define a policy for active sessions:

- Signal server shutdown at the application layer.
- Stop accepting new commands or streams.
- Allow clients to finish in-progress transactions or send a close handshake.
- Set a deadline for client acknowledgement.
- At deadline, send a close frame if still possible and close the channel.

With WebSockets, close code `1001` commonly indicates an endpoint is going away. Still, the application must define how clients reconnect, resume, or restore subscriptions. If streamed data cannot be replayed, provide offsets/cursors or acknowledgements to prevent data loss.

## 15. UDP and Datagram Channels

UDP has no child connection accept step like TCP. A server typically uses a single `DatagramChannel` to receive datagrams. During shutdown, closing the channel stops receiving new datagrams from the socket, yet datagrams already inside the pipeline or async processing tasks must still be accounted for.

For UDP, decide:

- Must already-received datagrams finish processing, or can they be dropped on stop?
- Which executor were processing tasks submitted to, and is its queue bounded?
- Do pending outbound response datagrams count toward draining?
- Do clients have retries, sequence numbers, or packet-loss detection?

Do not use `ChannelGroup` as if UDP had per-client child channels. Manage the datagram channel and work counters at the application layer.

## 16. TLS and Connection Closing

If the pipeline includes `SslHandler`, closing the channel through the pipeline allows the TLS handler to participate in closing and send a TLS `close_notify` when appropriate. Avoid manipulating the underlying socket directly below the pipeline and bypassing TLS closure.

Notes:

- Final responses must be written through the pipeline so they are encrypted before transport closure.
- Do not remove `SslHandler` while outbound data or handshake/close operations remain pending.
- Set a timeout on the TLS close handshake; peers may fail to respond.
- Force-close when the deadline expires and record TLS connections that did not complete the close handshake.

Do not confuse a response's `ChannelFuture` completing with peer confirmation at the TLS or application layer. It only confirms the local write completed per Netty semantics.

## 17. ByteBuf and Request-Bound Resources

During draining, requests can sit in queues or async callbacks longer than normal. This makes ownership bugs more likely to surface.

- If holding a `ByteBuf` past handler return, `retain()` before transferring ownership and `release()` exactly once when done.
- With `SimpleChannelInboundHandler`, remember messages are normally auto-released after `channelRead0`.
- Never store `ByteBuf` in a global collection without a timeout cleanup policy.
- When cancelling a request, release buffers and permits even if success callbacks no longer run.
- Never release a response after transferring ownership to the pipeline, unless a specific API requires it.

A `DrainGate` lease and a `ByteBuf` reference count are two independent resources. Releasing a lease does not automatically release buffers; releasing a buffer does not decrement the in-flight counter. Each needs its own owner and cleanup path.

## 18. Cancelling Downstream Tasks When the Deadline Expires

Not every task can be cancelled. Calling `CompletableFuture.cancel(true)` does not guarantee a DB or RPC library actually stops I/O. Check downstream API semantics and propagate cancellation/deadlines to the appropriate layer.

A practical policy looks like:

| Task | On Deadline Expiry |
|---|---|
| DB query with cancel API | Issue cancel, close/reclaim statement per driver |
| HTTP/RPC client with timeout | Abort request and close open response bodies |
| CPU task in custom executor | Mark cancellation flag and check between steps |
| Task unsafe to cancel | Stop waiting for response, record state, and let recovery handle it |
| Write with side effects | Use idempotency keys or transactions to prevent duplicates on client retry |

Never mark a request drained merely because a cancel call was issued. Determine when downstream resources are actually reclaimed or when responsibility has safely handed off to another mechanism.

## 19. Repeated Stop Signals and Lifecycle States

An application may receive multiple stop signals: shutdown hook, admin endpoint, orchestrator, or internal error. `stop()` must be idempotent. For example, `AtomicBoolean.compareAndSet(false, true)` ensures only one thread coordinates shutdown.

A simple state machine:

```text
RUNNING
   |
   | stop requested
   v
DRAINING
   |
   +---- in-flight = 0 ------> CLOSING
   |
   +---- deadline expired --> FORCING_CLOSE
                                |
                                v
                              CLOSING
                                |
                                v
                              STOPPED
```

Never transition backward from `DRAINING` to `RUNNING` once the listener has closed. If cancelling a stop request before closing the listener is ever required, explicitly define rollback stages and synchronize across readiness, listener, and gate. Once requests have been rejected or GOAWAY emitted, resuming service produces unpredictable behavior.

## 20. JVM Shutdown Hook

Lifecycle can be wired to a JVM shutdown hook:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        lifecycle.stop(Duration.ofSeconds(20));
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}, "netty-shutdown"));
```

Shutdown hooks run on a dedicated thread, so waiting on futures here is fine as long as wait times are bounded. Never call `System.exit()` inside a hook to force other hooks to stop. Never register one hook per channel; have a single server lifecycle coordinator.

Shutdown hooks do not run on all process exits, such as forced kills or sudden power loss. Critical data must be protected via transactions, durable queues, or recovery mechanisms—never rely on shutdown hooks for durability.

## 21. Deploying with Readiness and Load Balancers

Readiness false tells orchestrators the instance should not receive new traffic. Updating readiness and closing the listener are two separate actions: a load balancer may need time to update endpoints while Netty's listener stays open.

A common rollout sequence does:

1. Flip readiness to false.
2. Wait a bounded propagation window if infrastructure needs time to remove the instance from pools.
3. Close the request admission gate.
4. Close the listener and drain admitted requests.

Exact ordering depends on infrastructure. Closing the gate immediately in step 1 causes residual traffic during propagation to receive draining errors. To keep serving during a transition window, leave the listener open while setting a firm deadline to close the gate. Whichever you choose, never leave the readiness wait unbounded.

In Kubernetes or a process supervisor, `preStop` time, application drain time, and cleanup time all consume the same termination budget. Configure `terminationGracePeriodSeconds` larger than the sum of this budget plus a margin. Otherwise, the orchestrator may kill the process before Netty finishes.

## 22. Observability and Metrics

Metrics distinguish normal drains from hung shutdowns:

| Metric/Log | Meaning |
|---|---|
| `server_lifecycle_state` | RUNNING, DRAINING, CLOSING, or STOPPED |
| `server_inflight_requests` | Unreleased lease count |
| `server_active_channels` | Open child channel count |
| `server_drain_duration_seconds` | Time from closing the gate until drain completes |
| `server_drain_timeout_total` | Count of shutdowns forced by deadline expiry |
| `server_rejected_during_drain_total` | Requests rejected during the drain phase |
| `server_write_failures_during_drain_total` | Response write failures during draining |
| `server_forced_closed_channels_total` | Channels closed on timeout |

Logs should include `shutdownId`, stop reason, start timestamp, deadline, remaining requests, and open channel counts. Never log request payloads or sensitive data solely to investigate shutdown.

If in-flight counts stop dropping, group by age and dependency. A few long requests might be valid; a cluster of requests stuck waiting on an exhausted pool or an untimed RPC typically points to a downstream design flaw.

## 23. Testing DrainGate

`DrainGate` can be unit tested independently without opening sockets:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class DrainGateTest {
    @Test
    void waitsForExistingLeaseAndRejectsNewLease() {
        DrainGate gate = new DrainGate();
        DrainGate.Lease active = gate.tryAcquire();
        assertNotNull(active);

        CompletableFuture<Void> drained = gate.beginDrain();

        assertFalse(drained.isDone());
        assertNull(gate.tryAcquire());
        assertEquals(1, gate.inFlightCount());

        active.close();

        assertTrue(drained.isDone());
        assertEquals(0, gate.inFlightCount());
    }

    @Test
    void leaseCanOnlyBeReleasedOnce() {
        DrainGate gate = new DrainGate();
        DrainGate.Lease lease = gate.tryAcquire();
        assertNotNull(lease);

        lease.close();
        lease.close();

        assertEquals(0, gate.inFlightCount());
    }

    @Test
    void drainCompletesImmediatelyWhenNoRequestIsActive() {
        DrainGate gate = new DrainGate();

        CompletableFuture<Void> drained = gate.beginDrain();

        assertTrue(drained.isDone());
        assertNull(gate.tryAcquire());
    }
}
```

These three cases verify the foundational invariants: an active lease keeps draining incomplete, new requests are rejected once the gate closes, and a lease cannot decrement the counter twice. Add multi-threaded concurrency tests to confirm no lease is ever issued after `beginDrain()` linearizes.

## 24. Testing Handlers with EmbeddedChannel

`EmbeddedChannel` is great for testing pipelines without opening TCP sockets. A handler test can hold a service future pending, initiate drain, and verify new requests never invoke the service:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RequestHandlerDrainTest {
@Test
void handlerRejectsRequestAfterDrainStarts() {
    DrainGate gate = new DrainGate();
    AtomicInteger calls = new AtomicInteger();
    RequestService service = request -> {
        calls.incrementAndGet();
        return CompletableFuture.completedFuture(Responses.ok());
    };

    EmbeddedChannel channel = new EmbeddedChannel(
        new RequestHandler(gate, service));

    gate.beginDrain();
    channel.writeInbound(new Request("new-work"));
    channel.runPendingTasks();

    assertEquals(0, calls.get());
    channel.finishAndReleaseAll();
}
}
```

This test illustrates gate behavior; in real tests, `Responses.unavailable()` must be encoded by an outbound handler if verifying response bytes. Check both response and channel state, and release any remaining `ByteBuf`s when the test ends.

Another key test holds `CompletableFuture<Response>` incomplete. After calling `beginDrain()`, verify the drain future remains pending. Complete the service future, run pending tasks on `EmbeddedChannel`, complete the write, and verify the lease releases. When using encoders or async handlers, execute their corresponding tasks before asserting.

## 25. TCP Integration Testing

`EmbeddedChannel` does not test kernel-level TCP accept cessation, FIN/RST behavior, or real TLS interactions. Maintain at least one integration test using a local port:

1. Start the server on an ephemeral port.
2. Open client A and send a request that blocks the service on a latch.
3. Initiate shutdown on a separate lifecycle thread.
4. Verify the listener stops accepting new connections after closing.
5. Verify a new request on connection A is rejected after the gate closes.
6. Release the latch so the admitted request finishes and the client reads its response.
7. Verify shutdown finishes, child channels close, and EventLoopGroups terminate.
8. Repeat without releasing the latch to verify the deadline triggers forced closing.

Add variants for slow-reading clients, clients disconnecting mid-processing, multiple requests over keep-alive, write failures, TLS close handshakes, and simultaneous stop signals. Tests need an overall timeout so the test suite does not hang if an implementation is buggy.

## 26. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling only `serverChannel.close()` | Existing connections keep sending new requests | Add an application-layer request gate |
| Closing child channels before draining | In-flight responses get cut off | Wait for in-flight requests or deadline |
| Decrementing counter right after business logic | Response may not be written yet | Tie lease release to write completion |
| Checking boolean then incrementing counter separately | Races with drain start | Synchronize check and acquire |
| Waiting on futures on the EventLoop | EventLoop blocks, callbacks cannot run | Wait on a lifecycle thread |
| Having no deadline | One hung request keeps the process alive forever | Enforce deadline and force-close policy |
| Assuming cancelling a future stops DB/RPC | Downstream tasks keep running | Use downstream cancellation APIs and timeouts |
| Stopping EventLoopGroup before child channels | I/O and cleanup callbacks have nowhere to run | Close channels first, stop groups afterward |
| Ignoring ByteBuf ownership | Leaks or double releases | Tie ownership cleanly to each request/lease |
| Testing only with EmbeddedChannel | Misses accept/FIN/TLS bugs | Add TCP integration tests |

## 27. Analyzing a Timed-Out Shutdown

Suppose logs show:

```text
12:00:00.000 lifecycle= DRAINING inflight=18 channels=42
12:00:05.000 lifecycle= DRAINING inflight=4  channels=39
12:00:15.000 lifecycle= DRAINING inflight=4  channels=39
12:00:20.000 lifecycle= FORCING_CLOSE inflight=4 channels=39
```

The counter drops from 18 to 4 and stalls. This shows most requests finished, yet four leases remain unreleased. Trace those four request IDs, downstream wait times, which callback is responsible for closing the lease, and whether that callback was dispatched onto an already-stopped executor.

If `inflight=0` yet shutdown still hangs long, the issue may lie in closing channels, TLS close handshakes, write queues, or `EventLoopGroup.shutdownGracefully`. If `inflight` increases after state became DRAINING, the gate does not protect all entry paths or another handler creates work bypassing the gate.

Never fix a timeout by immediately raising the deadline. First identify what is holding the process and whether that wait has business value or is simply a resource leak.

## 28. Operational Scenario Example

An instance is processing requests A and B across two child channels. Upon receiving SIGTERM:

| Timestamp | Action | State |
|---|---|---|
| T+0 ms | Readiness flips false, gate closes | A and B continue; new requests rejected |
| T+20 ms | Listener closes | No new TCP connections accepted |
| T+500 ms | B writes response successfully | Lease B is released |
| T+2 s | A gets DB result and writes response | Lease A is released |
| T+2 s | Drain future completes | Idle child channels can now close |
| T+2.1 s | Child channels close and EventLoopGroups stop | Server exits cleanly |

If A fails to finish before the deadline, the server sends cancellation to the DB if supported, logs the timed-out request, closes remaining channels, and stops EventLoopGroups. Clients must retry according to API idempotency policies. Retries must not duplicate side effects committed before a response was lost.

## 29. Pre-Production Checklist

- [ ] A single lifecycle coordinator exists and `stop()` is idempotent.
- [ ] Readiness updates when shutdown begins.
- [ ] Every new request passes through a synchronized gate.
- [ ] The in-flight counter accurately reflects stages needing draining.
- [ ] All success, error, timeout, write failure, and cancellation branches release the lease.
- [ ] Listeners close before EventLoopGroups stop.
- [ ] Child channels close only after draining or deadline expiry.
- [ ] DB/RPC/executors have proper timeouts and cancellation policies.
- [ ] `ByteBuf` and reference-counted messages are released according to ownership.
- [ ] EventLoops are never blocked by `sync`, `await`, `get`, or waiting calls.
- [ ] Application deadlines fit inside the orchestrator's termination budget.
- [ ] Metrics exist for in-flight requests, active channels, drain duration, and forced closes.
- [ ] Unit tests cover the gate, `EmbeddedChannel` tests cover handlers, and integration tests cover TCP.
- [ ] Reconnect/resume policies exist for long-lived connection protocols.

## 30. Practice Exercises

**Exercise 1 — Gate and lease:** Extend `DrainGate` with an active request metric. Write a multi-threaded test calling `tryAcquire()` while one thread calls `beginDrain()`. Prove no new lease is granted after the transition point.

**Exercise 2 — In-progress response write:** Build a handler using `CompletionStage<Response>`. Hold the service future pending, start draining, then complete the future. Verify draining only completes after the response's `ChannelFuture` finishes.

**Exercise 3 — Keep-alive:** Over a single TCP connection, send two sequential requests. Start draining after the first request is admitted. Verify the first completes and the second is rejected per protocol.

**Exercise 4 — Deadline:** Make the service hang forever. Verify the server waits up to the limit, logs remaining leases, triggers cancellation, and closes child channels.

**Exercise 5 — TLS or HTTP/2:** Extend the practice to send the final response over TLS or drain HTTP/2 streams. Observe the order of GOAWAY/close handshakes, final responses, and transport closure.

**Exercise 6 — Operations:** Run two instances behind a load balancer. Stop one instance under continuous load and verify traffic shifts to the surviving instance, admitted requests finish within the deadline, and no instance receives traffic after readiness false takes effect.

## 31. Completion Criteria

You have completed this lesson when you can explain and demonstrate the following invariants:

1. Requests acquiring a lease before the gate closes are included in draining.
2. Requests arriving after the gate closes do not initiate business work.
3. Draining completes only once every lease is released.
4. Responses are written through the pipeline before child channels close.
5. Upon deadline expiry, the system takes bounded forced action and emits metrics describing remaining work.
6. EventLoopGroups stop only after listeners and child channels have been handled.

When these invariants are tested on both handlers and a TCP server, graceful shutdown becomes an observable, repeatable part of the Netty lifecycle rather than cleanup code that only works when the application happens to be idle.
