# Stop Accepting New Connections Before Terminating the Server

A running Netty server has at least two distinct lifecycles: the lifecycle of the listening socket and the lifecycle of accepted connections. To deploy a new version or shut down an instance while minimizing disruption to in-flight requests, these two lifecycles must be controlled in the proper order.

Closing the listening socket first ensures the server stops accepting new connections. Then the server transitions existing connections into a draining state, waits for in-flight work to finish within a deadline, closes remaining connections, and finally terminates the `EventLoopGroup`s.

This lesson belongs to the **Operations and Lifecycle** section of the `RUNTIME_NETWORK_ENGINE_NETTY` module. Its focus is asynchronous TCP servers using Netty: distinguishing `ServerChannel` from child `Channel`s, coordinating pipelines with stopping, managing wait bounds, and avoiding blocking event loops.

## 1. One Listening Socket and Many Connection Sockets

For an NIO-based TCP server, `ServerBootstrap.bind(...)` returns a `ChannelFuture`. When binding succeeds, `future.channel()` is typically a `NioServerSocketChannel`. This is the **parent channel** representing the listening socket.

Each accepted TCP connection creates a child `SocketChannel`, usually a `NioSocketChannel`. The child channel has its own pipeline and is registered with an event loop belonging to the worker group.

```text
ServerBootstrap
    |
    +-- ServerChannel: port 9000, accepts new connections
            |
            +-- SocketChannel A: writing response
            +-- SocketChannel B: connection open, no new request yet
            +-- SocketChannel C: receiving an incomplete frame
```

In the familiar configuration, the boss group handles accepting connections; the worker group serves child channel I/O. This is a common layout, not a requirement that every server must use two separate groups.

| Operation | Direct Effect | What Is Not Guaranteed |
|---|---|---|
| `serverChannel.close()` | Closes the listening channel and underlying socket | Existing child channels do not automatically close with it |
| `childChannel.close()` | Closes a specific connection | Other connections remain open |
| `children.close()` | Requests closing channels in the group per group semantics | Running business requests may not have completed yet |
| `workerGroup.shutdownGracefully(...)` | Begins terminating the group's event loops | Does not automatically execute protocol/business drain policies |

Therefore, `serverChannel.close()` is the operation to stop listening, not the entire server termination procedure.

## 2. Why Stop Accepting Before Waiting for Completion?

Suppose the server currently has 20 requests needing another two seconds to complete. If the server continues accepting new connections during those two seconds, the request count can keep growing. The condition "wait until no work remains" has no reliable termination point.

Conversely, if the worker group is terminated right at the start, callbacks needed to complete requests, write responses, or release resources may no longer have a chance to execute as expected.

The procedure must clearly separate three decisions:

1. **Accept no more connections:** stop listening on the parent channel.
2. **Accept no more work:** apply drain policy on existing connections.
3. **Terminate execution:** close child channels and terminate event loops after waiting long enough.

The second point is especially important. A single TCP connection can carry many requests. Stopping new connections still allows clients to keep sending requests over already-open keep-alive, HTTP/2, or multiplexing connections.

## 3. Operational State Sequence

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: receive stop signal
    DRAINING --> LISTENER_CLOSED: close ServerChannel
    LISTENER_CLOSED --> WAITING: signal drain to existing connections
    WAITING --> CLOSING_CHILDREN: completed or wait deadline expired
    CLOSING_CHILDREN --> STOPPING_EVENT_LOOPS: close child channels
    STOPPING_EVENT_LOOPS --> TERMINATED: termination futures complete
```

`DRAINING` should be enabled as soon as stopping begins, before closing the listener. This flag lets child channels still registering or newly arriving requests recognize the new state.

A practical sequence:

1. Mark the instance not ready to receive new traffic and turn on the drain flag in the application.
2. Close all listeners serving traffic to be stopped, then wait for close completion.
3. Signal drain to existing child channels; close idle connections or terminate them according to protocol.
4. Wait for already-accepted requests to finish within the drain timeout.
5. Force-close remaining child channels when the deadline expires.
6. Terminate server-owned `EventLoopGroup`s and executors; await termination futures within the allowed budget.

If the system uses a load balancer or service discovery, readiness changes take time to propagate. A bounded transition period before closing the listener can reduce connection errors while routing updates. That period comes out of the overall shutdown budget. Removing the instance from routing does not replace closing the listener.

Do not simultaneously flip liveness to failed solely because the server is draining: the orchestrator may treat that as a crash requiring forced restart, wiping out the time reserved for completing requests.

## 4. Closing the Listener Properly

Retain the channel returned by the bind operation:

```java
Channel serverChannel = bootstrap.bind(9000).sync().channel();

// Runs on main thread or a lifecycle management thread.
serverChannel.close().sync();
```

`close()` is asynchronous. The returned future lets you observe the channel close. `serverChannel.closeFuture()` can also be used to wait for the channel-closed event, even when the close was initiated elsewhere.

Do not simply call `close()` and immediately assume the listener has stopped. Steps depending on the close result should be chained with listeners or awaited from a lifecycle management thread.

Never call `sync()`, `await()`, or a blocking wait loop inside a callback of the very event loop that needs to perform the close. Blocking the event loop can prevent pending operations from completing; some waits will be detected and rejected by Netty.

If you want to initiate shutdown from a handler, offload the wait coordination to a dedicated management executor:

```java
// lifecycleExecutor must be application-managed and not a worker event loop.
lifecycleExecutor.execute(() -> stopServer());
```

Another option is building the entire shutdown chain using asynchronous listeners. Either way, the event loop must remain free to run I/O and callbacks.

### Closing the Listener Is Not a Barrier for All Child Channels

The following ordering can occur:

```text
boss:   accept connection X -> transfer registration to worker -> close listener
worker:                                register X -> run child pipeline
```

Once the listener has closed, a previously accepted child channel may still be finishing registration. Therefore, iterating over the child channel list once after closing the listener is not enough to eliminate all races.

Coordinate by:

- Tracking child channels right inside `ChannelInitializer`.
- Having handlers check the drain state when a channel becomes active and before accepting requests.
- Closing the group in a mode that prevents late-added channels from staying alive after the final close step.

## 5. Tracking Child Channels with `ChannelGroup`

`ChannelGroup` helps manage many channels without having to build a concurrent set and remove closed channels manually.

```java
AtomicBoolean draining = new AtomicBoolean(false);

ChannelGroup children = new DefaultChannelGroup(
        ImmediateEventExecutor.INSTANCE,
        true); // stayClosed

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        children.add(ch);

        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast(new DrainAwareLineHandler(draining));
    }
});
```

These classes belong to standard Netty packages: `io.netty.channel`, `io.netty.channel.group`, `io.netty.channel.socket`, `io.netty.handler.codec`, `io.netty.handler.codec.string`, and `io.netty.util.concurrent`; the two additional Java types are `StandardCharsets` and `AtomicBoolean`.

The meaning of `stayClosed = true`: once the group has been instructed to close via `close()`, any channel added to the group afterward will also be closed. This option does not close the group upon creation, does not automatically enable drain, and does not automatically wait for requests to finish.

`ImmediateEventExecutor.INSTANCE` here serves the group's future/listener mechanism; it does not replace each channel's event loop. Callbacks attached to the group future must still stay short and must not assume they always run on a dedicated management thread.

Separate the child channel group from the listener so shutdown order is explicit in code. Putting both parent and children in the same group and calling `close()` can close both the listener and existing connections in the same wave, losing the desired drain phase.

## 6. Drain Must Be Defined at the Protocol Level

For a simple TCP protocol, you can define:

- A request is accepted when the handler decides to begin processing it.
- Once drain is enabled, the handler accepts no more requests.
- Responses already started are still allowed to be written out.
- When no pending responses remain, the channel is closed.

For real-world protocols, adjust the policy:

| Protocol | Drain Handling Approach |
|---|---|
| Custom request/response TCP | Define explicit stop-serving messages or connection-close behavior; keep accepted responses until deadline |
| HTTP/1.1 | Stop accepting new work per server policy, signal end of keep-alive appropriately; handle in-flight request reads and pipelining carefully |
| HTTP/2 | Use HTTP/2 graceful shutdown/GOAWAY mechanism; distinguish existing streams from new streams |
| WebSocket | Use close handshake and an appropriate wait deadline; handle running business messages separately |
| TLS connections | If the system requires orderly TLS shutdown, configure and test the close path with `SslHandler` and associated timeouts |

A single boolean flag cannot replace all of these protocol rules. The flag signals state; the pipeline and business layer must know how to react.

### Do Not Blindly Disable Reads

`channel.config().setAutoRead(false)` can stop the automatic read loop from pulling more data. It does not retract data already read, frames already decoded, or callbacks already queued.

If an already-accepted request still needs to read its body, or if the protocol needs to read control messages to close cleanly, disabling reads too early can prevent that very request from finishing. Define the request-acceptance boundary before using this technique.

In the line-based protocol example below, once drain starts, the server only completes responses already accepted by the handler. Incomplete lines are not treated as accepted requests. This policy must be documented to clients so clients can handle connections closing before a response.

## 7. Example Handler for a Line-Based Protocol

The following example illustrates drain for a server returning one short response per line. Create **one handler instance per channel** because the counters are connection-local state.

```java
final class DrainAwareLineHandler
        extends SimpleChannelInboundHandler<String> {

    static final Object BEGIN_DRAIN = new Object();

    private final AtomicBoolean globalDraining;
    private boolean localDraining;
    private int pendingWrites;

    DrainAwareLineHandler(AtomicBoolean globalDraining) {
        this.globalDraining = globalDraining;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Also guards child channels that register late after stopping begins.
        if (globalDraining.get()) {
            localDraining = true;
            ctx.close();
            return;
        }
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // Data already in the pipeline may still arrive after drain is enabled.
        if (localDraining || globalDraining.get()) {
            beginDrain(ctx);
            return;
        }

        // In this example, this is the acceptance boundary for a request.
        pendingWrites++;
        ctx.writeAndFlush("OK " + request + "\n").addListener(future -> {
            pendingWrites--;
            if (!future.isSuccess()) {
                ctx.close();
            } else {
                closeIfDrained(ctx);
            }
        });
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
        if (event == BEGIN_DRAIN) {
            beginDrain(ctx);
        } else {
            ctx.fireUserEventTriggered(event);
        }
    }

    private void beginDrain(ChannelHandlerContext ctx) {
        localDraining = true;
        ctx.channel().config().setAutoRead(false);
        closeIfDrained(ctx);
    }

    private void closeIfDrained(ChannelHandlerContext ctx) {
        if (localDraining && pendingWrites == 0) {
            ctx.close();
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Production code should log/record metrics appropriately here.
        ctx.close();
    }
}
```

Handler callbacks and updates to `pendingWrites` in this example run on the channel's event loop. If part of the pipeline is offloaded to another executor or business logic finishes on a thread pool, route state updates back to the executor owning that state.

The example counts **pending writes**, which fits because response generation happens immediately inside the handler. For database queries or asynchronous tasks, count all accepted requests: increment before dispatching work, decrement after the work and response write step finish per application policy. Counting writes alone misses requests waiting on results from another service.

Also distinguish completion of a write `ChannelFuture` from the client having processed the response. A successful write does not prove the client application received and applied the result. If business logic requires that guarantee, the protocol must provide an explicit acknowledgment.

In this pipeline, `StringDecoder` already converts frames into `String`, so the handler does not retain `ByteBuf`s. If a real handler retains buffers for asynchronous processing, drain and timeout paths must still follow `retain()`/`release()` rules. Closing a channel does not release buffers still held by business code on its behalf.

## 8. Coordinating Shutdown from a Management Thread

The following snippet uses `draining`, `children`, `serverChannel`, `bossGroup`, and `workerGroup` initialized when the server started. These groups are assumed to be owned solely by the server.

Call this method after binding succeeds, from the main thread, a shutdown hook, or a dedicated management executor. Stopping concurrently with startup requires an additional lifecycle coordinator to guard resource creation and publication.

```java
void stopServer() throws InterruptedException {
    // Prevent two callers from starting the same shutdown chain.
    if (!draining.compareAndSet(false, true)) {
        return;
    }

    try {
        // In production, update readiness at the start of this sequence.
        ChannelFuture listenerClose = serverChannel.close();
        boolean listenerDone = listenerClose.await(3, TimeUnit.SECONDS);
        if (!listenerDone || !listenerClose.isSuccess()) {
            throw new IllegalStateException(
                    "Listener failed to close cleanly", listenerClose.cause());
        }

        for (Channel ch : children) {
            // Dispatch pipeline/state changes onto ch's event loop.
            ch.eventLoop().execute(() ->
                    ch.pipeline().fireUserEventTriggered(
                            DrainAwareLineHandler.BEGIN_DRAIN));
        }

        // Snapshot of channels currently in the group when the future is created.
        ChannelGroupFuture gracefulWait = children.newCloseFuture();
        boolean drained = gracefulWait.await(20, TimeUnit.SECONDS);
        if (!drained) {
            // Log/metric: drain deadline expired, closing remaining channels.
        }
    } finally {
        // Always runs, even if waiting is interrupted or fails.
        // close() also activates stayClosed for late-added channels.
        ChannelGroupFuture forcedClose = children.close();
        boolean childrenDone = forcedClose.awaitUninterruptibly(
                3, TimeUnit.SECONDS);
        if (!childrenDone || !forcedClose.isSuccess()) {
            // Record incomplete or failed close result.
        }

        io.netty.util.concurrent.Future<?> workerEnd =
                workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);
        io.netty.util.concurrent.Future<?> bossEnd =
                bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS);

        boolean workersDone = workerEnd.awaitUninterruptibly(
                6, TimeUnit.SECONDS);
        boolean bossesDone = bossEnd.awaitUninterruptibly(
                6, TimeUnit.SECONDS);
        if (!workersDone || !bossesDone) {
            // Report incomplete shutdown; do not declare TERMINATED.
        }
    }
}
```

The intervals of 3, 20, 3, 5, and 6 seconds are illustrative values only. This code sets per-step bounds; production systems should track one overall deadline using a monotonic clock such as `System.nanoTime()` and pass remaining time into each step. Avoid letting the sum of steps exceed the lifetime budget granted by the process orchestrator.

Key details to understand correctly about this snippet:

- `newCloseFuture()` does not close channels. It observes the closing of the snapshot of channels present in the group when the future was created.
- The snapshot does not cover channels that may appear afterward. The global flag in the handler and `stayClosed` on the final `children.close()` handle the remainder of the registration race.
- A channel that did not receive the drain signal in time must still be closed at the deadline. The drain signal is an optimization for orderly completion; the final close deadline is a mandatory bound.
- A second call to `stopServer()` returns immediately in this example. That does not imply the first stop has finished. If multiple callers need to wait, the coordinator should expose a shared shutdown future.
- `finally` guarantees entering cleanup, not that every cleanup operation succeeds. Production code must record failure results, handle task rejections if another component is shutting down, and report final termination status accurately.

### Quiet Period Is Not Drain Timeout

In `shutdownGracefully(quietPeriod, timeout, unit)`, the quiet period is part of Netty's executor termination mechanism. It does not know whether an HTTP request is waiting on a database, whether a transaction committed, or whether a response was acknowledged by the client.

The example uses a quiet period of `0` after the drain phase so it does not add a default quiet wait onto the illustrative chain. This does not mean every application should use `0`; consider tasks that still need to finish and the executor ownership model.

Executor timeouts also cannot force an infinitely blocking handler to return. If business code locks an event loop with synchronous I/O or an unbounded lock, even an properly ordered shutdown procedure can hang. Eliminate blocking causes and enforce an ultimate bound at the process management layer.

If the worker group is shared among multiple components, the server only closes resources it owns. Only the owner of the shared group decides when to call `shutdownGracefully()`.

## 9. Wait Bounds and Unfinished Work

A shutdown budget can be divided as follows:

```text
Total allowed lifetime after stop signal
  = routing removal time
  + listener close time
  + request drain time
  + remaining connection close time
  + executor termination time and safety margin
```

Clarify what happens when the drain timeout expires:

- Which requests are canceled or no longer receive a response?
- Does out-of-process work continue running after the channel closes?
- What buffers, permits, or resources do late-arriving callbacks still hold that need releasing?
- How may clients retry if they do not know whether the request succeeded?

For example, a payment request may have written its result to the database, yet the connection closed before the client received the response. Blind retries can produce duplicate operations. Idempotency keys and status queries resolve business ambiguity; closing the listener in the right order only lowers the probability of occurrence rather than eliminating the problem completely.

Do not use overly long timeouts to mask missing task cancellation. Have per-request deadlines and dedicated cancellation/release mechanisms, then set the drain timeout to align with those deadlines.

## 10. Monitoring to Verify the Server Is Actually Stopping

Metrics should answer which step the process is stuck on:

| Metric or Log | Operational Meaning |
|---|---|
| Drain start timestamp | Baseline for calculating the shutdown budget |
| Close result per listener | Confirms listening stopped, with cause on failure |
| Open child channels count | Number of connections still to be handled or closed |
| In-flight requests count | Amount of business work still pending |
| Channels/requests terminated due to timeout | Extent to which shutdown required forced measures |
| Duration per phase | Distinguishes slowness due to drain, close, or executors |
| Termination future result | Basis for declaring lifecycle terminated |

Zero connections does not guarantee zero business work: a task offloaded to another executor can keep running after the channel closes. Conversely, zero requests does not mean all idle connections have closed.

Avoid high-volume per-channel logging inside servers with hundreds of thousands of connections. Aggregating counts, durations, and error samples typically gives better observability with less shutdown overhead.

## 11. Common Mistakes

### Only Removing the Instance from the Load Balancer

Already-open connections or direct-connecting clients can keep hitting the server. Application-level drain policies and closing the listener are still required.

### Calling Only `serverChannel.close()`

No listener remains, yet child channels can live for a long time. With long-lived connections, the process does not exit or eventually gets killed by the orchestrator.

### Closing All Child Channels Immediately on Stop Signal

Running requests lose their response path. Provide a bounded drain window before closing the remainder.

### Calling Worker Group Shutdown First

Event loops may begin terminating while the application still needs them to close listeners, finish writes, or run callbacks. Keep execution infrastructure alive until steps using it finish or the budget expires.

### Using `AUTO_READ = false` on the Listener Instead of Closing It

Changing readability on the parent channel can affect the accept loop, but keeps the listening socket open and does not provide the same operational signals as closing the listener. Do not treat it as a default substitute for the final stop-listening step.

### Treating a UDP Server Like a TCP Server

UDP has no accept step creating one TCP child channel per client. For `DatagramChannel`, define how to stop receiving new datagrams, finish accepted datagrams/tasks, and close the channel according to the UDP model. Do not copy this lesson's parent/children sequence verbatim.

## 12. Recommended Test Scenarios

`EmbeddedChannel` can be used to test handler logic with a controlled pipeline: requests are accepted before drain, no new business responses are produced after drain, and unrelated messages are forwarded. However, `EmbeddedChannel` does not fully reproduce listening sockets, accept backlogs, or boss/worker races.

To verify server lifecycle, add TCP integration tests:

1. Open multiple connections and keep some idle; initiate shutdown and verify the listener actually closes.
2. Hold a response pending; verify the response gets a chance to complete before the channel closes.
3. Attempt to send a new request over an existing connection after drain starts; verify the exact behavior published by the protocol.
4. Create many concurrent connections right around listener close time; verify no child channel remains alive after the final close step.
5. Simulate a client that stops reading responses or a task that never completes; verify drain timeout triggers and forced close is recorded.
6. Call shutdown from multiple places; verify only one coordination sequence runs and callers receive the same result if required by the API.
7. Check termination futures, business executors, and held resources; do not only check that the port is closed.

Do not rely on a single failed `connect()` immediately after shutdown starts to conclude no further connections can be processed. Previously accepted connections may still be completing registration. Tests should observe final state and overall procedure time bounds.

## 13. Self-Check Questions

- Why does closing `ServerChannel` not automatically close an open TCP session?
- Why can you not simply wait for the connection or request count to reach zero while the server is still accepting new work?
- Where can a child channel appearing after listener close come from?
- Which step does `stayClosed = true` guard, and why is a drain flag still needed in handlers?
- For asynchronous database tasks, why is a write counter insufficient?
- Why must waiting on a future happen outside the event loop that needs to perform that very operation?
- What proves the server has terminated: closed port, empty group, or completed termination future? What other executors does the server own?

The guiding principle to maintain throughout is: **stop accepting connections first, stop accepting new work per protocol, give accepted work a chance to finish, then close resources and terminate execution infrastructure within a finite budget**.
