# Verifying No Stranded Threads, Buffers, or Bound Ports After Shutdown

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, a process is only considered cleanly stopped when every application-owned resource has reached a verifiable terminal state. Closing the listening socket only prevents new connections; that operation alone does not prove child connections, EventLoops, running tasks, or ByteBufs have been released.

This lesson builds a verification approach for the stop lifecycle of a Netty TCP service. The same principles apply to clients, UDP, native transports such as epoll/kqueue, and auxiliary executor groups.

After this lesson, you will be able to:

- Identify resources requiring closure and the owner of each resource.
- Organize shutdown in order to stop accepting new work, finish running work, and close Channels.
- Wait for EventLoopGroups to terminate from an external coordinating thread.
- Track ByteBuf ownership and detect missed retain/release branches.
- Write tests proving Channels are closed, ports can be rebound, and thread groups have terminated.

## 1. What Does Clean Shutdown Mean?

A Netty service typically owns several resource types with distinct lifecycles:

| Resource | Sign Still Held | Evidence to Collect |
|---|---|---|
| Server Channel | Still accepting connections or listening socket not closed | Close future completed, **isOpen()** and **isActive()** both false |
| Connection Channel | Child socket still active after server stopped listening | All managed child Channels closed |
| EventLoopGroup | I/O threads still running or executor not terminated | **terminationFuture()** completed and **isTerminated()** is true |
| ByteBuf | Reference count remains greater than 0 due to forgotten ownership | All application-managed leases returned; leak detector reports no leaks |
| Background tasks and timers | Callbacks keep running or hold references to Channels/buffers | Scheduling stopped, timers canceled, and running tasks completed |
| Application-created executors | Worker threads stay alive after Netty stopped | Private executors shut down and termination futures completed |

Distinguish Netty resources from additional resources created by the application. **EventLoopGroup** does not automatically manage a separate **ExecutorService** used by the application for business logic. If the pipeline offloads work to a business executor, scheduler, or internal queue, the application must stop and await those components under their own lifecycles.

A well-evidenced shutdown typically satisfies all of these conditions simultaneously:

1. No longer accepts new connections or requests.
2. In-flight requests have completed or terminated according to configured deadlines.
3. The Server Channel and all service-managed child Channels are closed.
4. Background tasks, timers, and application-owned executors have stopped.
5. EventLoopGroups have terminated.
6. Application buffer ownership counters return to 0; leak checks report no leaks.
7. In integration tests, the old endpoint can be rebound with compatible socket configuration.

Do not rely on a single signal to conclude cleanliness. For instance, **serverChannel.isOpen() == false** says nothing about child sockets; the absence of threads named **nioEventLoopGroup** does not prove ByteBufs were released.

## 2. Clarify Who Owns Each Resource

Before writing shutdown code, list where each resource is created and where it is closed:

- The component instantiating **NioEventLoopGroup**, **EpollEventLoopGroup**, or **KQueueEventLoopGroup** is responsible for calling **shutdownGracefully()** and awaiting termination.
- The component binding the server is responsible for closing the listening Channel.
- Components creating client connections, datagrams, or accepted child Channels must register them with the service's Channel manager.
- Any component calling **retain()**, **retainedSlice()**, or **readRetainedSlice()** must explicitly define where the matching **release()** is called.
- Components creating schedulers or business executors must stop accepting new tasks, cancel schedules, and await running tasks.
- Every asynchronous callback must define handling rules when the Channel is closed or the executor rejects tasks.

ByteBuf ownership is especially critical. A buffer starts with a reference count of 1. Every ownership increment via **retain()** needs a matching decrement via **release()**. Operations like **slice()** and **duplicate()** normally create views sharing the reference count without incrementing it; variants **retainedSlice()** and **retainedDuplicate()** do increment the count.

Several handlers carry specific release conventions:

- **SimpleChannelInboundHandler** auto-releases the message after **channelRead0** completes under default configuration.
- **ChannelInboundHandlerAdapter** does not auto-release messages. The handler must release or transfer ownership to the next handler.
- Calling **ctx.fireChannelRead(msg)** transfers message-handling ownership to the next step. To keep using the message after forwarding, retain an additional reference beforehand.
- When passing a ByteBuf to a task running on another executor, that task must hold a valid reference and release it in **finally**, even if processing throws an exception.

## 3. Stop in a Controlled Order

A sound sequence for a server typically includes these phases:

1. **Stop accepting new work.** Mark the instance not ready for traffic, stop internal producers, and reject new work per service policy.
2. **Close the listening Channel.** Once the close future completes, the server accepts no new connections via that listener.
3. **Drain running work.** Wait for in-flight requests, writes, or business tasks up to a finite deadline. If the deadline expires, apply the predefined cancellation or connection-close policy.
4. **Cancel timers and periodic tasks.** Keep references to application-created **ScheduledFuture**s so they can be canceled; prevent new callbacks from being scheduled.
5. **Close all remaining Channels.** Close accepted child Channels, client Channels, and DatagramChannels belonging to the service. Closing the server Channel does not replace managing child Channels.
6. **Stop auxiliary executors.** Stop business executors and schedulers owned by the application, then await their termination.
7. **Stop EventLoopGroups.** Call **shutdownGracefully()** on groups and await termination futures to complete.
8. **Record outcome.** Report shutdown complete only once verification conditions pass; on timeout, log explicitly which component failed to stop.

This order prevents situations where a new task keeps opening Channels or submitting work to an EventLoop while the group is shutting down. Deadlines must be finite so shutdown never hangs indefinitely.

## 4. Managing Channels and Awaiting EventLoopGroups

You can use **ChannelGroup** to group the listener and child Channels. The example below uses the NIO transport; for epoll or kqueue, substitute the corresponding Channel and EventLoopGroup classes while preserving the same lifecycle principles.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.ImmediateEventExecutor;

import java.util.concurrent.TimeUnit;

final class NettyServer implements AutoCloseable {
    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    // ImmediateEventExecutor does not spawn a separate ChannelGroup management thread.
    private final ChannelGroup channels =
            new DefaultChannelGroup("service-channels", ImmediateEventExecutor.INSTANCE);

    private volatile Channel serverChannel;

    void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        channels.add(ch);
                        ch.pipeline().addLast(new ChannelInboundHandlerAdapter());
                    }
                });

        ChannelFuture bind = bootstrap.bind(port).sync();
        serverChannel = bind.channel();
        channels.add(serverChannel);
    }

    @Override
    public void close() throws InterruptedException {
        // Call close() from a lifecycle thread, never on an EventLoop.
        try {
            Channel listener = serverChannel;
            if (listener != null) {
                listener.close().sync();
            }

            // Includes the listener and all registered child Channels.
            channels.close().await();
        } finally {
            // Always initiate shutdown of both groups, even if closing Channels failed.
            workerGroup.shutdownGracefully(0, 10, TimeUnit.SECONDS);
            bossGroup.shutdownGracefully(0, 10, TimeUnit.SECONDS);
        }

        // Wait from coordinating thread, without blocking EventLoops that must run exit tasks.
        boolean workersDone =
                workerGroup.terminationFuture().await(12, TimeUnit.SECONDS);
        boolean bossDone =
                bossGroup.terminationFuture().await(12, TimeUnit.SECONDS);

        if (!workersDone || !bossDone
                || !workerGroup.isTerminated()
                || !bossGroup.isTerminated()) {
            throw new IllegalStateException("Netty EventLoopGroup did not terminate in time");
        }
    }
}
```

The example focuses on closing Channels and EventLoopGroups. In a real service, execute stopping intake, draining requests, and canceling timers before closing Channels, and manage private business executors separately. If the server owns client Channels or DatagramChannels, register them in the same manager or in groups with similarly coordinated lifecycles.

A **quietPeriod** of 0 in the example makes stopping direct, suitable for illustration and certain tests. In production, a non-zero quiet period can be chosen to allow trailing tasks submitted within the configured quiet window to finish. **timeout** bounds the executor shutdown process; the application still needs a wait deadline and must record timeout cases.

Never call **sync()**, **await()**, or wait on **terminationFuture()** from the very EventLoop being stopped. If a handler invokes shutdown and blocks awaiting the group, the EventLoop may lose its chance to process callbacks required to finish closing. Delegate shutdown requests to a lifecycle thread or an external coordinating component.

## 5. Controlling ByteBuf Lifecycles Across Async Tasks

A common bug occurs when a handler passes a ByteBuf to a business executor, and Netty releases the original message when the handler returns while the business task is still reading data. The fix is retaining an extra reference for the task and releasing that reference on every exit path.

The example below uses **SimpleChannelInboundHandler**, so the incoming message is auto-released by the handler when **channelRead0** returns:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class AsyncBufferHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor businessExecutor;

    AsyncBufferHandler(Executor businessExecutor) {
        this.businessExecutor = businessExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // retainedDuplicate() creates a view and acquires an extra reference.
        ByteBuf taskBuffer = msg.retainedDuplicate();

        try {
            businessExecutor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Executor rejected task: task will not run, so handler must release reference.
            taskBuffer.release();
            throw rejected;
        }
    }

    private void process(ByteBuf buffer) {
        // Read data synchronously while the task holds the reference.
    }
}
```

In this example, the original reference belonging to the incoming message is released by **SimpleChannelInboundHandler** when the handler exits. The reference created by **retainedDuplicate()** belongs to the business task and is released in **finally**. If the executor rejects the task, the **catch** branch releases the reference because the lambda will never execute.

If the executor can throw other exceptions during submission, ensure every submission-failure branch returns the reference. If a queued task can be canceled before running, cancellation logic must also release the buffer. Once a task has started running, only the task itself should end its lease; avoid releasing concurrently from both a cancellation callback and **finally** without an ownership guard against double-release.

For **ChannelInboundHandlerAdapter**, explicitly decide whether the message is released or forwarded. Do not copy the snippet above while forgetting that this handler type does not auto-release input messages. Clear ownership rules at each pipeline boundary make shutdown verifiable.

## 6. Measuring Remaining Buffers and Tasks

Netty does not expose a single reliable global counter telling you how many references across all application ByteBufs remain held. Therefore, place instrumentation where the application allocates, retains, transfers, and releases buffers.

A helpful counter represents **ownership leases** the application is responsible for. When acquiring an extra reference for a task or queue, increment lease count; when the lease is released or canceled, decrement lease count. Incrementing only at allocation sites while ignoring **retain()** undercounts reality. Conversely, decrementing across multiple branches for the same reference corrupts or drives the counter negative.

Track the following metrics:

| Metric | Meaning | Expected Condition When Stopped |
|---|---|---|
| **netty_active_channels** | Number of still-open Channels managed by the service | 0 |
| **netty_inflight_requests** | In-flight business requests | 0 or terminated per timeout policy |
| **netty_outstanding_buffer_leases** | Reference leases the application still owes a release | 0 |
| **netty_scheduled_jobs** | Timers or periodic jobs still registered | 0 service-owned jobs |
| **netty_eventloop_terminated** | Termination status of each EventLoopGroup | True for all groups |
| **netty_shutdown_duration_seconds** | Elapsed time from start until confirmed stop | Within shutdown budget |
| **netty_shutdown_timeouts_total** | Count of components failing to stop within deadline | Does not rise during normal operation |

Update counters through wrappers or a unified ownership management API. Avoid letting arbitrary layers call **retain()** and **release()** without corresponding observability.

## 7. Using ResourceLeakDetector Properly

Netty includes **ResourceLeakDetector** to find forgotten reference-counted objects. When investigating in test environments, enable **PARANOID** level via a JVM flag:

```text
-Dio.netty.leakDetection.level=paranoid
```

Or configure it before allocating the buffers under test:

```java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

**PARANOID** checks every allocation and adds significant overhead, making it suited for tests or controlled investigations rather than production defaults. You can call **touch("...")** on a buffer to attach breadcrumb hints showing where the buffer changed hands.

The leak detector is supporting evidence, not instant proof that all buffers were released. Leak detection relies on object lifetimes and garbage collection; a test exiting right after **release** or shutdown might not yet surface logs. Combine the leak detector with application-managed ownership counters, test exception/rejection paths, and inspect logs after test completion.

When a leak report appears, trace retain sites, retained slices, queues, and asynchronous callbacks. Inspect success paths as well as error, timeout, task-cancellation, and executor-rejection paths.

## 8. Verifying Shutdown Across Multiple Layers of Evidence

No single test type covers the entire lifecycle. Split tests by resource:

### 8.1. Testing Handlers and ByteBufs with EmbeddedChannel

**EmbeddedChannel** is ideal for testing pipeline logic without opening real sockets. After sending messages through handlers, tests must read or release remaining outbound messages in the queue and call **finishAndReleaseAll()** at the end.

Cleanup example:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.util.ReferenceCountUtil;

EmbeddedChannel channel = new EmbeddedChannel(new YourHandler());

try {
    channel.writeInbound(Unpooled.wrappedBuffer(new byte[] {1, 2, 3}));

    // Read and verify outbound messages if the handler emitted any.
    Object outbound;
    while ((outbound = channel.readOutbound()) != null) {
        ReferenceCountUtil.release(outbound);
    }
} finally {
    channel.finishAndReleaseAll();
}
```

If a test pulls messages from the inbound queue, the test must also explicitly manage releasing them. Never assume **EmbeddedChannel** auto-releases messages that the test itself drained from the queue. Use **ReferenceCountUtil.release()** to clean up reference-counted messages owned by the test.

### 8.2. Testing EventLoopGroup

Create a server with test-dedicated groups, run shutdown, and await **terminationFuture()** with a timeout. After the future completes, assert **isTerminated()** for both boss and worker groups. If the test uses dedicated business executors or schedulers, verify their termination independently.

### 8.3. Testing Channels and Ports

In integration tests:

1. Bind the server to port 0 so the OS allocates a free port.
2. Save the actual address from **serverChannel.localAddress()**.
3. Connect at least one client so the server holds an accepted child Channel.
4. Invoke the service's shutdown procedure.
5. Confirm the listener and child Channels have closed.
6. Create a new server with compatible socket configuration and rebind the same address.
7. Close the new test server and stop its groups.

The rebind step provides practical proof that the old listener released the endpoint under test environment conditions. If rebinding fails, inspect which Channels remain open, whether **SO_REUSEADDR** settings match, and whether OS socket policies affect the test.

### 8.4. Testing Deadlines and Errors

Include tests for scenarios prone to stalling shutdown:

- A business request running longer than drain time.
- Executor rejecting tasks after shutdown starts.
- A periodic timer awaiting execution.
- Handler throwing an exception after retaining a buffer.
- A Channel closing abnormally mid-write.
- A task attempting to submit new work after the system stopped accepting work.

Each test must assert the intended termination policy: wait, cancel, close Channel, or report timeout. Verify both final state and explanatory logs/metrics.

**EmbeddedChannel** cannot prove a TCP port was released or a real EventLoopGroup terminated. Conversely, socket-binding integration tests do not replace per-handler ByteBuf ownership checks. Combining test layers produces complete evidence.

## 9. Observing Shutdown Progress in Real Environments

Emit structured logs at shutdown start and completion. Logs should include instance ID, stop reason, start timestamp, open Channel count, running request count, buffer lease count, each EventLoopGroup's status, and any component that timed out. Never log connection payloads or sensitive data.

If a group fails to terminate on time:

- Take a thread dump to look for EventLoops executing blocking operations or long loops.
- Check whether handlers perform synchronous I/O or wait on business executors on the EventLoop.
- Check whether timers keep submitting new work during shutdown.
- Check whether accepted Channels, client Channels, and DatagramChannels are registered in the lifecycle manager.
- Check whether business tasks still hold ByteBufs or Channels in queues after the executor stopped accepting tasks.

Thread names such as **nioEventLoopGroup**-* help when reading thread dumps, but should not be the sole assertion in tests because thread names depend on transport and configuration. Primary proof remains the termination future of the exact group created and owned by the application.

If the process uses multiple transports or multiple servers, report status per group. One terminated group does not prove other groups, private schedulers, or business executors have stopped.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing only the server Channel | Accepted child Channels may stay open | Track and close all child Channels |
| Calling **shutdownGracefully()** without waiting | App reports stopped before threads exit | Await **terminationFuture()** with a deadline |
| Awaiting termination directly on an EventLoop | Can deadlock or block exit callbacks from running | Move waiting to a lifecycle thread |
| Forgetting to cancel timers | Callbacks keep holding references or submitting tasks | Save **ScheduledFuture**, cancel, and await running tasks |
| Retaining ByteBuf and forgetting release | Buffers remain pinned, potentially growing memory | Pair every retain with an ownership lease and release on all branches |
| Executor rejects task without releasing buffer | Reference leaks because task never runs | Release immediately in submission-failure branch |
| Relying solely on leak detector | May miss leaks not yet observed at test exit time | Combine leak detector with ownership counters and failure-branch tests |
| Checking only process thread count | Easy to confuse shared threads or threads of other components | Assert on the exact EventLoopGroups and executors owned by the service |
| Omitting shutdown deadlines | One stuck task keeps process shutdown hanging indefinitely | Set deadlines for drain, close, and termination; record timeouts |

## 11. Pre-Release Verification Procedure

Use the following checklist in runbooks or deployment tests:

- [ ] Readiness switched to not accepting new traffic.
- [ ] Listener Channel closed and close future completed.
- [ ] Running work drained or terminated per deadline.
- [ ] Service-owned timers and periodic tasks canceled.
- [ ] All child Channels, client Channels, and DatagramChannels closed.
- [ ] Business executors and private schedulers terminated.
- [ ] Boss and worker EventLoopGroups terminated.
- [ ] **netty_active_channels** equals 0.
- [ ] **netty_outstanding_buffer_leases** equals 0.
- [ ] Leak detector reported zero leaks during the test run.
- [ ] Integration test successfully rebound the old endpoint with matching config.
- [ ] Shutdown logs explicitly record duration, final metrics, and any timeouts.

If any condition fails, status should be **shutdown_incomplete** or equivalent along with the name of the unstopped resource. Never report success merely because close methods were invoked.

## 12. Practice Exercise

Build a Netty TCP server with one boss group, one worker group, a ChannelGroup managing the listener and child Channels, and a business executor to process messages.

1. Have the server accept at least one client and send a message processed asynchronously.
2. Use **retainedDuplicate()** to pass the buffer to the business executor; guarantee release even when processing fails or the executor rejects tasks.
3. Add a mechanism to stop accepting new requests and drain running requests with a deadline.
4. Implement a shutdown method closing the listener, remaining Channels, private executor, and both EventLoopGroups.
5. Write tests checking that Channels close, groups terminate, buffer lease count equals 0, and the endpoint can be rebound.
6. Enable the leak detector at **PARANOID** level in tests, intentionally introduce a branch missing release to observe the report, then fix the bug and re-run.

Deliverables are the shutdown code, tests proving each resource type terminated, and a summary log containing final state. On timeout, logs must pinpoint which group, Channel, executor, or ownership counter remains non-zero so operators know where to investigate.
