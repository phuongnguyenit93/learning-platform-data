# Process Not Stopping Due to Unreleased Resources

In a Netty application, closing the listener or calling **Channel.close()** does not guarantee the entire process exits. An application can stay alive because **EventLoopGroup** instances, child channels, executors, timers, or background tasks remain active. Meanwhile, forgetting to release **ByteBuf**s can cause memory to grow steadily. These two issues often appear together yet follow different mechanisms: live threads and resources keep the JVM alive, whereas leaked **ByteBuf** references primarily exhaust memory.

This article belongs to the **Troubleshooting** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The goal is to trace resource lifecycles from creation to shutdown, locate whichever component keeps the process alive, and fix the cleanup sequence.

## 1. Recognizing Symptoms

Common symptoms:

- The application received a shutdown signal or closed the server channel, yet the Java process keeps running.
- The listening port is closed, yet the JVM still has threads named starting with **nioEventLoopGroup-** or **epollEventLoopGroup-**, or application-created executor names.
- Service shutdown is inconsistent: sometimes it exits immediately, sometimes it hangs for a long time, or it exits only after hitting a hard timeout.
- Direct or pooled memory grows over time; Netty logs print **LEAK: ByteBuf.release() was not called**.
- Client connections remain open after the server stops accepting new connections.
- Background tasks continue running, or a thread is stuck in I/O, a lock, or business processing.

Distinguish two categories of symptoms:

| Symptom | Common mechanism | Confirming evidence |
|---|---|---|
| JVM does not exit | Non-daemon threads, event loops, executors, or timers still running; channels/sockets still open | Thread dump shows live threads; group termination future has not completed |
| Memory climbs or direct memory exhausts | **ByteBuf** retains reference counts, buffers held in queues or async tasks | Leak detector reports **ByteBuf**; retained buffer count grows |
| Shutdown takes a very long time | Event loop running blocking tasks, queued tasks pending, or shutdown waiting in wrong order | Thread dump shows threads in **RUNNABLE**, **WAITING**, or **BLOCKED** inside specific code |
| Port closed yet process remains | Listener closed, yet child channels or other executors remain alive | Listener no longer **ACTIVE**, yet channel group or thread pool still has active members |

A leaked **ByteBuf** does not automatically prove it is why the JVM refuses to exit. Inspect threads and channel lifecycles to find what keeps the process alive; inspect reference counts and leak detector output to find what retains memory.

## 2. Resources Requiring Explicit Lifecycles

Netty uses multiple resource types with distinct owners and termination mechanisms.

| Resource | Role | How to terminate or hand off |
|---|---|---|
| Server channel | Accepts new connections | Call **close()** to stop accepting new connections |
| Client/child channel | Represents individual connections | Close each channel or close a **ChannelGroup** managing them |
| **EventLoopGroup** | Manages event loops and I/O worker threads | Call **shutdownGracefully()** and await the termination future |
| Application-created executor | Runs business logic outside event loops | Stop accepting new tasks, finish or cancel queued tasks, then await executor termination |
| Timers such as **HashedWheelTimer** | Executes scheduled tasks | Call **stop()** and handle remaining pending timeouts per application policy |
| **ByteBuf** | Stores reference-counted data | Release the exact number of references owned by the current component |
| Asynchronous tasks | May hold channels, buffers, or business objects | Ensure tasks finish, cancel cleanly, or transfer ownership explicitly |

Shared resources should be created at the service-management layer—such as one **bossGroup**, one **workerGroup**, and required executors. Do not create a new **EventLoopGroup** per request or per connection without a clear architectural reason. Every resource must have a single owner responsible for closing it.

## 3. Common Causes

### 3.1. Closing Channels While Forgetting to Stop EventLoopGroup

Closing the server channel only stops the listener. Event loops remain live threads in the group and can stay alive serving other channels or registered tasks.

The fix is to call **shutdownGracefully()** on every group created by the application. The returned future tracks shutdown progress; if you must confirm the service finished before process exit, await that future from the lifecycle management thread.

### 3.2. Closing Only the Server Channel and Missing Child Channels

The server channel handles accepting connections. Accepted connections are separate child channels. When the server stops accepting new connections, existing child channels can remain active.

Track child channels with a **ChannelGroup** or equivalent tracking mechanism. When stopping the service, close the listener first to block new connections, then close remaining child channels.

### 3.3. Custom Executors or Timers Not Stopped

Applications often create additional **ExecutorService** instances, schedulers, or **HashedWheelTimer** instances for business work, retries, timeouts, or periodic tasks. Shutting down Netty groups does not automatically shut down application-created resources.

Inventory all resources allocated during startup and wire them into the same shutdown sequence. For executors, stop accepting new tasks first; then wait a reasonable window for running tasks to complete. If tasks must be cancelled, cancellation cleanup must release all resources owned by those tasks. For **HashedWheelTimer**, call **stop()** when its owning component shuts down.

### 3.4. Blocked Event Loops

A handler running slow synchronous queries, blocking HTTP calls, waiting on locks, or executing long computations can tie up an event loop. If an event loop cannot return to its event-processing loop, it cannot handle I/O or shutdown steps promptly.

Never call **Future.sync()**, **await()**, or long waits directly on the event loop serving a channel. Offload blocking work to an appropriate executor; keep event-loop handler execution short and non-blocking.

### 3.5. ByteBuf Not Released or Held Across Async Tasks

**ByteBuf** uses reference counting. When a component receives a buffer without transferring ownership elsewhere, it must release its reference. If passing a buffer to another thread, retain an extra reference before the handler returns and release that reference when the task completes or is rejected.

Common bugs include:

- Receiving a buffer in **ChannelInboundHandlerAdapter** without releasing after processing.
- Calling **retain()** and forgetting **release()** on success, failure, or cancellation paths.
- Storing buffers in a queue without releasing them on eviction or executor shutdown.
- Double-releasing after already transferring ownership to the next handler.
- Using **SimpleChannelInboundHandler** without understanding its auto-release behavior.

## 4. Diagnostic Procedure

Follow this order to pinpoint live resources before modifying code.

### Step 1: Confirm the Shutdown Flow Actually Ran

Log key milestones: stopping acceptance of new connections, closing the server channel, closing child channels, stopping executors, shutting down each **EventLoopGroup**, and shutdown completion. Logs should include resource names and relevant state.

If logs halt midway, look for an exception or blocking wait at the last logged milestone. Pay special attention to startup failure paths: if binding or handler setup fails after groups were already created, a **finally** block must still close resources already allocated.

### Step 2: Capture Thread Dumps While the Process Stays Alive

With a JDK providing **jcmd**, run:

~~~shell
jcmd <pid> Thread.print
~~~

Alternatively use **jstack**:

~~~shell
jstack <pid>
~~~

Replace PID with the Java process ID. Look for Netty threads starting with **nioEventLoopGroup-** or **epollEventLoopGroup-**, custom executor threads, schedulers, or timers. Read stack traces to see whether threads are handling I/O, running tasks, waiting on locks, or waiting on conditions.

Thread names are only clues. Inspect stack traces and trace back to where the threads were created to identify their owner. If a thread is stuck in blocking business code, fix that blocking call; if it sits in normal idle waiting because its group never shut down, fix the group lifecycle.

### Step 3: Check Channel and Group States

Record these states:

- Is the server channel closed (**isOpen()**, **isActive()**)?
- Are child channels still open; how many channels remain in **ChannelGroup**?
- Has the group started shutting down (**isShuttingDown()**), shut down (**isShutdown()**), and terminated (**isTerminated()**)?
- Has **terminationFuture()** completed?

If the listener is closed while child channels remain open, close child channels before awaiting worker group termination. If a group is shutting down yet fails to terminate, check thread dumps to see which event loop is held up.

### Step 4: Check Executors, Timers, and Pending Tasks

Audit all executors and timers created by the application. Check whether they keep accepting tasks after shutdown starts, whether periodic tasks re-schedule themselves, and whether queued tasks hold buffers or channels.

An executor in shutdown with long-running tasks still active can prolong shutdown. Define an explicit policy per task category: finish, cancel, drop, or hand off; every branch must release owned resources.

### Step 5: Check Reference Counting When Memory Leaks Are Suspected

Enable Netty's leak detector in dev or test environments with the JVM flag:

~~~shell
-Dio.netty.leakDetection.level=paranoid
~~~

It can also be set in code via **ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID)**. **PARANOID** carries significant overhead, so usually enable it only when reproducing bugs or running dedicated tests. For lower-overhead environments, pick a lighter level.

When logs show **LEAK: ByteBuf.release() was not called**, read allocation and access records to trace back to where the buffer was allocated and every point it traversed. You can call **touch("handoff location description")** on buffers to add breadcrumbs for the leak detector.

Leak detection assists investigation but does not replace auditing ownership. Check exception branches, evicted queue items, and cancelled tasks as well.

## 5. Server Shutdown Pattern Managing Channels and EventLoopGroups

The example below uses one group for accepting connections, one group for I/O processing, and a **ChannelGroup** tracking both the listener and child connections. The handler in the example is a placeholder; real applications substitute their own pipeline.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelGroup;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.concurrent.TimeUnit;

public final class NettyServer implements AutoCloseable {
    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    private final ChannelGroup allChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        allChannels.add(channel);
                        channel.pipeline().addLast(
                                new ChannelInboundHandlerAdapter()
                        );
                    }
                });

        serverChannel = bootstrap.bind(port).sync().channel();
        allChannels.add(serverChannel);
    }

    public void awaitClose() throws InterruptedException {
        if (serverChannel != null) {
            serverChannel.closeFuture().sync();
        }
    }

    @Override
    public void close() {
        // Stop accepting new connections first.
        if (serverChannel != null) {
            serverChannel.close().syncUninterruptibly();
        }

        // Close the listener and all tracked child channels.
        allChannels.close().awaitUninterruptibly();

        // Shut down event loops after channels are closed.
        workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                .syncUninterruptibly();
        bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                .syncUninterruptibly();
    }

    public static void main(String[] args) throws InterruptedException {
        NettyServer server = new NettyServer();
        try {
            server.start(8080);
            server.awaitClose();
        } finally {
            // Still runs if start or awaitClose throws an error.
            server.close();
        }
    }
}
~~~

Key points to note:

1. **serverChannel.close()** stops the listener so no new connections are accepted.
2. **ChannelGroup** closes both the listener and all child channels registered in the group. Closing the listener twice is safe in this lifecycle flow.
3. Only after closing channels do we ask the groups to shut down. **shutdownGracefully()** returns a future; **syncUninterruptibly()** in the example awaits completion on the application management thread.
4. If **start()** fails after groups were created, **finally** still calls **close()** to reclaim them.
5. Never invoke a synchronous blocking **close()** from a handler running on an event loop. Dispatch shutdown requests to a lifecycle management thread or orchestrate asynchronously.

Applications with additional resource types must include them in the shutdown sequence: business executors, timers, outbound Netty clients, resolvers, or background services. Never assume stopping an **EventLoopGroup** automatically stops components outside that group.

## 6. Managing ByteBuf Ownership

Reference counting is the resource-handoff contract between handlers. Clarify which handler owns each reference and when ownership moves.

### 6.1. Consuming or Forwarding in ChannelInboundHandlerAdapter

If the handler consumes the message, release it in **finally**. If forwarding the message, hand ownership to the next handler and do not release again in the current handler.

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldConsume(msg)) {
        try {
            process(msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    } else {
        // Next handler receives ownership of the message.
        ctx.fireChannelRead(msg);
    }
}
~~~

This snippet assumes **shouldConsume()** and **process()** do not pass the message elsewhere. The example uses **ReferenceCountUtil** from package **io.netty.util**. If **process()** keeps the message for asynchronous work, call **retain()** before returning from the handler and release the retained reference when work finishes.

### 6.2. Watch SimpleChannelInboundHandler Auto-Release Behavior

**SimpleChannelInboundHandler** automatically releases accepted messages after **channelRead0()** finishes by default. Therefore:

- If you only read and process the message synchronously inside **channelRead0()**, manual release is normally unnecessary.
- If forwarding the message to the next handler, acquire an extra reference before forwarding, e.g. **ctx.fireChannelRead(ReferenceCountUtil.retain(msg))**.
- If handing the message to another executor, acquire a reference for the async task and release it in the task's **finally** block.

Never apply a single release rule blindly across all handler types. Check the exact ownership contract of the handler class you extend.

### 6.3. Retaining Buffers When Handing Off to an Executor

The following example applies to a handler extending **SimpleChannelInboundHandler** with message type **ByteBuf**. The handler keeps a duplicate with its own reference so the executor can use it after **channelRead0()** finishes. The reference is also released if the executor rejects the task. This method assumes the class declares **businessExecutor**, method **process(ByteBuf)**, and imports **java.util.concurrent.RejectedExecutionException**.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ByteBuf msg
) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        businessExecutor.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException ex) {
        // Task was not accepted, so the handler must still release the reference.
        retained.release();
        throw ex;
    }
}
~~~

This example assumes that once the executor accepts a task, it executes it. If your application supports cancelling or purging queued tasks, that mechanism must also release buffers owned by those tasks. When shutting down an executor, handle tasks returned by **shutdownNow()** or application-managed queues.

For outbound messages, calling **write()** or **writeAndFlush()** transfers ownership of the message into the outbound pipeline. Do not release that same reference again after handoff. If you still need the buffer afterward, acquire an extra reference via **retain()** or an appropriate variant and release that additional reference yourself.

## 7. Verifying Shutdown Order

A service shutdown flow can be structured as follows:

~~~mermaid
flowchart TD
    A["Receive stop signal"] --> B["Stop accepting new connections"]
    B --> C["Close server channel"]
    C --> D["Close active child channels"]
    D --> E["Stop accepting new business tasks"]
    E --> F["Complete or cancel pending tasks"]
    F --> G["Stop custom timers and executors"]
    G --> H["shutdownGracefully on EventLoopGroups"]
    H --> I["Await termination futures"]
    I --> J["Confirm all resources terminated"]
~~~

Exact ordering may adapt to your architecture, provided no component creates new work or new channels after its corresponding shutdown phase starts. If graceful draining is required, bound the wait window for in-flight requests; upon expiration, apply your defined close or cancellation policy.

## 8. Mitigations That Make Incidents Worse

- Never use **System.exit()** to hide a missing shutdown flow. It skips proper connection closing, data flushing, and task completion contracts.
- Never use **Thread.stop()** to force event loops to terminate. It leaves inconsistent data states and unreleased resources.
- Never wait synchronously on an event loop. That can cause self-deadlock or prevent close operations from running.
- Never guess **release()** calls. Too few releases leak memory; too many trigger **IllegalReferenceCountException** or use-after-free faults.
- Never overlook exceptions, timeouts, executor task rejections, or cancelled tasks. Those are the very branches where references get lost.
- Never create long-lived resources in one place without keeping a reference to close them at shutdown.

## 9. Verification Checklist After Fixing

Before closing the issue as resolved, check:

- [ ] Shutdown flow runs reliably even when startup fails.
- [ ] Server channel is closed and accepts no new connections.
- [ ] Child channels are closed or drained according to policy.
- [ ] All application-created **EventLoopGroup**s called **shutdownGracefully()**.
- [ ] Each group's termination future has completed.
- [ ] Custom executors, schedulers, and timers stopped; cancelled tasks hold no buffers.
- [ ] No blocking operations or synchronous waits execute on event loops.
- [ ] **ByteBuf** branches have explicit ownership and release exact reference counts.
- [ ] Leak detector reports zero leaks in reproduction scenarios.
- [ ] Post-shutdown thread dumps show no service-owned threads keeping the JVM alive.

A single clean run is not enough to rule out lifecycle bugs. Repeat start/stop cycles multiple times, including failed binds, abrupt client disconnects, executor rejections, and shutdown while requests remain in flight.

## 10. Conclusion

When a Netty process fails to exit, inspect thread dumps and channel/group states to find which threads or resources remain active. Then verify the shutdown order across listeners, child channels, executors, timers, and **EventLoopGroup**s. If memory climbs, audit **ByteBuf** ownership and reference counting separately. A shutdown sequence with clear owners, strict ordering, and termination waits ensures services exit cleanly while minimizing memory leaks and leaked network resources.
