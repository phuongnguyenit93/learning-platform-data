# Cleaning Up Executors, Timers, and Native Resources

A Netty application often creates many resources that outlive a single request: **EventLoopGroup**, handler executor groups, blocking-task executors, timers, open channels, and objects holding native memory. If you only close sockets and forget these resources, the process can still keep threads alive, retain direct memory, or keep running background tasks after the service stopped accepting connections.

Good lifecycle management starts with one principle: **every resource must have an explicit owner, a point where it stops accepting new work, and an observable termination step**. The component that creates a resource is generally responsible for closing it; shared components only close resources at the lifecycle boundary they own.

After this lesson, you will be able to:

- Distinguish resources belonging to a **Channel**, a service, or the entire process.
- Stop a server in order so no new work is generated while reclaiming resources.
- Cancel scheduled tasks and stop timers cleanly.
- Terminate **EventLoopGroup**, **EventExecutorGroup**, and external executors.
- Manage **ByteBuf**, direct memory, and native resources according to ownership contracts.
- Verify shutdown using logs, metrics, and lifecycle tests.

## 1. Identify the Owner of Each Resource

Not every Netty object requires calling **close()** or **shutdown()**. Before writing cleanup code, determine who creates the object, who uses it, and its lifetime scope.

| Resource | Typical Scope | How to Terminate |
|---|---|---|
| Server **Channel** | One listener of a service | Call **close()** to stop accepting |
| Child **Channel** | One client connection | Close when the connection ends or the service stops |
| **EventLoopGroup** | One server or one runtime | Close channels first, then call **shutdownGracefully()** |
| Pipeline-bound **EventExecutorGroup** | One service or handler group | Stop after channels no longer generate handler work |
| **ExecutorService** for blocking work | One service | **shutdown()**, bounded wait, then consider **shutdownNow()** |
| EventLoop **ScheduledFuture** | One channel or task | Call **cancel()** when the task is no longer needed |
| **HashedWheelTimer** | Usually one service | Call **stop()** once from the lifecycle-coordinating thread |
| **ByteBuf** | One message or processing task | Transfer ownership or **release()** once |
| Native transport and file descriptors | Owned by Channel and EventLoop | Close channels and terminate EventLoopGroup |
| OpenSSL-backed TLS context | One service or TLS config | Follow the implementation's reference-count API if applicable |

An **EventLoopGroup** normally serves many channels. Do not create one group per connection and do not shut down the group when an individual channel closes. Conversely, a **ByteBuf** normally has a short lifetime and must be released as soon as the final owner finishes its work.

Group service-level resources into a runtime object or lifecycle component. That object retains references to created resources, knows whether state is running or stopping, and exposes a single stop entry point safe to call multiple times. Shared resources like **GlobalEventExecutor.INSTANCE** are Netty singletons; the application does not own them and must not shut them down itself.

## 2. Stop the Service in a Consistent Sequence

Shutdown is an ordered process. Stopping the EventLoop before closing channels may leave channels without threads to process closure. Stopping an executor before stopping request intake lets handlers continue submitting work to an executor that already rejects tasks.

A suitable sequence for a server usually includes these steps:

1. **Transition the service to stopping state.** Use an atomic state flag so only one coordinating thread executes shutdown. From this point, internal APIs reject new requests and stop creating new timers or scheduled tasks.
2. **Stop accepting new connections.** Close the server listening channel and wait for the close operation to finish within a finite duration. This prevents the listener from accepting further connections.
3. **Stop scheduled task sources.** Cancel active **ScheduledFuture**s and stop shared timers. If a callback is already running, it must check stopping state before creating new work.
4. **Close child channels.** Track accepted connections with a **ChannelGroup** or an equivalent-lifetime registry. Close the channel group and observe the aggregate completion future.
5. **Terminate executors handling off-EventLoop work.** Stop accepting new tasks, allow running tasks a window to complete, and handle rejected or canceled tasks.
6. **Shut down handler executors and EventLoopGroups.** Perform this only after channels have been instructed to close and new-work sources have stopped. Await termination futures with a bounded timeout.
7. **Release remaining shared resources.** For example, release reference-counted TLS contexts after channels and engines using them have terminated.

The exact order may vary if the application has specific dependencies. The key is ensuring one resource is not closed while another resource still depends on it. For example, if a task in a blocking executor still posts results back to an EventLoop, keep the EventLoop active until that executor has drained or been forced to stop.

### Netty Graceful Shutdown

**EventLoopGroup.shutdownGracefully(quietPeriod, timeout, unit)** returns a Netty **Future**. Netty gives already-scheduled tasks an opportunity to finish during shutdown. Within the quiet period, newly arriving tasks can restart the quiet wait timer; timeout sets the overall limit for this process. Therefore, the application should stop task-generating sources before calling shutdown.

Do not rely on group shutdown as a substitute for closing channels. Proactively close the listener and active channels first, then shut down the group. Observe the returned future or **terminationFuture()** to verify the group has terminated. If timeout expires before the group stops, log the group name and wait duration so operations can investigate.

Never call **sync()**, **await()**, or a blocking wait on the very EventLoop executing that callback. Doing so can block the single thread handling I/O and cause deadlock or **BlockingOperationException**. Run shutdown on a lifecycle-coordinating thread, an application management thread, or a separate executor.

## 3. Managing Scheduled Tasks and Timers

Netty provides task scheduling directly on the EventLoop:

~~~java
ScheduledFuture<?> heartbeat = channel.eventLoop().scheduleAtFixedRate(
    () -> sendHeartbeat(channel),
    0,
    30,
    TimeUnit.SECONDS
);

channel.closeFuture().addListener(future -> heartbeat.cancel(false));
~~~

Tasks bound to a channel should end when the channel closes. A listener on **closeFuture()** cancels the schedule even if the channel closes due to network errors or peer disconnect. If a task can be canceled from multiple places, store the future in a thread-safe registry and remove it once canceled.

**scheduleAtFixedRate** maintains a periodic cadence; **scheduleWithFixedDelay** delays after the previous run finishes. Both run on the chosen EventLoop. A heavy or blocking task slows down I/O for all channels sharing that EventLoop. Keep callbacks short and non-blocking; offload heavy processing to an appropriate executor and return results to the EventLoop when updating the channel.

Periodic callbacks must handle their own exceptions. An uncaught exception escaping a periodic task can stop the schedule from continuing as the application expects. Catch errors at the task boundary, log with context, and explicitly decide whether to keep scheduling or transition the service to an error state.

### When Using HashedWheelTimer

**HashedWheelTimer** is useful for large numbers of timeouts whose precision fits a hashed timing wheel. It spawns its own worker thread, so share it at the service scope instead of creating a new one per request or channel.

~~~java
Timeout idleTimeout = timer.newTimeout(timeout -> {
    if (channel.isActive() && !stopping.get()) {
        channel.close();
    }
}, 60, TimeUnit.SECONDS);

channel.closeFuture().addListener(future -> idleTimeout.cancel());
~~~

When the service stops, call **timer.stop()** once from the lifecycle-coordinating thread. This method returns the set of unprocessed timeouts; you can record that count to investigate if they represent abandoned work. Do not call **stop()** from the timer worker thread itself. If the timer is shared, closing one channel should only cancel that channel's timeout, not stop the entire timer.

Do not use timers to mask an unclear lifecycle. Every timeout needs an owner, a cancellation condition, and defined behavior when the channel or service has stopped.

## 4. Terminating Executors Running Off-EventLoop Work

Some handlers need to call blocking libraries, access the filesystem, or run CPU-intensive calculations. Such work should run on a dedicated executor with appropriate thread and queue bounds. That executor must be managed as a service resource.

Basic sequence for **ExecutorService**:

~~~java
private static void stopExecutor(ExecutorService executor) {
    executor.shutdown(); // Reject new tasks, give accepted tasks a chance to finish.
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow(); // Request interruption of running tasks and return unstarted ones.
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                log.warn("Executor still did not terminate within wait time");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

**shutdownNow()** only sends interrupt requests; it cannot guarantee stopping a task that ignores interrupts or is stuck in a native call without a timeout. Blocking tasks need timeouts, interrupt checks, and dedicated cancellation mechanisms where appropriate. Log which tasks failed to finish rather than assuming threads disappeared.

If using **DefaultEventExecutorGroup** to run handlers off the I/O EventLoop, that group also has its own lifecycle. Initialize a bounded-size group for the service, attach it to pipelines intentionally, and shut it down once channels stop emitting events. Never create a new group inside each **channelRead**.

External executors can reject tasks when shut down or when queues are full. Handlers must handle **RejectedExecutionException**: release any retained buffers, return an appropriate error, or close the channel per policy. Never let an error path leak a **ByteBuf**.

When an off-EventLoop task needs to send results back to a channel, switch back to the channel's executor and check whether the channel is still active. If the channel has closed, release any ref-counted object holding the result instead of passing it into the pipeline.

## 5. Managing ByteBuf and Native Memory

Netty uses reference counting to manage many objects that may hold native memory. A **ByteBuf** with a reference count greater than 0 is still retained. When the last owner calls **release()** and the count hits 0, the memory region can be reused or freed according to the allocator.

The critical rule is defining ownership transfer boundaries clearly:

- Handlers receiving messages must know whether the framework or handler is responsible for releasing.
- **SimpleChannelInboundHandler** auto-releases the message by default after the callback ends; to hold the message for async processing, retain it before returning.
- **ChannelInboundHandlerAdapter** does not auto-release discarded messages; the handler must release or transfer ownership by forwarding the message.
- When forwarding a message, the sender must not release it afterward if ownership passed to the next handler.
- Every retain must have a matching release path, including when tasks are rejected or exceptions occur.

Example transferring a reference to another executor:

~~~java
ByteBuf retained = message.retainedDuplicate();
try {
    blockingExecutor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException e) {
    retained.release();
    ctx.fireExceptionCaught(e);
}
~~~

In this example, the handler must ensure the original **message** is handled per the superclass or pipeline contract. The duplicate carries its own reference count for the background task; the task releases it in **finally**, while the executor-rejection branch releases it immediately. If the task must hold data longer, consider copying needed bytes into an independent Java object instead of pinning a pooled buffer for a long time.

### Direct Memory and Allocators

**PooledByteBufAllocator** reuses memory regions to reduce allocation overhead. Hence, the process retaining some direct memory after traffic drops does not automatically prove a leak. Distinguish memory held by the allocator for reuse from buffers whose reference count never reached 0.

Shared allocators like **PooledByteBufAllocator.DEFAULT** are not executors the application shuts down on every server stop. Focus on releasing buffers with proper ownership, avoiding storing buffers in long-lived collections, and monitoring allocator metrics when investigating memory. For long-lived thread pools, review thread-local cache policies and cache-trimming behavior appropriate to your Netty version; do not invoke internal APIs to force freeing memory.

### Native Transports and TLS

Transports such as epoll or kqueue manage OS resources through channels and EventLoops. Closing a channel releases connection-bound resources; shutting down groups terminates corresponding EventLoops and workers. Never manually close file descriptors owned by Netty.

When using TLS with an OpenSSL provider, check the specific context type and its reference-count contract. Some implementations hold native resources managed via reference counting. Release the context only after channels or engines still using it have terminated. Do not assume all **SslContext** implementations share identical cleanup requirements.

Never use **System.gc()** as a shutdown step. Garbage collection does not replace **release()** and does not prove native resources have been reclaimed.

## 6. Example Service-Level Shutdown Coordination

The following example illustrates a server with a listener, child channels, handler executors, a blocking executor, and a shared timer. **stop()** (here implemented as `close()`) must be called from the lifecycle-coordinating thread, never from an EventLoop or timer worker.

~~~java
final class NettyRuntime implements AutoCloseable {
    private final EventLoopGroup boss = new NioEventLoopGroup(1);
    private final EventLoopGroup workers = new NioEventLoopGroup();
    private final EventExecutorGroup handlerExecutors =
        new DefaultEventExecutorGroup(4);
    private final ExecutorService blockingExecutor =
        Executors.newFixedThreadPool(8);
    private final HashedWheelTimer timer = new HashedWheelTimer();
    private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
    private final AtomicBoolean stopping = new AtomicBoolean();

    private volatile Channel serverChannel;

    // Called inside ChannelInitializer when a child channel is created.
    private void trackChild(Channel channel) {
        childChannels.add(channel);
    }

    @Override
    public void close() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // 1. Stop accepting before closing already-accepted connections.
        Channel listener = serverChannel;
        if (listener != null
                && !listener.close().awaitUninterruptibly(5, TimeUnit.SECONDS)) {
            log.warn("Listener did not close within wait time");
        }

        // 2. Stop sources generating new timeouts.
        Set<Timeout> pendingTimeouts = timer.stop();
        if (!pendingTimeouts.isEmpty()) {
            log.warn("{} timeouts remained unprocessed", pendingTimeouts.size());
        }

        // 3. Close all registered child channels.
        if (!childChannels.close().awaitUninterruptibly(5, TimeUnit.SECONDS)) {
            log.warn("Some child channels did not close within wait time");
        }

        // 4. Drain background tasks while EventLoops can still accept callbacks.
        stopExecutor(blockingExecutor);

        // 5. Terminate handler executors and then EventLoops.
        awaitShutdown(
            handlerExecutors.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "handler-executors"
        );
        awaitShutdown(
            workers.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "worker-event-loops"
        );
        awaitShutdown(
            boss.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "boss-event-loop"
        );

        // 6. Release service-level TLS context or ref-counted resources
        // here, after channels/engines using them have terminated.
    }

    private static void awaitShutdown(
            io.netty.util.concurrent.Future<?> future, String name) {
        if (!future.awaitUninterruptibly(12, TimeUnit.SECONDS)) {
            log.warn("{} did not terminate within wait time", name);
        }
    }

    private static void stopExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    log.warn("Blocking executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This is a coordination skeleton; server startup must register child channels in **ChannelInitializer**, save the listener channel after bind succeeds, and handle cleanup if startup fails mid-way. **GlobalEventExecutor.INSTANCE** is Netty's shared executor, so the example does not shut it down. In production code, bounded waits must be paired with logs and metrics showing which resources failed to terminate.

If **close()** is called concurrently from multiple threads, the **AtomicBoolean** flag ensures only one thread runs through the cleanup sequence. If startup and shutdown can execute concurrently, add synchronization so channels created after registry closure are not missed.

## 7. Handling Errors During Cleanup

Cleanup itself can encounter errors. A channel may already have closed before the service started stopping; a timer may have already been stopped by another lifecycle path; an executor may ignore interrupts. Cleanup design should be idempotent at the service level and record every failed step.

Practical guidelines:

- Set stopping state before stopping resources so handlers do not create more work.
- Use **compareAndSet** or an appropriate locking mechanism to avoid two threads shutting down one runtime concurrently.
- Wait with bounds and log clearly the resource, wait time, and cause if available.
- Preserve interrupts when catching **InterruptedException**; do not swallow stop signals on the coordinating thread.
- Use **finally** to release ref-counted objects even when processing fails.
- Handle **RejectedExecutionException** at task submission sites and clean up any retained resources.
- On partial startup failure, close already-created resources in reverse dependency order.

Do not catch every exception and silently ignore it. If one cleanup step fails, continue closing other independent resources, but log the error and report an incomplete shutdown status. Errors can be aggregated into a shutdown result so management systems can decide whether to allow exit or raise an alert.

## 8. Lifecycle Observability and Verification

A shutdown is considered complete once resources have terminated and that is confirmed by observable signals. Simply seeing a "server stopped" log after calling **close()** is insufficient.

Monitor:

- Active listener and child channel counts before and after shutdown.
- Channel close duration, and termination duration of each EventLoopGroup and executor.
- Rejected task counts, lingering periodic tasks, and unprocessed timeouts.
- Live threads matching prefixes of Netty, timers, and application executors.
- Heap/direct memory metrics and allocator metrics when suspecting retained buffers.
- Leak detector logs containing allocation traces when the appropriate detection level is enabled.

In test environments, leak detection can be set to **ADVANCED** or **PARANOID** for ownership tests. High detection levels carry significant overhead, so weigh carefully before enabling in production. **ByteBuf.touch(hint)** can attach hints showing where buffers were handed off, making leak logs easier to read.

A lifecycle test suite should cover:

1. Opening multiple client connections, initiating shutdown, and confirming the listener stops accepting new connections.
2. Confirming child channels close and **closeFuture()** completes.
3. Scheduling heartbeats or idle timeouts, closing channels, and confirming tasks stop acting on channels.
4. Submitting tasks to the blocking executor, shutting down mid-task, and verifying both normal completion and interrupt/timeout paths.
5. Retaining and passing **ByteBuf** across async handlers, verifying success, exception, and rejected-task branches all release exactly once.
6. Waiting for groups to terminate and verifying timer/executor threads are no longer active within a reasonable window.
7. Simulating startup failure after partial resource creation and verifying cleanup still closes those parts.

**EmbeddedChannel** is suited for testing pipeline logic, handlers, and message release on a small scale. It does not replace integration tests for real sockets, native transports, TLS providers, or full EventLoopGroup shutdown. Those parts require runtime-level tests in environments supporting the corresponding transport.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing only the listener | Accepted child channels still hold connections and resources | Track and close all child channels |
| Shutting down EventLoop before closing channels | Channels and callbacks may not complete properly | Close channels first, shut down groups afterward |
| Creating **HashedWheelTimer** per request | Excess worker threads and hard lifecycle management | Use a service-scoped shared timer |
| Forgetting to cancel scheduled tasks | Tasks retain channel references or keep running | Cancel via **closeFuture()** or owner state |
| Blocking on EventLoop while awaiting shutdown | I/O stalls or deadlock occurs | Run shutdown coordination on a separate thread |
| Calling **shutdownNow()** immediately | Running tasks can be interrupted mid-operation | Drain with timeout first, then request forced stop |
| Retaining buffer then failing submit without release | Direct memory stays pinned | Release in rejected branch and all error paths |
| Releasing buffer after transferring ownership | Double release or reference count error | Document handoff contracts clearly between handlers |
| Assuming allocator-retained direct memory is a leak | Misdiagnosing root cause | Correlate allocator metrics, reference counts, and leak detector |
| Shutting down Netty's shared resources | Breaks other components in the same process | Close only resources the runtime actually owns |

## 10. Operational Readiness Checklist

- [ ] Every group, timer, and executor has an explicit lifecycle owner.
- [ ] The service has a stopping state and rejects new work once stopping begins.
- [ ] Listeners are closed before cleaning up child channels.
- [ ] Scheduled tasks are canceled when their channel or owner terminates.
- [ ] Shared timers are stopped once from the coordinating thread.
- [ ] Child channels are tracked and closed in a controlled manner.
- [ ] External executors are drained with a timeout and have a plan for non-finishing tasks.
- [ ] **EventExecutorGroup** and **EventLoopGroup** are shut down after channels have closed.
- [ ] Every **ByteBuf** retain has a matching release, including on error paths.
- [ ] Native transports and TLS contexts are cleaned up per their ownership/API contracts.
- [ ] Shutdown includes logs, metrics, and tests for timeouts or partial failures.

When lifecycle is designed from resource creation onward, stopping Netty becomes a predictable sequence: stop accepting work, finish owned tasks, close channels, shut down executors, and release native resources. This avoids stray background threads, pinned buffers, and bugs that only surface during deployments or service restarts.
